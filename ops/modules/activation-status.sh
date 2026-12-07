# Start and wait for uniquely identified detached remote activations.
# Missing status is never success: collected transient units and empty status
# time out as failures. Test knobs default to production values.
# shellcheck shell=bash

hefe_activation_paths() {
  local token=$1
  case "$token" in
    ""|*[!A-Za-z0-9_.-]*)
      echo "invalid activation token" >&2
      return 64
      ;;
  esac
  HEFE_ACTIVATION_UNIT="hefe-deploy-$token"
  HEFE_ACTIVATION_RC="/run/hefe-deploy-$token.rc"
}

start_remote_activation() {
  local target=$1
  local token=$2
  hefe_activation_paths "$token" || return
  local rc_path=$HEFE_ACTIVATION_RC
  local unit=$HEFE_ACTIVATION_UNIT
  ssh "$target" \
    "rm -f -- $rc_path && systemd-run --collect --unit=$unit \
      /run/current-system/sw/bin/bash -c \
      '/nix/var/nix/profiles/system/bin/switch-to-configuration switch; rc=\$?; printf \"%s\\n\" \"\$rc\" > $rc_path; exit \"\$rc\"'"
}

wait_remote_activation() {
  local target=$1
  local rc_path=${2:-/run/hefe-deploy-switch.rc}
  local unit=${3:-hefe-deploy-switch}
  local rc=""
  local attempts=${HEFE_ACTIVATION_ATTEMPTS:-120}
  local delay=${HEFE_ACTIVATION_SLEEP_SECONDS:-5}
  local _

  case "$rc_path" in
    /run/hefe-deploy-*.rc) ;;
    *) echo "invalid activation rc path" >&2; return 64 ;;
  esac
  echo "activation running detached as $unit.service; polling $rc_path..."
  for _ in $(seq 1 "$attempts"); do
    rc=$(ssh -o ConnectTimeout=10 "$target" \
      "cat -- $rc_path 2>/dev/null" || true)
    [ -n "$rc" ] && break
    sleep "$delay"
  done
  ssh -o ConnectTimeout=10 "$target" \
    "journalctl -u $unit.service --no-pager -n 30" || true
  [ "$rc" = 0 ] || {
    echo "activation FAILED (unit=$unit rc='${rc:-timeout}')" >&2
    return 1
  }
  echo "activation OK (unit=$unit)"
}
