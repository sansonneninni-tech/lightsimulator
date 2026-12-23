#!/bin/bash
# Prepara la bottega dei personaggi in /tmp/work: generatori, corpi, teste e capi già cuciti. uso: bash tools/metahuman/prepara.sh
# Attenzione: rimette tutto com'è nel repository. Chi cambia un generatore lo cambia in tools/metahuman, mai in /tmp/work.
set -e
Q="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$Q/../.." && pwd)"; W=/tmp/work
mkdir -p $W/out $W/sarto
tar xzf "$Q/dati.tgz" -C $W
cp "$Q"/*.py "$Q/pose.json" $W/
ln -sfn "$R/public/human/mh" $W/mh
cp "$R"/public/human/mh/*.capo $W/out/
echo "pronto: $W"
