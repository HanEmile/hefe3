# Post-quantum cryptography migration plan

- **Status:** Workshop-produced implementation plan; not approved for production execution
- **Workshop review:** Independent Gate 3 verdict **accept** as a static implementation plan, after correction review
- **Evidence date:** 2026-12-03
- **Repository baseline:** `6a57abc4655e5f5a98686459458bf0aedb2c17ba`, plus the visible working-tree workshop documents
- **Canonical algorithm inventory:** [cryptography-inventory.md](cryptography-inventory.md)
- **Workshop brief:** [../2026-12-03-post-quantum-cryptography-workshop.md](../2026-12-03-post-quantum-cryptography-workshop.md)

> **No production action is authorized by this document.** Named owners must
> approve each work package separately. The workshop performed no live host
> checks, builds, key generation, secret access, ACME requests, rekeying, or
> deployment. Every runtime value marked `UNKNOWN` in the inventory must be
> resolved by later approved metadata-only checks or remain an explicit blocker.

## 1. Executive decision

Adopt a staged, crypto-agile migration centered on protocol-native hybrid key
establishment:

| Domain | Conditional target | Production gate |
|---|---|---|
| OpenSSH | `mlkem768x25519-sha256` from RFC 10042 | Exact client/server support, effective configuration, each direct/ProxyJump/automation path's observed KEX, and authenticated recovery |
| TLS 1.3 | `X25519MLKEM768` from RFC 10024 | Exact linked TLS provider, listener/client interoperability, observed fresh-session group, and renewal/reload tests |
| age secrets | Native C2SP `age1pq`, stanza `mlkem768x25519` | Owner acceptance of C2SP/related HPKE draft status, supported writer and agenix identity handling, every consumer/admin restore, and an explicit historical-ciphertext decision |
| Tailscale data plane | Vendor-reviewed ML-KEM Noise IKhfs in 1.106.3+ | Two supported peers, direct/relay behavior, observed negotiation, and accepted unstable-protocol/control-plane residuals |
| Authentication | Classical identities remain during initial KEX work | Separate protocol-specific migration; current OpenSSH composite, public PKIX/ACME, JOSE, federation, DNS, and device limitations remain visible |

The first migration stages therefore **do not create new long-term SSH or TLS
keys**. KEX is ephemeral and independent of host/user/certificate identity. New
native-age identities are required for the age workstream. Fresh composite SSH
identities and PQ TLS certificates are restricted to separately approved lab or
later production work once their protocol and verifier requirements are final
and supported.

This plan rejects:

- custom KEM combiners, concatenated secrets/signatures, or homegrown file/header
  formats;
- replacing an Ed25519/RSA key with another classical key and calling that PQC;
- calling independent classical/PQ recipient or signature alternatives "hybrid";
- pre-standard Kyber TLS groups or unreviewed application `alg` values;
- a mutable fleet-wide algorithm switch or a universal SSH/TLS/VPN/age spelling
  mapper;
- treating package versions, TLS 1.3, certificate key types, Nix evaluation, or a
  systemd rollback as proof of negotiated PQC.

## 2. Evidence, scope, and ownership

### 2.1 Evidence rules

Every current-state statement uses one of these classifications:

- **CONFIRMED-CONFIG:** tracked repository configuration or source, with a path.
- **CONFIRMED-UPSTREAM:** an authoritative standard, release, or source at an
  identified version; this does not prove deployment.
- **CONFIRMED-RUNTIME:** an approved, sanitized observation on a named running
  system. There are none in this workshop baseline.
- **ASSUMPTION:** explicitly labeled and linked to a validation task.
- **UNKNOWN:** missing evidence; it never means absent, secure, or negotiated.

The source pin `nixos-26.05.14234.f1e5c356f35d` is an evaluation input, not proof
of deployed state. The nightly `fleet-auto` checkout can differ from `main`.
Package-source support, linked-provider support, configured offers, and observed
negotiation are four separate evidence fields.

### 2.2 Scope

The plan covers all ordinary VMs and physical machines, caladan/lishash, four
BMCs, deployment and initrd paths, public/private/special TLS, the central age
manifest and special secret flows, backups and persistent storage, overlays and
non-TLS transports, identity/federation/durable signing, and first-party
applications. The inventory has 109 domain/policy ledger entries plus release
controls.

`arr` remains in scope but cannot be evaluated without an owner-provided
non-secret replacement for its ignored `private.nix`. `code` also remains in
scope, but its real ignored OpenCode configuration must never be imported during
routine evaluation: it contains inline provider credentials and `builtins.path`
would copy them into the Nix store. These are coverage blockers, not hosts that
can be silently omitted.

### 2.3 Accountable roles still to be appointed

The repository owner must assign actual people or teams to:

- cryptography inventory maintainer;
- release validation maintainer and release coordinator;
- one npins owner and one operator per target;
- SSH, TLS/service, secrets/storage, network, identity/signing, application, and
  physical-host/BMC maintainers;
- the recurring-review location and an incident decision-maker.

Until then, inventory roles are marked **UNASSIGNED**. Consensus among workshop
agents is not a substitute for operational authority or cryptographic review.

## 3. Threat model and migration claims

1. **Harvest-now/decrypt-later:** public Internet SSH/TLS, age ciphertext in
   Git/Nix stores/history, WireGuard-derived overlays, remote unlock, and backup
   transports can be recorded before a future attack on classical key
   establishment. Only new, actually hybrid establishment helps; old captures
   cannot be repaired.
2. **Future active authentication:** classical SSH host/user keys, certificates,
   OIDC/JWS, federation, CertFP, WireGuard static identities, DKIM/DNSSEC, and
   durable signing require their own migrations. Breaking a signature does not
   retrospectively decrypt a correctly established hybrid session.
3. **Durable artifacts:** Git commits, NNTP posts, narinfo, IPNS/NOMOI mandates,
   and archived mail need old verification roots and explicit current-versus-
   archival policy. New signatures do not strengthen old objects.
4. **Persistent payload exposure:** rewrapping age ciphertext does not rotate its
   contents. Old age plus repository/disk images can expose restic master-key
   wrapping or volume passphrases even if current configuration is replaced.
5. **Symmetric cryptography and bearer material:** AES, ChaCha20-Poly1305,
   SHA-2-class hashes, HMAC, Argon2id, random bearer tokens, and device PSKs are
   not automatically replaced. Exposure, entropy, algorithm strength, retention,
   and offline-guessing cost determine independent work.
6. **Availability and downgrade:** migration can sever administration, deployment,
   disk unlock, mail, alerting, federation, or restore. Unexpected classical
   fallback is failed evidence on strict links and a dated exception only where
   compatibility was explicitly approved.

An inner hybrid TLS or SSH session can protect its application plaintext even
inside an outer tunnel later broken classically, provided both inner endpoints
actually negotiated hybrid. It does not make the outer tunnel PQ, hide its
metadata/control plane, protect data after inner TLS terminates, or repair
recorded classical sessions.

## 4. Versioned target profiles

Profiles below are design targets, not active configuration. A profile becomes
selectable only when its evidence requirements pass in an isolated lab.

| Profile | Preferred | Transitional compatibility and exclusions | Authentication and rollback |
|---|---|---|---|
| `ssh-kex-hybrid-v1` | `mlkem768x25519-sha256` | Candidate compatibility: `sntrup761x25519-sha512`, its OpenSSH alias, `curve25519-sha256`, and its libssh alias. Classical use is a recorded exception. Do not carry finite-field, SHA-1, DSA, CBC, or RC4 alternatives forward by reflex; any exceptional legacy peer gets its own dated binding. | Host/user keys unchanged. `ssh-kex-hybrid-v0` means the recorded pre-change list; reverting may restore connectivity only. |
| `ssh-auth-composite-lab-v0` | Lab-only `ssh-mldsa44-ed25519` | OpenSSH 10.6 implementation, but `draft-ietf-sshm-composite-sigs-01` remains a WG draft. Both components must verify; component material must not be reused in other key types. | Production blocked. Fresh lab identities and overlapped classical trust required. |
| `tls13-kex-hybrid-public-v1` | Prefer `X25519MLKEM768` | Initially render the explicit source-baseline offers `X25519MLKEM768:X25519:P-256:P-384`; do not silently drop the healthy classical baseline or substitute `auto`/`DEFAULT`. Every classical outcome is a recorded exception. Record the exact group list/tuples and client/server-preference decision, including supported-but-unpredicted hybrid requiring HRR and whether client-selected classical is intentionally allowed. Retain TLS 1.2 only in a separately approved ECDHE+AEAD compatibility profile, not as an unnoticed side effect. Reject pre-standard Kyber names. | Leaf, issuer, ACME account, and TOFU identities unchanged. Previous group profile restores connectivity only. |
| `tls13-kex-hybrid-managed-v1` | Only `X25519MLKEM768`, explicitly TLS 1.3-only after every controlled client passes | Require `ssl_protocols TLSv1.3` and only the hybrid group; forced TLS 1.2 and classical TLS 1.3 must fail. If TLS 1.2 must remain, this strict profile is inapplicable; use a separately approved compatibility profile and do not claim all managed TLS 1.3 links are hybrid-only. Failure never auto-selects an obsolete group. | Same independent certificate identity. Rollback to public compatibility is an owner-visible availability/security decision. |
| `tls-auth-classical-transition-v1` | Existing approved certificate chain | Classical leaves/issuer/`CertificateVerify` and ACME JWS are explicitly not PQ. Accepting one of two independent certificates is alternative trust, not hybrid authentication. | Retain existing identities and trust; new PQ authentication is a different work package. |
| `tls-auth-mldsa-lab-v0` | No production selection | TLS ML-DSA identifiers were still in RFC Editor queue at evidence time; public CA/root/client support is absent or unknown. | Lab/private trust only after final protocol and exact verifier support. No production runbook starts unresolved. |
| `age-envelope-hybrid-v1` | One native `mlkem768x25519` stanza per authorized `age1pq` recipient | Multiple PQ recipients are valid alternative recovery/access paths. No classical recipient stanza may appear in a new file whose status is fully hybrid. Old and new files remain isolated during migration. | Separate native-age private identities and offline recovery. A previous age/config generation restores decryption only with the old identities and compatible tooling retained. |

At the current source pin, NixOS `recommendedTlsSettings` already renders HTTP
`ssl_conf_command Groups "X25519MLKEM768:X25519:P-256:P-384"` for naraj, data,
and lampadas. This is source/configuration evidence, not deployed or negotiated
proof, and it is why public-v1 preserves this explicit baseline. naraj's native
IRC `streamConfig` is outside that HTTP block and needs a separate generated
configuration/provider baseline. Group settings affect both TLS 1.2 and 1.3;
list order alone does not establish selection under client preference or HRR.

Bulk symmetric settings are inventoried separately. Existing healthy AEAD/SSH
symmetric choices are not rewritten merely because a KEX profile changes. Where
an AEAD cipher is selected, an independent SSH MAC may not apply.

## 5. Minimal crypto-agility architecture

### 5.1 Files and interfaces

Implement only the following shared abstraction:

- **`ops/modules/crypto-policy.nix`:** common options, versioned OpenSSH profile
  registry, later nginx HTTP/stream registries, assertions, and a report.
- **`ops/nixos.nix`:** explicitly import the module into x86 and BMC evaluator
  module lists and expose `policyReport = eval.config.hefeCrypto.report` beside
  each configuration result. Do not rely on an unused aggregate import.
- **Service adapters:** translate only native OpenSSH or nginx/OpenSSL profile
  values. Certificates, SSH host/user authentication, age, Tailscale, SFTPGo,
  custom libraries, OIDC, and durable signing remain separate.

Disabled-by-default option shape:

```nix
hefeCrypto.openssh      = { profile = null; ledgerIds = [ ]; };
hefeCrypto.nginx.http   = { profile = null; ledgerIds = [ ]; };
hefeCrypto.nginx.stream = { profile = null; ledgerIds = [ ]; };
```

Each immutable profile record contains a stable ID, purpose, owner role, standards
citations/status, native offers, preferred/transitional/forbidden lists,
implementation/provider evidence prerequisites, compatibility rationale, rollback
profile/scope, and verification references. A new algorithm set gets a new
versioned profile; consumers adopt it deliberately. Nightly activation must not
silently retarget every consumer through a mutable global switch.

### 5.2 Consumer adoption

| Consumer | Adoption rule |
|---|---|
| `ops/vms/x86/demo01/default.nix` | First ordinary SSH binding after client/lab gates |
| `ops/vms/x86/vm-base.nix` | Move the proven demo01 binding here for ordinary VMs; do not re-image VMs |
| rou and physical hosts | Individual bindings and compatibility evidence |
| `ops/modules/bmc-base.nix` | Separate armv6l package, client, console, and boot validation |
| initrd hosts | Ordinary KEX also feeds the pinned initrd module; include `SSH-005` and test derived initrd configuration and boot unlock before opting in |
| naraj `ops/vms/x86/naraj/default.nix` | Separate HTTP and stream bindings, public compatibility profile first |
| lampadas/data/lernaeus nginx | Only after identifying a genuinely reusable policy; otherwise explicit per-service configuration |
| Darwin clients | `ops/darwin.nix` and host home configuration, not NixOS sshd options |
| SFTPGo/custom Go/Rust/sshrouter/sshub | Package-specific settings and probes; never copy the OpenSSH adapter |

The pinned initrd module inherits ordinary `KexAlgorithms`, `Ciphers`, and `Macs`,
but not every host/user signature setting. Global SSH directives must precede any
`Match` block, notably medano's `Match User fleet-unlock-pull`; validate effective
configuration per user/address/host.

### 5.3 Evaluation assertions and report

Reject unknown profiles, missing ledger IDs, empty offers, preferred values not
offered, forbidden values offered, unspecified fallback, missing rollback profiles,
unknown/draft/placeholder production identifiers, duplicate binding IDs, and
optional TLS groups that could be silently ignored. If initrd SSH is enabled,
require its ledger link and report derived inheritance.

`policyReport` contains only non-secret evaluated metadata: host, binding state,
ledger/profile IDs, native offers, package `pname`/`version`/`outPath` where
available, and initrd inheritance. It must state **configuration; package
capability and runtime negotiation unknown**. Nix evaluation never fetches live
state, parses the Markdown inventory, or reads ignored secrets.

## 6. Dependency-ordered work packages

### 6.1 Master dependency graph

```text
WP-00 owners/approvals/tree preservation
  -> WP-01 provenance, safe target matrix and capability discovery
  -> WP-02 disabled policy/report scaffolding + WP-03 synthetic acceptance harness
       -> WP-10 SSH KEX           -> deployment waves
       -> WP-20 TLS KEX           -> per-listener waves
       -> WP-30 age identity/lab  -> canary rewrap -> payload decisions
       -> WP-40 overlays          -> provider/peer waves
       -> WP-50 identity          -> lab-only issuer/auth changes
       -> WP-60 application dispositions
  each track + performance + renewal/reload + restore + WP-70 rollback review
       -> canary -> ordinary services -> anchors/unlock -> retirement
WP-11 SSH auth, WP-21 PQ PKIX, and later PQ identity profiles remain separate
lab/blocked tracks and cannot ride along with KEX deployment.
```

### 6.2 Foundation packages

| ID / owner | Files and implementation tasks | Acceptance and rollback |
|---|---|---|
| **WP-00 Governance** — repository owner + inventory/release maintainers | Appoint owners and O-01/O-02/O-03 policies; preserve unrelated dirty files; create the release candidate in an owner-approved isolated worktree/archive and record a patch manifest. Link this plan and inventory from root `README.md` near Identity and certificates and from `ops/secrets/README.md`. Establish the recurring review in the owner-selected system. | Named accountability, approved client/fallback/recovery budgets, no unrelated worktree changes. Documentation-only rollback is Git review; no host state changes. |
| **WP-01 Baseline/provenance** — release + standards | Record source SHA/tree delta/sources.json digest/NPINS overrides, deployed-checkout metadata, exact binaries/providers and sanitized negotiation. Explicitly reconcile empty normal-host `lankiveil` through O-01 before treating it as a build/migration target or declaring it absent. One npins owner updates only required pins. Create `ops/tests/pqc/` allowlisted targets, synthetic fixtures, evidence schema and run manifests. Never evaluate real `code` or `arr` imports. | Exact package/library/build features and observed baseline per applicable peer; named disposition for lankiveil. Missing evidence leaves a row UNKNOWN/blocked; no compatibility broadening. |
| **WP-02 Policy** — agility + SSH/TLS + release | Add `ops/modules/crypto-policy.nix`, evaluator imports/report and all-disabled defaults; define only standards-verified candidate profiles. Add opt-in demo01 binding after its gate and nginx adapters only after naraj plus a second real consumer passes. | Invalid profiles fail evaluation; a report cannot masquerade as runtime evidence. Revert bindings to disable the adapter without modifying authentication. |
| **WP-03 Labs/evidence** — release + workstream owners | Isolated NixOS client/server pairs using exact package closures and synthetic keys/certificates/age recipients. Record a batch envelope (run/source/pin/system/result/date) and per-purpose sanitized outcomes. Build direct system attributes, not deploy wrappers. | Positive hybrid, allowed compatibility, forbidden downgrade, independent authentication, sizes/performance, renewal/reload and artifact restore tests. No production identity/endpoint use. |

Future authorized, non-secret baseline/build templates:

```sh
git status --short
git diff --check
git rev-parse HEAD
<portable-sha256-command> third_party/npins/sources.json

RUN_DIR=<new-approved-run-directory>
mkdir -p "$RUN_DIR/results"
nix-instantiate . --system x86_64-linux --show-trace \
  -A ops.nixos.demo01.toplevel
nix-build . --system x86_64-linux --show-trace \
  -A ops.nixos.demo01.toplevel \
  --out-link "$RUN_DIR/results/demo01-toplevel"
nix-build . --system aarch64-darwin --show-trace \
  -A ops.darwin.caladan.system \
  --out-link "$RUN_DIR/results/caladan-system"
nix-build . --system x86_64-linux --show-trace \
  -A ops.nixos.lampadas-bmc.sdImage \
  --out-link "$RUN_DIR/results/lampadas-bmc-sdImage"
```

Use explicit allowlist entries for other safe hosts/BMCs/Darwin. Never use
`ops.nixos.all`, shared `./result`, `deploy_image`, or unchanged nightly fan-out
for this migration. Syntax-only `nix-instantiate --parse` may validate code/arr
files; production-evaluation coverage stays blocked until safe synthetic inputs
exist.

### 6.3 WP-10 — SSH/deployment hybrid KEX

**Scope/ledger:** `SSH-001` through `SSH-014`, `REL-SSH`; every ordinary server,
caladan/lishash/lampadas clients, direct and two-hop ProxyJump, Nix builders/copy,
rsync, fleet automation, initrd/reciprocal unlock, Tailscale SSH boundary, data
SFTPGo, and known-host trust. `SSH-009/010` stay disabled/prototype blockers.

**Files:** `ops/modules/crypto-policy.nix`, `ops/nixos.nix`, demo01 then
`ops/vms/x86/vm-base.nix`, rou and each physical host, `ops/modules/bmc-base.nix`,
Darwin host/client files, `ops/vms/x86/data/default.nix` for its independent
SFTPGo configuration, and later deployment trust files. Do not edit host/user
keys or age recipients for KEX.

**Procedure:**

1. Verify caladan, lishash, and lampadas interactive/Nix/batch clients separately.
   Inspect effective `ssh -G`, `sshd -T`, supported KEX, and existing classical
   authentication before changing any offers.
2. In isolated pairs, prove the selected hybrid, each transitional hybrid/classical
   case, forbidden downgrade, and unchanged host/user authentication. Measure
   handshake bytes/CPU/latency, including one armv6l BMC.
3. Select the profile on demo01, test caladan and lampadas direct/medano/
   ProxyJump paths, then move the binding to ordinary VMs in small waves. Test
   rou and data SFTPGo separately. data bridge:22 and tailnet:22 are different
   servers.
4. Validate known-host public pins before considering `accept-new` removal. Never
   accept a changed key merely to clear a rollout failure.
5. Deploy non-anchor physical hosts and one console-backed BMC, then remaining
   BMCs. medano main/ProxyJump comes after all client/VM paths; lampadas and all
   reciprocal/initrd unlock flows are last with attended boot rehearsal.
6. Only after an observation window and peer inventory may controlled bindings
   adopt a hybrid-only profile. Unexpected classical negotiation pauses the wave.

Later approved probes, using the exact matching binaries:

```sh
ssh -V
ssh -Q kex
ssh -G <target> | grep -E '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms|ciphers|macs|stricthostkeychecking|userknownhostsfile|proxyjump) '
<verified-sshd> -T -f <generated-main-sshd-config> \
  -C user=<ordinary-user>,addr=<approved-client-ip>,host=<approved-client-hostname> \
  | grep -E '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms|ciphers|macs) '
<verified-sshd> -T -f <generated-main-sshd-config> \
  -C user=fleet-unlock-pull,addr=<approved-client-ip>,host=<approved-client-hostname> \
  | grep -E '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms|ciphers|macs) '
<verified-initrd-sshd> -T -f <generated-initrd-sshd-config> \
  -C user=root,addr=<approved-client-ip>,host=<approved-client-hostname> \
  | grep -E '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms|ciphers|macs) '
ssh -vv -o BatchMode=yes -o KexAlgorithms=<verified-candidate> \
  root@<lab-or-approved-target> true 2> <sanitized-ssh-log>
ssh -vv -o BatchMode=yes -o ProxyJump=root@medano \
  root@<approved-vm-ip> true 2> <sanitized-two-hop-log>
```

Retain KEX, host signature, user authentication, both-direction cipher/MAC, and
version evidence per hop; filter all payloads, passphrases, and Mosh material.
Never accept global-only `sshd -T` output as proof of a `Match` case: repeat the
ordinary and constrained-user probes with their generated input, verify
forwarding remains disabled for `fleet-unlock-pull`, and observe direct medano
and final-VM sessions independently.
Positive hybrid and negative forbidden/downgrade tests both use known-good
identities. A KEX failure is not fixed by rotating a host key; a host-key mismatch
is not fixed by enabling `accept-new`.

**Rollback:** revert the selected profile through an unaffected authenticated
path and test fresh direct/jump connections. This can restore connectivity only;
it cannot recapture sessions, undo learned host trust, rewrap age, or terminate
existing Mosh sessions. Nix generation/magic rollback is only a backstop and does
not test negotiated KEX.

### 6.4 WP-11 — optional composite SSH authentication lab

Production status is **blocked**. After O-02 specifically approves the draft
protocol, use only isolated synthetic identities with an exact OpenSSH release
and matching verifier. Fresh keys must not share component material with other
keys. Keep existing host/user keys and known hosts throughout KEX work.

Record the exact verified OpenSSH binary/version and use the host OS CSPRNG
provided by that implementation. Hardware-backed composite support is UNKNOWN
and must not be claimed; any hardware path needs its own key-format, agent,
verifier, and recovery evidence. This ceremony creates no certificate-authority
keys and no production identities.

Future lab-only key ceremony template:

```sh
<verified-openssh-ssh-keygen> -t mldsa44-ed25519 \
  -f <new-user-composite-key> -C <user-purpose>
<verified-openssh-ssh-keygen> -t mldsa44-ed25519 -N '' \
  -f <new-host-or-initrd-composite-key> -C <host-purpose>
<verified-openssh-ssh-keygen> -lf <new-public-key>.pub
```

User keys are generated on each user's device with a passphrase; unattended
host/initrd keys are generated on their own host under a separately approved
empty-passphrase policy. Private keys stay mode 0600, outside Git/Nix
store/logs. Use distinct normal/initrd paths, overlap old/new authorization and
known-host trust, test both components required, invalid/missing component
rejection, older clients/agents, and key/signature size. Production adoption waits
for final protocol, supported client population, and O-02. Git signing has
additional allowed-signers/archive requirements in WP-51.

### 6.5 WP-20 — TLS and special-protocol KEX

**Scope:** `TLS-001..024`, split by service rather than one "naraj tlsify"
operation. Classical ACME/public issuer/Tailscale/TOFU/peer authentication stays
a separate dated exception.

| Package | Files and exact work | Acceptance/rollback |
|---|---|---|
| **WP-20A naraj** (`TLS-001..004`, `021`) | `ops/vms/x86/naraj/default.nix`; separate HTTP/stream policies and `$ssl_curve`/`$ssl_sigalg`/`$ssl_session_reused` evidence. Start with one O-11 low-risk vhost, then other SNI vhosts, WSS, and native IRC 6697 serially. Preserve ACME postRun reload and bootstrap behavior. `medano/networking.nix` gets no KEX edit. | Every public SNI, real WSS login, native IRC senpai/WeeChat/irssi and controlled syswatch; IPv4/IPv6, client/server-preference and HRR behavior, resumed-session attribution, bad certificate/auth, TLS 1.2, hybrid and every allowed classical group (X25519/P-256/P-384). An unintended group/HRR/resumption/TLS-version result aborts. Plaintext upstream remains `TLS-004/NET-010`. Restore previous group profile only for connectivity. Do not co-schedule 6697 with medano/lampadas recovery work. |
| **WP-20B mail** (`005..007`, named clients) | `ops/machines/x86/mail/{mail.nix,default.nix}`; exact Postfix/Dovecot/OpenSSL generated options, not copied nginx syntax. Managed submission/IMAP/POP/ManageSieve clients before opportunistic public MTA changes. | Protocol clients on 25/465/587/143/110/993/995 and ManageSieve; Authelia, Makhor, r2wars, pretix, msmtp and owner-selected MUAs. Remote arbitrary MTAs are never required to be hybrid. Authelia `skip_verify` is an independent bad-chain hardening test. Rollback daemon policies independently. |
| **WP-20C private/static nginx** (`008..010`, `013`) | data/lampadas files; safe arr interface only. KEX edits do not touch their age-wrapped certificates. Inner Sunshine HTTPS remains independent of outer nginx. | Tailnet client/route tests, reload/renewal, unchanged leaf fingerprints, bad-chain tests. arr remains blocked without synthetic configuration. |
| **WP-20D soju/Serve** (`011`, `012`, `015..017`, `023`) | Add a unit-specific reload hook to `tailscale-cert-renew.nix` and HUP soju from irc config after verifying generated `ExecReload`; retain nginx behavior for lernaeus. Tailscale Serve gets upstream/client evidence before any claim. | Existing and new soju sessions, cert identity, senpai/irssi/WeeChat/OCaml async_ssl and each upstream network. Serve on rss/Immich/Home Assistant is separately gated. No CertFP rotation. |
| **WP-20E Agate/Kubo/Sunshine/custom Go** (`014`, `018..020`, `022`) | Agate provider/Cargo feature review, exact Kubo/libp2p TCP-Noise/TLS/QUIC splits, Sunshine inner/outer/media splits, and toolchain/`CurvePreferences` for Go consumers. HITM/Xilebo defer to WP-60. | Agate remains classical/blocked until aws-lc-rs or another maintained implementation and Amfora/Lagrange/Kristall pass while preserving TOFU. Kubo identity stays unchanged; Noise is not TLS. Sunshine pairing/media do not inherit admin TLS. Measure every protocol's handshake/reconnect/fragmentation behavior. |

Approved lab/listener probe template after exact OpenSSL option verification:

```sh
<openssl> version -a
<openssl> list -tls1_3 -tls-groups
<nginx> -V
<nginx> -t -c <generated-nginx-config>
<openssl> s_client -connect <lab-or-approved-host>:<port> \
  -servername <sni> -tls1_3 -groups X25519MLKEM768 \
  -CAfile <intended-test-root> -verify_return_error -brief </dev/null
<openssl> s_client -connect <lab-or-approved-host>:<port> \
  -servername <sni> -tls1_3 -groups X25519 -brief </dev/null
```

Record selected group and leaf/chain independently. Successful `openssl` does
not replace browser, native IRC, mail, mobile, Gemini, or application tests.
Because group configuration affects TLS 1.2 and 1.3, public compatibility must
include every retained baseline group and the documented client/server-preference
choice; the managed strict profile must reject both TLS 1.2 and classical TLS
1.3. Include HRR for supported-but-unpredicted hybrid cases. Resumption metadata
can describe the original handshake rather than a new exchange, so log and test
fresh versus reused sessions explicitly. Use private ACME/Pebble or an
owner-approved staging account/name, never production ACME rate-limit
experiments.

### 6.6 WP-21 — certificate lifecycle and PQ authentication lab

1. KEX changes reuse current leaves/ACME accounts and create no age rewrap.
2. data/lampadas leaf replacement is independently approved and uses paired
   certificate/key replacement plus age re-encryption, nginx reload, public
   fingerprint comparison, and fresh-connection evidence. Resolve unused
   `irc_tls_{key,crt}.age` before any deletion/rotation.
3. Preserve Agate's persistent TOFU identity by default. Any replacement needs
   backup, expiry/client tests, changed-fingerprint rejection, and operator
   communication; software rollback cannot make clients forget it.
4. Public ACME remains classical at evidence time. Do not request unsupported PQ
   algorithms from production CA infrastructure.
5. A private ML-DSA PKIX/TLS experiment starts only after final protocol support,
   exact provider/verifier versions, root distribution, and owner approval. Those
   become prerequisites for a new concrete key/certificate command runbook; until
   then there is deliberately no invented OpenSSL certificate-generation command.

### 6.7 WP-30/31/32 — age, special secret flows, payloads, and storage

#### WP-30A — native-age capability and synthetic lab

**Files:** later changes to `ops/secrets/README.md`, explicit
`age.identityPaths` in consuming configurations, a synthetic lab manifest, and
inventory rows `SEC-001..003`, `SEC-010`, `SEC-012`.

Prerequisites:

- prove native Go age >=1.3.2, agenix `ageBin`, explicit native identities, and
  every recovery consumer;
- select either a verified pinned Go agenix writer or an upgraded supported
  ragenix/rage stack. Pinned ragenix 2025.03.09 is not approved for native PQ;
- accept C2SP and related HPKE draft provenance through O-04;
- test only synthetic keys/data and inspect synthetic headers, never real age
  payloads.

Future isolated example with literal non-secret content:

```sh
AGE=<verified-age>; KEYGEN=<verified-age-keygen>
d=$(mktemp -d); chmod 700 "$d"; trap 'rm -rf "$d"' EXIT
printf 'synthetic-not-a-secret\n' >"$d/input"
"$KEYGEN" -pq -o "$d/admin.key"
"$KEYGEN" -pq -o "$d/host.key"
"$KEYGEN" -pq=false -o "$d/classic.key"
for k in admin host classic; do
  "$KEYGEN" -y "$d/$k.key" >"$d/$k.recipient"
done
"$AGE" -R "$d/admin.recipient" -R "$d/host.recipient" \
  -o "$d/two.age" "$d/input"
"$AGE" -d -i "$d/admin.key" -o "$d/admin.out" "$d/two.age"
"$AGE" -d -i "$d/host.key" -o "$d/host.out" "$d/two.age"
cmp "$d/input" "$d/admin.out"
cmp "$d/input" "$d/host.out"
! "$AGE" -d -i "$d/classic.key" -o "$d/wrong.out" "$d/two.age"
! "$AGE" -R "$d/classic.recipient" -R "$d/host.recipient" \
  -o "$d/mixed.age" "$d/input"
<verified-age-inspect> --json "$d/two.age" >"$d/two.inspect.json"
```

Record the inspector's exact package/version and derive JSON field paths from its
schema/output rather than guessing them. Assert machine-readably and with a
nonempty stanza list that every stanza type is `mlkem768x25519` and the
inspector's post-quantum classification is affirmative; do not rely only on
visual output. The parallel classical+PQ encryption attempt must fail. OR
decryption, when tested with a separately sourced legitimate compatibility
fixture, remains alternative access and never a hybrid result. Repeat for the
chosen writer, agenix activation, administrator/offline recovery, wrong identity,
legacy files, and 1/2/max-recipient (currently 21) byte and decapsulation
measurements.

#### WP-30B — production identity/re-wrap runbook (separate approval)

**Files:** `ops/secrets/secrets.nix` (versioned native public-recipient rules),
`ops/secrets/README.md`, every affected consumer's `age.identityPaths`, the
selected writer/editor's tracked configuration, and the canonical inventory. Use
only the selected writer to create/replace approved ciphertext paths; never patch
age headers manually. Preserve old ciphertext independently of the active rekey
output. `ops/secrets/mkSecrets.nix` imports opaque ciphertext and stays unchanged
unless lab evidence identifies a separate necessary change.

1. Preserve all ciphertext copies and public recipient manifests. Reconcile every
   consumer and orphan declaration. Prove current restore before mutation. Assign
   one run ID and keep old artifacts at their active paths until promotion, with
   pre-change Git commit/blob references and immutable recovery copies under
   `<approved-recovery-root>/<run-id>/old/<name>.age` outside the Nix store.
   Generate only through the selected writer from staged recipient rules at
   `<approved-staging-root>/<run-id>/new/<name>.age`, retaining the logical secret
   declaration name. The run manifest records public recipients/fingerprints and
   consumer mappings. Checkpoints are C0 (all old), C1 (one new PQ-only plus one
   unchanged old declaration with both identity generations available), and C2
   (inspected new candidate restored as host and admin). Only after C2 may the
   candidate replace its existing declared path; rollback returns to C0 without
   deleting recovery copies or identities.
2. Generate separate native-age private identities on each target host and the
   admin/recovery devices using the verified CSPRNG-backed ceremony. Provision
   host identities outside the Nix store, for example an owner-approved root-only
   persistent `/var/lib/hefe-age/` path, then set `age.identityPaths` explicitly.
   Do not self-encrypt the only copy of an identity. During per-secret migration,
   use `[ <new-native-age-identity> ] ++ <verified-current-legacy-SSH/RSA-paths>`
   for each consumer so one activation can decrypt both remaining old artifacts
   and new PQ-only artifacts. Preserve photo/data's required legacy RSA candidates
   until restore reconciliation completes. Multiple identity paths provide
   mixed-vintage compatibility; they do not add classical recipients to new files.
   Test one old-classical and one new-PQ-only declaration in the same activation,
   plus missing-new, missing-required-legacy, wrong-identity and rollback cases.
   Any failure aborts the age wave rather than reintroducing classical recipients.
   Remove an online legacy activation path only after no operational ciphertext
   needs it and separately approved historical escrow remains. Login-key removal,
   activation-path removal, and escrow destruction are distinct decisions.
3. Publish only native public recipients/fingerprints. Create one separate offline
   admin recovery identity and, if O-04 accepts its cost, a second independent
   recovery path. Back them up under a documented escrow policy.
4. Start with one approved low-risk, synthetic-production-approved secret. Keep
   old and new artifacts isolated rather than mixing classical and PQ stanzas.
   Validate actual activation and reads on every authorized recipient and admin,
   plus unauthorized/wrong-identity failure and dry restoration of required old
   snapshots.
5. Waves: low-risk ordinary VM; data/photo; auth/social/rss and application
   consumers; remaining restic consumers; medano; lampadas/reciprocal unlock
   last. Use one operator, per-target lock, authorized nightly freeze, and
   service-specific health/restore checks.
6. Rollback restores previous configuration/ciphertext only while old identities
   and compatible tools remain. Reintroducing a classical recipient is an
   incident exception, not automatic rollback.

Production commands are intentionally operator/wrapper-specific placeholders
until WP-30A chooses the supported writer:

```sh
<verified-native-age-keygen> -pq -o <new-admin-or-host-identity>
<verified-native-age-keygen> -y -o <new-public-recipient> \
  <new-admin-or-host-identity>
<verified-selected-writer-rekey-command> --identity <old-decryption-identity>
<verified-age> -d -i <new-native-age-identity> \
  -o <approved-volatile-restore-output> <approved-new-ciphertext-copy>
```

No production filename appears in a command until all recipient identities
exist and O-04/O-05 authorize its rewrap.

#### WP-31 — payload rotation and special flows

| Package | Required work | Boundary |
|---|---|---|
| `SEC-004/005` wrapped identities/bearer/symmetric values | Owner classifies each environment/config payload securely; rotate identity keys through known-host/JWKS/ACME/peer overlap, revoke/reissue bearer/provider values at every consumer, migrate Authelia storage encryption using supported data-migration tooling, and rotate session/HMAC values with explicit invalidation windows. | Independent of KEX and rewrap. No decrypted variable/value lists enter public docs. Payload rotation cannot undo learned historical values. |
| `SEC-006/APP-014` cold WIF | Keep offline; rehearse non-production restore and make a separate custody/asset decision. | No online deployment, automated key generation, or test spend. Any asset move is separately irreversible. |
| `SEC-007/009` arr and public contact | Build synthetic arr interface; pin explicit capable age binary and identities in its scripts. Publish a separately owned native-PQ contact recipient and client instructions after compatibility testing. | No access to real ignored arr files or historical plaintext. Keep old recovery until retention decision. |
| `SEC-008` code provider configuration | Replace `builtins.path` credential ingestion with an owner-approved runtime-secret design and tracked synthetic fixture; assert canary credentials never enter store/logs/images. | Independent present-day store-exposure hardening, not fixed by PQ rewrap. |
| `SEC-011/TLS-024` static/orphan TLS | Reconcile actual consumers and perform paired cert/key replacement/re-encryption/reload only under WP-21. | Do not infer orphan status from a single search or rotate CRT as a secret independently. |

#### WP-32 — backups and persistent storage

**Files after discovery:** `ops/modules/storagebox.nix`,
`ops/vms/x86/modules/backups.nix`, medano/mail/lampadas configurations,
reciprocal-unlock files, and `STO-001..006`.

- Enumerate actual restic repositories/snapshots, medano copies, required
  retention classes, NFS/Time Machine/game/data coverage, and all recipients.
  Never run `restic cat masterkey`.
- Test `restic check` and non-secret canary restores for newest and oldest
  required snapshots, plus full restore to an empty target and consumer start.
  Current restic AES-256-CTR/Poly1305-AES/scrypt parameters are support facts;
  actual repository/password state remains UNKNOWN.
- Inspect CIFS dialect/encryption/signing, NFS flavors, Samba effective settings,
  ZFS properties and LUKS metadata without dumping key material. Trial mutually
  supported `vers=3.1.1,seal` on an approved Storage Box test path and verify
  actual negotiation/no unencrypted fallback. NFS/Kerberos/RPC-TLS and Samba
  changes are independent designs.
- If old age plus repository copies are treated as exposing restic master keys,
  initialize new destinations with new master keys/passwords and use
  version-verified `restic copy` per required stream. Keep old repositories
  untouched until every retention-class restore and cutover passes. Password
  change alone cannot revoke an already exposed master key.
- ZFS/LUKS passphrases change only under O-05's exposure decision. Existing raw
  volume/header history plus old passphrases remains readable; volume recreation
  is not a default PQC action. Rehearse attended medano then lampadas unlock and
  preserve lampadas's no-unattended-reboot policy.

### 6.8 WP-40/41 — overlays and non-TLS transport

| Ledger/work package | Implementation path and acceptance | Honest boundary |
|---|---|---|
| `NET-001` Tailscale | Establish both endpoints and client floor; evaluate >=1.106.3 in an isolated tailnet. Observe direct/relay/older-peer behavior, node identity/control-plane state, cold reconnect and performance before selective adoption. | Vendor IKhfs is not relabeled an IETF standard. Node/SSO/ACL/Tailnet Lock/DERP/discovery/metadata remain independent. Package rollback does not alter recorded sessions. |
| `NET-002` NetBird | Keep the existing operational migration separate. Decide Cloud/self-host, replace Serve/certs/MagicDNS/Tailscale SSH/Funnel/exit behavior with default-deny policies and retained ordinary OpenSSH. | Do not add deprecated Rosenpass as a new dependency. NetBird completion is not PQ completion. |
| `NET-003` Mullvad on rou | Verify the exact vendor helper/relay and reviewed KEM-to-PSK protocol in isolation, then integrate its documented sequencing in `rou/default.nix`. Test reboot/rekey, arr DNS/IPv4/IPv6 leaks, unavailable relay and helper failure. | PSK helps session establishment, not long-term peer auth/routes/metadata/history. O-07 decides whether bootstrap can temporarily use classical WireGuard or forwarding fails closed. |
| `NET-004` Mosh | Prove fresh hybrid SSH bootstrap, restart existing sessions, use secret-safe output, and test roaming. | New key delivery can be protected; UDP and earlier sessions are not converted. |
| `NET-005` Kubo | Exact libp2p TLS/Noise/quic-go versions and cross-implementation peers. Test TCP/QUIC separately, content retrieval, reconnection, MTU and optional hybrid TLS where supported. Preserve PeerID/state and its backup. | Noise, external swarm, and PQ identity/IPNS remain upstream blocked until implemented. |
| `NET-006` Sunshine | Separate admin TLS, pairing, listener policy and media stream tests; retain paired state and one-client revoke/re-pair recovery. | No PQ pairing/media claim from nginx. |
| `NET-007/011` CIFS/SMB/NFS | `storagebox.nix`, lampadas Samba and NFS export/mount designs after runtime discovery; perform provider/client, mount/reboot/read-write/restore and unauthorized-client tests. | No generic hybrid KEX setting exists. Credential/Kerberos/session and metadata risks remain separate. |
| `NET-008/009` MQTT/GWMP/radio | Separate loopback/device MQTT listeners with topic-scoped identities and supported TLS/PSK options only after embedded tests; consider a reviewed authenticated TTN forwarder. Inventory device firmware/key custody and test joins/rejoins/MIC/counters. | Anonymous GWMP, LoRaWAN/Meshtastic and remote network compatibility do not inherit broker PQ support. Ordinary anonymous-publish/default-credential issues are independent hardening. |
| `NET-010` plaintext hops | Owner classifies each bridge/tailnet/loopback flow by data/actor/trust boundary before adding TLS or accepting a private-domain exception. | Edge TLS and loopback termination are not end-to-end protection; blanket conversion is not bundled with KEX. |

### 6.9 WP-50/51 — identity, federation, mail, and durable trust

#### WP-50A — Authelia/OIDC

Files: `ops/vms/x86/auth/authelia.nix`, every `oidc_clients/*.nix`, and consumers
in md/data/photo/social/rss/pretix plus applications-owned Amalthea.

1. Record effective signing algorithms, unique `kid`s, JWKS/cache headers, RP
   versions, token/refresh lifetimes and age-held secret purposes, without
   reading payload values. Prove an ordinary old/new classical `kid` rotation
   first.
2. Any ML-DSA lab requires a deliberately selected Authelia >=4.39.21, exact RP
   and authenticator support, and O-02/O-10 approval. Pure JOSE ML-DSA is not
   called hybrid. Composite JOSE remains draft and is not a production target.
3. Use multi-JWK settings, unique old/new `kid`s, publish-only then new-signing
   overlap, and retain old public JWK through measured token/cache/skew windows.
   WebAuthn enrollment is separate and retains proven classical recovery.
4. Test every authorization-code/mobile/native flow, cold/warm cache, old/new
   tokens until expiry, invalid `kid`/`alg`, restart/revocation, full header/JWKS
   size, and no token logging. Amalthea cannot pass until its backend performs
   ordinary state/nonce/issuer/audience/signature/session handling.
5. Rollback previous issuer configuration only; issued tokens and RP caches do
   not roll back. Restore private keys only from secured recovery. Never solve a
   failure by accepting every algorithm.

#### WP-50B — GoToSocial, soju, Sunshine, and NOMOI/Kubo

- Preserve GoToSocial actor keys/SQLite backups and test representative remote
  GET/POST/key-refetch behavior before any identity change.
- Keep SASL PLAIN recovery while registering/testing a new CertFP fingerprint;
  remote registrations do not roll back with soju configuration.
- Preserve Sunshine paired clients and test one-client revoke and out-of-band
  re-pair independently of admin TLS.
- Keep `adminTA` unset until its real current state/key custody/history is known.
  Separate Kubo PeerID/IPNS publishing, Root-Identity mandates and transition
  keys. Preserve mandates/previous-CID/observation history and restore into an
  empty isolated repository. Current NOMOI implementations at both hefe pins are
  Ed25519-only; a new PQ COSE/CID/wire profile needs upstream independent review.

#### WP-51A — Git, Minisign, Nix, and ordinary signing hardening

- Establish Git allowed-signers principals/namespaces/revocation before any
  composite lab; preserve old commit fixtures and separate login from signing
  identity where justified. Test `git verify-commit`, `ssh-keygen -Y verify`,
  forges, unknown principal/namespace, tampering, and missing component.
- Test NNTP Minisign canonical-body normalization, legacy/prehashed blocks,
  wrong keys, missing signatures and exact external verifier command. Preserve
  old public roots. Freeze `ops/machines/aarch64/minisign.pub` until its owner,
  consumer, and private custody are attested.
- Test Nix narinfo signature/NAR hash/trust behavior independently. As a separate
  supply-chain project, replace medano→lernaeus unsigned substitution with
  supported classical Nix signing and restore `require-sigs=true`; do not invent
  a PQ Nix key format. Rollback does not remove already substituted untrusted
  store paths.

#### WP-51B — DKIM/DNSSEC/DANE

First discover actual DKIM selector/private-state backup, DNS provider,
DS/DNSKEY/MTA-STS/TLSA state and remote verifiers. No PQ DKIM algorithm is
standard at evidence time; DNSSEC MLDSA44 remains individual-draft-based. Do not
invent identifiers or call dual accepted signatures hybrid.

For classical lifecycle work, use distinct DKIM selectors and preserve old public
verification records. DNSSEC uses provider-supported KSK/ZSK/DS/RRSIG rollovers.
DANE publishes matching old/new associations before certificate use and observes
TTLs/secure MX→A/AAAA→TLSA resolution. Test DNS UDP/TCP/fragmentation and remote
mail behavior without production experiments. DNS cache learning cannot be
rolled back immediately.

### 6.10 WP-60 — first-party application dispositions

| Scope | Required disposition |
|---|---|
| Xilebo `APP-001/002` | Inactive prototype; no production rollout. Commission independent applied-E2EE/protocol review before a versioned suite design covering real identity ownership, prekeys/X3DH, ratchet persistence, Sender Keys, API/federation trust and downgrade. Prefer a reviewed maintained protocol stack. Current placeholder conversions, discarded identity private keys, plaintext listener and unused mTLS helpers block claims. |
| Amalthea `APP-003` | Deployment uncertain. Complete ordinary OIDC using maintained discovery/JWKS/session logic before issuer migration; test replay, mix-up, state/nonce/audience/issuer/algorithm/kid/expiry and secure cookies. |
| HITM `APP-004` | Local development tool; no standalone PQ CA migration. Preserve explicit lab trust, upstream verification, capture handling and CA removal from every manual trust store. Go outbound hybrid KEX is independent of its CA. |
| sshub/sshrouter `APP-005/006` | Not enabled. Before activation, resolve russh capability, separate sshrouter inbound/outbound identity, deliberate user/target authorization and host verification. SSH-009/010 and NET-004 own transport tests; disablement is current rollback. |
| r2wars `APP-007/008` | Deployed magic-link/HMAC model needs no PQ primitive replacement and must remain distinct from inactive refactored Argon2id/password model. If incident rotation is needed, support old/new codec overlap for short session windows, single-use race/expiry/tamper/restore tests. |
| Makhor/Miki `APP-009/010` | Random bearer/session tokens need custody/expiry/revocation/backups, not PQ redesign. Confirm Miki deployment and fix challenge expiry/account binding/session persistence before broader use; SSH hybrid protects only its assisted-login bootstrap. |
| ChirpStack/LoRaWAN/Meshtastic `APP-011/012` | Pin ChirpStack by reviewed digest, inventory device/firmware/key custody and defaults. OTAA/channel ceremonies and tested AES/MIC/signature profiles remain external protocol work, not locally invented PQC. No key/log/browser-localStorage secret collection in reports. |
| NOMOI `APP-013` | Production-configured but verification is unset; upstream RC implementations are Ed25519-only. Durable migration belongs to WP-50B with upstream wire/profile review and golden old/new/unknown/downgrade vectors. |
| Cold WIF/vendored/unrelated `APP-014/015` | Separate custody exception; consume reviewed upstream versions, no vendored/r2wars CLI/documentary token rewrites. |

Where code already has tests, future isolated commands include `go test ./...`
in Xilebo/r2wars-web/Makhor and `cargo test --workspace --exclude amalthea-web`
in Amalthea. Package builds do not prove deployment or end-to-end protocol
interop. Nix currently disables Makhor package checks; the explicit test command
must not be skipped.

## 7. Fleet rollout and abort policy

Independent tracks may run labs concurrently, but production changes are
serialized by trust domain and target:

1. **Wave 0 — approvals/baseline:** O-01 through O-03 plus applicable O-04/O-07;
   deployed/source provenance; safe array/code fixtures; exact capabilities;
   authenticated console/BMC/libvirt recovery; old restores and baseline
   performance.
2. **Wave 1 — additive clients/trust:** update managed user/automation clients
   and approved additive public trust only. Server enforcement stays unchanged.
3. **Wave 2 — synthetic labs:** every positive/negative/renewal/restore case and
   rollback rehearsal; versioned profiles stay disabled until they pass.
4. **Wave 3 — canaries:** demo01 SSH; one O-11 low-risk naraj vhost/private TLS
   endpoint; one non-critical console-backed BMC; synthetic age/identity
   consumers. Prove direct and indirect paths before any fan-out.
5. **Wave 4 — ordinary consumers:** small explicit VM groups, not the unchanged
   nightly four-wide continuous job. naraj HTTPS/WSS then raw IRC 6697 are
   separate serial events with independent alerting checks. age recipient,
   OIDC signing, and durable trust changes are never bundled merely because the
   same hosts are ready.
6. **Wave 5 — physical/sensitive services:** mail protocols, lishash/lernaeus/
   parella, data/photo, auth/social/rss, storage consumers, special private
   configurations. Keep arr/code gap records until resolved.
7. **Wave 6 — anchors:** medano/ProxyJump after all client/VM routes pass, then
   lampadas and reciprocal/initrd unlock last with attended recovery. Do not
   enable lampadas unattended reboot.
8. **Wave 7 — retirement:** remove transitional algorithms and old access only
   after measured observation windows, all restores/current-verifier checks and
   separate owner approval. Historical exposure remains documented permanently.

Abort the current and dependent waves on source/pin drift, another target
operator, unexplained classical negotiation or group/HRR/resumption/TLS-version
outcome, forbidden algorithm acceptance, bad old/new authentication/trust, failed
old+new mixed-vintage activation, missing/unparsable/run-ID-mismatched or
unattributable required per-hop/per-client evidence, missing recovery, failed
renewal/reload or restore, lost independent alerting, resource regression, or an
owner-approved SLO breach. Stop; do not broaden compatibility automatically.
Resume with a new reviewed run ID.

## 8. Acceptance, observability, and rollback

### 8.1 Minimum acceptance matrix

| Layer | Evidence needed before promotion |
|---|---|
| Static/provenance | Evaluation through actual NixOS/Darwin/BMC attributes, unique result links, source/tree/pin/run manifest, generated effective configuration, safe arr/code dispositions |
| Online protocols | Exact client/server/provider matrix; observed hybrid KEX; authentication independently; allowed compatibility; forbidden downgrade rejection; fresh/resumed sessions where relevant |
| age/artifacts | Synthetic header/format proof, every authorized consumer/admin/offline decrypt/sign verify, wrong/unauthorized rejection, old/new retained formats, complete verifier semantics |
| Lifecycle | Old/new trust overlap, cache/TTL/token/session windows, renewal/reload/restart/reboot, public fingerprints only, revocation and out-of-band recovery |
| Persistence | Empty-target restore, every required retention class, restic/disk/recovery toolchain, actual service start and manifest comparison; no master-key/private dumps |
| Performance | Baseline versus candidate handshake CPU/latency/success, bytes, headers/JWKS/JWT/DNS/mandates, fragmentation/MTU/reconnect and service-specific owner budgets |
| Documentation | Current config, package/provider, sanitized runtime/artifact evidence, status/exception, key lifecycle, rollback scope and next review updated with the implementation result |

Observability uses only algorithm identifiers, public fingerprints, peer roles,
success/fallback counts, timestamps and version/run metadata. Existing health
probes and `curl -k` do not establish certificate trust or hybrid KEX. naraj/
medano-dependent IRC alerting must have independent SSH/console and mail-sentry
recovery evidence.

### 8.2 Rollback meanings

Every work package labels what rollback restores: **connectivity**,
**authentication**, **confidentiality policy**, **signature trust**, or
**decryption**.

A retained known-good release bundle contains source/pin/run manifests, store
closure, profile bindings, recovery metadata and trust/decryption compatibility
reports. A previous Nix generation is not certified known-good and may have been
garbage-collected; generation-canary and magic-rollback do not test remote
negotiation, application trust, decryption, or restore.

Software rollback cannot:

- recapture recorded traffic or make historical ciphertext unreadable;
- make clients forget host keys, TOFU/CertFP, JWKS, DNS, actor or pairing trust;
- reverse secret revocation/payload rotation or restore disclosed values;
- publish/unpublish Git/NNTP/NOMOI/IPNS/narinfo artifacts;
- let an old generation understand a new age format without retained tooling;
- reverse an on-chain transfer or a device/radio counter/rekey event.

## 9. Exception and blocker register

All entries require an owner, evidence refresh, and review trigger. They do not
silently expire into acceptance.

| Area | Current disposition / graduation evidence |
|---|---|
| Classical SSH/TLS authentication | Initial dated exception pending O-02; graduate separately via final supported protocol and peer/trust lifecycle |
| Public ACME and arbitrary public clients | Classical issuer/leaf/account and bounded fallback; exact public CA/root/client support and O-03 required for enforcement |
| Native age | Conditional target pending O-04 writer/C2SP approval and full lab/restore; ragenix writer currently blocked |
| arr and code | Safe synthetic evaluation/configuration boundaries required; neither omitted nor evaluated with real ignored credentials |
| Tailscale Serve/control plane, NetBird, Mullvad | Provider-specific negotiated-state review; NetBird/Rosenpass is not a solution; Mullvad PSK/auth/metadata remain separate |
| Agate, Sunshine, Kubo/libp2p | Provider implementation and client matrix; ring-based Agate, media/pairing, Noise/PeerID and remote swarm stay blocked where unsupported |
| Mail/DKIM/DNSSEC/DANE/federation/CertFP | Remote protocol/registry/verifier and cache/TTL/state evidence; no invented algorithms |
| OIDC/WebAuthn/NOMOI/durable signing | Preliminary/pure/draft support stays lab-only; every RP/verifier/archive and current-versus-archival policy is required |
| Plaintext/LAN/NFS/MQTT/GWMP/radio | O-08 private-domain decision or independent hardening; no inherited PQ claim |
| Prototypes/external custody | O-09/O-10 classify maintained/deployed/archived and fund independent review or explicitly accept exception |
| CIFS/NFS/SMB and backup coverage | Effective transport config, required datasets/retention and full restore evidence; excess credentials are independent least-privilege work |

## 10. Algorithm replacement runbook

Use this for routine agility and incidents:

1. **Trigger/scope:** link the advisory/standard/interoperability trigger, data
   lifetime, affected purposes, current/profile/ledger references, authentication
   effects and external peers. Never turn a KEX event into incidental key
   rotation.
2. **Confirm discovery:** use the inventory and tracked-only confirming searches,
   including generated/vendored/first-party consumers and deployment/initrd/BMC
   paths; do not recursively search ignored secrets or age payloads.

   ```sh
   git grep -n -I -F -e '<retiring-native-id>' -e '<candidate-native-id>' -- \
     '*.nix' '*.go' '*.rs' '*.py' '*.sh' '*.toml' '*.json' '*.yaml' '*.yml' '*.md'
   git grep -n -I -E 'KexAlgorithms|kexalgorithms|HostKeyAlgorithms|PubkeyAcceptedAlgorithms|ssl_conf_command|ssl_protocols|CurvePreferences|boot\.initrd\.network\.ssh|services\.nginx|streamConfig|sftpd|tls\.Config' -- \
     '*.nix' '*.go' '*.rs' '*.py' '*.sh' '*.toml' '*.json' '*.yaml' '*.yml'
   git grep -n -F -e '<profile-id>' -e '<ledger-id>' -- '*.nix' '*.md'
   ```

3. **Create a new versioned candidate:** update its protocol adapter/direct
   consumer, package evidence, tests, policy target and inventory in the same
   review. Do not edit an active profile's meaning. Adding an option is not
   negotiation or enforcement.
4. **Evaluate and lab:** fail invalid values, verify native effective config and
   exact client/server provider behavior, positive/allowed/forbidden cases,
   authentication, sizes/fragmentation, renewal/reload and offline restore.
5. **Canary/waves:** upgrade clients first, adopt on canaries, observe fresh
   negotiation and fallback reason/count, then advance through section 7 with one
   target operator. No automatic fallback to obsolete values.
6. **Rollback or retire intentionally:** a previous profile may restore
   connectivity only. Never automatically roll back into the vulnerable setting
   that caused an incident; use an incident-approved safe alternative. Remove
   compatibility after evidence, not merely a calendar date.
7. **Close evidence:** all declared configuration, target/profile, owner,
   identity/trust/lifecycle, rollback, and `runtime-evidence-pending` fields update
   in the same implementation change. Only sanitized runtime/artifact outcomes
   that cannot exist before a main-first deployment may arrive in an immediate
   separately reviewed amendment. Until linked, the work package remains open and
   the row cannot be called complete or current-hybrid; never backdate evidence
   or defer the mandatory same-change policy update.

After demonstrating local checks, add a small readTree policy-check target for
duplicate/missing ledger/profile references and retention/verifier invariants.
Do not assume or fabricate a root CI service.

## 11. Documentation maintenance

[cryptography-inventory.md](cryptography-inventory.md) is the single canonical
algorithm/key-location inventory. This plan is the canonical policy/roadmap;
service runbooks link stable IDs instead of copying matrices.

- Every algorithm/profile/identity/recipient/issuer/trust-root/listener/client/
  exception change updates applicable rows in the same implementation review.
- Relevant pin/provider changes trigger affected-row review. All rows, stale
  runtime evidence, orphans and unresolved exceptions are reviewed at least
  quarterly in the owner-appointed system.
- Quarterly checks regenerate/diff safe configuration reports, reconcile deployed
  checkout versus main, refresh package/provider/peer evidence, perform confirming
  drift searches, and re-check upstream graduation conditions.
- Runtime evidence remains sanitized, dated point-in-time evidence. Nix never
  fetches live state. Private values, decrypted variable inventories, full VPN
  configs, process environments, credential-bearing logs and raw session contents
  never enter either document.
- Retired rows remain concise history. Sensitive per-value rotation evidence
  belongs in an access-controlled operator system with only completion/reference
  metadata here.

## 12. Coverage map

The inventory preserves role IDs without renumbering:

| Ledger | Implementation route |
|---|---|
| `SSH-001..015` | WP-10 for transport/trust; `SSH-009/010` WP-60 blockers; `SSH-015` WP-11 lab-only |
| `TLS-001..024` | WP-20 per listener/client; lifecycle WP-21; plaintext `NET-010`; prototypes WP-60 |
| `SEC-001..012` | WP-30 envelope/identities/recovery, WP-31 payloads/special flows, WP-20/50 key owners |
| `STO-001..006` | WP-32 discovery/transport/restore; new repository/volume keys only after O-05 |
| `NET-001..011` | WP-40 overlay candidates, WP-41 independent transport/private-domain decisions |
| `ID-*`, `SIG-*` (21 rows) | WP-50 current identity/federation/NOMOI; WP-51 mail/durable signing; blocked profiles stay dated |
| `APP-001..015` | WP-60 production/inactive/uncertain/custody dispositions and cross-stream owners |
| `POL-001..005` | WP-00/02, canonical inventory, same-change governance, replacement/retirement runbook |
| `REL-*` | WP-00/01/03 and section 7/8 target locks, lab/evidence/waves/rollback controls |

A row is completely handled when it has an assigned implementation package, a
blocked external/standards exception with a review trigger, an independent
non-PQ hardening decision, or an owner-approved out-of-scope decision. That does
not mean every protocol becomes post-quantum.

## 13. Owner decisions required before execution

| ID | Decision and workshop recommendation |
|---|---|
| **O-01** | Appoint inventory, validation, pin/release and service owners, review location, recovery and maintenance windows; explicitly reconcile empty normal-host `lankiveil`, arr, and code before coverage claims. Required first. |
| **O-02** | Accept classical authentication during initial KEX (recommended as a prominently dated exception); separately approve/reject draft composite SSH and private-ML-DSA labs. |
| **O-03** | Define client floors, per-link mandatory hybrid versus bounded public fallback, observation windows and performance/abort budgets. Do not choose one universal fleet fallback. |
| **O-04** | Accept/reject C2SP native age and related HPKE draft status after lab; select the supported writer/recovery stack and admin escrow paths. Until accepted, age remains a lab target. |
| **O-05** | Classify historical payload/repository/volume copies as exposed and choose rotations/new master keys/disk work; approve payload downtime and last-escrow destruction separately. |
| **O-06** | Supply safe arr/code designs, reconcile orphan secrets, actual backup datasets/repositories/retention and public-contact recipient policy. |
| **O-07** | Ratify Tailscale 1.106.3+ lab/target; decide NetBird's future despite no durable non-deprecated PQ path; choose Mullvad fail-open bootstrap versus fail-closed forwarding and provider exceptions. |
| **O-08** | Decide which plaintext/LAN/NFS/SMB/MQTT/GWMP/radio concerns become independent hardening projects versus accepted private-domain/external exceptions. |
| **O-09** | Classify Xilebo, Amalthea, Miki, sshub/sshrouter, HITM and refactored r2wars; commission custom protocol review where funded. |
| **O-10** | Define OIDC/WebAuthn/fediverse/IRC/Moonlight/NOMOI/Git-forge/archive verifier floors and retention/current-versus-archival policy; separately decide normal Nix signing, unassigned Minisign custody and cold WIF policy. |
| **O-11** | Choose low-risk naraj/BMC/age canaries and a safe ACME lab/staging setup. Preserve Agate TOFU unless separately approved. Never use production issuance or mail/peer networks as an experiment. |

## 14. Durable workshop decisions

1. **One narrow versioned module** was selected over competing per-service
   frameworks and a global mutable profile switch.
2. **Final/draft status is preserved:** RFC 10042/10024 are candidates for KEX;
   OpenSSH composite authentication and TLS ML-DSA identifiers are not treated as
   final production formats at evidence time.
3. **Native C2SP age is the preferred conditional construction**, because it
   wraps once through a hybrid KEM; mixed recipient stanzas are rejected as a
   false hybrid. Its specification status and writer choice still need owner/lab
   acceptance.
4. **No KEX-driven key/cert/age churn** is allowed. Fresh SSH/TLS identity work is
   separately gated; native-age identities are deliberately separate from SSH.
5. **Tailscale's new conditional capability is not conflated with NetBird's
   deprecated Rosenpass path**, and inner protected protocols never erase outer
   metadata/authentication/control-plane exposures.
6. **arr/code are evaluated only through safe non-secret interfaces**, and the
   existing rollback automation is not advertised as proof of protocol safety.
7. **All prior Gate 2 roles acknowledged the synthesis without material
   objection**; the separate Gate 3 reviewer required the TLS/age and supporting
   corrections now incorporated here. Remaining
   unknowns are operational inputs and owner decisions rather than agent guesses.

## 15. Primary technical references

- [FIPS 203 ML-KEM](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204 ML-DSA](https://csrc.nist.gov/pubs/fips/204/final), [FIPS 205 SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final)
- [RFC 10024 TLS PQ/T hybrid groups](https://www.rfc-editor.org/rfc/rfc10024.html)
- [RFC 10042 SSH ML-KEM hybrid KEX](https://www.rfc-editor.org/rfc/rfc10042.html)
- [OpenSSH releases](https://www.openssh.com/releasenotes.html) and [composite SSH draft](https://datatracker.ietf.org/doc/draft-ietf-sshm-composite-sigs/)
- [OpenSSL TLS group configuration](https://docs.openssl.org/3.6/man3/SSL_CONF_cmd/) and [nginx SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [C2SP age](https://c2sp.org/age), [Go age releases](https://github.com/FiloSottile/age/releases), and [agenix](https://github.com/ryantm/agenix)
- [RFC 9964 JOSE ML-DSA](https://www.rfc-editor.org/rfc/rfc9964.html) and [Authelia PQC note](https://www.authelia.com/overview/security/post-quantum-cryptography)
- [WireGuard protocol](https://www.wireguard.com/protocol), [Tailscale changelog](https://tailscale.com/changelog#2026-12-02), [NetBird PQC documentation](https://docs.netbird.io/client/post-quantum-cryptography), and [Mullvad quantum-resistant tunnels](https://mullvad.net/en/help/quantum-resistant-tunnels-with-wireguard)
- [restic design](https://restic.readthedocs.io/en/v0.18.1/100_references.html)
- [IANA DKIM parameters](https://www.iana.org/assignments/dkim-parameters), [IANA DNSSEC algorithms](https://www.iana.org/assignments/dns-sec-alg-numbers), and [RFC 7672 DANE SMTP](https://www.rfc-editor.org/rfc/rfc7672.html)

Exact package/provider capability and observed outcomes must still be added to
the corresponding inventory evidence rather than inferred from these references.
