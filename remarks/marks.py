"""Marks per box from a client's tolerances (data/marks.json): 3 complies, 2 partially, 1 does not comply.

From the team's sheet 'Tolerancia reina sur.xlsx' ('Se mira'). The brand on the box says which level of tolerances
it's packed under (Premium, Cat 1, STD). Each defect has the % where mark 2 starts and the % where mark 1 starts
(8 and 12: under 8 = 3, from 8 to 11.99 = 2, 12 or more = 1; 0 and 0: anything found = 1); the
sums of the quality and of the condition defects get a mark the same way. The comment takes the lowest mark of all
and names the defects with the lowest mark. A defect without a tolerance (odd taste) always gets a 3.
"""
import json
import math
import re
from pathlib import Path

RULES = Path(__file__).parent / "data" / "marks.json"
SUMS = (("Sum QC", "Sum quality", "quality"), ("Sum CD", "Sum cond", "condition"))      # shown, tolerance, defects


def load():
    return json.loads(RULES.read_text(encoding="utf-8"))


def _key(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def rules_for(all_rules, client, product, template_name):
    """The rules for this client and website template, or None. ('Comercial Reina Sur S.L.' is Reina Sur too; a
    paste without its summary has no template name: then the product decides.)"""
    for r in all_rules:
        if _key(r["client"]) not in _key(client):
            continue
        if _key(template_name) == _key(r["template"]) if template_name else _key(product) == _key(r["product"]):
            return r
    return None


def groups_of(report, rules):
    """{defect name (lowercase, as the report writes it): 'quality' | 'condition'}, for the defects in the sums."""
    group = {_key(n): g for g in ("quality", "condition") for n in rules[g]}
    return {c.lower(): group[_key(c)] for c in report.columns if c and _key(c) in group}


def percent(v):
    """0.6 -> '0.6%', 19 -> '19.0%' (the team's sheet writes a comma; they want a dot here)."""
    return f"{math.floor(v * 10 + 0.5 + 1e-9) / 10:.1f}%"


def mark(v, starts):
    """starts: [% where mark 2 starts, % where mark 1 starts], or None (no tolerance)."""
    if v is None or starts is None or v <= 0:
        return 3
    return 1 if v >= starts[1] else 2 if v >= starts[0] else 3


def _ranges(starts):
    two, one = starts
    return " (any is a 1)" if not one else f" (2 from {two}%, 1 from {one}%)"


def _joined(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def compute(report, rules):
    """{"names", "sums", "rows": [{brand, level, known, marks, details, comment, ...}], "notes"}."""
    columns = {_key(c): c for c in report.columns if c}
    names = rules["defects"]
    sums = [s[0] for s in SUMS]
    brands = {_key(b): level for b, level in rules["brands"].items()}
    rows, unknown = [], []
    for box in report.boxes:
        brand = str(box.get(columns.get("brand"), "") or "")
        level = brands.get(_key(brand))
        if not level and (brand or "(no brand)") not in unknown:
            unknown.append(brand or "(no brand)")
        at = rules["levels"].index(level or rules["unknown_brand_level"])
        found = {}
        for n in names:
            v = box.get(columns.get(_key(n)))
            found[n] = float(v) if isinstance(v, (int, float)) else None
        for shown, _, group in SUMS:
            found[shown] = round(sum(found[n] or 0 for n in rules[group]), 6)
        tolerance = {n: (rules["tolerances"].get(n) or [None] * 3)[at] for n in names}
        tolerance.update({shown: rules["tolerances"][key][at] for shown, key, _ in SUMS})
        marks = {n: mark(found[n], tolerance[n]) for n in names + sums}
        lowest, lowest_defect = min(marks.values()), min(marks[n] for n in names)
        comment = rules["comments"][str(lowest)]
        if lowest < 3:
            if lowest_defect < 3:
                named = [f"{n.lower()} {percent(found[n])}" for n in names if marks[n] == lowest_defect]
            else:                                         # only a sum has a tolerance to break: name the sum
                named = [f"{group} defects {percent(found[shown])}" for shown, _, group in SUMS if marks[shown] == lowest]
            comment += _joined(named)
        rows.append({
            "variety": str(box.get(columns.get("variety"), "") or ""), "brand": brand,
            "level": level or rules["unknown_brand_level"], "known": bool(level),
            "marks": [marks[n] for n in names + sums], "lowest": lowest, "comment": comment,
            "details": [("not found" if not found[n] else percent(found[n])) +
                        (" (no tolerance)" if tolerance[n] is None else _ranges(tolerance[n])) for n in names + sums]})
    notes = []
    if unknown:
        notes.append(f"Brand not in the tolerances: {', '.join(unknown)}. Marked with {rules['unknown_brand_level']}: check it.")
    ours = {_key(n) for n in names}
    extra = [n for n, _, k, _ in report.defects if k and _key(n) not in ours]
    if extra:
        notes.append(f"Found in the boxes but not in the tolerances, so without a mark: {', '.join(extra)}.")
    if not all(report.columns):
        notes.append("Some columns have no name yet: if one is a defect, it isn't in these marks.")
    taste = [str(i + 1) for i, b in enumerate(report.boxes) if str(b.get(columns.get("oddtaste"), "")).lower() in ("yes", "si", "sí")]
    if taste:
        notes.append(f"Odd taste is 'Yes' in box {', '.join(taste)}: it has no tolerance, so it doesn't lower the mark.")
    return {"client": rules["client"], "template": rules["template"], "names": names + sums, "sums": sums,
            "rows": rows, "notes": notes}
