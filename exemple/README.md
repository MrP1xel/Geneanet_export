Page de liste **fictive** (15 personnes de la famille MARTIN), au même format que les fichiers produits par `export/recuperer_pages.js`. Elle sert à tester les scripts :
```bash
python base/creer_base.py exemple --sortie essai
```
```bash
python statistiques/build_html.py essai/genealogie.db essai/arbre.html
```
```bash
python statistiques/statistiques_nom.py essai/genealogie.db --nom MARTIN
```
