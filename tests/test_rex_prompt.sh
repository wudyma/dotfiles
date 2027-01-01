#!/bin/sh
# Run with sh tests/test_rex_prompt.sh. No running Rex server is needed.
set -e
command -v jq >/dev/null || { echo 'jq is required' >&2; exit 1; }
probe=$(dirname "$0")/../home/dot_config/starship/rex-remote.sh
REX_BLOCK=block:test
PULSE_REX_REMOTE=

rex() {
    [ "$*" = "--autostart=false --timeout 300ms client ls -s block:test --json" ] || return 2
    printf '%s\n' "$reply"
    return "$status_code"
}

check() {
    name=$1 expected=$2 platform=$3 reply=$4 status_code=${5:-0}
    set -- "$platform"
    if ( . "$probe" ); then actual=remote; else actual=local; fi
    if [ "$actual" != "$expected" ]; then
        echo "$name: expected $expected, got $actual" >&2
        exit 1
    fi
}

local_app='{"info":{"kind":"app"},"principal":{"transport":"unix"}}'
remote_app='{"info":{"kind":"app"},"principal":{"transport":"tailscale"}}'
for os in Darwin darwin24.0 Linux linux-gnu; do
    check native local "$os" "{\"clients\":[$local_app]}"
    check tailscale remote "$os" "{\"clients\":[$remote_app]}"
    check shared local "$os" "{\"clients\":[$remote_app,$local_app]}"
done
check paired remote Darwin '{"clients":[{"info":{"kind":"app"},"principal":{"transport":"pairing"}}]}'
check forwarded remote Linux '{"clients":[{"info":{"kind":"app","platform":"macos"},"principal":{"transport":"unix"}}]}'
check loopback local Darwin '{"clients":[{"info":{"kind":"app"},"principal":{"transport":"tcp","remote_addr":"[::1]:1000"}}]}'
check tcp remote Linux '{"clients":[{"info":{"kind":"app"},"principal":{"transport":"tcp","remote_addr":"192.0.2.1:1000"}}]}'
check disconnected local Darwin '{"clients":[{"info":{"kind":"app"},"connection_state":"lost","principal":{"transport":"pairing"}}]}'
check cli local Linux '{"clients":[{"info":{"kind":"cli"},"principal":{"transport":"tailscale"}}]}'
check empty local Linux '{"clients":[]}'
check invalid local Darwin 'not-json'
check failed local Linux "{\"clients\":[$remote_app]}" 1
PULSE_REX_REMOTE=0
check force-local local Linux "{\"clients\":[$remote_app]}"
REX_BLOCK=
PULSE_REX_REMOTE=1
check force-remote remote Darwin ''
echo 'Rex prompt checks passed.'
