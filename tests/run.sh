#!/usr/bin/env bash
# The tests that don't need Nextcloud. Needs nginx, and Playwright's Chromium. tests/nextcloud.sh has the rest.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for test in tests/box.py tests/browser.py; do
    echo "== $test"
    python3 "$test"
done
