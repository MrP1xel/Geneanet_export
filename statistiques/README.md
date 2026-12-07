# 3. Compiler les statistiques

Les scripts de ce dossier partent de la base `genealogie.db` créée à [l'étape 2](../base/README.md). Il faut **Python 3.10 ou plus récent**, sans module à installer.

| Script | Entrée | Sortie |
|---|---|---|
| `build_html.py` | `genealogie.db` | `arbre.html` : arbre, statistiques, index (utilise `template.html`, à garder à côté) |
| `statistiques_nom.py` | `genealogie.db` | `statistiques.md` (rapport), `personnes.csv`, `unions.csv` |

## a. Page interactive : `build_html.py`

```bash
python statistiques/build_html.py resultat/genealogie.db resultat/arbre.html --titre "Famille Martin"
```
- `--racine @I12@` : la personne au centre de l'arbre ; par défaut, le plus petit numéro Sosa présent, sinon la première personne. L'identifiant se trouve dans la colonne `id` de la table `individuals`.
- `--titre` : le titre de la page.

La page `arbre.html` est autonome : elle s'ouvre dans un navigateur, même hors ligne. Elle a trois onglets :
- **Arbre** : vue en sablier. Cliquez sur une personne pour la mettre au centre ; glissez pour déplacer, molette pour zoomer.
- **Statistiques** :
  - vue d'ensemble et complétude par génération ;
  - chronologie et saisonnalité ;
  - longévité et mortalité infantile ;
  - âge au mariage et enfants par union ;
  - noms, prénoms, lieux et professions.

  Chaque graphique a une vue « Tableau ».
- **Index** : toutes les personnes, avec un filtre et un tri.

Raccourci : `python base/geneanet_liste.py pages --sortie resultat --racine "Jean MARTIN"` fait l'étape 2 et cette page en une seule commande.

## b. Rapport de statistiques : `statistiques_nom.py`

Pour tout l'arbre :
```bash
python statistiques/statistiques_nom.py resultat/genealogie.db
```
Pour les porteurs d'un nom de famille :
```bash
python statistiques/statistiques_nom.py resultat/genealogie.db --nom MARTIN
```
`--sortie DOSSIER` choisit où écrire ; par défaut, c'est à côté de la base.

Le rapport `statistiques[_martin].md` contient :
- **En chiffres :**
  - personnes, hommes et femmes ;
  - part des personnes datées et période couverte ;
  - unions et ancêtres directs ;
  - avec `--nom`, le nombre de branches et de générations.
- **Naissances par quart de siècle.**
- **Longévité :**
  - âge moyen et âge médian au décès, décès avant 5 ans ;
  - les doyens ;
  - l'âge au décès par siècle de naissance.
- **Unions et enfants :**
  - enfants par union et âge au mariage ;
  - les familles les plus nombreuses ;
  - avec `--nom`, les noms des conjoints.
- **Prénoms** les plus donnés aux garçons et aux filles, et, pour tout l'arbre, les noms les plus fréquents.
- **Branches** (avec `--nom`) : chaque porteur du nom dont les parents ne le portent pas ouvre une branche, avec son nombre de personnes et de générations.

Les CSV (séparateur `;`, encodage UTF-8 lisible par Excel) donnent une ligne par personne et une ligne par union, à filtrer dans un tableur.

## Limites
- La liste ne donne que les **années** : les graphiques de lieux et de professions restent vides sans les fiches individuelles ou un GEDCOM complet.
- Les personnes vivantes apparaissent souvent sans dates : les moyennes ne portent que sur les personnes datées.
