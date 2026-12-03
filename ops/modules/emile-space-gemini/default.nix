{ config, lib, pkgs, ... }:

let
  cfg = config.services.emile-space-gemini;
  converter = pkgs.writers.writePython3Bin "html-to-gemini" {
    # Keep the standalone converter readable without forcing docstrings and
    # long URL/signature lines into the writer helper's pycodestyle defaults.
    flakeIgnore = [ "E265" "E501" ];
  } ./html-to-gemini.py;
in
{
  options.services.emile-space-gemini = {
    enable = lib.mkEnableOption "the emile.space HTML-to-Gemini converter and Agate capsule";

    hostname = lib.mkOption {
      type = lib.types.str;
      default = "emile.space";
      description = "Public Gemini hostname. Agate creates a persistent TOFU certificate for it.";
    };

    sourceDir = lib.mkOption {
      type = lib.types.path;
      default = "/var/www/emile.space";
      description = "Directory containing the generated emile.space HTML pages.";
    };

    imageSourceDir = lib.mkOption {
      type = lib.types.path;
      default = "/var/www/img.emile.space";
      description = "Directory containing images referenced through img.emile.space.";
    };

    contentDir = lib.mkOption {
      type = lib.types.path;
      default = "/var/lib/agate/content";
      description = "Agate content path. The converter atomically replaces this symlink.";
    };

    port = lib.mkOption {
      type = lib.types.port;
      default = 1965;
      description = "TCP port on which Agate serves Gemini.";
    };

    openFirewall = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Open the Gemini TCP port in the host firewall.";
    };

    syncInterval = lib.mkOption {
      type = lib.types.str;
      default = "*:0/5";
      example = "hourly";
      description = "systemd calendar expression for refreshing pages changed outside the normal site publisher.";
    };
  };

  config = lib.mkIf cfg.enable {
    networking.firewall.allowedTCPPorts = lib.mkIf cfg.openFirewall [ cfg.port ];

    # ReadWritePaths requires its mount source to exist. Create the shared
    # parent before the converter, rather than relying on Agate's later
    # StateDirectory setup.
    systemd.tmpfiles.rules = [
      "d ${dirOf cfg.contentDir} 0755 root root - -"
    ];

    services.agate = {
      enable = true;
      # Bind IPv6 first: with Linux's default dual-stack behaviour it also
      # accepts IPv4, whereas binding 0.0.0.0 first makes the IPv6 bind fail.
      addresses = [
        "[::]:${toString cfg.port}"
        "0.0.0.0:${toString cfg.port}"
      ];
      contentDir = cfg.contentDir;
      hostnames = [ cfg.hostname ];
      # The upstream module's default is [ "" ], which would pass an empty
      # positional argument to Agate when no extra arguments were requested.
      extraArgs = [ ];
    };

    systemd.services.emile-space-gemini = {
      description = "Convert emile.space HTML pages to a Gemini capsule";
      wantedBy = [ "multi-user.target" ];
      after = [ "local-fs.target" ];
      serviceConfig = {
        Type = "oneshot";
        UMask = "0022";
        NoNewPrivileges = true;
        PrivateTmp = true;
        ProtectHome = true;
        ProtectSystem = "strict";
        ReadOnlyPaths = [ cfg.sourceDir cfg.imageSourceDir ];
        ReadWritePaths = [ (dirOf cfg.contentDir) ];
      };
      script = ''
        ${converter}/bin/html-to-gemini --publish \
          --hostname ${lib.escapeShellArg cfg.hostname} \
          --image-source ${lib.escapeShellArg cfg.imageSourceDir} \
          ${lib.escapeShellArg cfg.sourceDir} ${lib.escapeShellArg cfg.contentDir}
      '';
    };

    systemd.services.agate = {
      requires = [ "emile-space-gemini.service" ];
      after = [ "emile-space-gemini.service" ];
    };

    systemd.timers.emile-space-gemini = {
      description = "Refresh the emile.space Gemini capsule";
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = cfg.syncInterval;
        Persistent = true;
        Unit = "emile-space-gemini.service";
      };
    };
  };
}
