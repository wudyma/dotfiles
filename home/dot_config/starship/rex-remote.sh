#!/bin/sh
# Called once when starting Fish or Zsh in Rex. Success means a remote host.
case "$PULSE_REX_REMOTE" in
    1) exit 0 ;;
    0) exit 1 ;;
esac
[ -n "$REX_BLOCK" ] || exit 1
command -v jq >/dev/null 2>&1 || exit 1
clients=$(rex --autostart=false --timeout 300ms client ls -s "$REX_BLOCK" --json 2>/dev/null) || exit 1
[ -n "$clients" ] || exit 1

case "$1" in
    Darwin|darwin*) platform=macos ;;
    Linux|linux*) platform=linux ;;
    *) platform=unknown ;;
esac

# A CLI probe or disconnected app does not count. Prefer a local viewer
# when multiple apps share the session. A forwarded socket can hide SSH.
printf '%s\n' "$clients" | jq -se --arg platform "$platform" '
    [ .[].clients[]?
      | select(.info.kind == "app" and .connection_state != "lost")
      | .principal.transport as $transport
      | .info.platform as $client
      | if $transport == "tailscale" or $transport == "pairing" then true
        elif $platform != "unknown" and $client != $platform and
             (["macos", "linux", "windows", "ios", "freebsd"] | index($client)) != null then true
        elif $transport == "tcp" then
            (.principal.remote_addr // "" | test("^(127[.]|\\[::1\\]|::1$|localhost:|$)") | not)
        elif $transport == "unix" or $transport == "named_pipe" then false
        else empty end
    ] | length > 0 and all
' >/dev/null 2>&1
