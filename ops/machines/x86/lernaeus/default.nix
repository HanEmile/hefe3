# lernaeus - GPU workstation/box.
#
# Single 512GB NVMe SSD, 32GB RAM, NVIDIA RTX A2000 6GB. Encrypted ZFS
# (rpool, native encryption) with systemd-boot + UEFI and initrd-ssh
# remote unlock. See ./README.md for the install runbook.
#
# readTree passes the first arg-set (hefe/lib/pkgs); the NixOS module
# system passes the second (config/...). boot.nix and gpu.nix take both.
{
  hefe,
  pkgs,
  lib,
  ...
}@args1:

{
  config,
  ...
}@args2:

{
  boot.binfmt.emulatedSystems = [ "armv6l-linux" ];

  imports = [
    (import ./boot.nix (args1 // args2))
    (import ./gpu.nix (args1 // args2))
    (import ./sway.nix (args1 // args2))
    (import ./gaming.nix (args1 // args2))
    (import ./sunshine.nix (args1 // args2))
    ../../../vms/x86/modules/tailscale-cert-renew.nix
    (import ./fans.nix (args1 // args2))
    (import ./nic.nix (args1 // args2))
    (import ./bluetooth.nix (args1 // args2))
    ./hardware-configuration.nix
  ];

  networking = {
    hostName = "lernaeus";
    # hostId is required by ZFS; must be unique and stable. Generated at
    # install time with `head -c4 /dev/urandom | od -A none -t x4`. MUST
    # match the value baked into the on-disk install, or the pool won't
    # auto-import.
    hostId = "51392d58";

    domain = "home.arpa."; # RFC 8375, matches lampadas
    search = [ "home.arpa" ];

    # NetworkManager handles both wired DHCP and Wi-Fi, with nm-applet in
    # the Sway tray for selecting hotspots. The initrd has its own DHCP.
    useDHCP = lib.mkDefault false;
    networkmanager.enable = true;

    nameservers = [
      "8.8.8.8"
      "8.8.4.4"
      "1.1.1.1"
    ];

    firewall = {
      enable = true;
      # node-exporter is opened on the tailscale interface only (below).
      allowedTCPPorts = [ ];
    };
  };

  time.timeZone = "Europe/Berlin";

  hardware.enableRedistributableFirmware = true;

  # Compressed RAM swap instead of a disk swap device. 32GB RAM box; this
  # avoids the rpool/swap zvol whose /dev/zvol udev symlink raced the
  # scripted-initrd device wait and wedged boot. zram never blocks boot.
  zramSwap = {
    enable = true;
    memoryPercent = 50;
  };

  # Users are derived from the per-host ACL (ops/acl/default.nix), exactly
  # like medano. root's key is pinned here as a safeguard.
  users =
    let
      acl = hefe.ops.acl;
      hostname = config.networking.hostName;
      aclconf = with acl; (usersForHost host."${hostname}");
    in
    {
      mutableUsers = false;
      users = aclconf.users // {
        root = aclconf.users.root or { } // {
          openssh.authorizedKeys.keys = (aclconf.users.root.openssh.authorizedKeys.keys or []) ++ hefe.users.hanemile.keys.all;
        };
        # emile is the autologin/sway/gaming user (created by the ACL's
        # withDefault, which sets isNormalUser + authorizedKeys). Merge ON
        # TOP of the ACL entry (don't replace it) to add the desktop+gaming
        # groups: input/video for sway, audio for sound, gamemode for the
        # gamemoded perf governor, wheel for sudo.
        emile = aclconf.users.emile // {
          extraGroups = (aclconf.users.emile.extraGroups or [ ]) ++ [
            "wheel"
            "video"
            "input"
            "audio"
            "gamemode"
            "networkmanager"
          ];
          # Local-console password (yescrypt hash of a known passphrase).
          # Committing the hash here is acceptable for THIS box because:
          #  - SSH password auth is disabled (services.openssh.settings
          #    .PasswordAuthentication = false + KbdInteractiveAuthentication
          #    = false), so this hash can ONLY be used at the physical
          #    console / lock screen, never remotely.
          #  - lernaeus is a single-user LAN gaming box behind full-disk
          #    encryption; the disk passphrase is the real security gate.
          #  - mutableUsers = false would otherwise wipe any `passwd`-set
          #    password on every deploy; declaring it keeps console login
          #    working across rebuilds.
          # Rotate by replacing this hash: `mkpasswd -m yescrypt`.
          hashedPassword = "$y$j9T$wpNdEESbWz8.Q7ZcfySvW0$X/iaWpKcGJWiGSSP2pku8TaA/a.5hsWkxe2Ww3XCt18";
        };
      };
      groups = aclconf.groups;
    };

  nix.settings = {
    system-features = [ "nixos-test" "benchmark" "big-parallel" "kvm" "gccarch-armv6kz" "gccarch-x86-64-v2" ];
    trusted-users = [
      "root"
      "@wheel"
    ];

    # Pull cached store paths from medano (over legacy ssh://) in addition
    # to the public cache. medano has most of the fleet's closures already
    # built, so building lernaeus locally substitutes from medano first,
    # then cache.nixos.org, and only compiles what neither has (e.g. the
    # nvidia kernel module). lernaeus's nix-build@lernaeus key is
    # authorized on medano via ops/acl (medano.lernaeus). require-sigs is
    # relaxed for the ssh substituter since medano's store paths aren't
    # signed.
    # NOTE: ssh:// here is the LEGACY store protocol, on purpose. With
    # ssh-ng:// we repeatedly hit the "deadlock mid-copy on big closures"
    # bug (sunshine deploy, ~12k paths): connection ESTABLISHED, both ends
    # idle in poll() with unacked bytes, transfer wedged forever. ssh://
    # (nix-store --serve) does not show this. Re-test ssh-ng:// when nix
    # is upgraded substantially.
    substituters = [
      "ssh://lernaeus@medano.emile.space"
      "https://cache.nixos.org/"
    ];
    trusted-substituters = [
      "ssh://lernaeus@medano.emile.space"
    ];
    require-sigs = false;
  };

  # The nix daemon (root) needs to know medano's host key and which
  # identity to use when connecting as the substituter. The build-pull key
  # was generated at /root/.ssh/id_ed25519 during bring-up.
  programs.ssh.knownHosts."medano.emile.space".publicKey =
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDo2MqY7BD6rd/L3UURx/2kTuHMC7V7WmW74bCsejChq";

  environment.systemPackages = with pkgs; [
    vim
    git
    tmux
    htop
    dust
    tailscale
    ethtool
    dmidecode

    blueman
    bluez

    firefox
  ];

  hardware.graphics = {
    enable = true;
    extraPackages = [
      pkgs.nvidia-vaapi-driver
    ];
  };

  programs.mosh.enable = true;

  services = {
    openssh = {
      enable = true;
      ports = [
        22
        2222
      ];
      settings = {
        PasswordAuthentication = false;
        KbdInteractiveAuthentication = false;
      };
    };

    tailscale = {
      enable = true;
      extraUpFlags = [ "--ssh" ];
    };

    vnstat.enable = true;

    # Weekly scrub for the single-disk pool (no redundancy, but scrub
    # still surfaces checksum errors before they bite).
    zfs.autoScrub.enable = true;

    # Prometheus node-exporter, tailscale-only (mirrors medano).
    prometheus.exporters.node = {
      enable = true;
      listenAddress = "0.0.0.0";
      port = 9100;
      enabledCollectors = [
        "systemd"
        "logind"
        "processes"
      ];
    };
  };

  networking.firewall.interfaces."tailscale0".allowedTCPPorts = [ 9100 ];

  nix = {
    gc = {
      automatic = true;
      dates = "weekly";
      options = "--delete-older-than 14d";
    };
    settings.auto-optimise-store = true;
  };

  system.stateVersion = "25.05";
}
