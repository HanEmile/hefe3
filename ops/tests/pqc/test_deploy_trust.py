#!/usr/bin/env python3

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / "ops/modules/pqc-deploy-trust.sh"
ORIGINAL = "-o ProxyJump=root@medano -o StrictHostKeyChecking=accept-new"
NO_BUILD = ["--option", "builders", "", "--option", "substitute", "false"]
MOCK_SSH = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
args = sys.argv[1:]
record = {"args": args, "hop": "forward" if "-W" in args else "outbound"}
with open(os.environ["MOCK_SSH_LOG"], "a", encoding="utf-8") as h:
    h.write(json.dumps(record) + "\n")
# Simulate OpenSSH's ProxyCommand process, never a network endpoint. The
# expanded argument is exactly what Nix parsed from NIX_SSHOPTS.
for arg in args:
    if arg.startswith("ProxyCommand=") and arg != "ProxyCommand=none":
        proxy = arg.split("=", 1)[1]
        subprocess.run(proxy, shell=True, check=False)
        break
sys.exit(0)
'''


def option_map(args):
    """Read the first value for an option (OpenSSH's precedence rule)."""
    options = {}
    for key, value in zip(args, args[1:]):
        if key == "-o":
            name, sep, val = value.partition("=")
            if sep:
                options.setdefault(name, val)
    return options


class DeploymentTrustTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        here = Path(self.temp.name).resolve()
        self.known_hosts = here / "known-hosts-synthetic"
        self.known_hosts.write_text("synthetic public known-host placeholder\n")
        self.identity = here / "identity-synthetic"
        self.identity.write_text("synthetic non-secret identity placeholder\n")

    def call_helper(
        self,
        *,
        mode=None,
        host="demo01",
        jump="medano",
        scope="demo01",
        known_hosts=None,
        identity=None,
    ):
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("PQC_"):
                del env[key]
        env["NIX_SSHOPTS"] = ORIGINAL + " ambient-test-marker"
        env.update({
            "PQC_CANARY_HOST": scope,
            "PQC_SSH_KNOWN_HOSTS": known_hosts if known_hosts is not None else str(self.known_hosts),
            "PQC_SSH_IDENTITY_FILE": identity if identity is not None else str(self.identity),
        })
        if mode is not None:
            env["PQC_TRUST_MODE"] = mode
        command = (
            'set -eu; PQC_SSH_ARGS=(-o ProxyJump=root@medano -o StrictHostKeyChecking=accept-new); '
            'PQC_NIX_SSHOPTS="-o ProxyJump=root@medano -o StrictHostKeyChecking=accept-new"; '
            'source "$1"; pqc_prepare_canary_nix_sshopts "$2" "$3"; '
            'printf "OPTIONS=%s\\nAMBIENT=%s\\nDIRECT_ARGUMENTS_BEGIN\\n" '
            '"$PQC_NIX_SSHOPTS" "$NIX_SSHOPTS"; '
            'mock_ssh() { printf "<%s>\\n" "$@"; }; '
            'mock_ssh "${PQC_SSH_ARGS[@]}" root@direct.test; '
            'printf "DIRECT_ARGUMENTS_END\\n"'
        )
        result = subprocess.run(
            ["bash", "-c", command, "trust-test", str(HELPER), host, jump],
            env=env, text=True, capture_output=True, check=False,
        )
        return result, result.stdout

    def strict_args(self):
        result, output = self.call_helper(mode="WP10-STRICT-TRUST-V1")
        self.assertEqual(result.returncode, 0, result.stderr)
        prefix, direct_output = output.split("DIRECT_ARGUMENTS_BEGIN\n", 1)
        options = prefix.split("OPTIONS=", 1)[1].splitlines()[0]
        args = shlex.split(options)
        direct = [
            line[1:-1]
            for line in direct_output.split("DIRECT_ARGUMENTS_END\n", 1)[0].splitlines()
            if line.startswith("<") and line.endswith(">")
        ]
        self.assertEqual(direct[-1], "root@direct.test")
        self.assertTrue(all("\\" not in arg for arg in direct), direct)
        direct_proxy_values = [
            arg.split("=", 1)[1] for arg in direct if arg.startswith("ProxyCommand=")
        ]
        self.assertEqual(len(direct_proxy_values), 1, direct)
        direct_proxy = shlex.split(direct_proxy_values[0])
        self.assertEqual(direct_proxy[:2], ["ssh", "-F"])
        self.assertEqual(direct[-2:], ["ProxyCommand=" + direct_proxy_values[0], "root@direct.test"])
        self.assertNotIn("ProxyJump=root@", repr(direct))
        self.assertIn("ProxyJump=none", repr(direct))
        self.assertEqual(args[:2], ["-F", "/dev/null"])
        self.assertEqual(direct[:2], ["-F", "/dev/null"])
        proxy = direct_proxy
        outer = option_map(args)
        inner = option_map(proxy)
        expected = {
            "GlobalKnownHostsFile": "/dev/null",
            "UserKnownHostsFile": str(self.known_hosts),
            "StrictHostKeyChecking": "yes",
            "CheckHostIP": "yes",
            "CanonicalizeHostname": "no",
            "ControlMaster": "no",
            "ControlPath": "none",
            "ControlPersist": "no",
            "ProxyJump": "none",
            "BatchMode": "yes",
            "ConnectTimeout": "10",
            "ConnectionAttempts": "1",
            "IdentitiesOnly": "yes",
            "IdentityFile": str(self.identity),
            "IdentityAgent": "none",
            "ClearAllForwardings": "yes",
            "PermitLocalCommand": "no",
            "RequestTTY": "no",
            "HostbasedAuthentication": "no",
            "PreferredAuthentications": "publickey",
            "PasswordAuthentication": "no",
            "KbdInteractiveAuthentication": "no",
            "NumberOfPasswordPrompts": "0",
        }
        for group in (outer, inner):
            for key, value in expected.items():
                self.assertEqual(group.get(key), value, (key, group))
            self.assertNotIn("accept-new", repr(group))
        self.assertNotIn("ProxyJump=root@", " ".join(args))
        self.assertIn("ProxyJump=none", " ".join(args))
        self.assertEqual(proxy[:2], ["ssh", "-F"])
        self.assertEqual(args[:2], ["-F", "/dev/null"])
        self.assertIn("/dev/null", proxy)
        self.assertIn("-W", proxy)
        self.assertIn("%h:%p", proxy)
        self.assertEqual(proxy[-1], "root@medano")
        return args, proxy, expected

    def test_absent_profile_preserves_options_and_ambient_nix_state(self):
        result, output = self.call_helper()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"OPTIONS={ORIGINAL}\n", output)
        self.assertIn(f"AMBIENT={ORIGINAL} ambient-test-marker\n", output)
        self.assertNotIn("export NIX_SSHOPTS", output)

    def test_profile_is_pinned_per_hop_without_ambient_trust(self):
        self.strict_args()

    def test_wrong_host_or_unknown_mode_fails_closed(self):
        for mode, host, scope in (
            ("WP20-OTHER-PROFILE", "demo01", "demo01"),
            ("WP10-STRICT-TRUST-V1", "naraj", "demo01"),
            ("WP10-STRICT-TRUST-V1", "demo01", "naraj"),
            ("WP10-STRICT-TRUST-V1", "naraj", "naraj"),
        ):
            with self.subTest(mode=mode, host=host, scope=scope):
                result, _ = self.call_helper(mode=mode, host=host, scope=scope)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("WP10 deployment configured", result.stdout)

    def test_missing_empty_symlink_or_expansion_paths_fail(self):
        base = Path(self.temp.name).resolve()
        missing = str(base / "absent")
        symlink = base / "known-hosts-link"
        symlink.symlink_to(self.known_hosts)
        empty = base / "empty"
        empty.write_text("")
        token_dollar = base / "known$hosts"
        token_dollar.write_text("synthetic expansion token fixture\n")
        token_percent = base / "known%hosts"
        token_percent.write_text("synthetic expansion token fixture\n")
        alias_root = base / "trust-alias"
        alias_root.symlink_to(base, target_is_directory=True)
        cases = (
            {"known_hosts": missing},
            {"known_hosts": str(symlink)},
            {"identity": str(symlink)},
            {"identity": str(empty)},
            {"known_hosts": str(token_dollar)},
            {"known_hosts": str(token_percent)},
            {"known_hosts": str(alias_root / self.known_hosts.name)},
        )
        for changes in cases:
            with self.subTest(changes=changes):
                result, output = self.call_helper(mode="WP10-STRICT-TRUST-V1", **changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("ProxyCommand", output)

    def test_nix_parser_preserves_full_options_for_each_hop(self):
        _, _, expected = self.strict_args()
        fake_bin = Path(self.temp.name).resolve() / "mock-nix-ssh"
        fake_bin.mkdir()
        (fake_bin / "ssh").write_text(MOCK_SSH, encoding="utf-8")
        (fake_bin / "ssh").chmod(0o755)
        log = Path(self.temp.name).resolve() / "nix-ssh-calls.jsonl"
        # Keep the exact escaped NIX_SSHOPTS produced by the helper. Do not
        # re-quote or normalize it in this fixture: this tests Nix's parser.
        nix_ssh_options = self.call_helper(mode="WP10-STRICT-TRUST-V1")[1].split(
            "OPTIONS=", 1
        )[1].splitlines()[0]
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("PQC_"):
                del env[key]
        env.update({
            "PATH": str(fake_bin) + os.pathsep + env["PATH"],
            "NIX_SSHOPTS": nix_ssh_options,
            "MOCK_SSH_LOG": str(log),
        })
        # No remote is reachable: mock ssh runs only its ProxyCommand argument.
        subprocess.run(
            ["nix", "copy", "--to", "ssh-ng://placeholder.invalid", "--no-check-sigs", sys.executable],
            env=env, text=True, capture_output=True, timeout=45, check=False,
        )
        records = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertTrue(any(record["hop"] == "outbound" for record in records), records)
        self.assertTrue(any(record["hop"] == "forward" for record in records), records)
        for record in records:
            mapped = option_map(record["args"])
            for key, value in expected.items():
                self.assertEqual(mapped.get(key), value, (key, record))
            self.assertNotIn("ProxyJump=root@", repr(record["args"]))
            self.assertIn("ProxyJump=none", repr(record["args"]))
            self.assertNotIn("StrictHostKeyChecking=accept-new", repr(record["args"]))
            self.assertIn("-F", record["args"])
            self.assertIn("/dev/null", record["args"])
            if record["hop"] == "forward":
                self.assertIn("-W", record["args"])
                self.assertIn("%h:%p", record["args"])
                self.assertEqual(mapped.get("ProxyCommand"), "none")
                self.assertEqual(record["args"][-1], "root@medano")

    def rendered_demo01_text(self):
        command = [
            "nix-instantiate", "--eval", "--raw", "--read-write-mode", "--show-trace",
            "--system", "x86_64-linux", *NO_BUILD,
            "-A", "ops.nixos.demo01.deploy.drvPath",
        ]
        drv = subprocess.check_output(command, cwd=ROOT, text=True).strip()
        shown = subprocess.check_output(
            ["nix", "derivation", "show", *NO_BUILD, drv], cwd=ROOT, text=True
        )
        document = json.loads(shown)
        texts = [
            value.get("structuredAttrs", {}).get("text")
            or value.get("env", {}).get("text", "")
            for value in document["derivations"].values()
        ]
        matches = [text for text in texts if "pqc_prepare_canary_nix_sshopts" in text]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def test_rendered_default_preserves_scoped_options_without_ambient_export(self):
        text = self.rendered_demo01_text()
        self.assertIn('PQC_SSH_ARGS=(-o ProxyJump=root@medano -o StrictHostKeyChecking=accept-new)', text)
        self.assertIn('PQC_NIX_SSHOPTS="-o ProxyJump=root@medano -o StrictHostKeyChecking=accept-new"', text)
        self.assertIn('pqc_prepare_canary_nix_sshopts "demo01" "medano"', text)
        self.assertIn('NIX_SSHOPTS="$PQC_NIX_SSHOPTS"', text)
        self.assertNotIn("export NIX_SSHOPTS", text)
        self.assertNotRegex(text, r'(?m)^\s*NIX_SSHOPTS="[^$]*"\s+\S+/bin/nix copy')
        self.assertNotIn("ssh ${sshOpts}", text)
        self.assertIn('ssh "${PQC_SSH_ARGS[@]}"', text)
        self.assertIn('ssh -o ConnectTimeout=10 "${PQC_SSH_ARGS[@]}"', text)

    def test_both_driver_branches_are_bound_and_no_other_drivers_are_modified(self):
        text = (ROOT / "ops/nixos.nix").read_text()
        self.assertEqual(text.count("builtins.readFile ./modules/pqc-deploy-trust.sh"), 2)
        self.assertNotIn("ssh ${sshOpts} root@${target}", text)
        self.assertNotIn("ssh -o ConnectTimeout=10 ${sshOpts} root@${target}", text)
        scan = text.split("scanScriptFor =", 1)[1].split("deployVmScriptFor =", 1)[0]
        self.assertNotIn("pqc_prepare_canary_nix_sshopts", scan)
        self.assertNotIn("PQC_NIX_SSHOPTS", scan)
        bmc = text.split("bmcDeployScript =", 1)[1].split("# ── Per-type conf builders", 1)[0]
        self.assertNotIn("pqc_prepare_canary_nix_sshopts", bmc)
        self.assertNotIn("PQC_NIX_SSHOPTS", bmc)


if __name__ == "__main__":
    unittest.main()
