#!/usr/bin/env python3
"""Rapport de statistiques sur un arbre, ou sur les porteurs d'un nom de famille.

Usage :
    python statistiques/statistiques_nom.py resultat/genealogie.db                 # tout l'arbre
    python statistiques/statistiques_nom.py resultat/genealogie.db --nom MARTIN    # une famille
Options : --sortie DOSSIER (défaut : à côté de la base)

Écrit :
  statistiques[_nom].md      le rapport lisible (chiffres, périodes, longévité, prénoms, unions, branches)
  personnes[_nom].csv        une ligne par personne (pour un tableur)
  unions[_nom].csv           une ligne par union
"""
import argparse
import csv
import sqlite3
import statistics as st
from collections import Counter, defaultdict, deque
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("db")
ap.add_argument("--nom", help="nom de famille à étudier (sinon : tout l'arbre)")
ap.add_argument("--sortie")
a = ap.parse_args()

db = sqlite3.connect(a.db)
db.row_factory = sqlite3.Row
TOUS = {r["id"]: dict(r) for r in db.execute(
    "SELECT id, full_name, given_names, surname, sex, sosa, birth_year, death_year, age_at_death FROM v_individuals")}
fam = {r["id"]: dict(r) for r in db.execute("SELECT id, husband_id, wife_id FROM families")}
mariage = {r[0]: r[1] for r in db.execute(
    "SELECT owner_id, year FROM events WHERE owner_type='FAM' AND tag='MARR' AND year IS NOT NULL")}
enfants, famc, fams = defaultdict(list), {}, defaultdict(list)
for f, c in db.execute("SELECT family_id, child_id FROM children ORDER BY position"):
    enfants[f].append(c)
    famc[c] = f
for f in fam.values():
    for k in ("husband_id", "wife_id"):
        if f[k]:
            fams[f[k]].append(f["id"])

NOM = a.nom.upper() if a.nom else None
P = {i: p for i, p in TOUS.items() if not NOM or (p["surname"] or "").upper() == NOM}
if not P:
    raise SystemExit(f"Aucune personne nommée {NOM} dans la base.")
suffixe = f"_{NOM.lower()}" if NOM else ""
sortie = Path(a.sortie or Path(a.db).parent)
sortie.mkdir(parents=True, exist_ok=True)


def fmt(x, d=1):
    return "–" if x is None else (f"{x:.{d}f}".replace(".", ",") if isinstance(x, float) else f"{x:,}".replace(",", " "))


def tableau(entetes, lignes):
    out = ["| " + " | ".join(entetes) + " |", "|" + "---|" * len(entetes)]
    out += ["| " + " | ".join(str(c) for c in l) + " |" for l in lignes]
    return "\n".join(out)


# Branches : chaque porteur du nom sans parent du même nom en ouvre une (seulement avec --nom).
branche, generation = {}, {}
if NOM:
    def parent_du_nom(i):
        f = fam.get(famc.get(i))
        return bool(f) and (f["husband_id"] in P or f["wife_id"] in P)
    racines = sorted((i for i in P if not parent_du_nom(i)), key=lambda i: P[i]["birth_year"] or 9999)
    for r in racines:
        file = deque([(r, 1)])
        while file:
            i, g = file.popleft()
            if i in branche:
                continue
            branche[i], generation[i] = r, g
            file.extend((c, g + 1) for f in fams[i] for c in enfants[f] if c in P)

# Unions vues depuis les personnes étudiées
unions = []
for f in fam.values():
    for k, kc in (("husband_id", "wife_id"), ("wife_id", "husband_id")):
        i = f[k]
        if i not in P:
            continue
        c = TOUS.get(f[kc]) or {}
        y, n = mariage.get(f["id"]), P[i]["birth_year"]
        unions.append({"union": f["id"], "personne": P[i]["full_name"], "sexe": P[i]["sex"],
                       "conjoint": c.get("full_name"), "nom_conjoint": c.get("surname"), "annee_mariage": y,
                       "age_mariage": (y - n) if y and n and 14 <= y - n <= 80 else None,
                       "enfants": len(enfants[f["id"]])})
if NOM is None:
    vus, uniq = set(), []
    for u in unions:
        if u["union"] not in vus:
            vus.add(u["union"]); uniq.append(u)
    unions_couples = uniq
else:
    unions_couples = list({u["union"]: u for u in unions}.values())

# Chiffres
nb = len(P)
hommes = sum(p["sex"] == "M" for p in P.values())
femmes = sum(p["sex"] == "F" for p in P.values())
naiss = [p["birth_year"] for p in P.values() if p["birth_year"]]
ages = [p["age_at_death"] for p in P.values() if p["age_at_death"] is not None and 0 <= p["age_at_death"] <= 115]
adultes = [x for x in ages if x >= 15]
morts_enfants = sum(1 for x in ages if x < 5)
sosa = sum(1 for p in P.values() if p["sosa"])
nb_enf = [u["enfants"] for u in unions_couples]
age_mar_h = [u["age_mariage"] for u in unions if u["age_mariage"] and u["sexe"] == "M"]
age_mar_f = [u["age_mariage"] for u in unions if u["age_mariage"] and u["sexe"] == "F"]

L = [f"# Statistiques – {'famille ' + NOM if NOM else 'arbre complet'}", "",
     f"Source : `{Path(a.db).name}`. Les personnes vivantes n'ont souvent ni dates ni lieux : "
     "les moyennes portent sur les personnes datées.", "", "## En chiffres", "",
     tableau(["", "valeur"], [
         ["Personnes", fmt(nb)], ["Hommes / femmes", f"{fmt(hommes)} / {fmt(femmes)}"],
         ["Avec une année de naissance", f"{fmt(len(naiss))} ({fmt(100 * len(naiss) / nb, 0)} %)"],
         ["Naissances, de … à …", f"{min(naiss)} – {max(naiss)}" if naiss else "–"],
         ["Unions", fmt(len(list(unions_couples)))],
         ["Ancêtres directs (numéro Sosa)", fmt(sosa)],
     ] + ([["Branches (ancêtres du nom sans parent du nom)", fmt(len(set(branche.values())))],
           ["Générations au plus", fmt(max(generation.values()))]] if NOM else []))]

# Naissances par quart de siècle
per = Counter((y // 25) * 25 for y in naiss)
if per:
    m = max(per.values())
    L += ["", "## Naissances par quart de siècle", "",
          tableau(["période", "naissances", ""], [[f"{k}–{k + 24}", per[k], "█" * max(1, round(30 * per[k] / m))]
                                                 for k in sorted(per)])]

# Longévité
if ages:
    L += ["", "## Longévité", "", tableau(["", "valeur"], [
        ["Âge moyen au décès (tous)", f"{fmt(st.mean(ages))} ans"],
        ["Âge moyen au décès (adultes, 15 ans et plus)", f"{fmt(st.mean(adultes))} ans" if adultes else "–"],
        ["Âge médian au décès", f"{fmt(float(st.median(ages)))} ans"],
        ["Décès avant 5 ans", f"{morts_enfants} ({fmt(100 * morts_enfants / len(ages), 0)} % des décès datés)"],
    ])]
    vieux = sorted((p for p in P.values() if p["age_at_death"] is not None and p["age_at_death"] <= 115),
                   key=lambda p: -p["age_at_death"])[:10]
    L += ["", "### Les doyens", "", tableau(["personne", "naissance", "décès", "âge"],
          [[p["full_name"], p["birth_year"] or "?", p["death_year"] or "?", p["age_at_death"]] for p in vieux])]
    sieces = defaultdict(list)
    for p in P.values():
        if p["birth_year"] and p["age_at_death"] is not None and p["age_at_death"] >= 15:
            sieces[p["birth_year"] // 100 * 100].append(p["age_at_death"])
    if sieces:
        L += ["", "### Âge moyen au décès des adultes, par siècle de naissance", "",
              tableau(["siècle", "personnes", "âge moyen"],
                      [[f"{k}–{k + 99}", len(v), fmt(st.mean(v))] for k, v in sorted(sieces.items())])]

# Unions
if nb_enf:
    L += ["", "## Unions et enfants", "", tableau(["", "valeur"], [
        ["Enfants par union (moyenne)", fmt(st.mean(nb_enf))],
        ["Unions sans enfant connu", fmt(sum(1 for x in nb_enf if x == 0))],
        ["Le plus d'enfants dans une union", fmt(max(nb_enf))],
        ["Âge moyen au mariage des hommes", f"{fmt(st.mean(age_mar_h))} ans" if age_mar_h else "–"],
        ["Âge moyen au mariage des femmes", f"{fmt(st.mean(age_mar_f))} ans" if age_mar_f else "–"],
    ])]
    grandes = sorted(unions_couples, key=lambda u: -u["enfants"])[:8]
    L += ["", "### Les familles les plus nombreuses", "", tableau(["couple", "mariage", "enfants"],
          [[f"{u['personne']} ⚭ {u['conjoint'] or '?'}", u["annee_mariage"] or "?", u["enfants"]] for u in grandes])]
    if NOM:
        alli = Counter((u["nom_conjoint"] or "").upper() for u in unions if u["nom_conjoint"])
        L += ["", "### Noms des conjoints les plus fréquents", "",
              tableau(["nom", "unions"], alli.most_common(12))]

# Prénoms et noms
for sexe, titre in (("M", "garçons"), ("F", "filles")):
    c = Counter((p["given_names"] or "").split(" ")[0] for p in P.values() if p["sex"] == sexe and p["given_names"])
    if c:
        L += ["", f"## Prénoms les plus donnés aux {titre}", "", tableau(["prénom", "personnes"], c.most_common(12))]
if not NOM:
    c = Counter((p["surname"] or "").upper() for p in P.values() if p["surname"])
    L += ["", "## Noms de famille les plus fréquents", "", tableau(["nom", "personnes"], c.most_common(25))]

# Branches
if NOM:
    par_b = defaultdict(list)
    for i, r in branche.items():
        par_b[r].append(i)
    lignes = []
    for r, membres in sorted(par_b.items(), key=lambda kv: -len(kv[1]))[:15]:
        ys = [P[i]["birth_year"] for i in membres if P[i]["birth_year"]]
        lignes.append([P[r]["full_name"], P[r]["birth_year"] or "?", len(membres),
                       max(generation[i] for i in membres), f"{min(ys)}–{max(ys)}" if ys else "?"])
    L += ["", "## Les principales branches", "",
          "Une branche part d'un porteur du nom dont les parents ne portent pas ce nom (ou sont inconnus).", "",
          tableau(["ancêtre de la branche", "né en", "personnes", "générations", "naissances"], lignes)]

md = sortie / f"statistiques{suffixe}.md"
md.write_text("\n".join(L) + "\n", encoding="utf-8")
with open(sortie / f"personnes{suffixe}.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["id", "personne", "sexe", "naissance", "deces", "age_deces", "sosa"] + (["branche", "generation"] if NOM else []))
    for i, p in sorted(P.items(), key=lambda kv: (kv[1]["birth_year"] or 9999, kv[1]["full_name"] or "")):
        w.writerow([i.strip("@"), p["full_name"], p["sex"], p["birth_year"], p["death_year"], p["age_at_death"], p["sosa"]]
                   + ([P[branche[i]]["full_name"], generation[i]] if NOM else []))
with open(sortie / f"unions{suffixe}.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    cles = ["union", "personne", "sexe", "conjoint", "nom_conjoint", "annee_mariage", "age_mariage", "enfants"]
    w.writerow(cles)
    for u in unions_couples:
        w.writerow([u[k] for k in cles])
print(f"{md}\n{sortie / f'personnes{suffixe}.csv'}\n{sortie / f'unions{suffixe}.csv'}")
