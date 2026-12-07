# Controlled PQC offline evidence

This directory contains the WP-01 allowlist and evidence envelope only. It does
not authorize deployment, production probes, identity generation, secret access,
or runtime claims.

- `targets.json`: the only system attributes allowed for migration evaluation.
  `arr`, `code`, fleet-wide `all`, deployment/image drivers, and scan drivers are
  explicitly excluded. Real private inputs must never be imported.
- `evidence.schema.json`: the versioned JSON envelope.
- `run-manifest.template.json`: an offline example whose deployed and negotiated
  fields remain `UNKNOWN`; its hashes are the WP-00 snapshot, not a live baseline.
- `baseline-matrix.md`: scoped demo01, proposed naraj, IRC, and age matrix.
- `wp01-package-evidence.json`: evaluated `C`/`B` package/configuration envelope.
- `policy-tests.nix`: disabled/invalid profile checks through `ops.tests.pqc.validation`.
- `scope-evaluation.nix`, `nginx-derivation.nix`, `test_nginx_scope.py`: synthetic
  NixOS configurations and generated `.drv` text checks. They prove actual
  sibling-vhost/HTTP/stream scopes without executing builders or using host identities.
- `test_controlled_deploy.py`: immutable-source, lock, activation, closure, and
  release fault tests with fully mocked build/remote commands.
- `validate_evidence.py`: standard-library schema and safety-invariant checks.
- `test_validate_evidence.py`: positive and negative validator tests.
- `wp10-canary-packet.md`: offline-only runtime baseline and client-first canary
  rehearsal packet. **It grants no runtime authority.** All decisions in 4.0 stay open.
- `wp10-approval-template.json`: intentionally non-authoritative draft with
  unassigned decisions and an invalid revision placeholder; never use as approval.
- `wp10-client-caladan-provenance.json`: local client executable/KEX capability (`B`);
  caladan is still unapproved, with no runtime identity, trust or negotiation evidence.
- `test_deploy_trust.py`: optional canary trust-profile and negative tests, plus
  the rendered demo01 deploy-driver checks. Unselected profiles leave the normal
  deployment options untouched; never supply real key/trust material to fixtures.

Evidence classes are `C` (configuration), `B` (exact binary/build), `L`
(isolated-lab observation), and `R` (approved deployed-runtime observation).
`C` and `B` never assert runtime state. `L` and `R` require a sanitized
observation, matching run mode, and approval record.

Run from the repository root:

```sh
python3 ops/tests/pqc/validate_evidence.py
python3 ops/tests/pqc/validate_evidence.py ops/tests/pqc/wp01-package-evidence.json
nix-instantiate --eval --strict --json -A ops.tests.pqc.validation
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s ops/tests/pqc -p 'test_*.py' -v
```

Generated-nginx scope checks register only the `.drv` metadata with
`--read-write-mode`, set `builders` to the empty string, disable substitutes,
and inspect `env.text`; they do not execute a builder. Actual safe-system builds
are a separate approval gate.

Build commands, when separately reached in phase 3, must name only an attribute
from `targets.json`, use a unique out-link, and never substitute a deployment
wrapper or `ops.nixos.all`.

## Isolated NixOS tests

With the explicit medano build-only approval, use separate unique out-links:

```sh
nix-build . --system x86_64-linux -A ops.tests.pqc.sshLab \
  --out-link <run-directory>/ssh-lab -j 0 --show-trace
nix-build . --system x86_64-linux -A ops.tests.pqc.tlsLab \
  --out-link <run-directory>/tls-lab -j 0 --show-trace
```

These execute disposable NixOS test VMs, not existing hosts or deploy drivers.
Private fixture material exists only in the synthetic VM/store topology and is
never production key material. Current outcomes (2026-12-06):

- SSH: **PASS** at `/nix/store/q8a1ngi54bxgh709wnpjkqgidvm1xz8y-vm-test-run-pqc-ssh-direct-and-proxyjump`.
- TLS: **PASS** at `/nix/store/p04cwypqfjqr0zlnw1svgi8l3d82ky6f-vm-test-run-pqc-nginx-openssl-http-and-stream`.
  Fresh hybrid HTTP/stream, sibling checks, CA/hostname/group negatives,
  resumption attribution, metrics, renewal, failed reload, and restoration passed.
  The dedicated HRR case produced two ClientHello messages and the full RFC 8446
  HRR random sentinel, selected `X25519MLKEM768`, and authenticated the certificate.
  The isolated server uses `-www` to avoid interactive-stdin EOF and OpenSSL's `/`
  group-tier syntax; no production policy inherits those diagnostic choices.
