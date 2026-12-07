#!/usr/bin/env python3

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "ops/modules/pqc-controlled.py"
CONTROL_LIB = ROOT / "ops/modules/fleet-migration-control.sh"
UPGRADE = ROOT / "ops/modules/fleet-upgrade.sh"
SELF_UPGRADE = ROOT / "ops/modules/fleet-self-upgrade.sh"
ACTIVATION_HELPER = ROOT / "ops/modules/activation-status.sh"
DEPLOY_TRUST_HELPER = ROOT / "ops/modules/pqc-deploy-trust.sh"
REVISION = "a" * 40


MOCK_COMMAND = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import tarfile
import time

name = Path(sys.argv[0]).name
args = sys.argv[1:]
log = os.environ.get("MOCK_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"command": name, "args": args, "cwd": os.getcwd()}) + "\n")

if name == "git":
    if "rev-parse" in args:
        print(os.environ.get("MOCK_HEAD", ""))
    elif "archive" in args:
        archive_root = Path(os.environ["MOCK_ARCHIVE_ROOT"])
        with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
            for path in sorted(archive_root.rglob("*")):
                archive.add(path, arcname=str(path.relative_to(archive_root)), recursive=False)
elif name == "nix-instantiate":
    if os.environ.get("MOCK_INSTANTIATE_RC", "0") != "0":
        sys.exit(int(os.environ["MOCK_INSTANTIATE_RC"]))
    print(os.environ.get("MOCK_IP", "192.168.75.16"), end="")
elif name == "nix-build":
    if os.environ.get("MOCK_BUILD_DELAY"):
        time.sleep(float(os.environ["MOCK_BUILD_DELAY"]))
    attribute = args[args.index("-A") + 1]
    if attribute == os.environ.get("MOCK_BUILD_FAIL_ATTR"):
        sys.exit(9)
    out_arg = "--out-link" if "--out-link" in args else "-o"
    out = Path(args[args.index(out_arg) + 1])
    if attribute.endswith(".toplevel"):
        candidate = Path(os.environ["PQC_STORE_ROOT"]) / "candidate-system"
        candidate.mkdir(parents=True, exist_ok=True)
        out.symlink_to(candidate, target_is_directory=True)
    else:
        out.mkdir(parents=True, exist_ok=True)
    if attribute.endswith(".deploy"):
        driver = out / "bin"
        driver.mkdir(exist_ok=True)
        script = driver / "deploy"
        script.write_text("#!/usr/bin/env python3\nimport json,os,sys\n"
            "log=os.environ.get('MOCK_LOG')\n"
            "entry={'command':'deploy-driver','args':[],'cwd':os.getcwd()}\n"
            "entry['trust']={k:os.environ.get(k) for k in ('PQC_TRUST_MODE','PQC_CANARY_HOST','PQC_SSH_KNOWN_HOSTS','PQC_SSH_IDENTITY_FILE')}\n"
            "f=open(log,'a',encoding='utf-8') if log else open(os.devnull,'w')\n"
            "f.write(json.dumps(entry)+'\\n'); f.close()\n"
            "sys.exit(int(os.environ.get('MOCK_DEPLOY_RC','0')))\n",
            encoding="utf-8")
        script.chmod(0o755)
elif name == "ssh":
    if int(os.environ.get("MOCK_SSH_RC", "0")) != 0:
        sys.exit(int(os.environ["MOCK_SSH_RC"]))
    remote = args[-1]
    if "readlink -f /run/current-system" in remote:
        if "-pre" in remote:
            print(os.environ["MOCK_PRE_STORE"])
        elif "-post" in remote:
            print(os.environ.get("MOCK_POST_STORE", os.environ["PQC_STORE_ROOT"] + "/candidate-system"))
elif name == "jq":
    print('{"name":"migration-lock","deployed":"blocked"}')
elif name == "remote-activation-ssh":
    joined = " ".join(args)
    if "systemd-run" in joined and int(os.environ.get("MOCK_START_RC", "0")) != 0:
        sys.exit(int(os.environ["MOCK_START_RC"]))
    if "cat -- " in joined:
        rc_path = next(part for arg in args for part in arg.split()
                       if part.startswith("/run/hefe-deploy-") and part.endswith(".rc"))
        modes = json.loads(os.environ.get("MOCK_REMOTE_RC_MAP", "{}"))
        mode = modes.get(rc_path, os.environ.get("MOCK_REMOTE_RC_MODE", "missing"))
        if mode == "zero":
            print("0")
        elif mode == "failure":
            print("1")
        # Missing simulates a collected unit with no persisted rc file.
    sys.exit(0)
'''


class TemporaryCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name).resolve()


def write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def evidence_record(run_id, kind, *, restored=None, observed_at=None, malformed=None):
    value = {
        "schemaVersion": 1,
        "kind": kind,
        "runId": run_id,
        "target": "demo01",
        "result": "pass",
        "checks": [{
            "name": "fresh-session-check",
            "status": "pass",
            "session": "fresh",
            "observedAt": observed_at or datetime.now(timezone.utc).isoformat(),
            "resultSanitized": "offline synthetic verification",
        }],
    }
    if restored is not None:
        value["restoredClosure"] = restored
    if malformed:
        value.update(malformed)
    return value


class ControlledRunnerTests(TemporaryCase):
    def setUp(self):
        super().setUp()
        self.source = self.dir / "origin-with-arbitrary-worktree-state"
        self.archive = self.dir / "approved-archive-fixture"
        for tree in (self.source, self.archive):
            (tree / "ops/tests/pqc").mkdir(parents=True)
            (tree / "third_party/npins").mkdir(parents=True)
            (tree / "ops/tests/pqc/targets.json").write_bytes(
                (ROOT / "ops/tests/pqc/targets.json").read_bytes()
            )
            (tree / "third_party/npins/sources.json").write_text("{}\n")
        self.pin = hashlib.sha256(
            (self.archive / "third_party/npins/sources.json").read_bytes()
        ).hexdigest()
        self.state = self.dir / "state"
        self.hold = self.state / "pqc-migration-hold.json"
        self.lock = self.state / "pqc-fleet-run.lock"
        self.store = (self.dir / "store").resolve()
        self.store.mkdir()
        self.previous = self.store / "previous-system"
        self.previous.mkdir()
        self.mock_log = self.dir / "mock.jsonl"
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        for name in ("git", "nix-build", "nix-instantiate", "ssh", "jq", "scp"):
            write_executable(self.bin / name, MOCK_COMMAND)
        self.probe = self.dir / "probe"
        # A passing executable also writes structured fresh-session evidence;
        # a nonzero status or missing file deliberately fails the controller.
        self.probe.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            'from datetime import datetime, timezone\n'
            'with open(os.environ["MOCK_LOG"], "a", encoding="utf-8") as handle:\n'
            '    handle.write(json.dumps({"command":"probe","args":[],"cwd":os.getcwd()})+"\\n")\n'
            'rc = int(os.environ.get("MOCK_PROBE_RC", "0"))\n'
            'if rc == 0 and os.environ.get("MOCK_PROBE_WRITE", "yes") == "yes":\n'
            '    session = [] if os.environ.get("MOCK_SESSION_LIST") else "fresh"\n'
            '    observed = "2000-01-01T00:00:00+00:00" if os.environ.get("MOCK_PROBE_STALE") else datetime.now(timezone.utc).isoformat()\n'
            '    evidence = {"schemaVersion":1,"kind":os.environ.get("MOCK_PROBE_KIND","activation-probe"),\n'
            '        "runId":os.environ["PQC_RUN_ID"],"target":os.environ["PQC_TARGET"],"result":"pass","checks":[{\n'
            '            "name":"fresh-session","status":"pass","session":session,\n'
            '            "observedAt":observed,"resultSanitized":"offline synthetic fresh check"}]}\n'
            '    with open(os.path.join(os.environ["PQC_RUN_DIR"], "probe-result.json"), "w") as handle:\n'
            '        json.dump(evidence, handle)\n'
            'sys.exit(rc)\n', encoding="utf-8")
        self.probe.chmod(0o755)
        self.known_hosts = self.dir / 'synthetic-known-hosts'
        self.known_hosts.write_text('# Synthetic placeholder for option tests; not a real trust store.\n')
        self.identity_file = self.dir / 'synthetic-identity'
        self.identity_file.write_text('Synthetic non-secret fixture; not a real private key.\n')
        self.runtime = self.dir / 'test-controller-runtime'
        self.runtime.mkdir()
        self.controller_entrypoint = self.runtime / 'test_controller_main.py'
        self.controller_entrypoint.write_text(
            'import importlib.util, os, sys\n'
            'from pathlib import Path\n'
            'src = os.environ["PQC_TEST_CONTROLLER_SRC"]\n'
            'spec = importlib.util.spec_from_file_location("pqc_test_runtime", src)\n'
            'module = importlib.util.module_from_spec(spec)\n'
            'spec.loader.exec_module(module)\n'
            'module.platform.node = lambda: os.environ.get("MOCK_CONTROLLER_HOST", "lampadas")\n'
            'def install_namespace(self, canonical):\n'
            '    # Test-only filesystem substitute, supplied before main() runs.\n'
            '    state = Path(os.environ["PQC_STATE_DIR"])\n'
            '    self.state = state\n'
            '    self.hold = state / "pqc-migration-hold.json"\n'
            '    self.run_lock = state / "pqc-fleet-run.lock"\n'
            'module.Controller.install_lock_namespace = install_namespace\n'
            'if os.environ.get("MOCK_LOCK_NAMESPACE_DRIFT"):\n'
            '    module.Controller.production_lock_namespace = lambda self: {\n'
            '        "state": "/tmp/different-fleet",\n'
            '        "hold": "/tmp/different-fleet/pqc-migration-hold.json",\n'
            '        "runLock": "/tmp/different-fleet/pqc-fleet-run.lock",\n'
            '    }\n'
            'raise SystemExit(module.main())\n',
            encoding='utf-8',
        )
        self.env = os.environ.copy()
        self.env.update({
            "PATH": str(self.bin) + os.pathsep + self.env["PATH"],
            "PYTHONPATH": str(self.runtime) + os.pathsep + self.env.get("PYTHONPATH", ""),
            "PQC_TEST_CONTROLLER_SRC": str(RUNNER),
            "MOCK_CONTROLLER_HOST": "lampadas",
            "MOCK_HEAD": REVISION,
            "MOCK_ARCHIVE_ROOT": str(self.archive),
            "MOCK_LOG": str(self.mock_log),
            "PQC_STATE_DIR": str(self.state),
            "PQC_STORE_ROOT": str(self.store),
            "MOCK_PRE_STORE": str(self.previous),
            "MOCK_POST_STORE": str(self.store / "candidate-system"),
            "MOCK_DEPLOY_RC": "0",
            "MOCK_PROBE_RC": "0",
        })
        self.counter = 0

    def args(self, mode="build", run_id=None, approval=None):
        self.counter += 1
        run_id = run_id or f"test-{self.counter}"
        result = [sys.executable, str(self.controller_entrypoint), "--mode", mode, "--run-id", run_id]
        if mode != "release":
            result += [
                "--source", str(self.source), "--target", "demo01",
                "--revision", REVISION, "--pin-sha256", self.pin,
            ]
        if mode == "activate":
            result += ["--probe", str(self.probe)]
        if approval:
            result += ["--approval", str(approval)]
        return result

    def run_controller(self, args, **updates):
        env = self.env.copy()
        env.update(updates)
        return subprocess.run(args, text=True, capture_output=True, env=env, check=False)

    def approval(self, run_id, action="activate", decision=None):
        value = {
            "action": action,
            "runId": run_id,
            "target": "demo01",
            "revision": REVISION,
            "pinSha256": self.pin,
            "approvedBy": "repository owner",
            "reference": "offline test fixture",
            "allowTargetWrites": True,
            "allowOtherTargets": False,
            "allowSharedLockRemovalDuringFailure": False,
            "trustedDeployment": {
                "mode": "WP10-STRICT-TRUST-V1",
                "controllerHost": "lampadas",
                "canaryHost": "demo01",
                "knownHosts": str(self.known_hosts),
                "identityFile": str(self.identity_file),
            },
        }
        if decision is not None:
            value["decision"] = decision
        path = self.dir / f"approval-{run_id}-{action}-{self.counter}.json"
        path.write_text(json.dumps(value))
        return path

    def mock_commands(self):
        if not self.mock_log.exists():
            return []
        return [json.loads(line) for line in self.mock_log.read_text().splitlines()]

    def test_build_only_uses_archive_and_releases_lock_without_mutation(self):
        (self.source / "ignored-secret-do-not-use.nix").write_text("not part of archive")
        result = self.run_controller(self.args())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertFalse(self.hold.exists())
        self.assertFalse(self.lock.exists())
        commands = self.mock_commands()
        builds = [entry for entry in commands if entry["command"] == "nix-build"]
        self.assertEqual(len(builds), 1)
        self.assertIn("ops.nixos.demo01.toplevel", builds[0]["args"])
        self.assertIn("approved-source", builds[0]["cwd"])
        self.assertNotIn("origin-with-arbitrary-worktree-state", builds[0]["cwd"])
        self.assertFalse(any(entry["command"] in {"deploy-driver", "ssh", "probe"} for entry in commands))
        outcome = json.loads((self.state / "pqc-runs/test-1/result.json").read_text())
        self.assertEqual(outcome["closures"]["approved"], str(self.store / "candidate-system"))

    def test_archive_rejects_escaping_symlink(self):
        outside = self.dir / "outside"
        outside.write_text("synthetic outside fixture")
        (self.archive / "escape").symlink_to(outside)
        result = self.run_controller(self.args())
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(entry["command"] == "nix-build" for entry in self.mock_commands()))

    def test_head_or_pin_drift_fails(self):
        wrong_head = self.run_controller(self.args(), MOCK_HEAD="b" * 40)
        self.assertNotEqual(wrong_head.returncode, 0)
        self.assertIn("HEAD drift", wrong_head.stderr)
        args = self.args()
        args[args.index(self.pin)] = "0" * 64
        wrong_pin = self.run_controller(args)
        self.assertNotEqual(wrong_pin.returncode, 0)
        self.assertIn("npins digest drift", wrong_pin.stderr)

    def test_existing_malformed_expired_and_dangling_holds_fail_closed(self):
        self.state.mkdir()
        self.hold.write_text("not JSON")
        malformed = self.run_controller(self.args())
        self.assertNotEqual(malformed.returncode, 0)
        self.hold.write_text(json.dumps({"expiresAt": "2000-01-01T00:00:00Z"}))
        expired = self.run_controller(self.args())
        self.assertNotEqual(expired.returncode, 0)
        self.assertIn("stale migration hold", expired.stderr)
        self.hold.unlink()
        self.hold.symlink_to(self.dir / "does-not-exist")
        dangling = self.run_controller(self.args())
        self.assertNotEqual(dangling.returncode, 0)
        self.assertFalse(any(entry["command"] == "nix-build" for entry in self.mock_commands()))

    def test_existing_run_lock_blocks_new_runner(self):
        self.lock.mkdir(parents=True)
        (self.lock / "owner").write_text("other-runner\n")
        result = self.run_controller(self.args())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.lock / "owner").read_text(), "other-runner\n")

    def test_non_allowlisted_target_fails_before_build_or_deploy(self):
        args = self.args()
        args[args.index("demo01")] = "all"
        result = self.run_controller(args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not uniquely allowlisted", result.stderr)
        self.assertFalse(any(entry["command"] in {"nix-build", "deploy-driver", "ssh"} for entry in self.mock_commands()))

    def test_activation_uses_snapshot_cwd_exact_closures_probe_and_hold(self):
        run_id = "activate-pass"
        result = self.run_controller(self.args("activate", run_id, self.approval(run_id)))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(self.hold.exists())
        self.assertFalse(self.lock.exists())
        commands = self.mock_commands()
        builds = [entry for entry in commands if entry["command"] == "nix-build"]
        self.assertEqual(len(builds), 2)
        driver = next(entry for entry in commands if entry["command"] == "deploy-driver")
        self.assertIn("approved-source", driver["cwd"])
        self.assertNotIn("origin-with-arbitrary-worktree-state", driver["cwd"])
        self.assertEqual(driver["trust"], {
            "PQC_TRUST_MODE": "WP10-STRICT-TRUST-V1",
            "PQC_CANARY_HOST": "demo01",
            "PQC_SSH_KNOWN_HOSTS": str(self.known_hosts),
            "PQC_SSH_IDENTITY_FILE": str(self.identity_file),
        })
        retention = [entry for entry in commands if entry["command"] == "ssh"]
        self.assertEqual(len(retention), 2)
        self.assertIn("test ! -e", retention[0]["args"][-1])
        self.assertNotIn("ln -sfn", retention[0]["args"][-1])
        self.assertIn("pre", retention[0]["args"][-1])
        self.assertIn("post", retention[1]["args"][-1])
        for call in retention:
            rendered = " ".join(call["args"])
            self.assertIn("StrictHostKeyChecking=yes", rendered)
            self.assertNotIn("StrictHostKeyChecking=accept-new", rendered)
            self.assertNotIn("ProxyJump=root@", rendered)
            self.assertIn("ProxyJump=none", rendered)
            self.assertIn("ProxyCommand=ssh", rendered)
            self.assertIn("-W %h:%p", rendered)
            self.assertIn("GlobalKnownHostsFile=/dev/null", rendered)
            self.assertIn("ControlMaster=no", rendered)
            self.assertIn("ControlPath=none", rendered)
            self.assertIn("IdentityAgent=none", rendered)
            self.assertIn(f"UserKnownHostsFile={self.known_hosts}", rendered)
            self.assertIn(f"IdentityFile={self.identity_file}", rendered)
        self.assertTrue(any(entry["command"] == "probe" for entry in commands))
        outcome = json.loads((self.state / f"pqc-runs/{run_id}/result.json").read_text())
        self.assertEqual(outcome["closures"]["pre"], str(self.previous))
        self.assertEqual(outcome["closures"]["post"], str(self.store / "candidate-system"))
        self.assertEqual(outcome["probeEvidence"], "probe-result.json")

    def test_wrong_activated_closure_fails_before_probe(self):
        run_id = "wrong-closure"
        result = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)),
            MOCK_POST_STORE=str(self.previous),
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("activated closure mismatch", result.stderr)
        self.assertFalse(any(entry["command"] == "probe" for entry in self.mock_commands()))
        self.assertTrue(self.hold.exists())

    def test_probe_failure_retains_hold_after_closure_evidence(self):
        run_id = "activate-probe-fail"
        result = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)), MOCK_PROBE_RC="7"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.hold.exists())
        retention = [entry for entry in self.mock_commands() if entry["command"] == "ssh"]
        self.assertEqual(len(retention), 2)
        self.assertIn("FAIL-CLOSED", result.stderr)

    def test_zero_exit_without_probe_evidence_is_failure(self):
        run_id = "missing-probe-evidence"
        result = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)), MOCK_PROBE_WRITE="no"
        )
        self.assertNotEqual(result.returncode, 0)
        outcome = json.loads((self.state / f"pqc-runs/{run_id}/result.json").read_text())
        self.assertEqual(outcome["result"], "fail")
        self.assertTrue(self.hold.exists())

    def test_malformed_or_stale_probe_fails_cleanly_and_releases_run_lock(self):
        for label, updates in (
            ("malformed", {"MOCK_SESSION_LIST": "1"}),
            ("stale", {"MOCK_PROBE_STALE": "1"}),
        ):
            with self.subTest(case=label):
                # Each subtest gets a clean controller state while reusing fixtures.
                if self.hold.exists():
                    self.hold.unlink()
                run_id = f"probe-{label}"
                result = self.run_controller(
                    self.args("activate", run_id, self.approval(run_id)), **updates
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(self.hold.exists())
                self.assertFalse(self.lock.exists())
                outcome = json.loads((self.state / f"pqc-runs/{run_id}/result.json").read_text())
                self.assertEqual(outcome["result"], "fail")

    def test_deploy_failure_retains_hold_and_never_probes(self):
        run_id = "activate-deploy-fail"
        result = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)), MOCK_DEPLOY_RC="8"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.hold.exists())
        self.assertFalse(any(entry["command"] == "probe" for entry in self.mock_commands()))

    def test_activation_requires_matching_approval(self):
        approval = self.approval("intended-run")
        result = self.run_controller(self.args("activate", "other-run", approval))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.hold.exists())
        self.assertFalse(any(entry["command"] == "deploy-driver" for entry in self.mock_commands()))

    def test_activation_requires_authorized_trust_metadata(self):
        cases = (
            ("missing-trust", lambda value: value.pop("trustedDeployment")),
            ("target-writes-false", lambda value: value.update({"allowTargetWrites": False})),
            ("other-host", lambda value: value["trustedDeployment"].update({"canaryHost": "naraj"})),
            ("wrong-controller", lambda value: value["trustedDeployment"].update({"controllerHost": "caladan"})),
            ("draft-no-authority", lambda value: value.update({"status": "DRAFT-NO-AUTHORITY"})),
            ("missing-known-hosts", lambda value: value["trustedDeployment"].update({"knownHosts": str(self.dir / "missing")})),
        )
        for index, (label, mutate) in enumerate(cases):
            with self.subTest(case=label):
                run_id = f"trust-reject-{index}"
                path = self.approval(run_id)
                value = json.loads(path.read_text())
                mutate(value)
                path.write_text(json.dumps(value))
                result = self.run_controller(self.args("activate", run_id, path))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.hold.exists())
                self.assertFalse(any(
                    entry["command"] in {"deploy-driver", "ssh"}
                    for entry in self.mock_commands()
                ))

    def test_activation_checks_actual_controller_and_canonical_lock_scope(self):
        cases = (
            ("actual-host", {"MOCK_CONTROLLER_HOST": "caladan"}, (), "actual controller"),
            ("lock-namespace", {"MOCK_LOCK_NAMESPACE_DRIFT": "1"}, (), "lock namespace"),
            ("custom-run-dir", {}, ("--run-dir", str(self.dir / "outside")), "run directory"),
        )
        for index, (label, updates, suffix, diagnostic) in enumerate(cases):
            with self.subTest(case=label):
                run_id = f"scope-reject-{index}"
                result = self.run_controller(
                    self.args("activate", run_id, self.approval(run_id)) + list(suffix),
                    **updates,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)
                self.assertFalse(self.hold.exists())
                self.assertFalse(self.lock.exists())
                self.assertFalse(any(
                    entry["command"] in {"deploy-driver", "ssh"}
                    for entry in self.mock_commands()
                ))

    def test_observation_release_requires_pass_and_persists_record(self):
        run_id = "release-pass"
        passed = self.run_controller(self.args("activate", run_id, self.approval(run_id)))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        approval = self.approval(run_id, "release", "observation-complete")
        command = [
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ]
        released = self.run_controller(command)
        self.assertEqual(released.returncode, 0, released.stderr)
        self.assertFalse(self.hold.exists())
        result = json.loads((self.state / f"pqc-runs/{run_id}/result.json").read_text())
        self.assertFalse(result["holdRetained"])
        self.assertEqual(result["releaseDecision"], "observation-complete")
        self.assertTrue((self.state / f"pqc-runs/{run_id}/release.json").is_file())
        retry = self.run_controller(command)
        self.assertEqual(retry.returncode, 0, retry.stderr)

    def test_failed_activation_cannot_get_observation_release(self):
        run_id = "release-failed"
        failed = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)), MOCK_PROBE_RC="1"
        )
        self.assertNotEqual(failed.returncode, 0)
        approval = self.approval(run_id, "release", "observation-complete")
        released = self.run_controller([
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ])
        self.assertNotEqual(released.returncode, 0)
        self.assertTrue(self.hold.exists())

    def test_failed_activation_can_release_only_after_rollback_evidence(self):
        run_id = "failed-then-rolled-back"
        failed = self.run_controller(
            self.args("activate", run_id, self.approval(run_id)), MOCK_PROBE_RC="1"
        )
        self.assertNotEqual(failed.returncode, 0)
        approval = self.approval(run_id, "release", "rollback-complete")
        command = [
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ]
        rejected = self.run_controller(command)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertTrue(self.hold.exists())
        evidence = evidence_record(
            run_id, "rollback-verification", restored=str(self.previous)
        )
        (self.state / f"pqc-runs/{run_id}/rollback-result.json").write_text(json.dumps(evidence))
        released = self.run_controller(command)
        self.assertEqual(released.returncode, 0, released.stderr)
        self.assertFalse(self.hold.exists())

    def test_rollback_rejects_copied_activation_evidence(self):
        run_id = "rollback-release"
        passed = self.run_controller(self.args("activate", run_id, self.approval(run_id)))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        approval = self.approval(run_id, "release", "rollback-complete")
        command = [
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ]
        rejected = self.run_controller(command)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertTrue(self.hold.exists())
        run_dir = self.state / "pqc-runs" / run_id
        shutil.copyfile(run_dir / "probe-result.json", run_dir / "rollback-result.json")
        copied = self.run_controller(command)
        self.assertNotEqual(copied.returncode, 0)
        self.assertTrue(self.hold.exists())
        (run_dir / "rollback-result.json").write_text(json.dumps(evidence_record(
            run_id, "rollback-verification", restored=str(self.previous)
        )))
        released = self.run_controller(command)
        self.assertEqual(released.returncode, 0, released.stderr)
        self.assertFalse(self.hold.exists())

    def test_concurrent_releases_cannot_create_conflicting_evidence(self):
        run_id = "concurrent-release"
        passed = self.run_controller(self.args("activate", run_id, self.approval(run_id)))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        run_dir = self.state / "pqc-runs" / run_id
        (run_dir / "rollback-result.json").write_text(json.dumps(evidence_record(
            run_id, "rollback-verification", restored=str(self.previous)
        )))
        observation = self.approval(run_id, "release", "observation-complete")
        rollback = self.approval(run_id, "release", "rollback-complete")
        commands = [[
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ] for approval in (observation, rollback)]
        processes = [
            subprocess.Popen(
                command, env=self.env, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            for command in commands
        ]
        outcomes = [process.communicate(timeout=15) + (process.returncode,) for process in processes]
        return_codes = [outcome[2] for outcome in outcomes]
        self.assertEqual(sorted(code == 0 for code in return_codes), [False, True], outcomes)
        release = json.loads((run_dir / "release.json").read_text())
        result = json.loads((run_dir / "result.json").read_text())
        self.assertEqual(release["decision"], result["releaseDecision"])
        self.assertFalse(self.lock.exists())

    def test_release_rejects_unverified_decision_and_keeps_hold(self):
        run_id = "release-reject"
        passed = self.run_controller(self.args("activate", run_id, self.approval(run_id)))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        approval = self.approval(run_id, "release", "assume-it-is-fine")
        released = self.run_controller([
            sys.executable, str(self.controller_entrypoint), "--mode", "release",
            "--run-id", run_id, "--approval", str(approval),
        ])
        self.assertNotEqual(released.returncode, 0)
        self.assertIn("release requires decision", released.stderr)
        self.assertTrue(self.hold.exists())


class ShellSafetyTests(TemporaryCase):
    def test_shared_lock_supports_normal_and_dangling_hold_cases(self):
        state = self.dir / "state"
        env = os.environ.copy()
        env["STATE"] = str(state)
        clear = subprocess.run([
            "bash", "-c",
            f'set -eu; source "{CONTROL_LIB}"; fleet_migration_acquire_run test-owner; '
            'fleet_migration_run_active; fleet_migration_release_run; ! fleet_migration_any_active',
        ], env=env, text=True, capture_output=True)
        self.assertEqual(clear.returncode, 0, clear.stderr)
        state.mkdir(exist_ok=True)
        hold = state / "pqc-migration-hold.json"
        for malformed in (False, True):
            with self.subTest(dangling=malformed):
                if malformed:
                    hold.symlink_to(self.dir / "missing")
                else:
                    hold.write_text("malformed")
                blocked = subprocess.run([
                    "bash", "-c",
                    f'source "{CONTROL_LIB}"; if fleet_migration_acquire_run nightly; then exit 2; '
                    'else fleet_migration_reason; fi',
                ], env=env, text=True, capture_output=True)
                self.assertEqual(blocked.returncode, 0, blocked.stderr)
                self.assertIn("controlled migration hold", blocked.stdout)
                hold.unlink()

    def test_activation_helper_fails_on_collected_missing_and_nonzero_rc(self):
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        write_executable(self.bin / "remote-activation-ssh", MOCK_COMMAND)
        for mode, expected in (("missing", 1), ("failure", 1), ("zero", 0)):
            with self.subTest(mode=mode):
                env = os.environ.copy()
                env["MOCK_REMOTE_RC_MODE"] = mode
                result = subprocess.run([
                    "bash", "-c",
                    f'set -u; ssh() {{ "{self.bin / "remote-activation-ssh"}" "$@"; }}; '
                    f'source "{ACTIVATION_HELPER}"; '
                    'HEFE_ACTIVATION_ATTEMPTS=2 HEFE_ACTIVATION_SLEEP_SECONDS=0 '
                    'wait_remote_activation test-target',
                ], env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_unique_activation_start_and_status_do_not_cross_runs(self):
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        write_executable(self.bin / "remote-activation-ssh", MOCK_COMMAND)
        mapping = {
            "/run/hefe-deploy-run-A.rc": "zero",
            "/run/hefe-deploy-run-B.rc": "failure",
        }
        env = os.environ.copy()
        env["MOCK_REMOTE_RC_MAP"] = json.dumps(mapping)
        base = (
            f'set -u; ssh() {{ "{self.bin / "remote-activation-ssh"}" "$@"; }}; '
            f'source "{ACTIVATION_HELPER}"; '
            'HEFE_ACTIVATION_ATTEMPTS=1 HEFE_ACTIVATION_SLEEP_SECONDS=0; '
        )
        run_a = subprocess.run([
            "bash", "-c", base + 'start_remote_activation test-target run-A && '
            'wait_remote_activation test-target "$HEFE_ACTIVATION_RC" "$HEFE_ACTIVATION_UNIT"',
        ], env=env, text=True, capture_output=True)
        self.assertEqual(run_a.returncode, 0, run_a.stdout + run_a.stderr)
        run_b = subprocess.run([
            "bash", "-c", base + 'start_remote_activation test-target run-B && '
            'wait_remote_activation test-target "$HEFE_ACTIVATION_RC" "$HEFE_ACTIVATION_UNIT"',
        ], env=env, text=True, capture_output=True)
        self.assertNotEqual(run_b.returncode, 0)
        startup = subprocess.run([
            "bash", "-c", base + 'start_remote_activation test-target run-C',
        ], env={**env, "MOCK_START_RC": "1"}, text=True, capture_output=True)
        self.assertNotEqual(startup.returncode, 0)

    def test_bmc_uses_unique_persisted_status_not_collected_query(self):
        text = (ROOT / "ops/nixos.nix").read_text()
        bmc = text.split("bmcDeployScript =", 1)[1].split("# ── Per-type conf builders", 1)[0]
        self.assertIn("start_remote_activation root@", bmc)
        self.assertIn("wait_remote_activation root@", bmc)
        self.assertIn("HEFE_ACTIVATION_RC", bmc)
        self.assertNotIn("systemctl show", bmc)
        self.assertNotIn("systemctl is-active", bmc)

    def test_python_and_shell_share_the_same_run_lock(self):
        fixture = ControlledRunnerTests(methodName="test_build_only_uses_archive_and_releases_lock_without_mutation")
        fixture.setUp()
        self.addCleanup(fixture.temp.cleanup)
        args = fixture.args()
        process = subprocess.Popen(
            args,
            env={**fixture.env, "MOCK_BUILD_DELAY": "2"},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 5
            while not fixture.lock.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(fixture.lock.exists(), "controller did not acquire run lock")
            blocked = subprocess.run([
                "bash", "-c",
                f'source "{CONTROL_LIB}"; fleet_migration_acquire_run shell-racer',
            ], env={**fixture.env, "STATE": str(fixture.state)}, text=True, capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
        finally:
            stdout, stderr = process.communicate(timeout=15)
        self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertFalse(fixture.lock.exists())

    def test_blocked_nightly_scripts_make_no_nix_or_remote_calls(self):
        state = self.dir / "nightly-state"
        state.mkdir()
        (state / "pqc-migration-hold.json").write_text("malformed hold")
        mock_log = self.dir / "nightly-calls.jsonl"
        bin_dir = self.dir / "nightly-bin"
        bin_dir.mkdir()
        for name in ("nix-build", "ssh", "scp", "git", "npins"):
            write_executable(bin_dir / name, MOCK_COMMAND)
        env = os.environ.copy()
        env.update({
            "STATE": str(state),
            "FLEET_MEDANO": "test-only-invalid",
            "FLEET_CHECKOUT": str(self.dir / "missing-checkout"),
            "FLEET_MIGRATION_CONTROL_LIB": str(CONTROL_LIB),
            "MOCK_LOG": str(mock_log),
            "MOCK_ARCHIVE_ROOT": str(self.dir),
            "PATH": str(bin_dir) + os.pathsep + env["PATH"],
        })
        for script in (UPGRADE, SELF_UPGRADE):
            with self.subTest(script=script.name):
                result = subprocess.run(["bash", str(script)], env=env, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("SKIPPED", result.stdout + result.stderr)
        self.assertFalse(mock_log.exists(), "blocked nightly invoked a mocked build/remote/git command")

    def test_unblocked_self_upgrade_retains_default_build_deploy_behavior(self):
        state = self.dir / "self-state"
        checkout = self.dir / "self-checkout"
        checkout.mkdir()
        state.mkdir()
        mock_log = self.dir / "self-calls.jsonl"
        bin_dir = self.dir / "self-bin"
        bin_dir.mkdir()
        for name in ("nix-build", "ssh", "scp", "git"):
            write_executable(bin_dir / name, MOCK_COMMAND)
        env = os.environ.copy()
        env.update({
            "STATE": str(state),
            "FLEET_CHECKOUT": str(checkout),
            "FLEET_MIGRATION_CONTROL_LIB": str(CONTROL_LIB),
            "MOCK_LOG": str(mock_log),
            "MOCK_ARCHIVE_ROOT": str(self.dir),
            "PQC_STORE_ROOT": str(self.dir / "store"),
            "PATH": str(bin_dir) + os.pathsep + env["PATH"],
        })
        result = subprocess.run(["bash", str(SELF_UPGRADE)], env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in mock_log.read_text().splitlines()]
        self.assertTrue(any(call["command"] == "nix-build" for call in calls))
        self.assertTrue(any(call["command"] == "deploy-driver" for call in calls))
        self.assertFalse((state / "pqc-fleet-run.lock").exists())


if __name__ == "__main__":
    unittest.main()
