#!/usr/bin/env python3
"""Renumérote les ancêtres en Sosa à partir de la personne de votre choix.

Sur Geneanet, les numéros Sosa partent de la « souche » choisie par le propriétaire de l'arbre.
Ce script les recalcule depuis vous (ou n'importe qui) :
    python base/sosa.py resultat/genealogie.db --souche "Jean MARTIN"
    python base/sosa.py resultat/genealogie.db --id @I1234@          (si plusieurs homonymes)

Dans la base :
  individuals.sosa            devient le numéro depuis la nouvelle souche (le plus petit en cas d'implexe)
  individuals.sosa_geneanet   garde l'ancien numéro (ajouté au premier lancement)
  table sosa                  tous les numéros, y compris les doubles (implexes) : sosa, individual_id, generation
Puis affiche le bilan : ancêtres trouvés par génération, implexes, ancêtres les plus anciens.
Relancez build_html.py ensuite pour mettre à jour la page.
"""
import argparse
import sqlite3
import sys
from collections import Counter, defaultdict

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("db")
g = ap.add_mutually_exclusive_group(required=True)
g.add_argument("--souche", help='« Prénom(s) NOM » de la personne numéro 1')
g.add_argument("--id", help="identifiant de la personne numéro 1 (colonne id de individuals)")
a = ap.parse_args()

db = sqlite3.connect(a.db)
if a.id:
    souche = db.execute("SELECT id, full_name FROM individuals WHERE id=?", (a.id,)).fetchone()
    if not souche:
        sys.exit(f"Identifiant {a.id} introuvable.")
else:
    cands = db.execute("SELECT i.id, i.full_name, v.birth_year FROM individuals i JOIN v_individuals v ON v.id=i.id "
                       "WHERE LOWER(i.full_name)=LOWER(?)", (a.souche.strip(),)).fetchall()
    if not cands:
        sys.exit(f"« {a.souche} » introuvable. Vérifiez l'orthographe (prénoms et NOM, comme dans l'arbre).")
    if len(cands) > 1:
        print("Plusieurs personnes portent ce nom ; relancez avec --id :")
        for i, n, b in cands:
            print(f"  {i}  {n}  {b or ''}")
        sys.exit(1)
    souche = cands[0][:2]

parents = {c: (h, w) for c, h, w in db.execute(
    "SELECT c.child_id, f.husband_id, f.wife_id FROM children c JOIN families f ON f.id=c.family_id")}
numeros = defaultdict(list)
pile = [(souche[0], 1)]
while pile:
    i, n = pile.pop()
    numeros[i].append(n)
    h, w = parents.get(i, (None, None))
    if h:
        pile.append((h, 2 * n))
    if w:
        pile.append((w, 2 * n + 1))

cols = [r[1] for r in db.execute("PRAGMA table_info(individuals)")]
if "sosa_geneanet" not in cols:
    db.execute("ALTER TABLE individuals ADD COLUMN sosa_geneanet INTEGER")
    db.execute("UPDATE individuals SET sosa_geneanet = sosa")
db.execute("UPDATE individuals SET sosa = NULL")
db.executemany("UPDATE individuals SET sosa=? WHERE id=?", [(min(v), i) for i, v in numeros.items()])
db.executescript("DROP TABLE IF EXISTS sosa; CREATE TABLE sosa(sosa INTEGER PRIMARY KEY, "
                 "individual_id TEXT REFERENCES individuals(id), generation INTEGER);")
db.executemany("INSERT INTO sosa VALUES(?,?,?)",
               [(n, i, n.bit_length()) for i, v in numeros.items() for n in v])
db.execute("INSERT OR REPLACE INTO header(key, value) VALUES('SOSA_SOUCHE', ?)", (souche[0],))
db.commit()

# Bilan
info = {i: (n, b) for i, n, b in db.execute("SELECT id, full_name, birth_year FROM v_individuals")}
print(f"Souche (Sosa 1) : {souche[1]} ({souche[0]})")
print(f"{len(numeros) - 1} ancêtres distincts, {sum(map(len, numeros.values())) - 1} numéros Sosa\n")
par_gen = Counter(n.bit_length() for v in numeros.values() for n in v)
noms = {1: "souche", 2: "parents", 3: "grands-parents", 4: "arrière-grands-parents",
        5: "trisaïeuls"}
print(f"{'génération':<26}{'trouvés':>8}{'possibles':>11}{'complétude':>12}")
for gn in sorted(par_gen):
    lib = noms.get(gn, "")
    print(f"{gn:>2} {lib:<23}{par_gen[gn]:>8}{2 ** (gn - 1):>11}{100 * par_gen[gn] / 2 ** (gn - 1):>11.1f} %")
impl = sorted(((min(v), i, sorted(v)) for i, v in numeros.items() if len(v) > 1))
if impl:
    print(f"\n{len(impl)} implexes (ancêtres qui apparaissent plusieurs fois) ; les premiers :")
    for _, i, v in impl[:6]:
        print(f"  {info[i][0]} ({info[i][1] or '?'}) : Sosa {', '.join(map(str, v[:4]))}")
anciens = sorted((info[i][1], min(v), i) for i, v in numeros.items() if info[i][1])[:5]
print("\nLes plus anciens :")
for b, n, i in anciens:
    print(f"  Sosa {n} : {info[i][0]}, naissance vers {b} (génération {n.bit_length()})")
