#!/usr/bin/env bash
# Puts the Downloads pages on an Internet-in-a-Box (IIAB), at /downloads. Safe to run again. See README.md.
#
#   sudo ./install.sh            install or update it
#   sudo ./install.sh --remove   take it away. The shared files stay
#
# Test mode: OFFLINE_DOWNLOADS_ROOT=/some/folder ./install.sh writes everything under that folder, and reloads nothing.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="${OFFLINE_DOWNLOADS_ROOT:-}"
root="${root%/}"
program=/usr/local/lib/offline-downloads
command=/usr/local/bin/offline-downloads
pages=/library/www/offline-downloads
settings=/etc/offline-downloads/settings.conf
nginx=/etc/nginx/conf.d/offline-downloads.conf
unit=/etc/systemd/system/offline-downloads
remove=no
changed=0

case ${1:-} in
    "") ;;
    --remove) remove=yes ;;
    *) sed -n '2,8s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
if [[ -z $root && $EUID -ne 0 ]]; then
    echo "Please run: sudo $0 $*" >&2
    exit 1
fi
if [[ ! -f $root/etc/iiab/install-flags/iiab-complete ]]; then
    echo "IIAB isn't installed here, or its installer hasn't finished. Install IIAB first." >&2
    exit 1
fi

say() {
    echo "  $1"
    changed=1
}

# put FROM TO MODE: copy a file, only if it's missing or different.
put() {
    if cmp -s "$1" "$root$2" && [[ $(stat -c %a "$root$2") == "$3" ]]; then return; fi
    install -D -m "$3" "$1" "$root$2"
    say "wrote $2"
}

# take PATH: remove a file or folder of ours, if it's there.
take() {
    if [[ -e $root$1 ]]; then
        rm -rf "${root:?}$1"
        say "removed $1"
    fi
}

# The web server only gets a file that it accepts: if it refuses the new one, the old one comes back.
nginx_apply() {
    if [[ -n $root ]]; then return; fi
    if ! nginx -t -q; then
        if [[ -f $kept/nginx ]]; then cp "$kept/nginx" "$nginx"; else rm -f "$nginx"; fi
        echo "The web server doesn't accept our settings, so its files are back as they were." >&2
        exit 1
    fi
    if systemctl is-active -q nginx; then systemctl reload nginx; fi
}

if [[ $remove == no ]]; then
    echo "Offline downloads $(cat "$here/VERSION")${root:+ (test mode, in $root)}"
else
    echo "Taking Offline downloads away:"
fi

kept="$(mktemp -d)"
trap 'rm -rf "$kept"' EXIT
if [[ -f $root$nginx ]]; then cp "$root$nginx" "$kept/nginx"; fi

if [[ $remove == yes ]]; then
    take "$nginx"
    nginx_apply
    if [[ -z $root && -f $unit.timer ]]; then systemctl disable -q --now offline-downloads.timer; fi
    take "$unit.timer"
    take "$unit.service"
    if [[ -z $root && $changed -eq 1 ]]; then systemctl daemon-reload; fi
    # The public link goes too. The files and who can change them stay in Nextcloud.
    if [[ -f $root/var/lib/offline-downloads/nextcloud-on && -f $root$program/main.py ]]; then
        sed -i 's/^SHARED_FILES=.*/SHARED_FILES=no/' "$root$settings"
        OFFLINE_DOWNLOADS_ROOT="$root" python3 "$root$program/main.py" page
    fi
    take "$command"
    take "$program"
    take "$pages"
    take /var/lib/offline-downloads
    take /etc/offline-downloads
    if [[ $changed -eq 0 ]]; then echo "  it isn't here"; fi
    exit 0
fi

put "$here/box/main.py" "$program/main.py" 644
put "$here/box/nextcloud-folder.php" "$program/nextcloud-folder.php" 644
put "$here/VERSION" "$program/VERSION" 644
put "$here/box/offline-downloads.sh" "$command" 755
for file in "$here"/box/page/*; do
    put "$file" "$pages/assets/${file##*/}" 644
done
# The admin's file, so it's only written once.
if [[ ! -e $root$settings ]]; then put "$here/box/settings.conf" "$settings" 644; fi
if [[ ! -d $root/library/shared-files ]]; then
    install -d -m 755 "$root/library/shared-files"
    say "made /library/shared-files"
fi

OFFLINE_DOWNLOADS_ROOT="$root" python3 "$root$program/main.py" page
put "$here/box/nginx.conf" "$nginx" 644
if ! cmp -s "$kept/nginx" "$root$nginx"; then nginx_apply; fi

# The pages only show what's on the box, so a timer makes them again when that changes.
put "$here/box/offline-downloads.service" "$unit.service" 644
put "$here/box/offline-downloads.timer" "$unit.timer" 644
if [[ -z $root ]]; then
    if [[ $changed -eq 1 ]]; then systemctl daemon-reload; fi
    if ! systemctl is-active -q offline-downloads.timer; then systemctl enable -q --now offline-downloads.timer; fi
fi
if [[ $changed -eq 0 ]]; then echo "  up to date"; fi
