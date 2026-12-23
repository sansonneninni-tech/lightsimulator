# Istruzioni per Codex: solo i personaggi

Light Simulator è una web app per direttori della fotografia (React, three.js, three-gpu-pathtracer). Qui lavori **soltanto sui modelli umani**: volti, pelle, capelli, barba, vestiti, scarpe, proporzioni, trasformazioni, articolazioni. Il resto dell'app lo cura qualcun altro.

Rispondi in italiano, con frasi semplici: chi legge non è un programmatore. Non chiedere scelte tecniche, prendi tu la migliore.

## Obiettivo

Personaggi quasi fotorealistici, livello PlayStation 5, sia donna sia uomo, con trasformazioni libere e grande varietà (etnia, età, peso, capelli, abiti). Confronta ogni capo e ogni taglio con una foto vera di quel capo o di quel taglio: contano forma e caduta prima della texture.

Difetti noti da cui partire, se non ti viene chiesto altro:
- segni scuri sull'orlo di giacca e felpa, visibili da vicino;
- fessura sottile al colletto.

## Ramo

- Parti da `claude/project-thread-usgqiw`. **Non da `main`**, che è molto vecchio.
- Lavora su un ramo tuo e apri una pull request verso `claude/project-thread-usgqiw`.
- Non pubblicare: niente push su `gh-pages`, niente `tools/pubblica.sh`, niente push forzati. Ignora la sezione "Pubblicazione" del README.

## File

Puoi modificare:
- `src/engine/metahuman.ts` (volto, capelli, pelle, montaggio della persona), `src/engine/garments.ts` (vestiti e tessuti), `src/engine/figure.ts` e `src/engine/mannequin.ts` (scheletro, pose, limiti delle articolazioni), `src/engine/human.ts` (tipo `Look` e personaggi MakeHuman della qualità leggera)
- `src/ui/Creator.tsx`, solo per aggiungere o togliere voci (un taglio, un capo): l'aspetto dell'interfaccia resta com'è
- `public/human/` e `tools/metahuman/`

Non toccare tutto il resto: `Engine.ts`, stanza, luci, arredi, camera, interfaccia, `package.json`, `vite.config.ts`. Se un difetto dei personaggi nasce lì, spiegalo nella pull request invece di correggerlo.

## Regole che non cambiano

- I progetti già salvati devono aprirsi: non rinominare e non togliere gli id di capi, tagli e campi di `Look`. Un id vecchio si collega al nuovo, come fa `OLD_HAIR`.
- I personaggi tengono almeno l'intimo salvo la scelta esplicita «Nudo stilizzato» per adulti. In questa modalità usa solo una finitura da scultura opaca, con anatomia esterna in rilievo e senza texture cutanee.
- Seduto e steso non creano da soli sedie o letti.
- La qualità (Light o Realistic) la sceglie chi usa l'app, anche su telefono. Mai abbassarla in automatico.
- Niente modelli, texture o codice presi da videogiochi. Per materiale nuovo servono licenze che ammettano l'uso commerciale, da scrivere in `public/human/LICENSE.txt`.
- Niente acquisti e nessun servizio a pagamento.
- Volti, mani, capelli corti, ciglia e occhi derivano da MetaHuman (Epic Games). Non usarli per addestrare o valutare modelli di IA, non farne raccolte di dati, non caricarli su altri servizi. Gli originali non sono nel repository, che è pubblico, e non vanno aggiunti.

## Preparazione

Node 22 e Python 3.11 o più recente.

```bash
npm ci
npm install --no-save playwright && npx playwright install --with-deps chromium
pip install numpy scipy numba pillow
bash tools/metahuman/prepara.sh
```

`prepara.sh` mette in `/tmp/work` i corpi, le teste e i capi di partenza. I generatori si modificano in `tools/metahuman`, mai in `/tmp/work`.

## Rifare vestiti e capelli

```bash
bash tools/metahuman/fai.sh donna felpa gonna medi
bash tools/metahuman/fai.sh uomo pantaloni blazer ricci
```

Il comando cuce il capo, lo fa cadere sul corpo e copia il risultato in `public/human/mh`. Circa 30 secondi a capo.

| Cosa | File |
| --- | --- |
| Pantaloni: cartamodello, tessuto | `jeans.py`, `denim.py` |
| Busto (magliette, camicie, felpa, giacca, blazer): cartamodello, tessuto e colletti | `sopra.py`, `tela.py` |
| Gonne | `gonna.py` |
| Cucitura e caduta della stoffa | `cade.py` |
| Rifinitura: orli, colletti, pesi delle ossa, pelle nascosta | `vesti.py`, `finish` in `garments.py` |
| Capelli lunghi | `chioma.py` |
| Raccolti, corti, ricci, afro, barba | `corte.py` |
| Tinta della cute sotto i capelli | `maschera.py` |

Da qui non si rigenerano, perché servono gli originali che non stanno nel repository: corpo e testa (`donna.glb`, `uomo.glb`), `donna.viso` e `uomo.viso`, pelli, ciglia, sopracciglia, i tagli `casual`, `ciuffo2` e `pixie`, scarpe, cappello, leggings, ciclisti e slip. Si possono però correggere nel codice dell'app o modificando il file esistente. Gli altri script della cartella sono di quella catena: lasciali stare.

## Provare

```bash
npm run dev &
node tools/metahuman/prove/foto.cjs foglio.png '[{"f":"donna","top":"felpa","bottom":"gonna","hair":"medi"}]'
node tools/metahuman/prove/foto.cjs testa.png '[{"f":"uomo","k":"scura","top":"camicia","hair":"ricci"}]' testa
node tools/metahuman/prove/pose.cjs posa '{"figure":"donna","skin":"media","top":"camicia","bottom":"jeans","hair":"lunghi"}'
```

Prima di dire che è fatto:
1. **Apri e guarda le immagini**: figura intera davanti, tre quarti, profilo e dietro, poi braccia alzate, conserte e seduta. Un comando senza errori non basta.
2. Prova donna e uomo, e i capi vicini a quello cambiato (sotto una giacca, sopra i pantaloni).
3. Lancia `npm run build`: deve finire senza errori.
4. Nella pull request metti cosa è cambiato, le immagini se riesci, e i difetti rimasti. Se qualcosa non l'hai visto, dillo.

Non salvare nel repository le immagini di prova.

## Trappole già incontrate

- Path tracer: gli attributi a numeri interi rendono la persona invisibile (vedi `dequantize`); una normale nulla dà un riquadro nero; i triangoli dei capelli devono guardare dalla parte della normale o vengono neri.
- Durante la cucitura il corpo non deve spostarsi di lato, altrimenti i colletti vengono storti.
- Pelle che spunta o buchi: la maschera è in `finish` (`garments.py`), non si risolve gonfiando il capo.
- Vicino al collo le ossa si prendono dal viso (`neckRig`); i capelli lunghi sotto il mento seguono il busto (`hang`).
- `vite build` rinomina `public/human/mh` in `mh-<hash>`: nel codice non scrivere quel nome a mano.
