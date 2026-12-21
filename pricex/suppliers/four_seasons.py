"""Four Seasons Fruit Supply: WhatsApp message, or the pdf price list.

    *Mango Kent 4kg BR:*
    Size 6 €4
    *Garlic CN 10kg NW 20x500gr:*
    50+ €23.50

The pdf ("WE OFFER YOU TODAY 21-12-2026"): a line per size, its price on the line below
("Expected", "P.O.R.": no price, left out).

                               Country
    Product                    of origin  Weight   Sizes          Brand      cpp
    Cherry - Lapins - By Air   AR         2,5 KG   JJ 28-30mm     Delfina    224
                                                                                   € 24,00
    Garlic Normal White "Custom Cleared" CN 10 KG 20x500gr / 50+  Sufresh    100
"""
import re

from .. import normalize as N
from ..base import Supplier, register
from ._common import clean, clean_size, describe
from ._pdf import Columns

PDF_COLUMNS = ["Product", "of origin", "Weight", "Sizes", "Brand", "cpp"]
WORD_SIZES = {"small": "S", "medium": "M", "large": "L", "extra large": "XL", "large 1": "L1", "large 2": "L2"}


@register
class FourSeasons(Supplier):
    name = "Four Seasons"
    final_file = "Four Seasons Fruit Supply.xlsx"
    match_names = ["four seasons", "fourseasons"]
    match_text = ["four seasons", "fourseasons", "fsfs.nl"]
    layout_hints = [r"all prices are fot barendrecht", r"^\*[^*\n]+:\*\s*$", r"product of origin weight sizes brand cpp"]
    file_types = (".txt", ".pdf")
    origin_style = "name"
    default_packaging = ""

    def parse(self, doc):
        if doc.kind == "pdf":
            return self.parse_pdf(doc)
        rows, head = [], None
        for raw in doc.text.splitlines():
            line = clean(raw)
            if not line:
                continue
            if raw.strip().startswith("*") and line.endswith(":"):
                head = describe(line.rstrip(":").replace(" NW", " "))
                head["detail"] = head["pack"]
                if re.search(r"(?i)\bloose\b", head["variety"]):
                    head["detail"] = "Loose"
                    head["variety"] = re.sub(r"(?i)\s*\bloose\b", "", head["variety"]).strip()
                continue
            m = re.match(r"(.*?)\s*€\s*(\d+(?:[.,]\d+)?)", line)
            if not (head and m):
                continue
            size, detail = clean_size(m[1]), head["detail"]
            pack = N.pack_detail(size)
            weight = head["weight"]
            if pack:                                   # "10x1kg" is a pack, not a size
                size, detail = "N/S", pack
                weight = weight or N.parse_weight(pack)
            rows.append(self.row(
                specie=head["species"] or head["variety"], variety=head["variety"],
                origin=head["origin"], size=size, weight=weight,
                price=N.parse_price("€" + m[2]), detail=detail))
        return rows

    def parse_pdf(self, doc):
        rows, cols, last = [], None, None
        for line in doc.lines:
            low = line.text.lower()
            if "of origin" in low and "cpp" in low:
                cols = Columns.from_header(line, PDF_COLUMNS)
                continue
            if cols is None:
                continue
            m = re.fullmatch(r"€\s*(\d+(?:[.,]\d+)?)", line.text.strip())
            if m:
                if last:
                    rows.append(self.row(**last, price=N.parse_price("€" + m[1])))
                last = None
                continue
            last = None
            c = cols.split(line)
            if not (c.get("Product") and c.get("of origin") and re.search(r"(?i)\d\s*kg", c.get("Weight", ""))):
                continue                                  # headings, notes ('Prices are based on full pallets')
            last = self.pdf_row(c)
        return rows

    def pdf_row(self, c):
        """The cells of a product line -> the row's fields (the price comes on the next line)."""
        product = clean(c["Product"])
        detail, kind = [], ""
        if re.search(r"(?i)\bby air\b", product):
            kind = "By Air"                                             # the transport goes in TYPE
            product = re.sub(r"(?i)\s*-?\s*\bby air\b", "", product)
        product = re.sub(r'\s*"[^"]*"', "", product).strip(" -")       # '"Custom Cleared"'
        head = describe(product)
        species = head["species"] or head["variety"]
        variety = head["variety"] or species
        size = clean(c["Sizes"])
        if "/" in size and N.pack_detail(size.split("/")[0]):           # '20x500gr / 50+': the pack, then the size
            pack, size = (x.strip() for x in size.split("/", 1))
            detail.insert(0, pack)
        m = re.fullmatch(r"(?i)(J{1,4}|X{0,2}L|M|S)\s+(\d+\s*-\s*\d+\s*mm)", size)
        if m:                                                           # 'JJ 28-30mm'
            size = m[1].upper()
            detail.append(m[2].replace(" ", ""))
        size = WORD_SIZES.get(size.lower(), size)
        weight = N.parse_weight(c["Weight"].replace(" ", ""))
        pack = N.pack_detail(size)
        if pack:                                                        # '10x1kg' is a pack, not a size
            size = "N/S"
            detail.insert(0, pack)
        if re.fullmatch(r"(?i)loose", size):
            size = "N/S"
            detail.insert(0, "Loose")
        return dict(specie=species, variety=variety, origin=c["of origin"].strip(), size=clean_size(size) or size,
                    weight=weight, brand=clean(c["Brand"]), box_pp=N.to_number(c["cpp"]), detail=" ".join(detail),
                    type=kind)
