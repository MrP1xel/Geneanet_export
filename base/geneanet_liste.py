#!/usr/bin/env python3
"""Reconstruit un arbre à partir des pages « Liste de toutes les personnes » de Geneanet.

Pages récupérées par export/recuperer_pages.js (ou enregistrées à la main depuis « Liste de toutes les personnes »,
adresse du type https://gw.geneanet.org/NOM_DE_L_ARBRE?lang=fr&m=LIST_IND&pg=1&sz=500).
Enregistrez chaque page (Ctrl+S) dans un même dossier, puis :

    python geneanet_liste.py DOSSIER_OU_FICHIERS... --sortie export_liste [--racine "Prénom NOM"]
    [--fiches DOSSIER_DES_FICHES]   (fiches individuelles récupérées par recuperer_fiches.js)

Chaque ligne de la liste donne : nom, prénoms, années de naissance/décès, parents, conjoints
et année de mariage. Les liens de parenté sont retrouvés par les noms (en départageant les
homonymes avec les conjoints et les dates). Produit arbre.ged, genealogie.db et arbre.html.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, unquote_plus

ICI = Path(__file__).resolve().parent
INCONNUS = {"", "?", "? ?", "x n", "x n.", "x inconnu", "x inconnue", "n n", "inconnu", "inconnue"}
PARTICULES = {"de", "du", "des", "la", "le", "les", "van", "von", "der", "den", "ter", "ten", "vande",
              "vanden", "vander", "d'", "y", "da", "di", "del", "della", "dos", "das", "zu", "op", "het", "t'"}

ENTREE = re.compile(
    r'<li>\s*(?:<a class="picto-sosa"[^>]*>.*?title="[^"]*?Sosa (\d+)"[^>]*>.*?</a>\s*)?'
    r'<a href="([^"]+)">(.*?)</a>(.*?)</li>', re.S)
DATE1 = r"(?:[~/]?\d{3,4}/?)"
DATES = re.compile(rf"^({DATE1})?(?:-({DATE1})?)?$")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[\"“”]", " ", s)
    return re.sub(r"[\s\-_]+", " ", s).strip(" .,")


def date_ged(tok: str | None) -> tuple[str | None, int | None]:
    """'~1780' -> ('ABT 1780', 1780) ; '/1674' -> avant ; '1834/' -> après."""
    if not tok:
        return None, None
    y = int(re.search(r"\d+", tok).group())
    if tok.startswith("~"):
        return f"ABT {y}", y
    if tok.startswith("/"):
        return f"BEF {y}", y
    if tok.endswith("/"):
        return f"AFT {y}", y
    return str(y), y


def separer_nom(affiche: str) -> tuple[str, str]:
    """'MARTIN Marie Jeanne' -> ('Marie Jeanne', 'MARTIN') ; 'ACKERE (van) Denis' -> ('Denis', 'van ACKERE')."""
    toks = affiche.split()
    nom, particule, i = [], [], 0
    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r"\(.+\)", t):
            particule.append(t.strip("()"))
        elif t.upper() == t and re.search(r"[A-ZÀ-Ý?]", t.upper()) and any(c.isalpha() or c == "?" for c in t):
            nom.append(t)
        elif t.lower() in PARTICULES and nom:
            # particule à l'intérieur du nom (« ALVAREZ de la MARINA ») : seulement si un mot
            # en majuscules suit la série de particules
            j = i
            while j < len(toks) and toks[j].lower() in PARTICULES:
                j += 1
            if j < len(toks) and toks[j].upper() == toks[j] and any(c.isalpha() for c in toks[j]):
                nom.extend(toks[i:j])
                i = j
                continue
            break
        else:
            break
        i += 1
    if not nom:  # pas de majuscules : premier mot = nom
        nom, i = toks[:1], 1
    prenoms = " ".join(toks[i:])
    nom_complet = " ".join(particule + nom)
    nom_complet = re.sub(r"(d')\s+", r"\1", nom_complet)  # « d' AGOSTINI » -> « d'AGOSTINI »
    return prenoms, nom_complet


def lire_entrees(texte: str):
    for m in ENTREE.finditer(texte):
        sosa, href, affiche, reste = m.groups()
        href = html.unescape(href)
        q = dict(parse_qsl(href.split("?", 1)[-1], keep_blank_values=True))
        if "n" not in q or "p" not in q or "m" in q:
            continue
        cle = f"{unquote_plus(q['p'])}.{unquote_plus(q['n'])}.{q.get('oc', '0')}"
        yield cle, html.unescape(re.sub(r"<[^>]+>", "", affiche)).strip(), \
            html.unescape(re.sub(r"<[^>]+>", "", reste)), int(sosa) if sosa else None


def analyser(affiche: str, reste: str) -> dict:
    prenoms, nom = separer_nom(affiche)
    p = {"prenoms": prenoms, "nom": nom, "sexe": "U", "naiss": None, "deces": None,
         "parents": None, "unions": []}
    t = reste.strip()
    t = re.sub(r"\.\s*$", "", t).strip()
    morceaux = [x.strip() for x in t.split(",", 1)] if t else []
    if morceaux and DATES.match(morceaux[0].replace(" ", "")):
        m = DATES.match(morceaux[0].replace(" ", ""))
        p["naiss"], p["deces"] = m.group(1), m.group(2)
        p["deces_connu"] = "-" in morceaux[0] and bool(m.group(2))
        t = morceaux[1] if len(morceaux) > 1 else ""
    t = re.sub(r"^,\s*", "", t.strip())
    m = re.match(r"(fils|fille) d(?:e |')(.+?) et (.+?)(?=, (?:mariée?|avec|relation)\b|$)", t)
    if m:
        p["sexe"] = "M" if m.group(1) == "fils" else "F"
        p["parents"] = (m.group(2).strip(), m.group(3).strip())
        t = t[m.end():]
    for seg in re.split(r",\s*(?=(?:mariée?|avec|relation)\b)", t):
        seg = seg.strip(" ,")
        mu = re.match(r"(mariée?|relation)?\s*(.*?)\s*\bavec (.+)$", seg)
        if not mu:
            continue
        verbe, quand, conjoint = mu.groups()
        if verbe == "marié" and p["sexe"] == "U":
            p["sexe"] = "M"
        elif verbe == "mariée" and p["sexe"] == "U":
            p["sexe"] = "F"
        quand = (quand or "").strip()
        d = None
        md = re.search(r"(en|vers|avant|après)?\s*(\d{3,4})", quand)
        if md:
            d = {"vers": f"ABT {md.group(2)}", "avant": f"BEF {md.group(2)}",
                 "après": f"AFT {md.group(2)}"}.get(md.group(1), md.group(2))
        p["unions"].append({"conjoint": conjoint.strip(), "date": d, "marie": verbe in ("marié", "mariée")})
    return p


def lire_sources(chemins: list[str]):
    """Fichiers .html/.htm, dossiers ou archives .zip."""
    for c in chemins:
        c = Path(c)
        if c.is_dir():
            for f in sorted(c.rglob("*")):
                if f.suffix.lower() in (".html", ".htm", ".txt"):
                    yield f.name, f.read_text(encoding="utf-8", errors="replace")
        elif c.suffix.lower() == ".zip":
            with zipfile.ZipFile(c) as z:
                for n in sorted(z.namelist()):
                    if n.lower().endswith((".html", ".htm", ".txt")):
                        yield n, z.read(n).decode("utf-8", errors="replace")
        else:
            yield c.name, c.read_text(encoding="utf-8", errors="replace")


def annee(d):
    return date_ged(d)[1] if d else None


def construire(personnes: dict) -> tuple[dict, dict]:
    """Retrouve parents et conjoints par le nom. Retourne familles {(pere, mere): {...}}."""
    index = defaultdict(list)
    for cle, p in personnes.items():
        p["cle_nom"] = norm(f"{p['prenoms']} {p['nom']}")
        index[p["cle_nom"]].append(cle)
        p["conjoints_noms"] = {norm(u["conjoint"]) for u in p["unions"]}

    def trouver(nom, *, conjoint_de=None, ne_avant=None, ne_apres=None, sexe=None):
        n = norm(nom)
        if n in INCONNUS or n.startswith("? ") or n.endswith(" ?"):
            return None
        cands = index.get(n, [])
        def score(c):
            q = personnes[c]
            s = 0
            if conjoint_de and norm(conjoint_de) in q["conjoints_noms"]:
                s += 10
            by = annee(q["naiss"])
            if by and ne_avant and by < ne_avant:
                s += 2
            if by and ne_avant and by >= ne_avant:
                s -= 20
            if by and ne_apres and by > ne_apres:
                s += 1
            if sexe and q["sexe"] in (sexe, "U"):
                s += 1
            return s
        meilleurs = sorted((c for c in cands if score(c) >= 0), key=score, reverse=True)  # dates incohérentes exclues
        if len(meilleurs) == 1 or (meilleurs and score(meilleurs[0]) > score(meilleurs[1])):
            return meilleurs[0]
        return None  # absent ou ambiguïté non résolue : on préfère ne pas lier

    familles: dict = {}
    def famille(h, w):
        k = (h, w)
        if k not in familles:
            familles[k] = {"h": h, "w": w, "enfants": [], "date": None, "marie": False}
        return familles[k]

    ambigus = 0
    for cle, p in personnes.items():
        if p["parents"]:
            pere_nom, mere_nom = p["parents"]
            by = annee(p["naiss"])
            pere = trouver(pere_nom, conjoint_de=mere_nom, ne_avant=(by - 12) if by else None, sexe="M")
            mere = trouver(mere_nom, conjoint_de=pere_nom, ne_avant=(by - 12) if by else None, sexe="F")
            if not pere and not mere:
                if norm(pere_nom) not in INCONNUS or norm(mere_nom) not in INCONNUS:
                    ambigus += 1
                continue
            famille(pere, mere)["enfants"].append(cle)
    for cle, p in personnes.items():
        for u in p["unions"]:
            c = trouver(u["conjoint"], conjoint_de=f"{p['prenoms']} {p['nom']}")
            h, w = (cle, c) if p["sexe"] != "F" else (c, cle)
            if c and personnes[c]["sexe"] == "M" and p["sexe"] != "M":
                h, w = c, cle
            f = familles.get((h, w)) or familles.get((w, h)) or famille(h, w)
            f["date"] = f["date"] or u["date"]
            f["marie"] = f["marie"] or u["marie"]
    # déduit le sexe manquant depuis le rôle dans les familles
    for (h, w) in familles:
        if h and personnes[h]["sexe"] == "U":
            personnes[h]["sexe"] = "M"
        if w and personnes[w]["sexe"] == "U":
            personnes[w]["sexe"] = "F"
    return familles, {"liens_non_resolus": ambigus}


def appliquer_fiches(personnes: dict, familles: dict, fiches: dict) -> dict:
    """Corrige et complète les liens avec les fiches individuelles (liens exacts, pas des noms)."""
    stats = {"fiches": 0, "filiations": 0, "unions": 0}
    parent_de = {e: k for k, f in familles.items() for e in f["enfants"]}

    def fam_de(a, b):
        for k in ((a, b), (b, a)):
            if k in familles:
                return k
        h, w = a, b
        if (a and personnes[a]["sexe"] == "F") or (b and personnes[b]["sexe"] == "M"):
            h, w = b, a
        familles[(h, w)] = {"h": h, "w": w, "enfants": [], "date": None, "marie": False}
        return (h, w)

    def rattacher(enfant, k):
        ancien = parent_de.get(enfant)
        if ancien == k:
            return False
        if ancien in familles and enfant in familles[ancien]["enfants"]:
            familles[ancien]["enfants"].remove(enfant)
        familles[k]["enfants"].append(enfant)
        parent_de[enfant] = k
        return True

    for cle, fi in fiches.items():
        if cle not in personnes:
            continue
        stats["fiches"] += 1
        par = [x for x in fi["parents"] if x in personnes]
        if par:
            k = parent_de.get(cle)
            deja = k and set(par) <= {familles[k]["h"], familles[k]["w"]}
            if not deja and rattacher(cle, fam_de(par[0], par[1] if len(par) > 1 else None)):
                stats["filiations"] += 1
        for u in fi["unions"]:
            c = u["conjoint"] if u["conjoint"] in personnes else None
            if not c:
                continue
            k = fam_de(cle, c)
            f = familles[k]
            if u["date"] or u["lieu"]:
                stats["unions"] += 1
            f["date"] = u["date"] or f["date"]
            f["lieu"] = u["lieu"] or f.get("lieu")
            f["marie"] = f["marie"] or u["marie"]
            for e in u["enfants"]:
                if e in personnes and e not in parent_de:
                    rattacher(e, k)
                    stats["filiations"] += 1
    for f in familles.values():
        if f["h"] and personnes[f["h"]]["sexe"] == "U":
            personnes[f["h"]]["sexe"] = "M"
        if f["w"] and personnes[f["w"]]["sexe"] == "U":
            personnes[f["w"]]["sexe"] = "F"
    return stats


def lignes_texte(niveau: int, tag: str, valeur: str) -> list[str]:
    """Texte multiligne en GEDCOM : CONT pour chaque retour à la ligne, CONC pour couper les lignes trop longues
    (la norme limite une ligne à 255 caractères ; on coupe à 200, jamais juste avant ou après une espace)."""
    out = []
    for k, ligne in enumerate((valeur or "").split("\n")):
        ligne = ligne.rstrip()
        bouts = []
        while len(ligne) > 200:
            c = 200
            while c > 150 and (ligne[c - 1] == " " or ligne[c] == " "):
                c -= 1
            bouts.append(ligne[:c]); ligne = ligne[c:]
        bouts.append(ligne)
        out.append(f"{niveau} {tag} {bouts[0]}".rstrip() if k == 0 else f"{niveau + 1} CONT {bouts[0]}".rstrip())
        out += [f"{niveau + 1} CONC {b}" for b in bouts[1:]]
    return out


def ecrire_gedcom(personnes, familles, chemin: Path, arbre: str, fiches: dict | None = None):
    ids = {cle: f"I{i}" for i, cle in enumerate(personnes, 1)}
    fids = {k: f"F{i}" for i, k in enumerate(familles, 1)}
    famc, fams = {}, defaultdict(list)
    for k, f in familles.items():
        for e in f["enfants"]:
            famc.setdefault(e, k)
        for x in (f["h"], f["w"]):
            if x:
                fams[x].append(k)
    import datetime
    auj = datetime.date.today()
    mois = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()[auj.month - 1]
    L = ["0 HEAD", "1 SOUR GENEANET_EXPORT", "2 NAME Geneanet export", "2 VERS 1.0",
         f"1 DATE {auj.day} {mois} {auj.year}", "1 SUBM @SUBM1@", f"1 FILE {chemin.name}",
         "1 GEDC", "2 VERS 5.5.1", "2 FORM LINEAGE-LINKED", "1 CHAR UTF-8", "1 LANG French",
         f"1 NOTE Arbre Geneanet « {arbre} », reconstitué depuis la liste des personnes",
         "0 @SUBM1@ SUBM", "1 NAME Geneanet export"]
    for cle, p in personnes.items():
        L += [f"0 @{ids[cle]}@ INDI", f"1 NAME {p['prenoms']} /{p['nom']}/"]
        if p["prenoms"]:
            L.append(f"2 GIVN {p['prenoms']}")
        L.append(f"2 SURN {p['nom']}")
        if p["sexe"] in "MF":
            L.append(f"1 SEX {p['sexe']}")
        fi = (fiches or {}).get(cle)
        evs = {}
        for e in (fi["evenements"] if fi else []):
            evs.setdefault(e["tag"], e)
        for tag in ("BIRT", "BAPM", "DEAT", "BURI", "CREM"):
            e = evs.get(tag, {})
            d = e.get("date") or (date_ged(p["naiss"])[0] if tag == "BIRT" else
                                  date_ged(p["deces"])[0] if tag == "DEAT" else None)
            if d or e.get("lieu"):
                L.append(f"1 {tag}")
                if d:
                    L.append(f"2 DATE {d}")
                if e.get("lieu"):
                    L.append(f"2 PLAC {e['lieu']}")
        if fi:
            L += [f"1 OCCU {x}" for x in fi["professions"]]
            L += [f"1 TITL {x}" for x in fi["titres"]]
            for x in fi["notes"]:
                L += lignes_texte(1, "NOTE", x)
            for x in fi["sources"]:
                L += lignes_texte(1, "SOUR", x)
        if p.get("sosa"):
            L.append(f"1 _SOSA {p['sosa']}")
        L.append(f"1 REFN {arbre}:{cle}")
        if cle in famc:
            L.append(f"1 FAMC @{fids[famc[cle]]}@")
        L += [f"1 FAMS @{fids[k]}@" for k in fams[cle]]
    for k, f in familles.items():
        L.append(f"0 @{fids[k]}@ FAM")
        if f["h"]:
            L.append(f"1 HUSB @{ids[f['h']]}@")
        if f["w"]:
            L.append(f"1 WIFE @{ids[f['w']]}@")
        if f["marie"] or f["date"] or f.get("lieu"):
            L.append("1 MARR")
            if f["date"]:
                L.append(f"2 DATE {f['date']}")
            if f.get("lieu"):
                L.append(f"2 PLAC {f['lieu']}")
        enfants = sorted(f["enfants"], key=lambda e: annee(personnes[e]["naiss"]) or 9999)
        L += [f"1 CHIL @{ids[e]}@" for e in enfants]
    L.append("0 TRLR")
    chemin.write_text("\n".join(L) + "\n", encoding="utf-8")
    return ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", help="pages enregistrées (.html), dossiers ou .zip")
    ap.add_argument("--sortie", default="export_liste")
    ap.add_argument("--racine", help='personne de départ de l\'arbre, ex. "Jean MARTIN" (défaut : Sosa 1)')
    ap.add_argument("--titre", help="titre de la page HTML")
    ap.add_argument("--fiches", nargs="+", help="fiches individuelles récupérées par recuperer_fiches.js (fichiers, dossiers ou .zip)")
    a = ap.parse_args()

    personnes, arbre, pages = {}, None, 0
    for nom, texte in lire_sources(a.sources):
        m = re.search(r"var gw_basename = '([^']+)'", texte)
        arbre = arbre or (m.group(1) if m else None)
        n0 = len(personnes)
        for cle, affiche, reste, sosa in lire_entrees(texte):
            if cle not in personnes:
                personnes[cle] = analyser(affiche, reste)
                personnes[cle]["sosa"] = sosa
        pages += 1
        print(f"{nom} : {len(personnes) - n0} nouvelles personnes")
    if not personnes:
        sys.exit("Aucune personne trouvée : vérifiez qu'il s'agit bien de pages « Liste de toutes les personnes ».")
    familles, info = construire(personnes)
    print(f"\n{pages} page(s), {len(personnes)} personnes, {len(familles)} familles reconstituées"
          + (f", {info['liens_non_resolus']} filiations non résolues (parents absents des pages ou homonymes)"
             if info["liens_non_resolus"] else ""))

    fiches = None
    if a.fiches:
        from geneanet_fiches import lire_fiches
        fiches = lire_fiches(lire_sources(a.fiches))
        st = appliquer_fiches(personnes, familles, fiches)
        print(f"{len(fiches)} fiches lues, {st['fiches']} reliées à la liste : "
              f"{st['filiations']} filiations ajoutées ou corrigées, {st['unions']} mariages datés ou localisés")

    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    ged, gdb, page = sortie / "arbre.ged", sortie / "genealogie.db", sortie / "arbre.html"
    ids = ecrire_gedcom(personnes, familles, ged, arbre or "geneanet", fiches)
    subprocess.run([sys.executable, str(ICI / "gedcom_to_sqlite.py"), str(ged), str(gdb)], check=True)
    cmd = [sys.executable, str(ICI.parent / "statistiques" / "build_html.py"), str(gdb), str(page),
           "--titre", a.titre or f"Arbre généalogique ({arbre or 'Geneanet'})"]
    if a.racine:
        cands = [c for c, p in personnes.items() if p["cle_nom"] == norm(a.racine)]
        if cands:
            cmd += ["--racine", f"@{ids[cands[0]]}@"]
            if len(cands) > 1:
                print(f"Attention : {len(cands)} personnes nommées « {a.racine} », la première est utilisée.")
        else:
            print(f"« {a.racine} » introuvable dans les pages : racine par défaut.")
    subprocess.run(cmd, check=True)
    print(f"\nTerminé. Ouvrez {page.resolve()}")


if __name__ == "__main__":
    main()
