{
  hefe,
  pkgs,
  system,
  lib,
  ...
}@args:

let
  sources = hefe.third_party;
  localVex = ./vex/local.openvex.json;
  nixos = sources."nixos-26.11";
  securityUpdates = import sources."nixos-unstable" {
    system = "x86_64-linux";
    config.allowUnfree = true;
  };

  nixosFor =
    machineName: extraModules:
    let
      pkgs = import nixos {
        system = "x86_64-linux";
        config.allowUnfree = true;
        overlays = [
          # makhor
          (final: prev: {
            makhor = final.callPackage hefe.ops.pkgs.makhor {
              inherit pkgs;
            };
          })

          # syzkaller
          (final: prev: {
            syzkaller = final.callPackage hefe.ops.pkgs.syzkaller {};
          })

          # Compatible security updates missing from the stable pin. In
          # particular inetutils 2.7 in unstable carries the CVE patches that
          # the same-version package in stable lacks.
          (final: prev: {
            inherit (securityUpdates)
              alsa-lib
              capstone
              inetutils
              libcap
              libmemcached
              libusb1;
          })

          # Keep the complete mirage-crypto family in lockstep. Version 2.1.0
          # is vulnerable to CVE-2026-87732; 2.4.1 also avoids its former
          # blanket broken marker. Never bypass the insecure-package check.
          (final: prev:
            let
              mirageCryptoVersion = "2.4.1";
              mirageCryptoSource = prev.fetchurl {
                url = "https://github.com/mirage/mirage-crypto/releases/download/v${mirageCryptoVersion}/mirage-crypto-${mirageCryptoVersion}.tbz";
                hash = "sha256-MyiGw2XGA1B3485namPaj3UAwVoWKLPAfhObDlUfH28=";
              };
            in
            {
              ocamlPackages_5_2 = prev.ocamlPackages_5_2.overrideScope (_: p: {
                mirage-crypto = p.mirage-crypto.overrideAttrs (old: {
                  version = mirageCryptoVersion;
                  src = mirageCryptoSource;
                  # Both annotations referred to 2.1.0, not this fixed release.
                  meta = old.meta // { broken = false; knownVulnerabilities = [ ]; };
                });
                mirage-crypto-ec = p.mirage-crypto-ec.overrideAttrs (_: {
                  version = mirageCryptoVersion;
                  src = mirageCryptoSource;
                });
                mirage-crypto-pk = p.mirage-crypto-pk.overrideAttrs (_: {
                  version = mirageCryptoVersion;
                  src = mirageCryptoSource;
                });
                mirage-crypto-rng = p.mirage-crypto-rng.overrideAttrs (_: {
                  version = mirageCryptoVersion;
                  src = mirageCryptoSource;
                });
              });
            })

          # soju: nixpkgs lags upstream releases; track the latest tag so we
          # get new features (client-cert-auth, etc.) without waiting for a
          # channel bump.
          (final: prev: {
            soju = final.callPackage hefe.ops.pkgs.soju {};
          })

          # rust
          (import (sources."rust-overlay"))

          # fix immich
          (final: prev: {
            python313 = prev.python313.override {
              packageOverrides = pFinal: pPrev: {
                albumentations = pPrev.albumentations.overridePythonAttrs (oldAttrs: {
                  doCheck = false; # Skip running pytest during the build
                });
              };
            };
          })

        ];
      };

      lib = import (nixos + "/lib");

      nixVirtSrc = sources."NixVirt".outPath + "/flake.nix";
      nixVirtFlake = import nixVirtSrc;
      nixVirtOutput = (
        nixVirtFlake.outputs {
          self = null;
          nixpkgs = nixos.outPath;
        }
      );
      nixVirtModule = nixVirtOutput.nixosModules.default;
      nixVirtLib.lib = nixVirtOutput.lib;

      agenix = (sources."agenix".outPath + "/modules/age.nix");

      # OpenVEX feed module (github.com/datosh/nixos-vex): evaluates the
      # baseline feed's triage conditions against this system's configuration
      # and builds a per-host feed (system.build.vexFeed). Statements whose
      # conditions fail are dropped with an eval warning, keeping the
      # corresponding CVEs visible in scans. x86_64 hosts only; armv6l BMCs
      # go through nixosForBmc and don't get a feed.
      # Wrap nixos-vex with per-host acknowledgement of expected condition
      # mismatches. Acknowledgement only silences the evaluation warning: the
      # statements are still dropped and their findings remain in scans. Any
      # new, unacknowledged mismatch keeps warning normally.
      nixosVexModule = { config, lib, options, pkgs, ... }@moduleArgs:
        let
          upstream = import (sources."nixos-vex".outPath + "/modules") moduleArgs;
          cfg = config.nixosVex;
          unacknowledged = builtins.removeAttrs cfg.dropped cfg.acknowledgedConditions;
        in
        {
          options = upstream.options // {
            nixosVex = upstream.options.nixosVex // {
              acknowledgedConditions = lib.mkOption {
                type = lib.types.listOf lib.types.str;
                default = [ ];
                example = [ "fs-cifs-not-mounted" "netfs-unused" ];
                description = ''
                  Expected nixos-vex condition mismatches whose evaluation
                  warnings are acknowledged. Their findings remain in scans.
                '';
              };
            };
          };
          config = upstream.config // {
            warnings = lib.optional (unacknowledged != { }) ''
              nixos-vex: unacknowledged condition mismatch(es): ${lib.concatStringsSep ", " (builtins.attrNames unacknowledged)}.
              Inspect config.nixosVex.dropped; their findings will appear in scans.
            '';
          };
        };
    in
    import (nixos + "/nixos/lib/eval-config.nix") {
      inherit lib;
      system = "x86_64-linux";
      specialArgs = {
        inherit args sources;
        nixvirt = nixVirtLib;
      };
      modules = [
        machineName # //ops/machines/x86/<name>/default.nix
        nixVirtModule # virtualisation
        agenix # secrets
        ./modules/postgresql-resilience.nix
        { nixpkgs.pkgs = pkgs; }
        nixosVexModule # OpenVEX feed (system.build.vexFeed)
      ] ++ extraModules;
    };

  # ── armv6l-linux (BMC Raspberry Pi) NixOS evaluation ──────────────────
  #
  # Cross-compilation: the NixOS config targets armv6l-linux (RPi 1) but
  # all compilation happens on x86_64-linux (medano, the remote builder).
  # This avoids the need for an armv6l builder or binfmt emulation.

  nixosLib = import (nixos + "/lib");

  nixosForBmc =
    machineDef:
    let
      agenix = (sources."agenix".outPath + "/modules/age.nix");
    in
    import (nixos + "/nixos/lib/eval-config.nix") {
      lib = nixosLib;
      system = null;
      specialArgs = {
        inherit hefe args sources;
      };
      modules = [
        (sources."nixos-hardware".outPath + "/raspberry-pi/1/sd-image.nix")
        machineDef
        agenix
        {
          # Cross-compilation: build on x86_64-linux, target armv6l-linux.
          nixpkgs.buildPlatform.system = "x86_64-linux";
          nixpkgs.hostPlatform.system = "armv6l-linux";
          nixpkgs.config = {
            allowUnfree = true;
            allowUnsupportedSystem = true;
            allowBroken = true;
          };
          sdImage.compressImage = false;
        }
      ];
    };


  build = hostname: ''
    ${pkgs.nix}/bin/nix-build \
      -A ops.nixos.${hostname}.toplevel \
      --system "x86_64-linux" \
      -j 0 \
      --cores 0 \
      --keep-going \
      --builders-use-substitutes \
      --show-trace \
      -v
  '';

  instantiate = hostname: ''
    ${pkgs.nix}/bin/nix-instantiate \
      -A ops.nixos.${hostname}.toplevel \
      --system "x86_64-linux" \
      --show-trace
  '';

  buildScriptFor =
    hostname:
    pkgs.writeShellScriptBin "build" ''
      set -ue

      echo "[STEP 1/4]: Building host"
      ${build hostname}
    '';

  deployScriptForOpts =
    { hostname,
      host_suffix ? "",
      sshTarget ? null,
      sshJump ? null,
      buildOnTarget ? false,
    }:
    let
      target = if sshTarget != null then sshTarget else "${hostname}${host_suffix}";
      sshOpts = if sshJump != null
                then "-o ProxyJump=root@${sshJump} -o StrictHostKeyChecking=accept-new"
                else "";
    in
    if buildOnTarget then
    pkgs.writeShellScriptBin "deploy" ''
      set -ue
      PQC_SSH_ARGS=(${sshOpts})
      PQC_NIX_SSHOPTS="${sshOpts}"
      ${builtins.readFile ./modules/pqc-deploy-trust.sh}
      pqc_prepare_canary_nix_sshopts "${hostname}" "${toString sshJump}"

      echo "[STEP 1/4]: Evaluating ${hostname} on caladan (no local build)"
      DRV=$(${instantiate hostname})

      # Guard against bad evaluation output:
      if [[ "$DRV" != /nix/store/* ]]; then
        echo "Error: Evaluation failed to produce a valid store path. Got: '$DRV'" >&2
        exit 1
      fi
      echo "drv: $DRV"

      echo "[STEP 2/4]: Shipping the derivation to ${target} (jump=${toString sshJump})"
      NIX_SSHOPTS="$PQC_NIX_SSHOPTS" ${pkgs.nix}/bin/nix copy \
        --derivation \
        --to "ssh-ng://root@${target}?compress=true" \
        --no-check-sigs \
        --verbose \
        "$DRV"

      echo "[STEP 3/4]: Building on ${target} + setting the profile"

      # 1. Build the derivation and extract ONLY the resulting /nix/store/... path
      OUT=$(ssh "''${PQC_SSH_ARGS[@]}" root@${target} \
        "nix-store --realise \"$DRV\"" | tail -n 1)

      echo "built: $OUT"

      # 2. Set the system profile using the explicit store path
      ssh "''${PQC_SSH_ARGS[@]}" root@${target} \
        "nix-env -p /nix/var/nix/profiles/system --set \"$OUT\""

      echo "[STEP 4/4]: Switching to configuration on target (detached)"
      # The switch restarts sshd/tailscaled and drops THIS ssh session -
      # which used to kill switch-to-configuration mid-run and leave the
      # target with services stopped and no autostart (lampadas 2026-11-15
      # twice incl. an interactive deploy). Run it as a transient unit
      # owned by PID1; poll completion over fresh short ssh calls.
      # Record the switch's exit status in a state file instead of querying
      # the transient unit afterwards: systemd-run --collect GCs the unit the
      # moment it stops and `systemctl show` on a collected unit happily
      # reports ExecMainStatus=0, turning a FAILED switch into "activation
      # OK" (lampadas 2026-11-16 rebooted onto a half-activated config).
      ssh "''${PQC_SSH_ARGS[@]}" root@${target} \
        "rm -f /run/hefe-deploy-switch.rc; \
         systemd-run --collect --unit=hefe-deploy-switch \
           /run/current-system/sw/bin/bash -c \
           '/nix/var/nix/profiles/system/bin/switch-to-configuration switch; echo \$? > /run/hefe-deploy-switch.rc'"
      echo "activation running detached as hefe-deploy-switch.service; polling..."
      rc=
      for _ in $(seq 1 120); do
        rc=$(ssh -o ConnectTimeout=10 "''${PQC_SSH_ARGS[@]}" root@${target} \
          "cat /run/hefe-deploy-switch.rc 2>/dev/null" || true)
        [ -n "$rc" ] && break
        sleep 5
      done
      ssh -o ConnectTimeout=10 "''${PQC_SSH_ARGS[@]}" root@${target} \
        "journalctl -u hefe-deploy-switch.service --no-pager -n 30" || true
      [ "$rc" = 0 ] || { echo "activation FAILED (rc=''${rc:-timeout})"; exit 1; }
      echo "activation OK"
    ''
    else
    pkgs.writeShellScriptBin "deploy" ''
      set -ue
      PQC_SSH_ARGS=(${sshOpts})
      PQC_NIX_SSHOPTS="${sshOpts}"
      ${builtins.readFile ./modules/pqc-deploy-trust.sh}
      pqc_prepare_canary_nix_sshopts "${hostname}" "${toString sshJump}"

      echo "[STEP 1/4]: Building host ${hostname}"
      ${build hostname}

      echo "[STEP 2/4]: Copying build result to host (target=${target} jump=${toString sshJump})"
      NIX_SSHOPTS="$PQC_NIX_SSHOPTS" ${pkgs.nix}/bin/nix copy \
        --to "ssh-ng://root@${target}?compress=true" \
        --substitute-on-destination \
        --no-check-sigs \
        --verbose \
        ./result

      echo "[STEP 3/4]: Setting the profile"
      ssh "''${PQC_SSH_ARGS[@]}" root@${target} \
        nix-env \
          -p /nix/var/nix/profiles/system \
          --set $(readlink ./result)

      echo "[STEP 4/4]: Switching to configuration (detached)"
      # See the buildOnTarget variant: the switch restarts sshd/tailscaled
      # and would otherwise be killed when this ssh session drops.
      # Record the switch's exit status in a state file instead of querying
      # the transient unit afterwards: systemd-run --collect GCs the unit the
      # moment it stops and `systemctl show` on a collected unit happily
      # reports ExecMainStatus=0, turning a FAILED switch into "activation
      # OK" (lampadas 2026-11-16 rebooted onto a half-activated config).
      ssh "''${PQC_SSH_ARGS[@]}" root@${target} \
        "rm -f /run/hefe-deploy-switch.rc; \
         systemd-run --collect --unit=hefe-deploy-switch \
           /run/current-system/sw/bin/bash -c \
           '/nix/var/nix/profiles/system/bin/switch-to-configuration switch --verbose --show-trace; echo \$? > /run/hefe-deploy-switch.rc'"
      echo "activation running detached as hefe-deploy-switch.service; polling..."
      rc=
      for _ in $(seq 1 120); do
        rc=$(ssh -o ConnectTimeout=10 "''${PQC_SSH_ARGS[@]}" root@${target} \
          "cat /run/hefe-deploy-switch.rc 2>/dev/null" || true)
        [ -n "$rc" ] && break
        sleep 5
      done
      ssh -o ConnectTimeout=10 "''${PQC_SSH_ARGS[@]}" root@${target} \
        "journalctl -u hefe-deploy-switch.service --no-pager -n 30" || true
      [ "$rc" = 0 ] || { echo "activation FAILED (rc=''${rc:-timeout})"; exit 1; }
      echo "activation OK"
    '';

  deployScriptFor =
    hostname:
    host_suffix:
    deployScriptForOpts { inherit hostname host_suffix; buildOnTarget = true; };

  # Vulnerability scan for one host (see "Vulnerability scanning" in README):
  # build the per-host OpenVEX feed, realise the toplevel on medano, then run
  # sbomnix + grype there with the feed applied. Advisory only: exit code
  # follows grype's, findings need manual triage.
  scanScriptFor =
    name:
    pkgs.writeShellScriptBin "scan" ''
      set -ue

      echo "[STEP 1/4]: Building the per-host OpenVEX feed (${name})"
      ${pkgs.nix}/bin/nix-build \
        -A ops.nixos.${name}.vexFeed \
        --system "x86_64-linux" \
        -j 0 \
        -o result-vex
      VEX=$(readlink ./result-vex)

      echo "[STEP 2/4]: Realising the toplevel on medano"
      DRV=$(${instantiate name})
      ${pkgs.nix}/bin/nix copy \
        --derivation \
        --to "ssh-ng://root@medano?compress=true" \
        --no-check-sigs \
        "$DRV"
      OUT=$(ssh root@medano \
        "nix-store --realise \"$DRV\"" | tail -n 1)
      echo "built: $OUT"

      echo "[STEP 3/4]: Building scan tools and shipping everything to medano"
      TOOLS=$(${pkgs.nix}/bin/nix-build \
        -E 'let nixos = (import ./third_party {})."nixos-26.11";
                p = import nixos { system = "x86_64-linux"; };
            in p.symlinkJoin {
                 name = "vex-scan-tools";
                 paths = [ p.sbomnix p.grype ];
               }' \
        --system "x86_64-linux" \
        -j 0 \
        --no-out-link)
      ${pkgs.nix}/bin/nix copy \
        --to "ssh-ng://root@medano?compress=true" \
        --no-check-sigs \
        "$VEX" "$TOOLS" "${localVex}"

      echo "[STEP 4/4]: sbomnix + grype on medano (feeds: $VEX + local)"
      ssh root@medano "\
        $TOOLS/bin/sbomnix $OUT --cdx /tmp/hefe-sbom-${name}.cdx.json && \
        $TOOLS/bin/grype sbom:/tmp/hefe-sbom-${name}.cdx.json --vex $VEX --vex ${localVex}"
    '';

  deployVmScriptFor =
    name:
    let
      ipam =
        hefe.ops.ipam.default."${name}" or
        hefe.ops.ipam.private."${name}" or
        hefe.ops.ipam.code."${name}" or
        null;
      target =
        if ipam != null then ipam.v4
        else throw "deployVmScriptFor: no IPAM entry for ${name}";
    in
    deployScriptForOpts {
      hostname = name;
      sshTarget = target;
      sshJump = "medano";
      # The two-hop view (evaluate locally, realise via medano, copy closure
      # back) keeps breaking nightly in ssh/known_hosts/driver races.
      # Build on the target instead - same flow medano has always used.
      # Skinnier VMs (1 GiB) fetch ~everything from the cache anyway, so
      # local RAM is never the constraint.
      buildOnTarget = true;
    };

  imageFor =
    name:
    let
      linuxPkgs = import nixos {
        system = "x86_64-linux";
        config.allowUnfree = true;
      };
      linuxLib = import (nixos + "/lib");
      nixosCfg = (nixosFor hefe.ops.vms.x86."${name}" (homeModulesFor name "vms")).config;
    in
    (import ./lib/mkVmImage.nix) {
      pkgs = linuxPkgs;
      lib = linuxLib;
      inherit nixos;
      nixosConfig = nixosCfg;
      inherit name;
    };

  # Image deploy without ever moving the qcow2 over the network: medano is
  # the x86_64 builder, so we ship only the .drv, build there (mirrors the
  # buildOnTarget flow of deployScriptForOpts) and cp the result straight
  # into the vmpool. (The previous flow realised the multi-GB image into
  # caladan's store and then scp'd it back up, which took ages.)
  deployImageScriptFor =
    name:
    pkgs.writeShellScriptBin "deploy-image" ''
      set -ue

      echo "[STEP 1/5]: Confirming the target VM is not running on medano"
      if ssh root@medano "virsh domstate ${name} 2>/dev/null" | grep -q running; then
        echo "ERROR: VM '${name}' is running on medano. Shut it down first." >&2
        exit 1
      fi

      echo "[STEP 2/5]: Instantiating the image build (no local build)"
      DRV=$(${pkgs.nix}/bin/nix-instantiate \
        -A ops.nixos.${name}.image \
        --system "x86_64-linux" \
        --show-trace)
      echo "drv: $DRV"

      echo "[STEP 3/5]: Shipping the derivation to medano"
      ${pkgs.nix}/bin/nix copy \
        --derivation \
        --to "ssh-ng://root@medano?compress=true" \
        --no-check-sigs \
        "$DRV"

      echo "[STEP 4/5]: Building the image on medano"
      OUT=$(ssh root@medano \
        "nix-store --realise $DRV" | tail -n 1)
      echo "built: $OUT"

      echo "[STEP 5/5]: Installing the image as /keep/pools/vmpool/${name}.qcow2 (on medano)"
      ssh root@medano "set -e; \
        if [ -f $OUT/${name}.qcow2 ]; then IMG=$OUT/${name}.qcow2; else IMG=$OUT/nixos.qcow2; fi; \
        cp --sparse=always \"\$IMG\" /keep/pools/vmpool/${name}.qcow2.new; \
        mv -f /keep/pools/vmpool/${name}.qcow2.new /keep/pools/vmpool/${name}.qcow2; \
        ls -lh /keep/pools/vmpool/${name}.qcow2"

      echo
      echo "Image deployed. Start with: ssh root@medano 'virsh start ${name}'"
    '';

  homeModulesFor =
    name: type:
    let
      homeNix =
        hefe.path.origSrc + "/ops/${type}/x86/${name}/home.nix";
    in
    if builtins.pathExists homeNix then
      [
        (hefe.third_party."home-manager".outPath + "/nixos")
        homeNix
      ]
    else
      [ ];

  # ── BMC build / deploy / flash / qemu scripts ─────────────────────────

  bmcBuildScript =
    name:
    pkgs.writeShellScriptBin "build" ''
      set -ue
      echo "Building SD card image for ${name} (armv6l-linux)..."
      echo ""
      echo "Prerequisites:"
      echo "  - A Linux builder that can handle armv6l-linux"
      echo "  - Either: binfmt emulation on the nix-darwin linux-builder VM"
      echo "    or: a remote armv6l/aarch64 builder with binfmt"
      echo ""
      ${pkgs.nix}/bin/nix-build \
        -A ops.nixos.${name}.sdImage \
        -j 0 \
        --cores 0 \
        --keep-going \
        --builders-use-substitutes \
        --show-trace \
        -v
      echo ""
      echo "SD image built:"
      ls -lh ./result/sd-image/
    '';

  bmcFlashScript =
    name:
    pkgs.writeShellScriptBin "flash" ''
      set -ue
      if [ -z "''${1:-}" ]; then
        echo "Usage: $(basename "$0") /dev/diskN"
        echo ""
        echo "On macOS: diskutil list   (use /dev/rdiskN for speed)"
        exit 1
      fi
      DISK="$1"

      echo "Building SD card image for ${name}..."
      ${pkgs.nix}/bin/nix-build \
        -A ops.nixos.${name}.sdImage \
        -j 0 --cores 0 --keep-going --builders-use-substitutes --show-trace

      IMG=$(find ./result/sd-image/ -name '*.img' -o -name '*.img.zst' | head -1)
      [ -n "$IMG" ] || { echo "ERROR: no image found" >&2; exit 1; }

      echo ""
      echo "Image: $IMG"
      echo "Target: $DISK"
      read -p "This will ERASE $DISK. Continue? [y/N] " confirm
      [ "$confirm" = "y" ] || exit 1

      if [[ "$IMG" == *.zst ]]; then
        ${pkgs.zstd}/bin/zstd -d "$IMG" --stdout | sudo dd of="$DISK" bs=64K status=progress
      else
        sudo dd if="$IMG" of="$DISK" bs=64K status=progress
      fi
      echo "Done. Eject the SD card and boot your Pi."
    '';

  bmcQemuScript =
    name:
    pkgs.writeShellScriptBin "qemu-bmc" ''
      set -ue

      echo "Building SD card image for ${name}..."
      ${pkgs.nix}/bin/nix-build \
        -A ops.nixos.${name}.sdImage \
        -j 0 --cores 0 --keep-going --builders-use-substitutes --show-trace

      IMG=$(find ./result/sd-image/ -name '*.img' | head -1)
      [ -n "$IMG" ] || { echo "ERROR: no .img found (compression enabled?)" >&2; exit 1; }

      WORKDIR=$(mktemp -d)
      trap "rm -rf $WORKDIR" EXIT

      echo "Copying image to $WORKDIR..."
      cp "$IMG" "$WORKDIR/sd.img"
      ${pkgs.qemu}/bin/qemu-img resize "$WORKDIR/sd.img" 2G

      echo ""
      echo "Starting QEMU (versatilepb, arm1176, 256MB RAM)..."
      echo "  SSH forwarded: localhost:2222 -> guest:22"
      echo "  Press Ctrl-A X to exit QEMU."
      echo ""

      exec ${pkgs.qemu}/bin/qemu-system-arm \
        -M versatilepb \
        -cpu arm1176 \
        -m 256 \
        -drive file="$WORKDIR/sd.img",format=raw,if=sd \
        -nographic \
        -serial stdio \
        -no-reboot \
        -net nic \
        -net user,hostfwd=tcp::2222-:22
    '';

  bmcDeployScript =
    name:
    pkgs.writeShellScriptBin "deploy" ''
      set -ue

      echo "[STEP 1/4]: Building ${name} toplevel"
      ${pkgs.nix}/bin/nix-build \
        -A ops.nixos.${name}.toplevel \
        -j 0 --cores 0 --keep-going --builders-use-substitutes --show-trace -v

      echo "[STEP 2/4]: Copying closure to ${name}"
      NIX_SSHOPTS="" ${pkgs.nix}/bin/nix copy \
        --to "ssh-ng://root@${name}?compress=true" \
        --no-check-sigs \
        --verbose \
        ./result

      echo "[STEP 3/4]: Setting the profile"
      ssh root@${name} \
        nix-env -p /nix/var/nix/profiles/system --set $(readlink ./result)

      echo "[STEP 4/4]: Switching to configuration (detached)"
      # Unique unit/rc identity prevents concurrent or subsequent BMC deploys
      # from attributing another run's status to this caller. A collected unit
      # must never be queried as proof of activation success.
      activation_token="${name}-$(date +%s)-$$"
      ${builtins.readFile ./activation-status.sh}
      start_remote_activation root@${name} "$activation_token" || {
        echo "activation start FAILED"; exit 1;
      }
      wait_remote_activation root@${name} "$HEFE_ACTIVATION_RC" "$HEFE_ACTIVATION_UNIT"
    '';

  # ── Per-type conf builders ─────────────────────────────────────────────

  # type being "machines" or "vms"
  conf = name: type:
    let
      homeModules = homeModulesFor name type;
      eval = nixosFor hefe.ops."${type}".x86."${name}" homeModules;
    in
    {
    "${name}" =
      {
        config = eval.config;
        toplevel = eval.config.system.build.toplevel;
        # Per-host OpenVEX feed from the nixos-vex module (advisory triage).
        # Which statements were dropped (conditions not holding) shows up as
        # eval warnings; inspect with:
        #   nix-instantiate --eval --strict --json \
        #     -A ops.nixos.<host>.config.nixosVex.dropped
        vexFeed = eval.config.system.build.vexFeed;
        build = buildScriptFor "${name}";
        scan = scanScriptFor name;
        deploy =
          if type == "vms"
          then deployVmScriptFor name
          else deployScriptFor name "";
        deploy_ts = deployScriptFor name ".pinto-pike.ts.net";
      }
      // (lib.optionalAttrs (type == "vms") {
        image = imageFor name;
        deploy_image = deployImageScriptFor name;
      });
  };

  bmcConf =
    name:
    {
      "${name}" = {
        config = (nixosForBmc hefe.ops.machines.aarch64."${name}").config;
        toplevel = (nixosForBmc hefe.ops.machines.aarch64."${name}").config.system.build.toplevel;
        sdImage = (nixosForBmc hefe.ops.machines.aarch64."${name}").config.system.build.sdImage;
        build = bmcBuildScript name;
        flash = bmcFlashScript name;
        qemu = bmcQemuScript name;
        deploy = bmcDeployScript name;
      };
    };

  machine = name: conf name "machines";
  vm = name: conf name "vms";

  # ── Directory scanners ─────────────────────────────────────────────────

  abc =
    func: dir:
    lib.attrsets.mergeAttrsList (
      lib.attrsets.attrValues (
        lib.attrsets.mergeAttrsList (
          builtins.map (x: { "${x}" = (func "${x}"); }) (
            builtins.attrNames (lib.attrsets.filterAttrs (k: v: v == "directory") (builtins.readDir dir))
          )
        )
      )
    );

  abcFiltered =
    func: dir: filter:
    lib.attrsets.mergeAttrsList (
      lib.attrsets.attrValues (
        lib.attrsets.mergeAttrsList (
          builtins.map (x: { "${x}" = (func "${x}"); }) (
            builtins.filter filter (
              builtins.attrNames (lib.attrsets.filterAttrs (k: v: v == "directory") (builtins.readDir dir))
            )
          )
        )
      )
    );

  # Ignore placeholders such as lankiveil until they contain an actual module;
  # readTree's metadata for an empty directory is not a NixOS configuration.
  machines = abcFiltered machine ./machines/x86 (
    n: builtins.pathExists (./machines/x86 + "/${n}/default.nix")
  );
  vms = abc vm ./vms/x86;
  bmcs = abcFiltered bmcConf ./machines/aarch64 (n: lib.hasSuffix "-bmc" n);

  withAll = keys: keys // { all = builtins.attrValues keys; };
in
withAll (machines // vms // bmcs)
