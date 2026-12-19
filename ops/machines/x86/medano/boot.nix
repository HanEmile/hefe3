{ hefe, ... }:

{
  config,
  lib,
  pkgs,
  ...
}:

{
  boot = {
    supportedFilesystems = [ "zfs" ];
    # Pin 6.12 LTS rather than following the release-default kernel on this
    # remote-only ZFS host. New default kernels may be non-LTS and can outrun
    # out-of-tree ZFS support; the pinned package remains available in 26.11.
    kernelPackages = pkgs.linuxPackages_6_12;
    zfs.devNodes = "/dev/disk/by-partlabel";
    # This pool has a single owner; avoid force-importing a pool that was not
    # exported cleanly and adopt the safe NixOS 26.11 default explicitly.
    zfs.forceImportRoot = false;
    # grave is not needed for /, so NixOS cannot infer it from fileSystems.
    # Import and unlock it in initrd as well; it backs the NFS media libraries.
    zfs.extraPools = [ "grave" ];

    kernelModules = [
      "nvme"
      "xhci_pci"
      "ahci"
      "usb_storage"
      "sd_mod"
      "e1000e"
    ];

    initrd = {
      systemd = {
        # NixOS 26.11 removes scripted stage 1. Use networkd for the static
        # initrd address formerly supplied through the kernel's ip= parameter.
        network = {
          enable = true;
          networks."10-enp0s31f6" = {
            matchConfig.Name = "enp0s31f6";
            address = [ "95.217.35.60/26" ];
            gateway = [ "95.217.35.1" ];
            dns = [ "8.8.8.8" "8.8.4.4" ];
            linkConfig.RequiredForOnline = "routable";
          };
        };

        # extraPools creates the stage-2 import unit. Pull the same unit into
        # initrd as well so unattended unlock receives grave's key prompt before
        # switching root, rather than leaving every NFS dataset locked.
        services.zfs-import-grave = {
          description = "Import ZFS pool grave";
          requiredBy = [ "initrd.target" "zfs-import.target" ];
          after = [
            "systemd-modules-load.service"
            "systemd-ask-password-console.service"
          ];
          before = [ "initrd.target" "shutdown.target" "zfs-import.target" ];
          conflicts = [ "shutdown.target" ];
          unitConfig.DefaultDependencies = false;
          serviceConfig = {
            Type = "oneshot";
            RemainAfterExit = true;
            Environment = "ZFS_FORCE=";
          };
          script = config.systemd.services.zfs-import-grave.script;
        };

        # Preserve the pre-mount SYSINIT rollback from scripted stage 1. The
        # import unit also loads the pool's encryption keys; no rpool dataset
        # may be mounted before the recursive rollback has completed.
        services.zfs-rollback-sysinit = {
          description = "Roll back the root pool to SYSINIT before mounting it";
          requiredBy = [ "initrd-root-fs.target" ];
          requires = [ "zfs-import-rpool.service" ];
          after = [ "zfs-import-rpool.service" ];
          before = [
            "sysroot.mount"
            "sysroot-home.mount"
            "sysroot-keep.mount"
            "sysroot-nix.mount"
            "sysroot-root.mount"
            "sysroot-usr.mount"
            "sysroot-var.mount"
            "sysusr-usr.mount"
            "initrd-root-fs.target"
          ];
          unitConfig.DefaultDependencies = false;
          serviceConfig.Type = "oneshot";
          script = ''
            ${config.boot.zfs.package}/sbin/zfs rollback -r rpool/nixos@SYSINIT
          '';
        };
      };

      kernelModules = [
        "e1000e"
        "aesni_intel"
        "igb"
      ];
      availableKernelModules = [
        "e1000e"
        "cryptd"
        "aesni_intel"
        "igb"
      ];

      network = {
        enable = true;
        ssh = {
          enable = true;
          # To prevent ssh clients from freaking out because a different host key is used,
          # a different port for ssh is useful (assuming the same host has also a regular sshd running)
          port = 2222;
          # hostKeys paths must be unquoted strings, otherwise you'll run into issues with boot.initrd.secrets
          # Keep the separate initrd identity on /keep so the SYSINIT rollback
          # cannot erase it. Never substitute the normal sshd host key here.
          hostKeys = [ /keep/etc/ssh/initrd_ed25519_key ];
          # systemctl default answers queued ZFS passphrase prompts through
          # systemd's ask-password agent and waits for boot to finish.
          authorizedKeys = map (key: ''command="systemctl default" ${key}'') (
            [
              "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPZi43zHEsoWaQomLGaftPE5k0RqVrZyiTtGqZlpWsew emile@caladan"
              # fleet-upgrade: lampadas feeds the ZFS passphrases through the
              # initrd sshd during the nightly 2am reboot (fleet-upgrade.nix).
              "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICD1tQPma3w8gUuHmwXouVI7O+ynPuOQbbmUAI/mmJHF fleet-upgrade-lampadas-initrd"
            ] ++ hefe.users.hanemile.keys.all
          );
        };
      };
    };

    loader = {
      efi = {
        efiSysMountPoint = "/boot/efi";
        canTouchEfiVariables = false;
      };

      generationsDir.copyKernels = true;

      grub = {
        enable = true;

        devices = [
          "/dev/nvme0n1"
          "/dev/nvme1n1"
        ];

        efiSupport = true;
        efiInstallAsRemovable = true;

        copyKernels = true;
        zfsSupport = true;

        # Saw this, but haven't tried it out yet, as I'd need a Hetzner KVM to debug
        # it and don't have the time
        # https://github.com/NixOS/nixpkgs/issues/214871#issuecomment-1419075335
        #
        # Currently getting
        #
        # ```
        # updating GRUB 2 menu...
        # mount: /boot/efis/efiboot0: move_mount() failed: No space left on device.
        #        dmesg(1) may have more information after failed mount system call.
        # mount: /boot/efi: move_mount() failed: No space left on device.
        #        dmesg(1) may have more information after failed mount system call.
        # ```
        #
        # mirroredBoots = [
        #   { devices = [ "nodev" ]; path = "/boot"; efiSysMountPoint = "/uefi0"; }
        #   { devices = [ "nodev" ]; path = "/boot"; efiSysMountPoint = "/uefi1"; }
        # ];

        # extraPrepareConfig = ''
        #   mkdir -p /boot/efis
        #   for i in  /boot/efis/*; do mount $i ; done

        #   mkdir -p /boot/efi
        #   mount /boot/efi
        # '';

        extraInstallCommands = ''
          ESP_MIRROR=$(${pkgs.coreutils}/bin/mktemp -d)
          ${pkgs.coreutils}/bin/cp -r /boot/efi/EFI $ESP_MIRROR
          for i in /boot/efis/*; do
            ${pkgs.coreutils}/bin/cp -r $ESP_MIRROR/EFI $i
          done
          ${pkgs.coreutils}/bin/rm -rf $ESP_MIRROR
        '';

      };
    };
  };
}
