#!/usr/bin/env python3
"""Met un arbre Geneanet en base SQLite.

À partir des pages exportées par export/recuperer_pages.js :
    python base/creer_base.py pages --sortie resultat
    python base/creer_base.py pages --fiches fiches --sortie resultat     (avec les fiches individuelles)
À partir d'un fichier GEDCOM (export Geneanet, Hérédis, Gramps…) :
    python base/creer_base.py mon_arbre.ged --sortie resultat

Produit dans le dossier de sortie :
    genealogie.db   la base SQLite (individus, familles, enfants, événements, lieux, notes, sources…)
    arbre.ged       le GEDCOM intermédiaire (seulement à partir des pages)
Une base existante du même nom est remplacée.
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import gedcom_to_sqlite as g2s  # noqa: E402
from geneanet_liste import (appliquer_fiches, construire, ecrire_gedcom, analyser,  # noqa: E402
                            lire_entrees, lire_sources)


def depuis_pages(sources, fiches_src, ged: Path) -> None:
    personnes, arbre = {}, None
    for nom, texte in lire_sources(sources):
        m = re.search(r"var gw_basename = '([^']+)'", texte)
        arbre = arbre or (m.group(1) if m else None)
        if not arbre:
            m = re.search(r'href="([^"?/]+)\?lang=', texte)
            arbre = m.group(1) if m else None
        n0 = len(personnes)
        for cle, affiche, reste, sosa in lire_entrees(texte):
            if cle not in personnes:
                personnes[cle] = analyser(affiche, reste)
                personnes[cle]["sosa"] = sosa
        print(f"  {nom} : {len(personnes) - n0} personnes")
    if not personnes:
        sys.exit("Aucune personne trouvée : vérifiez qu'il s'agit des pages « Liste de toutes les personnes ».")
    familles, info = construire(personnes)
    print(f"{len(personnes)} personnes, {len(familles)} familles reconstituées"
          + (f", {info['liens_non_resolus']} filiations non résolues" if info["liens_non_resolus"] else ""))
    fiches = None
    if fiches_src:
        from geneanet_fiches import lire_fiches
        fiches = lire_fiches(lire_sources(fiches_src))
        st = appliquer_fiches(personnes, familles, fiches)
        print(f"{len(fiches)} fiches lues, {st['fiches']} reliées : {st['filiations']} filiations "
              f"ajoutées ou corrigées, {st['unions']} mariages complétés")
    ecrire_gedcom(personnes, familles, ged, arbre or "geneanet", fiches)


def vers_sqlite(ged: Path, db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(db_path)
    db.executescript(g2s.SCHEMA)
    g2s.Importer(db).run(g2s.parse(g2s.read_text(str(ged))))
    db.commit()
    print(f"\nBase {db_path} :")
    for t in ("individuals", "families", "children", "events", "places", "notes", "sources"):
        print(f"  {t:12s} {db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>8}")
    db.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", help="pages exportées (.html, dossiers, .zip) ou un fichier .ged")
    ap.add_argument("--sortie", default="resultat", help="dossier de sortie (défaut : resultat)")
    ap.add_argument("--fiches", nargs="+", help="fiches individuelles (fichiers, dossiers ou .zip)")
    ap.add_argument("--nom-base", default="genealogie.db", help="nom du fichier SQLite (défaut : genealogie.db)")
    a = ap.parse_args()

    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    if len(a.sources) == 1 and a.sources[0].lower().endswith(".ged"):
        if a.fiches:
            sys.exit("--fiches ne s'utilise qu'avec les pages exportées.")
        ged = Path(a.sources[0])
    else:
        ged = sortie / "arbre.ged"
        depuis_pages(a.sources, a.fiches, ged)
    vers_sqlite(ged, sortie / a.nom_base)
    print("\nEssayez par exemple :\n"
          f'  sqlite3 {sortie / a.nom_base} "SELECT full_name, birth_year, death_year FROM v_individuals '
          'ORDER BY birth_year LIMIT 10"\n'
          f"Page interactive : python statistiques/build_html.py {sortie / a.nom_base} {sortie / 'arbre.html'}")


if __name__ == "__main__":
    main()
