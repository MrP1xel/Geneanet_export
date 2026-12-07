# 2. Compiler les statistiques

Deux scripts Python : il faut **Python 3.10 ou plus récent**, sans module à installer.

| Script | Entrée | Sortie |
|---|---|---|
| `geneanet_liste.py` | les pages exportées à l'étape 1 | `arbre.ged`, `genealogie.db`, `arbre.html` (arbre, statistiques, index) |
| `statistiques_nom.py` | `genealogie.db` | `statistiques.md` (rapport), `personnes.csv`, `unions.csv` |

`gedcom_to_sqlite.py`, `build_html.py`, `template.html` et `geneanet_fiches.py` sont utilisés par `geneanet_liste.py` : gardez-les dans le même dossier.

## a. Reconstruire l'arbre : `geneanet_liste.py`

```bash
python statistiques/geneanet_liste.py pages --sortie resultat --racine "Jean MARTIN"
```
- `pages` : le dossier des fichiers exportés. On peut aussi donner des fichiers `.html` un par un, ou un `.zip`.
- `--sortie` : le dossier de résultat (par défaut `export_liste`).
- `--racine "Prénom NOM"` : la personne au centre de l'arbre ; par défaut, le Sosa 1, ou à défaut le plus petit numéro Sosa présent.
- `--titre "Famille Martin"` : le titre de la page.
- `--fiches fiches` : ajoute les fiches individuelles, si vous les avez récupérées (voir [l'étape 1](../export/README.md#aller-plus-loin--les-fiches-individuelles-facultatif)).

Chaque ligne de la liste nomme les parents et les conjoints **par leur nom**. Le script retrouve qui est qui, en départageant les homonymes par les conjoints et les dates. Il affiche ensuite le nombre de filiations qu'il n'a pas pu résoudre.

### Résultat
| Fichier | Contenu |
|---|---|
| `arbre.html` | une page autonome, à ouvrir dans un navigateur, même hors ligne |
| `genealogie.db` | la base SQLite (tables ci-dessous) |
| `arbre.ged` | un GEDCOM à importer dans Geneanet, Hérédis, Gramps, Ancestris… |

La page `arbre.html` a trois onglets :
- **Arbre** : vue en sablier. Cliquez sur une personne pour la mettre au centre ; glissez pour déplacer, molette pour zoomer.
- **Statistiques** :
  - vue d'ensemble et complétude par génération ;
  - chronologie et saisonnalité ;
  - longévité et mortalité infantile ;
  - âge au mariage et enfants par union ;
  - noms, prénoms, lieux et professions.
  
  Chaque graphique a une vue « Tableau ».
- **Index** : toutes les personnes, avec un filtre et un tri.

### Contenu de la base SQLite
| Table / vue | Contenu |
|---|---|
| `individuals` | prénoms, nom, sexe, profession, numéro Sosa |
| `families`, `children` | couples et enfants |
| `events` | naissances, mariages, décès… (date brute, année, mois, jour) |
| `places`, `notes`, `sources` | remplies si vous avez ajouté les fiches individuelles |
| `raw_records` | le texte GEDCOM de chaque fiche |
| `v_individuals`, `v_families` | vues prêtes à l'emploi : dates de naissance et de décès, âge au décès, mariage, nombre d'enfants |

Par exemple, les dix personnes qui ont vécu le plus longtemps :
```bash
sqlite3 resultat/genealogie.db "SELECT full_name, birth_year, death_year, age_at_death FROM v_individuals ORDER BY age_at_death DESC LIMIT 10"
```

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
- La liste ne donne que les **années**. Pour les lieux, les dates exactes et les professions, il faut les fiches individuelles.
- Les personnes vivantes apparaissent souvent sans dates : les moyennes ne portent que sur les personnes datées.
- Un lien de parenté retrouvé par les noms peut être faux si deux homonymes ont le même conjoint. Les fiches individuelles corrigent ces cas.
