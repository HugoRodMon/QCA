"""China prices: the WeChat market reports split into the columns of the China sheets.

They come as WeChat's own text (pasted in the app or saved as .txt: no tabs, sellers on a line of their own
('电白燕2C') or at the start of each line, several offers joined with '&', the same report forwarded twice) or as
the Word file the team cleans (see their tutorial, "Precios para digitar"):

    Shanghai                                          <- market (REGION)
    2026/10/11 Shanghai Domestic Blueberries          <- date, and maybe the product
    South African orange: 2C                          <- product, origin, transport
    煜谦/1C/REDERBERG/MIDKNIGHT/15KG/CARTON/⇥56#64#60开⇥走1柜
    <general: seller/volume/brand/variety/weight...> TAB <sizes and prices> TAB <comment: how it sold>

Each line becomes a row of its product's sheet (CHERRIES, BLUEBERRY, CITRUS...) with the same columns as
"PLANILLA PRECIOS PARA DIGITAR.xlsx", so the rows can be pasted straight in. A line without its tabs is split
by guessing and listed to check; if its prices can't be found, it's listed for the person to add the tabs.
"""
import difflib
import html
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
SHEETS = json.loads((DATA / "china_sheets.json").read_text(encoding="utf-8"))
# varieties already typed in each sheet: to split 'FORTUNESWEET ARYANA' (no slash) into brand and variety
VARIETIES = json.loads((DATA / "china_varieties.json").read_text(encoding="utf-8"))

# markets: heading words -> REGION. A new market is one more line here.
REGIONS = {"shanghai": "SH", "上海": "SH", "guangzhou": "GZ", "广州": "GZ", "gaobeidian": "GBD", "高碑店": "GBD",
           "jiaxing": "JX", "嘉兴": "JX"}
CODES = {"SH", "GZ", "GBD", "JX"}                    # the same markets as headings write them for short

# product words in a heading -> (ITEM, sheet). The first that matches wins ('Cherry+Berry' is cherries).
CHERRY_PLUMS = r"cherry ?plum|pluot|metis|樱桃李"
ITEMS = [
    (CHERRY_PLUMS, "CHERRY PLUMS", "STONEFRUIT"),     # before cherries and plums
    (r"cherr|车厘子|樱桃", "CHERRIES", "CHERRIES"),
    (r"blueberr|蓝莓", "BLUEBERRIES", "BLUEBERRY"),
    (r"mandarin|tangerine|murcott|nadorcott|柑|橘", "MANDARINS", "CITRUS"),
    (r"grapefruit|西柚", "GRAPEFRUITS", "CITRUS"),
    (r"lemon|柠檬", "LEMONS", "CITRUS"),
    (r"orange|橙", "ORANGES", "CITRUS"),
    (r"avocado|牛油果", "AVOCADOS", "AVOCADO"),
    (r"grape|葡萄", "GRAPES", "GRAPES"),
    (r"pear|梨", "PEARS", "PEARS"),
    (r"apple|苹果", "APPLES", "APPLES"),
    (r"kiwi|猕猴桃|奇异果", "KIWI", "KIWI"),
    (r"plum|prune|李", "PLUMS", "STONEFRUIT"),
    (r"nectarine|油桃", "NECTARINES", "STONEFRUIT"),
    (r"apricot|杏", "APRICOTS", "STONEFRUIT"),
    (r"peach|桃", "PEACHES", "STONEFRUIT"),
    (r"mango|芒果", "MANGOES", "MANGO"),
    (r"pineapple|凤梨|菠萝", "PINNEAPPLES", "PINNEAPPLES"),
]
COUNTRIES = {"chile": "CHILE", "智利": "CHILE", "peru": "PERU", "秘鲁": "PERU", "south africa": "SOUTH AFRICA",
             "南非": "SOUTH AFRICA", "egypt": "EGYPT", "埃及": "EGYPT", "australia": "AUSTRALIA", "澳": "AUSTRALIA",
             "new zealand": "NEW ZEALAND", "新西兰": "NEW ZEALAND", "argentin": "ARGENTINA", "阿根廷": "ARGENTINA",
             "spain": "SPAIN", "spanish": "SPAIN", "西班牙": "SPAIN", "morocco": "MOROCCO", "moroccan": "MOROCCO", "usa": "USA", "美国": "USA", "mexico": "MEXICO", "mexican": "MEXICO", "墨西哥": "MEXICO",
             "canada": "CANADA", "canadian": "CANADA", "加拿大": "CANADA", "kenya": "KENYA", "肯尼亚": "KENYA", "colombia": "COLOMBIA",
             "colombian": "COLOMBIA", "turkey": "TURKEY", "turkish": "TURKEY", "italy": "ITALY", "italian": "ITALY",
             "greece": "GREECE", "greek": "GREECE", "brazil": "BRAZIL", "巴西": "BRAZIL", "uruguay": "URUGUAY",
             "egyptian": "EGYPT", "australian": "AUSTRALIA", "乌拉圭": "URUGUAY", "土耳其": "TURKEY",
             "摩洛哥": "MOROCCO", "意大利": "ITALY", "希腊": "GREECE", "哥伦比亚": "COLOMBIA"}
PROVINCES = {"云南": "YUNNAN", "四川": "SICHUAN", "山东": "SHANDONG", "辽宁": "LIAONING", "贵州": "GUIZHOU",
             "广西": "GUANGXI", "海南": "HAINAN", "陕西": "SHAANXI", "新疆": "XINJIANG", "浙江": "ZHEJIANG"}
AIR = r"(?i)\bair|空运"
SEA = r"(?i)ocean|\bsea\b|shipping|海运"
# a product heading starts with these, unless it says otherwise ('Chilean air-freight cherries', 'Domestic ...')
ITEM_DEFAULTS = {"CHERRIES": ("OCEAN", "CHILE"), "BLUEBERRIES": ("OCEAN", "")}
# what a product's lines usually leave out (the team writes these themselves)
DEFAULT_WEIGHT = {"BLUEBERRIES": 1.5, "CHERRIES": 2.5}     # cherries: no weight and no '2IN1' -> 2.5 kg carton
DEFAULT_PACKAGE = {"CHERRIES": "CARTON", "BLUEBERRIES": "Carton"}
MUST_HAVE_WEIGHT = {"CHERRIES"}                      # left empty and red when the line doesn't say it

NUMBER = r"\d+(?:\.\d+)?"
RANGE = rf"{NUMBER}(?:\s*-\s*{NUMBER})?"
# the sizes each sheet writes (the rest of the sheets: 56#, 1X, 4J...; plain numbers are sizes by position)
SIZES = {
    "CHERRIES": r"SJ{1,2}D{0,2}|PD{1,2}|\d+(?:\.\d+)?D|XL{1,2}D{0,2}|L{1,2}D{0,2}|\d?J{1,2}[DL]{0,2}D?",
    "BLUEBERRY": r"\d{2}\+",
    "GRAPES": r"XL|SJ|\d?J{1,2}|S{0,2}X{1,2}V?|S{1,2}[PVX]|EP|A{1,3}|L|M",      # longest first: XL before X
    "STONEFRUIT": r"\d{1,3}B(?![A-Z])|\d{1,3}#|XL|\d?J{1,2}D{0,2}|\d?X{1,2}|A{1,3}|[SMLP]",   # '20B': size 20, class 2
    "_": r"\d{1,3}#|XL|\d?J{1,2}D{0,2}|\d?X{1,2}|A{1,3}|[SMLP]",
}
MIX = r"MIX|不分规格|统价|统果|通货|ALL ?SIZES?"     # one price for every size
NOISE = r"RMB|想定|不超|整柜|(?<!代)卖(?=\d)|(?<=\d)块|左右|约(?=\d)"   # 'expected', 'not over', 'sells at', 'yuan': not prices
VOLUME = re.compile(rf"^({NUMBER})\s*([PC板件柜])\s*(.*)$", re.I)


NO_VOLUME = "no volume (5P, 1C) in the line"
CLEARED = re.compile(r"(?i)(?<!基本)清|sold ?out|\bcleared\b")      # all sold: its quantity isn't guessed


@dataclass
class Row:
    sheet: str
    values: dict = field(default_factory=dict)       # column heading -> value
    red: set = field(default_factory=set)            # headings to colour red (missing)
    check: set = field(default_factory=set)          # headings to colour orange (worked out or corrected: check)
    line: str = ""
    highlight: str = None                            # hex colour the line was highlighted with in Word


@dataclass
class Report:
    rows: list = field(default_factory=list)
    unread: list = field(default_factory=list)       # (line, why) lines with prices that couldn't be read
    notes: list = field(default_factory=list)        # (line, what to check) read, but worth a look


# ---------------------------------------------------------------- reading the Word file

def read_docx(path):
    """The paragraphs, with their tabs as \\t (the team's separators)."""
    return [text for text, _ in read_paragraphs(path)]


# Word's highlighter colours (w:highlight) -> Excel fill colours
HIGHLIGHTS = {"yellow": "FFFF00", "green": "00FF00", "cyan": "00FFFF", "magenta": "FF00FF", "blue": "0000FF",
              "red": "FF0000", "darkBlue": "000080", "darkCyan": "008080", "darkGreen": "008000",
              "darkMagenta": "800080", "darkRed": "800000", "darkYellow": "808000", "darkGray": "808080",
              "lightGray": "C0C0C0", "black": "000000", "white": "FFFFFF"}


def _mark(xml):
    """The highlight (or shading) colour set in a run's or paragraph's properties, as hex, or None."""
    m = re.search(r'<w:highlight w:val="(\w+)"', xml)
    if m and m[1] in HIGHLIGHTS and m[1] != "white":
        return HIGHLIGHTS[m[1]]
    m = re.search(r'<w:shd [^>]*w:fill="([0-9A-Fa-f]{6})"', xml)
    if m and m[1].upper() not in ("FFFFFF", "000000"):
        return m[1].upper()
    return None


def read_paragraphs(path):
    """(text, highlight colour or None) for each paragraph. A line counts as highlighted when the user
    marked any of its text with Word's highlighter (or shading), often just the brand: the colour used most."""
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    out = []
    for paragraph in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        props = re.search(r"<w:pPr>.*?</w:pPr>", paragraph, re.S)
        whole = _mark(re.sub(r"<w:rPr>.*?</w:rPr>", "", props[0], flags=re.S)) if props else None
        parts, colours = [], {}
        for run in re.findall(r"<w:r[ >].*?</w:r>", paragraph, re.S):
            rpr = re.search(r"<w:rPr>.*?</w:rPr>", run, re.S)
            colour = (_mark(rpr[0]) if rpr else None) or whole
            for t, tab, _ in re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>|(<w:tab/>)|(<w:br/>)", run):
                piece = html.unescape(t) if t else ("\t" if tab else "\n")
                parts.append(piece)
                if piece.strip():
                    colours[colour] = colours.get(colour, 0) + len(piece.strip())
        marked = {c: n for c, n in colours.items() if c}
        colour = max(marked, key=marked.get) if marked else None
        whole_line = "".join(parts)
        pieces = [x for x in whole_line.split("\n") if x.strip()]
        # two offers in one paragraph (Shift+Enter between them) are two lines; any other break is just a space
        offers = pieces if len(pieces) > 1 and all(is_price_line(x.strip()) for x in pieces) \
            else [whole_line.replace("\n", " ")]
        out += [(x.strip(" "), colour) for x in offers]
    return out


def normalise(text):
    """Full-width signs to plain ones, so the rest only deals with one kind (tabs are kept)."""
    table = str.maketrans({"，": ",", "、": ",", "；": ";", "：": ":", "（": "(", "）": ")", "×": "*", "／": "/",
                           "＋": "+", "－": "-", "～": "-", "~": "-", "＃": "#", "＆": "&", "＊": "*", "　": " ", "¥": "", "￥": ""})
    text = re.sub(r"(?<=\d)\s*公斤", "KG", re.sub(r"(?<=\d)\s*合\s*1(?!\d)", "IN1", text))   # '2合1/5公斤'
    return re.sub(r"[  ]+", " ", text.translate(table)).strip()


SIZE_SIGNS = re.compile(rf"(?i)(?<![A-Z\d])({SIZES['CHERRIES']})\s*[#+]+(?![A-Z])")


LOST_SIGN = re.compile(r"(?i)(?<![\d.*])22\.5(?=\s*KG)")        # '22.5KG': 2*2.5KG, its sign lost on the way


def plain_sizes(text, sheet):
    """Cherries: 'JD#/80', 'J+/90', 'XLD#70' -> the size is just its letters. (Elsewhere '18+', '56#' are sizes.)"""
    return SIZE_SIGNS.sub(r"\1", text) if sheet == "CHERRIES" else text


def tidy_line(line, sheet):
    """A normalised line with the slips of typing put right -> (line, what was moved, so it gets checked).
    Weights: '2X2.5KG' -> '2*2.5KG', '2.5K' / '2.5KH' -> '2.5KG', '2N1' -> '2IN1', 'RAINIER4.6KG2IN1' apart.
    Tabs in the middle of a size or a price (cherries): '/2⇥JD/150', '/J⇥D/160', '2JD/⇥105', '3JD/34⇥0,'."""
    line = re.sub(r"(?i)(?<=/)(\s*\d)\s*X\s*(?=\d+(?:\.\d+)?\s*K)", r"\1*", line)
    line = re.sub(r"(?i)(?<![A-Z\d])(\d)(?:N|NI)1(?![A-Z\d])", r"\1IN1", line)          # '2N1', '2NI1'
    if sheet != "CHERRIES":
        return line, []
    moved = []
    line = plain_sizes(line, sheet)

    def fix(rx, to, what):
        nonlocal line
        new = re.sub(rx, to, line, count=1, flags=re.I)
        if new != line:
            line = new
            moved.append(what)

    size = r"(?:\d?J{1,2}[DL]{0,2}|X?L{1,2}D{0,2})"
    fix(r"(\dK)\s*\t+\s*G\s*/", r"\1G\t", "a tab was inside the weight")
    line = LOST_SIGN.sub("2*2.5", line)
    fix(rf"/([2-6])\s*\t+\s*/?(?=J[DL]{{0,2}}\s*[/#]?\s*\d)", r"/\t\1", "a tab was inside a size")
    fix(r"/(\d?J|XL|L)\s*\t+\s*D(?=\s*[/#]?\s*\d)", r"/\t\1D", "a tab was inside a size")
    fix(rf"(\t.*{size}\s*/)\s*\t+\s*(\d{{2,4}})(?![\dA-Z.-]),?", r"\1\2\t", "a tab was between a size and its price")
    fix(rf"(\t.*{size}\s*[/#]?\s*\d\d)\s*\t+\s*(\d)(?=\s*(?:,|$))", r"\1\2\t", "a tab was inside a price")
    line = re.sub(r"(?i)(?<=\dK)H?(?=\s*(?:[/\t]|$))", "G", line)
    line = re.sub(r"(?i)([A-Z\u4e00-\u9fff])(\d+(?:\.\d+)?KG)(?=\dIN1|\s*[/\t])", r"\1/\2", line)
    line = re.sub(r"(?i)(KG)(?=\dIN1|\d?J{1,2}[DL]?\s*\d|X?L{1,2}D)", r"\1/", line)      # '2*2.5KGJD170'
    return line, moved


# ---------------------------------------------------------------- headings

def read_date(line, year):
    """The date in a heading: '2026/10/11' or '10月11日' (as WeChat writes them), or day first as the team types
    them ('15-12-2026', even with the year mistyped: '15-12-12026'). None if there isn't one."""
    said = None
    if m := re.search(r"(?<!\d)(20\d\d)[-./年](\d{1,2})[-./月](\d{1,2})(?!\d)", line):
        said, month, day = int(m[1]), int(m[2]), int(m[3])
    elif m := re.search(rf"(?<![\d.])(\d{{1,2}})[-./](\d{{1,2}})[-./](\d{{4,5}}|{year % 100})(?!\d)", line):
        day, month = int(m[1]), int(m[2])
        said = int(m[3]) if re.fullmatch(r"20\d\d", m[3]) else None
    elif line.count("/") < 3 and (m := re.search(
            r"(?<![\d.*=+贵涨跌价元块高低宜])(\d{1,2})[-./月](\d{1,2})(?!\d)(?!\s*(?:KG|G\b|[元块CP柜板件]))", line, re.I)):
        month, day = int(m[1]), int(m[2])                  # no year: month first, unless it can't be
    else:
        return None
    if month > 12 >= day:
        month, day = day, month
    try:
        found = date(said or year, month, day)
        if not said and found > date.today() + timedelta(days=30):
            found = found.replace(year=found.year - 1)     # a December report read in January
        return found
    except ValueError:
        return None


def read_heading(line, state, year):
    """Update the market / date / product from a heading line. Returns True if it was one."""
    low = line.lower()
    found = False
    region = None
    for word, code in REGIONS.items():
        if re.search(rf"(?<![a-z]){word}(?![a-z])", low) if word.isascii() else word in line:
            region = code
    if not region:
        codes = [c for c in re.findall(r"\b[A-Z]{2,3}\b", line) if c in CODES]
        if codes:
            region = codes[0]
    if not region and re.fullmatch(r"[a-zA-Z]{5,12}", line.strip()):      # 'Guanzhu': a market misspelt
        close = difflib.get_close_matches(low.strip(), [w for w in REGIONS if w.isascii()], n=1, cutoff=0.75)
        region = REGIONS[close[0]] if close else None
    if region and len(line) <= 70:
        if region != state.get("region") or re.fullmatch(r"[a-zA-Z ]+", line.strip()):
            for k in ("item", "sheet", "transport", "origin", "new", "guessed"):   # a new market's report starts over
                state.pop(k, None)
        state["region"] = region
        found = True
    day = read_date(line, year) if len(line) <= 80 else None
    if day:
        state["date"], found = day, True
        state.pop("yesterday", None)
    elif len(line) <= 30 and re.search(r"(?i)昨天|昨日|yesterday", line) and state.get("date") \
            and not state.get("yesterday"):
        state["date"] -= timedelta(days=1)            # '昨天下午: 14C': the offers below are the day before's
        state["yesterday"], found = True, True
    for rx, item, sheet in ITEMS:
        if re.search(rx, low):
            transport, origin = ITEM_DEFAULTS.get(item, ("", ""))
            state.update(item=item, sheet=sheet, new="", transport=transport, origin=origin)
            state.pop("guessed", None)
            found = True
            break
    if len(line) <= 80:
        if re.search(r"(?i)\bimport", line):
            state["origin"], state["transport"], found = "", ITEM_DEFAULTS.get(state.get("item"), ("",))[0], True
        if re.search(r"(?i)domestic|国产", line):
            state["transport"], state["origin"], found = "LAND", "", True
        for word, country in COUNTRIES.items():
            if word in low or word in line:
                state["origin"], found = country, True
                if state.get("item") != "CHERRIES":
                    state["transport"] = "OCEAN"
                break
        if re.search(AIR, line) and not re.search(SEA, line):
            state["transport"], found = "AIR", True
        elif re.search(SEA, line):
            state["transport"], found = "OCEAN", True
        if re.search(r"(?i)\bold goods\b|旧货", line):
            state["new"], found = "OLD", True
        elif re.search(r"(?i)\bnew goods\b|新货", line):
            state["new"], found = "", True
    elif re.search(AIR, line) and not re.search(SEA, line):
        state["transport"], found = "AIR", True        # '127 pallets of air-freighted cherries arrived...'
    return found


def is_price_line(line):
    """A WeChat offer: it has the team's tabs, or starts with 'seller/volume' or 'volume/'."""
    if "\t" in line and "/" in line:
        return True
    text = normalise(line)
    if text.count("/") >= 2 and re.search(rf"/\s*(?:\d\*)?{NUMBER}\s*KG\b", text, re.I):
        return True                               # 'seller/brand/variety/2.5KG/JD110': no tabs and no volume
    if text.count("/") >= 3 and re.search(r"(?i)/\s*\dI?N1\s*/", text):
        return True                               # '华东/RED PIG/SANTINA/2N1/2JD/190开': no weight
    return bool(re.match(rf"^(?:{NUMBER}\s*[PC件]\s*/|[^/\d][^/]{{0,30}}/\s*{NUMBER}\s*[PC件板])", text, re.I)
                and text.count("/") >= 2)


# ---------------------------------------------------------------- the general part

def box_weight(token, sheet):
    """(kg, n in one) if the token is a box weight: '2.5KG', '2*2.5KG', '3*2KG', '500g', '8*200g',
    '150g*8', '150*6' (grams, said or not). Else None."""
    up = token.upper().replace(" ", "")
    w = re.fullmatch(rf"(\d+)\*({NUMBER})(KG|G)?", up)
    if w and int(w[1]) >= 50 and not w[3]:          # '150*6': 150 g, six of them
        return int(w[1]) / 1000 * float(w[2]), int(float(w[2]))
    if w:
        n, per = int(w[1]), float(w[2])
        per = per / 1000 if w[3] == "G" or (not w[3] and per >= 50) else per
        return n * per, n
    w = re.fullmatch(rf"({NUMBER})(KG|G)?\*(\d+)", up)
    if w and (w[2] or float(w[1]) >= 50):
        per = float(w[1]) / (1000 if w[2] != "KG" else 1)
        return per * int(w[3]), int(w[3])
    w = re.fullmatch(rf"({NUMBER})(KG|G)", up)
    if w:
        return float(w[1]) / (1000 if w[2] == "G" else 1), 1
    return None


# cherry varieties as the team misspells them -> as the China file writes them
SPELLINGS = {"CHERRIES": {"SAN": "SANTINA", "SANTIN": "SANTINA", "SA NTINA": "SANTINA", "SNTINA": "SANTINA",
                          "SANTIMA": "SANTINA", "SANGINA": "SANTINA", "SWEETARYANA": "SWEET ARYANA",
                          "SWEET ARYAN": "SWEET ARYANA", "ROYALRAINIER": "ROYAL RAINIER", "SANTIAN": "SANTINA",
                          "SATINA": "SANTINA", "LAPIN": "LAPINS", "ROYALDAWN": "ROYAL DAWN", "ROYAL DAWM": "ROYAL DAWN",
                          "ROYAL RANIER": "ROYAL RAINIER", "WHITE GOLD": "WHITEGOLD", "SWEETHEART": "SWEET HEART",
                          "SWEETHEARTS": "SWEET HEART", "SWH": "SWEET HEART", "SWT ARYANA": "SWEET ARYANA", "SWT CHERRIES": "SWEET CHERRIES",}}


def read_general(parts, sheet, item, values, doubt):
    """seller/volume/brand/variety/weight/package/... -> values; returns (box, notes). The fields that were worked
    out rather than read are added to `doubt`."""
    box = {"weight": None, "in_one": 1, "package": None}
    notes = []
    parts[:] = [p for p in parts if not CONTAINER_NO.fullmatch(p.strip())]     # 'OTPU1096944/...': not ours
    if (len(parts) > 2 and re.fullmatch(r"\d+", parts[0].strip()) and VOLUME.match(parts[2].strip())
            and not re.match(r"\d", parts[1].strip())):
        notes.append(f"'{parts.pop(0).strip()}' before the seller: left out")   # '160/广恒/1C/...': a slip
    # seller and volume: 'seller/5P/...', '5P/...' (no seller), 'seller/brand/...' (no volume)
    seller = ""
    if sheet == "CHERRIES":                        # '10/ALSU/...', '阿旺/10/ALSU/...': pallets, without the P
        for i in range(min(2, len(parts) - 2)):
            if VOLUME.match(parts[i]):
                break
            if re.fullmatch(r"\d{1,2}", parts[i]):
                parts[i] += "P"
                doubt.add("VOLUME")
                notes.append("the volume has no unit: taken as pallets")
                break
    if sheet != "CHERRIES":                        # '佳果源/312/TOP CROP/...', '合生/416件/...': boxes
        for i in range(min(2, len(parts) - 2)):
            if re.fullmatch(r"\d{2,4}\s*件?", parts[i].strip()):
                notes.append(f"the volume is in boxes ({parts.pop(i).strip().rstrip('件')}件), not pallets: left empty")
                break
    if parts and not VOLUME.match(parts[0]):
        if len(parts) > 1 and VOLUME.match(parts[1]):
            seller = parts.pop(0)
        elif re.search(r"[一-鿿]", parts[0]):
            seller = parts.pop(0)
    m = VOLUME.match(parts[0]) if parts else None
    volume = None
    if m:
        parts.pop(0)
        unit = m[2].upper()
        if unit in ("件",):
            notes.append(f"the volume is in boxes ({m[1]}件), not pallets: left empty")
        else:
            volume = float(m[1]) * (20 if unit in ("C", "柜") else 1)        # a container is 20 pallets
            values["_containers"] = unit in ("C", "柜")
        if m[3]:
            parts.insert(0, m[3])                  # '5PC&L': the next part was glued to the volume
    else:
        notes.append(NO_VOLUME)
    values["SELLER"] = seller
    values["VOLUME"] = volume

    words, crate = [], ""
    for p in parts:
        p = p.strip().lstrip("&").strip()             # '.../LAPINS/&2×2.5KG/': the '&' is a slip
        up = p.upper().replace(" ", "")
        if not p:
            continue
        w = box_weight(p, sheet)
        if w:
            box["weight"], box["in_one"] = w[0], max(box["in_one"], w[1])
            continue
        n_in_one = re.fullmatch(r"(\d)IN1(?:BOX)?", up)
        if n_in_one:
            box["in_one"] = int(n_in_one[1])
            continue
        if up in ("CARTON", "PLASTIC", "WOODEN", "纸箱", "胶箱", "胶框", "木箱"):
            box["package"] = {"纸箱": "CARTON", "胶箱": "PLASTIC", "胶框": "PLASTIC", "木箱": "WOODEN"}.get(up, up)
            if up in ("胶框", "胶箱"):
                crate = p                              # '&胶框/SANTINA/10KG/...': with no other brand, the brand
            continue
        if p in PROVINCES:
            values["ORIGIN"] = PROVINCES[p]
            continue
        if sheet in ("APPLES", "GRAPES", "PEARS") and re.fullmatch(r"\d{3}", up):
            values["GROWER"] = int(up)                 # '039', '801': the grower number
            continue
        if words and re.fullmatch(r"PG|HG|XF|XFANCY|EXTRAFANCY|PREMIUM|CLASS\d|CAT\d", up):
            values["CLASS"] = p.upper()                # after the brand; first, 'PREMIUM' is the brand
            continue
        if sheet == "CHERRIES" and re.fullmatch(r"2\.5|5|10", up) and box["weight"] is None:
            box["weight"] = float(up)                  # '2IN1/5/JD/140': the kilos, without the KG
            continue
        if up in ("MIX", "MIXED", "混"):
            continue                                   # 'AZUCENA/MIX/...': no variety
        words.append(p)

    # brand / variety (and exporter): 'GARCES/ROYAL RAINIER', 'AQU ANQA/PRIZE/SEKOYA POP', 'FRESH CHERRY(C&L)'
    exporter = ""
    known = set(VARIETIES.get(sheet, []))
    if crate and len(words) == 1 and is_variety(words[0], sheet):
        words.insert(0, crate)
    if sheet == "CHERRIES":
        glued = re.fullmatch(r"([一-鿿]+)([A-Z][A-Z .&]+)", seller, re.I)
        if glued and volume is None and len(words) == 1:         # '东莞昌GEOFRUT/SANTINA': seller and brand together
            values["SELLER"] = seller = glued[1]
            words.insert(0, glued[2].strip())
            doubt |= {"SELLER", "BRAND"}
            notes.append("seller and brand were written together: split")
        for i, w in enumerate(words[1:], 1):
            right = SPELLINGS[sheet].get(w.upper())
            if right:
                notes.append(f"variety {w} written as {right}")
                words[i] = right
                doubt.add("VARIETY")
        if len(words) >= 2 and words[-1].upper() == "GOLD" and words[-2].upper() in known:
            *before, variety, _ = words                          # 'DOLE/LAPINS/GOLD': the brand's Gold, a Lapins
            words = [*before[:-1], f"{before[-1]} GOLD" if before else "GOLD", variety]
            doubt.add("BRAND")
            notes.append("GOLD after the variety: taken as part of the brand")
        if len(words) >= 3 and words[-1].upper() == words[-2].upper():
            words.pop()                                          # 'SANTINA/SANTINA': once
        first = len(words)
        while first > 1 and words[first - 1].upper() in known:
            first -= 1
        if len(words) - first >= 2:                              # 'CUECA/SANTINA/LAPINS': as 'SANTINA&LAPINS', a row each
            words[first:] = ["&".join(words[first:])]
        if (len(words) == 2 and not seller and volume is None and words[1].upper() not in known | {"GOLD"}
                and not difflib.get_close_matches(words[1].upper(), known, n=1, cutoff=0.8)):
            values["SELLER"] = seller = words.pop(0)             # 'YIJING/GRIN GROUP/2JD/...': no variety
            doubt.add("SELLER")
            notes.append("the first name taken as the seller (no variety in the line)")
        if len(words) == 3 and not seller and volume is None:    # 'HUASHENG/LOS OLMOS/SANTINA/...': no volume
            values["SELLER"] = seller = words.pop(0)             # between them, but the seller still comes first
            doubt.add("SELLER")
            notes.append("the first name taken as the seller")
    if len(words) >= 3:
        exporter, words = words[0], words[1:]
    brand = words[0] if words else ""
    variety = " ".join(words[1:]) if len(words) > 1 else ""
    m = re.match(r"^(.*?)\(([^)]+)\)$", brand)
    if m and m[2].strip() in ("胶框", "胶箱", "纸箱", "木箱"):          # 'UNIFRUTTI（胶框）': the box, not the exporter
        brand = m[1].strip()
        box["package"] = {"纸箱": "CARTON", "木箱": "WOODEN"}.get(m[2].strip(), "PLASTIC")
    elif m and not exporter and re.search(r"[A-Za-z]", m[2]) and m[1].strip():
        brand, exporter = m[1].strip(), m[2].strip()
    if brand and not variety:                    # 'FORTUNESWEET ARYANA': a known variety at the end of the brand
        for v in sorted(VARIETIES.get(sheet, []), key=len, reverse=True):
            if brand.upper().endswith(v) and len(brand) > len(v):
                brand, variety = brand[:-len(v)].strip(), brand[-len(v):]
                break
    if sheet == "CHERRIES" and brand and not variety and not exporter and is_variety(brand, sheet):
        brand, variety = "", brand                 # 'SANTINA/5KG/XLD60-95': a variety, no brand
    values.update(EXPORTER=exporter.upper(), BRAND=brand.upper(), VARIETY=variety.upper())
    return box, notes


CONTAINER_NO = re.compile(r"(?i)[A-Z]{4}\d{6,7}")          # 'MSGU9305779': the container's number


def is_variety(name, sheet):
    """A known variety of the sheet (as written, or as the team misspells it)."""
    known = set(VARIETIES.get(sheet, [])) | set(SPELLINGS.get(sheet, {}))
    name = name.strip().upper()
    return name in known or (sheet == "CHERRIES" and name == "GOLD")     # not in the list: brands end in GOLD too


def split_names(text, sheet, brand=False):
    """'ROYAL DAWN&SANTINA' -> two varieties, 'DRAGON&SAN CLEMENTE' -> two brands; 'C&L', 'C&L FRUIT' stay."""
    names = list(dict.fromkeys(x.strip() for x in re.split(r"\s*&\s*", text or "") if x.strip()))   # once each
    if len(names) < 2:
        return [text or ""]
    known = set(VARIETIES.get(sheet, [])) | set(SPELLINGS.get(sheet, {}))
    # 'SANTINA&LORENZ', 'DRAGON&SAN CLEMENTE': names of 3 letters or more each; 'C&L' is one name
    ok = all(len(re.sub(r"[^A-Z一-鿿]", "", x.upper())) >= 3 or x.upper() in known for x in names)
    return names if ok else [text]


def share_comment(text, factor):
    """'走13P' shared between two rows -> '走6.5P': the pallets sold go with the volume."""
    if not text or factor == 1:
        return text

    def each(m):
        nums = [float(x) * factor for x in re.split(r"\s*-\s*", m[1])]
        return "-".join(str(int(n)) if n.is_integer() else str(round(n, 2)) for n in nums) + m[2]
    return re.sub(rf"({NUMBER}(?:\s*-\s*{NUMBER})?)\s*([PC板柜])(?![A-Z])", each, text, flags=re.I)


# ---------------------------------------------------------------- the sizes and prices part

def _size_rx(sheet):
    return SIZES.get(sheet, SIZES["_"])


def prices_start(parts, sheet):
    """Where the sizes and prices start among a line's '/' parts (for a line without its tabs), or None."""
    rx = re.compile(rf"^(?:{_size_rx(sheet)}|{MIX})\s*(?:[#/+]?\s*{RANGE})?[一-鿿]*$", re.I)
    for i, p in enumerate(parts):
        p = re.sub(r"(?i)\ball sizes?\b", "MIX", p)
        text = re.sub(NOISE, "", p.strip())
        first = re.split(r"[,\s&]|-(?=\d?[JXL])", text)[0].upper()
        brand = re.match(r"([A-Z]&)([A-Z][A-Z ]*)", text, re.I)
        if brand and not re.fullmatch(_size_rx(sheet), brand[2], re.I) and not is_variety(brand[2], sheet):
            continue                              # 'J&M', 'J&R PRODUCE': a brand, not the size J
        if i >= 1 and first and rx.match(first) and not re.fullmatch(r"\d?IN1|\d+(?:\.\d+)?(?:KG|G)", first):
            return i
        if (i >= 1 and sheet not in ("CHERRIES", "BLUEBERRY") and box_weight(parts[i - 1].strip(), sheet)
                and re.match(r"\d{2,3}(?:\s|$)", p.strip())):
            return i                              # '.../9KG/48/52/150 56/140': counts after the weight
    return None


def read_prices(text, sheet):
    """'56#64#60开', 'J/2000,2J/2500-2600', '36/40/100 44/48/90', '18+/60', '统价50' ->
    (groups [{weight, in_one, prices {size: price}}], comment pieces, problems)."""
    size_rx = _size_rx(sheet)
    t = normalise(text).upper()
    t = re.sub(NOISE, "", t)
    t = re.sub(r"(?<=[A-Z])\.?#", "", t) if sheet in ("CHERRIES", "GRAPES") else t     # 'JD#380', 'XLD.#170'
    t = re.sub(r"(\d{1,3})#(?=\d{1,3}#)", r"\1#/", t)                                  # '20#22#120'
    t = re.sub(rf"({size_rx})-({size_rx})(?=/)", r"\1/\2", t)                           # '2JD-3JD/50'
    t = re.sub(r"(\d)\s*-\s+(?=\d?[JXL])", r"\1/", t)                                   # 'JD/460- 2JD/560'
    if sheet == "CHERRIES":                       # '2J-4J ALL SIZE 50': 2J, 3J and 4J at 50
        t = re.sub(rf"(?<![A-Z\d])(\d?)J(D{{0,2}}|L?)\s*-\s*(\d)J\2\s*(?:{MIX})\s*/?\s*",
                   lambda m: "&".join(("" if n == 1 else str(n)) + "J" + m[2]
                                      for n in range(int(m[1] or 1), int(m[3]) + 1)) + "/", t)
    t = re.sub(r"(?:(?<![A-Z])(?:MIX|ALL ?SIZES?)|不分规格|统价|统果|通货)\s*/?\s*", " MIX ", t)     # '统价50', 'MIX/50'
    if sheet == "CHERRIES":
        t = re.sub(rf"。(?=\s*(?:{size_rx}))", ",", t)                                     # '2JD开210。XLD开150'
        t = re.sub(rf"(?<![A-Z\d])({size_rx})开(?=\d{{2}})", r"\1/", t)                   # 'JD开125': opened at 125
        # '220-200.3JD/250': a dot after a price, before a size, separates them (it isn't 200.3)
        t = re.sub(r"(\d{2,})\.(?=\d?J{1,2}D{0,2}\b|\d?J{1,2}D{0,2}/|X?L{1,2}D{0,2}\b|XL)", r"\1/", t)
    # '2J&2JD/260': sizes joined with & share the price that follows ('&' marks the size that joins)
    t = re.sub(rf"({size_rx})\s*&\s*(?=(?:{size_rx}))", r"\1/&", t)
    element = re.compile(rf"^(?P<size>MIX|{size_rx})?\s*(?P<price>{RANGE})?(?P<tail>.*)$")
    numberish = re.compile(rf"^(?:{size_rx}|{RANGE})")

    groups = [{"weight": None, "in_one": 1, "prices": {}}]
    comment, problems, pending = [], [], []
    after_word = False                                    # the last thing read was a word of the comment
    joined = 0                                            # how many of the last sizes were joined with '&'

    def give(price_text):
        nonlocal pending, joined
        bits = [float(x) for x in re.findall(NUMBER, price_text)]
        price = min(bits)                                 # a range is written as its lower price
        price = int(price) if price.is_integer() else price
        # cherries: the size just before the price ('2J/2JD/270' -> 2JD), or the sizes joined with '&'
        # ('2J&2JD/260' -> both); the others: every size listed
        last = pending[-(joined + 1):] if joined else pending[-1:]
        for s in (last if sheet == "CHERRIES" else pending) or ["MIX"]:
            had = groups[-1]["prices"].get(s)
            if had is not None and had != price:      # '2JD/220,2JD/310': a slip; the first one is kept
                problems.append(f"size {s} has two prices ({had}, {price}): the first kept, check the row")
                continue
            groups[-1]["prices"][s] = price
        pending, joined = [], 0

    def kind(e):
        m = element.match(e.strip())
        if m["size"] and not m["price"] and not m["tail"].strip():
            return "size"
        if m["price"] and not m["size"] and not m["tail"].strip() and not box_weight(e.strip(), sheet):
            return "price"
        return ""

    def pair(elements):
        """'15+/18+/65/75' -> '15+65/18+75': as many prices as sizes, one each. One price for several sizes
        stays as it is (all of them at that price); other counts are listed to check."""
        out, i = [], 0
        while i < len(elements):
            j = i
            while j < len(elements) and kind(elements[j]) == "size":
                j += 1
            k = j
            while k < len(elements) and kind(elements[k]) == "price":
                k += 1
            sizes, prices = j - i, k - j
            if sizes >= 2 and prices == sizes:
                out += [f"{elements[i + n].strip()} {elements[j + n].strip()}" for n in range(sizes)]
                i = k
                continue
            if sizes >= 2 and prices >= 2:
                problems.append(f"{sizes} sizes but {prices} prices ({'/'.join(elements[i:k])}): check the row")
            out += elements[i:max(k, i + 1)]
            i = max(k, i + 1)
        return out

    for group in (g for g in re.split(r"[,;\s]+", t) if g):
        elements = pair([e for e in group.split("/")])
        for i, e in enumerate(elements):
            e = e.strip()
            if not e:
                continue
            w = box_weight(e.lstrip("&").strip(), sheet)
            if w:                                         # a second weight: another row ('4KG ... /10KG ...')
                if groups[-1]["prices"]:
                    groups.append({"weight": None, "in_one": 1, "prices": {}})
                groups[-1]["weight"], groups[-1]["in_one"] = w[0], max(w[1], groups[-1]["in_one"])
                continue
            if re.fullmatch(r"\dIN1", e):
                groups[-1]["in_one"] = int(e[0])
                continue
            if e.startswith("&"):
                e = e[1:].strip()
                joined += 1
            m = element.match(e)
            size, price, tail = m["size"], m["price"], m["tail"].strip()
            if (size and not price and re.fullmatch(r"[一-鿿]+[^A-Z\d]*", tail) and sheet == "CHERRIES"
                    and size not in groups[-1]["prices"]):
                pending.append(size)                      # '3J/3JD/4JD大部分未定价', '2JD基本清': a size with no price
                comment.append(tail)
                after_word = True
                continue
            if size and not price and tail:               # 'MOVE', 'LEFT': words, not a size
                size = None
                price, tail = None, e
            if not size and price and ((tail or after_word) and not pending or re.fullmatch(r"[PC板柜]", tail)):
                comment.append(e)                         # '17P', '0.5C': how it sold; 'sold 9'
                continue
            after_word = False
            if size:
                pending.append(size.rstrip("#+"))
            if price:
                later = [x for x in elements[i + 1:] if x.strip()]
                if (not size and sheet not in ("CHERRIES", "BLUEBERRY", "GRAPES") and later
                        and numberish.match(later[0].strip()) and not tail and "-" not in price):
                    pending.append(price)                 # '36/40/100': plain numbers before the price are sizes
                    continue
                give(price)
            elif not size:
                tail = e
            tail = re.sub(r"^开(?!价)|开$", "", tail).strip()
            tail = re.sub(r"^拆[,]?", "", tail).strip()
            if tail:
                comment.append(tail)
                after_word = not price and not size
    merged = []
    for c in comment:                                     # 'SOLD', '17P' -> 'SOLD 17P'; 'SOLD', 'OUT' -> 'SOLD OUT'
        if merged and re.search(r"[A-Z]$", merged[-1]) and re.match(r"[A-Z\d]", c) and c.isascii():
            merged[-1] += " " + c
        else:
            merged.append(c)
    comment = merged
    groups = [g for g in groups if g["prices"]]
    if pending and groups:                                # 'XL/120,LD/': the line ends without LD's price
        groups[-1]["unpriced"] = pending
        problems.append(f"size {', '.join(pending)} has no price in the line")
    return groups, comment, problems


# ---------------------------------------------------------------- one WeChat line

def parse_line(line, state, share=True):
    """One WeChat line -> ([Row], [what to check]). No rows: the list says why (None: left out on purpose).
    share: the volume (and the pallets sold) is shared between the rows; parse_offers does it itself."""
    sheet, item = state.get("sheet"), state.get("item")
    doubt, checks = set(), []
    if not sheet:
        cherries = set(VARIETIES["CHERRIES"]) | set(SPELLINGS["CHERRIES"])
        if not any(p.strip().upper() in cherries for p in re.split(r"[/&\t]", normalise(line))):
            return [], ["no product heading above it (cherries, blueberries, oranges...)"]
        # '*FECHA 18/12*' and then 'CAOHUO/ALSU/SANTINA/JD/2KG/50': Santina is a cherry
        transport, origin = ITEM_DEFAULTS["CHERRIES"]       # the lines after it too, till the next heading
        state.update(sheet="CHERRIES", item="CHERRIES", transport=transport, origin=origin, guessed=True)
        sheet = item = "CHERRIES"
    if state.get("guessed"):
        doubt.add("ITEM")
        if state["guessed"] is True:                  # said once for the block, coloured on every row
            checks.append("no product heading above it: taken as cherries from the variety (and the lines below)")
            state["guessed"] = "said"
    if state.get("yesterday"):
        doubt.add("DATE")
        checks.append("under 'yesterday': dated the day before the report")
    tidy, moved = tidy_line(normalise(line), sheet)
    segments = [s.strip(" /") if i else s.strip() for i, s in enumerate(tidy.split("\t")) if s.strip()]
    checks += [f"{what}: put right, check the prices" for what in moved]
    guessed = bool(moved)                         # the prices were put together by guessing: coloured to check

    # the team's layout: general TAB sizes and prices TAB comment. Without the tabs, find where prices start.
    general, prices, comment = segments[0], (segments[1] if len(segments) > 1 else ""), " ".join(segments[2:])
    parts = [p.strip() for p in general.split("/") if p.strip()]     # '鹏升//2P': the empty part goes
    start = prices_start(parts, sheet)
    if start is not None and not any(is_variety(x, sheet) for x in parts[:start]):
        moved_names = [x for x in parts[start:] if is_variety(x, sheet)]
        if moved_names:                            # 'C&L FRUIT/2JD/SANTINA/2JD/5KG/210': the variety among the sizes
            parts = parts[:start] + moved_names + [x for x in parts[start:] if x not in moved_names]
            start += len(moved_names)
    only_sizes = re.compile(rf"(?:{_size_rx(sheet)})[#+]?", re.I)
    if prices and start is not None and all(only_sizes.fullmatch(p) for p in parts[start:]):
        # '.../L25/15+/ ⇥ 18+/70/90': the tab came one size too late; the size belongs with the prices
        prices = "/".join(parts[start:] + [prices])
        parts = parts[:start]
        checks.append("a size was before the first tab: moved to the sizes and prices, check the row")
        guessed = True
        start = None
    if not prices or not read_prices(prices, sheet)[0]:
        if start is None:
            if len(segments) > 1:
                return [], ["no sizes and prices after the first tab"]
            return [], ["no tabs, and the sizes and prices can't be told apart from the rest: add the tabs "
                        "(general ⇥ sizes and prices ⇥ comment)"]
        # 'seller/.../18+110 ⇥走8P' (first tab missing) or no tabs at all: split where the prices start
        comment = " ".join(x for x in (prices, comment) if x)
        prices = "/".join(parts[start:])
        parts = parts[:start]
        if len(segments) > 1 or not state.get("plain"):
            checks.append("no tab before the prices: split by guessing, check the row" if len(segments) > 1
                          else "no tabs in this line: split by guessing, check the row")
            guessed = True                            # WeChat's own text has no tabs: that's no reason to check
    elif start is not None and start < len(parts) - 1:
        checks.append("prices before the first tab too: check the row")
        guessed = True

    values = {"DATE": state.get("date"), "REGION": state.get("region"), "ITEM": item,
              "ORIGIN": state.get("origin") or "", "NEW": state.get("new", "")}
    box, notes = read_general(parts, sheet, item, values, doubt)
    if sheet == "CHERRIES" and (not values.get("BRAND") or not values.get("VARIETY")):
        if (not values.get("BRAND") and values.get("VOLUME") is None
                and (not values.get("SELLER") or re.search(MARKET_LABEL, values["SELLER"]))):
            return [], None                           # 'SANTINA/5KG/XLD60-95', '中等货/Santina/...': the market's prices
        if state.get("reference") and values.get("VOLUME") is None:
            return [], None                           # under '大行情集中开价', '参考价格': the market's prices
        return [], [f"no {'variety' if values.get('BRAND') else 'brand'} in the line: left out"]
    if not values.get("SELLER") and state.get("seller"):
        values["SELLER"] = state["seller"]            # from the seller's line above ('电白燕2C')
    if sheet == "STONEFRUIT":
        names = f"{values.get('BRAND')} {values.get('VARIETY')}".lower()
        said = next((it for rx, it, sh in ITEMS if sh == "STONEFRUIT" and re.search(rx, names)), None)
        said = VARIETY_ITEMS.get(str(values.get("VARIETY", "")).upper()) or said
        if said and said != item:                     # 'WHITE NECTARINE' under a peach heading
            values["ITEM"] = item = said
            if said != "CHERRY PLUMS":
                doubt.add("ITEM")
                checks.append(f"the name says {said.lower()}: taken as {said.lower()}")
    checks += notes
    groups, words, problems = read_prices(prices, sheet)
    checks += problems
    guessed = guessed or any("no price" not in p for p in problems)
    if not groups:
        return [], ["no price in it"]
    containers = values.pop("_containers", False)
    # by sea, unless the text above the lines says air (containers are always by sea)
    values["TRANSPORT"] = "OCEAN" if containers else (state.get("transport") or "OCEAN")
    if item == "BLUEBERRIES" and not containers and (values.get("ORIGIN") in PROVINCES.values()
                                                     or re.search(r"[一-鿿]", values.get("BRAND", ""))):
        values["TRANSPORT"] = "LAND"                  # Yunnan, Sichuan...: Chinese blueberries come by road
    if item == "BLUEBERRIES" and values["TRANSPORT"] != "LAND" and not values.get("ORIGIN"):
        values["ORIGIN"] = "PERU"                     # imported blueberries with no country: Peru
    values["SOLD VOLUME"] = "，".join(x.strip(" /,，.。") for x in words + [comment] if x.strip(" /,，.。"))
    if re.search(r"[一-鿿]", values["SOLD VOLUME"]):
        values["SOLD VOLUME"] = values["SOLD VOLUME"].replace(",", "，")      # Chinese text: Chinese commas
    volume = values.pop("VOLUME")
    if volume is None and NO_VOLUME in notes and values["TRANSPORT"] == "OCEAN":
        volume = 20                                   # by sea and no quantity: one container
        doubt.add("VOLUME")
        checks[checks.index(NO_VOLUME)] = "no volume (5P, 1C) in the line: taken as one container (20 pallets)"
    if sheet == "STONEFRUIT":                         # '20B160 22 150': class 2 sizes get a row of their own
        split = []
        for g in groups:
            two = {k: v for k, v in g["prices"].items() if CLASS_TWO.fullmatch(k)}
            one = {k: v for k, v in g["prices"].items() if k not in two}
            split += [dict(g, prices=one)] * bool(one) + [dict(g, prices=two, class_two=True)] * bool(two)
        groups = split or groups
    brands = split_names(values.get("BRAND"), sheet, brand=True)
    varieties = split_names(values.get("VARIETY"), sheet)
    names = [(b, v) for b in brands for v in varieties]      # 'DRAGON&SAN CLEMENTE': a row for each
    n_rows = len(groups) * len(names) if share else 1
    if volume is not None:
        part = volume / n_rows                        # one container, two weights: 10 pallets each
        values["VOLUME"] = int(part) if part.is_integer() else round(part, 2)
    values["SOLD VOLUME"] = share_comment(values["SOLD VOLUME"], 1 / n_rows)
    if len(groups) > 1:
        checks.append(f"split into {len(groups)} rows (one per weight), the volume shared between them")
    if len(names) > 1:
        what = " and ".join(x for x, n in (("brands", len(brands)), ("varieties", len(varieties))) if n > 1)
        checks.append(f"{len(names)} {what} in the line: a row each, the volume shared between them")

    rows, headings = [], SHEETS[sheet]
    for g in groups:
        weight = g["weight"] if g["weight"] is not None else box["weight"]
        # '2IN1/5KG/2JD/160,2.5KG/2JD/85': the second weight is another box, not the 2 in 1
        other = g["weight"] is not None and box["weight"] is not None
        in_one = g["in_one"] if other else max(g["in_one"], box["in_one"])
        red = set()
        if weight is None and in_one == 2 and item == "CHERRIES":
            weight = 5                                # '2IN1' alone: two 2.5 kg boxes
        box_doubt = set(doubt)
        if weight == 2.5 and in_one == 2 and item == "CHERRIES":
            weight = 5                                # '2IN1/2.5KG': the weight of each of the two
            box_doubt.add("WEIGHT")
            checks.append("2 in 1 with 2.5 kg: taken as 5 kg in all")
        if weight is None:
            weight = DEFAULT_WEIGHT.get(item)
            if weight is None and item in MUST_HAVE_WEIGHT:
                red.add("WEIGHT")
            elif weight is not None and item == "CHERRIES":
                box_doubt.add("WEIGHT")               # not said: 2.5 kg, to check
                if "no weight in the line: taken as 2.5 kg (carton)" not in checks:
                    checks.append("no weight in the line: taken as 2.5 kg (carton)")
        if values.get("VOLUME") is None:
            red.add("VOLUME")
        v = dict(values)
        if g.get("class_two"):
            v["CLASS"] = "CLASS 2"                    # '20B'
        v["WEIGHT"] = (int(weight) if weight is not None and float(weight).is_integer() else
                       (round(weight, 3) if weight is not None else None))
        if sheet == "CHERRIES":
            v["PACKAGE"] = "CARTON 2 IN 1" if in_one == 2 else (box["package"] or DEFAULT_PACKAGE["CHERRIES"])
        elif item == "AVOCADOS":
            v["PACKAGE"] = box["package"] or (("PLASTIC" if weight >= 10 else "CARTON") if weight else None)
        else:
            v["PACKAGE"] = box["package"] or DEFAULT_PACKAGE.get(item)
        row = Row(sheet, line=line.replace("\t", " ⇥ "))
        for name, value in v.items():
            h = column(headings, name)
            if h and value not in (None, ""):
                row.values[h] = value
        for name in red:
            h = column(headings, name)
            if h:
                row.red.add(h)
        if sheet == "CHERRIES" and not v.get("VARIETY"):
            row.red.add(column(headings, "VARIETY"))
        row.check |= {h for h in (column(headings, name) for name in box_doubt) if h in row.values}
        prices = {s: p for s, p in g["prices"].items() if not (s == "MIX" and sheet in DROP_MIX)}
        if not prices:
            continue                                  # only an 'all sizes' price, which this sheet doesn't keep
        for brand, variety in names:
            each = Row(sheet, values=dict(row.values), red=set(row.red), check=set(row.check), line=row.line)
            for name, value in (("BRAND", brand), ("VARIETY", variety)):
                if column(headings, name):
                    each.values[column(headings, name)] = value
            white = sheet == "CHERRIES" and is_white(variety, brand)
            place_prices(each, prices, g.get("unpriced", []), headings, white, guessed, checks)
            rows.append(each)
    if not rows:
        return [], None                               # nothing this sheet keeps: left out on purpose
    return rows, checks


def split_offers(line, sheet):
    """'4C/KING FISHER/SANTINA/5KG/XLD/70 & BEAR/SANTINA/2IN1/5KG/JD/150' -> the offers in a line without tabs,
    at each '&' that comes after a price ('C&L', 'SANTINA&SWEET ARYANA', 'XLL&XLD/100' stay as they are)."""
    text = plain_sizes(normalise(line), sheet)
    if "\t" in text or not re.search(r"[&,]", text):
        return [text]
    size = _size_rx(sheet)
    priced = re.compile(rf"(?:{size}|{MIX})\s*[/#]?\s*\d{{2,}}", re.I)
    pieces, start = [], 0
    for m in re.finditer(r"\s*[&,]\s*", text):
        before, after = text[start:m.start()], text[m.end():].lstrip("/ ")
        if m[0].strip() == ",":                       # 'SANTINA/2.5KG/2JD/85,LAPINS/2.5KG/3JD/120': another offer
            names = [x.strip() for x in after.split("/")[:2]]
            if not (sheet == "CHERRIES" and len(names) == 2 and priced.search(before)
                    and any(is_variety(x, sheet) for x in names)):
                continue
        boxed = any(box_weight(x.strip(), sheet) or re.fullmatch(r"(?i)\dI?N1", x.strip())
                    for x in before.split("/")[1:])
        if not after:
            continue
        if re.match(rf"(?:{size}|{MIX})(?:[/#,\s\d]|$)", after, re.I):
            continue                                  # '3JD/4JD&5JD/...': sizes
        if not (priced.search(before) or boxed):
            bits = [x.strip(" ,") for x in before.split("/") if x.strip(" ,")]
            if not (is_box(after.split("/")[0], sheet) and prices_start(bits, sheet) is not None):
                continue                              # '.../LAPINS/&2×2.5KG/...': a slip, not two offers
        if re.search(rf"(?:^|[/,\s])(?:{size})$", before, re.I) and re.match(rf"(?:{size})(?:[/#,\s\d]|$)", after, re.I):
            continue                                  # '2JD&2JDD/230': two sizes at one price
        pieces.append(before.strip(" ,/"))
        start = m.end()
    pieces.append(text[start:].strip(" ,/"))
    return pieces


def is_box(token, sheet):
    return bool(box_weight(token.strip(), sheet) or re.fullmatch(r"(?i)\dI?N1", token.strip()))


def offer_parts(piece, sheet):
    """An offer's '/' parts -> (general, sizes and prices). One without a price ends its general part at its
    box ('1C/SAN FRANCISCO/SANTINA/2IN1/5KG/,代卖': the rest is a comment)."""
    parts = [x.strip() for x in tidy_line(normalise(piece), sheet)[0].split("/") if x.strip()]
    start = prices_start(parts, sheet)
    if start is None:
        boxes = [i for i, x in enumerate(parts) if is_box(x, sheet)]
        start = boxes[-1] + 1 if boxes else len(parts)
    return parts[:start], parts[start:]


def parse_offers(line, state):
    """A line that may hold several offers joined with '&' -> ([Row], [what to check]), as parse_line. The later
    offers take the seller and the volume from the first, and what they leave out of brand, variety and box:
    '& BEAR/SANTINA/...' (new brand), '& PACIFIC RED/3JD/140' (new variety), '& 2IN1/5KG/JD/130' (new box).
    The volume is shared between the offers, those without a price too ('ROYAL DAWN/2.5KG/不动 & SANTINA/2JD/90':
    10 pallets for the Santina), and so are the pallets sold of the comment at the end ('走13P': 6.5P each).
    An offer that says its own volume ('&1P/DELECTA/...') keeps it."""
    sheet = state.get("sheet") or "CHERRIES"
    pieces = split_offers(line, sheet)
    if len(pieces) == 1:
        return parse_line(line, state)
    first_rows, why = parse_line(pieces[0], state, share=False)
    sheet = state.get("sheet") or sheet
    headings = SHEETS[sheet]
    general0, _ = offer_parts(pieces[0], sheet)
    v0 = {}
    read_general(list(general0), sheet, state.get("item"), v0, set())
    brand, variety = v0.get("BRAND", ""), v0.get("VARIETY", "")
    box0 = [x for x in general0 if is_box(x, sheet)]
    # an offer without a price ('RAINIER/2IN1/4KG/代卖 & LAPINS/...') has nothing to check
    checks = [c for c in (why or []) if first_rows or ("no price" not in c and says_a_price(pieces[0]))]
    by_piece = [first_rows]
    own_volumes = False                               # '&1P/DELECTA/...': that offer says its own volume
    for piece in pieces[1:]:
        parts = [x.strip() for x in tidy_line(normalise(piece), sheet)[0].split("/") if x.strip()]
        lead = "1C"
        if parts and re.fullmatch(rf"{NUMBER}\s*[PC板]", parts[0], re.I):
            lead, parts, own_volumes = parts[0], parts[1:], True
        general, rest = offer_parts("/".join(parts), sheet)
        names = [x for x in general if not is_box(x, sheet)]
        boxes = [x for x in general if is_box(x, sheet)] or box0
        if not names:
            names = [brand, variety]
        elif len(names) == 1:
            names = [brand, names[0]] if is_variety(names[0], sheet) else [names[0], variety]
        if v0.get("EXPORTER") and names[0] == brand and len([n for n in names if n]) == 2:
            names.insert(0, v0["EXPORTER"])           # 'TIGER(PRIZE)/SANTINA/... & LAPINS/...': Prize's too
        more, why = parse_line("/".join([lead] + [n for n in names if n] + boxes + rest), state, share=own_volumes)
        if not more and why and says_a_price(piece) and not any("no price" in w for w in why):
            checks.append(f"'{piece}' not read: {'; '.join(why)}")
        checks += [c for c in (why or []) if more and c not in checks]
        by_piece.append(more or [])
    rows = [r for rs in by_piece for r in rs]
    if not rows:
        return [], checks or ["no price in it"]
    seller, sold, vol = (column(headings, n) for n in ("SELLER", "SOLD VOLUME", "VOLUME"))
    who = v0.get("SELLER") or state.get("seller")
    comment = next((r.values.get(sold) for r in reversed(rows) if r.values.get(sold)), None)
    if not comment and not by_piece[-1]:              # '...JD/65 & POMAIRE/LAPINS/JD/2JD未定价,清': the last one has no
        words = read_prices("/".join(offer_parts(pieces[-1], sheet)[1]), sheet)[1]      # price, but says how it sold
        comment = "，".join(w for w in words if "定价" not in w and re.search(r"[一-鿿]", w)) or None
    total = v0.get("VOLUME")
    guessed = total is None
    if guessed:
        total = 20                                    # by sea and no quantity: one container
    for rs in by_piece:
        for r in rs:
            r.line = line.replace("\t", " ⇥ ")       # the whole line, as it came
            if who:
                r.values[seller] = who
            factor = 1 / (len(pieces) * len(rs))
            if own_volumes:
                if comment and not r.values.get(sold):
                    r.values[sold] = comment
                continue                              # each offer keeps the volume it says
            if comment and r.values.get(sold) in (None, "", comment):
                r.values[sold] = share_comment(comment, factor)
            r.red.discard(vol)
            r.check.discard(vol)
            if total is None:
                r.values.pop(vol, None)
                r.red.add(vol)
                continue
            part = total * factor
            r.values[vol] = int(part) if float(part).is_integer() else round(part, 2)
            if guessed:
                r.check.add(vol)
    if len(pieces) > 1 and not own_volumes:
        checks.append(f"{len(pieces)} offers in the line: the volume and the pallets sold shared between them")
    return rows, checks


# '电白燕2C', '港隆', '东进 9C' on a line of its own: the seller (and its containers) of the lines below
SELLER_HEADING = re.compile(r"^([一-鿿]{2,6})\s*(?:\d+(?:\.\d+)?\s*C)?$", re.I)
NOT_SELLER = r"午|早|晚|市|天|日|货|柜|价|行情|报|今|昨|新开"


# the market's own prices: '大行情集中开价：', '参考价格：', '价格区间：' and the lines under them ('好货：Santina/...')
REFERENCE_HEADING = r"大行情|集中开价|参考价|价格区间|行情价|reference price"
MARKET_LABEL = r"(?i)货|箱|牌子|quality|normal|good"
REFERENCE = re.compile(r"(?i)^\s*(?:normal|reference|参考价?|价格区间|行情价?)\s*:"
                       r"|^[^/:]{1,20}:.*(?:\bS?JD\d.*\bPD\s*\d|\bSJD\s*\d)")    # '好货二合一: ...SJD220-230, PD290-300'


def says_a_price(line):
    """Whether a line has a number that could be a price, once its volume, weights and sizes are taken out."""
    t = normalise(line).upper()
    t = re.sub(rf"{NUMBER}\s*[*X]?\s*(?:{NUMBER})?\s*K\s*G?", " ", t)
    t = re.sub(rf"{NUMBER}\s*[PC板件柜]|\d+#|\dI?N1|\d?J{{1,2}}[DL]{{0,2}}D?|{NUMBER}D\b|[A-Z]{{3,4}}\d{{6,7}}", " ", t)
    return bool(re.search(r"\d{2,}", t))


# ---------------------------------------------------------------- columns

FIRST_COLUMNS = {"DATE": "DATE", "REGION": "REGION", "ITEM": "ITEM", "TRANSPORT": "TRANS", "ORIGIN": "ORIGIN",
                 "EXPORTER": "EX", "BRAND": "BRAND", "VARIETY": "VARIETY", "VOLUME": "VOLUME",
                 "SOLD VOLUME": "SOLD", "WEIGHT": "WEI", "PACKAGE": "PACKAGE", "SELLER": "SELLER", "NEW": "NEW",
                 "GROWER": "GROWER", "CLASS": "CLASS"}


def column(headings, name):
    """The sheet's heading for one of our fields (their spelling varies: 'TRANSORT', 'WEIHT/NO', 'EXORTER')."""
    start = FIRST_COLUMNS[name]
    for h in headings:
        key = h.strip().upper()
        if key.startswith(start) and not (name == "VOLUME" and key.startswith("SOLD")):
            return h
    return None


CHERRY_ROWS = {"10": "XLD", "9.5": "JD", "9": "2JD", "8.5": "3JD", "8": "4JD", "10.5": "LD", "7.5": "5JD", "7": "6JD"}
# sizes the team writes under another column's name
SIZE_ALIASES = {"CHERRIES": {"SJD": "2JD", "SJDD": "2JDD", "PD": "3JD", "PDD": "3JDD"},     # the market's names
                "GRAPES": {"2J": "SJ", "JJ": "SJ"},
                "STONEFRUIT": {"2J": "JJ", "3J": "P"},
                "CITRUS": {"1X": "X", "1XX": "2X"}}
DROP_MIX = {"STONEFRUIT"}                    # 'all sizes' prices aren't typed on these sheets
CLASS_TWO = re.compile(r"(\d{1,3})B")         # stone fruit '20B': size 20, class 2
# varieties whose name doesn't say the fruit
VARIETY_ITEMS = {"CLARISS": "NECTARINES", "LUCIANA": "NECTARINES"}


# white cherries, by variety: they have no dark sizes (JD is J, XL and XLD are XLL...)
WHITE_CHERRIES = (r"(?i)rain|ranier|yellow|黄|白|\bgold\b|\bwhite ?gold\b|\broyal ann\b|\bemperor francis\b|\bstardust\b"
                  r"|\bsweet ann\b|\bearly robin\b|\bradiance pearl\b|\bberryessa\b|\bskylar rae\b")
WHITE_BRANDS = r"(?i)rain|ranier|yellow|黄|白"            # said in the brand, when the variety isn't a known one
LIGHT = {"XLD": "XLL", "LD": "LL", "JD": "J", "2JD": "2J", "3JD": "3J", "4JD": "4JL", "5JD": "5J"}


def is_white(variety, brand=""):
    if re.search(WHITE_CHERRIES, variety or ""):
        return True
    return not is_variety(variety or "", "CHERRIES") and bool(re.search(WHITE_BRANDS, brand or ""))


def dark_size(size):
    """'2JD', '9D', 'SJD' -> '2JD'; 'JDD' -> 'JDD'; None for a size that isn't dark."""
    size = size.upper().strip()
    size = SIZE_ALIASES["CHERRIES"].get(size, size)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)D", size)
    size = CHERRY_ROWS.get(m[1], size) if m else size
    return size if re.fullmatch(r"(?:\d?J|XL|L)DD?", size) else None


def place_prices(row, prices, unpriced, headings, white, guessed, checks):
    """Each size's price in its column of the row; what is to check goes to `checks`. A white cherry's dark sizes go
    in their light column (orange), unless that size has its own price in the line or there is no such column."""
    sheet = row.sheet

    def say(msg):
        if msg not in checks:
            checks.append(msg)
    own = {size_column(headings, s, sheet, white) for s in [*prices, *unpriced] if not (white and dark_size(s))}

    def place(s):
        """(column, moved or left for being dark in a white cherry)"""
        h = size_column(headings, s, sheet, white)
        dark = dark_size(s) if white else None
        if not dark:
            return h, False
        light = size_column(headings, LIGHT[dark], sheet, white) if dark in LIGHT else None
        if light and light not in own and light not in row.values:
            say(f"white cherry: {s} saved as {LIGHT[dark]}")
            return light, True
        say(f"white cherry with {s}: " + (f"{LIGHT[dark]} has its own price too" if light else "no light column for it")
            + ", left as it is")
        return h, True

    for s, price in prices.items():
        h, dark = place(s)
        if not h:
            what = "the price for every size" if s == "MIX" else f"size {s}"
            say(f"no column for {what} ({price}) in {sheet}: write it by hand")
            continue
        row.values[h] = price
        if dark:
            row.check.add(h)
        if s in SIZE_ALIASES.get(sheet, {}) and sheet == "CHERRIES":
            row.check.add(h)                          # SJD = 2JD, PD = 3JD: orange, to check
            say(f"{s} read as {SIZE_ALIASES[sheet][s]}")
        if guessed or (sheet == "CHERRIES" and price * 3 < max(prices.values())):
            row.check.add(h)
            if not guessed:
                say(f"{s} at {price} is far below the other prices: check it")
    for s in unpriced:
        h, dark = place(s)
        if h and h not in row.values:
            row.red.add(h)


def size_column(headings, size, sheet, white=False):
    """The heading of a size's column on a sheet, or None."""
    size = size.upper().strip()
    size = SIZE_ALIASES.get(sheet, {}).get(size, size)
    if sheet == "STONEFRUIT" and (m := CLASS_TWO.fullmatch(size)):
        size = m[1]
    if sheet == "CHERRIES" and (m := re.fullmatch(r"(\d?J)L?", size)):
        # the L of '2JL' is 'light' (as the D is 'dark'): it goes in the 2J column; 4J only has a 4JL column
        for want in (m[1], m[1] + "L"):
            for h in headings:
                if h.strip().upper().split(" ")[0] == want:
                    return h
    if size == "MIX":
        for h in headings:
            if h.strip().upper().replace(" ", "") in ("N/S", "NS", "S/N", "MIX"):
                return h
        return None
    if sheet == "CHERRIES":
        m = re.fullmatch(r"(\d+(?:\.\d+)?)D", size)          # '9.5D' = 9.5 row = JD
        want = CHERRY_ROWS.get(m[1], size) if m else ({"XL": "XLL", "L": "LL"} if white else {"XL": "XLD", "L": "LD"}).get(size, size)
        for h in headings:
            if h.strip().upper().split(" ")[0].split("(")[0] == want:
                return h
        return None
    if sheet == "BLUEBERRY":
        for h in headings:                                   # '18' -> '18+ (JJ)', '22' -> '22', '20' -> '20+'
            if re.fullmatch(rf"{re.escape(size)}\+?(?: \(.*\))?", h.strip()):
                return h
        return None
    for h in headings:          # '56' -> '56#', '32' -> '32(XL)', '4J' -> '4J', '1' -> '1', 'L' -> 'L (28)'
        key = h.strip().upper().replace(" ", "")
        if re.fullmatch(rf"#?{re.escape(size)}#?(?:\(.*\))?", key):
            return h
    return None


# ---------------------------------------------------------------- the whole file

HIGHLIGHT = "FFFF00"                          # a line highlighted in the paste box: Word's yellow


def text_lines(text):
    """WeChat text as copied (pasted in the app or saved as .txt) -> [(line, None)], the way the Word file's
    paragraphs come. A line starting with '&' carries on the offer above it ('&5KG/XLD/80'), so it's joined to
    it; the '�' WeChat leaves where it cut a long message goes."""
    return join_lines([(x, None) for x in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n")])


def join_lines(lines):
    """[(line, highlight)] -> the same with each '&...' line joined to the offer above it (highlighted if
    either part was) and WeChat's '�' taken out."""
    out = []
    for raw, colour in lines:
        line = str(raw).replace("\ufffd", "").strip(" \u3000")
        if re.match(r"^\s*[&＆]", line) and out and out[-1][0].strip() and is_price_line(out[-1][0].strip()):
            before, was = out[-1]
            out[-1] = (before.rstrip(" ,，/") + " " + line.strip(), was or colour)
            continue
        if out and re.search(r"[/／]$", out[-1][0].strip()):      # '寰果链/1C/DONPABLO/LAPINS/' and 'SANTINA/2.5KG/JD/60':
            before, was = out[-1]                         # one offer, cut in two lines
            start, first = normalise(before), re.split(r"[/&]", normalise(line))[0]
            if (re.match(rf"(?:[^/]{{1,30}}/)?\s*{NUMBER}\s*[PC板柜]\s*/", start, re.I) and not says_a_price(start)
                    and (is_variety(first, "CHERRIES") or is_box(first, "CHERRIES"))):
                out[-1] = (before.strip() + line.strip(), was or colour)
                continue
        out.append((line, colour))
    return out


def extract(path, year=None):
    """A Word file (or a .txt of WeChat text) -> Report."""
    if Path(path).suffix.lower() == ".txt":
        return extract_lines(text_lines(read_txt(path)), year, plain=True)
    return extract_lines(read_paragraphs(path), year)


def read_txt(path):
    """A .txt file's text: UTF-8 (as WeChat's text is saved), else the Chinese Windows encoding."""
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            text = data.decode(encoding)
            if encoding != "utf-16" or data[:2] in (b"\xff\xfe", b"\xfe\xff"):
                return text
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def same_offer(a, b):
    """Two rows are the same offer (another group sent it too) when everything but the seller and the comment
    is the same, and the sellers are the same or one of them doesn't say it."""
    if a.sheet != b.sheet:
        return False
    seller, sold, brand, exporter = (column(SHEETS[a.sheet], n) for n in ("SELLER", "SOLD VOLUME", "BRAND", "EXPORTER"))
    rest = lambda r: {h: v for h, v in r.values.items() if h not in (seller, sold, brand, exporter)}
    names = lambda r: (r.values.get(brand), r.values.get(exporter))
    sa, sb = a.values.get(seller), b.values.get(seller)
    if rest(a) != rest(b) or not (sa == sb or not sa or not sb):
        return False
    # the English summary (no sellers) writes some brands its way: 'EXPA' for 'EXPA健怡果', 'PRIMOREGOLD', 'DDC(OX)'
    return names(a) == names(b) or bool(sa) != bool(sb) and brand_key(*names(a)) == brand_key(*names(b)) != set()


def brand_key(*names):
    """The Latin names in a brand and its exporter, without spaces or order: '水果码头&OX', 'DDC' -> {OX, DDC}."""
    found = {re.sub(r"[^A-Z0-9]", "", x) for n in names for x in re.split(r"[&()/]|[一-鿿]+", (n or "").upper())}
    return {x for x in found if re.search(r"[A-Z]", x)}


def extract_lines(lines, year=None, plain=False):
    """[(line, highlight colour or None)] -> Report: headings set the market, date and product of the
    offers under them; each offer becomes its rows. plain: WeChat's text as it comes (no tabs to expect)."""
    year = year or date.today().year
    report, state = Report(), {"plain": plain}
    repeats = 0
    seen = {}                                         # the same report pasted twice: its lines -> their rows
    for raw, highlight in lines:
        line = raw.strip()
        if not line.strip():
            continue
        if is_price_line(line):
            if REFERENCE.match(normalise(line)):
                continue                              # 'Normal: SANTINA/2IN1/JD140-160': the market's range
            key = (normalise(line), *(str(state.get(k)) for k in ("date", "region", "item", "transport", "new", "seller")))
            if key in seen:
                for row in seen[key]:
                    row.highlight = row.highlight or highlight
                continue                              # the very same line again (forwarded twice): once
            rows, checks = parse_offers(line, state)
            if LOST_SIGN.search(line) and any(r.sheet == "CHERRIES" for r in rows):
                checks = (checks or []) + ["22.5KG taken as 2*2.5KG (5 kg, 2 in 1)"]
                for r in rows:
                    r.check.add(column(SHEETS[r.sheet], "WEIGHT"))
            seen[key] = rows or []
            shown = line.replace("\t", " ⇥ ")
            if checks is None:
                continue                              # e.g. an 'all sizes' stone fruit price: not typed
            if not rows:
                if says_a_price(line):
                    report.unread.append((shown, "; ".join(checks)))
                continue                              # no price in it (closed, consigned): left out
            kept = 0
            for row in rows:
                row.highlight = highlight             # highlighted in Word: every row it becomes stays so
                if not state.get("date") or not state.get("region"):
                    row.red |= {h for h in (column(SHEETS[row.sheet], "DATE"), column(SHEETS[row.sheet], "REGION"))
                                if h and h not in row.values}
                same = next((r for r in report.rows if same_offer(r, row)), None)
                if same:
                    seller = column(SHEETS[row.sheet], "SELLER")
                    sold = column(SHEETS[row.sheet], "SOLD VOLUME")
                    if row.values.get(seller) and not same.values.get(seller):
                        comment = same.values.get(sold)   # the one that says the seller wins
                        same.values, same.line = dict(row.values), row.line
                        if comment and not same.values.get(sold):
                            same.values[sold] = comment
                    elif row.values.get(sold) and not same.values.get(sold):
                        same.values[sold] = row.values[sold]
                    same.highlight = same.highlight or highlight
                    same.check &= row.check      # another line says it plainly: nothing left to check there
                    same.red &= row.red
                    continue                     # the same offer again: keep one
                report.rows.append(row)
                kept += 1
            if not kept:
                repeats += 1
            elif checks:
                report.notes.append((shown, "; ".join(checks)))
        else:
            text = normalise(line)
            if re.search(REFERENCE_HEADING, text, re.I) and len(text) <= 30:
                state["reference"] = True             # the lines below are the market's prices, not offers
            elif read_heading(text, state, year):
                state.pop("seller", None)
                state.pop("reference", None)
            elif state.get("item") and (m := SELLER_HEADING.match(text)) and not re.search(NOT_SELLER, m[1]):
                state["seller"] = m[1]                # '电白燕2C': the seller of the offers below it
                state.pop("reference", None)
    if repeats:                                       # nothing to do about them: said once, not line by line
        report.notes.append((f"{repeats} repeated line{'s' if repeats > 1 else ''}",
                             "the same offers were already there (another group, or the English summary): kept once"))
    return report


def extract_files(paths, year=None):
    """Several Word files -> one Report (rows in the order of the files)."""
    total = Report()
    for path in paths:
        r = extract(path, year)
        total.rows += r.rows
        total.unread += r.unread
        total.notes += r.notes
    return total


RED = "F4B6B6"                                # the line doesn't say it: fill it in
ORANGE = "FFC266"                             # worked out or corrected by the app: check it


def write(report, folder):
    """An Excel with a tab per China sheet that has rows (same columns as the final file, to paste the rows
    straight in) and a CHECK tab with the lines to look at. Returns its path."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    from .output import save_workbook

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    book.remove(book.active)
    red = PatternFill("solid", fgColor=RED)
    orange = PatternFill("solid", fgColor=ORANGE)
    for sheet, headings in SHEETS.items():
        rows = [r for r in report.rows if r.sheet == sheet]
        if not rows:
            continue
        ws = book.create_sheet(sheet)
        ws.append(headings)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append([row.values.get(h) for h in headings])
            for i, h in enumerate(headings, 1):
                cell = ws.cell(ws.max_row, i)
                if isinstance(cell.value, date):
                    cell.number_format = "DD/MM/YYYY"
                if h in row.red:
                    cell.fill = red                  # missing values stay red, even on a highlighted row
                elif h in row.check:
                    cell.fill = orange
                elif row.highlight:
                    cell.fill = PatternFill("solid", fgColor=row.highlight)
        for i, h in enumerate(headings, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = 14 if i <= 20 else 9
        ws.freeze_panes = "A2"
    if report.unread or report.notes:
        ws = book.create_sheet("CHECK")
        ws.append(["Line", "What to check"])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for line, why in report.unread:
            ws.append([line, f"Not read: {why}"])
        for line, why in report.notes:
            ws.append([line, why])
        ws.column_dimensions["A"].width = 90
        ws.column_dimensions["B"].width = 60
    if not book.worksheets:
        book.create_sheet("CHECK").append(["No prices found"])
    days = sorted({r.values[h] for r in report.rows for h in r.values if isinstance(r.values[h], date)})
    day = (days[-1] if days else date.today()).strftime("%d-%m-%Y")
    return save_workbook(book, folder / f"China prices {day}.xlsx")
