# 2. Mettre l'arbre en base SQLite

`creer_base.py` transforme les pages exportées à l'étape 1 en une base **SQLite** : un seul fichier `genealogie.db`, que l'on interroge en SQL et que réutilisent les scripts de l'étape 3.
Il accepte aussi un fichier **GEDCOM** venant de Geneanet, Hérédis, Gramps, Ancestris…

Il faut **Python 3.10 ou plus récent**, sans module à installer.

## Utilisation
À partir des pages exportées, rangées dans `pages/` :
```bash
python base/creer_base.py pages --sortie resultat
```
Avec les fiches individuelles (facultatif, voir [l'étape 1](../export/README.md#aller-plus-loin--les-fiches-individuelles-facultatif)) :
```bash
python base/creer_base.py pages --fiches fiches --sortie resultat
```
À partir d'un GEDCOM :
```bash
python base/creer_base.py mon_arbre.ged --sortie resultat
```

| Option | Rôle |
|---|---|
| `pages` | dossier des pages, fichiers `.html` un par un, ou `.zip` |
| `--sortie` | dossier de résultat (défaut : `resultat`) |
| `--fiches` | fiches individuelles : fichiers, dossier ou `.zip` |
| `--nom-base` | nom du fichier SQLite (défaut : `genealogie.db`) |

On obtient `resultat/genealogie.db`, plus `resultat/arbre.ged`, le GEDCOM intermédiaire, à importer où vous voulez. Une base existante du même nom est remplacée. Comptez une dizaine de secondes pour 70 000 personnes.

### Comment les liens sont retrouvés
Chaque ligne de la liste Geneanet nomme les parents et les conjoints **par leur nom** (« fils de Pierre MARTIN et Marie LEROY »). Le script retrouve la bonne personne en départageant les homonymes par les conjoints et les dates. Il indique ensuite le nombre de filiations qu'il n'a pas pu résoudre, par exemple parce qu'un parent est masqué ou qu'il y a trop d'homonymes. Les fiches individuelles donnent des liens exacts et corrigent ces cas.

## Numéros Sosa depuis vous : `sosa.py`
Sur Geneanet, les numéros Sosa partent de la « souche » choisie par le propriétaire de l'arbre. Pour les recalculer avec **vous** comme numéro 1 :
```bash
python base/sosa.py resultat/genealogie.db --souche "Jean MARTIN"
```
Si plusieurs personnes portent ce nom, le script les liste avec leur identifiant ; relancez alors avec `--id @I1234@`.

Rappel : la souche porte le numéro 1, son père 2 et sa mère 3. Le père du numéro *n* porte 2*n*, sa mère 2*n* + 1. Les hommes ont donc un numéro pair, les femmes un numéro impair, et chaque génération double (4 à 7 : grands-parents, 8 à 15 : arrière-grands-parents…).

Le script :
- met le nouveau numéro dans `individuals.sosa` et garde l'ancien dans `individuals.sosa_geneanet` ;
- remplit la table `sosa` (`sosa`, `individual_id`, `generation`) avec tous les numéros. Un même ancêtre peut y figurer plusieurs fois : c'est un **implexe**, quand deux de vos ancêtres descendent d'un même couple ;
- affiche le bilan : ancêtres trouvés et complétude par génération, implexes, ancêtres les plus anciens.

Relancez ensuite `statistiques/build_html.py` : l'arbre et l'onglet Statistiques (complétude de l'ascendance par génération) partent alors de vous.

Vos ancêtres, génération par génération :
```sql
SELECT s.generation, s.sosa, v.full_name, v.birth_year, v.death_year
FROM sosa s JOIN v_individuals v ON v.id = s.individual_id ORDER BY s.sosa;
```

## Contenu de la base

| Table | Contenu |
|---|---|
| `individuals` | une ligne par personne : `id`, `given_names`, `surname`, `full_name`, `sex` (M/F/U), `occupation`, `famc` (famille d'origine), `sosa` |
| `families` | un couple : `id`, `husband_id`, `wife_id` |
| `children` | les enfants de chaque famille, dans l'ordre (`family_id`, `child_id`, `position`) |
| `events` | naissances (`BIRT`), baptêmes, mariages (`MARR`), décès (`DEAT`), inhumations, professions… : `owner_type` (INDI/FAM), `owner_id`, `tag`, `date_raw`, `date_qualifier` (ABT, BEF…), `year`, `month`, `day`, `place_id`, `age` |
| `places` | lieux découpés : commune, code postal, département, région, pays |
| `notes`, `sources`, `citations` | notes et sources (avec les fiches individuelles) |
| `alt_names`, `associations`, `media` | autres noms, témoins et parrains, médias (avec un GEDCOM complet) |
| `raw_records` | le texte GEDCOM brut de chaque enregistrement, pour ne rien perdre |

Deux **vues** prêtes à l'emploi :

| Vue | Colonnes ajoutées |
|---|---|
| `v_individuals` | `birth_date`, `birth_year`, `birth_place`, `death_date`, `death_year`, `death_place`, `age_at_death` |
| `v_families` | `husband`, `wife`, `marriage_date`, `marriage_year`, `marriage_place`, `nb_children` |

Avec des pages de liste, la base ne contient que des **années**. Les lieux, les dates exactes, les professions, les notes et les sources viennent des fiches individuelles, ou d'un GEDCOM.

## Exemples de requêtes
Avec l'outil `sqlite3`, [DB Browser for SQLite](https://sqlitebrowser.org/) (gratuit, graphique), ou Python.

Les noms les plus fréquents :
```sql
SELECT surname, COUNT(*) AS n FROM individuals GROUP BY surname ORDER BY n DESC LIMIT 20;
```
Les personnes qui ont vécu le plus longtemps :
```sql
SELECT full_name, birth_year, death_year, age_at_death FROM v_individuals
WHERE age_at_death IS NOT NULL ORDER BY age_at_death DESC LIMIT 10;
```
Les ancêtres directs, dans l'ordre Sosa :
```sql
SELECT sosa, full_name, birth_year, death_year FROM v_individuals WHERE sosa IS NOT NULL ORDER BY sosa;
```
Les enfants d'une personne :
```sql
SELECT e.full_name, e.birth_year
FROM v_individuals p
JOIN families f ON p.id IN (f.husband_id, f.wife_id)
JOIN children c ON c.family_id = f.id
JOIN v_individuals e ON e.id = c.child_id
WHERE p.full_name = 'Pierre MARTIN' ORDER BY c.position;
```
Les familles de 10 enfants ou plus :
```sql
SELECT husband, wife, marriage_year, nb_children FROM v_families WHERE nb_children >= 10 ORDER BY nb_children DESC;
```

## Les autres scripts du dossier
| Script | Rôle |
|---|---|
| `geneanet_liste.py` | lit les pages de liste ; lancé seul, il enchaîne base **et** page HTML en une commande (`python base/geneanet_liste.py pages --sortie resultat`) |
| `geneanet_fiches.py` | lit les fiches individuelles |
| `gedcom_to_sqlite.py` | convertit un GEDCOM en SQLite (`python base/gedcom_to_sqlite.py arbre.ged genealogie.db`) |
| `sosa.py` | renumérote les ancêtres en Sosa depuis la personne de votre choix (voir plus haut) |
