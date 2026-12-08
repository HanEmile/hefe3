{ config, lib, ... }:

{
  # Bound repeated crash/recovery restarts instead of producing a tight,
  # unbounded failure loop (for example when a filesystem is full). A failed
  # unit remains visible to syswatch rather than continually restarting. Any
  # service-specific restart policy overrides these defaults.
  config = lib.mkIf config.services.postgresql.enable {
    systemd.services.postgresql.serviceConfig = {
      RestartSec = lib.mkDefault "30s";
      StartLimitBurst = lib.mkDefault 5;
      StartLimitIntervalSec = lib.mkDefault 600;
    };
  };
}
