#!/usr/bin/env python3

import json
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[3]
NO_BUILD = ["--option", "builders", "", "--option", "substitute", "false"]
GROUP_LINE = 'ssl_conf_command Groups "X25519MLKEM768:X25519:P-256:P-384";'


def nix(expression: str, *, raw: bool = False) -> str:
    command = [
        "nix-instantiate", "--eval", "--strict", "--show-trace", "--read-write-mode",
        "--system", "x86_64-linux", *NO_BUILD, "-E", expression,
    ]
    if raw:
        command.insert(2, "--raw")
    else:
        command.append("--json")
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=True)
    return result.stdout.strip()


def synthetic_driver(variant: str) -> str:
    output = nix(
        'let h = import ./. { localSystem = "x86_64-linux"; }; '
        f'cfg = import ./ops/tests/pqc/scope-evaluation.nix {{ inherit h; variant = "{variant}"; }}; '
        'in (import ./ops/tests/pqc/nginx-derivation.nix { inherit h; evaluatedConfig = cfg; }).drvPath',
        raw=True,
    )
    return output


def real_naraj_driver() -> str:
    return nix(
        'let h = import ./. { localSystem = "x86_64-linux"; }; '
        'in (import ./ops/tests/pqc/nginx-derivation.nix { '
        'inherit h; evaluatedConfig = h.ops.nixos.naraj.config; }).drvPath',
        raw=True,
    )


def derivation_text(path: str) -> str:
    result = subprocess.run(
        ["nix", "derivation", "show", *NO_BUILD, path],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    document = json.loads(result.stdout)
    texts = [
        value.get("structuredAttrs", {}).get("text")
        or value.get("env", {}).get("text")
        for value in document["derivations"].values()
    ]
    text = next((candidate for candidate in texts if candidate), None)
    if text is None:
        raise AssertionError(f"nginx derivation {path} has no generated text attribute")
    return text


def server_block(text: str, hostname: str) -> str:
    blocks = re.findall(r"(?ms)^server \{\n(.*?)^\}\n", text)
    matches = [
        block for block in blocks
        if re.search(rf"(?m)^\s*server_name\s+[^;]*\b{re.escape(hostname)}\b[^;]*;", block)
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one server block for {hostname}, got {len(matches)}")
    return matches[0]


def stream_block(text: str) -> str:
    match = re.search(r"(?ms)^stream \{\n(.*?)^\}\n", text)
    if match is None:
        raise AssertionError("generated config has no stream block")
    return match.group(1)


class RenderedNginxScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {
            variant: derivation_text(synthetic_driver(variant))
            for variant in ("baseline", "http", "stream")
        }
        cls.naraj = derivation_text(real_naraj_driver())

    def test_real_naraj_group_is_global_http_not_stream(self):
        self.assertEqual(stream_block(self.naraj).count("ssl_conf_command"), 0)
        self.assertEqual(self.naraj.count(GROUP_LINE), 1)

    def test_baseline_has_only_global_group_and_no_per_vhost_leak(self):
        text = self.texts["baseline"]
        self.assertEqual(text.count(GROUP_LINE), 1)
        self.assertEqual(server_block(text, "one.test").count("ssl_conf_command"), 0)
        self.assertEqual(server_block(text, "sibling.test").count("ssl_conf_command"), 0)
        self.assertEqual(stream_block(text).count("ssl_conf_command"), 0)

    def test_http_adapter_changes_only_selected_vhost(self):
        text = self.texts["http"]
        baseline = self.texts["baseline"]
        self.assertEqual(text.count(GROUP_LINE), baseline.count(GROUP_LINE) + 1)
        self.assertEqual(server_block(text, "one.test").count(GROUP_LINE), 1)
        self.assertEqual(server_block(text, "sibling.test").count("ssl_conf_command"), 0)
        self.assertEqual(stream_block(text).count("ssl_conf_command"), 0)

    def test_stream_adapter_does_not_change_http_vhosts(self):
        text = self.texts["stream"]
        self.assertEqual(stream_block(text).count(GROUP_LINE), 1)
        self.assertEqual(server_block(text, "one.test").count("ssl_conf_command"), 0)
        self.assertEqual(server_block(text, "sibling.test").count("ssl_conf_command"), 0)
        self.assertEqual(text.count(GROUP_LINE), self.texts["baseline"].count(GROUP_LINE) + 1)

    def test_ssh_v0_exactly_matches_evaluated_demo01_baseline(self):
        actual = nix(
            'let h = import ./. { localSystem = "x86_64-linux"; }; '
            'in h.ops.nixos.demo01.config.services.openssh.settings.KexAlgorithms'
        )
        scoped = nix(
            'let h = import ./. { localSystem = "x86_64-linux"; }; '
            'cfg = import ./ops/tests/pqc/scope-evaluation.nix { inherit h; variant = "ssh-v0"; }; '
            'in cfg.services.openssh.settings.KexAlgorithms'
        )
        self.assertEqual(json.loads(scoped), json.loads(actual))
        self.assertEqual(json.loads(actual)[0], "mlkem768x25519-sha256")


if __name__ == "__main__":
    unittest.main()
