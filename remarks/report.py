"""The pasted report -> a clean Report.

The website's page (or the same report pasted into Excel first) comes as a grid of cells. On top, the summary:
pairs of 'Label:' and value ('Business partner:' 'Fresh Pride'). Below, the boxes table: a header row whose
names are often pictures of rotated text, then one row per box. The first columns are the website's
Edit/Copy/Delete links, not data.

The website has two versions. The worldwide/asia one writes the defects as '4.30%' and its column names are
pictures. The europe one (qcnew.dqualitysurvey.com) writes the names as text and the defects as bare numbers
('0,25', nothing when not found), so there the defects are told from the measurements by the column's name.

A cell, as the screen sends it: {"t": text, "img": [{"src", "alt", "title"}], "links": n}.
"""
import re
from dataclasses import dataclass, field

# the website's columns before and after the defects (any other column with percentages is a defect)
ACTIONS = ("edit", "copy", "delete")
NOT_DEFECTS = {"1st cat", "2nd cat", "non standard", "waste", "blush less 50%", "blush 50 - 70%", "blush 50-70%",
               "blush above 70%", "first appearance", "shelf life", "insp.crtns", "insp. crtns"}
# europe version: number columns that are measurements, totals or codes, not defects
MEASURES = re.compile(
    r"(?i)^(photos?|pallet|brix|pressure( \d|$)|firmness|.*weight|count|temp|siz(e|ing)\b|calib|diameter|"
    r"first appearance|colou?r (tone|uniformity)|blush|ca-value|units aff|amount|number|nr\b|marks?$|score|"
    r"shelf life|insp|date|.*\bcode\b|ggn|lot\b|grower|packaging|packing (code|date)|product|variety|brand|"
    r"category|acid|dry matter|remarks|1st cat|2nd cat|non standard|waste)")
# the names the website uses: a picture read with OCR is snapped to the closest one
KNOWN_COLUMNS = [
    "Edit", "Copy", "Delete", "Product", "Variety", "Brand", "Category", "Packaging", "Count", "Temperature",
    "Weight 1", "Weight 2", "First appearance", "Brix 1", "Brix 2", "Pressure 1", "Pressure 2", "Blush less 50%",
    "Blush 50 - 70%", "Blush above 70%", "Bruises", "Dehydration", "Open injuries", "Skin defects", "Sunburn",
    "Bitterpit", "Decay", "Lenticel", "1st cat", "2nd cat", "Non standard", "Waste", "Remarks", "Shelf life",
    "Insp.Crtns", "Deformed", "Handling damages", "Packing damages", "Mechanical damages", "Russeting", "Scab",
    "Oily skin", "Lack of colour", "Low temperature damages", "Mould on blossom end", "Mould on stem", "Scald",
    "Watercore", "Cracking", "Bulls eye", "Under colour", "Undersize", "Dust", "Misshapen", "Frost damage",
    "Shriveling", "Insect damages", "Internal breakdown", "Freezing damage", "Mould", "Size", "Colour",
]


@dataclass
class Report:
    summary: dict = field(default_factory=dict)       # 'Business partner' -> 'Fresh Pride'
    columns: list = field(default_factory=list)       # the boxes table's column names (None: not known yet)
    boxes: list = field(default_factory=list)         # one dict per box: column name -> value
    raw: list = field(default_factory=list)           # the boxes' cells as pasted (for columns named later)
    pictures: list = field(default_factory=list)      # per column: the header cell's pictures (to read them)
    problems: list = field(default_factory=list)
    text_names: bool = False                          # the column names came as text (europe version)

    @property
    def template_name(self):
        return self.summary.get("Template name", "")

    def column_values(self, name):
        return [b.get(name) for b in self.boxes]

    def first(self, name):
        return next((v for v in self.column_values(name) if v not in (None, "")), "")

    @property
    def defects(self):
        """[(name, average over the boxes where it was found, boxes with it, average over all boxes)]."""
        out = []
        for name in self.columns:
            if not name or name.lower() in NOT_DEFECTS:
                continue
            values = self.column_values(name)
            if not any(isinstance(v, Percent) for v in values):
                continue
            found = [float(v) for v in values if isinstance(v, Percent) and float(v) > 0]
            total = sum(float(v) for v in values if isinstance(v, Percent))
            out.append((name, sum(found) / len(found) if found else 0.0, len(found), total / max(len(values), 1)))
        return out


class Percent(float):
    """A value the report writes as a percentage ('4.30%' -> 4.3)."""


def clean(text):
    text = str(text or "").replace("\xa0", " ").replace("\ufffdC", "°C")      # (europe: 'Temperature: 0.4\ufffdC')
    return re.sub(r"\s+", " ", text).strip()


def value(text):
    """'4.30%' -> Percent(4.3), '17850' -> 17850, '2.3' -> 2.3, '-' -> '', the rest as text."""
    t = clean(text)
    if t in ("-", "—"):
        return ""
    m = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)\s*%", t)
    if m:
        return Percent(float(m[1].replace(",", ".")))
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if re.fullmatch(r"-?\d+[.,]\d+", t):
        return float(t.replace(",", "."))
    return t


def is_link(cell):
    t = clean(cell.get("t"))
    return not t or t.lower().startswith(("http://", "https://")) or t.lower() in ACTIONS


def read(grid, names=None, layouts=None):
    """grid: rows of cells as the screen sends them. names(cell) -> a column name read from the header cell's
    pictures (or None). layouts: {template name: what earlier pastes of it showed} (see `match_layout`)."""
    report = Report()
    rows = [[c if isinstance(c, dict) else {"t": c} for c in row] for row in grid]

    # the summary: 'Label:' followed by its value, anywhere above the table
    header_at = None
    for i, row in enumerate(rows):
        if _looks_like_header(row):
            header_at = i
            break
        for j, cell in enumerate(row):
            t = clean(cell.get("t"))
            if t.endswith(":") and len(t) > 1:
                label = t[:-1].strip()
                v = clean(row[j + 1].get("t")) if j + 1 < len(row) else ""
                if label and label != "-" and not v.endswith(":"):
                    report.summary[label] = "" if v in ("-", "—") else v
                elif label and label != "-":
                    report.summary[label] = ""
    if header_at is None:                                 # no header row: the first row with several values
        header_at = next((i for i, r in enumerate(rows) if sum(1 for c in r if not is_link(c)) >= 5), None)
        if header_at is None:
            report.problems.append("no boxes table found in what was pasted")
            return report
        header_at -= 1                                    # (the header row is missing: all rows are boxes)
        header = []
    else:
        header = rows[header_at]

    body = [r for r in rows[header_at + 1:] if sum(1 for c in r if not is_link(c)) >= 3]
    # the header's names: its text, or what its pictures say
    columns = []
    for cell in header:
        t = clean(cell.get("t"))
        name = None
        if t and not t.startswith("#") and not t.lower().startswith("http"):
            known = snap(t)                       # the website's capitals, but its spelling as written
            name = known if known and known.lower() == t.lower() else t
        elif names and cell.get("img"):
            name = names(cell)
        columns.append(name)
    pictures = [cell.get("img") or [] for cell in header]
    written = [t for t in (clean(c.get("t")) for c in header) if t and not t.startswith("#")]
    report.text_names = len(written) >= 0.5 * max(len(header), 1)

    # line the header up with the boxes: drop the Edit/Copy/Delete columns (links, icons) on both sides
    while columns and (columns[0] is None or columns[0].lower() in ACTIONS) and _all_links(body, 0, len(columns)):
        columns.pop(0)
        pictures.pop(0)
        body = [r[1:] if len(r) > len(columns) else r for r in body]
    body = [_drop_leading_links(r, len(columns)) for r in body]
    width = max([len(columns)] + [len(r) for r in body])
    columns += [None] * (width - len(columns))
    pictures += [[]] * (width - len(pictures))

    report.raw = [[clean(c.get("t")) for c in r] + [""] * (width - len(r)) for r in body]
    # names still missing (Excel turns the pictures into #VALUE!, a picture that can't be read) or cut short
    # ('Dry stem (slight mo'): from the columns earlier pastes of this website template showed
    memory = (layouts or {}).get(report.template_name)
    if memory:
        columns, fitted = match_layout(columns, report.raw, memory)
        if not fitted and not all(columns):
            report.problems.append("these columns don't match any earlier paste of this template: paste straight "
                                   "from the website to read the names, or type them in")
    report.columns, report.pictures = columns, pictures
    fill(report)
    return report


# ---------------------------------------------------------------- the columns earlier pastes showed

def kind(v):
    """What a cell holds, to tell columns apart without their names: '%', 'text', or a number with how many
    digits it has before the point ('num:5' for a packing code 87302, 'num:7' for a pallet id; None: empty)."""
    if v in ("", None):
        return None
    if isinstance(v, Percent):
        return "%"
    if isinstance(v, (int, float)):
        return f"num:{len(str(int(abs(v))))}"
    return "text"


def column_kinds(raw, i):
    return {k for k in (kind(value(r[i])) for r in raw if i < len(r)) if k}


def memory_of(kept):
    """A template's memory: {"lists": [column names as each paste showed them], "kinds": {name: [kinds]}}.
    (Older versions kept a single list.)"""
    if isinstance(kept, list):
        return {"lists": [kept], "kinds": {}}
    return {"lists": [list(x) for x in kept.get("lists", [])],
            "kinds": {k: list(v) for k, v in kept.get("kinds", {}).items()}}


def learn(kept, columns, raw):
    """The memory with one more paste whose names are all known. The website only shows the columns that have
    a value, so each paste can show a different set of the template's columns: every set is kept."""
    memory = memory_of(kept or {"lists": [], "kinds": {}})
    columns = list(columns)
    memory["lists"] = [x for x in memory["lists"] if not _within(x, columns)]      # a fuller set replaces it
    if not any(_within(columns, x) for x in memory["lists"]):
        memory["lists"].append(columns)
    memory["lists"] = memory["lists"][-30:]
    for i, name in enumerate(columns):
        memory["kinds"][name] = sorted(set(memory["kinds"].get(name, [])) | column_kinds(raw, i))
    return memory


def merge(a, b):
    """Two memories of the same template together (everyone's and this PC's)."""
    a, b = memory_of(a), memory_of(b)
    for columns in b["lists"]:
        if not any(_within(columns, x) for x in a["lists"]):
            a["lists"] = [x for x in a["lists"] if not _within(x, columns)] + [columns]
    for name, kinds in b["kinds"].items():
        a["kinds"][name] = sorted(set(a["kinds"].get(name, [])) | set(kinds))
    return a


def _within(small, big):
    """All of `small`'s names appear in `big`, in the same order."""
    it = iter(big)
    return all(any(n == m for m in it) for n in small)


def _fits(read, kept):
    """A name read from a picture and a remembered one are the same: the picture may be cut short."""
    a, b = read.lower().rstrip(" .…"), kept.lower()
    return a == b or b.startswith(a)


def _may_hold(name, kinds, memory, digits=True):
    """Can a column named `name` hold values of these kinds? From what it held before (with `digits`, numbers of
    the same size too), or (not known yet) from its name: a measurement or a code holds numbers or text, a defect
    holds percentages or text ('No')."""
    if not kinds:
        return True
    seen = memory["kinds"].get(name)
    if not digits:
        kinds, seen = {k.split(":")[0] for k in kinds}, seen and {k.split(":")[0] for k in seen}
    if seen:
        return kinds <= set(seen)
    if name.lower() in NOT_DEFECTS or MEASURES.match(name):
        return "%" not in kinds
    return not any(k.startswith("num") for k in kinds)


def match_layout(columns, raw, kept):
    """Names for the pasted columns from the columns earlier pastes showed: each earlier set may be missing some
    columns here (no value in any box), never adds or reorders them. A name is given only when every way of
    lining the paste up with what was seen agrees on it, so a column that could be one of several stays unnamed
    (to read from its picture or type in). Names read from the pictures stay, completed if they were cut short.
    Returns (columns, whether any earlier set fits)."""
    memory = memory_of(kept)
    named, fitted = _match(columns, raw, memory, digits=True)
    if not fitted:                                    # numbers of a size not seen before (a 10.2 °C): by kind only
        named, fitted = _match(columns, raw, memory, digits=False)
    return named, fitted


def _match(columns, raw, memory, digits):
    n = len(columns)
    kinds = [column_kinds(raw, i) for i in range(n)]
    options = [set() for _ in range(n)]
    fitted = False
    for names in memory["lists"]:
        m = len(names)
        if m < n:
            continue
        ok = [[_may_hold(names[j], kinds[i], memory, digits) and (not columns[i] or _fits(columns[i], names[j]))
               for j in range(m)] for i in range(n)]
        before = [[False] * m for _ in range(n)]             # column i can be names[j], with all before it placed
        for i in range(n):
            reachable = i == 0
            for j in range(m):
                before[i][j] = ok[i][j] and reachable
                reachable = reachable or (i > 0 and before[i - 1][j])
        after = [[False] * m for _ in range(n)]               # ... and all after it placed too
        for i in range(n - 1, -1, -1):
            reachable = i == n - 1
            for j in range(m - 1, -1, -1):
                after[i][j] = ok[i][j] and reachable
                reachable = reachable or (i < n - 1 and after[i + 1][j])
        if n and not any(before[n - 1]):
            continue
        fitted = True
        for i in range(n):
            options[i] |= {names[j] for j in range(m) if before[i][j] and after[i][j]}
    named = []
    for c, found in zip(columns, options):
        named.append(next(iter(found)) if len(found) == 1 else c)
    return named, fitted


def fill(report):
    """The boxes from the raw cells and the column names (again after a name is typed in)."""
    report.boxes = []
    bare = _bare_defects(report)
    for raw in report.raw:
        box = {}
        for i, (name, text) in enumerate(zip(report.columns, raw)):
            if name:
                v = value(text)
                box[name] = Percent(v or 0) if i in bare else v        # nothing written: not found, 0%
        report.boxes.append(box)
    missing = sum(1 for c in report.columns if not c)
    report.problems = [p for p in report.problems if "column name" not in p]
    if missing:
        report.problems.append(f"{missing} column name{'s' if missing > 1 else ''} couldn't be read: type them in")


def _bare_defects(report):
    """The columns (by position) that are defects written without their %, as the europe version does."""
    if not report.text_names:
        return set()
    columns = [[value(raw[i]) for raw in report.raw] for i in range(len(report.columns))]
    if sum(1 for c in columns if any(isinstance(v, Percent) for v in c)) > 1:
        return set()                                      # this report does write the %
    out = set()
    for i, (name, values) in enumerate(zip(report.columns, columns)):
        found = [v for v in values if v != ""]
        if (name and found and not MEASURES.match(name)
                and all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in found)):
            out.add(i)
    return out


def snap(text):
    """A column name as the website writes it ('bruises' -> 'Bruises'), or None if it isn't one we know."""
    key = re.sub(r"[^a-z0-9%]", "", text.lower())
    for name in KNOWN_COLUMNS:
        if re.sub(r"[^a-z0-9%]", "", name.lower()) == key:
            return name
    return None


def _looks_like_header(row):
    texts = [clean(c.get("t")).lower() for c in row]
    pictures = sum(1 for c in row if c.get("img") and not clean(c.get("t")))
    known = sum(1 for t in texts if snap(t))
    return known >= 4 or pictures >= 5 or sum(1 for t in texts if t in ("#value!", "#¡valor!")) >= 5


def _all_links(body, j, width):
    return all(j < len(r) and is_link(r[j]) for r in body if len(r) >= width) if body else True


def _drop_leading_links(row, width):
    """Box rows that have more leading link cells than the header (Excel splits the website's arrows)."""
    row = list(row)
    while len(row) > width and is_link(row[0]):
        row.pop(0)
    return row
