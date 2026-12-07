#!/usr/bin/env python3
"""Build or activate one immutable, fixed-revision migration target.

Default mode builds only and never deploys. Every evaluation uses a fresh
`git archive` snapshot of the approved commit, never worktree/ignored files.
Activation requires matched approval, an executable fresh-state probe, nightly
hold acquisition, canonical protected pre/post closures, and durable evidence.
Failures retain the activation hold for manual reconciliation.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
from typing import Any


RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class ControlledError(RuntimeError):
    pass


def present(path: Path) -> bool:
    """Existence check that includes dangling symlinks."""
    return os.path.lexists(path)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(timestamp: datetime) -> str:
    return timestamp.isoformat().replace("+00:00", "Z")


def parse_time(value: Any, field: str) -> datetime:
    if not isinstance(value, str):
        raise ControlledError(f"{field} must be an RFC3339 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ControlledError(f"invalid timestamp in {field}: {error}") from error
    if parsed.tzinfo is None:
        raise ControlledError(f"{field} requires a timezone")
    return parsed


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ControlledError(f"cannot read JSON object {path}: {error}") from error
    if not isinstance(value, dict):
        raise ControlledError(f"expected a JSON object in {path}")
    return value


def checked_output(command: list[str], *, cwd: Path | None = None) -> str:
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise ControlledError(f"command failed ({command[0]}): {detail}")
    return result.stdout.strip()


class Controller:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.state = Path(os.environ.get("PQC_STATE_DIR", "/var/lib/fleet"))
        self.hold = Path(os.environ.get("PQC_MIGRATION_HOLD", self.state / "pqc-migration-hold.json"))
        self.run_lock = Path(
            os.environ.get("PQC_MIGRATION_RUN_LOCK", self.state / "pqc-fleet-run.lock")
        )
        self.store_root = Path(os.environ.get("PQC_STORE_ROOT", "/nix/store")).resolve()
        self.owner = f"pqc-controlled:{args.run_id}:{os.getpid()}"
        self.run_dir = (
            Path(args.run_dir).absolute()
            if args.run_dir
            else self.state / "pqc-runs" / args.run_id
        )
        self.approved_source = self.run_dir / "approved-source"
        self.log_path: Path | None = None
        self.owns_run_lock = False
        self.activation_hold = False
        self.closures: dict[str, str] = {}
        self.probe_evidence = ""
        self.activation_started_at: datetime | None = None
        self.approval_document: dict[str, Any] | None = None
        self.approval_digest: str | None = None

    def log(self, message: str) -> None:
        print(message, flush=True)
        if self.log_path is not None:
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(message + "\n")

    def fail_if_active(self) -> None:
        if present(self.hold):
            raise ControlledError(f"active, malformed, or stale migration hold: {self.hold}")
        if present(self.run_lock):
            owner = "unreadable or non-regular owner"
            try:
                owner_path = self.run_lock / "owner"
                if not owner_path.is_symlink() and owner_path.is_file():
                    owner = owner_path.read_text(encoding="utf-8").strip()
            except OSError:
                pass
            raise ControlledError(f"active or stale fleet run lock: {self.run_lock} ({owner})")

    def acquire_run_lock(self) -> None:
        self.fail_if_active()
        self.state.mkdir(parents=True, exist_ok=True)
        self.run_lock.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.run_lock.mkdir(mode=0o700)
            (self.run_lock / "owner").write_text(self.owner + "\n", encoding="utf-8")
        except FileExistsError as error:
            raise ControlledError(f"concurrent fleet/migration run lock: {self.run_lock}") from error
        except OSError as error:
            raise ControlledError(f"cannot acquire run lock: {error}") from error
        self.owns_run_lock = True

    def acquire_reconciliation_lock(self) -> None:
        """Serialize release while permitting the expected activation hold."""
        if present(self.run_lock):
            raise ControlledError(f"cannot reconcile during another fleet run: {self.run_lock}")
        self.state.mkdir(parents=True, exist_ok=True)
        self.run_lock.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.run_lock.mkdir(mode=0o700)
            (self.run_lock / "owner").write_text(self.owner + "\n", encoding="utf-8")
        except FileExistsError as error:
            raise ControlledError(f"concurrent fleet/reconciliation run lock: {self.run_lock}") from error
        except OSError as error:
            raise ControlledError(f"cannot acquire reconciliation lock: {error}") from error
        self.owns_run_lock = True

    def release_run_lock(self) -> None:
        if not self.owns_run_lock or not present(self.run_lock):
            return
        if self.run_lock.is_symlink() or not self.run_lock.is_dir():
            raise ControlledError("run lock changed type; refusing to remove it")
        owner_path = self.run_lock / "owner"
        try:
            if owner_path.is_symlink() or owner_path.read_text(encoding="utf-8").strip() != self.owner:
                raise ControlledError("run lock ownership changed; refusing to remove it")
            owner_path.unlink()
            self.run_lock.rmdir()
        except ControlledError:
            raise
        except OSError as error:
            raise ControlledError(f"cannot release run lock safely: {error}") from error

    def command(
        self,
        command: list[str],
        *,
        env: dict[str, str] | None = None,
        cwd: Path | None = None,
    ) -> None:
        if self.log_path is None:
            raise ControlledError("internal error: command log is not initialized")
        actual_cwd = cwd or self.approved_source
        self.log("+ " + " ".join(command) + f"  [cwd={actual_cwd}]")
        with self.log_path.open("a", encoding="utf-8") as log:
            result = subprocess.run(
                command,
                cwd=actual_cwd,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
                check=False,
            )
        if result.returncode != 0:
            tail = ""
            try:
                tail = "\n".join(self.log_path.read_text(encoding="utf-8").splitlines()[-12:])
            except OSError:
                pass
            raise ControlledError(f"command exited {result.returncode}; last log lines:\n{tail}")

    def archive_source(self) -> None:
        args = self.args
        actual_head = checked_output(["git", "-C", str(args.source), "rev-parse", "HEAD"])
        if actual_head != args.revision:
            raise ControlledError(f"HEAD drift: expected {args.revision}, got {actual_head}")
        self.approved_source.mkdir()
        self.log(f"archiving immutable source {args.revision} into {self.approved_source}")
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(
                ["git", "-C", str(args.source), "archive", "--format=tar", args.revision],
                stdout=subprocess.PIPE,
                stderr=errors,
            )
            try:
                assert process.stdout is not None
                with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                    # Reject absolute/escaping paths and links rather than trusting
                    # archive metadata. Normal tracked relative symlinks remain allowed.
                    archive.extractall(self.approved_source, filter="data")
            except (tarfile.TarError, OSError) as error:
                process.kill()
                process.wait()
                raise ControlledError(f"cannot safely extract approved source archive: {error}") from error
            finally:
                if process.stdout is not None:
                    process.stdout.close()
            returncode = process.wait()
            errors.seek(0)
            detail = errors.read().decode(errors="replace").strip()
        if returncode != 0:
            raise ControlledError(f"git archive failed ({returncode}): {detail}")
        pin_path = self.approved_source / "third_party/npins/sources.json"
        actual_pin = sha256(pin_path)
        if actual_pin != args.pin_sha256:
            raise ControlledError(
                f"npins digest drift in approved archive: expected {args.pin_sha256}, got {actual_pin}"
            )

    def select_target(self) -> tuple[str, str]:
        targets_path = self.approved_source / "ops/tests/pqc/targets.json"
        targets = load_object(targets_path)
        attribute = f"ops.nixos.{self.args.target}.toplevel"
        evaluations = targets.get("evaluationTargets")
        if not isinstance(evaluations, list):
            raise ControlledError("targets.json evaluationTargets must be a list")
        if any(not isinstance(target, dict) for target in evaluations):
            raise ControlledError("every evaluation target must be an object")
        matches = [target for target in evaluations if target.get("attribute") == attribute]
        if len(matches) != 1:
            raise ControlledError(f"target is not uniquely allowlisted: {attribute}")
        return attribute, matches[0]["system"]

    def store_path(self, value: str, field: str) -> str:
        if not value or value != value.strip() or "\n" in value:
            raise ControlledError(f"{field} is not a single canonical store path")
        path = Path(value)
        if path.parent != self.store_root or path.name in {"", ".", ".."}:
            raise ControlledError(f"{field} is outside {self.store_root}: {value!r}")
        return value

    def canonical_toplevel(self) -> str:
        try:
            value = str((self.run_dir / "toplevel").resolve(strict=True))
        except OSError as error:
            raise ControlledError(f"cannot resolve approved toplevel: {error}") from error
        return self.store_path(value, "approved toplevel")

    def approval(self, action: str, expected: dict[str, Any]) -> dict[str, str]:
        if not self.args.approval:
            raise ControlledError(f"{action} requires --approval")
        try:
            raw_approval = self.args.approval.read_bytes()
        except OSError as error:
            raise ControlledError(f"cannot read approval: {error}") from error
        digest = hashlib.sha256(raw_approval).hexdigest()
        if self.approval_digest is None:
            self.approval_digest = digest
        elif digest != self.approval_digest:
            raise ControlledError("approval file changed during a canary/reconciliation flow")
        try:
            approval = json.loads(raw_approval)
        except (UnicodeError, json.JSONDecodeError) as error:
            raise ControlledError(f"invalid approval JSON: {error}") from error
        if not isinstance(approval, dict):
            raise ControlledError("approval must be a JSON object")
        if approval.get("status") == "DRAFT-NO-AUTHORITY":
            raise ControlledError("a draft, marked NO-AUTHORITY, cannot be used as approval")
        self.approval_document = approval
        required = {"action", "runId", "target", "revision", "pinSha256", "approvedBy", "reference"}
        missing = sorted(required - set(approval))
        if missing:
            raise ControlledError(f"approval record is missing {missing}")
        for key in ("approvedBy", "reference"):
            if not isinstance(approval[key], str) or not approval[key].strip():
                raise ControlledError(f"approval field {key} must be a non-empty string")
        exact = {
            "action": action,
            "runId": self.args.run_id,
            "target": expected["target"],
            "revision": expected["revision"],
            "pinSha256": expected["pinSha256"],
        }
        for key, wanted in exact.items():
            if approval.get(key) != wanted:
                raise ControlledError(f"approval mismatch for {key}: expected {wanted!r}")
        if action == "release" and approval.get("decision") not in {"observation-complete", "rollback-complete"}:
            raise ControlledError("release requires decision=observation-complete or rollback-complete")
        return {"approvedBy": approval["approvedBy"], "reference": approval["reference"]}

    def production_lock_namespace(self) -> dict[str, str]:
        """Canonical filesystem shared with both lampadas nightly jobs."""
        return {
            "state": "/var/lib/fleet",
            "hold": "/var/lib/fleet/pqc-migration-hold.json",
            "runLock": "/var/lib/fleet/pqc-fleet-run.lock",
        }

    def install_lock_namespace(self, namespace: dict[str, str]) -> None:
        """Production uses exactly the canonical namespace, never env aliases.

        Tests substitute this hook with an in-memory isolated-filesystem fixture;
        its canonical namespace is still checked before the substitution.
        """
        self.state, self.hold, self.run_lock = (
            Path(namespace["state"]),
            Path(namespace["hold"]),
            Path(namespace["runLock"]),
        )

    def prepare_activation_environment(self) -> None:
        identity = {
            "target": self.args.target,
            "revision": self.args.revision,
            "pinSha256": self.args.pin_sha256,
        }
        self.approval("activate", identity)
        self.trusted_deployment()
        actual = platform.node().split(".", 1)[0]
        if actual != "lampadas":
            raise ControlledError(
                f"actual controller is {actual!r}, not lampadas; activation is restricted to its shared lock host"
            )
        namespace = self.production_lock_namespace()
        expected = {
            "state": "/var/lib/fleet",
            "hold": "/var/lib/fleet/pqc-migration-hold.json",
            "runLock": "/var/lib/fleet/pqc-fleet-run.lock",
        }
        if namespace != expected:
            raise ControlledError("controller lock namespace differs from lampadas nightly jobs")
        self.install_lock_namespace(namespace)
        run_dir = self.state / "pqc-runs" / self.args.run_id
        if self.args.run_dir is not None and self.run_dir != run_dir:
            raise ControlledError(f"activation run directory must be {run_dir}")
        self.run_dir = run_dir
        self.approved_source = self.run_dir / "approved-source"
        self.log(
            "activation controller verified as lampadas with canonical shared lock state; "
            "approval fields remain a scope constraint, not cryptographic owner authentication"
        )

    def trusted_deployment(self) -> None:
        """Require an explicit, this-canary-only deployment trust contract."""
        approval = self.approval_document
        if not isinstance(approval, dict):
            raise ControlledError("trusted deployment approval must be a JSON object")
        if approval.get("allowTargetWrites") is not True:
            raise ControlledError("activation needs explicit allowTargetWrites=true")
        if approval.get("allowOtherTargets", False):
            raise ControlledError("demo01 activation cannot authorize other targets")
        if approval.get("allowSharedLockRemovalDuringFailure", False):
            raise ControlledError("failure-hold removal is forbidden")
        trust = approval.get("trustedDeployment")
        if not isinstance(trust, dict):
            raise ControlledError("activation requires trustedDeployment metadata")
        required = {"mode", "controllerHost", "canaryHost", "knownHosts", "identityFile"}
        if set(trust) != required:
            raise ControlledError("trustedDeployment has missing or unknown fields")
        expected = {
            "mode": "WP10-STRICT-TRUST-V1",
            "controllerHost": "lampadas",
            "canaryHost": self.args.target,
        }
        for key, wanted in expected.items():
            if trust[key] != wanted:
                raise ControlledError(f"trusted deployment mismatch for {key}: expected {wanted!r}")
        if trust["canaryHost"] != "demo01":
            raise ControlledError("WP10 trust is scoped to demo01, not another canary")

        paths = {}
        for key in ("knownHosts", "identityFile"):
            value = trust[key]
            if not isinstance(value, str) or not value:
                raise ControlledError(f"trusted deployment {key} must be a nonempty absolute path")
            path = Path(value)
            if not path.is_absolute() or "\n" in value or any(c.isspace() for c in value) or "'" in value:
                raise ControlledError(f"trusted deployment {key} contains unsupported path characters")
            if ".." in path.parts or path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
                raise ControlledError(f"trusted deployment {key} must be a nonempty regular non-symlink file")
            paths[key] = value

        self.ssh_deploy_env = {
            "PQC_TRUST_MODE": "WP10-STRICT-TRUST-V1",
            "PQC_CANARY_HOST": self.args.target,
            "PQC_SSH_KNOWN_HOSTS": paths["knownHosts"],
            "PQC_SSH_IDENTITY_FILE": paths["identityFile"],
        }
        path_values = {}
        for key, path in paths.items():
            # No OpenSSH ~, env, token, whitespace, or shell expansion and no
            # alias escapes: validate the exact regular file handed to ssh.
            if not re.fullmatch(r"/[A-Za-z0-9_./-]+", path):
                raise ControlledError(f"trusted deployment {key} contains expansion characters")
            resolve = Path(path).resolve(strict=True)
            if str(resolve) != path:
                raise ControlledError(f"trusted deployment {key} is not its resolved canonical path")
            path_values[key] = resolve.as_posix()

        self.ssh_deploy_env = {
            "PQC_TRUST_MODE": "WP10-STRICT-TRUST-V1",
            "PQC_CANARY_HOST": self.args.target,
            "PQC_SSH_KNOWN_HOSTS": path_values["knownHosts"],
            "PQC_SSH_IDENTITY_FILE": path_values["identityFile"],
        }
        common = [
            "-F", "/dev/null",
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", f"UserKnownHostsFile={path_values['knownHosts']}",
            "-o", "StrictHostKeyChecking=yes",
            "-o", "CheckHostIP=yes",
            "-o", "CanonicalizeHostname=no",
            "-o", "ControlMaster=no",
            "-o", "ControlPath=none",
            "-o", "ControlPersist=no",
            "-o", "ProxyJump=none",
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=10",
            "-o", "ConnectionAttempts=1",
            "-o", "IdentitiesOnly=yes",
            "-o", f"IdentityFile={path_values['identityFile']}",
            "-o", "IdentityAgent=none",
            "-o", "ClearAllForwardings=yes",
            "-o", "PermitLocalCommand=no",
            "-o", "RequestTTY=no",
            "-o", "HostbasedAuthentication=no",
            "-o", "PreferredAuthentications=publickey",
            "-o", "PasswordAuthentication=no",
            "-o", "KbdInteractiveAuthentication=no",
            "-o", "NumberOfPasswordPrompts=0",
        ]
        # ProxyJump silently creates another ssh which does NOT inherit these
        # outer options. ProxyCommand gets the complete independent hop config.
        forward = [
            "ssh", *common, "-W", "%h:%p",
            "-o", "ProxyCommand=none", "root@medano",
        ]
        # These options are also used by pre/post closure reads and recovery
        # checks; KEX/host-key/user-key algorithms are deliberately unchanged.
        self.ssh_options = [
            *common,
            "-o", "ProxyCommand=" + " ".join(forward),
        ]
        self.ssh_proxy_command_for_nix = "ProxyCommand=" + " ".join(forward).replace(" ", r"\ ")

    def acquire_hold(self, attribute: str, system: str) -> None:
        evidence = {
            "target": self.args.target,
            "revision": self.args.revision,
            "pinSha256": self.args.pin_sha256,
        }
        approver = self.approval("activate", evidence)
        self.trusted_deployment()
        now = utcnow()
        hold = {
            "schemaVersion": 1,
            "mode": "activate",
            "action": "activate",
            "runId": self.args.run_id,
            "runDir": str(self.run_dir),
            "target": self.args.target,
            "attribute": attribute,
            "system": system,
            "revision": self.args.revision,
            "pinSha256": self.args.pin_sha256,
            "createdAt": iso(now),
            "expiresAt": iso(now + timedelta(hours=self.args.hold_hours)),
            "approval": approver,
            "trustedDeployment": {
                "mode": "WP10-STRICT-TRUST-V1",
                "controllerHost": "lampadas",
                "canaryHost": self.args.target,
            },
            "owner": self.owner,
        }
        self.hold.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(self.hold, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(hold, handle, indent=2, sort_keys=True)
                handle.write("\n")
        except FileExistsError as error:
            raise ControlledError(f"migration hold appeared concurrently: {self.hold}") from error
        except OSError as error:
            raise ControlledError(f"cannot create migration hold: {error}") from error
        self.activation_hold = True
        self.log(f"acquired migration hold {self.hold}; expiry is informational, not automatic release")

    def nix_build(self, attribute: str, link: Path) -> None:
        self.command([
            "nix-build", ".", "-A", attribute,
            "--system", self.system, "-j", "0", "--out-link", str(link),
        ], cwd=self.approved_source)

    def target_ip(self) -> str:
        return checked_output([
            "nix-instantiate", ".", "--eval", "--raw",
            "--system", self.system, "-A", f"ops.ipam.default.{self.args.target}.v4",
        ], cwd=self.approved_source)

    def ssh_capture(self, remote: str) -> str:
        return checked_output([
            "ssh", *self.ssh_options,
            f"root@{self.ip}", remote,
        ], cwd=self.approved_source)

    def retain_remote(self, label: str, expected: str | None = None) -> str:
        root = f"/nix/var/nix/gcroots/pqc-{self.args.run_id}-{self.args.target}-{label}"
        remote = (
            "set -eu; current=$(readlink -f /run/current-system); "
            "case \"$current\" in /nix/store/*) ;; *) exit 41;; esac; "
            "test -d \"$current\"; "
        )
        if expected is not None:
            # The test-only store root may be substituted by the offline fixture;
            # live commands always enforce the canonical /nix/store expectation.
            remote += f"test \"$current\" = {shlex.quote(expected)}; "
        remote += (
            "mkdir -p /nix/var/nix/gcroots; "
            f"test ! -e {root}; test ! -L {root}; "
            f"ln -s \"$current\" {root}; "
            f"test \"$(readlink -f {root})\" = \"$current\"; "
            "printf '%s\\n' \"$current\""
        )
        current = self.store_path(self.ssh_capture(remote), f"remote {label} closure")
        if expected is not None and current != expected:
            raise ControlledError(f"activated closure mismatch: expected {expected}, got {current}")
        self.closures[label] = current
        self.log(f"registered {label} closure {current} at {root}")
        return current

    def validate_probe(
        self,
        path: Path,
        *,
        kind: str,
        not_before: datetime,
        restored_closure: str | None = None,
    ) -> dict[str, Any]:
        probe = load_object(path)
        required = {"schemaVersion", "kind", "runId", "target", "result", "checks"}
        allowed = required | {"restoredClosure"} if kind == "rollback-verification" else required
        if set(probe) != allowed and not (
            kind == "rollback-verification" and restored_closure is None and set(probe) == required
        ):
            raise ControlledError(f"probe evidence has wrong fields for {kind}: {path}")
        if probe["schemaVersion"] != 1 or probe["result"] != "pass" or probe["kind"] != kind:
            raise ControlledError(f"probe evidence is not a versioned {kind} PASS")
        if probe["runId"] != self.args.run_id or probe["target"] != self.args.target:
            raise ControlledError("probe evidence belongs to another run/target")
        if restored_closure is not None:
            if probe.get("restoredClosure") != restored_closure:
                raise ControlledError("rollback evidence did not verify the protected pre-change closure")
            self.store_path(probe["restoredClosure"], "rollback restoredClosure")
        elif "restoredClosure" in probe:
            self.store_path(probe["restoredClosure"], "probe restoredClosure")
        if not isinstance(probe["checks"], list) or not probe["checks"]:
            raise ControlledError("probe evidence must contain non-empty checks")
        has_fresh = False
        for index, check in enumerate(probe["checks"]):
            if not isinstance(check, dict):
                raise ControlledError(f"probe check {index} is not an object")
            if set(check) != {"name", "status", "session", "observedAt", "resultSanitized"}:
                raise ControlledError(f"probe check {index} has wrong fields")
            for key in ("name", "status", "session", "resultSanitized"):
                if not isinstance(check[key], str) or not check[key]:
                    raise ControlledError(f"probe check {index} field {key} must be a non-empty string")
            if check["status"] != "pass":
                raise ControlledError(f"probe check {index} did not pass")
            if check["session"] not in {"fresh", "resumed", "not-applicable"}:
                raise ControlledError(f"probe check {index} has invalid session attribution")
            has_fresh = has_fresh or check["session"] == "fresh"
            observed = parse_time(check["observedAt"], f"probe check {index} observedAt")
            if observed < not_before:
                raise ControlledError(f"probe check {index} predates its {kind} event")
        if not has_fresh:
            raise ControlledError("probe evidence needs at least one fresh-session check")
        return probe

    def write_result(self, result: str, detail: str) -> None:
        value = {
            "schemaVersion": 1,
            "runId": self.args.run_id,
            "mode": self.args.mode,
            "target": self.args.target,
            "revision": self.args.revision,
            "pinSha256": self.args.pin_sha256,
            "sourceArchive": "approved-source",
            "closures": self.closures,
            "probeEvidence": self.probe_evidence,
            "result": result,
            "detail": detail,
            "activationStartedAt": iso(self.activation_started_at) if self.activation_started_at else None,
            "finishedAt": iso(utcnow()),
            "holdRetained": self.activation_hold and present(self.hold),
        }
        (self.run_dir / "result.json").write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

    def load_regular_hold(self) -> dict[str, Any]:
        if self.hold.is_symlink() or not self.hold.is_file():
            raise ControlledError(f"hold must be a regular, non-symlink file: {self.hold}")
        hold = load_object(self.hold)
        for key in ("schemaVersion", "mode", "runId", "runDir", "target", "revision", "pinSha256"):
            if key not in hold:
                raise ControlledError(f"hold is malformed: missing {key}")
        if hold["schemaVersion"] != 1 or hold["mode"] != "activate":
            raise ControlledError("hold is not a version-1 activation hold")
        if hold["runId"] != self.args.run_id:
            raise ControlledError("hold belongs to another run")
        return hold

    def release(self) -> None:
        self.acquire_reconciliation_lock()
        hold_present = present(self.hold)
        prior_release: dict[str, Any] | None = None
        if hold_present:
            hold = self.load_regular_hold()
            hold_run_dir = Path(hold["runDir"])
            if self.args.run_dir and hold_run_dir != self.run_dir:
                raise ControlledError("--run-dir does not match the hold")
            self.run_dir = hold_run_dir
            result = load_object(self.run_dir / "result.json")
        else:
            # A retry after hold removal is valid only with a matching durable
            # release record. It still revalidates evidence before finalizing a
            # potentially interrupted result update.
            result = load_object(self.run_dir / "result.json")
            prior_release = load_object(self.run_dir / "release.json")
            hold = {
                "schemaVersion": 1,
                "mode": result.get("mode"),
                "runId": result.get("runId"),
                "runDir": str(self.run_dir),
                "target": result.get("target"),
                "revision": result.get("revision"),
                "pinSha256": result.get("pinSha256"),
            }
        if hold["mode"] != "activate" or hold["schemaVersion"] != 1:
            raise ControlledError("release requires a version-1 activation result")
        if hold["runId"] != self.args.run_id:
            raise ControlledError("release identity belongs to another run")
        if self.args.target and self.args.target != hold["target"]:
            raise ControlledError("--target does not match the hold")
        if self.args.revision and self.args.revision != hold["revision"]:
            raise ControlledError("--revision does not match the hold")
        if self.args.pin_sha256 and self.args.pin_sha256 != hold["pinSha256"]:
            raise ControlledError("--pin-sha256 does not match the hold")
        self.args.target = hold["target"]
        evidence = {key: hold[key] for key in ("target", "revision", "pinSha256")}
        approver = self.approval("release", evidence)
        assert self.approval_document is not None
        decision = self.approval_document["decision"]
        for key, expected in (
            ("mode", "activate"), ("target", hold["target"]),
            ("revision", hold["revision"]), ("pinSha256", hold["pinSha256"]),
            ("runId", hold["runId"]),
        ):
            if result.get(key) != expected:
                raise ControlledError(f"activation result does not satisfy release: {key}")

        if decision == "observation-complete":
            if result.get("result") != "pass":
                raise ControlledError("observation release requires a passing activation/probe")
            probe_path = Path(result.get("probeEvidence", ""))
            if probe_path.is_absolute() or ".." in probe_path.parts or not probe_path.parts:
                raise ControlledError("activation result has an invalid probe evidence path")
            started = parse_time(result.get("activationStartedAt"), "activationStartedAt")
            self.validate_probe(
                self.run_dir / probe_path,
                kind="activation-probe",
                not_before=started,
            )
        else:
            # Rollback evidence is distinct, post-dates success OR failure, and
            # verifies the actual protected pre-change closure where captured.
            finished = parse_time(result.get("finishedAt"), "activation finishedAt")
            closures = result.get("closures")
            if not isinstance(closures, dict):
                raise ControlledError("activation result closures must be an object")
            self.validate_probe(
                self.run_dir / "rollback-result.json",
                kind="rollback-verification",
                not_before=finished,
                restored_closure=closures.get("pre"),
            )

        release_path = self.run_dir / "release.json"
        if release_path.exists():
            previous = load_object(release_path) if prior_release is None else prior_release
            for key, expected in (
                ("runId", self.args.run_id), ("target", self.args.target),
                ("decision", decision), ("approval", approver),
            ):
                if previous.get(key) != expected:
                    raise ControlledError(f"conflicting existing release record: {key}")
        else:
            release_record = {
                "schemaVersion": 1,
                "runId": self.args.run_id,
                "target": self.args.target,
                "decision": decision,
                "approvedAt": iso(utcnow()),
                "approval": approver,
                "holdPresentAtApproval": hold_present,
            }
            release_path.write_text(json.dumps(release_record, indent=2, sort_keys=True) + "\n")

        if hold_present:
            self.hold.unlink()
        result["holdRetained"] = False
        result["releaseRecord"] = "release.json"
        result["releaseDecision"] = decision
        (self.run_dir / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        self.log(f"released {self.hold}; GC roots and evidence remain for manual retention review")

    def execute(self) -> None:
        if self.args.mode == "release":
            self.release()
            return
        if self.args.mode == "activate":
            self.prepare_activation_environment()
        self.acquire_run_lock()
        self.run_dir.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.run_dir.mkdir()
        except FileExistsError as error:
            raise ControlledError(f"run directory already exists: {self.run_dir}") from error
        self.log_path = self.run_dir / "commands.log"
        self.log_path.touch()
        self.archive_source()
        self.attribute, self.system = self.select_target()
        if self.args.mode == "activate":
            self.acquire_hold(self.attribute, self.system)
        self.log(f"building {self.attribute} from immutable {self.args.revision} with fixed npins")
        self.nix_build(self.attribute, self.run_dir / "toplevel")
        self.closures["approved"] = self.canonical_toplevel()
        if self.args.mode == "build":
            self.write_result("pass", "build-only immutable archive; no target mutation or migration hold")
            self.log("build-only PASS; run lock will be released")
            return

        self.ip = self.target_ip()
        self.log(f"protecting actual pre-change closure on {self.args.target}")
        self.retain_remote("pre")
        self.nix_build(f"ops.nixos.{self.args.target}.deploy", self.run_dir / "deploy")
        deploy = self.run_dir / "deploy/bin/deploy"
        if not deploy.is_file() or not os.access(deploy, os.X_OK):
            raise ControlledError(f"deploy driver is missing or not executable: {deploy}")
        # The real driver evaluates bare nix-instantiate/nix-build paths: cwd
        # must be the immutable snapshot, never the caller's checkout.
        self.activation_started_at = utcnow()
        deployment_env = os.environ.copy()
        deployment_env.update(self.ssh_deploy_env)
        self.command([str(deploy)], env=deployment_env, cwd=self.approved_source)
        self.log("verifying and protecting the exact approved remote closure")
        self.retain_remote("post", self.closures["approved"])
        probe_env = os.environ.copy()
        probe_env.update(self.ssh_deploy_env)
        probe_env.update({
            "PQC_RUN_ID": self.args.run_id,
            "PQC_TARGET": self.args.target,
            "PQC_REVISION": self.args.revision,
            "PQC_RUN_DIR": str(self.run_dir),
        })
        self.log("running mandatory fresh-state post-change probe")
        self.command([str(self.args.probe)], env=probe_env, cwd=self.approved_source)
        assert self.activation_started_at is not None
        self.validate_probe(
            self.run_dir / "probe-result.json",
            kind="activation-probe",
            not_before=self.activation_started_at,
        )
        self.probe_evidence = "probe-result.json"
        self.write_result("pass", "immutable activation, exact closure match, and probe passed; hold retained")
        self.log("activation/probe PASS; hold intentionally retained for O-03/O-11 release")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("build", "activate", "release"), default="build")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--target")
    parser.add_argument("--revision")
    parser.add_argument("--pin-sha256")
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--hold-hours", type=int, default=8)
    args = parser.parse_args()
    if not RUN_ID.fullmatch(args.run_id):
        parser.error("run ID must be 1-80 safe alphanumeric/dot/underscore/dash characters")
    if not 1 <= args.hold_hours <= 24:
        parser.error("hold duration must be between 1 and 24 hours")
    if args.mode != "release":
        for name in ("source", "target", "revision", "pin_sha256"):
            if getattr(args, name) is None:
                parser.error(f"{args.mode} requires --{name.replace('_', '-')}")
        if not HEX40.fullmatch(args.revision):
            parser.error("revision must be a full lowercase 40-character commit ID")
        if not HEX64.fullmatch(args.pin_sha256):
            parser.error("pin digest must be a full lowercase SHA-256")
        if args.mode == "activate" and args.probe is None:
            parser.error("activation requires --probe")
    if args.probe is not None:
        args.probe = args.probe.absolute()
        if not args.probe.is_file() or not os.access(args.probe, os.X_OK):
            parser.error("probe must be an executable regular file")
    if args.approval is not None:
        args.approval = args.approval.absolute()
    if args.source is not None:
        args.source = args.source.absolute()
    if args.run_dir is not None:
        args.run_dir = args.run_dir.absolute()
    return args


def main() -> int:
    args = parse_args()
    controller = Controller(args)
    exit_code = 0
    try:
        controller.execute()
    except Exception as error:
        # CLI safety boundary: malformed external evidence and unexpected
        # failures both leave a structured result and always release our lock.
        if controller.log_path is not None and controller.run_dir.exists():
            try:
                controller.write_result("fail", f"{type(error).__name__}: {error}")
            except (OSError, TypeError, ValueError):
                pass
        print(f"FAIL: {type(error).__name__}: {error}", file=sys.stderr)
        if controller.activation_hold:
            print(f"FAIL-CLOSED: migration hold retained: {controller.hold}", file=sys.stderr)
        exit_code = 1
    try:
        controller.release_run_lock()
    except ControlledError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
