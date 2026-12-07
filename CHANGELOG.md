# Changelog

Toutes les évolutions notables du projet. Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

## [0.4.0] – 2026-12-07
### Ajouté
- `export/recuperer_toutes_fiches.js` télécharge **la fiche de chaque personne** de l'arbre :
  - il lit d'abord la liste de toutes les personnes ;
  - il télécharge un fichier toutes les 500 fiches ;
  - il affiche l'avancement et le temps restant.
- Reprise automatique de `recuperer_toutes_fiches.js` : la progression est gardée dans le navigateur. Après une fermeture de l'onglet ou un blocage, il suffit de recoller le script.
- Arrêt propre avec `geneanetStop = true` ; `RECOMMENCER` pour repartir de zéro.
- Attente progressive (10 s, 40 s, 90 s, 160 s) quand Geneanet ne répond plus.
- Ce fichier `CHANGELOG.md`.

### Modifié
- **Scripts d'export génériques**, utilisables sur n'importe quel arbre Geneanet :
  - `recuperer_pages.js` se lance depuis **n'importe quelle page de l'arbre**, et plus seulement depuis la liste des personnes ;
  - il détecte le nom de l'arbre dans l'adresse ;
  - il force la langue française et 500 personnes par page, quelle que soit la langue du navigateur.
- `recuperer_pages.js`, `recuperer_fiches.js` et `recuperer_toutes_fiches.js` acceptent tous les sous-domaines `*.geneanet.org`.
- `export/README.md` est réécrit : un tableau des trois façons d'exporter, un mode d'emploi détaillé pour chacune, des conseils pour les grands arbres.

## [0.3.0] – 2026-12-07
### Ajouté
- `base/sosa.py` renumérote les ancêtres en **Sosa à partir de la personne de son choix** (`--souche "Prénom NOM"` ou `--id`) :
  - l'ancien numéro est gardé dans `individuals.sosa_geneanet` ;
  - une table `sosa` contient tous les numéros, implexes compris ;
  - le script affiche la complétude par génération, les implexes et les ancêtres les plus anciens.

## [0.2.1] – 2026-12-07
### Corrigé
- GEDCOM conforme à la norme **5.5.1** :
  - en-tête complet (`SOUR`, `DATE`, `SUBM`, `GEDC`/`FORM LINEAGE-LINKED`, `CHAR`, `LANG`) ;
  - enregistrement `SUBM` obligatoire ;
  - textes longs coupés avec `CONC`, avec 255 caractères au plus par ligne.

  Certains logiciels de généalogie refusaient le fichier ou affichaient un avertissement.

## [0.2.0] – 2026-12-07
### Ajouté
- `base/creer_base.py` crée la **base SQLite** à partir des pages exportées (avec ou sans fiches individuelles), ou d'un fichier GEDCOM.
- `base/README.md` décrit les tables et les vues de la base, avec des exemples de requêtes SQL.

### Modifié
- Les scripts de lecture et de conversion (`geneanet_liste.py`, `geneanet_fiches.py`, `gedcom_to_sqlite.py`) passent de `statistiques/` à `base/`. Le projet suit trois étapes : export → base SQLite → statistiques.

## [0.1.0] – 2026-12-07
### Ajouté
- `export/recuperer_pages.js` : export de toutes les pages « Liste de toutes les personnes » d'un arbre, depuis la console du navigateur.
- `export/recuperer_fiches.js` et `export/preparer_fiches.py` : fiches individuelles d'une sélection de personnes.
- `statistiques/geneanet_liste.py` : reconstruction de l'arbre (GEDCOM, SQLite, page HTML).
- `statistiques/build_html.py` : page interactive avec les onglets Arbre, Statistiques et Index.
- `statistiques/statistiques_nom.py` : rapport Markdown et fichiers CSV, pour tout l'arbre ou pour un nom de famille.
- `exemple/` : une page de liste fictive pour tester sans Geneanet.
