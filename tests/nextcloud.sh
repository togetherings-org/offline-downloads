#!/usr/bin/env bash
# The public folder, in the real Nextcloud: who can read and change it, and the page that lists it. Downloads Nextcloud
# (about 250 MB) to NEXTCLOUD_SOURCE, unless it's there already. Needs PHP with SQLite, as well as what tests/run.sh needs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
version=v35.0.4     # IIAB installs the newest one: change this now and then
source="${NEXTCLOUD_SOURCE:-/tmp/offline-downloads-nextcloud}"
port="${NEXTCLOUD_PORT:-8099}"
cloud="$source/nextcloud"
script="$PWD/box/nextcloud-folder.php"
password="only-for-this-test-$RANDOM$RANDOM"

if [[ ! -d $cloud/3rdparty/sabre ]]; then
    mkdir -p "$source"
    git -c advice.detachedHead=false clone -q --depth 1 -b "$version" https://github.com/nextcloud/server "$cloud"
    git -C "$cloud" submodule update -q --init --depth 1 3rdparty
fi
data="$(mktemp -d)"
server=""
# shellcheck disable=SC2317,SC2329 # the trap runs it
finish() {
    if [[ -n $server ]]; then kill "$server" 2>/dev/null || true; fi
    rm -rf "$data" "$cloud/config/config.php"
}
trap finish EXIT
rm -f "$cloud/config/config.php"
touch "$cloud/config/CAN_INSTALL"
occ() { (cd "$cloud" && php occ "$@"); }
# As the box runs it: from standard input.
folder() { (cd "$cloud" && php -- "$cloud" "$1" < "$script"); }
occ maintenance:install --database sqlite --admin-user admin --admin-pass "$password" --data-dir "$data"
occ config:system:set trusted_domains 1 --value "127.0.0.1:*" >/dev/null
occ config:system:set overwritewebroot --value /nextcloud >/dev/null

is() {
    if [[ "$1" != "$2" ]]; then echo "wrong: $3 should be $2, not $1" >&2; exit 1; fi
}
# ask EXPECTED WHAT CURL-ARGUMENTS...: the status that Nextcloud answers with.
ask() {
    local want="$1" what="$2"
    shift 2
    is "$(curl -s --noproxy 127.0.0.1 -o /dev/null -w '%{http_code}' "$@")" "$want" "$what"
}

folder on
is "$(folder on)" "" "what a second run says"
export OC_PASS="$password"
occ user:add --password-from-env coach -g shared-files >/dev/null
occ user:add --password-from-env learner >/dev/null
(cd "$source" && exec php -S "127.0.0.1:$port" >/dev/null 2>&1) &
server=$!
sleep 1

web="http://127.0.0.1:$port/nextcloud"
mine="$web/remote.php/dav/files/coach/Shared%20files"
public="$web/public.php/dav/files/shared-files"
ajax=(-H "X-Requested-With: XMLHttpRequest")
printf 'poster' > "$data/file"
ask 201 "a coach making a folder" -u "coach:$password" -X MKCOL "$mine/Posters"
ask 201 "a coach adding a file" -u "coach:$password" -T "$data/file" "$mine/Posters/%C3%89t%C3%A9%20%26%20%231%2050%25.pdf"
for name in "notes%2010.txt" "notes%209.txt" "page.html" ".hidden"; do
    ask 201 "a coach adding $name" -u "coach:$password" -T "$data/file" "$mine/$name"
done
ask 201 "an admin adding a file" -u "admin:$password" -T "$data/file" "$web/remote.php/dav/files/admin/Shared%20files/old.txt"
ask 204 "a coach deleting it" -u "coach:$password" -X DELETE "$mine/old.txt"
ask 404 "the folder in a learner's own files" -u "learner:$password" -X PROPFIND "$web/remote.php/dav/files/learner/Shared%20files"
closed() {
    ask 207 "anyone reading the list" -X PROPFIND "${ajax[@]}" "$public/"
    ask 200 "anyone downloading a file" "$public/page.html"
    ask 403 "anyone adding a file" -T "$data/file" "${ajax[@]}" "$public/new.txt"
    ask 403 "anyone changing a file" -T "$data/file" "${ajax[@]}" "$public/page.html"
    ask 403 "anyone making a folder" -X MKCOL "${ajax[@]}" "$public/new"
    ask 403 "anyone deleting a file" -X DELETE "${ajax[@]}" "$public/page.html"
    ask 200 "Nextcloud's own page for it" -L "$web/index.php/s/shared-files"
}
closed
# Someone opens the link for writing: the next run closes it.
# shellcheck disable=SC2016 # PHP's variables, not ours
(cd "$cloud" && php -r 'require "lib/base.php"; \OC_App::loadApps(); $shares = \OCP\Server::get(\OCP\Share\IManager::class);
    $link = $shares->getShareByToken("shared-files"); $link->setPermissions(15); $shares->updateShare($link);')
is "$(folder on)" "made its public link read-only again" "what the next run says"
closed
is "$(folder off)" "took the folder's public link away" "turning it off"
ask 503 "the list while it's off" -X PROPFIND "${ajax[@]}" "$public/"
is "$(folder off)" "" "turning it off again"
ask 200 "a coach's file while it's off" -u "coach:$password" "$mine/page.html"
is "$(folder on)" "made its public link" "turning it on again"
closed
echo "- who can read and change the folder"
NEXTCLOUD="$cloud" NEXTCLOUD_PORT="$port" NEXTCLOUD_PASSWORD="$password" python3 tests/browser.py
