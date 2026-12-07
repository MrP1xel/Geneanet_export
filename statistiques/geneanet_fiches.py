"""Lecture des fiches individuelles Geneanet récupérées par recuperer_fiches.js.

Chaque fiche donne : naissance, baptême, décès, inhumation (date complète et lieu),
professions et titres, parents (liens exacts), unions (date, lieu, conjoint), notes et sources.
Utilisé par geneanet_liste.py (--fiches) ; peut aussi être lancé seul pour contrôle :
    python geneanet_fiches.py fiches/   -> affiche ce qui a été compris de chaque fiche
"""
from __future__ import annotations

import html
import json
import re
import sys
from urllib.parse import parse_qsl, unquote_plus

MOIS = {"janvier": "JAN", "février": "FEB", "fevrier": "FEB", "mars": "MAR", "avril": "APR", "mai": "MAY",
        "juin": "JUN", "juillet": "JUL", "août": "AUG", "aout": "AUG", "septembre": "SEP", "octobre": "OCT",
        "novembre": "NOV", "décembre": "DEC", "decembre": "DEC"}
_J = r"(?:(1er|\d{1,2})\s+)?"
_M = r"(?:(" + "|".join(MOIS) + r")\s+)?"
DATE_SIMPLE = re.compile(_J + _M + r"(\d{3,4})", re.I)
EVENEMENTS = [  # (expression en début de ligne, balise GEDCOM)
    (r"mort-née?|mort-né\(e\)", "BIRT"), (r"née?|né\(e\)", "BIRT"), (r"baptisée?|baptisé\(e\)|ondoyée?", "BAPM"),
    (r"décédée?|décédé\(e\)|morte?", "DEAT"), (r"inhumée?|inhumé\(e\)", "BURI"), (r"incinérée?", "CREM"),
]
VERBE = re.compile(r"^(" + "|".join(e for e, _ in EVENEMENTS) + r")\b\s*", re.I)


def texte(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>", "\n", fragment)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", t).strip()


def cle_href(href: str) -> str | None:
    q = dict(parse_qsl(html.unescape(href).split("?", 1)[-1], keep_blank_values=True))
    if "n" not in q or "p" not in q or "m" in q:
        return None
    return f"{unquote_plus(q['p'])}.{unquote_plus(q['n'])}.{q.get('oc', '0')}"


def date_fr(t: str) -> tuple[str | None, str]:
    """'le 27 janvier 1623 (vendredi), Annappes…' -> ('27 JAN 1623', 'Annappes…')."""
    t = t.strip(" ,-")
    m = re.match(r"(le|en|vers|avant|après|apres|entre|peut-être|peut-etre|environ|du|avant le|après le)\b\s*", t, re.I)
    if not m:
        return None, t
    mot = m.group(1).lower()
    reste = t[m.end():]

    def une(s):
        d = DATE_SIMPLE.match(s.strip())
        if not d:
            return None, s
        j, mo, a = d.groups()
        parts = [("1" if j == "1er" else j) if j and mo else None, MOIS.get((mo or "").lower()), a]
        return " ".join(x for x in parts if x), s.strip()[d.end():]

    if mot in ("entre", "du"):
        d1, r1 = une(reste)
        m2 = re.match(r"\s*(et|au)\s+", r1)
        d2, r2 = une(r1[m2.end():]) if m2 else (None, r1)
        if d1 and d2:
            date, reste = f"BET {d1} AND {d2}", r2
        else:
            date, reste = d1, r1
    else:
        date, reste = une(reste)
        if date:
            date = {"vers": "ABT ", "environ": "ABT ", "avant": "BEF ", "avant le": "BEF ", "après": "AFT ",
                    "apres": "AFT ", "après le": "AFT ", "peut-être": "EST ", "peut-etre": "EST "}.get(mot, "") + date
    reste = re.sub(r"^\s*\([^)]*\)", "", reste)          # jour de la semaine, calendrier républicain…
    return date, reste.strip(" ,-")


def evenement(ligne: str):
    m = VERBE.match(ligne)
    if not m:
        return None
    mot = m.group(1).lower()
    tag = next(t for e, t in EVENEMENTS if re.fullmatch(e, mot, re.I))
    reste = ligne[m.end():]
    age = None
    ma = re.search(r",?\s*à l'âge de ([^,]+)$", reste)
    if ma:
        age, reste = ma.group(1).strip(), reste[:ma.start()]
    date, reste = date_fr(reste)
    lieu = reste.lstrip("-–, ").strip() or None
    if lieu and lieu.lower().startswith("à "):
        lieu = lieu[2:]
    return {"tag": tag, "date": date, "lieu": lieu, "age": age}


def sections(perso: str):
    """Découpe le contenu de la fiche selon ses titres h2/h3."""
    morceaux = re.split(r"<h[23][^>]*>(.*?)</h[23]>", perso, flags=re.S)
    yield "", morceaux[0]
    for i in range(1, len(morceaux) - 1, 2):
        yield texte(morceaux[i]).lower(), morceaux[i + 1]


def items(fragment: str):
    """<li> de premier niveau d'un fragment (les listes imbriquées restent dans leur parent)."""
    out, prof, debut = [], 0, None
    for m in re.finditer(r"<(/?)(li|ul|ol)\b[^>]*>", fragment):
        ferme, balise = m.group(1) == "/", m.group(2)
        if balise in ("ul", "ol"):
            prof += -1 if ferme else 1
        elif not ferme and prof == 1 and debut is None:
            debut = m.end()
        elif ferme and prof == 1 and debut is not None:
            out.append(fragment[debut:m.start()])
            debut = None
    return out


def analyser_fiche(perso: str, ld: dict | None) -> dict:
    f = {"evenements": [], "professions": [], "titres": [], "parents": [], "unions": [], "notes": [], "sources": []}
    for titre, corps in sections(perso):
        if titre == "":
            for em in re.findall(r"<em>(.*?)</em>", corps, re.S):
                t = texte(em)
                if t and not re.fullmatch(r"\(\d+ enf\.\)", t):
                    f["titres"].append(t)
            ul = re.search(r"<ul>(.*?)</ul>", corps, re.S)
            for li in items(ul.group(0)) if ul else []:
                t = texte(li)
                e = evenement(t)
                if e:
                    f["evenements"].append(e)
                elif t:
                    f["professions"].append(t)
        elif titre.startswith("parent"):
            f["parents"] = [c for c in (cle_href(h) for h in re.findall(r'<a href="([^"]+)"', corps)) if c][:2]
        elif titre.startswith("union") or titre.startswith("mariage"):
            for li in items(corps):
                tete = re.split(r"<ul", li, maxsplit=1)[0]
                lien = re.search(r'avec\s*<a href="([^"]+)"', tete)
                em = re.search(r"<em>(.*?)</em>", tete, re.S)
                date, lieu = date_fr(texte(em.group(1))) if em else (None, "")
                verbe = texte(tete).split(" ", 1)[0].lower()
                f["unions"].append({"conjoint": cle_href(lien.group(1)) if lien else None, "date": date,
                                    "lieu": lieu or None, "marie": verbe.startswith("mari"),
                                    "enfants": [c for c in (cle_href(h) for h in re.findall(r'<a href="([^"]+)"', li[len(tete):])) if c]})
        elif titre.startswith("note"):
            t = texte(corps)
            if t:
                f["notes"].append(t)
        elif titre.startswith("source"):
            lis = items(corps)
            f["sources"] += [texte(x) for x in lis] if lis else [l for l in texte(corps).split("\n") if l.strip()]
    # La version structurée (JSON-LD) complète date et lieu de naissance/décès si besoin.
    if ld:
        for tag, cd, cl in (("BIRT", "birthDate", "birthPlace"), ("DEAT", "deathDate", "deathPlace")):
            e = next((x for x in f["evenements"] if x["tag"] == tag), None)
            lieu = html.unescape(((ld.get(cl) or {}).get("address")) or "") or None
            if not e and (ld.get(cd) or lieu):
                f["evenements"].append({"tag": tag, "date": iso_ged(ld.get(cd)), "lieu": lieu, "age": None})
            elif e:
                e["date"] = e["date"] or iso_ged(ld.get(cd))
                e["lieu"] = e["lieu"] or lieu
    return f


def iso_ged(d: str | None) -> str | None:
    if not d:
        return None
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", d)
    if not m:
        return None
    a, mo, j = m.groups()
    noms = list(dict.fromkeys(MOIS.values()))
    return " ".join(x for x in (str(int(j)) if j else None, noms[int(mo) - 1] if mo else None, a) if x)


ARTICLE = re.compile(r'<article([^>]*)>(.*?)</article>', re.S)


def lire_fiches(textes) -> dict:
    fiches = {}
    for _, t in textes:
        for attrs, corps in ARTICLE.findall(t):
            a = dict(re.findall(r'data-(\w+)="([^"]*)"', attrs))
            if "p" not in a or "n" not in a:
                continue
            cle = f"{html.unescape(a['p'])}.{html.unescape(a['n'])}.{a.get('oc', '0')}"
            ld = None
            m = re.search(r'<pre class="ld">(.*?)</pre>', corps, re.S)
            if m:
                try:
                    ld = json.loads(html.unescape(m.group(1)))
                except ValueError:
                    ld = None
            m = re.search(r'<div class="perso">(.*)</div>', corps, re.S)
            fiches[cle] = analyser_fiche(m.group(1) if m else "", ld)
            fiches[cle]["brut"] = texte(m.group(1)) if m else ""
    return fiches


if __name__ == "__main__":
    from geneanet_liste import lire_sources
    for cle, f in lire_fiches(lire_sources(sys.argv[1:])).items():
        f.pop("brut")
        print(cle, json.dumps(f, ensure_ascii=False, indent=1))
