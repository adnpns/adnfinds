#!/bin/bash
# Détoure des photos en local (rien n'est envoyé) : detourer.sh photo.jpg sortie.png [photo2 sortie2 ...]
# Premier lancement : installe @imgly/background-removal-node (environ 130 Mo, npm) dans ~/.cache/detourage.
set -e
D="$HOME/.cache/detourage"; mkdir -p "$D"
A=(); for f in "$@"; do A+=("$(realpath -m "$f")"); done
cd "$D"
[ -d node_modules/@imgly/background-removal-node ] || { [ -f package.json ] || npm init -y >/dev/null; npm i --silent @imgly/background-removal-node; }
cat > d.mjs <<'J'
import { removeBackground } from '@imgly/background-removal-node'; import fs from 'fs'; import { pathToFileURL } from 'url';
const a = process.argv.slice(2);
for (let i = 0; i < a.length; i += 2) {
  const b = await removeBackground(pathToFileURL(a[i]).href, { model: 'medium', output: { format: 'image/png' } });
  fs.writeFileSync(a[i + 1], Buffer.from(await b.arrayBuffer())); console.log(a[i + 1]);
}
J
node d.mjs "${A[@]}"
