#!/bin/bash
# Rifà un capo o un'acconciatura e lo mette nell'app. uso: bash tools/metahuman/fai.sh <donna|uomo> <nome> [nome...]
#   sotto:   jeans pantaloni cargo bermuda pantaloncini
#   gonne:   minigonna gonna gonna-lunga (solo donna)
#   sopra:   maglietta aderente canotta sport felpa camicia camicia-corta giacca blazer (blazer si cuce sopra la camicia)
#   capelli: caschetto medi lunghi mossi frangia | cortissimi indietro coda chignon ricci afro barba barba_lunga
set -e
Q="$(cd "$(dirname "$0")" && pwd)"; W=/tmp/work; s=$1; shift
[ -f $W/ossa.pkl ] || bash "$Q/prepara.sh"
cp "$Q"/*.py $W/; cd $W
p() { python3 "$@"; }
capo() { p vesti.py $s $1; cp out/$s-$1.capo mh/; for f in out/capo-$s-$1-c.webp out/capo-$s-$1-col.webp out/capo-$s-$1-n.webp; do [ -f $f ] && cp $f mh/; done; true; }
for c in "$@"; do case $c in
  jeans|pantaloni|cargo|bermuda|pantaloncini) p jeans.py $s $c; p cade.py $s $c; p denim.py $s $c; capo $c;;
  minigonna|gonna|gonna-lunga) p gonna.py $s $c; p cade.py $s $c; p gonna.py $s $c stoffa; capo $c;;
  maglietta|aderente|canotta|sport|felpa|camicia|camicia-corta|giacca) p sopra.py $s $c; p cade.py $s $c jeans; p tela.py $s $c; capo $c;;
  blazer) p sopra.py $s $c; p cade.py $s $c camicia; p tela.py $s $c; capo $c;;
  caschetto|medi|lunghi|mossi|frangia) p chioma.py $s $c; cp out/$s-$c.carte mh/;;
  cortissimi|indietro|coda|chignon|ricci|afro|barba|barba_lunga) p corte.py $s $c; cp out/$s-$c.carte mh/;;
  *) echo "non so rifare: $c"; exit 1;;
esac; done
