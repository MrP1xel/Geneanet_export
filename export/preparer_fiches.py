#!/usr/bin/env python3
"""Prépare recuperer_fiches.js avec une sélection de fiches à récupérer.

Usage :
    python3 preparer_fiches.py genealogie.db sortie.js [--nom MARTIN ...] [--sosa] [--tout]
  --nom NOM   les porteurs du nom, leurs conjoints et leurs parents (répétable)
  --sosa      les ancêtres directs de la souche (personnes ayant un numéro Sosa)
  --tout      toutes les personnes (le script lit alors lui-même la liste sur Geneanet)
La base doit venir de base/creer_base.py (chaque fiche y garde sa référence Geneanet, REFN).
"""
import argparse
import json
import re
import sqlite3
from pathlib import Path

ICI = Path(__file__).resolve().parent

ap = argparse.ArgumentParser()
ap.add_argument("db")
ap.add_argument("sortie")
ap.add_argument("--nom", action="append", default=[])
ap.add_argument("--sosa", action="store_true")
ap.add_argument("--tout", action="store_true")
a = ap.parse_args()

db = sqlite3.connect(a.db)
refn = {}
for xref, ged in db.execute("SELECT xref, gedcom FROM raw_records WHERE type='INDI'"):
    m = re.search(r"^1 REFN [^:\n]+:(.+)$", ged, re.M)
    if m:
        refn[xref] = m.group(1).strip()

choix = []
if not a.tout:
    noms = [n.upper() for n in a.nom]
    if noms:
        q = ",".join("?" * len(noms))
        porteurs = [r[0] for r in db.execute(
            f"SELECT id FROM individuals WHERE UPPER(surname) IN ({q}) ORDER BY id", noms)]
        choix += porteurs
        ps = set(porteurs)
        for h, w in db.execute("SELECT husband_id, wife_id FROM families"):
            if h in ps and w:
                choix.append(w)
            if w in ps and h:
                choix.append(h)
        for h, w, c in db.execute("SELECT f.husband_id, f.wife_id, c.child_id FROM children c "
                                  "JOIN families f ON f.id = c.family_id"):
            if c in ps:
                choix += [x for x in (h, w) if x]
    if a.sosa:
        choix += [r[0] for r in db.execute("SELECT id FROM individuals WHERE sosa IS NOT NULL ORDER BY sosa")]
    choix = list(dict.fromkeys(x for x in choix if x in refn))
    if not choix:
        raise SystemExit("Sélection vide : indiquez --nom, --sosa ou --tout.")

liste = []
for x in choix:
    p_n, oc = refn[x].rsplit(".", 1)
    p, n = p_n.rsplit(".", 1) if "." in p_n else (p_n, "")
    liste.append([p, n, oc])

modele = (ICI / "recuperer_fiches.js").read_text(encoding="utf-8")
Path(a.sortie).write_text(modele.replace("/*__LISTE__*/[]", json.dumps(liste, ensure_ascii=False)),
                          encoding="utf-8")
print(f"{a.sortie} : {len(liste) or 'toutes les'} fiches "
      f"(environ {round(len(liste) * 2.6 / 60) if liste else '50 h'} min)")
