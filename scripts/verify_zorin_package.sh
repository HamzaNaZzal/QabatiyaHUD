#!/bin/sh
set -eu

[ "$#" -eq 1 ] || { echo 'Expected a single .deb file.' >&2; exit 2; }
case "$1" in /*) package=$1 ;; *) package="$PWD/$1" ;; esac
workspace=$(mktemp -d)
trap 'rm -rf -- "$workspace"' EXIT HUP INT TERM
root="$workspace/root"
database="$root/var/lib/dpkg"
mkdir -p "$database" "$workspace/user"
: > "$database/status"
query() { dpkg-query --admindir "$database" "$@"; }
isolated_dpkg() {
    dpkg --root "$root" --admindir "$database" --force-not-root --force-depends --no-triggers "$@"         > "$workspace/dpkg.log" 2>&1
}

isolated_dpkg --install "$package" || {
    echo 'Installation in the disposable root failed.' >&2
    exit 1
}
test "$(query -W -f '${db:Status-Status}' qabatiya-hud)" = installed
test -x "$root/usr/bin/qabatiya-hud"
export XDG_CONFIG_HOME="$workspace/user/config" XDG_STATE_HOME="$workspace/user/state"
export XDG_CACHE_HOME="$workspace/user/cache"
(
    cd "$root/usr/share/qabatiya-hud"
    /usr/bin/python3 -EB -m linux.qabatiya_hud --snapshot | /usr/bin/python3 -c       'import json, sys; data=json.load(sys.stdin); assert len(data["prayers"]) == 6 and len(data["forecast"]) == 5'
)
mkdir -p "$XDG_CONFIG_HOME/qabatiya-hud"
printf '%s\n' '{}' > "$XDG_CONFIG_HOME/qabatiya-hud/settings.json"
isolated_dpkg --purge qabatiya-hud || {
    echo 'Removal from the disposable root failed.' >&2
    exit 1
}
test ! -e "$root/usr/bin/qabatiya-hud"
test -f "$XDG_CONFIG_HOME/qabatiya-hud/settings.json"
printf '%s\n' 'Verified installation, offline snapshot, removal and preservation of per-user settings.'
