# Geneanet export

Récupérer un arbre Geneanet que l'on peut consulter mais pas exporter, puis en tirer une base de données, un arbre interactif et des statistiques.

| Étape | Dossier | Ce que vous obtenez |
|---|---|---|
| 1. Exporter toutes les pages de l'arbre | [`export/`](export/README.md) | des fichiers `PROPRIETAIRE_liste_p001-020.html`… avec toutes les personnes |
| 2. Compiler les statistiques | [`statistiques/`](statistiques/README.md) | `arbre.ged` (GEDCOM), `genealogie.db` (SQLite), `arbre.html` (arbre + statistiques + index) et un rapport `statistiques.md` avec des CSV |

## En bref
1. Sur Geneanet, ouvrez la page 1 de **Liste de toutes les personnes** de l'arbre, puis F12 → Console. Collez [`export/recuperer_pages.js`](export/recuperer_pages.js) et appuyez sur Entrée.
2. Mettez les fichiers téléchargés dans un dossier `pages/`, puis :
```bash
python statistiques/geneanet_liste.py pages --sortie resultat
```
```bash
python statistiques/statistiques_nom.py resultat/genealogie.db --nom MARTIN
```
3. Ouvrez `resultat/arbre.html` dans votre navigateur et `resultat/statistiques_martin.md` dans un éditeur de texte.

Il faut seulement un navigateur et **Python 3.10 ou plus récent**, sans module à installer.

Pour essayer sans Geneanet, le dossier [`exemple/`](exemple) contient une page de liste fictive :
```bash
python statistiques/geneanet_liste.py exemple --sortie essai --racine "Lucie MARTIN"
```

## Bon usage
- Ces outils ne récupèrent que ce que **votre compte peut déjà voir** sur Geneanet. Les personnes masquées par le propriétaire, souvent les vivants, restent absentes.
- Le script fait une pause de 1,5 à 3 s entre deux pages pour ne pas surcharger le site. Gardez un usage personnel et raisonnable.
- L'arbre appartient à son auteur : demandez-lui son accord avant de diffuser les données.
- Les fichiers produits contiennent des données personnelles, parfois sur des personnes vivantes. Ne les publiez pas sur un site public : le RGPD exige l'accord de ces personnes.
