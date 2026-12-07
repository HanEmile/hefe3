{ h, variant ? "baseline" }:

let
  nixos = h.third_party."nixos-26.11";
  lib = import (nixos + "/lib");
  targetPkgs = h.ops.nixos.naraj.config.nixpkgs.pkgs;

  variantModule =
    if variant == "baseline" then { }
    else if variant == "http" then {
      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.http = {
        enable = true;
        virtualHost = "one.test";
      };
    }
    else if variant == "stream" then {
      cryptoPolicy.enable = true;
      cryptoPolicy.nginx.stream.enable = true;
    }
    else if variant == "ssh-v0" then {
      cryptoPolicy.enable = true;
      cryptoPolicy.ssh.profile = "ssh-kex-hybrid-v0";
    }
    else throw "Unknown synthetic scope variant: ${variant}";
in
(import (nixos + "/nixos/lib/eval-config.nix") {
  inherit lib;
  system = "x86_64-linux";
  modules = [
    ../../modules/crypto-policy.nix
    {
      nixpkgs.pkgs = targetPkgs;
      networking.hostName = "pqc-synthetic-scope";
      system.stateVersion = "25.05";

      # Every path under /synthetic is a non-secret placeholder rendered into
      # configuration only. No key/certificate file is opened or generated.
      services.openssh.enable = true;
      services.nginx = {
        enable = true;
        recommendedTlsSettings = true;
        virtualHosts = {
          "one.test" = {
            addSSL = true;
            sslCertificate = "/synthetic/one.crt";
            sslCertificateKey = "/synthetic/one.key";
          };
          "sibling.test" = {
            addSSL = true;
            sslCertificate = "/synthetic/sibling.crt";
            sslCertificateKey = "/synthetic/sibling.key";
          };
        };
        streamConfig = ''
          server {
            listen 6697 ssl;
            ssl_certificate /synthetic/stream.crt;
            ssl_certificate_key /synthetic/stream.key;
          }
        '';
      };
    }
    variantModule
  ];
}).config
