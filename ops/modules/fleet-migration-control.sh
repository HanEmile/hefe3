#!/usr/bin/env bash
# Shared mutual-exclusion primitives for nightly jobs and pqc-controlled.
# Existence of a hold or run lock always fails closed: inspect malformed,
# expired, and stale state manually rather than silently deploying over it.
# shellcheck shell=bash

FLEET_MIGRATION_HOLD=${FLEET_MIGRATION_HOLD:-${STATE:-/var/lib/fleet}/pqc-migration-hold.json}
FLEET_MIGRATION_RUN_LOCK=${FLEET_MIGRATION_RUN_LOCK:-${STATE:-/var/lib/fleet}/pqc-fleet-run.lock}
FLEET_RUN_OWNER=${FLEET_RUN_OWNER:-}

fleet_migration_hold_active() {
  [ -e "$FLEET_MIGRATION_HOLD" ] || [ -L "$FLEET_MIGRATION_HOLD" ]
}

fleet_migration_run_active() {
  [ -e "$FLEET_MIGRATION_RUN_LOCK" ] || [ -L "$FLEET_MIGRATION_RUN_LOCK" ]
}

fleet_migration_any_active() {
  fleet_migration_hold_active || fleet_migration_run_active
}

fleet_migration_reason() {
  if fleet_migration_run_active; then
    printf 'active fleet/migration run lock %s' "$FLEET_MIGRATION_RUN_LOCK"
    if [ -f "$FLEET_MIGRATION_RUN_LOCK/owner" ] && [ ! -L "$FLEET_MIGRATION_RUN_LOCK/owner" ]; then
      printf ' (owner: %s)' "$(cat "$FLEET_MIGRATION_RUN_LOCK/owner")"
    fi
  elif fleet_migration_hold_active; then
    printf 'controlled migration hold %s' "$FLEET_MIGRATION_HOLD"
  else
    printf 'no controlled migration hold or active run lock'
  fi
}

fleet_migration_acquire_run() {
  local owner=$1
  if fleet_migration_hold_active; then
    fleet_migration_reason >&2
    return 1
  fi
  if ! mkdir -p -- "$(dirname "$FLEET_MIGRATION_RUN_LOCK")"; then
    printf 'could not create fleet run lock parent directory\n' >&2
    return 1
  fi
  # Atomic O_EXCL acquisition shared by nightly jobs and pqc-controlled.
  if ! mkdir -- "$FLEET_MIGRATION_RUN_LOCK" 2>/dev/null; then
    fleet_migration_reason >&2
    return 1
  fi
  if ! printf '%s\n' "$owner" > "$FLEET_MIGRATION_RUN_LOCK/owner"; then
    rmdir -- "$FLEET_MIGRATION_RUN_LOCK" 2>/dev/null || true
    printf 'could not record fleet run owner; refusing to proceed\n' >&2
    return 1
  fi
  FLEET_RUN_OWNER=$owner
}

fleet_migration_release_run() {
  local expected=${1:-$FLEET_RUN_OWNER}
  local actual
  [ -n "$expected" ] || return 0
  if [ -L "$FLEET_MIGRATION_RUN_LOCK" ]; then
    printf 'not removing a symlinked fleet run lock\n' >&2
    return 1
  fi
  [ -d "$FLEET_MIGRATION_RUN_LOCK" ] || return 0
  if [ -L "$FLEET_MIGRATION_RUN_LOCK/owner" ]; then
    printf 'not reading a symlinked fleet run owner\n' >&2
    return 1
  fi
  actual=$(cat "$FLEET_MIGRATION_RUN_LOCK/owner" 2>/dev/null || true)
  if [ "$actual" != "$expected" ]; then
    printf 'not removing fleet run lock owned by %q (expected %q)\n' "$actual" "$expected" >&2
    return 1
  fi
  rm -f -- "$FLEET_MIGRATION_RUN_LOCK/owner"
  rmdir -- "$FLEET_MIGRATION_RUN_LOCK"
}

fleet_migration_require_clear() {
  if fleet_migration_any_active; then
    fleet_migration_reason >&2
    return 1
  fi
}
