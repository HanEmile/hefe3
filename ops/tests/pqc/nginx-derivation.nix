{ h, evaluatedConfig }:

let
  lib = import (h.third_party."nixos-26.11" + "/lib");
  execStart = evaluatedConfig.systemd.services.nginx.serviceConfig.ExecStart;
  parts = lib.splitString " -c '" execStart;
  conf = lib.removeSuffix "'" (builtins.elemAt parts 1);
  contextNames = builtins.attrNames (builtins.getContext conf);
  derivations = builtins.filter (name: lib.hasSuffix "-nginx.conf.drv" name) contextNames;
  drvPath =
    if builtins.length derivations == 1
    then builtins.head derivations
    else throw "Expected exactly one generated nginx.conf derivation, got ${builtins.toJSON derivations}";
in
{
  inherit conf drvPath;
}
