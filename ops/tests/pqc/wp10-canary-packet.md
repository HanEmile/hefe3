# WP-10 demo01 SSH canary — offline approval and rehearsal packet

**STATUS: PREPARATION ONLY. NO RUNTIME AUTHORITY.** This is not an approval to
connect to, probe, modify, restart, or replace any deployed host or client. The
live owner must complete the fields in `wp10-approval-template.json` and resolve
every blocker marked `UNASSIGNED` before the corresponding action is allowed.
This packet intentionally leaves phase 4.0 unchecked.

## 1. Scope, available evidence, and limits

The desired canary is **one host: `demo01`**. It is not naraj, medano, lampadas,
SFTPGo, any other VM, any fleet deployment, a TLS vhost, an age identity, or an
`agenix rekey` operation. There is no authorization to infer those changes from
an SSH result. The SSH host/user authentication axes stay deliberately separate
from OpenSSH's key-exchange selection.

| Record | Result | Boundary |
|---|---|---|
| Evaluated base KEX | `mlkem768x25519-sha256`, SNTRUP forms, Curve25519 forms, then finite-field group-exchange SHA-256 | Evaluated configuration, not deployed proof |
| demo01 closure built | `/nix/store/b05azsfv8pq8shzbgj7qga69mzl33036-nixos-system-demo01-26.05.14234.f1e5c356f35d` | Medano build-only; not current-deployment provenance |
| SSH isolated lab | `/nix/store/q8a1ngi54bxgh709wnpjkqgidvm1xz8y-vm-test-run-pqc-ssh-direct-and-proxyjump` | Synthetic direct/two-hop/negative/positive checks pass |
| TLS isolated lab | `/nix/store/p04cwypqfjqr0zlnw1svgi8l3d82ky6f-vm-test-run-pqc-nginx-openssl-http-and-stream` | Separate protocol/track; confers no SSH runtime authority |
| Deployed binaries and state | `UNKNOWN` | Requires explicitly approved R-class baseline collection |
| Production canary | `UNAPPROVED` | O-01/O-03/O-11 gates are not satisfied |
| Local caladan candidate | `/usr/bin/ssh`: OpenSSH_10.5p1, LibreSSL 3.3.6 on arm64 Darwin; `-Q kex` includes the intended hybrid | `B`, capability only; no config/trust/identity/negotiation was inspected |

The evaluated hybrid-first list means the desired result may already exist at a
real peer. If the approved runtime baseline confirms an unchanged relevant
profile and fresh negotiation, record **observation-only**. Do not force a
written change solely to make the migration checkmark look meaningful.

## 2. Mandatory owner decisions before runtime access

`wp10-approval-template.json` is deliberately non-authoritative. Its revision
placeholder is invalid input to the phase-2 controller, and it has no approval
identity/reference. Do not fill it with guessed values or treat a non-empty
`approvedBy` field as cryptographic owner authentication.

| Decision | Required answer; still unassigned |
|---|---|
| O-01 accountable owner | Actual approver identity and durable review reference |
| Operator and recovery contact | Actual operator; independent/recovery contact and attended escalation |
| Controller host and lock | Host whose filesystem actually shares `/var/lib/fleet/pqc-migration-hold.json` and `/var/lib/fleet/pqc-fleet-run.lock` with both lampadas jobs, or a separately approved cross-host redesign |
| O-03 client matrix | Every client name, architecture, exact OpenSSH binary/version, and source of its test account |
| Authentication metadata | Pre-existing known-host path for **both hops** and the expected *public* user/host fingerprints; no private-key dumps |
| Fallback policy | Explicit allowed classical compatibility case, or no fallback. There is no implicit universal downgrade |
| Observation/abort budgets | Numeric success thresholds, UTC window, latency/CPU/byte/MTU limits and alert/failure checks, beginning with but not inventing values from single lab measurements |
| O-11 canary | Literal `demo01`, approved UTC maintenance window, named reviewer and nonexistent/sibling-target assertion |
| Nightly disposition | Applies separately to fleet-upgrade **and** fleet-self-upgrade; blocked with no target/pin/checkout updates, activations, probes, or reboots |
| Automatic rollback disposition | Explicit policy for demo01's `generationCanary` and `self-rescue`; these health checks do not prove the canary's chosen KEX |
| Recovery | Actually verified unaffected direct path **and** console/out-of-band route, with protected pre-change closure and remaining access documented |

### Recorded architecture choices (2026-12-07)

The repository owner explicitly selected **direct repository-owner accountability
and operation/recovery approval**, **lampadas shared-state controller**, and
**separate classical-compatibility experiments in addition to the mandatory
hybrid probe**. These are design inputs, not authorization for baseline access or
a canary. Client selection, identity/trust paths, numeric budgets/time windows,
console provenance, automatic rollback/watchdog disposition and immutable
candidate review are still unassigned. The classical experiment
`curve25519-sha256` is an explicitly bounded compatibility test, not ambient
fallback or permission to carry every old algorithm forward.

### Important shared-lock limitation

### Important shared-lock limitation

`ops/modules/fleet-migration-control.sh` protects a local filesystem. A hold file
on caladan does **not** stop nightly work on lampadas. Do not run merely
`--source /Users/emile/hefe3` on caladan and declare the nightly conflict solved.
Either the approved controller must execute with lampadas-shared lock state or
the owner must approve and test a different serialized lock mechanism. The
current code does not implement a distributed lock, signed remote authorization,
or failure-proof host recovery.

## 3. Preconditions that cannot be waived

Before an activation or rollback request:

1. HEAD, full 40-character reviewed commit, exact `sources.json` SHA-256, tree
   delta, non-ignored untracked-file manifest, source archive hash, exact package
   provenance, and the independent static/dynamic test references are all bound
   to one candidate. Current planning/code changes are uncommitted; do not invent
   a reviewed revision from `6a57abc` or commit without explicit owner approval.
2. Rebuild the exact same candidate, not merely a similarly named earlier output.
   If baseline `/run/current-system` differs from the expected provenance, stop
   and reconcile — never overwrite it under the assumption that a canary is safe.
3. `ops/tests/pqc/targets.json` and actual Nix invocation allow exactly one target.
   No `ops.nixos.all`, `deploy_image`, `scan`, `arr`, `code`, or private Nix input.
4. The off-lab controller and probe logic is rendered from the same immutable
   source that it tests. Working-tree-only or ignored files must not enter it.
5. Pin and upgrade paths are frozen: no npins bump, `git reset`, clean, fetch/update,
   unattended reboot, or unrelated deployment during an active hold.
6. Existing deploy wrappers contain `StrictHostKeyChecking=accept-new` in some
   paths. These are not a license for this canary to learn or replace trust. The
   candidate now has an offline-tested optional `WP10-STRICT-TRUST-V1` guard for
   `StrictHostKeyChecking=yes`, but the actual approved existing known-host and
   selected identity paths are still needed. Without that approved explicit
   opt-in, the old driver behavior is never the canary path. The guard preserves
   host identities; it does not establish trust without inspecting public fingerprints.
7. No plaintext secrets, decrypted payload dumps, private-key content, tokens,
   passphrases, `arr`, `code`, `ssh-keyscan`-to-trust writes, or ad-hoc `ssh-keygen`
   on production keys. Nothing in this document itself grants permission to read
   a real private key for a probe.
8. The active hold has a bounded expiry, but **expiry is never permission for
   automated release**, especially after a failure. Explicit matching release
   approval and fresh evidence is still required.

## 4. Read-only baseline allowlist (requires separate O-01/O-11 approval)

Only the owner-approved operator may collect the following sanitized facts. Each
command/ssh path is itself a fresh network admin session, not a result reported by
an untrusted parser. `sshd -T` is allowed for its effective configuration text;
this never authorizes copying private host keys, raw authorized-key lists, raw
full logs, or other secret-bearing files.

### Target metadata

```sh
readlink -f /run/current-system
readlink -f /run/booted-system
systemctl is-active sshd.service
systemctl show sshd.service --no-pager --property=Id,FragmentPath,DropInPaths,ExecStart,ActiveState,SubState
ss -ltnp '( sport = :22 )'
sshd -T -C user=root,host=demo01,addr=192.0.2.10 | grep -E \
  '^(kexalgorithms|ciphers|macs|hostkeyalgorithms|pubkeyacceptedalgorithms|pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication) '
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

`192.0.2.10` is documentation-only match-address input, not a claimed canary
address. The host-key command reports a public fingerprint **by path**; it is not
permission to print the key's private counterpart. If the actual expected key
path is different, baseline detects that rather than silently generating a key.
Record an absent/unknown path as `UNKNOWN`, not success.

### Controller/client metadata

For every owner-named client, record its executable absolute path, version,
compile/provider identity and capabilities without assuming caladan == lampadas
== medano == every human's laptop:

```sh
/path/to/selected/ssh -V
/path/to/selected/ssh -Q kex
```

The matching **public** user/host fingerprint is compared only through the
owner-approved existing trust source. Do not read or publish the private key.
The `known_hosts`, identity, console and controller paths remain placeholders
until approved.

### Nightly state (lampadas, read-only if approved)

Record `fleet-upgrade.timer` and `fleet-self-upgrade.timer` enablement and known
active state, plus only presence/absence/ownership metadata of:

```text
/var/lib/fleet/pqc-migration-hold.json
/var/lib/fleet/pqc-fleet-run.lock
```

Do not conclude that another host's state is clear because its local clock is
current. The locks' filesystem and controller host must be the same shared state
that the two jobs check/refuse, not just a directory with the same pathname.

Baseline is evidence class **R**. Not calling it a production deployment does not
make ordinary SSH metadata into offline C/B/L evidence.

## 5. Additive client profile — client-first, no server change

The owner must first approve one existing account/public-key fingerprint and the
existing known-host source. The following is a **shape to review**, not a command
currently approved for execution. It deliberately uses `/dev/null` for the user
config file and additive options rather than editing global `~/.ssh/config`.
`$APPROVED_IDENTITY` refers to an already authorized identity selected by the
owner, not a newly generated or newly trusted one.

```sh
ssh -F /dev/null -vv \
  -o ControlMaster=no -o ControlPath=none -o ControlPersist=no \
  -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$APPROVED_KNOWN_HOSTS" \
  -o IdentitiesOnly=yes -o IdentityAgent=none -o IdentityFile="$APPROVED_IDENTITY" \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
  -o KexAlgorithms=mlkem768x25519-sha256 \
  root@demo01 true
```

This client-only probe cannot later alter the host's key, the user's key, or the
host-key acceptance policy. Retain sanitized `-vv` lines for only chosen KEX,
host signature algorithm, selected cipher/MAC, overall auth success and public
fingerprints — not secret material, broad key lists, full process environments,
or pasted connection dumps. `true` performs no server-side mutation.

Only after this fact is known may the owner decide whether demo01 needs any
bind at all. If vuln/build or policy mismatch is found, stop rather than falling
back to an unallowed classical algorithm. No `KexAlgorithms=+...` append aliases;
if a classical compatibility test is separately approved, its explicit client
KEX list, window, exception owner, and abort decision are distinct entries and
must never be mislabeled PQ success.

### Required fresh direct and ProxyJump checks

Repeat independent fresh checks for:

1. owner-approved direct admin path;
2. client → ProxyJump → demo01, recording **both** client→medano and medano→demo01;
3. the real deployment/`nix copy` connection used by the eventual scoped driver
   (authenticated without actual activation for the baseline);
4. any separate rsync flow actually discovered and approved — none was
   established in WP-01 and none may be invented here.

For each: chosen KEX, host algorithm, cipher and MAC are separate. A successful
outer ProxyJump session does not prove the destination used hybrid KEX. SFTPGo's
TLS implementation and unrelated VM SSH are explicitly outside this one server.

Use the same isolated options and no implicit trusted-host changes. The canary's
SSH server adapter is `ssh`, not applied to Go, libssh or custom software.

### Separately requested classical compatibility experiment

The owner's 2026-12-07 selection includes a **separately bounded** experiment in
addition to the mandatory hybrid probe. When that later runtime gate is separately
approved, it is explicitly **NOT** a hybrid test: preserve every SSH-file/auth/trust
option from the review-shaped probe but replace only the KEX request with
`-o KexAlgorithms=curve25519-sha256`. Check for exactly that selected KEX and
record it as a classical exception with the same host/user authentication and
cipher/MAC checks. A failure to select hybrid here is expected and must not be
reported as downgrade or protocol failure of the mandatory case. Do not enable
this legacy case in ordinary client defaults, and do not use the fallback to
recover from a failed hybrid probe before the abort decision has been made.

## 6. Candidate binding and acceptance matrix

If a change is actually needed, the only authorized configuration intent is:

```text
demo01 only:
  cryptoPolicy.enable = true;
  cryptoPolicy.ssh.profile = "ssh-kex-hybrid-v1";
```

No common-vm-base, fleet, naraj or global auto option change is included by this
scope. v0 preserves the complete evaluated baseline, including its finite-field
fallback; v1 retains the intended hybrid/approved compatibility forms but drops
that finite-field-only legacy fallback. That is only a potential binding — not
an authorized production rollout.

| Check | Required evidence before calling this canary successful |
|---|---|
| Authenticated immutable closure | `/run/current-system` exactly matches intended build or documented prestate |
| Fresh hybrid direct | `mlkem768x25519-sha256`, correct selected cipher/MAC and valid account authorization |
| Fresh jump paths | Each hop independently verified; no claim from outer tunnel alone |
| Host/user authentication split | Prior public fingerprints unchanged; approved key still accepted; wrong host and wrong user keys rejected independently |
| Forbidden KEX | Explicit legacy-only offers reject if the deployed profile excludes them; never claim no algorithm was reached without inspecting it |
| Classical policy | Only explicitly allowed compatibility cases appear; correct new group positive checks are independent |
| Symmetric ciphers | AEAD/CTR evidence recorded separately; no inventing a universal cryptoPolicy-wide mapping |
| Deployment/recovery | Actual production driver path, console, gcroot/POSIX lock ownership and fresh provenance recorded |
| Siblings/nightly | No other hosts activated; no checkout/pin update; no new hold/lock ownership appears; timer/watchdog disposition is honored |
| Health/performance | Owner-approved numeric SLO/abort thresholds, latency, CPU and large-key/ciphertext/network observations |

For the negative-KEX case, `diffie-hellman-group-exchange-sha256` is the known
excluded v1 fallback from the v0 evaluation. Use it only in an isolated test
request; its pre-canary behavior may legitimately be different and must not be
assumed to already reject. No weak SHA-1/CBC/RC4 option is silently carried
forward as a new compatibility profile.

## 7. Stop, rollback, and recovery acceptance

Stop on unexpected selected algorithm/version/signature, corrupted runtime
output, clock expiry, dirty source or new untracked files, altered fingerprints,
unexpected client fallback, failed recovery, other target activity, anomalous
load/latency, or automatic watchdog/nightly ownership changes. Do not broaden a
client group/server list as a retry after a downgrade/failure.

A protected known-good closure must be created from **actual remote current
state** before mutation. Candidate and previous roots cannot clobber one another
or be declared from store paths on the wrong machine. Generic rollback code does
not prove valid GC-root registration; test it at the target runtime class.

- For every activation/probe failure: **retain the hold**. Do not resume nightly
  work merely to clear an inconvenient lock. The follow-up must be an attended
  recovery decision, not deletion of JSON until the hold disappears.
- Use an unaffected direct path/console to activate original v0 through the
  controlled path. Do not restore the whole generation blindly while newer
  credentials, tenant data, distro updates or package receipts can be damaged.
- A rollback result has kind `rollback-verification`, identity and post-dated
  actual observations, the protected pre-closure match, as well as a fresh check
  demonstrating connectivity/KEX; copying the activation probe is rejected.
- An observation-complete release additionally needs fresh happy-path checks,
  completed owner observation window, no daily-fleet drift, and a distinct owner
  release approval. Explicit owner intent to abandon lock or incident escalation
  does not silently become a broad fleet upgrade permission.
- Retirement or deletion of old identities/compatibilities/gc roots is not
  included in this canary.

Recorded packets, compromised past traffic, distributed known-host entries, and
existing SSH sessions do not become un-recorded by rollback. A v0 config may
restore connectivity, not erase historical cryptographic exposure.

## 8. Draft evidence packet fields

Collect one result for each row; leave every undocumented entry `UNKNOWN` or
`MISSING` rather than filling it with narrative confidence.

| Field | Required content |
|---|---|
| source | Controller host/filesystem, HEAD, pin digest, full source archive hash, full tree delta/untracked list |
| deployment | Target closure prior/after, booted closure prior/after, NixOS version, public build receipt |
| provenance | Actual client/binaries/providers/writer behavior separate from configuration |
| KEX evidence | Fresh direct and each ProxyJump hop, origin/destination, exact algorithms, timestamps, cipher/MAC |
| authentication | Accepted/rejected user-key method separately from host signature and public fingerprints |
| availability | Registers closed/accepted on direct and jumped paths; no unrelated target changes |
| nightly/watchdog | Timer and lock state, owner, hold retries, explicit disposition and no-drift evidence |
| negative tests | Bad known-host, unauthorized user key, forbidden KEX/group and restart behavior |
| performance | Owner-selected threshold primitives and measured comparisons with sufficient samples for their budget |
| evidence class | C / B / L / R independently; no R inference from a green isolated VM test |
| release/rollback | Approval references, release.json and distinct activation/rollback verification records |
| retained artifacts | Protected closure references, sanitized logs, optional nonsecret tunnel/run evidence, no secret/material dumps |

## 9. Remaining 4.0 blockers (all still open)

1. Owner/operator/recovery contact identities and durable approval reference.
2. Approved shared-state lock controller or a new separately reviewed cross-host design.
3. Full client/client-auth matrix and no-implicit-fallback policy.
4. UTC maintenance/observation windows and numeric thresholds/SLO/alerts.
5. Literally approved `demo01` canary and verified console/unaffected access.
6. Hold/test decision for each automatic watchdog and its behavior.
7. Immutable reviewed commit/pin candidate and actual deployed provenance match.
8. Approved driver/probe path that cannot relax host-key checking with
   `accept-new`, plus preserved public fingerprints.

Until these are closed, do **not** attempt the baseline allowlist, the additive
SSH probe, any lock creation, or any target deployment/reload.
