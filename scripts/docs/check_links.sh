#!/usr/bin/env bash
# Offline link and fragment check of the built site (run `mkdocs build --strict` first).
# The site is mounted under its published base path so root-relative links resolve as they do in production.
set -euo pipefail
base="${1:-encrypted-fuzzy-search}"
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
ln -s "$(pwd)/site" "$root/$base"
lychee --offline --no-progress --include-fragments --root-dir "$root" "$root/$base/**/*.html"
