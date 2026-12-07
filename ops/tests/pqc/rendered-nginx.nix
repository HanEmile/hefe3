{ h, evaluatedConfig }:

let
  lib = import (h.third_party."nixos-26.11" + "/lib");
  execStart = evaluatedConfig.systemd.services.nginx.serviceConfig.ExecStart;
  parts = lib.splitString " -c '" execStart;
  configArgument = builtins.elemAt parts 1;
  conf = lib.removeSuffix "'" configArgument;
  lines = lib.splitString "\n" (builtins.readFile conf);
  numbered = lib.imap0 (index: text: {
    line = index + 1;
    inherit text;
  }) lines;
  selected = builtins.filter
    (entry: builtins.match ".*(ssl_conf_command|ssl_protocols|server_name|listen|stream[[:space:]]*\\{).*" entry.text != null)
    numbered;
in
{
  inherit conf selected;
}
