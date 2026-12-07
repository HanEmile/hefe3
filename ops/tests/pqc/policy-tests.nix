{ lib }:

let
  policyModule = ../../modules/crypto-policy.nix;

  # Minimal option stubs keep these tests independent of host imports and real
  # service activation. They exercise option types, merge scope, and assertions.
  stub = { lib, ... }: {
    options = {
      assertions = lib.mkOption {
        type = lib.types.listOf lib.types.attrs;
        default = [ ];
      };
      services.openssh.settings = lib.mkOption {
        type = lib.types.attrs;
        default = { };
      };
      services.nginx = {
        virtualHosts = lib.mkOption {
          type = lib.types.attrsOf (lib.types.submodule ({ lib, ... }: {
            options.extraConfig = lib.mkOption {
              type = lib.types.lines;
              default = "";
            };
          }));
          default = { };
        };
        streamConfig = lib.mkOption {
          type = lib.types.lines;
          default = "";
        };
      };
    };
  };

  evaluate = extra: (lib.evalModules {
    modules = [ stub policyModule ] ++ extra;
  }).config;

  evaluates = value: (builtins.tryEval (builtins.deepSeq value true)).success;
  failures = config: builtins.map
    (assertion: assertion.message)
    (builtins.filter (assertion: !assertion.assertion) config.assertions);

  disabled = evaluate [ ];
  ssh = evaluate [ {
    cryptoPolicy.enable = true;
    cryptoPolicy.ssh.profile = "ssh-kex-hybrid-v1";
  } ];
  http = evaluate [ {
    cryptoPolicy.enable = true;
    cryptoPolicy.nginx.http = {
      enable = true;
      virtualHost = "img.emile.space";
    };
  } ];
  stream = evaluate [ {
    cryptoPolicy.enable = true;
    cryptoPolicy.nginx.stream.enable = true;
  } ];

  hasExpectedSsh = ssh.services.openssh.settings.KexAlgorithms == [
    "mlkem768x25519-sha256"
    "sntrup761x25519-sha512"
    "sntrup761x25519-sha512@openssh.com"
    "curve25519-sha256"
    "curve25519-sha256@libssh.org"
  ];

  checks = {
    disabledLeavesSshUntouched = disabled.services.openssh.settings == { };
    disabledLeavesNginxUntouched =
      disabled.services.nginx.virtualHosts == { }
      && disabled.services.nginx.streamConfig == "";
    disabledReportHasNoBindings =
      disabled.cryptoPolicy.policyReport.bindings == [ ]
      && !disabled.cryptoPolicy.policyReport.enabled
      && disabled.cryptoPolicy.policyReport.negotiated == "UNKNOWN"
      && disabled.cryptoPolicy.policyReport.runtimeObservation == "UNKNOWN";
    validSshProfile = hasExpectedSsh && failures ssh == [ ];
    validSshReportIsNotRuntime =
      (builtins.length ssh.cryptoPolicy.policyReport.bindings) == 1
      && ssh.cryptoPolicy.policyReport.negotiated == "UNKNOWN";
    validVhostScope =
      lib.hasInfix ''ssl_conf_command Groups "X25519MLKEM768:X25519:P-256:P-384";''
        http.services.nginx.virtualHosts."img.emile.space".extraConfig
      && http.services.nginx.streamConfig == "";
    validStreamScope =
      lib.hasInfix ''ssl_conf_command Groups "X25519MLKEM768:X25519:P-256:P-384";''
        stream.services.nginx.streamConfig
      && stream.services.nginx.virtualHosts == { };
    unknownSshProfileFails = !evaluates (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "not-a-profile";
    } ]).services.openssh.settings;
    emptyProfileFails = !evaluates (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "";
    } ]).services.openssh.settings;
    wrongFamilyFails = !evaluates (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "tls13-kex-hybrid-public-v1";
    } ]).services.openssh.settings;
    draftAuthenticationProfileFails = !evaluates (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "ssh-auth-composite-lab-v0";
    } ]).services.openssh.settings;
    ambiguousHttpScopeFails = failures (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.http.enable = true;
    } ]) != [ ];
    missingHttpEnableFails = failures (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.http.virtualHost = "img.emile.space";
    } ]) != [ ];
    emptyVirtualHostFails = failures (evaluate [ {
      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.http = {
        enable = true;
        virtualHost = "";
      };
    } ]) != [ ];
    bindingWithoutMasterEnableFails = failures (evaluate [ {
      cryptoPolicy.ssh.profile = "ssh-kex-hybrid-v1";
    } ]) != [ ];
  };
in
{
  inherit checks;
  validation = if builtins.all (result: result) (builtins.attrValues checks)
    then true
    else throw "PQC crypto-policy tests failed: ${builtins.toJSON checks}";
}
