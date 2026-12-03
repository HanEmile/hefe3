# hefe3: Tailscale to NetBird migration plan

## Verdict

**Yes, the fleet can be migrated to NetBird one machine at a time, with Tailscale and NetBird running in parallel.** The public-facing services do not need to move at all.

This is **not just a daemon/package swap**. The main migration work is replacing:

- `pinto-pike.ts.net` MagicDNS names.
- Tailscale-issued TLS certificates.
- `tailscale serve` and named Tailscale Services.
- Tailscale SSH.
- Advertised exit nodes.
- Runtime-only Funnel configuration on `jules`.
- Firewall rules, monitoring, and deployment helpers that reference `tailscale0`.

No fundamental blocker was found. A safe migration is realistic **if access policies are default-deny, no exit route is auto-applied, public/LAN access is retained, and automated fleet upgrades are paused during cutover**.

---

# 1. Current topology and inventory

The repository contains **22 VM definitions and 11 machine definitions**, plus an empty `lankiveil` machine directory.

## Hypervisor and VM networks

`medano` owns the public Hetzner address and four libvirt bridges:

| Network | Subnet | VMs | Behavior |
|---|---|---|---|
| `virbr0` / `default` | `192.168.75.0/24` | 19 VMs | NAT through medano; normal service and deployment path |
| `virbr1` / `private` | `192.168.33.0/24` | `arr`, `rou` | `arr` uses `rou` as gateway |
| `virbr2` / `rou` | `192.168.34.0/24` | `rou` | NAT uplink for `rou` |
| `virbr3` / `code` | `192.168.35.0/24` | `code` | Outbound NAT; east-west traffic to other bridges blocked |

Sources: `ops/ipam/default.nix:6-133`, `ops/machines/x86/medano/libvirt/networking/`.

### Public ingress that should remain untouched

- Public TCP `80/443/6697` -> `naraj` at `192.168.75.2`.
- Public TCP/UDP `4001` -> `nomos` at `192.168.75.17`.
- Public IPv6 HTTP/HTTPS/IRC is also forwarded to `naraj`.
- `naraj` proxies the public web applications over bridge addresses.
- VM deployments normally use public `medano` as an SSH jump to bridge IPs.
- Most status-board VM metrics are also scraped over bridge IPs.

These paths are independent of Tailscale and provide an excellent migration fallback. See `ops/machines/x86/medano/networking.nix` and `ops/nixos.nix:352-374`.

**Public HTTP/HTTPS, IRC ingress, Kubo ingress, NFS, restic backups, and normal bridge-based deployments need no data-plane migration.**

## VM migration inventory

All VMs except `rou` import `vm-base.nix`, which enables:

- Tailscale with `--ssh`.
- Ports `80/443/9100` on `tailscale0`.
- Port `9100` on the bridge.
- Ordinary key-based OpenSSH.

See `ops/vms/x86/vm-base.nix:62-129`.

| VMs | Migration classification |
|---|---|
| `demo01`, `git`, `miki` | Easy pilots; no special Tailscale TLS/Serve configuration |
| `naraj`, `auth`, `md`, `photo`, `social`, `tmp`, `amalthea`, `nomos`, `pretix`, `r2wars` | Public services stay on bridge/naraj; migrate management overlay only |
| `minecraft`, `factorio` | Management overlay only in current configuration; audit actual external game connectivity independently |
| `rss` | **Hard:** `tailscale serve`, automatic TLS, MagicDNS base URL and OIDC callback |
| `data` | **Hard:** fixed Tailscale IP bindings for nginx and SFTPGo, stored Tailscale certificates, OIDC |
| `arr` | **Hard:** nginx binds `100.109.28.5`; Tailscale certificate renewal; gitignored `private.nix`; Mullvad-routed egress must remain unchanged |
| `irc` | **Hard:** Tailscale-only soju/ircc, MagicDNS certificate, monitoring references; public Ergo path remains unchanged |
| `jules` | **Unknown/high:** user is a Tailscale operator for Funnel, but actual Funnel configuration is runtime-only |
| `code` | **Security-sensitive:** joining the mesh could bypass the intended bridge isolation; needs dedicated policies or no NetBird client |
| `rou` | No Tailscale. Leave its separate Mullvad WireGuard/default-route/NAT setup alone |

## Bare-metal and other machines

| Machine | Current networking and migration impact |
|---|---|
| `medano` | Public static IPv4/IPv6; Tailscale SSH and advertised exit node; hypervisor, builder, NAT and recovery anchor |
| `lampadas` | Most coupled host: fixed `100.87.209.97` listeners, Tailscale SSH/exit node, certificates, watchdog, Prometheus/exporter, `svc:immich`, `svc:homeassistant`, ChirpStack firewall |
| `lernaeus` | Tailscale SSH; Sunshine nginx bound to `100.122.98.27`; MagicDNS certificate and Sunshine CSRF origin |
| `parella` | Simple Tailscale SSH plus exporter; no fixed overlay service configuration |
| `mail` | **No Tailscale configuration found.** Public mail/monitoring host; leave independent |
| `caladan` | Tailscale CLI package is declared, but its macOS daemon/app is externally managed; install NetBird alongside it manually |
| `lishash` | Actual nix-darwin Tailscale service configuration; simple client migration |
| Four BMCs | DHCP, ordinary SSH and Tailscale SSH; useful recovery paths; pilot NetBird on one before migrating their managed machines |
| `lankiveil` | Documented as a router, but `ops/machines/x86/lankiveil/` is empty. Its live state cannot be determined from this repo |
| Storagebox | External CIFS/restic destination; no migration needed |

---

# 2. Features gained, replaced, and lost

## Clear gains

### Better unattended provisioning

The current VM bootstrap requires an interactive `tailscale up` after first boot (`ops/vms/x86/README.md:149-177`).

NetBird setup keys provide:

- One-off or limited-use reusable keys.
- Expiration and revocation.
- Automatic peer group assignment.
- Fully unattended enrollment.

This fits the existing agenix/NixOS deployment model well. Use runtime secrets, not setup keys embedded in the Nix store.

### Self-hosting option

Self-hosting NetBird gives control over the management, signalling and relay infrastructure. Current self-hosted versions also support local users without requiring a separate IdP.

That is the largest architectural gain **if self-hosting is the goal**. With NetBird Cloud, the control-plane trust/dependency is simply moved from Tailscale to NetBird.

### More explicit routing and access model

NetBird offers:

- Unidirectional and bidirectional group policies.
- Protocol/port restrictions.
- Posture checks.
- Network resources and routing peers.
- Scoped exit-node distribution.
- Primary/failover or nearest-exit configurations.

The NetBird control plane can also be managed through its API/IaC tooling, which would improve on the current situation where important Tailscale ACLs and service definitions live outside the repository.

### SSH improvements, if desired

NetBird 0.61+ supports identity-aware SSH, local-user mappings, auditing, and native OpenSSH integration.

For this fleet, keep ordinary key-based OpenSSH for automation. It is already used by the deployment and fleet-upgrade paths. NetBird SSH can be added for interactive human access after basic connectivity is stable.

## Functionality that needs replacement rather than renaming

| Current Tailscale feature | NetBird position | Recommended migration |
|---|---|---|
| MagicDNS | NetBird peer DNS exists, but names will change | Use an owned peer domain plus a separate internal service zone |
| `tailscale cert` | No equivalent automatic per-peer public certificate workflow | Use ACME DNS-01 on an owned domain, or an internal CA |
| `tailscale serve` on `rss` | NetBird Reverse Proxy is not a drop-in local Serve replacement and is currently beta | Replace with existing nginx + DNS-01 certificate |
| `svc:immich` and `svc:homeassistant` | Extra DNS labels/custom zones can reproduce naming, not identical Service semantics | Ordinary nginx vhosts, DNS names and NetBird policies |
| Tailscale-issued certs on `data`, `arr`, `irc`, `lampadas`, `lernaeus` | Must be replaced | New per-service certificates before old ones are withdrawn |
| Tailscale SSH | NetBird SSH is available, but authentication and some OpenSSH behavior differ | Preserve ordinary OpenSSH; adopt NetBird SSH selectively |
| `jules` Funnel | NetBird Reverse Proxy/Expose is the closest equivalent, currently beta | Prefer publishing through `naraj`; otherwise test NetBird proxy explicitly |
| Exit nodes on `medano` and `lampadas` | Supported as NetBird default routes | Create manually selectable exit nodes with **Auto Apply disabled** |

## Real regressions or unavoidable changes

1. **The old `*.pinto-pike.ts.net` names cannot survive a full Tailscale retirement.** Bookmarks, IRC clients, Sunshine settings, miki's generated SSH command and application callbacks must move to new names.

2. **Zero-configuration per-peer HTTPS is lost.** It can be replaced cleanly, but certificate issuance and deployment become your responsibility.

3. **Tailscale Serve and named Services have no exact semantic equivalent.** Their behavior can be reproduced with nginx/DNS/policies, not by changing a flag.

4. **Funnel is a maturity risk.** Do not make production `jules` exposure depend on NetBird's beta Reverse Proxy without testing.

5. **Self-hosting can reduce availability rather than improve it.** A single self-hosted management/relay installation does not automatically match Tailscale's managed, geographically distributed control and relay infrastructure.

6. **Performance should not be assumed equal.** Both use WireGuard, but direct-versus-relay behavior, MTU, CPU usage and Sunshine latency need measurement.

NetBird's reverse proxy should **not** be adopted for core private HTTP services during the initial migration; the existing nginx/ACME architecture is already a safer replacement.

---

# 3. Recommended target design

## Choose the control plane before enrolling anything

### Lowest operational risk: NetBird Cloud

Use this if the objective is client/policy migration rather than self-hosting. It most closely preserves the current outsourced control-plane model.

### Self-hosting

Use a **dedicated management host outside medano's failure domain**, preferably a small independent VPS.

Do not make the only NetBird management and relay installation a VM on medano: medano reboots would take down the hypervisor, all VMs and the new control plane together. Avoid placing it on `mail` unless risking the independent alerting host is acceptable.

For self-hosting, add:

- Management database backup and tested restore.
- Signal/relay configuration.
- Break-glass local administrator access.
- Monitoring of management and relay health.
- A test for management outage during peer reconnect and reboot.
- Explicit acceptance of single-relay availability, or deploy redundant relays.

Do not run a throwaway Cloud PoC and later assume it can become a self-hosted production network without re-enrollment; decide the target control plane first.

## Addressing

Both overlays commonly use CGNAT space. Before enrolling the first peer:

- Select a dedicated NetBird range after checking all live LANs and routes, for example an unused `10.100.0.0/16`.
- Set it **before any peers join**.
- Do not overlap `192.168.33/34/35/75`, `10.64.0.0/16` used around Mullvad, home LANs or Tailscale routes.

Changing NetBird's account range later renumbers every peer, so this choice matters.

## Naming and TLS

A concrete naming scheme would be:

- Peer DNS: `<host>.vpn.emile.space`.
- Internal service DNS: `<service>.nb.emile.space`.
- TLS certificates issued through **ACME DNS-01** against the owned `emile.space` zone.

This allows valid browser-trusted certificates without exposing the internal services publicly. The service zone should only resolve for intended NetBird groups.

NetBird custom zones are suitable if supported by the selected management version; otherwise use its peer DNS domain with extra DNS labels or a small split-DNS deployment. The repository's pinned Nix package is **NetBird 0.71.4**, so control-plane/client feature compatibility must be checked rather than assuming every current online feature exists in 0.71.x.

## Access policy

Disable NetBird's initial `Default` all-to-all policy after creating replacements, **before general enrollment**.

Suggested policy groups:

- `human-admins` -> ordinary SSH on managed servers.
- `bmc-admins` -> four BMCs over SSH.
- `private-service-users` -> only required HTTPS/SFTP/IRC/Sunshine ports.
- `medano-monitor` -> `lampadas:9100`; existing VM bridge scraping can stay as-is.
- `irc-monitor` -> only explicitly intended targets.
- `exit-users` -> exit-node peers, with no server groups included.
- `code-isolated` -> no general peer access.

**For `code`, prefer either:**

1. Leave it off NetBird and administer it through medano; or
2. Enroll it into a dedicated group with only unidirectional admin -> `code` SSH/Mosh policies.

Do not give `code` a general mesh policy: that would recreate an east-west network around `virbr3`'s isolation. Test that `code` cannot initiate connections to any other peer.

No subnet routes need to be migrated from the repo -- none are declared -- but live Tailscale route advertisements still need auditing.

---

# 4. Incremental migration plan

## Phase 0 -- Discovery and safety preparation

1. Export the live Tailscale configuration:
   - Device/IP inventory.
   - ACL and Tailscale SSH policies.
   - Exit-node approvals and selected client routes.
   - MagicDNS/HTTPS settings.
   - Named Service definitions and approvals.
   - Subnet routes, if any.
   - Serve and Funnel state on every peer, especially `jules` and `lampadas`.

2. Record baseline routing, DNS and connectivity:
   - Public HTTPS/IRC/Kubo probes.
   - Private HTTPS and OIDC logins.
   - SFTP and soju.
   - Sunshine streaming, not just its admin UI.
   - NFS mounts and successful restic snapshots.
   - Positive **and negative** ACL cases.

3. Pause lampadas' nightly `fleet-upgrade` and `fleet-self-upgrade` timers during cutover. Do not use `deploy_all.sh` as a migration mechanism.

4. Confirm independent recovery:
   - Public medano SSH and `virsh console`.
   - LAN/initrd paths where applicable.
   - At least one working BMC power/reset path.
   - Mail/IRC alerting independent of the overlay.

5. Keep normal Nix rollback generations. Do not use `deploy_image` for migration.

## Phase 1 -- Control plane, policies and minimal pilot

1. Deploy the selected NetBird control plane and failure-domain design.
2. Configure the permanent address range, DNS design and restrictive groups/policies.
3. Add a separate NetBird NixOS module alongside Tailscale:
   - `wt0` interface.
   - Only the required per-host firewall openings.
   - Agenix-provided setup key.
   - No exit route or broad nameserver distribution.
4. Install NetBird on `caladan`.
5. Enroll only `demo01`.

**Pilot gate:** verify old and new SSH, DNS, direct/relayed connectivity, service restart, reboot persistence, no default-route changes, and a full rollback while Tailscale remains functional.

## Phase 2 -- Low-risk nodes, one at a time

Migrate the management overlay on:

- `git`, `miki`.
- `naraj`, `auth`, `md`, `photo`, `social`, `tmp`, `amalthea`, `nomos`, `pretix`, `r2wars`.
- `minecraft`, `factorio`.
- `lishash`, `parella`.
- One BMC, then the other BMCs after ARMv6 CPU/RAM and cold-boot testing.
- `medano`, initially **without exit-node routing**.

After every node:

- Confirm public/LAN/bridge access still works.
- Confirm both overlays' management access.
- Confirm public application health where applicable.
- Restart the relevant service and, for a representative subset, reboot the node.
- Retain Tailscale and the old generation.

## Phase 3 -- Replace specialized private services

Each is its own small migration with independent rollback.

### `rss` first

Use it to prove the DNS/TLS/OIDC pattern:

1. Create the new internal nginx HTTPS endpoint and DNS-01 certificate.
2. Expose Miniflux through that endpoint rather than `tailscale serve`.
3. Temporarily register both old and new OIDC callback URLs in Authelia.
4. Move `BASE_URL` and the application callback to the new origin.
5. Test login, logout, refresh, callback and health.
6. Keep Tailscale Serve available for rollback until stable.

### `data`

1. Add the new nginx virtual host and certificate.
2. Add the NetBird SFTP binding while retaining the Tailscale binding initially.
3. Update Authelia and SFTPGo origins together.
4. Test web OIDC and real SFTP uploads/downloads.
5. Confirm ordinary OpenSSH remains bound only to the bridge as intended.

### `arr`

1. Edit the local gitignored `private.nix` through its existing secure workflow.
2. Add the new listener and certificate before removing `100.109.28.5`.
3. Allow only intended HTTPS peers.
4. Verify every proxied *arr application.
5. Confirm its default route and public egress still go through `rou`/Mullvad.
6. Confirm the medano NFS mount is unchanged.

`arr` must be deployed manually; it is skipped by nightly fleet evaluation.

### `irc`

1. Replace the soju/ircc name and certificate.
2. Test actual senpai/irssi/Weechat connections.
3. Leave public Ergo TLS `6697` and WebIRC through naraj untouched.
4. Move monitoring targets selectively; do not "fix" currently denied VM-to-VM paths by adding broad policies.

### `lernaeus`

1. Add the new Sunshine admin HTTPS endpoint and certificate.
2. Update Sunshine's stateful CSRF origin.
3. Test actual game streaming throughput/latency over NetBird.
4. Verify its BMC recovery before withdrawing Tailscale.

### `lampadas`

Treat this as an atomic service migration, not a routine client change:

- nginx listeners and MagicDNS certificates.
- `makhor.baseUrl`.
- Prometheus and node-exporter address bindings.
- ChirpStack's interface-specific firewall rule.
- `svc:immich` replacement.
- `svc:homeassistant` replacement.
- Status-board's lampadas scrape address.
- Tailscale watchdog behavior.
- Fleet automation timing.

Only after all replacements pass should Tailscale be disabled. Replace the watchdog with deliberation; a naive restart loop around the new daemon could make outages worse.

### `jules`

This is a **go/no-go discovery item**. Inspect live Serve/Funnel state and user-level lingering services. Reproduce anything public through naraj where possible. Otherwise validate NetBird Reverse Proxy separately before removing Tailscale.

## Phase 4 -- Isolated and routed special cases

- Add `code` only under its dedicated restrictive policy, or leave it off the mesh.
- Leave `rou` off NetBird unless there is a concrete requirement.
- Confirm `arr` and `rou` routing tables before and after every relevant policy change.

## Phase 5 -- Exit nodes

Configure `medano` and `lampadas` as NetBird routing peers only after ordinary connectivity is stable.

- Distribution group contains human/client devices only.
- **Auto Apply off** for both; users select an exit explicitly.
- Keep them as separate choices rather than unintentionally combining different egress locations.
- Test public IPv4, IPv6, DNS leaks, reconnects and disabling the route.
- Do not apply exit-node routes to `arr`, `rou`, `code` or general servers.
- Review LAN exposure: a NetBird exit-node default route can also expose networks reachable by the routing peer.

## Phase 6 -- Retire Tailscale gradually

After at least one stable nightly/monitoring cycle:

1. Disable Tailscale on one migrated node at a time, initially leaving its state available for rollback.
2. Confirm no Serve/Funnel/certificate consumers remain.
3. Update all repo references before deleting the shared configuration:
   - `ops/vms/x86/vm-base.nix`
   - `ops/ipam/default.nix`
   - `ops/nixos.nix` (`deploy_ts`)
   - `ops/vms/x86/modules/tailscale-cert-renew.nix`
   - `tools/status-board/*`
   - IRC monitoring
   - medano's dispatcher/firewall rules
   - lampadas' Serve and watchdog units
   - user-facing miki and client examples
   - bootstrap and host documentation
4. Remove old certificate secrets and rekey agenix recipients.
5. Remove obsolete Tailscale firewall rules and packages.
6. Revoke/delete Tailscale devices only after the final runtime audit.
7. Resume automated fleet upgrades only when the checked-in VM, medano and lampadas configurations are consistent.

---

# 5. Required safety tests

For each migrated endpoint, test both positive and negative cases:

- Old management path still works before retirement.
- New NetBird path works after restart and cold boot.
- No unexpected `0.0.0.0/0` or `::/0` route appears.
- DNS changes are limited to intended zones/groups.
- Unauthorized peers cannot reach management or application ports.
- Services bound to all interfaces are not accidentally exposed on LAN/public interfaces.
- Public naraj/nomos ingress remains unchanged.
- NFS, backups, restic freshness and fleet reporting remain healthy.
- NetBird failure does not affect public application traffic or bridge deployment access.
- Direct and relayed connections are identified with `netbird status -d`.
- Management-plane loss and recovery are tested if self-hosting.
- Rollback is exercised on `demo01` and one specialized service before broad deployment.
- Certificate renewal and service reload are tested rather than waiting for expiry.

---

# 6. Repository drift to resolve during preflight

These make blind automation unsafe:

- `lankiveil` is documented but has no machine definition.
- `mail` is listed as tailnet-connected in the root README, but its config contains no Tailscale.
- Minecraft/Factorio forwarding described in the README does not match the actual medano DNAT configuration.
- `arr`'s hardcoded `100.109.28.5` is missing from IPAM.
- medano's watchdog-peer address is hardcoded in lampadas rather than recorded in IPAM.
- The status-board README still says VM metrics are scraped over Tailscale, while current code uses bridge IPs.
- Runtime Tailscale ACLs, named Services and `jules` Funnel state are not represented in Git.
- `arr` and `code` are excluded from nightly fleet deployment and need explicit handling.

None of these prevents migration, but they reinforce the need for a live preflight inventory.

---

# Recommendation

Proceed with a **coexistence migration**, not a big-bang replacement:

1. Decide Cloud versus independently hosted NetBird.
2. Export live Tailscale policy/runtime state.
3. Establish DNS-01-based replacement TLS.
4. Pilot `caladan + demo01` with default-deny policies and no exit routes.
5. Migrate simple nodes individually.
6. Rebuild `rss`, `data`, `arr`, `irc`, `lernaeus`, `lampadas` and `jules` as separate service migrations.
7. Migrate exit nodes last and retire Tailscale gradually.

With those gates, the migration can be done safely and reversibly. Without the runtime audit, DNS/TLS replacement, and explicit `code`/exit-route isolation, it should not be started.

## Relevant NetBird documentation

- Network settings and address ranges: https://docs.netbird.io/manage/settings/networks
- Custom DNS zones: https://docs.netbird.io/manage/dns/custom-zones
- Access policies and the permissive Default policy: https://docs.netbird.io/manage/access-control/manage-network-access
- Setup keys: https://docs.netbird.io/manage/peers/register-machines-using-setup-keys
- SSH: https://docs.netbird.io/manage/peers/ssh
- Exit nodes: https://docs.netbird.io/use-cases/remote-access/exit-nodes
- Reverse Proxy (currently beta): https://docs.netbird.io/manage/reverse-proxy
- Self-hosted versus Cloud: https://docs.netbird.io/about-netbird/self-hosted-vs-cloud
