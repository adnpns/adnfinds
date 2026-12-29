# Boutique ADN.Bazaar (prototype)

Une page (`index.html`) pour toutes les pièces. Une pièce = une entrée dans `pieces.json` + ses photos. Aucun code à toucher.

1. Détourer la vraie photo : `python3 outils/preparer.py ADN123 photo.jpg` (cintre : `--col-avant`, `--col-arriere`).
2. Mises en scène : `outils/generateur/klein.py travaux.json` (FLUX.2 klein 4B, licence Apache, en local, gratuit, environ 3 min par image sur 4 coeurs AMX ; poids dans un dossier `hf/` à côté du script, hors dépôt).
3. `imprime.py` remet le vrai imprimé sur l'image générée, `couleur.py` recale la teinte d'une pièce unie.
4. Trier à l'oeil : jeter toute image qui invente un motif, une manche, un ourlet.
5. Ajouter la pièce dans `pieces.json`. `fond` et `lettres` donnent les couleurs de la page.

Règles : ne rien inventer (info absente = vide), toujours publier la photo d'origine, toujours signaler les mises en scène IA, jamais de dos généré.

Suite prévue : lire l'onglet Stock à la place de `pieces.json`.
