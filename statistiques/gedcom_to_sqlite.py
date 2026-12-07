#!/usr/bin/env python3
"""Convertit un export GEDCOM (Geneanet, Heredis, etc.) en base SQLite.

Usage : python3 gedcom_to_sqlite.py mon_arbre.ged genealogie.db
Toutes les données sont conservées : les tables structurées reprennent
individus, familles, événements, lieux, notes, sources, médias, et la table
raw_records garde le texte GEDCOM brut de chaque enregistrement.
"""
import re
import sqlite3
import sys

MONTHS = {m: i + 1 for i, m in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
FRENCH_MONTHS = {m: i + 1 for i, m in enumerate(
    "VEND BRUM FRIM NIVO PLUV VENT GERM FLOR PRAI MESS THER FRUC COMP".split())}

EVENT_LABELS = {
    "BIRT": "Naissance", "CHR": "Baptême", "BAPM": "Baptême", "DEAT": "Décès",
    "BURI": "Inhumation", "CREM": "Crémation", "MARR": "Mariage",
    "MARB": "Publication des bans", "MARC": "Contrat de mariage",
    "ENGA": "Fiançailles", "DIV": "Divorce", "DIVF": "Dépôt de divorce",
    "ANUL": "Annulation", "OCCU": "Profession", "RESI": "Résidence",
    "EDUC": "Études", "GRAD": "Diplôme", "RETI": "Retraite", "EMIG": "Émigration",
    "IMMI": "Immigration", "NATU": "Naturalisation", "CENS": "Recensement",
    "PROB": "Succession", "WILL": "Testament", "CONF": "Confirmation",
    "FCOM": "Première communion", "ADOP": "Adoption", "MILI": "Service militaire",
    "TITL": "Titre", "RELI": "Religion", "NATI": "Nationalité", "EVEN": "Événement",
    "FACT": "Fait", "DSCR": "Description", "EVENT": "Événement",
}
INDI_EVENTS = set(EVENT_LABELS) - {"MARR", "MARB", "MARC", "ENGA", "DIV", "DIVF", "ANUL"}
FAM_EVENTS = {"MARR", "MARB", "MARC", "ENGA", "DIV", "DIVF", "ANUL", "EVEN", "RESI", "CENS"}

SCHEMA = """
CREATE TABLE individuals (
  id TEXT PRIMARY KEY, given_names TEXT, surname TEXT, full_name TEXT,
  sex TEXT, nickname TEXT, name_prefix TEXT, name_suffix TEXT,
  occupation TEXT, famc TEXT, sosa INTEGER, changed TEXT);
CREATE TABLE alt_names (individual_id TEXT, given_names TEXT, surname TEXT, type TEXT);
CREATE TABLE families (id TEXT PRIMARY KEY, husband_id TEXT, wife_id TEXT, changed TEXT);
CREATE TABLE children (family_id TEXT, child_id TEXT, position INTEGER, pedigree TEXT,
  PRIMARY KEY (family_id, child_id));
CREATE TABLE places (id INTEGER PRIMARY KEY, name TEXT UNIQUE, city TEXT, postal_code TEXT,
  department TEXT, region TEXT, country TEXT, latitude REAL, longitude REAL);
CREATE TABLE events (id INTEGER PRIMARY KEY, owner_type TEXT, owner_id TEXT, tag TEXT,
  label TEXT, type TEXT, value TEXT, date_raw TEXT, date_qualifier TEXT, year INTEGER,
  month INTEGER, day INTEGER, year_end INTEGER, place_id INTEGER REFERENCES places(id),
  age TEXT, cause TEXT, is_primary INTEGER DEFAULT 0);
CREATE TABLE notes (id INTEGER PRIMARY KEY, xref TEXT, owner_type TEXT, owner_id TEXT,
  event_id INTEGER, text TEXT);
CREATE TABLE sources (id TEXT PRIMARY KEY, title TEXT, author TEXT, publication TEXT,
  abbreviation TEXT, text TEXT);
CREATE TABLE citations (id INTEGER PRIMARY KEY, owner_type TEXT, owner_id TEXT,
  event_id INTEGER, source_id TEXT, page TEXT, text TEXT);
CREATE TABLE media (id INTEGER PRIMARY KEY, xref TEXT, owner_type TEXT, owner_id TEXT,
  file TEXT, format TEXT, title TEXT);
CREATE TABLE associations (individual_id TEXT, associate_id TEXT, relation TEXT);
CREATE TABLE raw_records (xref TEXT, type TEXT, gedcom TEXT);
CREATE TABLE header (key TEXT, value TEXT);
CREATE INDEX ix_events_owner ON events(owner_type, owner_id);
CREATE INDEX ix_children_child ON children(child_id);
CREATE INDEX ix_ind_surname ON individuals(surname);

CREATE VIEW v_individuals AS
SELECT i.*,
  b.date_raw AS birth_date, b.year AS birth_year, bp.name AS birth_place,
  d.date_raw AS death_date, d.year AS death_year, dp.name AS death_place,
  CASE WHEN b.year IS NOT NULL AND d.year IS NOT NULL THEN d.year - b.year END AS age_at_death
FROM individuals i
LEFT JOIN events b ON b.id = (SELECT id FROM events WHERE owner_type='INDI' AND owner_id=i.id
  AND tag IN ('BIRT','CHR','BAPM') ORDER BY tag='BIRT' DESC, year IS NULL, id LIMIT 1)
LEFT JOIN places bp ON bp.id = b.place_id
LEFT JOIN events d ON d.id = (SELECT id FROM events WHERE owner_type='INDI' AND owner_id=i.id
  AND tag IN ('DEAT','BURI') ORDER BY tag='DEAT' DESC, year IS NULL, id LIMIT 1)
LEFT JOIN places dp ON dp.id = d.place_id;

CREATE VIEW v_families AS
SELECT f.id, f.husband_id, h.full_name AS husband, f.wife_id, w.full_name AS wife,
  m.date_raw AS marriage_date, m.year AS marriage_year, mp.name AS marriage_place,
  (SELECT COUNT(*) FROM children c WHERE c.family_id = f.id) AS nb_children
FROM families f
LEFT JOIN individuals h ON h.id = f.husband_id
LEFT JOIN individuals w ON w.id = f.wife_id
LEFT JOIN events m ON m.id = (SELECT id FROM events WHERE owner_type='FAM' AND owner_id=f.id
  AND tag='MARR' ORDER BY id LIMIT 1)
LEFT JOIN places mp ON mp.id = m.place_id;
"""


class Node:
    __slots__ = ("level", "xref", "tag", "value", "children", "line")

    def __init__(self, level, xref, tag, value, line):
        self.level, self.xref, self.tag, self.value = level, xref, tag, value
        self.children, self.line = [], line

    def first(self, tag):
        for c in self.children:
            if c.tag == tag:
                return c
        return None

    def val(self, tag, default=None):
        c = self.first(tag)
        return c.value if c is not None and c.value != "" else default

    def all(self, tag):
        return [c for c in self.children if c.tag == tag]

    def text(self):
        """Valeur avec ses CONC/CONT."""
        out = self.value or ""
        for c in self.children:
            if c.tag == "CONC":
                out += c.value or ""
            elif c.tag == "CONT":
                out += "\n" + (c.value or "")
        return out

    def raw(self):
        lines = [self.line]
        for c in self.children:
            lines.append(c.raw())
        return "\n".join(lines)


def read_text(path):
    data = open(path, "rb").read()
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    head = data[:3000].decode("latin-1")
    m = re.search(r"1 CHAR (\S+)", head)
    charset = (m.group(1).upper() if m else "UTF-8")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if charset in ("ANSI", "WINDOWS-1252", "CP1252", "IBMPC", "ANSEL"):
        return data.decode("cp1252", errors="replace")
    return data.decode("latin-1")


LINE_RE = re.compile(r"^\s*(\d+)\s+(?:(@[^@]+@)\s+)?(\S+)(?:\s(.*))?$")


def parse(text):
    roots, stack = [], []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        m = LINE_RE.match(raw)
        if not m:  # ligne cassée : on la rattache comme suite de texte
            if stack:
                stack[-1].value = (stack[-1].value or "") + "\n" + raw
            continue
        level = int(m.group(1))
        node = Node(level, m.group(2), m.group(3).upper(), m.group(4) or "", raw.rstrip())
        while stack and stack[-1].level >= level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def parse_date(raw):
    """Retourne (qualificatif, année, mois, jour, année_fin)."""
    if not raw:
        return None, None, None, None, None
    s = raw.upper().strip()
    qual = None
    french = "@#DFRENCH R@" in s
    s = re.sub(r"@#D[^@]*@", "", s).strip()
    for q in ("ABT", "EST", "CAL", "BEF", "AFT", "BET", "FROM", "TO", "INT"):
        if s.startswith(q + " ") or s == q:
            qual = q
            break
    def one(part):
        toks = re.findall(r"[A-Z]+|\d+", part)
        y = mo = d = None
        nums = [t for t in toks if t.isdigit()]
        for t in toks:
            if t in MONTHS and not french:
                mo = MONTHS[t]
            elif t in FRENCH_MONTHS and french:
                mo = FRENCH_MONTHS[t]
        if nums:
            y = int(nums[-1])
            if len(nums) >= 2 and mo:
                d = int(nums[0])
        if french and y is not None and y < 30:
            # an de la République -> année grégorienne (approx.)
            y = y + 1791 + (1 if mo and mo >= 4 else 0)
            mo = d = None
        return y, mo, d
    year_end = None
    m = re.match(r"(?:BET|FROM)\s+(.*?)\s+(?:AND|TO)\s+(.*)", s)
    if m:
        y, mo, d = one(m.group(1))
        year_end = one(m.group(2))[0]
    else:
        s2 = re.sub(r"^(ABT|EST|CAL|BEF|AFT|BET|FROM|TO|INT)\s+", "", s)
        s2 = re.sub(r"\(.*\)", "", s2)
        y, mo, d = one(s2)
    if y is not None and not (500 <= y <= 2200):
        y = None
    return qual, y, mo, d, year_end


class Importer:
    def __init__(self, db):
        self.db = db
        self.place_ids = {}

    def place(self, node):
        if node is None or not node.value:
            return None
        name = node.text().strip()
        if name in self.place_ids:
            pid = self.place_ids[name]
        else:
            parts = [p.strip() for p in name.split(",")]
            parts += [""] * (5 - len(parts))
            # Format Geneanet habituel : Ville, Code postal, Département, Région, Pays
            if len(name.split(",")) >= 5:
                city, postal, dept, region, country = parts[:5]
            else:
                raw = [p for p in name.split(",")]
                raw = [p.strip() for p in raw]
                city = raw[0]
                postal = next((p for p in raw[1:] if re.fullmatch(r"\d{4,5}", p)), "")
                rest = [p for p in raw[1:] if p and p != postal]
                dept = rest[0] if len(rest) >= 1 else ""
                region = rest[1] if len(rest) >= 3 else ""
                country = rest[-1] if len(rest) >= 2 else ""
            cur = self.db.execute(
                "INSERT INTO places(name, city, postal_code, department, region, country)"
                " VALUES (?,?,?,?,?,?)",
                (name, city or None, postal or None, dept or None, region or None, country or None))
            pid = cur.lastrowid
            self.place_ids[name] = pid
        mp = node.first("MAP")
        if mp is not None:
            def coord(v):
                if not v:
                    return None
                v = v.strip()
                sign = -1 if v[0] in "SW" else 1
                try:
                    return sign * float(v.lstrip("NSEW"))
                except ValueError:
                    return None
            self.db.execute("UPDATE places SET latitude=?, longitude=? WHERE id=?",
                            (coord(mp.val("LATI")), coord(mp.val("LONG")), pid))
        return pid

    def sub_records(self, node, owner_type, owner_id, event_id=None):
        for n in node.all("NOTE"):
            if n.value.startswith("@") and n.value.endswith("@") and not n.children:
                self.db.execute("INSERT INTO notes(xref, owner_type, owner_id, event_id)"
                                " VALUES (?,?,?,?)", (n.value, owner_type, owner_id, event_id))
            else:
                self.db.execute("INSERT INTO notes(owner_type, owner_id, event_id, text)"
                                " VALUES (?,?,?,?)", (owner_type, owner_id, event_id, n.text()))
        for s in node.all("SOUR"):
            if s.value.startswith("@"):
                data = s.first("DATA")
                txt = data.first("TEXT").text() if data is not None and data.first("TEXT") else None
                self.db.execute("INSERT INTO citations(owner_type, owner_id, event_id, source_id,"
                                " page, text) VALUES (?,?,?,?,?,?)",
                                (owner_type, owner_id, event_id, s.value, s.val("PAGE"), txt))
            else:
                self.db.execute("INSERT INTO citations(owner_type, owner_id, event_id, text)"
                                " VALUES (?,?,?,?)", (owner_type, owner_id, event_id, s.text()))
        for o in node.all("OBJE"):
            if o.value.startswith("@"):
                self.db.execute("INSERT INTO media(xref, owner_type, owner_id) VALUES (?,?,?)",
                                (o.value, owner_type, owner_id))
            else:
                f = o.first("FILE")
                self.db.execute("INSERT INTO media(owner_type, owner_id, file, format, title)"
                                " VALUES (?,?,?,?,?)",
                                (owner_type, owner_id, f.value if f else None,
                                 o.val("FORM") or (f.val("FORM") if f else None),
                                 o.val("TITL") or (f.val("TITL") if f else None)))

    def event(self, node, owner_type, owner_id):
        date_raw = node.val("DATE")
        qual, y, mo, d, ye = parse_date(date_raw)
        value = node.text().strip() if node.tag in ("OCCU", "TITL", "RELI", "NATI", "DSCR",
                                                     "EDUC", "FACT", "RESI") else None
        if node.tag in ("BIRT", "DEAT", "MARR", "CHR", "BURI") and node.value not in ("", "Y"):
            value = node.value
        cur = self.db.execute(
            "INSERT INTO events(owner_type, owner_id, tag, label, type, value, date_raw,"
            " date_qualifier, year, month, day, year_end, place_id, age, cause)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (owner_type, owner_id, node.tag, EVENT_LABELS.get(node.tag, node.tag),
             node.val("TYPE"), value, date_raw, qual, y, mo, d, ye,
             self.place(node.first("PLAC")), node.val("AGE"), node.val("CAUS")))
        self.sub_records(node, owner_type, owner_id, cur.lastrowid)

    def indi(self, r):
        names = r.all("NAME")
        given = surname = full = nick = npfx = nsfx = None
        for i, n in enumerate(names):
            v = n.value or ""
            m = re.match(r"^(.*?)/(.*?)/(.*)$", v)
            g = (n.val("GIVN") or (m.group(1) if m else v)).strip() or None
            s = (n.val("SURN") or (m.group(2) if m else "")).strip() or None
            if i == 0:
                given, surname = g, s
                full = " ".join(x for x in (g, s) if x) or None
                nick, npfx, nsfx = n.val("NICK"), n.val("NPFX"), n.val("NSFX")
            else:
                self.db.execute("INSERT INTO alt_names VALUES (?,?,?,?)",
                                (r.xref, g, s, n.val("TYPE")))
        occs = [o.text().strip() for o in r.all("OCCU") if o.value]
        famc = r.first("FAMC")
        sosa = None
        for tag in ("_SOSA", "SOSA"):
            v = r.val(tag)
            if v and v.strip().isdigit():
                sosa = int(v.strip())
        changed = r.first("CHAN")
        self.db.execute(
            "INSERT INTO individuals VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (r.xref, given, surname, full, (r.val("SEX") or "U")[:1].upper(), nick, npfx,
             nsfx, ", ".join(dict.fromkeys(occs)) or None, famc.value if famc else None,
             sosa, changed.val("DATE") if changed else None))
        for c in r.children:
            if c.tag in INDI_EVENTS or (c.tag.startswith("_") and c.first("DATE")):
                self.event(c, "INDI", r.xref)
            elif c.tag == "ASSO":
                self.db.execute("INSERT INTO associations VALUES (?,?,?)",
                                (r.xref, c.value, c.val("RELA")))
        self.sub_records(r, "INDI", r.xref)

    def fam(self, r):
        changed = r.first("CHAN")
        self.db.execute("INSERT INTO families VALUES (?,?,?,?)",
                        (r.xref, r.val("HUSB"), r.val("WIFE"),
                         changed.val("DATE") if changed else None))
        for i, c in enumerate(r.all("CHIL")):
            self.db.execute("INSERT OR IGNORE INTO children VALUES (?,?,?,?)",
                            (r.xref, c.value, i + 1, c.val("_FREL") or c.val("PEDI")))
        for c in r.children:
            if c.tag in FAM_EVENTS:
                self.event(c, "FAM", r.xref)
        self.sub_records(r, "FAM", r.xref)

    def run(self, roots):
        for r in roots:
            if r.tag == "HEAD":
                for c in r.children:
                    self.db.execute("INSERT INTO header VALUES (?,?)", (c.tag, c.text()))
                    for cc in c.children:
                        self.db.execute("INSERT INTO header VALUES (?,?)",
                                        (c.tag + "." + cc.tag, cc.text()))
                continue
            if r.tag == "TRLR":
                continue
            self.db.execute("INSERT INTO raw_records VALUES (?,?,?)", (r.xref, r.tag, r.raw()))
            if r.tag == "INDI":
                self.indi(r)
            elif r.tag == "FAM":
                self.fam(r)
            elif r.tag == "NOTE":
                self.db.execute("INSERT INTO notes(xref, text) VALUES (?,?)", (r.xref, r.text()))
            elif r.tag == "SOUR":
                self.db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?)",
                                (r.xref, r.val("TITL") and r.first("TITL").text(),
                                 r.val("AUTH") and r.first("AUTH").text(),
                                 r.val("PUBL") and r.first("PUBL").text(),
                                 r.val("ABBR"),
                                 r.val("TEXT") and r.first("TEXT").text()))
            elif r.tag == "OBJE":
                f = r.first("FILE")
                self.db.execute("INSERT INTO media(xref, file, format, title) VALUES (?,?,?,?)",
                                (r.xref, f.value if f else None,
                                 r.val("FORM") or (f.val("FORM") if f else None),
                                 r.val("TITL") or (f.val("TITL") if f else None)))
        # Résout les notes référencées (@N1@) vers leur texte
        self.db.execute("""UPDATE notes SET text = (SELECT n2.text FROM notes n2
            WHERE n2.xref = notes.xref AND n2.owner_type IS NULL)
            WHERE owner_type IS NOT NULL AND text IS NULL AND xref IS NOT NULL""")
        # Profession principale depuis les événements si absente
        self.db.execute("""UPDATE individuals SET occupation = (SELECT group_concat(value, ', ')
            FROM events e WHERE e.owner_type='INDI' AND e.owner_id=individuals.id AND e.tag='OCCU')
            WHERE occupation IS NULL""")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    import os
    if os.path.exists(dst):
        os.remove(dst)
    db = sqlite3.connect(dst)
    db.executescript(SCHEMA)
    Importer(db).run(parse(read_text(src)))
    db.commit()
    for t in ("individuals", "families", "events", "places", "notes", "sources", "media"):
        print(f"{t:12s} {db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")
    db.close()


if __name__ == "__main__":
    main()
