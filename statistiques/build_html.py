#!/usr/bin/env python3
"""Génère la page HTML interactive (arbre + statistiques + index) depuis la base SQLite.

Usage : python3 build_html.py genealogie.db arbre.html [--racine @I1@] [--titre "Ma famille"]
La racine (personne de départ) est par défaut le plus petit numéro Sosa présent, sinon le
premier individu du fichier.
"""
import argparse
import json
import os
import sqlite3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db")
    ap.add_argument("out")
    ap.add_argument("--racine")
    ap.add_argument("--titre", default="Arbre généalogique")
    a = ap.parse_args()

    db = sqlite3.connect(a.db)
    db.row_factory = sqlite3.Row
    places = {r["id"]: dict(r) for r in db.execute("SELECT * FROM places")}

    events = {}
    for e in db.execute("SELECT * FROM events ORDER BY year IS NULL, year, month, day, id"):
        p = places.get(e["place_id"]) or {}
        events.setdefault((e["owner_type"], e["owner_id"]), []).append({
            "t": e["tag"], "l": e["label"] + (f" ({e['type']})" if e["type"] else ""),
            "v": e["value"], "d": e["date_raw"], "y": e["year"], "m": e["month"],
            "q": e["date_qualifier"], "p": p.get("name"), "age": e["age"], "cause": e["cause"],
        })
    notes = {}
    for n in db.execute("SELECT owner_type, owner_id, text FROM notes WHERE owner_id IS NOT NULL AND text IS NOT NULL"):
        notes.setdefault((n["owner_type"], n["owner_id"]), []).append(n["text"])

    fams_of = {}
    families = []
    for f in db.execute("SELECT * FROM families"):
        ch = [r[0] for r in db.execute("SELECT child_id FROM children WHERE family_id=? ORDER BY position", (f["id"],))]
        evs = events.get(("FAM", f["id"]), [])
        families.append({"id": f["id"], "h": f["husband_id"], "w": f["wife_id"], "c": ch,
                         "e": evs, "n": notes.get(("FAM", f["id"]), [])})
        for pid in (f["husband_id"], f["wife_id"]):
            if pid:
                fams_of.setdefault(pid, []).append(f["id"])
    famc = {}
    for r in db.execute("SELECT family_id, child_id FROM children"):
        famc.setdefault(r[1], r[0])

    persons = []
    for i in db.execute("SELECT * FROM individuals"):
        evs = events.get(("INDI", i["id"]), [])
        persons.append({
            "id": i["id"], "g": i["given_names"] or "", "s": i["surname"] or "",
            "x": i["sex"] or "U", "o": i["occupation"], "nick": i["nickname"],
            "c": famc.get(i["id"]) or i["famc"], "f": fams_of.get(i["id"], []), "sosa": i["sosa"],
            "e": evs, "n": notes.get(("INDI", i["id"]), []),
        })

    root = a.racine
    if not root:
        r = db.execute("SELECT id FROM individuals WHERE sosa IS NOT NULL ORDER BY sosa LIMIT 1").fetchone()
        root = r[0] if r else (persons[0]["id"] if persons else None)

    counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("sources", "media", "citations", "notes")}
    data = {"title": a.titre, "root": root, "persons": persons, "families": families,
            "places": list(places.values()), "counts": counts}

    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"),
               encoding="utf-8").read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = tpl.replace("__TITLE__", a.titre).replace("/*__DATA__*/null", payload)
    open(a.out, "w", encoding="utf-8").write(html)
    print(f"{a.out} : {len(persons)} individus, {len(families)} familles, racine {root}")


if __name__ == "__main__":
    main()
