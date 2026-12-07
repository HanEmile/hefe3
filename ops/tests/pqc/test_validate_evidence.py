#!/usr/bin/env python3

import copy
from pathlib import Path
import unittest

from validate_evidence import (
    ValidationError,
    load_json,
    validate_manifest,
    validate_targets,
)


HERE = Path(__file__).resolve().parent


class EvidenceValidationTests(unittest.TestCase):
    def setUp(self):
        self.schema = load_json(HERE / "evidence.schema.json")
        self.manifest = load_json(HERE / "run-manifest.template.json")
        self.targets = load_json(HERE / "targets.json")

    def assert_invalid(self, manifest):
        with self.assertRaises(ValidationError):
            validate_manifest(manifest, self.schema)

    def observation(self):
        return {
            "observedAt": "2026-12-06T14:00:00Z",
            "session": "fresh",
            "peerRole": "isolated synthetic client",
            "resultSanitized": "expected test outcome only",
            "approval": {
                "gate": "synthetic-lab",
                "approvedBy": "repository owner",
                "reference": "explicit test fixture",
            },
        }

    def test_template_and_targets_are_valid(self):
        validate_manifest(self.manifest, self.schema)
        validate_targets(self.targets)

    def test_offline_run_cannot_claim_lab_or_runtime_evidence(self):
        entry = self.manifest["entries"][0]
        entry["evidenceClass"] = "L"
        entry["observation"] = self.observation()
        self.assert_invalid(self.manifest)

    def test_offline_run_cannot_claim_deployed_provenance(self):
        self.manifest["source"]["deployedCheckout"] = "fleet-auto"
        self.assert_invalid(self.manifest)

    def test_binary_evidence_requires_exact_build_fields(self):
        self.manifest["entries"][0]["evidenceClass"] = "B"
        self.assert_invalid(self.manifest)
        self.manifest["entries"][0]["build"] = {
            "package": "openssh",
            "version": "test-only",
            "supportEvidence": "synthetic fixture",
        }
        validate_manifest(self.manifest, self.schema)

    def test_config_evidence_cannot_assert_runtime(self):
        self.manifest["entries"][0]["runtime"] = "mlkem768x25519-sha256"
        self.assert_invalid(self.manifest)

    def test_lab_evidence_requires_matching_mode_and_observation(self):
        entry = self.manifest["entries"][0]
        entry["evidenceClass"] = "L"
        entry["runtime"] = "not asserted here"
        self.manifest["run"]["mode"] = "lab"
        self.assert_invalid(self.manifest)
        entry["observation"] = self.observation()
        validate_manifest(self.manifest, self.schema)
        self.manifest["run"]["mode"] = "runtime"
        self.assert_invalid(self.manifest)

    def test_passing_run_cannot_hide_failure(self):
        self.manifest["run"]["result"] = "pass"
        self.manifest["entries"][0]["status"] = "fail"
        self.assert_invalid(self.manifest)

    def test_malformed_source_digest_fails_schema(self):
        self.manifest["source"]["sourcesJsonSha256"] = "not-a-digest"
        self.assert_invalid(self.manifest)

    def test_artifact_cannot_escape_run_directory(self):
        self.manifest["artifacts"][0]["path"] = "../private-key"
        self.assert_invalid(self.manifest)

    def assert_target_invalid(self, attribute):
        targets = copy.deepcopy(self.targets)
        targets["evaluationTargets"].append({
            "id": "forbidden-test",
            "attribute": attribute,
            "system": "x86_64-linux",
            "purpose": "negative test",
        })
        with self.assertRaises(ValidationError):
            validate_targets(targets)

    def test_fleet_deploy_and_private_targets_are_forbidden(self):
        for attribute in (
            "ops.nixos.all",
            "ops.nixos.demo01.deploy",
            "ops.nixos.demo01.deploy_image",
            "ops.nixos.arr.toplevel",
            "ops.nixos.code.toplevel",
        ):
            with self.subTest(attribute=attribute):
                self.assert_target_invalid(attribute)

    def test_mandatory_exclusions_cannot_be_removed(self):
        del self.targets["excluded"][0]
        with self.assertRaises(ValidationError):
            validate_targets(self.targets)


if __name__ == "__main__":
    unittest.main()
