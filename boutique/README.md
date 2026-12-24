# Boutique ADN.Bazaar (prototype)

Une page (`index.html`) pour toutes les pièces. Une pièce = une entrée dans `pieces.json` + ses photos. Aucun code à toucher.

1. `python3 outils/preparer.py ADN123 face.jpg dos.jpg etiquette.jpg --detail x,y,l,h` : détoure, enlève cintre et fond, allège, retire les données GPS.
   Puis `python3 outils/vues.py ADN123 --detail Logo:x,y,l,h` : face, trois quarts, rotation, à plat, pliée, gros plans, à partir de la même photo. `--pli` évite de couper un motif. Sur cintre : `preparer.py --col-avant ... --col-arriere ...` rend au col ses vrais contours et efface la barre. Toujours regarder le résultat avant de publier.
2. Ajouter l'entrée dans `pieces.json` (mêmes informations que l'onglet Stock de « Suivi ADN.BAZAAR »).
3. `statut` : `Brouillon` (montre ce qui manque), `En boutique` (cache les lignes vides), `Vendue`.

Règles : ne rien inventer (une info absente reste vide), corriger la lumière mais jamais un défaut, ne jamais fabriquer un dos ou une étiquette, signaler les défauts vus sur la photo dans `note`.

Suite prévue : lire l'onglet Stock à la place de `pieces.json`.
