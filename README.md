# hefe3

Nix/NixOS monorepo for the emile.space fleet.

`caladan` (aarch64 macOS) is the usual admin machine. `medano`, a Hetzner
x86_64 server, runs 22 libvirt VMs and builds their disk images. The other
configured NixOS machines are `lampadas`, `mail`, `lernaeus`, and `parella`;
`lishash` has a separate nix-darwin configuration. Most VMs join the
`pinto-pike.ts.net` Tailscale network, and restic backups use a Hetzner
Storagebox.

## Build and deploy

Run interactive commands from the repository root on caladan. Ordinary NixOS
deploys evaluate locally, then realise and activate the configuration on the
target. Building VM images requires medano as a remote x86_64-linux builder in
caladan's `/etc/nix/machines`.

```sh
# Switch a NixOS VM or physical machine to its committed configuration.
nix-build -A ops.nixos.<name>.deploy && ./result/bin/deploy

# Switch caladan using nix-darwin (activation asks for sudo).
nix-build -A ops.darwin.caladan.switch && ./result/bin/switch

# Build a VM disk image on medano and install it on the hypervisor.
nix-build -A ops.nixos.<vm>.deploy_image && ./result/bin/deploy-image

# Build and publish the personal site to naraj, then refresh Gemini.
./users/hanemile/emile_space/publish.sh

# Build the status-board package for medano.
nix-build -A tools.status-board.package --system x86_64-linux -j 0
```

A normal NixOS deploy activates through a detached systemd unit on the target
and polls its result. Image deploys install the qcow2 atomically under
`/keep/pools/vmpool/` on medano.

## Repository map

```text
default.nix                 readTree entry point and //users access rules
ops/
  nixos.nix                 NixOS evaluation, images, deploys, and VEX scans
  darwin.nix                nix-darwin evaluation and switch helpers
  ipam/default.nix          VM names, IPs, MACs, and ports
  acl/default.nix           machine access derived from users/*/keys
  machines/                 physical-machine and BMC configuration
  vms/x86/                  VM configuration and shared libvirt/NixOS modules
    demo01/                 minimal reference VM
    vm-base.nix             shared in-VM defaults
    libvirt-base.nix        shared domain defaults
  modules/                  shared NixOS modules
  pkgs/                     local packages and update scripts
  secrets/                  agenix recipients and encrypted files
  vex/local.openvex.json    locally reviewed vulnerability statements
third_party/npins/          pinned external sources
tools/status-board/         fleet dashboard
users/hanemile/             dotfiles, keys, websites, and personal projects
docs/                       installation and older operational notes
```

More focused guides:

- [VM creation and re-imaging](ops/vms/x86/README.md)
- [Secrets](ops/secrets/README.md)
- [BMC setup](ops/machines/aarch64/BMC.md)
- [Gemini publishing](ops/modules/emile-space-gemini/README.md)
- [Live troubleshooting notes](TROUBLESHOOT.md)

### Common changes

| Change | Edit | Apply |
|---|---|---|
| VM service | `ops/vms/x86/<vm>/default.nix` | Deploy the VM |
| VM domain, RAM, vCPUs, or bridge | `ops/vms/x86/<vm>/libvirt.nix` | Deploy medano |
| VM bridge IP, MAC, or port allocation | `ops/ipam/default.nix` | Deploy the VM and medano |
| Login access | `ops/acl/default.nix`, `users/*/keys/` | Deploy affected machines |
| Public forwarding | `ops/machines/x86/medano/networking.nix` (`natFlows`, `networking.nat.forwardPorts`, and related rules) | Deploy medano |
| Public proxy/TLS | `ops/vms/x86/naraj/default.nix` | Deploy naraj |
| SSO/OIDC | `ops/vms/x86/auth/` | Deploy auth and affected clients |
| Secret contents/recipients | `ops/secrets/` | Rekey if needed, then deploy consumers |
| Gemini publishing | `ops/modules/emile-space-gemini/` | Deploy naraj and medano |
| External inputs | `third_party/npins/` | `npins --directory third_party/npins update <name>`, then rebuild |

## Machines and networking

### Physical machines

| Machine | Role |
|---|---|
| caladan | Development/deploy machine (macOS, aarch64) |
| lishash | nix-darwin machine (aarch64) |
| medano | Hetzner hypervisor, public ingress, image builder |
| lampadas | Off-site bare-metal services and storage |
| mail | Mail services with host-local ACME |
| lernaeus | GPU workstation and Sunshine host |
| parella | Xeon Phi host |

Configuration lives under `ops/machines/{aarch64,x86}/<name>/`; see
[the BMC guide](ops/machines/aarch64/BMC.md) for the management boards.

### VMs

Each VM has `default.nix` (its NixOS configuration) and `libvirt.nix` (its
medano domain definition) under `ops/vms/x86/<name>/`.

| Purpose | VMs |
|---|---|
| Public ingress and identity | naraj, auth |
| Applications | md, git, data, miki, photo, amalthea, social, rss, pretix, irc, r2wars |
| Experiments and personal projects | tmp, demo01, nomos, jules |
| Sandboxed coding agents | code |
| Game servers | minecraft, factorio |
| VPN-routed private services | rou, arr |

`demo01` is the minimal template. VM roles and deployed services are defined in
each VM's configuration, rather than maintained as a second inventory here.

### Network topology

| Bridge | Subnet | Use |
|---|---|---|
| virbr0 | 192.168.75.0/24 | Default VM network |
| virbr1 | 192.168.33.0/24 | Private network for rou and arr |
| virbr2 | 192.168.34.0/24 | VPN exit network for rou |
| virbr3 | 192.168.35.0/24 | Isolated code-agent network |

- `ops/ipam/default.nix` is the source of truth for VM bridge IP/MAC and port
  allocations; some public and overlay addresses remain host-specific.
- medano's `networking.nix` declares public forwarding.
  `networking.nat.forwardPorts` handles external DNAT; `natFlows` adds hairpin,
  FORWARD, and SNAT rules for naraj services, while Kubo has explicit FORWARD
  rules. Forwarded public service ports are HTTP/HTTPS, Gemini TCP/1965, IRC
  TCP/6697, and Kubo TCP/UDP 4001.
- naraj terminates TLS for its proxied sites. Host-local services such as mail
  manage their own certificates.
- Most VMs import `vm-base.nix`, which configures networking from IPAM, SSH,
  Tailscale, and node-exporter.
- The code bridge allows outbound NAT but blocks east-west traffic. The only
  exception is TCP/6697 from code to naraj for the Polymarket IRC alert bot.

## Add a VM

The [VM guide](ops/vms/x86/README.md) includes complete file examples. The
short checklist is:

1. Add its IP/MAC to `ops/ipam/default.nix` and its access entry to
   `ops/acl/default.nix`.
2. Add `[ "ops" "vms" "x86" "<name>" ]` to the `exceptions` list in the root
   `default.nix`; `vm-base.nix` needs access to user keys through the ACL.
3. Copy `demo01` and edit `default.nix` and `libvirt.nix`. Image-built VMs use
   `hardware-image.nix`, not a generated `hardware-configuration.nix`.
4. Add `(vm "<name>")` to `ops/machines/x86/medano/default.nix`.
5. Run `deploy_image`, then deploy medano to define and start the domain.
6. Add the VM's SSH host public key in `ops/secrets/secrets.nix`, add that key
   to each required secret's recipient list, then run `ragenix -r` there.
7. Authenticate Tailscale once:

   ```sh
   ssh -J medano root@<vm-ip> 'tailscale up --ssh'
   ```

Later configuration changes use the normal `deploy` command; re-imaging is only
needed for disk replacement or recovery. Stop a VM before replacing its disk.

## Secrets

Recipients are declared in `ops/secrets/secrets.nix`; encrypted files use the
`.age` suffix.

```sh
cd ops/secrets
ragenix --edit <file>.age   # edit one secret
ragenix -r                  # re-encrypt after changing recipients
```

Rekey whenever recipients change, including adding a VM or rotating a host
key. Check the consumer's Nix configuration for the decrypted filename and
runtime path.

## Backups

`ops/vms/x86/modules/backups.nix` provides the `vmBackups` interface. Set
`vmBackups.paths` in a VM and use `backupPrepareCommand` when a database must
be dumped before its snapshot.

- Restic repositories live at
  `/mnt/storagebox-bx11/backup/<hostname>` on the CIFS-mounted Storagebox.
- Backup VMs need `storagebox_bx11_restic_password.age` and
  `storagebox_bx11_connection_config.age` in their recipient sets.
- Retention defaults to 7 daily, 5 weekly, 12 monthly, and 15 yearly snapshots.
- `excludePatterns` and `onCalendar` customize selection and scheduling.

See existing `vmBackups` users for complete import and configuration examples.

## Vulnerability scanning

[nixos-vex](https://github.com/datosh/nixos-vex) evaluates CVE statements
against each x86 NixOS configuration and drops statements whose conditions do
not hold. It evaluates configuration, not the running system.

```sh
# Build a host-specific OpenVEX feed.
nix-build -A ops.nixos.<host>.vexFeed

# Build the system and scan its SBOM on medano.
nix-build -A ops.nixos.<host>.scan && ./result/bin/scan

# Inspect dropped statements and their conditions.
nix-instantiate --eval --strict --system x86_64-linux \
  -A ops.nixos.<host>.config.nixosVex.dropped
nix-instantiate --eval --strict --system x86_64-linux \
  -A ops.nixos.<host>.config.nixosVex.conditions
```

- Failed conditions warn during evaluation. Add reviewed exceptions to
  `nixosVex.acknowledgedConditions`; findings remain visible in scans.
- `nixosVex.strict = true` turns failed conditions into evaluation errors.
- `ops/vex/local.openvex.json` contains additional reviewed statements and is
  passed to grype as a second VEX document.
- The upstream feed targets nixos-unstable while the fleet uses nixos-26.11;
  treat version-based suppressions as advisory and inspect them with grype's
  `--show-suppressed` option. Scans do not gate deploys.
- armv6l BMCs do not use the x86-only feed.

For ad-hoc tooling, `nix-shell ops/shells/vex` provides sbomnix, grype, and syft.

## Identity and certificates

See the [post-quantum migration plan](docs/security/post-quantum-cryptography.md)
and [canonical cryptography inventory](docs/security/cryptography-inventory.md)
for algorithm-specific policy, ownership, and lifecycle requirements. The
migration plan does not authorize production execution.

Authelia on auth provides SSO at `https://sso.emile.space`; OIDC clients are
separate files in `ops/vms/x86/auth/oidc_clients/`. Services without OIDC can
use naraj's nginx forward-auth integration.

Certificate sources vary by service:

1. naraj uses ACME for its proxied public sites; mail runs ACME for its own
   vhosts.
2. rss and some lampadas services use `tailscale serve` certificates.
3. arr, lernaeus, and irc obtain certificates through
   `tailscaleCertRenew.hostnames`; each service configures its own reload or
   consumption behavior.
4. data and some lampadas services use certificates stored as agenix secrets.
5. Agate uses a persistent self-signed TOFU certificate for
   `gemini://emile.space/`, not ACME.

## Status board

The dashboard in `tools/status-board/` runs on medano and listens on
`192.168.75.1:8090`. naraj exposes `https://status.emile.space/` (also
`status.medano.emile.space`) behind Authelia forward-auth and proxies it to
medano over virbr0.

It combines node-exporter and health-probe metrics, libvirt state, restic
snapshot freshness, and the generated `/etc/status-board-graph.json` and
`/etc/nat-flows.json` topology files.

## Operational notes

- `libvirt-base.nix` sets `restart = null` so VMs restart only when their
  domain XML changes, rather than on every medano switch.
- `ops/vms/x86/arr/private.nix` is intentionally gitignored. Use the supplied
  age encryption wrappers for its private contents.
- `deploy-image` refuses to replace a running VM's disk. Shut down the domain,
  re-image it, then start it again.
- Read `TROUBLESHOOT.md` for live incidents rather than copying those details
  into this overview.
