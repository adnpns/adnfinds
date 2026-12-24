# Boutique ADN.Bazaar (prototype)

Une page (`index.html`) pour toutes les pièces. Une pièce = une entrée dans `pieces.json` + ses photos. Aucun code à toucher.

1. `python3 outils/preparer.py ADN123 face.jpg dos.jpg etiquette.jpg --detail x,y,l,h` : détoure, enlève cintre et fond, allège, retire les données GPS.
2. Ajouter l'entrée dans `pieces.json` (mêmes informations que l'onglet Stock de « Suivi ADN.BAZAAR »).
3. `statut` : `Brouillon` (montre ce qui manque), `En boutique` (cache les lignes vides), `Vendue`.

Règles : ne rien inventer (une info absente reste vide), ne pas retoucher les couleurs, signaler les défauts vus sur la photo dans `note`.

Suite prévue : lire l'onglet Stock à la place de `pieces.json`.
