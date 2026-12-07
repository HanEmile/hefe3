# Optional, explicit opt-in to deterministic per-hop deployment trust.
# Inactive profiles leave the original behavior/options untouched.
# shellcheck shell=bash

pqc_prepare_canary_nix_sshopts() {
  local expected_host=$1
  local jump=${2:-}
  local mode=${PQC_TRUST_MODE:-}
  local known_hosts=${PQC_SSH_KNOWN_HOSTS:-}
  local identity_file=${PQC_SSH_IDENTITY_FILE:-}
  local path resolved proxy
  local -a options=()
  local -a forward=()

  if [ -z "$mode" ]; then
    return 0
  fi
  if [ "$mode" != "WP10-STRICT-TRUST-V1" ]; then
    echo "unsupported PQC deployment trust profile; refusing connection" >&2
    return 64
  fi
  if [ "$expected_host" != demo01 ] || [ "${PQC_CANARY_HOST:-}" != demo01 ]; then
    echo "WP10 trust is literal demo01-only; refusing connection" >&2
    return 65
  fi

  for path in "$known_hosts" "$identity_file"; do
    case "$path" in
      /*) ;;
      *) echo "trusted deployment paths must be absolute" >&2; return 66 ;;
    esac
    case "$path" in
      *[!A-Za-z0-9_./-]*)
        echo "trusted deployment path contains expansion/shell/ambiguous characters" >&2
        return 67
        ;;
    esac
    case "$path" in
      */../*|*/..) echo "trusted deployment path traverses a parent" >&2; return 67 ;;
    esac
    if [ ! -f "$path" ] || [ -L "$path" ] || [ ! -s "$path" ]; then
      echo "missing/empty/non-regular/symlinked trusted deployment path" >&2
      return 68
    fi
    if ! resolved=$(realpath -e -- "$path"); then
      echo "trusted deployment path cannot be resolved" >&2
      return 68
    fi
    if [ "$path" != "$resolved" ]; then
      echo "trusted deployment path has unresolved or aliased components" >&2
      return 68
    fi
  done

  options+=(
    -F /dev/null
    -o "GlobalKnownHostsFile=/dev/null"
    -o "UserKnownHostsFile=$known_hosts"
    -o "StrictHostKeyChecking=yes"
    -o "CheckHostIP=yes"
    -o "CanonicalizeHostname=no"
    -o "ControlMaster=no"
    -o "ControlPath=none"
    -o "ControlPersist=no"
    -o "ProxyJump=none"
    -o "BatchMode=yes"
    -o "ConnectTimeout=10"
    -o "ConnectionAttempts=1"
    -o "IdentitiesOnly=yes"
    -o "IdentityFile=$identity_file"
    -o "IdentityAgent=none"
    -o "ClearAllForwardings=yes"
    -o "PermitLocalCommand=no"
    -o "RequestTTY=no"
    -o "HostbasedAuthentication=no"
    -o "PreferredAuthentications=publickey"
    -o "PasswordAuthentication=no"
    -o "KbdInteractiveAuthentication=no"
    -o "NumberOfPasswordPrompts=0"
  )

  # Preserve a real Bash array with intact strings for direct calls.
  PQC_SSH_ARGS=("${options[@]}")
  if [ -n "$jump" ]; then
    # The jump is a separate ssh process, not covered by outer ProxyJump
    # options. Give it the same complete configuration explicitly. Only Nix's
    # NIX_SSHOPTS parser receives the whitespace-escaped serialization.
    forward=(ssh "${options[@]}" -W %h:%p -o "ProxyCommand=none" "root@$jump")
    proxy="${forward[*]}"
    PQC_SSH_ARGS+=(-o "ProxyCommand=${proxy}")
    options+=(-o "ProxyCommand=${proxy// /\\ }")
  fi

  # Direct calls use PQC_SSH_ARGS. PQC_NIX_SSHOPTS is scoped only to nix copy
  # and leaves ambient Nix evaluation/build state unchanged when inactive.
  PQC_NIX_SSHOPTS="${options[*]}"
  echo "canary SSH trust: independently pinned outbound and jump hop configs for demo01"
}
