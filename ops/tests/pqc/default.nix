{ hefe, lib, ... }:

let
  policy = import ./policy-tests.nix { inherit lib; };
in
{
  inherit (policy) checks validation;

  sshLab = import ./ssh-lab.nix { inherit hefe; };
  tlsLab = import ./tls-lab.nix { inherit hefe; };

  # Inspectable read-only paths/manifests; evaluation never opens secret payloads.
  evidenceSchema = ./evidence.schema.json;
  runManifestTemplate = ./run-manifest.template.json;
  packageEvidence = ./wp01-package-evidence.json;
  targetAllowlist = ./targets.json;
  baselineMatrix = ./baseline-matrix.md;
}
