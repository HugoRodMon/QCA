# DQS Apps

The team's little apps in one window (repository: QCA, Quality Control Apps). Download `DQSApps.exe` once;
it keeps itself up to date (see "Releases and auto-update"). The window is drawn by Microsoft Edge WebView2, which comes
with Windows 11 and up-to-date Windows 10; if it's missing, the app says where to get it.

| App | What it does |
|---|---|
| **Loot** (Price Extractor) | Daily supplier price lists to Excel, in the final files' columns. Most of this document. |
| **Pixie** (Image Editor) | The same edits on many pictures: rotate, mirror, cut to a ratio, resolutions, brightness, contrast, colour, sharpness, format. Opens any picture (HEIC, JFIF, JXL, AVIF, GIF, TIFF...); **Only convert** saves them as JPG/PNG/WEBP without edits. When a cut is used, drag a picture in the preview to move what's kept for that picture only; the mouse wheel over the preview (or the Zoom slider) zooms that picture inside its shape, up to 5 times; *Keep* moves it to a side (it says Custom once placed by hand). Originals are never changed. |
| **Harvest** (Fruit Counter) | Marks every fruit on a picture (or every berry, bunch, punnet...); you check and correct the marks. Saves an Excel with the counts and the marked pictures. **Read pressure** reads the pressure gauge on photos. |
| **Draft** (Remarks) | Paste an inspection report from the website; the remark (and one line per box) comes out of the client's template, ready to copy. |
| *Private apps* | Only with the secret key: see "Private apps". |

## Loot (Price Extractor): China

The switch next to the Price Extractor's title (**Europe | China**) opens the China side. It reads the WeChat
market reports **as WeChat sends them** (pasted into the box, or a .txt dropped into it), and also the cleaned Word
file the team used to make from WeChat, and writes `China prices DD-MM-YYYY.xlsx` with a
tab per product (CHERRIES, BLUEBERRY, CITRUS...) in **the same columns as "PLANILLA PRECIOS PARA DIGITAR.xlsx"**,
so each tab's rows can be pasted straight into the same tab.

- Headings set the market (Shanghai → SH, Guangzhou → GZ, Gaobeidian → GBD, Jiaxing → JX; a new market is one
  line in `REGIONS` in `pricex/china.py`), the date (11-6, 11.7, 2026-11-7, or day first: 15-12-2026) and the product ("Chilean air-freight
  cherries" → CHERRIES, AIR, CHILE; it's OCEAN unless the text says air; "Peru:3C" → PERU; "Domestic blueberries" → LAND; cherry plum / pluot / metis (heading or variety) → CHERRY PLUMS on the STONEFRUIT tab; "old goods" → NEW = OLD).
- Each line: `seller/volume/brand/variety/weight/size price,...,how it sold`, as in the team's tutorial
  ("Precios para digitar"): 1C = 20 pallets and OCEAN; by sea with no quantity = 1C (orange), unless sold out; `2*2.5KG` / `2IN1` → 5 kg, CARTON 2 IN 1;
  avocados 4-5.6 kg CARTON, 10 kg PLASTIC; blueberries without a weight 1.5 kg; `20#22#120` = both sizes at 120;
  for cherries `2J/2JD/270` goes in the size just before the price (2JD); a range is its lower price
  (2500-2600 → 2500); the text after the prices is SOLD VOLUME. A line with two weights is split into two rows
  that share the volume (1C → 10 + 10 pallets).
- **Colours**: red = the line doesn't say it (volume, weight, variety, a size without a price); orange = the app
  worked it out or corrected it (a tab inside a price, `10` read as 10P, a misspelt variety in `SPELLINGS`, the
  first name taken as the seller when there's no volume). Two offers in one paragraph (Shift+Enter) are two rows.
- **Tabs**: each line is `general ⇥ sizes and prices ⇥ comment`, as the team prepares it. A line with a tab missing
  is split by guessing and listed under "To check" (check the row); if its prices can't be found it isn't read and
  the list asks to add the tabs. Sizes typed under another column (`SIZE_ALIASES`): cherries JL/2JL/3JL → J/2J/3J
  (the L is "light", 4J → 4JL), white cherries (`WHITE_CHERRIES`: Rainier, Gold, Royal Ann, Skylar Rae...) in dark
  sizes → the light ones (JD → J, 4JD → 4JL, XLD → XLL, LD → LL, orange to check), grapes 2J/JJ → SJ, stone fruit 2J → JJ and 3J → P, mandarins 1X → X and 1XX → 2X.
  Any other size without a column is listed to write by hand. "One price for every size" (统价, 不分规格, all
  size, MIX) goes in N/S (or NS, S/N, Mix); stone fruit doesn't keep it, so those lines are left out.
  Imported blueberries with no country are PERU (Chinese ones, LAND, have none).
- Red cells: the line doesn't say it (a cherry box's weight). The CHECK tab lists lines that couldn't be read and
  lines that were in the file twice (kept once).
- **Sizes then prices** (`15+/18+/65/75`): when there are as many prices as sizes, they pair one to one
  (15+ = 65, 18+ = 75); one price after several sizes is for all of them (`18+/20+/75`); other counts are
  listed to check. A size left before the first tab (`.../L25/15+/ ⇥ 18+/70/90`) is moved to the prices and
  listed to check; an empty part (`鹏升//2P`) is ignored.
- **WeChat's own text** (the paste box): no tabs needed, so a clean line isn't orange for that. A seller on a line
  of its own (`电白燕2C`, `港隆`, `东进 9C`) is the seller of the lines below it, till the next heading. Several
  offers joined with `&` become a row each: `& BEAR/SANTINA/...` (new brand), `& PACIFIC RED/3JD/140` (new
  variety, same brand and box), `& 2IN1/5KG/JD/130` (new box); they share the seller, the volume and the comment
  at the end (`C&L`, `SANTINA&SWEET ARYANA`, `XLL&XLD/100` stay as they are). A line starting with `&` carries on
  the line above. Lines without a price (关柜, 不动, 代卖, 未定价) are left out; the market's price ranges
  (`Normal: ...`, 价格区间) too. No product heading but a cherry variety in the line (`*FECHA 18/12*` then
  `CAOHUO/ALSU/SANTINA/...`): cherries, ITEM orange. Under `昨天下午` (yesterday afternoon) the date is the day
  before the report's (orange). Stone fruit: the plain numbers after the weight are sizes (`9KG/48/52/150 56/140`),
  a count after the seller is boxes (`佳果源/312/...`), and `WHITE NECTARINE` under a peach heading is NECTARINES
  (so are CLARISS and LUCIANA). A size with a B is class 2: `20B160` = size 20 at 160, CLASS `CLASS 2` (a row of its own if the
  line also has class 1 sizes). An `&` offer that says its own volume (`&1P/DELECTA/...`) keeps it.
  Cherries: `J+`, `JD#` are J, JD; `JD开125` (opened at 125) is JD at 125; `22.5KG` is `2*2.5KG` (orange); a line that
  ends in `/` with its variety or box on the next one is joined to it; `,LAPINS/2.5KG/3JD/120` after a price is another
  offer; the same line under two sellers is two offers. The English summary's repeats are found even when it writes the
  brand its way (`EXPA` / `EXPA健怡果`), and all the repeats are one line in CHECK.
  Cherries: SJD is 2JD and PD is 3JD (orange); `2合1/5公斤` is 2IN1/5KG; an offer with no weight
  (`华东/RED PIG/SANTINA/2N1/2JD/190开`) is read too; the market's summaries (`好货二合一：...SJD220-230，PD290-300`,
  `Good quality: ...`) are left out with the price ranges. Counts like `整柜21C+散货136P=27.8C` are never a date.
- **Brands, varieties and `&`** (cherries): a line needs a brand and a variety; without one it's left out and listed
  (`1C/GOLDEN WHEEL/2.5KG/JD/70-75`; MIX is no variety). The market's own prices are left out without a word:
  lines with a variety but no brand, seller or volume, and those under `大行情集中开价`, `参考价格`, `价格区间`.
  `ROYAL DAWN&SANTINA`, `SANTINA&LORENZ`, `SANTINA/KORDIA` (two varieties) and `DRAGON&SAN CLEMENTE` (two brands) give a row each
  (`C&L` stays one: names of 3 letters or more are split); a variety written twice (`SANTINA/SANTINA`) is kept
  once. `SAN`, `SANTIN`, `SNTINA`, `SANTIMA`... are SANTINA (orange, with a note). No weight and no `2IN1`: 2.5 kg carton (orange); no
  volume: one container, 20 pallets (orange), sold out or not. `&` before a box after sizes is a new offer
  (`.../4JD&5KG/XLD/70`); with no sizes before it, a slip (`.../LAPINS/&2×2.5KG/...`).
  `&` starts a new offer after a price or once the box is said (`.../2IN1/5KG/,代卖 & LAPINS/...`); an offer
  without a price still takes its share. The volume and the pallets sold in the comment are shared equally
  (`1C ... 走13P`, two offers: 10 pallets and `走6.5P` each). A container number (`MSGU9305779/`) and a stray
  number before the seller (`160/广恒/1C/...`) are left out; a variety among the sizes is still the variety;
  `2NI1` is 2IN1, `2IN1/5/` is 5 kg, a crate word with no other brand is the brand (`&胶框/SANTINA/10KG`),
  `PREMIUM` first is the brand. `2J-4J all size 50` puts 50 in 2J, 3J and 4J; `0.5C` after the sizes is how
  it sold, not a price; one size priced twice keeps the first (orange). Brands and varieties are in capitals.
- **The same offer once**: a report forwarded twice gives each line once. Two groups sending the same offer (same
  market, date, product, origin, transport, brand, variety, box, volume, sizes and prices) give one row; only the
  seller and the comment may be missing from one, and the one with the seller wins (the comment of the other is
  kept if it has none). Different sellers: two rows.
- **Highlights are kept**: in the paste box, select text and press Highlight (or Ctrl+H; Remove highlight takes it
  off): every row of that line comes out yellow in the Excel. A line highlighted in Word (text highlighter or shading, most of the line) comes out
  in the same colour on every row it becomes (a line split into two weights: both rows). Red cells stay red.
- Code: `pricex/china.py`. The sheets' columns are in `pricex/data/china_sheets.json` and the varieties already
  used in each sheet in `pricex/data/china_varieties.json` (to split "FORTUNESWEET ARYANA" into brand and variety).

Tested on Shanghai.docx against what the team typed: 65 of 71 rows identical; the rest are weights the WeChat
line doesn't give (red, to fill in) and two prices the team took from elsewhere.

## Draft (Remarks)

Click the Report area and press **Ctrl+V** with the report copied from the website (the summary on top and the boxes
table), or the same report pasted into Excel first. Nothing is saved on the PC: the report stays only while the app
is open.

- **Column names**: the website draws them as pictures of rotated text. The app reads them (the picture's own text,
  its address, or OCR). A name it can't read shows as a yellow box to type it in; any other name can be clicked and
  corrected (the website cuts long names short: 'Dry stem (slight mo'). Typed names win over the pictures next time. Once all are known, the column
  order is remembered for that website template ("Apples - Fresh Pride"), so the next paste, even from Excel where
  the pictures become `#VALUE!`, gets them by itself.
  The website only shows the columns that have a value, so each paste of a template can show a different set:
  every set is kept, with the kind of values each column held (%, text, numbers of so many digits). A paste is lined
  up with those sets (any of their columns may be missing) and a column only gets a name when every way of lining
  it up agrees, so an ambiguous one stays empty to read from its picture or type in, never a wrong name.
  (`match_layout` in `remarks/report.py`.)
  It's remembered per business partner too (two clients can have different columns under the same template
  name), and a remembered order isn't used when its names don't suit the values (a measurement over percentages,
  a defect over plain numbers): then the names are read from the pictures or typed in.
- **Europe version of the website** (qcnew.dqualitysurvey.com): pasted the same way. Its column names are text and its
  defects come without the % sign (empty = not found), so every number column that isn't a measurement (brix,
  pressure, weight, photos, mark...: `MEASURES` in `remarks/report.py`) is taken as a defect.
- **Summary values**: Inspection Date, Inspection Place, Origin, Container Nr and Receiver can be clicked and
  corrected (or filled in when the report doesn't have them), for the report on screen only.
- **Client and product**: from the summary's Business partner and the Product column; change them to use another
  template. The template is chosen exact client + product, then the client for any product, then the product for
  any client, then the default.
- **Defects**: every defect column with its average incidence (over the boxes where it was found, as the team writes
  it) and in how many boxes. Untick the ones not to name in `[defects]`.
- **Template** (left, editable) and **Remark** (right, to copy). Placeholders in square brackets: the chips under
  the template insert them (a lit chip is already in the template: clicking it takes it out; Ctrl+Z undoes). Every summary label also works (`[vessel name]`, `[temptale]`, `[receiver]`) and so does
  every column (`[count]`). Box lines (one per box) have their own template, e.g. `[weight check]`.
- `[defects]` gives each defect's average (`bruises (2.82%)`), `[defects name]` only their names, `[defects range]` its lowest and highest over the
  boxes (`decay (0.0 - 3.5%)`). `[packages]` gives every packaging whole (`10.0 kg plastic boxes and 4.0 kg carton boxes`);
  `[package]` (one) keeps packs as written (`12x125g`; `8*400g` is written `8x400g`) and gives boxes by weight (`18.0 kg`).
  `[place]` is the Inspection Place, or Position + Destination when the report has those instead
  (`Shanghai, China`). Each box line's weight check uses that box's own packaging. `[temperature recorder]`: 'Temperature recorder is attached to the report.' (recorders are, for more than one) or
  'Temperature recorder was not found.'
- `[brands]` gives the brands with their word: `Gato label`, `Gato and Pomaire labels` (`[brand]`, only the names).
  Templates that still say `[brand] label` are read as `[brands]` (`_current` in `apps/remarks.py`), and a saved shared
  copy keeps a `brands` placeholder of its own for the PCs with an older version.
- **Quality / Condition groups** (Camposol): the small tag on each defect (– / Q / C) puts it in a group, saved on
  this PC; *Save groups for everyone…* (templates key) shares them. `[quality defects]` and `[condition defects]`
  give 'an average of 6.64% quality defects' (the average of every non-zero value of the group's defects);
  `[quality defects %]` / `[condition defects %]` give the number alone. `[defects by grower]`: for each grower
  (the Grower column), its ticked defects with their range: 'grower D14914, skin defects (0.0 - 3.8%) ... and
  grower D6827, ...'.
- **Phrases**: ready-made sentences under the template; a click adds one where the cursor is (in the remark or the
  box line template, whichever was clicked last). *Edit phrases…* (templates key) changes the list for everyone,
  one phrase per line; they can use placeholders.
- **Placeholders…** (templates key): change what each placeholder says it means, and add your own, made of text and
  other placeholders (`[pack line]` = `Packaged in [package] [box type] boxes`). Saved for everyone with the templates.
- **Fresh Pride + Apples** (from the team's sheet): the remark adds the average weight, the category split worked
  out from the defects (2nd cat / non standard / waste lists) and the grade (each box gets its worst defect's grade
  from the tolerance tables, the final grade is the average). The rules are in `remarks/data/templates.json`.
  The pasted table also shows each box's 1st cat / 2nd cat / Non standard / Waste (green, worked out from its
  defects) in pieces of fruit (of the box's count) and in % (into the report's own columns when it has them).
  *Copy quantities* and *Copy %* copy each block, one line per box.
- **Marks per box** (Reina Sur, "Cherries - Destination" template only): a table with each box's brand type (Premium,
  Cat 1 or STD: the tolerances used, from its brand) and a mark per defect plus Sum QC and Sum CD, ready to copy. The
  comment of each box comes in *Box remarks* (a box line template, if any, is added after it), and the Q / C tags of
  its defects come from the tolerances. Each defect has the % where a 2 starts and the % where a 1 starts (8 and 12: 7.9% is a 3, 8% a 2, 12% a 1; 0 = anything found is a 1); the comment takes the lowest
  mark. Quality or condition is column A of the sheet's "Tolerancias" (insect injuries, dry stem and slight pitting
  are condition); soft fruit and sensitive are marked on their own, in neither sum; odd taste has no tolerance. A brand not in the list is marked with STD and shown in red. The
  rules are in `remarks/data/marks.json` (`remarks/marks.py` works them out); another client is one more entry there.
- **Everyone's templates**: *Save as everyone's template* changes the template for everybody (that client and
  product, the client for any product, or the default). It needs the **templates key** (asked once per PC; it's in
  `private_apps/TEMPLATES_KEY.txt`, made by `tools/lock_remarks.py`). The shared copy is a file on the team's Google
  Drive (`remarks/remark templates.json`) that every PC reads without a key; the last copy is kept for when there's
  no internet, and the templates that come with the app are used until there is a shared copy.

## Harvest: Read pressure

The switch at the top of Harvest changes between counting fruit and reading the pressure gauge (Baxlo F0, 0 to 100).
Drop the photos: each one is read by itself (about 0.1 s), however the gauge is turned. The dial is shown straightened with
the value marked outside the scale, to check at a glance. To correct: type the value, click on the scale, or use the left and
right arrows; Enter confirms and goes to the next one to check. Doubtful readings are marked with **!**, and a photo
without a gauge gets no value. Saves `Fruit pressures.xlsx` (value, what was read, corrected or not, average, lowest, highest).

`apps/pressure_model.py` reads, `apps/pressure_reader.py` and `ui/pressure.js` are the screen, and `models/README.md`
says how the models were trained. Only this model of gauge can be read: another one needs its own training.

## Harvest (Fruit Counter)

1. Drop the pictures. Each one is counted when you select it.
2. **Count** says what counts as one:

   | Count | Counts |
   |---|---|
   | Fruit & vegetables | each piece (the default) |
   | Grapes | berries, or bunches |
   | Bananas | fingers, or hands |
   | Tomatoes on the vine | tomatoes, or trusses |
   | Berries in punnets | berries, or punnets |
   | Asparagus, from the cut ends | spears |
   | Cauliflower, broccoli, lettuce | heads |

   Groups (bunches, hands, trusses, punnets) need one of them measured first: the screen asks for it.
3. **Check the marks:** left click adds, right click removes, the wheel zooms, drag moves around, Undo (Ctrl+Z).
4. If it's off, **Measure one** (drag across one, edge to edge): it counts again looking for things of that size
   **and colour**. **Count again** keeps using it. The *fewer / more* slider changes how strict it is.
5. **Save results**: `Fruit counts.xlsx` (count, what was counted, found automatically, added and removed by hand)
   and a copy of each picture with its marks numbered.

It counts with an AI model that outlines things in a picture (MobileSAM, in `models/`, run on the computer's
processor; see `models/README.md`). The model reads the picture once, then is asked "what is here?" at the likely
middles of things and across the picture; outlines alike in size, colour and shape are counted. A group is asked
about with a box of its size, because at one point on touching bunches the model answers "this berry" or "all the
grapes". The counting is in `apps/fruit_model.py` (its settings are at the top). Without the model files the
plain counter in `apps/fruit_count.py` is used.

How well it does (59 example pictures counted by hand; "within 10%" = at most 1 wrong in 10):

| | Within 10% | Exact | Time per picture |
|---|---|---|---|
| Automatic | 49 of 59 | 34 | about 5 s |
| One fruit measured | 50 of 59 | 37 | about 2.5 s |
| Plain counter (before), one fruit measured | 27 of 59 | – | under 1 s |

Hardest: lobed or irregular things counted automatically (peppers by their lobes: measure one), fruit hidden
under others in a full box, and empty tray cells next to a few fruit. Big piles take longer: about 30 s for
350 grapes. The first count after opening the app also loads the model (a few seconds).

### Sharing corrected counts (to make the counter better)

With the **team key** (typed once per PC: "Help improve counting" under Save results), every picture saved with
*Every mark checked* ticked is sent to the team's Google Drive as a lesson: a smaller copy of the picture, what the
counter found and what the person corrected it to, with the count mode and the measured fruit. Lessons wait in
`%APPDATA%\PriceExtractor\lessons` and are sent in the background, so saving never waits on the internet.

- They go to the shared drive "Fruit Counter lessons" through a Google service account that is only a
  **Contributor** there: it can add files and can't delete any. Its key is in `apps/locked/lessons.enc`, encrypted
  with the team key; the key file itself (`dqsapps.json`) is never in the repository.
- `python tools/fruit_lessons.py` downloads the new lessons, to tune the counter on them; the improved settings are
  then published as a normal version.
- New team key or new service account: `python tools/lock_lessons.py <key.json> <shared drive id> [--new-key]`
  (the team key is kept in `private_apps/TEAM_KEY.txt`).

## Private apps

"Unlock more apps" in the sidebar asks for the secret key. Without it these apps can't be used or read, not
even their names: `apps/locked/apps.enc` is encrypted with the key, and the key isn't stored in the program or on
GitHub. Their source and the key are only in `private_apps/` on the maintainer's PC (git ignores that folder), so
**keep a safe copy of it**: they can't be recovered without it.

- Change a private app: edit it in `private_apps/`, run `python tools/lock_apps.py`, commit `apps/locked/apps.enc`
  and publish a version.
- Change the key (e.g. someone leaves): `python tools/lock_apps.py --new-key`, commit, publish a version, and give
  the new key to whoever should keep access.
- A private app is a `.py` file with a class `Api(host)` (what its screen can call) and the strings `HTML` and `JS`
  (its screen; `view`, `app`, `dqs` and `hooks` are available in the JS), listed in `tools/lock_apps.py`. It can only use libraries
  the program already bundles (add others to `hiddenimports` in `DQSApps.spec`).

# Price Extractor - Europe

Reads the daily price lists (pdf, WhatsApp .txt, saved web page .mhtml, Excel, pictures) and writes the prices
in the same columns as the final Excel files on OneDrive, ready to paste.

## Daily use

1. Open DQS Apps and choose **Price Extractor - Europe**.
2. Drop the day's price files anywhere on the window (or a whole folder). The supplier of each file is shown.
3. Click **Extract prices**. The results appear on the right: the Excel files, and tabs for anything to look at.

The output folder gets:

| File | What |
|---|---|
| `Prices DD-MM-YYYY.xlsx` | One tab per supplier whose final file is a single table (Anaco Greeve, Kissao, Timerfruit...) |
| `<Supplier> DD-MM-YYYY.xlsx` | One file per supplier whose final file has **a tab per species** (Verdi, Olympic, Van der Lans, Jaguar, Everest, Fruitfactor, Westfalia). Same tabs and size columns as the final file. |

Yellow header cells are columns or tabs that don't exist in the final file yet (a new size, a new species).

The results also list:
- **Not extracted**: a product the extractor doesn't know. Add it to
  `pricex/data/species.json` (see below) and run again.
- **Not processed**: files whose supplier wasn't recognised, or whose layout changed so much the parser failed.

Command line alternative: `python extract.py "folder or files" -o "output folder"`

## Rules applied to every supplier

- **Prices printed in red** (in pdfs) may not be final: the summary says how many there are. Fruitfactor's red
  prices are not final ('Prices are EXW...' in red): they're left out of the Excel and listed in the price checks.
  For the others (C.Gottmann, Olympic, Everest Fresh) they're kept and marked red, and listed.
- Only rows with a numeric price ("POR", "On request", "exp", dates... are skipped).
- Grouped sizes are split into one row per size: `6/7`, `8-9-10`, `12 & 14`.
  A range follows the species' real sizes (`size_series` in `species.json`): mangoes `6-12` -> 6, 7, 8, 9, 10, 12;
  avocados `10--24` -> 10, 12, ... 24. A range Excel turned into a date (`01/10/2020` = "10-20") is read back as 10 to 20.
  Species without a series only expand `a--b`; `6-8` stays 6 and 8.
  Kept as one size: `Mix 12-16`, mandarin counts like `2-105`.
- `250g +`, `250+gr` become `250+`.
- Several origins are split the same way: `Dom. Rep. / Colombia` -> one row for Dominican Republic and one for
  Colombia (also `CH/COL/GUA`, `Ecua / Col`). Only split when every part is a known country (`origins.json`).
- **Price check**: each price is compared with the other offers of the same product (species, variety, origin,
  weight, box pp, packing; any brand or size). A price 3x above or below the usual one is a typo
  (e.g. Torres' Palmer 6/7 at €76 when the rest is €6-7):
  - if the same size is already offered at a normal price, the wrong row is **dropped**;
  - otherwise it's **kept with the price cell in red**.
  Both appear under "Price checks" in the results. The 3x limit is `OUTLIER` in `pricex/base.py`.
- Rows that are exactly identical are kept only once (the log says how many were removed).
- **Per kg check** (never removes anything, only marks the price red and lists it under "Price checks"):
  - labelled per kg but priced like a box: more than €25/kg, or price x box weight above €150
    (bins labelled per kg are normal and not flagged);
  - priced like a kg without saying so: under €0.15 per kg of box weight, a bin (100 kg or more, or "bin"
    in the text), or under €1 when no weight is given.
  The limits are at the top of `check_per_kg` in `pricex/base.py`. In the per-species files, a group goes into its
  own column if the final file already has one (e.g. Verdi plums `45/50`).
- Pack sizes like `12x100`, `10x500gr` go to DETAIL; the size becomes `N/S`.
- Empty variety becomes the species name. Species are written in plural (`Mangoes`, `Avocados`).
- "By air", "RTE"... go to TYPE, always: when the supplier's final file has no TYPE column, the Excel adds it at
  the end (yellow, new), so the columns before it stay where the final file has them. Four Seasons: the WhatsApp
  text and the pdf price list ("WE OFFER YOU TODAY", price on the line below; "Expected", "P.O.R." left out).
- Origins are written the way each final file does: codes (`RSA`, `BR`) or names (`South Africa`).

## Price lists sent as pictures

Pictures (png, jpg, webp...) are read with OCR, so the extractor works when a supplier sends a screenshot
instead of a pdf (so far: Kissao). The file name doesn't need the supplier: it's recognised from the text.

- Two OCR engines read the picture: RapidOCR (best for names and sizes) and the OCR built into Windows
  (best for numbers). Prices come from Windows' reading; sizes and varieties are compared between the two.
- Misread words are corrected to known words: species, countries, `data/ocr_words.txt`, and every
  variety already typed in the final files (rebuilt by `tools/update_templates.py`).
- **Nothing is guessed.** Rows where the two readings disagree, something is missing, or a variety could
  only be read once are kept but marked red, with the reason in the report. The report also says the file
  came from a picture: compare the rows with it before using them.
- Small pictures read worse. If a supplier can send the pdf or a bigger picture, that's always better.

## When something changes

**A new product** (e.g. "Rambutan" shows up as not extracted): open `pricex/data/species.json` and add it under
`species`, with the words suppliers use for it:

```json
"Rambutans": ["rambutan", "rambutans"],
```

A species listed under `variety_wins` wins over the product's own: "Plums" with variety "Metis" or "Pluot" →
Cherry Plums.
Products you never want go under `ignore`. Labels that belong in the TYPE column instead of the name go under
`type_words` (e.g. `"fairtrade": "FAIRTRADE"`: "Fairtrade Limes" -> Limes with TYPE = FAIRTRADE).
Codes a supplier uses instead of the variety name go under `variety_codes` (e.g. `"329-5": "Gem"`).
Fixed packaging for a species and box weight goes under `packaging_rules`: grapes of 5 kg are
`CARTON 10X500G` when the list says carton or nothing about the packaging; if it mentions another
packaging listed in `unless` (foam, wood, plastic, bags...), the supplier's packaging is kept.
Varieties that identify a species on their own (when a supplier
writes just "Keitt") go under `varieties`.

**A new country spelling**: add it to `pricex/data/origins.json`.

**You added a column or a tab to a final Excel**: copy the final files to a folder and run

```
python tools/update_templates.py "folder with the final files"
```

A final file with more than one tab automatically produces a separate file; one tab means a tab in the combined file.

**How files are recognised**: the file name is not trusted. A file belongs to a supplier when its text contains one of the supplier's `match_text` identifiers (web domain, e-mail, company name, Chamber of Commerce number), or, when there is none (WhatsApp messages), when its layout matches the supplier's `layout_hints` and the supplier's parser reads real products from it. The name only breaks ties (typos are fine). If the name and the content disagree, the content wins and the log says so; files that match no supplier are listed as not recognised. When adding a supplier, give it identifiers and layout hints.

The one exception is **Unknown** (`pricex/suppliers/unknown.py`): prices from sources we don't know,
collected in a file named `Unknown DD-MM-YYYY.txt`. It has no identity to look for, so the name decides.
It reads a product heading (`*Mango Brazil update*`), an optional variety line (`Kent`) and sizes with their
prices (`X 5. 1x280 : 6.25€` = size 5, 1 pallet of 280 boxes; `5kg size 14 = 1.5 pallets` followed by
`7.50€ / box` = that price for the sizes above). The pallets go to DETAIL (`1x`, `1.5P`) and GGN numbers are
skipped. When the box weight isn't given, mangoes get 4 kg; anything else stays empty, in red. Each new Unknown layout is added to the examples
at the top of that file.

**A supplier changed its layout, or a new supplier**: each supplier is one file in `pricex/suppliers/`
(e.g. `kissao.py`). The top of each file shows what the layout looks like. To add a supplier, copy the one
whose layout is most similar, change `name`, `final_file`, `match_names` (words in the file name) and the
reading part. It's picked up automatically.

Two tools help:

```
python tools/pdf_lines.py "Supplier 27-10-2026.pdf"                      # how the pdf is seen, with positions
python tools/check.py "Supplier 27-10-2026.pdf" "SUPPLIER final.xlsx"    # compare with what's in the final file
python tools/check.py "folder"                                           # check every price file in a folder
```

`check.py` compares sizes and prices against the rows already in the final Excel for the same date, so
after typing a day by hand you can confirm the extractor would have produced the same.

## Releases and auto-update (for the team)

The team uses `DQSApps.exe` from the GitHub Releases page. It checks GitHub when it opens and every 30
minutes while it stays open (so a version published during the day reaches people who keep it open). When there
is a newer release it offers to update (once per version: 'Later' isn't asked again until the next one): it downloads the new exe, replaces itself and restarts.

**Publishing a new version** (after committing and pushing your changes):

```
git tag v2.1.0
git push origin v2.1.0
```

The GitHub Action (`.github/workflows/release.yml`) builds the exe on a Windows machine, checks that it starts
and loads every supplier, and publishes it as release `v2.1.0`. Versions are compared as numbers
(v1.10.0 is newer than v1.9.0); always tag higher than the last release. The Action writes the version and the
repository name into `version.py` itself; you never edit them.

**For the team, once:** download `DQSApps.exe` from the latest release and put it in a folder they can
write to (Desktop, Documents, `C:\Users\<name>\DQSApps`), not in `C:\Program Files`. The first time,
Windows SmartScreen may say "Windows protected your PC": More info -> Run anyway. Updates don't ask again.

Notes:
- The repository must be **public** for the update check to work without passwords.
- `species.json`, `origins.json` and the column templates are inside the exe: to change them for everyone,
  change them in the repository and publish a new version.
- Each release has the same program twice: `DQSApps.exe`, and `PriceExtractor.exe` for apps installed before the
  suite (up to v1.0.7), which only look for that name. Those keep their file name on the user's PC, so shortcuts
  still work. Drop that copy from `release.yml` once everybody is on v2.
- Settings (output folder) are kept in `%APPDATA%\PriceExtractor`, so they survive updates.
- `DQSApps.exe --update` updates without asking; `DQSApps.exe --extract <folder> -o <out>`
  runs without a window and writes `report.txt`.
- Build locally (optional): `pip install -r requirements.txt pyinstaller`, then `pip install --no-deps rapidocr-onnxruntime` and `pyinstaller DQSApps.spec`.

## Files

```
dqs.py                  opens the window and connects the screens to the apps
ui/                     the screens: index.html, style.css, shell.js (sidebar, update card, unlock), one .js per app
apps/                   the work behind each screen: price_extractor, image_editor + image_tools,
                        fruit_counter + fruit_count, locked (private apps), common (settings, files, the Host)
extract.py              command line
pricex/
  suppliers/            one parser per supplier (+ _common.py, _pdf.py helpers)
  data/species.json     species names, aliases, ignored products
  data/origins.json     countries and their codes/spellings
  data/templates.json   columns and tabs of each final file (made by tools/update_templates.py)
  normalize.py          shared rules (prices, sizes, weights, origins)
  output.py             Excel writing
tools/                  check.py, pdf_lines.py, update_templates.py
```

Needs: `pip install -r requirements.txt`, then `pip install --no-deps rapidocr-onnxruntime`
