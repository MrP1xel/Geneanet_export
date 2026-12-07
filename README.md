# Geneanet export

Récupérer **n'importe quel arbre Geneanet** que l'on peut consulter mais pas exporter, le mettre en base SQLite, puis en tirer un arbre interactif et des statistiques.

| Étape | Dossier | Ce que vous obtenez |
|---|---|---|
| 1. Exporter l'arbre | [`export/`](export/README.md) | `NOM_DE_L_ARBRE_liste_p001-020.html`… (toutes les personnes) et, en option, `NOM_DE_L_ARBRE_fiches_00001-00500.html`… (la fiche de chaque personne) |
| 2. Mettre en base SQLite | [`base/`](base/README.md) | `genealogie.db` (SQLite) et `arbre.ged` (GEDCOM) |
| 3. Compiler les statistiques | [`statistiques/`](statistiques/README.md) | `arbre.html` (arbre, statistiques, index) et un rapport `statistiques.md` avec des CSV |

## En bref
1. Sur Geneanet, ouvrez **n'importe quelle page de l'arbre**, puis F12 → Console. Collez [`export/recuperer_pages.js`](export/recuperer_pages.js) et appuyez sur Entrée.
   Pour avoir aussi les lieux, les dates complètes et les professions, collez ensuite [`export/recuperer_toutes_fiches.js`](export/recuperer_toutes_fiches.js). Il récupère la fiche de chaque personne, avec reprise automatique ; ajoutez alors `--fiches fiches` à la commande suivante.
2. Mettez les fichiers téléchargés dans un dossier `pages/`, puis créez la base :
```bash
python base/creer_base.py pages --sortie resultat
```
   Facultatif : numérotez vos ancêtres en Sosa à partir de vous.
```bash
python base/sosa.py resultat/genealogie.db --souche "Jean MARTIN"
```
3. Compilez les statistiques :
```bash
python statistiques/build_html.py resultat/genealogie.db resultat/arbre.html
```
```bash
python statistiques/statistiques_nom.py resultat/genealogie.db --nom MARTIN
```
4. Ouvrez `resultat/arbre.html` dans votre navigateur et `resultat/statistiques_martin.md` dans un éditeur de texte.

Il faut seulement un navigateur et **Python 3.10 ou plus récent**, sans module à installer.

Pour essayer sans Geneanet, le dossier [`exemple/`](exemple) contient une page de liste fictive.

## Bon usage
- Ces outils ne récupèrent que ce que **votre compte peut déjà voir** sur Geneanet. Les personnes masquées par le propriétaire, souvent les vivants, restent absentes.
- Le script fait une pause de 1,5 à 3 s entre deux pages pour ne pas surcharger le site. Gardez un usage personnel et raisonnable.
- L'arbre appartient à son auteur : demandez-lui son accord avant de diffuser les données.
- Les fichiers produits contiennent des données personnelles, parfois sur des personnes vivantes. Ne les publiez pas sur un site public : le RGPD exige l'accord de ces personnes.

Les évolutions sont listées dans le [CHANGELOG](CHANGELOG.md).
