# Cryptography algorithm and key-location inventory

> **Living security document — keep this inventory current.** Every change to a
> cryptographic algorithm, protocol policy, key/certificate identity, recipient,
> issuer, trust root, listener/client, or exception must update the corresponding
> row in the same change. Relevant package pin/provider updates, security
> advisories, rollovers, service onboarding/removal, and incidents trigger updates
> to affected rows. Review every row, stale runtime evidence, orphaned rows, and
> unresolved exception at least quarterly. Record runtime verification separately
> from declared configuration. **Never store private keys, plaintext secret
> values, tokens, passwords, decrypted variable inventories, or sensitive raw
> runtime dumps here.**

- **Workshop review:** Independent Gate 3 verdict **accept** as a static planning inventory; runtime attestation remains future approved work
- **Policy and implementation plan:** [post-quantum-cryptography.md](post-quantum-cryptography.md)
- **Inventory owner:** **UNASSIGNED — repository owner must appoint the cryptography inventory maintainer (O-01)**
- **Validation owner:** **UNASSIGNED — repository owner must appoint the release validation maintainer (O-01)**
- **Initial evidence snapshot:** 2026-12-03; repository `6a57abc4655e5f5a98686459458bf0aedb2c17ba` plus visible workshop-document changes
- **Initial full-review due:** 2027-03-03, or sooner after any affected change/advisory
- **Recurring review location:** **UNASSIGNED — O-01**; same-change updates do not wait for quarterly review

## 1. How to read this inventory

This is the initial static/upstream baseline, not a live cryptographic attestation.
Unless a row explicitly supplies later evidence:

- **Runtime/artifact behavior is `UNKNOWN`.** No live host or production artifact
  was queried during the workshop. No row is marked `current hybrid`, `canary`, or
  `verified` merely because a package supports a candidate.
- **Current** describes tracked configuration/source. **Support** describes the
  pinned source or cited upstream implementation, not the deployed binary,
  provider, peer, or negotiated outcome.
- **Target/blocked/exception/independent-hardening/out-of-scope** is a disposition,
  not evidence that the current state changed. Route names refer to work packages
  in the [implementation plan](post-quantum-cryptography.md).
- File paths are relative to the repository root. Key paths identify storage
  metadata only. Public key/certificate identifiers may be added later after
  sanitized owner-approved verification; private values never may.
- Every initial row inherits the domain owner shown in its section heading and
  the initial review date above. An override names a different role/review. O-01
  must replace all role placeholders with accountable people/teams.
- Every row must eventually link its sanitized validation record and rollback
  boundary. Initially those point to its planned work package because no migration
  execution occurred.

### 1.1 Required child-purpose records

A service row never has one ambiguous "algorithm" field. Use child keys
`<ID>#<layer>:<purpose>@<peer-class>` whenever recording implementation evidence.
Applicable purposes are:

- `transport:kex`, `transport:cipher`, and `transport:mac`;
- `host-auth`, `user-auth`, `client-auth`, `peer-auth`, or `control-auth`;
- `leaf-public-key`, `handshake-signature`, `issuer-chain`, `acme-account-jws`;
- `recipient-envelope`, `payload-encryption`, `artifact-signature`,
  `federation-signature`, or `verification-policy`;
- `symmetric-encryption`, `MAC`, `hash`, `password-KDF`, `bearer-session`, or `RNG`.

For example, SSH KEX, host authentication, user authentication, and cipher/MAC
are separate outcomes. TLS KEX, leaf key, `CertificateVerify`, issuer chain, ACME
account JWS, bulk cipher and resumed-session coverage are separate. Public-key
types never establish KEX; TLS 1.3 never establishes PQC.

For each applicable child, implementation updates must record:

1. native current configured value and tracked source/effective-config command;
2. exact binary/package/provider/build support and dated standard citation/status;
3. sanitized observed runtime or artifact result, host/peer roles, UTC date, and
   whether synthetic/live and fresh/resumed;
4. preferred, transitional and forbidden identifiers, minimum clients, fallback
   acceptance and retirement gate;
5. public identity/fingerprint metadata, private storage location metadata,
   trust/recipient distribution, rotation/revocation/retention/restore state;
6. blocker and owner-approved exception as separate fields, plus next review and
   specific connectivity/auth/confidentiality/signature/decryption rollback scope.

Aggregate peer rows are permitted, but every controlled peer class must have its
own evidence. Unsupported values remain `UNKNOWN`, not blank. Tables below are
compact initial realizations of this schema; do not remove their distinctions
when adding evidence columns or per-child blocks.

### 1.2 Status meanings

| Term | Meaning |
|---|---|
| `current` | Existing declared/source behavior is described, with runtime unknown unless explicitly evidenced |
| `target` | A conditional migration design exists and has not yet passed all gates |
| `canary` | A work package has entered a named canary and supplied its evidence link; no initial row has this status |
| `blocked` | A specific protocol/standard/implementation/configuration prerequisite is unresolved |
| `exception` | An owner-visible compatibility/upstream/classical boundary remains; owner appointment/approval is still pending initially |
| `independent-hardening` | A real issue is not solved by the PQC migration and needs its own reviewed project |
| `retired` | The use is no longer active; concise evidence/retention history remains |

## 2. Coverage summary

| Domain | Entries | Initial route |
|---|---:|---|
| SSH | `SSH-001..015` | WP-10 KEX/trust; WP-11 auth lab; WP-60 custom implementations |
| TLS/PKI | `TLS-001..024` | WP-20 listener/client KEX; WP-21 lifecycle; blockers remain dated |
| Secrets | `SEC-001..012` | WP-30 envelope/identity; WP-31 special flows/payloads; WP-20/50 key owners |
| Storage | `STO-001..006` | WP-32 transport/discovery/restore; separate credential/master/volume decisions |
| Network | `NET-001..011` | WP-40 overlays; WP-41 other transports/private-domain hardening |
| Identity/signing | 21 `ID-*`/`SIG-*` rows | WP-50 identity/federation/NOMOI; WP-51 durable/mail trust |
| Applications | `APP-001..015` | WP-60 deployment/review/no-PQ-action/custody dispositions |
| Policy | `POL-001..005` | This inventory, narrow profiles, local checks, maintenance and replacement |
| Release | `REL-*` controls | Safe build/evidence/canary/wave/rollback entry points in the plan |

No directory scan or deployment exclusion is treated as a complete host list.
`arr` and `code` have dedicated safe-configuration blockers. `lankiveil` normal
host state is unknown even though its BMC exists. Prototype/inactive trees remain
explicitly classified rather than silently dropped.

## 3. SSH identities and transport

**Domain owner role:** UNASSIGNED SSH/deployment maintainer
**Common source/support:** no hefe SSH `KexAlgorithms` list was explicitly set in
the initial tracked service configuration. At source pin `f1e5c356f35d`, the
package declares OpenSSH 10.6p1 and the NixOS recommended KEX list starts with
`mlkem768x25519-sha256`, followed by SNTRUP hybrids and classical alternatives;
AEAD/CTR ciphers and SHA2/UMAC MACs are specified separately. This is
CONFIRMED-CONFIG + upstream source evidence, **not** observed effective/runtime
configuration. All current negotiated values are UNKNOWN.

Common human authorized-key literals are predominantly Ed25519, with RSA entries
on miki. An `ssh-rsa` public-key encoding does not identify the negotiated RSA
signature variant. Common target is `ssh-kex-hybrid-v1`; host/user authentication
stays classical initially and requires no new keys for KEX.

| ID | Current scope, custody and declared evidence | Target, lifecycle and route |
|---|---|---|
| **SSH-001** | caladan, lishash, lampadas and human OpenSSH clients; per-device Ed25519/RSA authorization metadata in `users/*/keys` and host files; runtime private-client/clients UNKNOWN | Adopt verified hybrid client offers first. Reuse user keys; fresh composite per-device keys only under `SSH-015`. WP-10; O-02/O-03 gates. |
| **SSH-002** | Ordinary sshd on VMs naraj, rou, arr, auth, md, git, data, miki, photo, rss, social, tmp, amalthea, demo01, nomos, jules, code, minecraft, factorio, r2wars, irc, and pretix; configured physical hosts medano, mail, lampadas, lernaeus, and parella; lishash; and BMCs lampadas-bmc, lernaeus-bmc, lankiveil-bmc, and parella-bmc. caladan is primarily a client. `lankiveil` has an empty normal-host directory and UNKNOWN deployment/cryptographic state; WP-01/O-01 must reconcile it before any normal-host build or migration claim. arr/code retain safe-input blockers. | Versioned server profile; demo01 then VM base/individual hosts/BMCs. Reuse host keys and retain age restore paths. No host-key rotation or rewrap for KEX. WP-10. |
| **SSH-003** | caladan/lampadas deployments, direct medano, medano ProxyJump + final VM, Nix copies/builders/scans/images, rsync, nightly fleet/report tunnels (`ops/nixos.nix`, `ops/modules/fleet-upgrade.*`) | Observe KEX/auth/cipher independently on both SSH sessions and every automation flow. Retain automation keys; medano/lampadas last. WP-10. |
| **SSH-004** | Normal host identities: physical hosts, VMs, lishash/BMCs and related known-host trust. Standard private metadata `/etc/ssh/ssh_host_{ed25519,rsa}_key`; medano preserves its existing RSA, Ed25519 and ML-DSA/Ed25519 identities under `/keep/etc/ssh` across SYSINIT rollback, with matching tracked public pins and Ed25519 age recipient | Stable through KEX. Any future new composite gets a distinct path, public fingerprint and old/new trust overlap. Old Ed25519/RSA decryption identities may need offline SEC-012 retention after login removal. |
| **SSH-005** | Separate initrd identities/listeners on medano, lampadas, lernaeus and parella; private paths under host-specific `/.../initrd...` and boot configs; medano preserves its distinct initrd identity at `/keep/etc/ssh/initrd_ed25519_key`; pinned initrd inherits KEX/cipher/MAC from ordinary sshd settings | Reuse distinct identities for KEX; require derived-config and attended boot/unlock proof. Never reuse or copy normal host key into initrd. WP-10; no unattended lampadas reboot. |
| **SSH-006** | lampadas→medano-initrd fleet user key; lampadas-initrd→medano-main forced-command LUKS pull identity. Old `fleet_unlock_lampadas_ed25519.age` has no found direct active consumer, applicability UNKNOWN | Reuse valid identities during KEX and preserve forced commands/known-host pins. Reconcile stale material before independent rotation/deletion. WP-10/31/32. |
| **SSH-007** | Tailscale SSH enablement flags on common VMs, physical/BMCs; interception, ACL/check mode, versions and KEX UNKNOWN; not configured by OpenSSH options | Upstream supports ML-KEM in newer Tailscale SSH, but prove actual inner negotiation. NET-001 separately owns outer node/WireGuard/control trust. Target + external exception, WP-10/40. |
| **SSH-008** | data SFTPGo tailnet:22, distinct from bridge OpenSSH:22; host/user files/state under `/var/lib/sftpgo`, actual algorithms UNKNOWN. Pinned SFTPGo 2.7.5 source selects hybrid-capable Go SSH | Package-specific hybrid offers after SFTP-client tests; reuse SFTPGo state identities and DB. Do not reuse OpenSSH configuration by assumption. WP-10. |
| **SSH-009** | sshrouter client→proxy and proxy→target; explicitly disabled. Reuses host private key in both directions, accepts inbound keys and ignores upstream host verification | **Blocked** until APP-006 deployment decision, separate outbound identity, real authorization/target verification and two observed handshakes. No activation as part of PQC. WP-60. |
| **SSH-010** | sshub Ed25519 app host key and public-key-linked accounts, optional Mosh bootstrap; russh 0.44 support/deployment UNKNOWN | **Blocked/inactive** until APP-005 decision and russh KEX/API/interoperability proof. NET-004 handles datagrams; no invented key type. WP-60. |
| **SSH-011** | All human authorized keys including normal users, miki's expanded user set, jules/lampadas/lishash extras; private device ownership UNKNOWN | Reuse during KEX. Later per-user new composite enrollment only with client evidence and overlapping authorization; login revocation is independent of Git/age identity retention. |
| **SSH-012** | `root@lampadas`, `nix-build@lernaeus`, caladan Nix daemon, rsync identities and unsigned Nix substitution boundary; actual schedules/clients partly UNKNOWN | Reuse for KEX; later per-flow rotation only after Nix copy/build/substitute/rsync tests. Nix signature trust is SIG-NIX-*, not SSH KEX. WP-10/51. |
| **SSH-013** | Narrow pinned Ed25519 `known_hosts` plus many `accept-new` paths and separate main/initrd stores; no private runtime stores inspected | Add verified public host pins/old-new overlap before considering strict checking; separate host/IP/port/initrd aliases. Independent present-day trust hardening, not proof of PQC. WP-10. |
| **SSH-014** | SSH ciphers/MACs across all rows: source-supported ChaCha20-Poly1305, AES-GCM/CTR and SHA2/UMAC lists; actual custom/bidirectional selection UNKNOWN; no long-term keys | Retain reviewed AEAD/healthy SHA2; where AEAD applies a separate MAC may not. Measure actual selection, forbid weak legacy by profile, no gratuitous symmetric replacement. WP-10. |
| **SSH-015** | Optional host/user composite authentication. OpenSSH 10.6 implements `ssh-mldsa44-ed25519`, but composite spec remains WG draft; no current composite identity evidenced | **Blocked/lab-only.** Fresh `mldsa44-ed25519` identities and both-required verification after O-02; no component-key reuse, no production default, separate Git/age decisions. WP-11. |

## 4. TLS, certificates and adjacent transports

**Domain owner role:** UNASSIGNED TLS/PKI maintainer; named service owners still required
**Common source/support:** no per-vhost group override is present in tracked
hefe files. At source pin `f1e5c356f35d`, `recommendedTlsSettings` renders HTTP
`ssl_conf_command Groups "X25519MLKEM768:X25519:P-256:P-384"` for naraj, data,
and lampadas; tmp also enables it but declares only an HTTP listener. naraj's
native-IRC `streamConfig` is outside that HTTP block and needs a separate
generated-default/provider baseline. These are source/configuration facts only.
Pin-source leads also include nginx 1.30.6 and Go 1.26.10. A WP-01 target
evaluation on 2026-12-06 selected OpenSSL 4.0.3 among naraj's nginx build inputs
(`B` evidence in `ops/tests/pqc/wp01-package-evidence.json`), superseding an
earlier generic-import OpenSSL 3.6.5 lead under a different evaluation config.
Actual linked providers/toolchains, effective generated configurations, offers,
peers, and negotiated groups remain UNKNOWN. Conditional default is
`tls13-kex-hybrid-public-v1`, preserving that explicit baseline and making
client/server-preference/HRR decisions explicit rather than using `auto`/
`DEFAULT`. Managed strict v1 explicitly requires TLS 1.3-only. TLS authentication
stays `tls-auth-classical-transition-v1` initially. KEX needs no new
leaves/accounts.

Every TLS row's actual KEX, leaf key type, `CertificateVerify`, issuer signature,
ACME JWS algorithm, cipher, remote-client result and fallback count is UNKNOWN
unless separately proven. Private key storage is host-local ACME state,
Tailscale-managed state, age-provided metadata, or application state as described;
no private values are included.

| ID | Current scope and declared certificate/identity source | Target, lifecycle and route |
|---|---|---|
| **TLS-001** | naraj HTTPS/443 all public `tlsify` vhosts and aliases with NixOS ACME/recommended defaults and the source-baseline HTTP groups above; actual effective leaves/groups/negotiation UNKNOWN | Public hybrid compatibility retaining X25519/P-256/P-384 as recorded exceptions, one O-11 vhost then every SNI; observed `$ssl_curve`/`$ssl_sigalg`/`$ssl_session_reused`, preference/HRR and real clients. Reuse ACME leaves/accounts. WP-20A. |
| **TLS-002** | WSS `/webirc` terminates on naraj then plaintext Ergo WebSocket | Hybrid at the listener only after WSS/browser/KiwiIRC behavior; no backend encryption inheritance. Reuse cert. WP-20A. |
| **TLS-003** | naraj native IRC stream 6697 using `/var/lib/acme/irc.emile.space/`; RSA-2048 initial bootstrap and explicit postRun reload; syswatch client depends on it | Independent serial hybrid canary and senpai/WeeChat/irssi/syswatch tests. Do not reuse bootstrap as renewal fallback. WP-20A; avoid medano/lampadas co-scheduling. |
| **TLS-004** | Plaintext naraj→backend HTTP/WS/IRC bridge hops | **Independent-hardening/private-domain exception** via NET-010/O-08; never counted as protected by TLS-001..003. |
| **TLS-005** | mail host-local ACME HTTPS and monitoring vhosts; account/contact/renewal separate from naraj | Exact nginx/provider/group baseline then independent mail-host rollout and renewal checks. Reuse leaves/account. WP-20B. |
| **TLS-006** | Postfix public MTA SMTP/25 inbound/outbound STARTTLS; effective OpenSSL/version/policy and DANE/MTA-STS state UNKNOWN | Opportunistic hybrid only after Postfix/provider/remote tests; never mandatory for arbitrary remote MTAs. No forced plaintext prohibition bundled. WP-20B/51B. |
| **TLS-007** | Submission 465/587, IMAPS/993, POP3S/995, ManageSieve and IMAP/POP STARTTLS; Authelia/Makhor/r2wars/pretix/msmtp and MUA clients | Managed-client first, exact Dovecot/Postfix options and protocol tests. Authelia `skip_verify` is independent trust exception. WP-20B. |
| **TLS-008** | data tailnet nginx using age-provided `data.pinto-pike.ts.net` key/cert; private paths supplied by agenix; no complete automated renewal visible | Verified hybrid KEX without touching age pair; future paired replace/re-encrypt/reload through SEC-011/WP-21. WP-20C. |
| **TLS-009** | lampadas tailnet nginx using age-provided pair for Immich/Navidrome/Prometheus/Makhor; local HTTP upstream; renewal/reload automation incomplete | Same independently managed KEX and paired certificate lifecycle; test every route. WP-20C/21. |
| **TLS-010** | arr service/cert imports are ignored; safe config/listeners/clients UNKNOWN | **Blocked:** owner must supply synthetic non-secret module/interface/sanitized metadata before evaluation or migration. No private config access. WP-20C/O-06. |
| **TLS-011** | soju tailnet IRC 6698 using `/var/lib/tailscale-certs/`; shared renewal sets `reloadNginx=false` and no explicit soju reload was found | Add verified HUP hook, then hybrid/client/renewal tests. Keep identity/CertFP separate. WP-20D. |
| **TLS-012** | soju upstream/downstream IRC TLS with senpai/irssi/WeeChat/OCaml async_ssl ircc; exact libraries/negotiation UNKNOWN | Per-client/network interoperability; TLS proxy/CertFP boundaries unchanged. WP-20D. |
| **TLS-013** | lernaeus tailnet nginx using shared Tailscale-renewed cert before inner Sunshine HTTPS | Verified nginx KEX/reload only; do not rotate pairing or restart Sunshine as a side effect. WP-20D. |
| **TLS-014** | Sunshine inner self-signed HTTPS with proxy verification disabled; pairing/media separate and runtime algorithms UNKNOWN | **Blocked/exception** until exact inner provider and Moonlight support; independent proxy-verification review. ID-SUNSHINE-PAIRING and NET-006 own non-HTTPS boundaries. |
| **TLS-015** | rss `tailscale serve :443` terminates tailscaled HTTPS to loopback Miniflux | **Provider-gated target:** verify exact tailscaled behavior/client groups; no hefe nginx profile. Reuse Serve identity. WP-20D/40. |
| **TLS-016** | lampadas `svc:immich` named Serve HTTPS | Same provider/client/approval/negotiated evidence; runtime named-service state UNKNOWN. WP-20D/40. |
| **TLS-017** | lampadas `svc:homeassistant` named Serve HTTPS | Same independent service evidence; no shared certificate assumption. WP-20D/40. |
| **TLS-018** | Agate Gemini/1965 persistent self-signed TOFU cert under `/var/lib/agate/certificates`; upstream rustls uses ring without hybrid support | **Blocked/classical exception.** Preserve TOFU by default; alternative provider/server only after Amfora/Lagrange/Kristall and changed-fingerprint tests. WP-20E/O-11. |
| **TLS-019** | nomos Kubo public TCP/4001 and QUIC/4001; libp2p self-certified TLS/Noise/QUIC and peer identity, not nginx/ACME | Per-transport conditional hybrid TLS only after exact versions/cross-peer tests; Noise/PQ PeerID upstream blocked. Reuse `/var/lib/ipfs` identity. WP-20E/40. |
| **TLS-020** | Deployed Go/custom TLS clients including syswatch, Makhor/r2wars mail, soju and status/bots; toolchain/CurvePreferences UNKNOWN | Exact binary/toolchain plus `ConnectionState.CurveID` where supported; controlled endpoints before production peers. No global NixOS nginx setting. WP-20E. |
| **TLS-021** | naraj/mail/Tailscale ACME accounts, leaves, JWS authentication, issuer chains, staging/rate limits and renewal units | Reuse during KEX. Account/leaf PQ migration remains classical exception; test private/Pebble or approved staging only. WP-20/21. |
| **TLS-022** | Prototype HITM/Xilebo/example custom TLS helpers; deployment UNKNOWN; HITM local P-256 CA and Xilebo mTLS code are not fleet PKI | **Blocked/inactive application scope:** APP-004/001..003/WP-60; no migration from toolchain bump alone. |
| **TLS-023** | Shared Tailscale cert/control plane, MagicDNS, Serve approvals/watchdogs, proposed NetBird dependency | Provider-gated; collect sanitized service state and correlate NET-001/002. NetBird DNS-01 cert replacement alone is not hybrid KEX. WP-20D/40. |
| **TLS-024** | `irc_tls_{key,crt}.age` declared for irc but no direct tracked current consumer found; current use/orphan status UNKNOWN | **Blocked reconciliation:** SEC-011 resolves before any deletion/rotation; do not infer non-use from one search. WP-21/31. |

## 5. age, secret payloads and recovery

**Domain owner role:** UNASSIGNED secrets/storage maintainer
**Common current envelope:** `ops/secrets/secrets.nix` declares one SSH Ed25519
admin plus host SSH Ed25519 recipient variables; every `for` rule appends admin.
The actual age stanza/file-key details were deliberately not read from ciphertext
and are UNKNOWN. `mkSecrets.nix` intentionally places ciphertext in the Nix store;
current/history/store/mirror copies must be treated as harvestable.

**Conditional target:** separate native-age `age1pq` identities per actual
admin/host consumer with only `mlkem768x25519` stanzas in new files. Pinned Go age
1.3.2 is a candidate; pinned ragenix 2025.03.09 is a writer blocker. Multiple
recipient stanzas are OR decryption alternatives. Classical+PQ recipients in one
file are transitional/classical-decryptable, never fully hybrid.

Isolated old/new **files** do not imply removing old **identity paths**. During
per-secret migration, every affected `age.identityPaths` list must contain the
new native-age identity plus verified current legacy Ed25519/RSA paths until no
operational ciphertext needs them. The C0/C1/C2 artifact convention and
same-activation old+new tests are specified in WP-30B. Preserve photo/data RSA
candidates and abort on failed mixed-vintage activation, missing/wrong identity,
or failed restore; never repair failure by adding a classical recipient to a new
PQ-only file.

### 5.1 Public manifest coverage (all 38 central declarations)

Recipients listed below are the named host classes plus admin unless otherwise
noted. Filenames do not prove every internal value or runtime consumer.

| Class / recipients | Declared public metadata |
|---|---|
| VPN / rou | `mullvad_famous_hog_priv.age` |
| Mail credential / mail, auth, lampadas, r2wars | `mail_emile_space_password.age` |
| Authelia / auth | `authelia_{jwt_secret,session_secret,storage_encryption_key,oidc_issuer_private_key,oidc_hmac_secret}.age` |
| OIDC clients / auth unless stated | `hedgedoc_oidc_client_secret.age`, `sftpgo_oidc_client_secret.age`, `photo_immich_oidc_client_secret.age`, `amalthea_oidc_client_secret.age`, `pretix_oidc_client_secret.age`; auth+social `gotosocial_oidc_client_secret.age`; auth+rss `miniflux_oidc_client_secret.age`; data `sftpgo_oidc_client_password.age` |
| Static TLS / data, lampadas, irc | data `data.pinto-pike.ts.net.{key,crt}.age`; lampadas `lampadas_pinto_pike_ts_net_{key,crt}.age`; irc `irc_tls_{key,crt}.age` |
| Environment/config / md, photo, social, lampadas, pretix, r2wars | `hedgedoc_environment_variables.age`, `photo_immich_secrets_file.age`, `gotosocial_environment_file.age`, `immich_secrets_file.age`, `pretix_environment_file.age`, `r2wars_web_environment_file.age` |
| Other application/admin | lampadas `lampadas_grafana_admin_password.age`; rss `miniflux_admin_creds.age`; irc `ircc_bouncer_password.age`; admin-only `immich_api_key.age` |
| Reciprocal unlock / lampadas or medano | `fleet_unlock_medano_ed25519.age`, `fleet_unlock_lampadas_ed25519.age`, `medano_zfs_passphrase.age`, `lampadas_luks_passphrase.age` |
| Backup shared / 20 named hosts + admin | `storagebox_bx11_restic_password.age`, `storagebox_bx11_connection_config.age` |
| Cold custody / admin only | `btc_wallet_402_wif.age` |

The 20 backup-secret host recipients are medano, mail, lampadas, auth, md, photo,
data, naraj, git, miki, social, rss, tmp, amalthea, minecraft, factorio, r2wars,
irc, pretix, and nomos, plus the admin recipient. See the authoritative rules in
`ops/secrets/secrets.nix:128-134`. Current configured backup producers are fewer,
so excess access is a separate review item.

### 5.2 Secret/storage ledger

| ID | Current algorithms, state and lifecycle | Target, disposition and route |
|---|---|---|
| **SEC-001** | Central 38-file age envelope; Ed25519 SSH recipients; stanza details UNKNOWN; public/history Nix-store exposure | WP-30 synthetic proof then new native-age-only files, isolated old/new artifacts and per-consumer restore. Target pending O-04/O-05. |
| **SEC-002** | age/agenix/ragenix/arr tool support: Go age 1.3.2 candidate, agenix explicit identities, ragenix old Rust age; actual writer/admin closures UNKNOWN | Select supported writer/editor and offline recovery in O-04; verify exact binaries instead of assuming `ragenix -r` compatibility. |
| **SEC-003** | Admin/host SSH keys double as decryption identities; admin also reused elsewhere; photo/data have RSA fallback paths | Separate native-age identities from SSH; decouple login authorization from offline decryption retention. WP-30B; identity separation not required for KEX. |
| **SEC-004** | Wrapped SSH/TLS/OIDC/VPN/signing identity keys and certificates; protocol-specific algorithms/actual values UNKNOWN | Rewrap does not rotate payload; O-05 decides exposure-sensitive rotations with known-host/JWKS/ACME/peer trust overlap. Link TLS/SSH/ID/NET rows. |
| **SEC-005** | Wrapped passwords, bearer/API/OIDC secrets, sessions/JWT/HMAC/storage values and random symmetric keys; actual aggregate-file contents UNKNOWN | Owner classifies values securely; revoke/reissue or supported data migration independently. Authelia storage key must not be blindly replaced. Public doc stores only completion references. |
| **SEC-006** | Admin-only cold Bitcoin WIF; long-lived secp256k1 external spend authority, never deployed according to config | **Custody exception:** APP-014/O-10; offline non-production restore, no automatic key/asset operation. Age migration does not make custody PQ. |
| **SEC-007** | arr three age files and helper defaults using `$HOME/.ssh/id_ed25519`; separate from central activation; actual recipients/state UNKNOWN | Synthetic interface and explicit pinned capable binary/recipients, fail-closed synthetic tests; no real decrypt during discovery. WP-31. |
| **SEC-008** | code real ignored provider config contains inline credentials and enters Nix store via `builtins.path`; not age-protected | **Independent present-day hardening/blocker:** runtime-secret design + tracked synthetic fixture before normal evaluation. Never use real config in tests. WP-31. |
| **SEC-009** | Public contact instructions recommend age to published SSH Ed25519 key, sharing admin identity but not central agenix activation | Evaluate separate native-PQ contact recipient/client instructions after compatibility tests; retain historical-decrypt escrow. Owner decision O-06. |
| **SEC-010** | photo/data identity paths try Ed25519 then RSA host key; actual historical recipient use UNKNOWN | Inventory actual old-file decrypt needs through synthetic/public manifest plus approved operator evidence; retain only required isolated legacy recovery. WP-30. |
| **SEC-011** | Static data/lampadas TLS key/cert pairs and orphan-candidate `irc_tls_*`; all age-encrypted host+admin | Pair key/cert replacement and consumer reload under WP-21; KEX alone creates no rewrap/payload rotation. Resolve TLS-024 before disposal. |
| **SEC-012** | Old admin/host Ed25519/RSA identities may be required by Git/store/history/backup ciphertext and login systems; restore coverage UNKNOWN | Reconcile all operational retention classes and admin/host restores before removing access. Keep uncertain old identities offline; last-escrow destruction requires separate O-05 approval, exposure never marked erased. |
| **STO-001** | Restic repository password wraps per-repository master keys. Upstream 0.18.1 documents AES-256-CTR+Poly1305-AES, SHA-256 IDs, scrypt; actual repo/parameters/password UNKNOWN | No PQ-motivated recreation. If old age/repo copies expose master keys and O-05 requires action, new repositories/master keys with versioned `restic copy`, untouched old restore paths, and full retention tests. |
| **STO-002** | Shared CIFS credential + restic password available to 20 hosts + admin (21 recipients); configured producers fewer; broad destructive/read reach | Reconcile required consumers and repositories; reduce access only in separate least-privilege project, not silently during age rewrap. Credential rotation is independent and incomplete if master key already exposed. |
| **STO-003** | Storagebox CIFS has no explicit `vers` or `seal`; dialect/signing/encryption UNKNOWN. lampadas Samba requires SMB3 encryption but signing configuration differs | WP-32 test supported `vers=3.1.1,seal`, actual negotiated no-fallback behavior, backups/restores; Samba authentication/signing independent. No generic hybrid SMB profile. |
| **STO-004** | medano/lampadas NFS exports and VM mounts have no declared Kerberos/RPC-TLS security options; effective NFS flavors/privacy UNKNOWN | Independent NET-011 design after metadata discovery; Kerberos/IP+UID authorization is not PQC public-key auth. Test every client/export/reboot/restore. |
| **STO-005** | lernaeus/parella ZFS AES-256-GCM passphrase encryption; medano ZFS/LUKS details UNKNOWN; reciprocal unlock passphrases over SSH | Preserve healthy symmetric volumes. Change KEK/passphrase only under exposure decision; old raw volume+old secret remains readable. Attended medano then lampadas boot/restore; no unattended lampadas reboot. |
| **STO-006** | Restic/CIFS Storagebox plus medano copies; configured retention 15 yearly commonly, 75 for some lampadas/mail jobs; actual artifacts/dataset coverage UNKNOWN | Enumerate required snapshots/datasets (including NFS/games/Time Machine comments) and prove oldest/newest/empty-target restores. Old copies cannot be marked erased or retroactively PQ. |

## 6. Overlay, file, radio, and plaintext transports

**Domain owner role:** UNASSIGNED network maintainer
Stock WireGuard uses Curve25519-based Noise establishment/peer identity with
ChaCha20-Poly1305 data and BLAKE2s/HKDF. Static peer identity, KEM-derived PSKs,
symmetric transport, setup/enrollment/API bearer secrets, and control-plane SSO
are different purposes. No row inherits PQC from inner TLS/SSH or a firewall.

| ID | Current evidence and exposed purpose | Target/disposition, key lifecycle and acceptance |
|---|---|---|
| **NET-001** | Tailscale/WireGuard + Serve/control/relay/discovery on common VMs, physical/BMCs; stable pin 1.104.5. 1.106.3 upstream announces peer-conditional ML-KEM Noise IKhfs; deployed/peers/outcomes UNKNOWN | WP-40 isolated 1.106.3+ two-peer direct/relay/older-peer/downgrade/performance evidence. Reuse node keys; control auth, DERP/discovery/metadata/SSO/ACL/Tailnet Lock separate. Vendor unstable protocol retained as exception. |
| **NET-002** | NetBird is proposed, not active in ops; pin 0.71.4. Rosenpass exists historically but current upstream docs deprecate it from 0.82.0 with no replacement | Operational migration only; no new Rosenpass dependency or PQ completion claim. Preserve OpenSSH and decide Cloud/self-host default-deny replacements for DNS/certs/Serve/SSH/Funnel/exit. O-07. |
| **NET-003** | rou/arr Mullvad WireGuard static age-held peer key, no declared PSK/helper; default route/NAT. Vendor offers KEM-to-rotating-PSK helper, active state UNKNOWN | Exact reviewed vendor helper/relay/sequence in lab, then rou integration/reboot/rekey/leak/failure tests. Reuse peer key; PSK is independent rotation. O-07 chooses classical bootstrap availability versus fail closed. |
| **NET-004** | Mosh UDP AES-128 OCB3 with session key passed over authenticated SSH; enabled on several hosts/BMCs; actual bootstrap/outcomes UNKNOWN | Fresh hybrid SSH bootstrap, restart old sessions, secret-filtered Mosh logs and roaming tests; no algorithm rekey/no Mosh rewrite for its own sake. WP-10/41. |
| **NET-005** | Kubo/libp2p public TCP/QUIC and PeerID; libp2p TLS self-certified identity, Noise_XX_25519_ChaChaPoly_SHA256 on supported Noise paths; actual versions/routes UNKNOWN | Conditional exact TLS/QUIC hybrid interop only; TCP/Noise identity/PQ IPNS upstream blocked. Preserve `/var/lib/ipfs`, PeerID and backups. Cross-link TLS-019/ID-KUBO-PEER. |
| **NET-006** | Sunshine/Moonlight pairing uses stateful RSA certificates upstream and separate AES/PIN/media mechanisms; admin proxy is only part of flow; exact versions/stream modes UNKNOWN | **Blocked native PQ pairing/media:** retain paired state, test admin vs actual media, one-client revoke/re-pair/listener policy. TLS-014 and ID-SUNSHINE-PAIRING. |
| **NET-007** | Storagebox CIFS no explicit encryption and lampadas Samba encryption/signing differences; bearer credentials/session ciphers negotiated UNKNOWN | Independent WP-32/41 provider/client dialect+encryption/auth tests; restic is inner content encryption only, not transport or metadata protection. No universal PQ SMB target. |
| **NET-008** | ChirpStack/Mosquitto anonymous LAN MQTT:1883, loopback APIs, GWMP plaintext UDP and symmetric 32-byte API secret; JWT/kDF exact state UNKNOWN | Independent least-privilege authenticated listener/TLS-PSK review with embedded clients; GWMP/TTN needs authenticated forwarder or external exception. Device/radio keys separate. |
| **NET-009** | LoRaWAN AES root/session keys+MIC; Meshtastic AES-CTR PSK and some X25519/XEdDSA modes on compatible firmware; active devices UNKNOWN | **External/device exception + hardening:** inventory versions/custody and test join/rejoin/MIC/channel sizes/counters; no invented PQ fields or gratuitous symmetric key replacement. APP-011/012. |
| **NET-010** | naraj plaintext bridge HTTP/WS/IRC, tailnet/loopback HTTP, node exporter and local libvirt `qemu:///system`; actual remote paths and data sensitivity UNKNOWN | O-08 per-hop private-domain acceptance vs independent protection. Local Unix sockets need no fake protocol migration; edge hybrid doesn't cover downstream plaintext. |
| **NET-011** | medano/lampadas NFS exports and VM mounts with no declared Kerberos/RPC-TLS; effective versions/flavors UNKNOWN | Independent metadata/auth/privacy/export/minimality design; test client/reboot/automount/write/restore and unauthorized denial. No inherited SSH/TLS key use. |

### Nested-hybrid evidence rule for all NET rows

A new, genuinely hybrid inner HTTPS/SSH session can keep its inner plaintext
confidential even if recorded outer WireGuard later falls to classical DH. Proof
must cover both inner endpoints and allowed fallback. It does not improve outer
peer authentication, SSO/control/metadata, DERP/routing, already captured
handshakes, application plaintext after termination, or a different inner client.

## 7. Identity, federation, mail, and durable signatures

**Domain owner role:** UNASSIGNED identity/signing maintainer with mail/DNS/NOMOI
service owners still required
Current key types, active `kid`s, caches, fingerprints, selectors, enrolled
authenticators, peer identities and remote verification are UNKNOWN unless the
tracked source itself fixes the implementation behavior. Future signing,
historical verification, current authorization, and archive-only verification
are separate fields. Alternative "any valid" signatures are not hybrid
authentication.

| ID | Current declared/source behavior and custody | Target/disposition and required evidence |
|---|---|---|
| **ID-AUTHELIA-OIDC** | age-held issuer + OIDC HMAC keys on auth; source pin Authelia 4.39.20 supports classical multi-JWK/RS256 and kid handling; actual key/alg/kid/JWKS UNKNOWN | Classical baseline, prove normal old/new kid overlap first. Pure ML-DSA lab only after >=4.39.21, every RP and O-02/O-10; do not call pure ML-DSA hybrid. WP-50A. |
| **ID-AUTHELIA-CLIENTS** | Seven confidential authorization-code/client_secret_post consumers: HedgeDoc, SFTPGo, Immich, Amalthea, Miniflux, GoToSocial, pretix; actual RPs/caches UNKNOWN | Full cold/warm callback/mobile/token/cache matrix; Amalthea cannot pass until APP-003 complete. Rollback cannot retract tokens/JWKS learning. |
| **ID-AUTHELIA-SYMMETRIC** | Argon2id password verifiers; SHA-1 TOTP with 32-byte secret; session 1h/1d/3M; age-held session/JWT/storage/HMAC values with distinct purposes; no Redis configured | No blanket PQ replacement. Credential/store capture, rate/replay, supported storage re-encryption, cookie/token invalidation and old/new secret lifecycles independently tested. |
| **ID-AUTHELIA-WEBAUTHN** | Enabled with indirect attestation/user verification preferred; one-factor access policy; enrolled algorithms UNKNOWN | New credentials only after exact authenticator/client support; retain classical tested recovery/migration and invalid-credential rejection. External preliminary support stays lab. |
| **ID-GOTOSOCIAL-FEDERATION** | GTS 0.21.3 source publishes actor main-key and signs RSA_SHA256/hs2019; accepts several classical types; SQLite/media backed up, actual actors UNKNOWN | Long-lived external-peer exception/continuity. Preserve DB/private keys and remote owner/cache tests before any change; no SQLite key edit or self-declared hybrid. |
| **ID-SOJU-CERTFP** | Runbook generates Ed25519 client identities; Libera SHA-512/hackint SHA-256 fingerprints; actual active fingerprints UNKNOWN | Preserve PLAIN recovery; authenticated register-new→EXTERNAL→remove-old only after reconnect. Peers do not forget registrations on rollback. |
| **ID-SOJU-SASL** | Libera/hackint EXTERNAL vs emilespace/downstream PLAIN; naraj TLS termination prevents Ergo client-cert visibility; bcrypt Ergo state/backups separate | Password/bearer recovery and TLS-003 plain backend remain distinct; no new auth algorithm invented as KEX work. |
| **ID-SUNSHINE-PAIRING** | Stateful pairing under emile user profile; exact-version upstream recommends RSA-2048 compatibility; actual certs/clients UNKNOWN | Preserve paired state and admin/console recovery; test one-client revoke/re-pair and every Moonlight before any replacement. Classically constrained. |
| **ID-NOMOI-TRUST** | `adminTA` unset, verifier refuses; `/var/lib/ipfs`, `/var/lib/nomos`, `/var/lib/nomos-platform` retained as durable trust/history | **Blocked discovery:** document actual key/custody/history before enrollment or migration. No silent new trust anchor; restore into an empty isolated repo. |
| **SIG-NOMOI-MANDATES** | Both exact source pins recognize several classical identifiers but implement Ed25519 only; domain-separated mandates, CIDv1/dag-cbor/SHA2-256/base32; local keys Argon2id+AES-256-GCM | Upstream-reviewed versioned PQ COSE/canonical/wire profile required. Preserve previous-CID/revocation/history and current-vs-archival policy; no ad hoc `alg`, CID/hash or dual-OR substitution. |
| **ID-KUBO-PEER** | Kubo self key defaults Ed25519 and often supplies IPNS name; live PeerID/private state UNKNOWN; `/var/lib/ipfs` retained | Reuse current PeerID for transport/KEX; prefer separate IPNS publishing keys over rotating self if supported. Backup/restore/publication continuity. |
| **ID-IPNS-DISCOVERY** | IPNS records value/sequence/validity/signature self-certify and need DHT republish; NOMOI discovery/root/transition roles differ | Separate IPNS publisher and root/transition identities; test record renewal/TTL/cache/content availability. Revocation and historical evidence are not equivalent. |
| **ID-MAIL-DKIM** | mailserver enabled but effective DKIM selector/key persistence/records UNKNOWN; registry has only RSA/Ed25519 key types, active SHA-256 | **External blocker:** no invented PQ DKIM identifiers. Discover selector/storage/backup and remote verification; distinct selector overlap for ordinary rotation. |
| **SIG-DNS-DNSSEC** | No tracked operator/KSK/ZSK/DS/DNSKEY; external state UNKNOWN. IANA MLDSA44 entry references individual draft, large artifacts | **Blocked upstream/provider:** provider-supported rollovers only; DS/DNSKEY/RRSIG TTL and UDP/TCP fragmentation. Dual algorithms accepted independently are not hybrid. |
| **SIG-DNS-DANE** | DANE/TLSA and MTA-STS state UNKNOWN; RFC 7672 old/new prepublication requirements | Coordinate TLS-005/006 changes, old/new TLSA associations and secure full chain before cert use; caches delay rollback. DANE is not a KEX profile. |
| **ID-MAIL-CLIENT-TLS** | Authelia requires TLS 1.3 STARTTLS but `tls.skip_verify=true`; other MUA/SMTP clients in TLS-007 | Independent current authentication defect; bad-chain rejection and intended CA/hostname test before hardening, not hidden in PQC migration. |
| **SIG-GIT-SSH** | caladan/lishash default SSH-format signing with Ed25519 public path; no tracked allowed-signers/revocation; historical objects durable | Preserve old commits/allowed-signers and test principals/namespaces/forges. OpenSSH composite only with WP-11 final/draft+verifier gates; no rewrite history. |
| **SIG-NNTP-MINISIGN** | nntpc external Minisign Ed25519 over normalized article bodies, embedded detached block; article spool durable | Preserve old public root/canonical-body spec; test legacy/prehashed/tamper/wrong-key/missing blocks. No current supported PQ format target; not a Git SSH composite substitute. |
| **SIG-UNASSIGNED-MINISIGN** | `ops/machines/aarch64/minisign.pub` public key has no other tracked reference; owner/consumer/private custody UNKNOWN | **Frozen:** no trust assignment/removal/destruction without owner attestation. O-10 resolves consumer/retention. |
| **SIG-NIX-PUBLIC-CACHES** | caladan/lishash trust upstream cache.nixos.org/nix-community/garnix Ed25519 roots; commented first-party cache key not active | External trust-root exception; verify mirrors/narinfo/NAR hash/ revocation and archive policy; multiple accepted roots are alternatives not hybrid. |
| **SIG-NIX-MEDANO-UNSIGNED** | lernaeus substitutes unsigned medano paths over legacy SSH with `require-sigs=false`; deploy helpers also bypass signatures | **Independent supply-chain hardening:** normal supported classical Nix signing and require-sigs restoration after WP-51 tests. SSH is not artifact signing; rollback does not purge untrusted store paths. |

## 8. First-party applications and special assets

**Domain owner role:** UNASSIGNED application maintainers
“Production-configured” below means enabled in tracked ops, not observed running.
Vendored/generated copies link to the consuming package's reviewed upstream version
and are not independently patched merely because an algorithm name matches.

| ID | Current implementation/deployment and algorithm purpose | Disposition, route and lifecycle |
|---|---|---|
| **APP-001** | Xilebo inactive custom E2EE: Ed25519 identity, X25519 agreement/prekeys, X3DH-like HKDF, incomplete identity conversion/session persistence | **Blocked prototype:** independent applied-protocol review and versioned reviewed protocol before any PQ design or deployment. Prefer maintained stack; no rename/concatenation. WP-60. |
| **APP-002** | Xilebo Ed25519 process-start API tokens, Argon2id passwords, Ed25519 federation, unused P-256 mTLS and plaintext listener; actual E2EE calls not wired | Same gate as APP-001. Current security correctness, canonical/trust discovery, downgrade, historical decrypt and old/new verification precede PQC. No KDF rewrite for PQC. |
| **APP-003** | Amalthea uncertain deployment; confidential OIDC registration but backend omits state/nonce and discards/unvalidates token response | Complete ordinary OIDC maintained-library/session flow first, then WP-50A. Bearer Immich API/shared-link keys stay separate. |
| **APP-004** | HITM development interception P-256 CA/leaves mode 0600, SHA-1 subject key ID only, traffic bodies stored; no ops deployment | Local tool exception, no standalone PQ CA migration. Manual trust-store removal, intended-CA-only and upstream verification/capture lifecycle; outbound Go KEX belongs TLS-020. |
| **APP-005** | sshub inactive/unknown, russh 0.44 Ed25519 host/user identities/Mosh | SSH-010 capability/authorization/interop blocker; no activation/OpenSSH-key assumption. Disablement is current rollback. |
| **APP-006** | sshrouter explicitly disabled; inbound/outbound host-key reuse, broad key acceptance and no target verification | SSH-009 owns transport; separate identity/trust/authorization before any hybrid enablement. No production PQC wave. |
| **APP-007** | Production-configured r2wars-web: 32-byte magic links stored SHA-256, Gorilla HMAC-SHA256 session (one age-held key, no block encryption), SQLite backups | No PQ primitive change. If independent exposure rotation, old/new codec overlap for brief sessions and single-use/expiry/tamper/restart/restore tests. Key rotation may deliberately log users out. |
| **APP-008** | Inactive refactored r2wars uses Argon2id passwords/server-wide configured salt plus Gorilla sessions; no ops consumer | No direct migration or model swap; ordinary per-user salted record hardening only if revived. Keep distinct from APP-007. |
| **APP-009** | Configured Makhor random 32-byte login/email/session bearer tokens, direct DB storage; ETag truncated hash is cache validator not signature | No PQ action; backup/expiry/revocation/token custody and package test (`doCheck=false` currently) requirements independently. |
| **APP-010** | Miki deployment uncertain; random challenge/session tokens persisted without effective TTL; local SSH-assisted proof rather than signature protocol | Fix challenge expiry, session fixation/TTL/account binding and cookie policy before wider use. SSH hybrid protects only assisted bootstrap; learned sessions don't roll back securely. |
| **APP-011** | ChirpStack configured via mutable major-tag image, random 32-byte API secret; LoRaWAN AES root/session keys/MIC, device version/KDF UNKNOWN | Pin reviewed digest, inventory devices/API credentials, ordinary defaults/KDF upgrades and OTAA tests. No invented PQ radio profile or broker-to-payload claim. |
| **APP-012** | Meshtastic/lora8 passive use; channel PSKs and firmware-dependent X25519/XEdDSA modes; optional browser-localStorage key inspector custody issue | External constrained-device exception; firmware/channel compatibility and secure custody only. Old recordings stay exposed after rekey; no gateway PQ claim. |
| **APP-013** | NOMOI externally fetched RC, both pins Ed25519-only despite broader spec; durable trust state/backups, adminTA unset | Blocked upstream-independent COSE/CID/version/profile review; SIG-NOMOI-* owns trust. No local vendored ad hoc implementation. Golden unknown/downgrade/current/archive vectors required. |
| **APP-014** | Admin-only cold Bitcoin WIF corresponding to public naraj payment address; secp256k1 spend authority, offline by declaration | Separate custody exception. Never put WIF online/generate replacement/test-spend; future address/asset transfer needs independent irreversible review and non-production recovery vectors. |
| **APP-015** | Vendored dependencies, r2wars CLI battle runner, prose/generated copies and alternate implementations not consumed by production config | No independent migration; follow reviewed consuming package/upstream. Document intentional exclusions rather than recursively patching copies. |

## 9. Policy and documentation ledger

**Owner role:** UNASSIGNED cryptography inventory/release validation maintainers.

| ID | Current artifact and purpose | Maintenance/acceptance |
|---|---|---|
| **POL-001** | This inventory plus `post-quantum-cryptography.md`; canonical algorithms, locations, targets, blockers, work packages and baseline 2026-12-03 | O-01 appoint owners/reminder. Link from root README near Identity/certificates and from `ops/secrets/README.md` as WP-00 implementation task. Update with every applicable change; quarterly full review. |
| **POL-002** | `ops/modules/crypto-policy.nix` now defines disabled-by-default versioned OpenSSH and conditional nginx HTTP+stream profiles. Imports exist only in synthetic `ops/tests/pqc/` evaluations; no production host binding or deployed use is claimed | Standards+REL-CAP/REL-LAB gates; no universal mapper/mutable global switch. Auth/age/VPN/custom protocols excluded. Invalid/unknown/draft/optional values fail closed in production. |
| **POL-003** | `ops/tests/pqc/` now contains the allowlist, evidence envelopes, controller fault tests, `policyReport`, and generated nginx scope checks; no root fleet CI or live negotiation is claimed | Expose declared config/package metadata only, never live/runtime secrets. Safe arr/code denials remain gaps. Only after local proof add small readTree policy check; `git diff --check` is not protocol evidence. |
| **POL-004** | Stable IDs and purpose-level evidence schema in this inventory, including all overlap resolutions (custom SSH, radio, HITM, NOMOI, static certs) | Preserve IDs; every child gets current config/package support/runtime or artifact/target/lifecycle/rollback/review as applicable. Duplicate algorithm matrices in other runbooks are replaced by links. |
| **POL-005** | Versioned replacement/retirement runbook, same-change evidence, exception reviews and destructive-ceremony approvals | New profile per change, tracked-only confirming drift search, client-first canary/waves, no vulnerable auto rollback, close config/package/runtime/lifecycle evidence. Incidents use owner-approved safe alternative. |

## 10. Release and evidence controls

These are implementation controls, not claims that negotiation or decryption is
post-quantum. Their outcomes must be linked from relevant purpose rows.

| ID | Current/proposed control and scope | Completion/rollback boundary |
|---|---|---|
| **REL-BASE** | Preserve dirty operator tree; isolated release candidate; source/tree/pin/override provenance; one release coordinator/target operator/npins owner | Required before any mutable action. Destructive cleanup only in existing dedicated fleet checkout, never general release practice. |
| **REL-PINS / REL-CAP** | One owner for `third_party/npins/sources.json`; exact stable/unstable/Darwin/BMC package, linked provider/build feature evidence per peer | Exact support/standard version or UNKNOWN. Pin rollback cannot alter learned trust or captured traffic. |
| **REL-STATIC / REL-HARNESS** | `ops/tests/pqc/` allowlisted targets, real entry points, unique run-specific links, sanitized per-purpose evidence, synthetic arr/code fixtures | Correct declared/effective config only; no runtime or host-presence inference. Generic evaluation of real code/arr denied. |
| **REL-LAB / PERF / RENEW** | Exact isolated client/server/provider matrix; synthetic identities/artifacts; baseline/candidate bytes/CPU/latency/fragmentation and actual reload/renewal | Needed before canary. Service-specific budgets approved by owner; no universal fabricated milliseconds. |
| **REL-SSH / TLS / NET / AGE / ID / APP** | Domain acceptance packages defined in WP-10..60 with positive/negative/old-new/restart/restore cases | Missing negotiation, restore or verifier evidence blocks promotion; no silent fallback to weaker profile. |
| **REL-CANARY / WAVES / RETIRE** | demo01/low-risk vhost/noncritical BMC/synthetic age, small VM groups, serial naraj/mail/auth, anchors last and attended unlock | Abort on drift/concurrent operator/unexpected fallback/trust/restore/alert/resource/SLO failures. Retirement separately approved after retention/current-verifier evidence. |
| **REL-ROLL / OBS / DOCS** | Known-good source+closure+profile+compatibility bundle, sanitized observations and same-change docs | Explicitly restores only connectivity/auth/confidentiality-policy/signature-trust/decryption as named. Existing generation/magic rollback is insufficient protocol proof. |

Actual future build targets include `ops.nixos.<host>.toplevel` for safe x86
hosts, BMC `toplevel`/`sdImage`, and `ops.darwin.<host>.system`; helper `build`,
`scan`, `deploy`, `switch`, `flash`, and `deploy_image` must not be mistaken for
non-mutating system builds. `ops.nixos.code` with real provider configuration and
`ops.nixos.arr` with its real private import are forbidden routine targets.

## 11. Update and reconciliation procedure

For any affected change, including routine service onboarding/removal:

1. Find the stable ledger ID and every peer/purpose child, or create one in the
   correct domain with a named owner and initial evidence classification.
2. Update current declared configuration and source links, exact package/provider
   support, target/profile/fallback, identities/recipients/trust and rollback in
   the same implementation review. Link the work package and sanitized evidence
   rather than adding raw logs.
3. Reconcile `policyReport` where available, deployed checkout/source pins, direct
   and indirect clients, actual negotiation or offline sign/decrypt outcomes,
   renewal/reload and required restore classes. Distinguish fresh/resumed and
   online-current/offline-archive policy.
4. Mark missing values UNKNOWN, missing prerequisites blocked, and accepted
   limitations exception with owner/review trigger. No compensating control may
   silently change blocked to complete.
5. Run the confirming tracked searches in the plan's replacement runbook and
   check for orphaned/duplicate IDs. Do not search ignored secret material.
6. Quarterly, re-check all 109 domain/policy entries plus release controls, actual
   deployed-versus-main divergence, upstream exception graduation, stale evidence
   and required retention. Keep retired rows concise and never rewrite history to
   imply old artifacts/captures were PQ.

This inventory is complete as a **static planning coverage map**, not as a live
algorithm attestation. Its mandatory next step is WP-00/WP-01: assign ownership,
approve safe read-only discovery, and replace UNKNOWNs with sanitized evidence or
formally approved exceptions.
