#!/usr/bin/env python3
"""Validate PQC evidence with Python's standard library only.

This implements the deliberately small JSON-Schema subset used by
 evidence.schema.json, plus safety invariants that a schema cannot express.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any


ALLOWED_EVALUATIONS = {
    ("demo01-system", "ops.nixos.demo01.toplevel", "x86_64-linux"),
    ("naraj-system", "ops.nixos.naraj.toplevel", "x86_64-linux"),
}
REQUIRED_EXCLUSIONS = {
    "ops.nixos.all",
    "ops.nixos.arr.*",
    "ops.nixos.code.*",
    "*.deploy*",
    "*.scan",
}


class ValidationError(ValueError):
    pass


def fail(path: str, message: str) -> None:
    raise ValidationError(f"{path}: {message}")


def resolve_ref(schema: dict[str, Any], root_schema: dict[str, Any]) -> dict[str, Any]:
    ref = schema.get("$ref")
    if ref is None:
        return schema
    if not ref.startswith("#/"):
        fail("$ref", f"unsupported non-local reference {ref!r}")
    resolved: Any = root_schema
    for part in ref[2:].split("/"):
        resolved = resolved[part.replace("~1", "/").replace("~0", "~")]
    return resolved


def validate_against_schema(
    value: Any,
    schema: dict[str, Any],
    root_schema: dict[str, Any],
    path: str = "$",
) -> None:
    """Validate the subset declared by evidence.schema.json."""
    schema = resolve_ref(schema, root_schema)

    if "const" in schema and value != schema["const"]:
        fail(path, f"expected constant {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        fail(path, f"expected one of {schema['enum']!r}, got {value!r}")

    expected_type = schema.get("type")
    type_checks = {
        "object": lambda item: isinstance(item, dict),
        "array": lambda item: isinstance(item, list),
        "string": lambda item: isinstance(item, str),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
    }
    if expected_type is not None and not type_checks[expected_type](value):
        fail(path, f"expected {expected_type}")

    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                fail(path, f"missing required property {key!r}")
        if schema.get("additionalProperties") is False:
            unknown = sorted(set(value) - set(properties))
            if unknown:
                fail(path, f"unknown properties {unknown!r}")
        for key, child in value.items():
            if key in properties:
                validate_against_schema(child, properties[key], root_schema, f"{path}.{key}")

    if isinstance(value, list) and "items" in schema:
        for index, child in enumerate(value):
            validate_against_schema(child, schema["items"], root_schema, f"{path}[{index}]")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            fail(path, "string is too short")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            fail(path, f"does not match {schema['pattern']!r}")
        if schema.get("format") == "date-time":
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as error:
                fail(path, f"invalid RFC3339 timestamp: {error}")
            if parsed.tzinfo is None:
                fail(path, "timestamp must include a timezone")


def validate_manifest(manifest: dict[str, Any], schema: dict[str, Any]) -> None:
    validate_against_schema(manifest, schema, schema)

    run = manifest["run"]
    mode = run["mode"]
    source = manifest["source"]
    if mode == "offline" and source["deployedCheckout"] != "UNKNOWN":
        fail("$.source.deployedCheckout", "offline runs cannot assert deployed provenance")

    entry_ids = [entry["id"] for entry in manifest["entries"]]
    if len(entry_ids) != len(set(entry_ids)):
        fail("$.entries", "entry IDs must be unique")

    for index, entry in enumerate(manifest["entries"]):
        path = f"$.entries[{index}]"
        evidence_class = entry["evidenceClass"]
        if mode == "offline" and evidence_class in {"L", "R"}:
            fail(path, f"offline run cannot contain {evidence_class} evidence")
        if evidence_class in {"C", "B"}:
            if entry["runtime"] != "UNKNOWN":
                fail(path, f"{evidence_class} evidence cannot assert runtime state")
            if "observation" in entry:
                fail(path, f"{evidence_class} evidence must not have an observation")
        if evidence_class == "B" and "build" not in entry:
            fail(path, "binary/build evidence requires exact package/version/support fields")
        if evidence_class in {"L", "R"}:
            if "observation" not in entry:
                fail(path, f"{evidence_class} evidence requires a sanitized observation")
            required_mode = "lab" if evidence_class == "L" else "runtime"
            if mode != required_mode:
                fail(path, f"{evidence_class} evidence requires run mode {required_mode!r}")

    if run["result"] == "pass":
        for index, entry in enumerate(manifest["entries"]):
            if entry["status"] in {"fail", "blocked"}:
                fail(f"$.entries[{index}].status", "a passing run cannot hide failed/blocked entries")

    for index, artifact in enumerate(manifest["artifacts"]):
        artifact_path = PurePosixPath(artifact["path"])
        if artifact_path.is_absolute() or ".." in artifact_path.parts:
            fail(f"$.artifacts[{index}].path", "artifact paths must remain relative and contained")


def validate_targets(targets: Any) -> None:
    if not isinstance(targets, dict) or set(targets) != {"schemaVersion", "evaluationTargets", "excluded"}:
        fail("$targets", "expected exactly schemaVersion, evaluationTargets, and excluded")
    if targets["schemaVersion"] != 1:
        fail("$.schemaVersion", "unsupported target schema")

    actual = set()
    for index, target in enumerate(targets["evaluationTargets"]):
        path = f"$.evaluationTargets[{index}]"
        if not isinstance(target, dict) or set(target) != {"id", "attribute", "system", "purpose"}:
            fail(path, "unexpected target fields")
        triple = (target["id"], target["attribute"], target["system"])
        actual.add(triple)
        if triple not in ALLOWED_EVALUATIONS:
            fail(path, f"evaluation target is not allowlisted: {triple!r}")
        if any(token in target["attribute"] for token in ("all", "arr", "code", "deploy", "scan")):
            fail(path, "excluded or mutating attribute")
    if len(actual) != len(targets["evaluationTargets"]):
        fail("$.evaluationTargets", "duplicate target")

    selectors = {
        item["selector"]
        for item in targets["excluded"]
        if isinstance(item, dict) and set(item) == {"selector", "reason"}
    }
    if len(selectors) != len(targets["excluded"]):
        fail("$.excluded", "malformed or duplicate exclusion")
    missing = REQUIRED_EXCLUSIONS - selectors
    if missing:
        fail("$.excluded", f"missing mandatory exclusions {sorted(missing)!r}")


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, default=here / "run-manifest.template.json")
    parser.add_argument("--schema", type=Path, default=here / "evidence.schema.json")
    parser.add_argument("--targets", type=Path, default=here / "targets.json")
    args = parser.parse_args()
    try:
        validate_manifest(load_json(args.manifest), load_json(args.schema))
        validate_targets(load_json(args.targets))
    except (OSError, json.JSONDecodeError, ValidationError, KeyError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(f"PASS: {args.manifest} and {args.targets}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
