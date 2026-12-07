# Protocol-specific, disabled-by-default migration profiles.
#
# This module owns only OpenSSH KEX and nginx OpenSSL group adapters. It never
# rotates identities, changes authentication, touches age recipients, or records
# negotiation. Install only after synthetic checks and the target's owner gate;
# the current evaluation imports are exclusively under ops/tests/pqc/.
{ config, lib, ... }:

let
  cfg = config.cryptoPolicy;

  profiles = {
    ssh-kex-hybrid-v0 = {
      family = "openssh-kex";
      status = "recorded-baseline";
      kexAlgorithms = [
        "mlkem768x25519-sha256"
        "sntrup761x25519-sha512"
        "sntrup761x25519-sha512@openssh.com"
        "curve25519-sha256"
        "curve25519-sha256@libssh.org"
        "diffie-hellman-group-exchange-sha256"
      ];
    };
    ssh-kex-hybrid-v1 = {
      family = "openssh-kex";
      status = "conditional-candidate";
      kexAlgorithms = [
        "mlkem768x25519-sha256"
        "sntrup761x25519-sha512"
        "sntrup761x25519-sha512@openssh.com"
        "curve25519-sha256"
        "curve25519-sha256@libssh.org"
      ];
    };
    tls13-kex-hybrid-public-v0 = {
      family = "nginx-openssl-groups";
      status = "recorded-baseline";
      groups = [ "X25519MLKEM768" "X25519" "P-256" "P-384" ];
    };
    tls13-kex-hybrid-public-v1 = {
      family = "nginx-openssl-groups";
      status = "conditional-candidate";
      groups = [ "X25519MLKEM768" "X25519" "P-256" "P-384" ];
    };
  };

  idsFor = family: builtins.attrNames (
    lib.filterAttrs (_: profile: profile.family == family) profiles
  );
  sshIds = idsFor "openssh-kex";
  tlsIds = idsFor "nginx-openssl-groups";

  sshEnabled = cfg.ssh.profile != null;
  bindings =
    lib.optional sshEnabled {
      protocol = "openssh-kex";
      profile = cfg.ssh.profile;
      algorithms = profiles.${cfg.ssh.profile}.kexAlgorithms;
    }
    ++ lib.optional cfg.nginx.http.enable {
      protocol = "nginx-http-vhost";
      virtualHost = cfg.nginx.http.virtualHost;
      profile = cfg.nginx.http.profile;
      algorithms = profiles.${cfg.nginx.http.profile}.groups;
    }
    ++ lib.optional cfg.nginx.stream.enable {
      protocol = "nginx-stream";
      profile = cfg.nginx.stream.profile;
      algorithms = profiles.${cfg.nginx.stream.profile}.groups;
    };

  groupsFor = name: lib.concatStringsSep ":" profiles.${name}.groups;
in
{
  options.cryptoPolicy = {
    enable = lib.mkEnableOption ''
      the selected cryptoPolicy adapters. Subordinate bindings and assertions
      remain disabled by default. This option does not indicate deployment or
      negotiated protocol support'';

    ssh.profile = lib.mkOption {
      type = lib.types.nullOr (lib.types.enum sshIds);
      default = null;
      description = ''
        Optional OpenSSH KEX profile. Requires cryptoPolicy.enable. Host/user
        authentication, ciphers, MACs, and known-host policy are not changed.
      '';
    };

    nginx.http = {
      enable = lib.mkEnableOption "the nginx HTTP-vhost OpenSSL group adapter";
      profile = lib.mkOption {
        type = lib.types.enum tlsIds;
        default = "tls13-kex-hybrid-public-v1";
        description = "HTTP-only OpenSSL group profile; never applies to stream listeners.";
      };
      virtualHost = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        example = "img.emile.space";
        description = ''
          Required vhost name when the HTTP adapter is enabled. A global HTTP
          binding is deliberately unsupported until separately approved.
        '';
      };
    };

    nginx.stream = {
      enable = lib.mkEnableOption "the independent nginx stream OpenSSL group adapter";
      profile = lib.mkOption {
        type = lib.types.enum tlsIds;
        default = "tls13-kex-hybrid-public-v1";
        description = "Stream-only OpenSSL group profile; never applies to HTTP vhosts.";
      };
    };

    policyReport = lib.mkOption {
      type = lib.types.attrs;
      readOnly = true;
      internal = true;
      description = "Declared configuration/package-policy evidence only, never runtime evidence.";
    };
  };

  config = lib.mkMerge [
    {
      assertions = [
        {
          assertion = cfg.enable || (!sshEnabled && !cfg.nginx.http.enable && !cfg.nginx.stream.enable);
          message = "cryptoPolicy: a subordinate binding requires cryptoPolicy.enable = true";
        }
        {
          assertion = cfg.nginx.http.enable == (cfg.nginx.http.virtualHost != null);
          message = "cryptoPolicy: HTTP adapter enablement and a non-null virtualHost must be specified together";
        }
        {
          assertion = cfg.nginx.http.virtualHost == null || cfg.nginx.http.virtualHost != "";
          message = "cryptoPolicy: virtualHost must not be empty";
        }
      ];

      cryptoPolicy.policyReport = {
        schemaVersion = 1;
        evidenceClass = "C";
        enabled = cfg.enable;
        inherit bindings;
        negotiated = "UNKNOWN";
        runtimeObservation = "UNKNOWN";
        note = "Declared adapter configuration only; no build/link feature or negotiated-session claim";
      };
    }

    (lib.mkIf (cfg.enable && sshEnabled) {
      services.openssh.settings.KexAlgorithms =
        profiles.${cfg.ssh.profile}.kexAlgorithms;
    })

    (lib.mkIf (cfg.enable && cfg.nginx.http.enable) {
      services.nginx.virtualHosts.${cfg.nginx.http.virtualHost}.extraConfig =
        lib.mkAfter ''
          ssl_conf_command Groups "${groupsFor cfg.nginx.http.profile}";
        '';
    })

    (lib.mkIf (cfg.enable && cfg.nginx.stream.enable) {
      services.nginx.streamConfig = lib.mkBefore ''
        ssl_conf_command Groups "${groupsFor cfg.nginx.stream.profile}";
      '';
    })
  ];
}
