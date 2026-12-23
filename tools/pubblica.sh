#!/bin/bash
# Pubblica dist su gh-pages lasciando intatti i file che servono a chi ha ancora aperta la versione prima.
# uso: tools/pubblica.sh <worktree di gh-pages> "messaggio"
set -e
W="$1"; ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$W/models" ] && [ -f "$W/index.html" ] || { echo "non è il worktree di gh-pages: $W"; exit 1; }
rm -rf "$ROOT/dist/_mh"  # materiale di lavoro dei personaggi: non va mai online
cp -r "$ROOT/dist/." "$W/"
touch "$W/.nojekyll"
git -C "$W" add -A .
git -C "$W" commit -q -m "$2"
git -C "$W" push -q origin HEAD:gh-pages
git -C "$W" log -1 --format='pubblicato %h'
ls "$W/human" | grep '^mh'
