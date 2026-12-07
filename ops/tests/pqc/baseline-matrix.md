# WP-01 scoped offline baseline matrix

Evidence snapshot: 2026-12-06, repository baseline
`6a57abc4655e5f5a98686459458bf0aedb2c17ba` plus reviewed working-tree
planning documents. This file contains `C` (tracked configuration) and limited
pin-source leads only. **No deployed checkout, effective runtime configuration,
peer version, negotiated algorithm, active canary, or production recovery state
is asserted. Those fields are `UNKNOWN`.**

## Provenance and scope controls

| Field | Recorded value |
|---|---|
| Repository HEAD | `6a57abc4655e5f5a98686459458bf0aedb2c17ba` |
| NixOS pin | `nixos-26.05.14234.f1e5c356f35d` (`third_party/npins/sources.json:146-152`) |
| `sources.json` SHA-256 | `6f663d384b6e3c88ea6fc1851fc81e1cb43f7c28b68faae3482fb5f6176657d1` |
| npins overrides supplied to this offline read | None. Future run manifests must enumerate any override rather than inherit ambient state. |
| Dirty-tree baseline | Recorded in `../` migration-local archive and the ignored tracker; unrelated README/trace/ignore cleanup is preserved. |
| Allowed system evaluations | `ops.nixos.demo01.toplevel` and `ops.nixos.naraj.toplevel`, both `x86_64-linux`; see `targets.json`. |
| Explicit exclusions | `ops.nixos.all`, every deploy/image/scan driver, real `arr` and `code` configuration, all secret payloads/private identities, and all production endpoints. |
| `lankiveil` | **BLOCKED by O-01.** Its empty normal-host directory neither proves absence nor authorizes a build/migration target. |
| Deployed checkout/nightly state | **UNKNOWN.** `fleet-upgrade.sh:156-180` shows that nightly can reset its distinct checkout, advance its pin, and commit locally; this is not runtime evidence. |

## demo01 SSH and recovery matrix

| ID / purpose | Tracked-scope and current declaration | Verification still required | Owner gate / rollback path |
|---|---|---|---|
| SSH-001 client offer / human client auth | caladan is the configured aarch64-darwin admin/build client; medano is its remote builder over an Ed25519 identity (`ops/machines/aarch64/caladan/default.nix:80-107`). No direct demo01-specific hybrid client binding exists in the inspected tracked configuration. lishash and other real client populations are not assumed equivalent. | Exact per-device binary and effective `ssh -G` KEX, host/public-key algorithms, cipher/MAC, ProxyJump and known-host policy; synthetic tests precede any client edit. Existing public user keys are reused. | O-01/O-03/O-11 and WP-10 client-first. Roll back only the dedicated client binding; private keys and general SSH config stay untouched. |
| SSH-002 server KEX / SSH-011 user auth / SSH-014 symmetric | demo01 imports `vm-base.nix` (`demo01/default.nix:9-16`). Bridge address is `192.168.75.16` (`ops/ipam/default.nix:60-63`). `vm-base.nix:105-113` enables OpenSSH and disables password and keyboard-interactive authentication but sets no `KexAlgorithms`. ACL and a separate lampadas root Ed25519 authorized key are merged at `vm-base.nix:38-59`. Exact cipher/MAC/host key types are not inferred from authorization metadata. | Evaluate effective v0 defaults, then observe fresh direct sessions with exact client/server builds. Separately verify KEX, host signature, accepted/rejected user key, and both-direction cipher/MAC. Wrong user key and forbidden KEX must fail without weakening host checking. | O-11 must name demo01 and console recovery. Remove only demo01's prospective profile and activate protected v0 through an unaffected path. Existing host/user identities and known hosts remain unchanged. |
| SSH-003 direct and ProxyJump transport | Interactive VM deploys use target `192.168.75.16` via `ProxyJump=root@medano` (`ops/nixos.nix:243-255,422-444`). Nightly config defines `medano-root` at a separate public-IP/port path and each VM through it (`fleet-upgrade.nix:83-93,145-181`). These paths must not be collapsed into one handshake result. | Record fresh client→medano and medano/client→demo01 results independently for direct, interactive deploy, and nightly clients. Host identity checks on both hops remain separate. | Deployment owner plus console/medano recovery. Revert the single demo01/client binding only; medano server policy is not changed in this canary. |
| SSH-003 deployment / SSH-012 automation auth | VM deployment evaluates locally, realises on the target, sets its profile, and activates through a detached unit (`ops/nixos.nix:227-318,422-444`). Fleet fan-out uses the same deployment machinery and updates its own pin first (`fleet-upgrade.sh:143-218`). Nix copy and SSH authentication are separate from Nix artifact-signature trust. No demo01-specific rsync producer was established in this scoped read; no generic rsync command is treated as an active flow. | Fixed-pin single-target runner and fail-closed activation/probe tests precede deployment. Test Nix copy/build and any later-discovered rsync flow independently. Do not run the unchanged nightly fan-out. | REL-BASE/REL-ROLL is a prerequisite. Abort on source drift or other-target advancement. Rollback cannot erase nightly activations or learned trust. |
| SSH-004/013 host identity and trust | vm-base does not generate a new migration-specific host identity. caladan has narrow tracked public pins for medano/lernaeus (`caladan/default.nix:148-158`), while deployment/fleet contains `accept-new` paths (`ops/nixos.nix:251-255`, `fleet-upgrade.nix:83-93`). Actual stored keys/fingerprints are UNKNOWN. | Compare only approved public fingerprints; test mismatched host-key rejection. Never repair a KEX failure with `accept-new` or a key rotation. | Existing identities remain in place. If trust changes are separately authorized later, retain old/new overlap and a recovery path. |
| REL-ROLL recovery and closure retention | demo01 inherits generation canary and magic rollback (`vm-base.nix:20-29,168-170`). The canary checks sshd/port/banner/failed units, not negotiated KEX (`generation-canary.nix:52-118`). Magic rollback acts on degraded state (`magic-rollback.nix:24-75`). Daily GC deletes generations older than three days (`vm-base.nix:132-144`). | Independently test the retained known-good closure, console recovery, fresh-session KEX after rollback, and prevention of automatic rollback before evidence collection. | Protect current/candidate closures with explicit GC roots before mutation. Generic Nix rollback is connectivity backstop only; it cannot recapture traffic or restore trust. |

## Proposed naraj HTTP and separate IRC matrix

**Proposed HTTP subject only:** `img.emile.space`. O-11 has not approved a
canary. It was selected for offline planning because it is a read-only static
site rather than an identity or stateful application, not because production
impact is known to be zero.

| ID / purpose | Tracked-scope and current declaration | Verification still required | Owner gate / rollback path |
|---|---|---|---|
| TLS-001 proposed `img.emile.space` HTTP | Naraj enables global `recommendedTlsSettings` (`naraj/default.nix:62-68`). The shared `tlsify` wrapper adds `forceSSL` and `enableACME` to every wrapped vhost (`naraj/default.nix:90-109`). The selected vhost serves immutable static images at `/var/www/img.emile.space` (`naraj/default.nix:152-167`). No vhost-local group override is declared. | Render exact generated HTTP config and prove whether an override is vhost-local and whether the intended hybrid offer already exists globally. Test by SNI, fresh/resumed session, HRR/preferences, IPv4/IPv6 routes, certificate authentication, static response checks, and all sibling vhosts' effective config/health. | O-03/O-11 first. If global scope cannot be isolated, use an isolated listener or seek separate whole-ingress approval. If already compliant, verification only. Roll back only the scoped group/telemetry and reload. |
| TLS-001 storage route / TLS-004 backend boundary | `/var/www/img.emile.space` is an NFS automount from medano (`naraj/default.nix:39-51`). This is not a naraj-to-backend TLS hop and is not protected by an edge TLS upgrade. The shared wrapper also adds AI-crawler response handling (`naraj/default.nix:77-109`). | Verify ordinary static content, expected cache headers, crawler behavior, automount/read failures, and independent NFS error handling. Do not claim NFS became PQ or encrypted. | O-08 owns any independent NFS hardening; do not bundle it into TLS KEX. Rollback must not modify the mount or site content. |
| TLS-021 certificate/auth lifecycle | The vhost inherits the shared ACME wrapper. KEX planning reuses the current leaf/account and does not infer certificate signature from TLS group. Actual chain, expiry, JWS, and renewal state are UNKNOWN. | Compare approved public certificate fingerprint/chain independently of group; use private/staging ACME for issuance tests and production only for separately approved reload observation. | No certificate/account rotation for KEX. Rollback of a KEX profile leaves certificates untouched. |
| TLS-003 native IRC 6697 / TLS-020 clients | A separate nginx stream listener terminates TLS with `/var/lib/acme/irc.emile.space/` and forwards plaintext to Ergo (`naraj/default.nix:376-392`). Its first-boot bootstrap creates an RSA-2048 placeholder only when needed (`naraj/default.nix:394-423`). ACME postRun discards reload failure with `|| true` (`naraj/default.nix:426-429`). syswatch is a configured fleet alert consumer. | Derive stream-specific effective defaults/provider; test named clients only after O-03 names them. Verify real registration/login, public certificate identity, syswatch plus independent alert path, and forced renewal/reload failure visibility. Plaintext naraj→Ergo remains outside KEX protection. | Separate O-03/O-11 canary; never co-schedule with medano/lampadas recovery work. Roll back only stream policy/reload; existing IRC sessions and missed alerts cannot be retroactively restored. |

## age public-manifest and recovery matrix

No `.age` payload, decrypted value, or private identity is read for this matrix.
The only counts below come from the public Nix recipient declarations.

| ID / purpose | Tracked-scope and current declaration | Verification still required | Owner gate / rollback path |
|---|---|---|---|
| SEC-001 manifest / SEC-002 writer | `ops/secrets/secrets.nix:41-45` appends one admin to every declared host list. A syntax-only count of `secrets.nix` found **38** central declarations. `mkSecrets.nix:1-11` deliberately places ciphertext in the Nix store. Existing edit/rekey docs include both an unpinned `nix run` route and `ragenix` (`ops/secrets/README.md:3-16`). Actual stanza format, writer capability, and deployed activation state are UNKNOWN. | Select/pin and test a writer and offline inspector/recovery stack with synthetic data only. Do not inspect real ciphertext to fill this matrix. Remove the unpinned route from the eventual approved operational path. | O-04 before real identities/ciphertext; O-05 before real rewrap or rotation. No production rollback is implied by this offline row. |
| SEC-003/010 identities | data and photo explicitly list Ed25519 then RSA host identity paths (`data/default.nix:37-59`, `photo/default.nix:34-43`). Exact defaults and historical needs for all other consumers are UNKNOWN. No private identity was inspected. | Evaluate pinned agenix identity semantics; provision new identities before activation during later approved ceremonies; prove old/new mixed-vintage decrypt as each consumer/admin. Keep uncertain old identities securely available. | O-04/O-05. Identity-authorization removal and historical-decryption retention are independent. Rollback retains new and old identities/escrow; distributed copies cannot be erased. |
| SEC-001 recipient graph | Public rules name host consumers plus admin. First low-risk real secret is **UNSELECTED**; backup/disk/reciprocal-unlock material, broad shared credentials, Authelia storage/OIDC keys, TLS identity pairs, and cold custody are excluded from initial selection. | Map one selected declaration's every consumer, identity path, runtime path, writer, owner, and restore before handling it. Use a separate non-secret demo declaration first. | O-04/O-05/O-11 and service owner per real declaration. C0 current restore → C1 dual identities/old ciphertext → C2 staged candidate restore → separately gated promotion. |
| STO-002 recipient cardinality | Both storagebox declarations have **20 host recipients + 1 admin = 21** according to syntax-only counts of `secrets.nix:128-134`; they match the inventory. Adding a second recovery identity would require **22**. Actual required recipients and the extra-recovery design are not decided. | Test the maximum actually approved design with synthetic recipients. Do not silently exceed a tested cap or combine least-privilege reduction with the first format migration. | O-04/O-05 must explicitly choose 21 versus 22 (or another reviewed graph) before lab sign-off. No arbitrary increase is authorized. |
| SEC-004/005/012 exposure and rollback | Rewrapping an unchanged payload does not protect old Git/Nix-store/history ciphertext or rotate any wrapped key/credential. Current/history/store copies are treated as harvestable. Required historical restore coverage is UNKNOWN. | Owner classifies historical exposure before candidate promotion. Any required revocation/reissue/rotation precedes or is atomic with promotion. Prove current, candidate, oldest/newest, and empty-target restores as applicable. | O-05, with WP-32 before backup/disk/unlock work. For rotated payloads, rollback may mean roll-forward, never blind restoration of a revoked old value. Attacker-held copies remain exposed. |
| SEC-007/008 special inputs | Real `arr` age helpers/private config and real `code` provider config are excluded; inline code credentials must never enter evaluation or the Nix store. | Build non-secret synthetic interfaces that preserve consumer/recipient behavior without importing real inputs. | O-06 and a separately reviewed fixture. Missing fixtures are blockers, not absent hosts or permission to inspect private values. |

## Evaluated package/configuration evidence — WP-01.5

`wp01-package-evidence.json` records the reproducible `C`/`B` envelope for these
offline `nix-instantiate --eval --strict --json` queries, all with target
`localSystem = "x86_64-linux"` and no deploy driver:

- demo01 `services.openssh.package`: **openssh 10.6p1**.
- demo01 `services.openssh.settings`: KEX starts with
  `mlkem768x25519-sha256`, then the two SNTRUP forms and two Curve25519 forms,
  and ends with `diffie-hellman-group-exchange-sha256`; the full list is retained
  in the JSON as the rollback-v0 input. AEAD/CTR ciphers and SHA2/UMAC MACs are
  separately recorded. Password and keyboard-interactive auth are false.
- naraj module-selected nginx: **nginx 1.30.6 with evaluated build input
  openssl 4.0.3**. An earlier generic-import 3.6.5 lead is superseded for this
  target. This does not assert the running linked provider.
- naraj: `recommendedTlsSettings=true`; selected vhost `forceSSL=true` and
  `enableACME=true`; stream reload masking remains present.
- pin-selected age tooling: **age 1.3.2** and **ragenix 2025.03.09**; no artifact
  was written. Ordinary demo01 identityPaths evaluate to RSA then Ed25519 host
  paths; only path metadata was obtained.

The evaluated demo01 offer already contains the intended hybrid first. Therefore
an eventual server-side step may be observation-only, but only after the deployed
closure and a fresh matching-client negotiation are separately approved and
observed. No classical/default option is removed by this discovery.

## Completion conditions for WP-01

1. Exact evaluated package/provider fields are appended to the scoped run evidence;
   these remain `B`, never `R`.
2. `validate_evidence.py` and all negative tests pass.
3. The matrix still shows deployed/negotiated values as UNKNOWN, no authorized
   canary, unassigned real-secret candidate, unresolved O-01 `lankiveil`, and
   unresolved O-04 recipient design by conscious decision rather than omission.
4. Offline REL-BASE/REL-ROLL may then begin. No production baseline collection is
   implied by completing this phase.
