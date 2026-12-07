# Draft workshop: a crypto-agile hybrid post-quantum migration for hefe3

- **Date:** 2026-12-03
- **Status:** Draft workshop brief; planning only
- **Audience:** Workshop coordinator, planning/review agents, repository owner, and the later implementation operators

> This document is a ready-to-run workshop brief, not an approved migration.
> The workshop must produce the complete, evidence-backed implementation plan. It
> must not generate real private keys, change service configuration, rotate
> production credentials, or deploy anything.

## 1. Purpose and context

The supplied **Joint Statement on Recent Advances in Cryptographic and
Cybersecurity Capabilities** (released 2026-12-02) motivates treating
cryptographic modernization as a coordinated infrastructure program. Its central
operational message for this workshop is that government and industry should
modernize digital infrastructure before improved cryptanalytic capabilities make
migration reactive.

Use that statement as motivation, not as technical evidence for a particular
algorithm break or product capability. Algorithm selections must rest on cited
standards, exact implementation support, interoperability tests, and hefe3's own
risk assessment. Do not infer that a cryptographically relevant quantum computer,
or a practical attack on a particular primitive, exists merely because the
statement announces a readiness effort.

### Workshop objective

Prepare a complete implementation plan for **hybrid, crypto-agile post-quantum
cryptography across the whole hefe3 monorepo**, including:

- SSH, TLS, certificate, key, trust-anchor, and secret-recipient lifecycles;
- every physical machine, VM, BMC, management path, persistent secret, backup,
  application protocol, signing workflow, and relevant first-party tool;
- an explicit disposition for inactive prototypes, external dependencies,
  protocols without interoperable PQC support, and symmetric cryptography;
- reversible, observable rollout and rollback procedures; and
- a durable, easy-to-find inventory showing which algorithm protects which
  system, with named owners and update rules.

The result must distinguish what can be implemented now from what must wait for
a protocol, upstream project, public CA, remote peer, or client ecosystem.

### Non-goals

- Designing primitives, KEM combiners, certificate formats, wire protocols, or a
  new general-purpose cryptographic library.
- Treating a KEM/cipher search-and-replace as a fleet migration.
- Replacing healthy symmetric cryptography merely because it is not called
  "post-quantum."
- Declaring unsupported external systems "done" through a compensating control.
- Retrospectively making already-recorded ciphertext or already-issued
  classical signatures post-quantum.

## 2. Required workshop outputs

The coordinator is the single integrator for these repository artifacts; other
agents return findings without editing shared files:

1. **`docs/security/post-quantum-cryptography.md`** — the complete target design,
   decisions, dependencies, work packages, rollout waves, validation strategy,
   exception register, and living maintenance procedure.
2. **`docs/security/cryptography-inventory.md`** — the canonical living algorithm
   and key-location inventory specified in section 11.
3. A final review report in the workshop response containing unresolved owner
   decisions, conflicting evidence, abandoned alternatives, and a coverage
   cross-check. Append durable decisions to the main plan rather than creating a
   pile of unowned status documents.

The main plan must contain directly usable work packages, not only principles.
Each work package needs an owner, dependencies, exact files/configuration to
change, exact commands to run during implementation, affected key/certificate
lifecycles, positive and negative tests, rollout order, rollback, documentation
updates, and residual risk.

**No production mutable operation is authorized by these outputs.** Live key
creation, secret rekeying, deployment, authorization changes, revocation, and
retirement each require a separate owner-approved implementation step.

## 3. Non-negotiable technical positions

### 3.1 Separate key establishment from authentication

These are independent migration planes:

- **Key establishment/KEM:** protects session or stored-data confidentiality. A
  sound hybrid key-establishment scheme can reduce harvest-now/decrypt-later
  (HNDL) exposure for new sessions and new ciphertext.
- **Authentication/signature:** proves a server, user, issuer, artifact, or
  message identity. Replacing a KEM does not change SSH host/user keys, TLS
  certificate signatures, ACME account keys, OIDC/JWT signatures, DKIM, Git or
  Minisign signatures, federation keys, or WireGuard peer authentication.
- **Symmetric encryption, MACs, hashes, and password KDFs:** have different
  quantum risk and migration needs. Record them accurately rather than grouping
  them under "TLS keys" or "SSH keys."

In particular, enabling hybrid SSH or TLS key exchange normally **does not
require replacing the long-term SSH host key or TLS certificate key**. Conversely,
rotating an Ed25519/RSA key to another classical authentication key does not make
session establishment post-quantum. New keys are required only where the selected
protocol migration calls for them, where an identity must be separated, or where
existing material must be replaced for an independently documented reason.

### 3.2 Define hybrid precisely

For this project, hybrid key establishment means one protocol-native, reviewed
construction that incorporates both a classical component and a standardized
post-quantum component into the same established key. Its intended security
property is that confidentiality remains secure if at least one component
remains secure, under the construction's stated assumptions. Its downgrade and
transitional-alternative behavior must be explicit. Hybrid authentication is a
separate property and requires an explicit verifier policy; "verify either
signature" is alternative acceptance, not hybrid authentication.

- Start with standardized ML-KEM (FIPS 203) plus a classical ephemeral exchange
  for online confidentiality, but select exact groups and protocol names only
  after support verification.
- Evaluate ML-DSA (FIPS 204) and SLH-DSA (FIPS 205), where relevant, as candidate
  signature primitives—not as automatic drop-in replacements. Protocol support,
  signature/key sizes, verification policy, performance, and archival semantics
  decide suitability.
- Use the TLS or SSH implementation's standardized/reviewed hybrid mechanism.
  Never concatenate shared secrets, keys, ciphertexts, or signatures in
  first-party code and call the result hybrid.
- Multiple independent recipients or "verify either signature" policies normally
  provide alternative acceptance, not hybrid security. If two components must
  both be required, document the verifier semantics and availability tradeoff.

A classical option and a PQ option offered independently to different clients is
a migration compatibility mode, not proof that each negotiated connection is
hybrid. Inventory and metrics must record the actual outcome.

### 3.3 Never confuse configuration with negotiation

The effective state has three different sources:

1. the standard or target recommendation;
2. what the evaluated package was built to support; and
3. what each configured and running peer actually negotiates.

A certificate's public-key type does not reveal the TLS/SSH KEX. An OpenSSH
`KexAlgorithms` list or TLS group preference does not prove a peer selected the
first entry. Package version strings alone do not prove support because build
flags, provider/library closure, and peer versions matter.

Every deployed online-protocol work package must define live verification using
implementation telemetry where available, otherwise controlled client probes,
and must record any remaining observability limitation. Where clients vary,
include a compatible-client matrix and explicit detection or bounded acceptance
of classical fallback. Offline encryption and durable-signature work packages
instead require real encrypt/decrypt or sign/verify tests with current and
historical artifacts and explicit verifier policy.

### 3.4 Preserve security during algorithm replacement

Crypto agility does not mean unrestricted fallback.

- Every profile has explicit preferred, permitted transitional, and forbidden
  algorithms.
- A failed hybrid negotiation must not silently enable an obsolete or vulnerable
  algorithm.
- Classical fallback during a public-service transition needs an owner-approved
  interoperability justification, telemetry where possible, and a retirement
  decision.
- An emergency transition may choose a different safe hybrid or classical-only
  mode if a hybrid component is broken, but that is an explicit incident decision,
  not an automatic library default.
- Rollback must preserve an authenticated administrative path and the ability to
  decrypt existing secrets/backups. Rolling back software does not undo a key or
  certificate transition already learned by peers.

### 3.5 Do not mis-model stored-secret recipients

Agenix/age is a high-priority HNDL surface in this repository. A critical design
constraint is:

> Adding one classical recipient and one PQ recipient side by side is not hybrid
> encryption: either recipient may independently unwrap the file key.

The secrets workstream must find or propose a supported envelope/format whose
single decryption path actually combines classical and PQ protection, or record
a blocker. It must not patch age ciphertext by hand or invent a recipient stanza.
Nested encryption or layered tools may only be proposed after a separate review
of format stability, key ceremonies, restore compatibility, and operational
failure modes; it is not the default answer.

Re-encrypting a secret for new recipients and rotating the wrapped application
secret are separate operations. Old Git/Nix-store ciphertext remains available
to an attacker, so removing an old recipient cannot change what an already-harvested
copy exposes. The plan must identify which payloads also need rotation and which
old identities must remain available, securely isolated, for historical restores.

## 4. Repository bootstrap map

These are starting leads from a static read of the working tree, not a verified
runtime baseline or permission to omit further discovery. Agents must verify
references, expand each row to all consumers, and label runtime-only facts as
unknown until observed.

| Area | Starting evidence and required coverage |
|---|---|
| Repository/release model | Non-flake Nix/readTree; `nixos-26.05` plus selected unstable packages (`default.nix`, `ops/nixos.nix`, `third_party/npins/sources.json`). Nightly updates and deployments are in `ops/modules/fleet-upgrade.nix` and `fleet-upgrade.sh`; the visible job updates a separate checkout, so `main` is not automatically the deployed pin. |
| SSH administration | Shared OpenSSH/Tailscale SSH in `ops/vms/x86/vm-base.nix:105-118`; ACLs and user public keys in `ops/acl/` and `users/*/keys/`; deployment and ProxyJump flows in `ops/nixos.nix:243-444`; remote builders and nightly fleet deployment from lampadas. Include caladan, lishash, rou, all physical hosts, all VMs, and all four BMCs. |
| Separate SSH identities | Main-system host keys, initrd host keys on medano/lampadas/lernaeus/parella, constrained fleet-unlock identities, SFTPGo's SFTP listener on data, soju CertFP identities, sshrouter/sshub host keys, Git SSH signing keys, known-host pins, and `StrictHostKeyChecking=accept-new` paths. Do not collapse these into one key-rotation task. |
| Public TLS | naraj terminates ACME-backed HTTPS, WSS, and native IRC TLS and proxies many upstreams over plaintext bridge HTTP/IRC (`ops/vms/x86/naraj/default.nix`). The IRC listener has an RSA-2048 bootstrap certificate and a distinct ACME post-issuance reload (`naraj/default.nix:352-429`). Test every public vhost, native IRC, and backend boundary separately. |
| Private/other TLS | Independent ACME on mail; file renewal in `ops/vms/x86/modules/tailscale-cert-renew.nix`; tailscaled Serve on rss and lampadas; age-provided certificates on data and lampadas; arr's private configuration; Sunshine's inner self-signed HTTPS; Agate's persistent self-signed Gemini TOFU certificate (`ops/modules/emile-space-gemini/`). Check actual renewal/reload behavior, not just certificate paths. |
| Secrets at rest | `ops/secrets/secrets.nix` has one admin plus host Ed25519 recipients and 38 declared secret files. `ops/secrets/mkSecrets.nix` intentionally makes age ciphertext publicly available through the Nix store. Also cover arr's independent age scripts, photo/data legacy identity paths, public contact-key reuse, and non-age secret flows such as code VM provider configuration. Never inspect plaintext payloads for this inventory. |
| Backups/storage | Shared restic/CIFS Storagebox design in `ops/vms/x86/modules/backups.nix` and `ops/modules/storagebox.nix`; broad shared age recipients for restic and CIFS credentials; configured retention up to 15 years generally and 75 years on some lampadas/mail jobs. Include medano copies, rsync, SMB/CIFS transport, NFS, ZFS AES-256-GCM, LUKS, remote unlock over initrd SSH, and restore drills. |
| Overlay/non-TLS transport | Tailscale/WireGuard and runtime control-plane state, Mullvad WireGuard on rou, the proposed—not currently deployed—NetBird migration, Mosh after SSH bootstrap, Kubo/libp2p TCP/QUIC, Sunshine media, CIFS/SMB, NFS, MQTT, Semtech UDP/GWMP, and plaintext bridge services. Inner hybrid TLS can protect application content inside a recorded tunnel, but does not convert the outer tunnel or its metadata/control plane to PQC. |
| Identity/federation | Authelia's age-held OIDC issuer key, JWKS behavior, OIDC clients, symmetric session/storage/JWT/HMAC keys, WebAuthn and TOTP (`ops/vms/x86/auth/`); GoToSocial actor/federation keys; IRC SASL/CertFP; Sunshine pairing; NOMOI/Kubo identities and durable trust artifacts. Separate asymmetric signatures from bearer tokens and password verifiers. |
| Durable signing | Git SSH-format commit signing on caladan/lishash, NNTP Minisign signatures in `ops/pkgs/nntpc/`, upstream Nix cache trust roots, unsigned internal Nix substitution on lernaeus, and the unassigned `ops/machines/aarch64/minisign.pub`. Historical verification and future signing need separate policies. |
| First-party application crypto | Inspect Xilebo's Ed25519/X25519 identity/X3DH, federation and JWT-like token code, and unused mTLS helpers; HITM's local ECDSA interception CA; custom sshrouter/sshub SSH handling; r2wars/Makhor/Miki tokens; ChirpStack/LoRaWAN/Meshtastic; and Amalthea's incomplete OIDC flow. Xilebo is not shown deployed by `ops`; inactive and development code still receives an explicit scope decision. |
| External/runtime unknowns | Mailserver DKIM generation/state, external DNSSEC/DANE, remote SMTP/fediverse/IRC/Gemini clients, Tailscale ACLs and Funnel state, Mullvad capabilities, actual NOMOI/Kubo/GoToSocial key types, and deployment status of prototypes. These require runtime or upstream evidence; never guess them from filenames. |

### Initial repository-specific cautions

- naraj is a shared public ingress and needs a serial, immediately verified
  rollout. `demo01` may be an SSH pilot; it is not evidence of TLS ingress
  compatibility.
- The common VM base simplifies SSH policy, but rou, physical machines, BMCs,
  initrd, SFTPGo, and custom SSH tools need separate validation.
- medano is both ProxyJump and hypervisor; lampadas drives nightly deployment and
  participates in reciprocal disk unlock. Change these only after client and
  lower-risk server paths are proven and out-of-band access is confirmed.
- Public and Tailscale-issued TLS may retain classical certificate authentication
  during an initial hybrid-KEX phase. Record that residual risk explicitly rather
  than hiding it behind a "PQC enabled" label.
- data/lampadas static age certificates, soju renewal behavior, Agate TOFU, ACME
  account keys, and independent mail TLS do not inherit naraj's migration for
  free.
- Existing Nix store-signature bypasses and plaintext internal links are separate
  trust decisions; do not silently rewrite their security architecture in the
  same change as PQC KEX enablement.

## 5. Swarm organization and evidence discipline

### 5.1 Roles

| Role | Responsibility |
|---|---|
| Coordinator/integrator | Maintains scope and dependency graph, assigns unique workstream scopes, resolves duplication, obtains owner decisions, and alone writes the two final documents. |
| Standards and support verifier | Checks NIST/IETF/OpenSSH/TLS/age/vendor sources and exact pinned package capabilities. Provides dated URLs, document/version identifiers, and distinction between finalized, draft, experimental, and deployed support. |
| Workstream agents | SSH/deployment; TLS/PKI/special protocols; age/secrets/storage/backups; overlays/non-TLS; identity/federation/durable signing; first-party applications and external dependencies. Each follows section 4 without editing another stream's plan. |
| Crypto-agility/documentation designer | Designs the minimal policy/profile architecture and the living inventory schema; identifies all consumers and drift checks but does not dictate unsupported universal algorithm names. |
| Build/test/release planner | Maps exact evaluation/build/test/deploy commands, client matrices, canaries, observability, fleet ordering, safe operator checkpoints, and rollback. Respects current Nix and nightly upgrade behavior. |
| Independent security reviewer | Challenges hybrid/downgrade claims, recipient logic, key reuse, old-ciphertext exposure, incomplete coverage, weak runtime evidence, and unsafe rollback. Does not merely proofread. |

Use parallel agents for discovery and independent design, not as concurrent
writers or deployers. The coordinator serializes any shared conclusions. A simple
file-ownership matrix must accompany more detailed implementation planning:
shared pins, shared Nix modules, and deployment each have one owner.

### 5.2 Evidence rules

Every material statement is one of:

- **CONFIRMED-CONFIG:** directly supported by a tracked file and line.
- **CONFIRMED-RUNTIME:** obtained through an owner-approved read-only check with
  host, command, and date recorded, without sensitive output.
- **CONFIRMED-UPSTREAM:** supported by a cited standard/source/release matching
  the exact implementation/version.
- **ASSUMPTION:** explicitly labeled and has a validation task.
- **UNKNOWN:** missing evidence; never silently treated as absent or secure.

Do not read/decrypt `.age` payloads, private keys, ignored private configuration,
or unrelated user files merely to complete a table. Owner-approved runtime checks
must be minimally privileged and metadata-only. Never put private keys,
passwords, tokens, bearer credentials, decrypted secret names beyond existing
metadata, or sensitive runtime dumps in documents, prompts, logs, or tool output.

For standards research, record whether algorithm identifiers and hybrid formats
are final or still drafts. If an algorithm is supported only experimentally,
confine it to a lab plan with an explicit production blocker.

### 5.3 Mandatory report template for every workstream

Each agent returns:

1. **Coverage:** hosts, services, paths, protocols, consumers, and explicitly
   excluded files/directories with reasons.
2. **Current-state evidence:** algorithm by purpose (KEX/KEM, authentication,
   certificate signature, symmetric cipher, MAC/hash/KDF), exact package/library
   paths, key ownership/storage location metadata, trust distribution, retention,
   and supporting citations.
3. **Exposure:** HNDL, future active authentication, durable signature/artifact,
   offline-password, availability, and supply-chain considerations; data
   lifetime and remote-peer dependencies.
4. **Target alternatives:** preferred standardized hybrid design, rejected
   alternatives with reasons, required versions, client/server gates, and
   expected performance/size effects.
5. **Key lifecycle:** create/reuse/separate/rotate/retain/revoke/destroy decisions
   for every identity; no private material in the report.
6. **Implementation work packages:** exact file edits and command runbooks with
   placeholders for secrets, prerequisites, per-host order, validation, rollback,
   and expected documentation rows.
7. **Exceptions and dependencies:** unsupported peers/upstreams, owner choices,
   compensating controls, and what "complete" can honestly mean.
8. **Coverage handoff:** ledger IDs added or updated and queries passed to other
   workstreams.

The independent reviewer returns a contradiction list and acceptance verdict,
not a competing rewrite. Majority agreement among agents is not evidence.

## 6. Workshop operating sequence

### Gate 0 — scope and safe discovery

The coordinator establishes the host/service universe, distinguishes live from
inactive configuration, assigns ledger IDs, and requests approval for any
read-only live metadata checks. Review current dirty worktree state before any
later editing stage and preserve unrelated owner changes.

**Exit:** Every row in section 4 has an owner; there is an explicit list of
special deployments (arr, code, rou, BMCs, mail, caladan/lishash, lankiveil) and
external/runtime-only systems; no agent will generate keys or deploy.

### Gate 1 — current-state and capability baseline

Discovery agents work concurrently. The support verifier produces a matrix of
exact evaluated/runtime versions versus standardized hybrid KEX, authentication,
certificate, and envelope support. Include both ends of every controlled path.

Specifically resolve the actual SSH KEX/host-auth/cipher/MAC baseline; TLS named
groups, protocols and certificate chains; age recipient format and supported
plugin/extension model from metadata and upstream docs; restic repository/KDF
and CIFS transport; and mail/DKIM/DNSSEC state. A static repository cannot prove
these by itself.

**Exit:** The inventory has current/unknown values for every ledger row. All
"supported" claims have versioned evidence. Unknowns have assigned discovery
steps or explicit owner-approved exceptions.

### Gate 2 — target architecture and algorithm agility

The design agents draft protocol-specific target profiles and the shared
inventory, key ceremonies, test plans, and cost estimates. Cross-review every
shared path: deployment ProxyJump, Tailscale plus inner HTTPS, age containing
other private keys, OIDC through naraj, backups containing application identity
keys, and NetBird dependencies.

**Exit:** Exact algorithms/formats are either selected with citations and tested
support or marked blocked. No proposal relies on homegrown hybrid composition.
The policy model and inventory schema pass independent review.

### Gate 3 — implementation synthesis and adversarial review

The release planner turns workstreams into dependency-ordered waves. The security
reviewer tests the plan against downgrade, lockout, irreversible secret loss,
incorrect hybrid claims, stale documentation, incomplete client coverage, and
rollback failure. The coordinator resolves gaps and escalates only genuine owner
choices.

**Exit:** Every work package defines acceptance tests, the evidence later
operators must collect, and a rollback runbook with explicit boundaries. Every
ledger ID is assigned to an implementation work package, deliberately deferred
with reason, or marked out of scope with owner approval. Any support claims
backed by lab tests cite those tests; production rollout and rollback results
remain future acceptance evidence. The final documents contain no unlabeled
guesses.

## 7. Target crypto-agility architecture to ratify

Prefer a small set of **named, protocol-specific policy profiles**, with thin
adapters at each service, over a global list of algorithm strings.

### 7.1 Suggested structure

The workshop should consider the following layout and simplify it if possible:

- `docs/security/post-quantum-cryptography.md`: target policy, rationale,
  exceptions, rollout state, and operating procedure.
- `docs/security/cryptography-inventory.md`: human-readable current and target
  state, keyed by stable ledger IDs.
- `ops/modules/crypto-policy.nix` or a similarly small new module: typed profile
  definitions and validation, only if the evaluated design has real configuration
  consumers.
- Service-specific adapters in the existing modules/VM configurations: translate
  one profile into nginx/OpenSSL, OpenSSH, application, or test settings. No one
  universal spelling mapper.
- Optional read-only Nix evaluation/report attributes for configured profiles and
  evaluated package versions. Generate reports on demand rather than committing
  a second generated inventory that will drift.

Do not add a large abstraction before two or more real consumers demonstrate its
value. A well-maintained inventory plus explicit service configuration is better
than a policy framework that falsely implies Tailscale, age, and OpenSSL accept
interchangeable settings.

### 7.2 Profile contents

Each protocol profile must describe:

- stable profile and ledger IDs;
- purpose and threat addressed;
- exact protocol/group/key/signature identifiers and standard/version citations;
- preferred hybrid, transitional compatibility options, and forbidden settings;
- minimum client/server/library versions and feature/build requirements;
- authentication versus KEX state separately;
- rollback profile and whether rollback is safe after keys/trust have changed;
- owners, discovery/verification commands, and links to relevant service adapters.

Package/source pin updates happen through the existing npins process and have one
owner. The plan must account for the nightly checkout potentially differing from
`main` and must not infer "current" from root `pkgs` on an aarch64 Darwin admin
machine.

### 7.3 Algorithm replacement runbook

Every future algorithm replacement should follow the same checked-in procedure:

1. **Trigger and assess:** advisory/standard change, interoperability need, or
   routine review; identify all inventory/profile references and exposed data.
2. **Add candidate support:** update the owning profile and adapters, or the
   service/application directly where no useful adapter exists, together with
   evidence, package requirements, tests, and inventory changes in the same
   review. Run a confirming drift search for unprofiled uses. Adding a new option
   is not yet enforcement.
3. **Evaluate/build:** validate every affected host and package closure, not just
   the profile declaration. Fail on unknown profile/algorithm names where the
   tool allows it.
4. **Lab/interoperability:** test successful hybrid negotiation, each allowed
   compatibility path, forbidden downgrade rejection, performance and message
   sizes, key rollover, renewal/reload, and restore.
5. **Canary and staged rollout:** update clients/peers as required, then a
   low-risk endpoint; confirm real negotiated algorithms before expanding.
   Serialize shared ingress, deployment anchors, and database/identity changes.
6. **Retire or respond:** remove a retired compatibility option only after its
   acceptance gate. For a known vulnerability, follow the incident-approved safe
   profile immediately rather than waiting an ordinary deprecation window.
7. **Verify and document:** publish runtime evidence and update current state,
   exceptions, last-verified dates, rollback, and key-retirement state in the
   same change.

A configuration revert is not sufficient rollback if clients learned a new key,
an old key was destroyed, a secret payload rotated, or durable signatures were
published. Each work package must define those boundaries explicitly.

## 8. Required key and certificate lifecycle plans

The final plan must contain a per-identity runbook, grouped at least as follows.
"Create" below is a planning requirement, not authorization to create real key
material during the workshop.

| Identity/class | Decisions and runbook content the plan must include |
|---|---|
| Interactive/admin SSH user keys | Current uses across ACLs, Git and age; exact supported target authentication; overlap of old/new authorized keys; per-user enrollment and independent recovery; hardware-backed possibilities; known-host/allowed-signers impact; evaluation of separating currently reused admin/contact identities. |
| Normal OpenSSH and SFTP host keys | Generate/retain only as required by target authentication; secure provisioning; known-host and accept-new replacement; validation through direct and ProxyJump paths; distinguish host authentication from KEX enablement; rekey dependent age recipients without losing restore access. |
| initrd and fleet-unlock keys | Separate medano/lampadas/lernaeus/parella identities and known-host stores; forced-command constraints; reciprocal unlock dependencies; out-of-band console/BMC recovery; boot-time test before permitting unattended reboot. |
| Application SSH identities | SFTPGo, soju CertFP, sshrouter/sshub, remote Nix builders, rsync and Tailscale SSH trust. Include peer fingerprint registration and upstream limitations rather than assuming OpenSSH server configuration covers them. |
| Public ACME leaves/accounts | All naraj and mail certificates, IRC stream renewals, account-key storage/rotation, CA/chain signature constraints, challenge continuity, initial placeholder replacement, client compatibility, reload, rollback and rate-limit-safe test approach. |
| Private/static/Tailscale certificates | data, lampadas, arr, irc/soju, lernaeus/Sunshine, rss Serve and lampadas named services; private key ownership and renewal automation; actual consumer reload; dependencies on runtime tailnet state and the proposed NetBird migration. |
| Agate Gemini identity | Preserve or deliberately replace the persistent TOFU identity; client matrix; fingerprint change communication; backup/restore; assess what Agate and named Gemini clients actually support. KEX upgrades and certificate identity changes must be independent decisions. |
| age/agenix recipients | Admin and per-host identities, old/new recipient visibility, decryption tests on every consumer, rekey commands using placeholders, arr scripts, legacy RSA paths, payload rotation matrix, old ciphertext exposure and offline recovery identities. Never treat recipient addition as hybrid. |
| OIDC/JWT/WebAuthn and application signing | Actual issuer/JWKS algorithm and `kid` overlap, relying-party cache behavior, token expiry, authenticator support, federation/CertFP trust, NOMOI/Kubo/GoToSocial remote compatibility, and historical verification. Larger PQ artifacts require token/JWKS/header/storage/MTU tests. |
| Git/Minisign/Nix/durable artifacts | Signing-key creation or retention, trust-root distribution, verification of old artifacts, whether independent dual signatures are meaningful, signer/verifier versions, and timestamp/archive policy. Do not rewrite history to imply old signatures were PQ. |
| Wrapped payloads and special assets | TLS/SSH/OIDC/WireGuard/API/session/disk keys inside age remain governed by their own protocols. The cold-storage Bitcoin WIF and any similar external asset keys need a separately approved custody decision, not an incidental repository-wide rotation. |

For every key or certificate actually created during later implementation, the
runbook must specify:

- approved device/host, exact tool/version/algorithm command, entropy/source and
  hardware-backed option where appropriate;
- owner, purpose, algorithm and public fingerprint/identifier, subject/SANs and
  validity where relevant;
- private storage path and permissions, secure backup/escrow if required, and a
  prohibition on committing it or copying it into the Nix store/logs;
- trust/authorized-key/JWKS/DNS distribution and staged old/new overlap;
- validation using the actual consumer, renewal/reload behavior, and recovery;
- revocation and retirement triggers; before destruction, document operationally
  retained ciphertext and backup copies, successful restores for every required
  retention class, and an owner-approved destruction decision. Prove that no
  required operational restore still needs the old private key; if coverage is
  incomplete or uncertain, retain it securely offline. Historical or
  attacker-held ciphertext remains documented as exposed, not represented as
  erased;
- all dependent inventory rows and dependent secret rekeys.

Use placeholder names such as `<new-admin-public-key>` and `<backup-output>` in
planning commands. Real key generation happens only in the approved ceremony on
the intended device. Public fingerprints and metadata are suitable for the
inventory; private values are not.

## 9. Required implementation tracks in the final plan

The coordinator may resequence tracks where evidence supports it, but must retain
the dependencies and acceptance gates.

### Track A — safety, baseline, documentation, and lab

- Reconcile configured hosts, running hosts, package pins and nightly checkout.
- Freeze only conflicting automated configuration rollout when necessary; do not
  disable ordinary security updates without an owner decision.
- Create the inventory/policy scaffolding and a repeatable isolated test
  environment using the exact package/library pairs.
- Confirm console/BMC/libvirt recovery and age/restic/ZFS/LUKS restore before
  changing their prerequisites. Do not treat existing magic rollback or a Nix
  generation as universal application/crypto rollback.
- Establish baseline negotiation, handshake latency/CPU/size, client tests, and
  renewal/restore evidence.

### Track B — SSH/deployment hybrid KEX

- Upgrade/validate clients before servers require anything; explicitly include
  caladan, lampadas automation, medano ProxyJump, final VMs, initrd, BMC, SFTP
  and custom implementations.
- Offer a verified standardized hybrid KEX alongside only explicitly retained
  compatible KEX options; observe negotiated KEX and host-authentication
  algorithms independently.
- Pilot a low-risk ordinary VM and a controlled client, then expand; preserve the
  direct bridge/public recovery path. medano, lampadas and remote unlock are last.
- Test old/new authorized keys separately from KEX. Any new host/user
  authentication keys follow section 8 and do not masquerade as a KEX change.
- Define when classical fallback is allowed and how known-host changes, re-imaged
  VMs, old generations, and fail-open clients are handled.

### Track C — TLS and special transports

- Split naraj HTTPS/WSS, raw IRC TLS, mail, private nginx/Tailscale certificates,
  tailscaled Serve, Agate, Sunshine, SMTP clients, Kubo/libp2p/QUIC and custom Go
  TLS into their own work packages.
- Start by offering a verified hybrid group with safe compatibility behavior,
  then measure controlled-client negotiation before considering enforcement on
  managed paths. Public arbitrary clients require a documented compatibility
  policy.
- Treat a classical ACME/TOFU certificate chain as an explicit interim
  authentication exception, unless the exact ecosystem supports a reviewed PQ or
  hybrid authentication mechanism and all required clients accept it.
- Avoid ACME production-rate-limit experiments. Test issuance against an approved
  staging/private setup while testing actual production reload/non-disruption
  separately.
- Test non-browser clients and raw protocol listeners; native IRC and Gemini are
  not covered by browser tests. Test every renewal timer and service reload.
- Plaintext naraj-to-backend and other non-TLS hops need independent scope and
  threat decisions; they do not become protected by the public edge's hybrid KEX.

### Track D — secrets, backups, and persistent data

- Establish an interoperable and reviewable hybrid envelope before changing the
  fleet's secret format. Include implementation provenance, plugin distribution,
  offline recovery tooling, deterministic restore tests, and long-term format
  support.
- Sequence rewrap versus payload rotation explicitly. During a transition that
  retains classical-only recipients, mark confidentiality as transitional, not
  fully hybrid.
- Test decryption on every recipient host and admin recovery path before deleting
  or retiring old access. Separate removal from login authorization from secure
  retention for historical decryption.
- Rank payload rotation by old-ciphertext sensitivity: identity/signing keys,
  VPN keys, disk/restic/storage credentials, API/bearer tokens and symmetric
  application keys have different consequences and procedures.
- Analyze broad shared restic/CIFS access and unnecessarily shared admin/host
  identity reuse, but do not silently combine a least-privilege redesign with
  the first PQC change.
- Record restic's actual repository protection and the long retention window;
  do not recreate healthy AES-encrypted repositories without evidence of need.
  CIFS/NFS/SMB transport and old stored snapshots receive separate findings.

### Track E — authentication and durable signatures

- Plan OIDC issuer/JWKS rollover with key identifier overlap and relying-party
  cache/token expiry tests; WebAuthn authenticator support is its own dependency.
- Plan GoToSocial federation, IRC CertFP, NOMOI trust anchors/mandates, Kubo peer
  identity and Sunshine pairing with remote peer/version evidence.
- For Git, Minisign, Nix caches and other durable artifacts, define future signing,
  old-signature verification, trust distribution, revocation, and archival
  acceptance. A new signature beside an old one only helps if verifier policy is
  correct and durable.
- Where PQ authentication is not interoperable, use a dated exception with the
  upheld classical trust boundary and compensating controls. Do not invent an
  `alg` value or certificate extension and push it to production clients.

### Track F — first-party protocols and external exceptions

- Xilebo requires a design and deployment-status review before production PQC
  work; its custom identity/X3DH/federation protocol cannot be made agile merely
  by renaming key variables. Require specialized review and wire/version/backward
  compatibility planning.
- HITM, sshub/sshrouter, r2wars/Makhor/Miki, Amalthea, ChirpStack and device
  protocols receive targeted plans based on actual use. Do not accidentally
  rewrite vendored libraries or inactive sibling implementations.
- Mullvad, Tailscale, the planned NetBird migration (including features without
  drop-in equivalents), public CAs, arbitrary MTAs/fediverse peers and external
  DNS may block end-to-end PQC. Track upstream
  evidence, reconsider provider/design only through an explicit decision, and
  document what an inner protected protocol does and does not cover.
- Symmetric device/session keys, Argon2/bcrypt/yescrypt/TOTP, random bearer tokens
  and content hashes receive accurate classifications and appropriate rotation or
  hardening tasks only where independently justified.

## 10. Validation, rollout, and rollback acceptance matrix

The final work packages must include all applicable rows, with exact commands and
expected evidence selected after version verification.

| Layer | Minimum required evidence |
|---|---|
| Static/configuration | Evaluate affected configurations through their actual `ops.nixos`, `ops.darwin`, and BMC entry points with `--show-trace` and unique result links; build test/system/package closures; verify effective generated config with tools such as `sshd -T`/`nginx -t` where applicable. **Never evaluate `code` with its real ignored provider configuration during discovery or routine validation:** that configuration contains inline credentials which `builtins.path` imports into the Nix store. Use synthetic non-secret input or an owner-approved non-secret-injecting test harness. Document arr's gitignored `private.nix` dependency and leave its evaluation explicitly blocked until a safe owner-provided configuration exists. Do not treat either exception as an absent host. |
| Profile/unit tests | Profile resolution, unknown/empty algorithm handling, forbidden fallback, duplicate/ambiguous identity, old/new overlap, adapter-specific spellings, and inventory-to-profile consistency. Do not require a new universal test framework for trivial data. |
| Protocol interop | Exact client/server version matrix; positive hybrid negotiation; each explicitly allowed compatibility path; rejection of forbidden downgrade; authentication success/failure independently; both directions and every SSH hop where relevant. |
| Key/certificate rollover | Old and new trust distribution, known_hosts/authorized_keys/JWKS/DNS/TOFU behavior, cached clients, outstanding sessions/tokens, revocation, operator recovery, and no accidental authorization broadening. |
| Renewal/runtime | Reboot, service restart, ACME/Tailscale renewal, age-provided certificate replacement/re-encryption and consumer reload, nginx/mail/soju/Agate/application reloads, fail closed/open behavior, and live observed KEX/certificate/signature metadata without private values. |
| Persistence/recovery | age decrypt as every required consumer/admin, old and new ciphertext where required, restic restore, disk/unlock path, offline recovery tool availability, old Nix generation behavior, and documented retention/destruction gates. |
| Performance/resources | KEX and signature CPU/latency, handshake and certificate/JWKS/JWT sizes, header limits, fragmentation/MTU, mobile/Gemini/mail/hardware authenticator effects and concern-specific measurements. Do not invent a generic performance budget. |
| Deployment safety | Unique build result links for parallel evaluation, one release operator per target, canary health gates, naraj serial verification, VM then medano ordering consistent with nightly behavior, lampadas/unlock last, and confirmed out-of-band access. |
| Adversarial review | Test negotiation with the PQ component withheld, force unsupported clients, model compromise of one hybrid component, check age recipient OR semantics, old ciphertext/Git history, stale trust caches, rollback to non-hybrid config, and misleading "PQC enabled" documentation. |

Observability must avoid recording secrets or sensitive session content. Record
algorithm identifiers, peers/roles, timestamps and success/fallback counters where
supported and proportionate. A dashboard is not a prerequisite if simple logs,
probes and release checks are sufficient.

Rollback gates must say whether they restore **connectivity**, **authentication**,
**confidentiality**, **signature trust**, or **decryption**. A Nix profile revert
may restore only the first. Historical captured traffic and published signatures
cannot be rolled back.

## 11. Canonical algorithm inventory and maintenance rule

### 11.1 Required location and discoverability

The workshop must establish **`docs/security/cryptography-inventory.md`** as the
canonical inventory and **`docs/security/post-quantum-cryptography.md`** as the
policy/roadmap. As part of the first documentation work package:

- link both from the root `README.md` (preferably a concise "Cryptography and
  post-quantum migration" entry near "Identity and certificates");
- link the inventory from `ops/secrets/README.md` for age/recipient changes and
  from relevant service runbooks where this avoids duplication;
- do not copy the same algorithm matrices into multiple manually maintained
  documents; link to stable ledger IDs instead.

The inventory file must begin with a prominent notice equivalent to:

> **Living security document — keep this inventory current.** Every change to a
> cryptographic algorithm, protocol policy, key/certificate identity, recipient,
> issuer, trust root, listener/client, or exception must update the corresponding
> row in the same change. The repository security maintainer owns the document;
> the named service owner supplies evidence for affected rows. Update affected
> rows after every relevant package pin update, security advisory, rollover,
> service onboarding/removal, or incident. Review all rows, stale runtime evidence,
> orphaned rows, and unresolved exceptions at least quarterly. Record runtime
> verification separately from declared configuration. Never store private keys
> or secret values here.

The final plan must replace the generic role with an actual agreed owner and a
service-owner mapping. It must define where review reminders live; a quarterly
cadence supplements rather than replaces same-change updates.

### 11.2 Inventory organization

Start with a concise summary of hybrid coverage and known exceptions, then group
rows by ledger ID and trust domain: SSH, TLS/PKI, secrets, storage/backups,
identity/signing, overlays, application protocols, and symmetric/KDF-only entries.

Each row must contain, where applicable:

| Field | Meaning |
|---|---|
| Ledger ID / owner / status | Stable identifier, accountable service owner, and `current`, `canary`, `target`, `blocked`, `exception`, or `retired`. |
| Endpoints and assets | Client -> server/hop, host/service, artifact or stored-data class, external peers, confidentiality/authentication purpose and data/artifact lifetime. |
| Current effective algorithms | KEX/KEM, classical component, PQ component, full hybrid/protocol identifier, host/user/client authentication, issuer/chain signature, symmetric cipher/MAC/hash/KDF as separate fields. Use `unknown` rather than blank. |
| Target and compatibility | Exact desired profile, preferred/transitional/forbidden algorithms, minimum versions, interoperability exception and expiry/review decision. |
| Configuration and runtime evidence | Source file:line, generated/effective config command, read-only negotiated-state command, package/library version/build evidence, date and result. |
| Key/certificate metadata | Public fingerprint/key or certificate identifier, private storage location metadata only, owner, recipients/trust distribution, creation/rotation/revocation/retention state and restore dependency. |
| Change/rollback links | Work package/ADR or change reference, validation record, rollback boundary and next review/trigger. |

Do not put a single value such as `Ed25519` in a generic "algorithm" column and
leave readers to guess whether it means host authentication, user authentication,
age recipient encryption or a Git signature. Do not use "TLS 1.3" as proof of PQ
KEX. Do not claim "hybrid" unless the negotiated or decrypting construction and
its evidence are identified.

### 11.3 Drift prevention

Keep the solution lightweight and real:

- Require an inventory checklist item in each cryptographic work package and code
  review. Update rows atomically with configuration/key lifecycle changes.
- If a Nix policy module is introduced, add evaluation-time checks for references
  to missing profiles/ledger IDs and for obviously invalid policy states.
- Add an owner-approved, read-only runtime report for effective SSH/TLS settings
  and, where feasible, negotiated outcomes. Label it as a point-in-time check;
  never fetch unpinned "latest" algorithm data during Nix evaluation.
- Reconcile the inventory after pin updates and during quarterly review; reconcile
  exceptions against upstream support so blocked items can graduate.
- Preserve history of target decisions in Git, but mark retired rows clearly and
  avoid turning the canonical file into an append-only incident log.

There is no root fleet CI convention at present. The plan may add a small Nix
check or documentation validation hook after demonstrating it locally, but must
not silently assume an existing CI system will enforce policy.

## 12. Final plan work-package and coverage format

Each implementation item should use this compact header before its detailed
runbook:

| Field | Required content |
|---|---|
| ID / title / owner | Stable ledger-linked identifier and one accountably executing role. |
| Scope/dependencies | Exact hosts, clients, paths, data, required preceding work and external approvals. |
| Current -> target | Current/unknown evidence and exact protocol-native target, including authentication and KEX separately. |
| Files and commands | Exact anticipated file edits and implementation/test commands, with secret placeholders and package-version prerequisites. |
| Key lifecycle | Reuse/create/rotate/distribute/retain/revoke/destroy decisions and restore implications. |
| Rollout/observability | Canary and waves, expected negotiation, health checks, fallback policy and pause/abort conditions. |
| Acceptance/rollback | Positive/negative/renewal/restore tests and precisely what rollback can and cannot restore. |
| Documentation/residual risk | Inventory rows to update and remaining classical/external/archival exposure. |

Close the plan with a **coverage matrix** mapping every discovered row to one of:

- implementation work package and wave;
- blocked external dependency and dated exception/review path;
- independent non-PQ hardening task; or
- owner-approved out-of-scope decision with reason.

Include all machine/VM/BMC classes and first-party application trees. Directory
enumeration, deployment exclusion lists and runtime-only state must be reconciled,
not treated as interchangeable complete inventories.

## 13. Owner decisions the swarm must surface

Agents should recommend defaults but must obtain an explicit decision where the
choice changes exposure or availability:

1. Is classical TLS/SSH authentication acceptable during the first hybrid-KEX
   stage? Recommended default: yes, publicly labeled as transitional, while PQ
   authentication has a separate interoperability plan.
2. On which controlled links must hybrid become mandatory, and on which public
   services is classical fallback temporarily required? Provide per-client
   evidence, not one fleet-wide answer.
3. Which browsers, OpenSSH clients, IRC/Gemini/mail clients, Moonlight/Sunshine,
   mobile apps and automated tools define the supported compatibility floor?
4. Which classes of payloads in historical age ciphertext must be rotated because
   that ciphertext is considered exposed in the threat model, and who can approve the
   resulting revocation/downtime?
5. What recovery identity and retention policy are acceptable for old decryption
   keys that can no longer safely authorize logins?
6. Are external-provider limitations (Tailscale, Mullvad, public ACME, remote
   federation/mail peers) accepted as dated exceptions, or do they justify a
   separate provider/protocol decision?
7. Which development/prototype trees are deployed, maintained or intentionally
   archived? In particular Xilebo, Amalthea, Miki, alternate r2wars code, HITM,
   sshub/sshrouter and special cryptographic assets.
8. Who owns the inventory and each service row, and where do the quarterly review
   and upstream-support reminders live?
9. What maintenance windows and fallback SLOs are acceptable for naraj, mail,
   auth, deployment anchors and reciprocal disk unlock?

If an answer is unavailable, the plan must keep the associated item blocked or
transitional rather than silently choosing the riskiest convenient default.

## 14. Definition of done for the workshop

The draft becomes an actionable workshop result only when an independent reviewer
can answer **yes** to all of the following:

- [ ] Every in-scope cryptographic use is inventoried by purpose, endpoint,
      algorithm, location metadata, evidence, owner and lifecycle, including
      current unknowns and symmetric-only uses.
- [ ] Exact current and required implementation/library support is evidence-backed;
      standards drafts, experimental features and runtime package differences are
      labeled correctly.
- [ ] SSH and TLS plans address hybrid KEX and long-lived authentication
      independently; required new SSH/TLS/PKI keys have complete ceremonies while
      unnecessary rotations are explicitly avoided.
- [ ] The age/secrets design does not confuse multiple recipients with hybrid
      encryption and accounts for publicly retained historical ciphertext,
      rewraps, payload rotations and offline restores.
- [ ] Each proposed hybrid construction is protocol-native and reviewed; custom
      cryptographic composition is absent.
- [ ] Named profiles/adapters cover repeated service configuration, while stable
      ledger IDs link every other known implementation and consumer. Routine
      replacements can enumerate known affected files from the inventory rather
      than starting with unexplained repository-wide discovery. The runbook still
      requires a confirming drift search for first-party, unprofiled, generated,
      vendored, or newly added uses and proves negotiation or artifact behavior
      without unsafe automatic downgrade.
- [ ] Every rollout wave has prerequisites, authorized operator checkpoints,
      compatible client evidence, positive/negative tests, renewal/restore tests,
      monitoring and accurate rollback boundaries.
- [ ] Public/external/unsupported protocols have visible residual risk and dated
      exceptions, not misleading completion claims.
- [ ] `docs/security/cryptography-inventory.md` and
      `docs/security/post-quantum-cryptography.md` are drafted at their canonical
      locations, linked from the root README in the documentation work package,
      and include the same-change/quarterly maintenance rule and named owners.
- [ ] No real secret/private key was exposed or generated into the repository, no
      production change was made during planning, and all remaining questions
      are explicit owner decisions rather than hidden assumptions.

Only after these gates pass should the repository owner approve implementation
work packages, beginning with the baseline/lab and low-risk canaries rather than
a simultaneous fleet-wide cutover.
