# Cited sources and their readings

This directory records the sources the simulator is founded on. Each entry in
§ "The documents" gives the full citation, with its DOI or PMID, which leads to
the source. Extraction notes in this directory give each value taken from a
source, with its page. The directory holds no full texts (§ "Redistribution").
The project owner keeps copies in a private repository, the private corpus
(§ "Where owner-supplied full texts live now").

**Being listed here does not make a source the authority for a stored value.**
The model document decides that. It ranks sources in three tiers
(`docs/PARAMETERS.md` § "Source hierarchy: what may be cited as the authority for a
value"):

1. **Tier 1, primary measurement**: a study that measured the quantity in the
   population and conditions the model represents. Only this tier may be the
   authority for a stored value on its own strength.
2. **Tier 2, secondary synthesis**: a review, textbook or monograph that
   collects measurements without making one.
3. **Tier 3, reference implementation**: another simulator's parameter set,
   such as Gas Man's.

A tier 2 or tier 3 source can be the authority for a stored value only on a
recorded decision.

## The documents

### Allott, Steward & Mapleson 1976 — halothane in individual dogs

**Not held here. Held in the private corpus.** The project owner supplied it on
2026-09-27.

> Allott PR, Steward A, Mapleson WW. *Pharmacokinetics of halothane in the dog:
> comparison of theory and measurement in individuals.* Br J Anaesth
> 1976;48(4):279-95. PMID [1275995](https://pubmed.ncbi.nlm.nih.gov/1275995/),
> DOI [10.1093/bja/48.4.279](https://doi.org/10.1093/bja/48.4.279).

A measurement, in one species with one agent: seven dogs given 1% halothane
for 80 minutes, with tensions measured at five blood sites and in a psoas
biopsy and compared with a multi-compartment model quantified in each dog
(p. 279). Eger and Saidman 2005's ref 8, and their one source outside Eger's
group for intertissue diffusion.

**What has been taken from it, and where it is recorded.** For `PL-FBY3`,
`docs/MODEL.md` § "Known limitations" takes the perirenal-fat measurement in
two further dogs (p. 289), the authors' statement that their case for lean
tissue losing agent to fat rests on an improved fit (p. 290), how they mimicked
the route by redistributing cardiac output and raising the lean compartment's
solubility (Table I, p. 281), and their warning that the mimicry fails outside
the conditions it was fitted to (p. 290). It is cited for no stored value.

Route and depth: full text, through the corpus's text layer on 2026-09-27.
Pp. 279, 281 and 289-91 and the reference list were read; the methods and
results between them were not, beyond Table I.

### Baker & Farmery 2011 — inert gas transport in blood and tissues

**Not held here. Held in the private corpus since 2026-10-25.** This repository
held a copy until 2026-09-06, when it was removed as publisher-copyright material
that this public repository may not redistribute (§ "Redistribution").

> Baker AB, Farmery AD. Inert gas transport in blood and tissues.
> *Comprehensive Physiology*. 2011 Apr;1(2):569–92.
> DOI [10.1002/cphy.c100011](https://doi.org/10.1002/cphy.c100011).
> PMID [23737195](https://pubmed.ncbi.nlm.nih.gov/23737195/).

Metadata confirmed against PubMed's record through the PubMed MCP server on
2026-10-06: the authors, title, journal, issue, pages, DOI and PMID above all
match it. The file's own XMP packet carries Wiley's legacy identifier for the
same article, `10.1002/j.2040-4603.2011.tb00337.x`; both resolve, and the DOI
above is the one to cite.

This review is the closest published statement of what `docs/MODEL.md`
specifies. It is tier 2 under `docs/PARAMETERS.md` § "Source hierarchy: what may be
cited as the authority for a value". It derives single-compartment and
multicompartment models of inert gas transfer, and from them describes
transport between lungs, blood and other tissues. It compares the result with
experimental studies in animals and humans. It then treats the anesthetic
gases, deriving how their transfer depends on solubility in blood and in each
tissue. Read it when a compartment structure, a governing equation, or a
solubility-driven assumption in `docs/MODEL.md` is being questioned or extended.

Its Table 2 (p. 572) is the published check that `docs/PARAMETERS.md` §
"Parameter provenance" cites for the tissue:blood division (`PL-H536`,
`PL-VPF8`). The table prints two sets of coefficients, and neither is Baker's
own. The bracketed set, which matches the derived rows, is Eger and Shafer's
(its ref 21: *Anesth Analg* 2005;101:688–96, PMID 16115976). The plain set is
Fiserova-Bergerova and Diaz's (its ref 26: *Int Arch Occup Environ Health*
1986;58:75–87, PMID 3721592). Neither paper is held.

Route and depth: full text, from the private corpus's copy on 2026-10-25.
Table 2 and pp. 569–70 were read from the page images, and pp. 571 and 573–74
and the reference list through the corpus's text layer. The rest was not read.

### Eger & Saidman 2005 — illustrations of uptake, and intertissue diffusion

**Not held here. Held in the private corpus.** The project owner supplied it on
2026-09-27, after the project had recorded it as read from its abstract only
(`PL-WMCJ`).

> Eger EI 2nd, Saidman LJ. *Illustrations of inhaled anesthetic uptake,
> including intertissue diffusion to and from fat.* Anesth Analg
> 2005;100(4):1020-33. PMID [15781517](https://pubmed.ncbi.nlm.nih.gov/15781517/),
> DOI [10.1213/01.ANE.0000146961.70058.A1](https://doi.org/10.1213/01.ANE.0000146961.70058.A1).

It is a review, and PubMed classes it as one, so it is tier 2 under
`docs/PARAMETERS.md` § "Source hierarchy: what may be cited as the authority for a
value". It says its figures "illustrate concepts but are not necessarily precise
(quantitative) reflections of the kinetics" (p. 1020). Its numbers come from
other studies. Table 3's time constants, for example, are those of the two
Yasuda et al. 1991 papers below.

**What has been taken from it, and where it is recorded.** For `PL-FBY3`,
`docs/MODEL.md` § "Known limitations" takes Table 3's intertissue-diffusion
group (p. 1024), the lean-tissue losses to adjacent fat and the 74% muscle
figure at 50 minutes of desflurane (p. 1025), the brain drawn apart from the
rest of the vessel-rich group (p. 1022), the paper's ranking of its evidence
and its 30% share of uptake (p. 1025), and the recovery passage (p. 1032). It
is cited for no stored value.

Route and depth: the corpus's text layer, read in full on 2026-09-27; every
printed page, pp. 1020-33, is recovered in the corpus's text dump.

### Jugel et al. 2014 — M4 time series aggregation

**Not held here. Held in the private corpus.** Its first page gives its licence,
CC BY-NC-ND 3.0, which would let this public repository carry it. The
repository held it from 2026-09-04 until 2026-09-08, when it was removed with
the code that implemented its M4 method, because nothing then rested on the
paper (`PL-8LXM`). The project owner supplied an identical copy on 2026-09-14
and chose to keep it in the private corpus. Since then,
`docs/INTERFACE.md` § "What the chart draws" cites its result again (`PL-GS3R`).

> Jugel U, Jerzak Z, Hackenbroich G, Markl V. M4: A Visualization-Oriented
> Time Series Data Aggregation. *Proceedings of the VLDB Endowment*.
> 2014;7(10):797–808. ISSN 2150-8097.
> DOI [10.14778/2732951.2732953](https://doi.org/10.14778/2732951.2732953).

Every field but the DOI is taken from the paper's own title page and running
footer, read with `pdftotext` on 2026-09-14. The PDF prints no DOI — only the
ISSN and the copyright line — and PubMed does not index the venue, so the DOI
waited for a registry rather than being written from memory. **Confirmed
against Crossref on 2026-10-06**, from its record for
`10.14778/2732951.2732953` at `api.crossref.org`: the four authors, the title
and subtitle, *Proc. VLDB Endow.* 7(10):797–808, June 2014, and ISSN 2150-8097
all match, and `doi.org` resolves the DOI to the ACM Digital Library. The
venue's own site, `www.vldb.org`, was still refused at the CONNECT on
2026-10-06, which leaves the registry route untouched.

**What the chart takes from it, and what it does not.** `docs/INTERFACE.md`
§ "What the chart draws" holds the chord between two drawn instants to one
pixel of time. This paper is the published form of the argument behind that,
seen from the other side. For recorded data grouped into pixel columns,
Theorem 1 proves `vis_wh(G_M4(T)) = vis_wh(T)`: the two-colour line
visualization of the four tuples Definition 2 selects per column — the
`min(v)`, `max(v)`, first and last tuples — equals that of the whole series,
and the proof (Lemmas 1 and 2) is that every inner-column pixel follows from
the column's top and bottom, and every inter-column line from the last tuple
of one column and the first of the next. The chart selects nothing: it
evaluates the run at one instant per pixel boundary, so on a stretch monotone
within the pixel the two boundary values are that column's top and bottom and
the segment between them is its inter-column line. Two things the paper's
guarantee has that the chart's does not, both stated in `docs/MODEL.md`. It
holds only with groups aligned to pixel columns — §6: "the engineers have to
make sure that nh = w", or any integer factor of w — and the chart's grid is
anchored to the case's zero rather than to the viewport, so the chart's claim
is "within one pixel of time", not pixel identity. And it needs the min and
max tuples for a stretch that turns inside a column, which the chart does not
evaluate, so an extremum between two dial changes is the one measured
residual, 0.0028 pp at worst over the supported envelope.

Read in full text on 2026-09-14 for the sections named above. §4.3's error
taxonomy and §5's query rewriting were not read for this entry.

### Katoh et al. 1993 — MAC-awake of sevoflurane and isoflurane

**Not held here. Held in the private corpus since 2026-10-26**, like every
other owner-supplied full text. The project owner supplied both papers for
`PL-P319`.

> Katoh T, Suguro Y, Kimura T, Ikeda K. *Cerebral awakening concentration of
> sevoflurane and isoflurane predicted during slow and fast alveolar washout.*
> Anesth Analg 1993;77(5):1012-7. PMID
> [8214700](https://pubmed.ncbi.nlm.nih.gov/8214700/), DOI
> [10.1213/00000539-199311000-00024](https://doi.org/10.1213/00000539-199311000-00024).

> Katoh T, Suguro Y, Ikeda T, Kazama T, Ikeda K. *Influence of age on
> awakening concentrations of sevoflurane and isoflurane.* Anesth Analg
> 1993;76(2):348-52. PMID [8424514](https://pubmed.ncbi.nlm.nih.gov/8424514/).

The first paper is the adopted source of the sevoflurane and isoflurane
MAC-awake fractions. What has been taken from it, with the pages, is in
`docs/references/katoh-1993-anesth-analg-mac-awake-washout.md`: the
age-adjusted MAC equations behind those fractions, the slow-washout values,
and the form of the brain-uptake calculation. Both papers were read on
2026-10-26. The second is a scan, and nothing is taken from it; the note says
why.

### Lowe & Ernst 1981 — *The Quantitative Practice of Anesthesia*

**Not held here.** It is a publisher-copyright monograph that this public
repository may not redistribute (§ "Redistribution"). It has no DOI, and PubMed
does not index monographs. **It was reached by interlibrary loan.**

> Lowe HJ, Ernst EA. *The Quantitative Practice of Anesthesia: Use of Closed
> Circuit*. Baltimore: Williams & Wilkins; 1981.
> ISBN 0683052004 (9780683052008); OCLC
> [6665746](https://search.worldcat.org/oclc/6665746).

**Read at the source in two instalments**, both supplied by the project owner
as RapidILL scans and neither held here. Pages 55–60 and 82–84 on 2026-09-08
(`PL-7HDS`; lender University of Sydney Main Library, borrower University of
Wisconsin–Madison Memorial Library), the request narrowed to pages 57 and 83
in advance by two second-hand readings. Then pages 17–21 and 60–66 on
2026-09-10 (`PL-8SDL`; lender Michigan State University Main Library, same
borrower) — chapter 4's reference list and the chapter-2 derivation of the
cardiac-output relation. **Pages outside those two ranges were not supplied
and are not read**, among them chapter 2's own reference list.

**Why it is here.** It is the upstream the Gas Man Workbook names for the
reference patient's organ volumes and blood flows, and therefore the second
link in this project's longest provenance chain. It is **tier 2, cited but not
adopted**. Four findings are what the reading bought, and
`src/anesthesia_sim/data/patients/reference_adult.json` holds them in full —
this entry is the pointer, not the record:

- **The model patient is 100 kg, not 70.** Figure 4.1b and every chapter-5
  table are tabulated for a 100-kg patient, which page 56 says is so the organ
  weights can be read as per cent of body weight. That is why the material
  reaches this project as *fractions*, and why every 70-kg figure derived from
  it is this project's arithmetic rather than the book's.
- **The book cites these values onward; it measures nothing here.** Page 56
  attributes figure 4.1b to four references, all four since identified and
  read (`PL-8SDL`, `PL-LT51`). Three are uptake-and-distribution models, which
  consume organ volumes and blood flows rather than measure them; two of those
  turn out to be the same document one link apart. So the tier is 2 and cannot
  become 1.
- **The vessel-rich pair reproduces exactly and uniquely; muscle and fat
  reproduce under no grouping at all.** Kidney + heart + brain + liver gives
  6.02 L and 76 per cent of cardiac output at 70 kg, against the stored 6.0
  and 0.76, and an exhaustive search of all 1,023 groupings of the book's ten
  compartments finds no other match. The same search returns zero groupings
  matching both stored figures for muscle, and zero for fat.
- **The cardiac-output relation is derived, not measured.** Page 59's
  0.2 × M^(3/4) — 4.84 L/min at 70 kg — is built in chapter 2 from Brody's
  interspecies metabolic allometry divided by an arteriovenous oxygen
  difference assumed constant across mammals. **It must not be read as a
  measured human cardiac output**, which is why `docs/MODEL.md` § "Known
  limitations" says so wherever it stands beside a measured value.

Read it when the provenance of a tissue volume or a perfusion fraction is in
question. Nothing in it is adopted, and the reason is in the data file's own
note: for the values that do not reproduce there is nothing here to adopt, and
for the two that do, adopting would mean naming as authority a compilation
whose own four sources the book never measured.


### Mapleson 1963 — an electric analogue for uptake and exchange of inert gases

**Not held here. Held in the private corpus.** It is a publisher-copyright
journal article, which this public repository may not redistribute
(§ "Redistribution").

> Mapleson WW. *An electric analogue for uptake and exchange of inert gases and
> other agents.* J Appl Physiol 1963;18(1):197-204. PMID
> [13932730](https://pubmed.ncbi.nlm.nih.gov/13932730/), DOI
> [10.1152/jappl.1963.18.1.197](https://doi.org/10.1152/jappl.1963.18.1.197).

**What has been taken from it, and where it is recorded.** For `PL-024`,
`docs/MODEL.md` § "Venous blood" takes Appendix 2, "Circulation time and
disposition of arterial and venous blood" (p. 204). The appendix says that
while concentrations rise, the venous blood arriving at the lungs is lower than
the blood leaving the tissues. It says that leaving the circulation time out
matters only in the first minute or two after a change of inspired
concentration. It is cited for no stored value in that section.

Route and depth: the corpus's text layer, Appendix 2 read in full on
2026-11-22. PubMed returns this paper's metadata only, with no abstract.

### Philip — *Workbook for Gas Man*

**Not held here. Held in the private corpus.** The project owner supplied it on
2026-09-15, split into five section PDFs. It is the manual distributed with the
Gas Man program and carries no licence permitting redistribution, so it may not
sit in this directory.

> Philip JH. *Workbook for Gas Man®: a simulation and teaching tool*.
> Chestnut Hill, MA: Med Man Simulations, Inc.; title page dated 2012-05-16,
> preface dated October 2010. 199 pages.

**No DOI, ISBN or PubMed record**, deliberately: the document prints none, and
PubMed does not index software manuals, so there is nothing to check the
citation against. Every field above is read off the title page and the
preface's sign-off, 2026-09-15, which is all this entry asserts.

**Until 2026-09-15 the simulator's data files cited this document under a title
that is not on its title page.** They called it "Gas Man(R) Workbook and
Laboratory Manual", a title taken from the cover and from the original PDF's
title and author fields (`PL-XTMB`). That title occurs nowhere in the document's
209 pages of text. The citation above follows the title page, and the data files
were changed to match (`PL-9GP1`).

**The data files trace the reference patient's eleven parameters and all twelve
stored partition coefficients to this document**, the manual of this project's
reference implementation. Until the whole document was supplied, the project
had read only "a copy of the front matter and appendices supplied by the
project owner" (`src/anesthesia_sim/data/patients/reference_adult.json`,
2026-09-06). That partial reading was recorded as a gap (`PL-XJ5P`). Three
things were found on reading that document, and none of them changes a stored
value (`PL-9GP1`):

- **Appendix B, "The Gas Man Approach", Model Parameters table, p. 168.** The
  reference patient's data file already cited this table, and the table reads
  exactly as that file records it.
- **Appendix C, "Gas Man System Defaults", pp. 171–72** is a verbatim listing
  of `GASMAN.INI`, and a second statement of the same parameter set: `Lambda`
  (blood/gas) and `VRG`, `MUS`, `FAT` (tissue/gas) per agent, matching all
  twelve stored coefficients, for nine agents. **It carries three values
  Appendix B's table does not**: `[Volumes] VEN=1.0`, and `[Defaults] VA=4` and
  `CO=5`. Two provenance notes in
  `src/anesthesia_sim/data/patients/reference_adult.json` were written without
  this page — one saying the venous pool value carried until 2026-09-07 appears
  nowhere, the other that the workbook states no numeric default for alveolar
  ventilation. Both are scoped to Appendix B's table and are true of it;
  Appendix C is a different page and does carry the numbers. That makes neither
  value a measurement — they are the same program's defaults, tier 3 — but it
  is where they are written down. `PL-9GP1` brought it into those notes and
  into `docs/MODEL.md`, which had recorded the venous pool's 1.0 L as a value
  no source contained; no stored value changed.
- **Chapter 13, "Patient Size", printed p. 127, states the 70 kg reference
  weight.** It says: "Values for volumes and flows for a 70 kg patient are
  those found often in the literature: VA = 4 L/min, CO = 5 L/min, and oxygen
  consumption = 250 mL/min." The same paragraph says Gas Man scales alveolar
  ventilation and cardiac output with weight to the 3/4 power, and compartment
  volumes linearly. Read through the corpus's text extraction on 2026-09-30
  for `PL-9LXK`, and checked again on 2026-10-26 for `PL-KN5Y`. It is the
  page that the Workbook entry of
  `src/anesthesia_sim/data/patients/reference_adult.json` names for the 70 kg
  reference weight. Like the rest
  of the book it is tier 3: the program's own reference patient, not a
  measurement.
- **Appendix C also carries a `Volatility` line, and it states a
  temperature.** Read on 2026-09-16 while working `PL-S6WW`: the per-agent
  entry is written `Volatility=209           Vapor/Liquid volume ratio
  (20'C)`, with `Volatility=200` in a second listing, printed pp. 171 and 174.
  It is the only place in the material this project has read where the
  reference implementation states the condition its gas volumes are referenced
  to, and it is ground 3 of the reference condition `docs/MODEL.md` § "Agent
  amount" now fixes at 20 °C. Two questions that entry left open were settled
  on 2026-10-26 for `PL-KZ99`. `Volatility=209` is desflurane's line in the
  Appendix C listing, printed p. 171, which ends on p. 172. `Volatility=200`
  is not on p. 174 and belongs to no shipped agent. It is in Appendix E's
  worked example of adding a hypothetical agent, "Unithane", printed p. 177.
  Tier 3 either way — a program's parameter, not a measurement.
- **Chapter 14, "Analyzing Cost", prints a worked cost for two isoflurane
  anesthetics.** Gas Man computes cost as "the product of delivered volume and
  unit cost of the agent selected", with the delivered volume "the product of
  fresh gas flow (FGF) and the vaporizer setting (DEL)" (printed p. 132).
  Appendix D states the same as `Cost = DELIVERED Flow x Cost/mL vapor`
  (printed p. 174). Exercise 14-1 runs 2 % at 8 L/min for 13 min, then 1.5 %
  to 60 min, and prints a delivered cost of $2.17 at 13 min and $8.06 at
  60 min (printed pp. 133-134). Exercise 14-2 runs 5 % at 1 L/min for
  13 min, then 2.7 % to 60 min, and prints $0.68 and $2.00 (printed
  pp. 135-136). Both are "based on a bottle cost of US$20.47 per 100 ml",
  which is isoflurane's `BottleCost` and `BottleSize` in Appendix C. The
  desflurane and sevoflurane exercises that follow print no figures, only
  overlay plots. Read on 2026-10-26 for `PL-KZ99`, whose reference test
  reproduces the four costs, and `PL-1P15` carries them for the cost
  readout. Tier 3: a program's arithmetic, which is what makes it an
  independent check of the conversion rather than a source for it.
- **How Gas Man takes a price, and the two prices it gives for one bottle.**
  The Set Cost command "Allows you to type in the bottle volume and bottle
  cost of the anesthetic agent you have selected, in the local currency"
  (printed p. 15). Appendix C's listing labels the same value "Bottle cost in
  $US" (printed p. 171). Chapter 14's closing text gives "$78.00 per 100 mL
  bottle of isoflurane and $70.00 per 240 mL bottle of desflurane on March 5,
  2008" (printed p. 141). Appendix C prices those bottles at 20.47 and 115.13.
  The isoflurane costs that the chapter prints are reproduced at 20.47.
  Read on 2026-10-26 for `PL-VJZK`. `docs/INTERFACE.md` § "A cost at the
  reader's price" cites it for taking a price per bottle, for storing the
  currency as a code and for showing the date of a price.
- **Appendix B's second table is mis-captioned.** Under "Tissue/Gas partition
  coefficients (calculated)" it lists Blood/Gas, Brain/Blood, Muscle/Blood and
  Fat/Blood rows, which are tissue/**blood** ratios. Every column reproduces as
  the first table's tissue/gas divided by that agent's blood/gas **except
  isoflurane's**, which is divided by 1.90 — enflurane's blood/gas, not
  isoflurane's 1.30. Appendix C's listing agrees with the first table, and so
  does this repository. Take a Gas Man tissue/gas coefficient from the first
  table or from Appendix C, and no isoflurane tissue/blood ratio from the
  second.
- **Appendix B names intertissue diffusion as omitted**, pp. 169-70. Gas Man
  "does not include the effects of shunts and dead space, intertissue
  diffusion, incomplete tissue mixing, drug metabolism, or nonpulmonary drug
  excretion"; under "Inter-tissue Diffusion", the effect "may occur between fat
  and muscle" and "has been ignored in the Gas Man model", complete mixing in
  each organ being assumed instead and called "a close approximation". Read
  2026-09-26 for `PL-WMCJ`; `docs/MODEL.md` § "Known limitations" carries what
  the omission costs the fat compartment.
- **Chapter 2, "Using Bookmarks", printed pp. 22-23, and Appendix E,
  "Bookmarks", printed p. 183, describe how Gas Man's bookmarks work.** Read on
  2026-09-20 for a question about the order of the bookmark work, and checked
  against the corpus's text extraction on 2026-11-11 for `PL-ZYNM`. Tier 3:
  what the reference implementation does, not a measurement.
  1. A bookmark is a time of elapsed simulated time, entered as hour, minute
     and second. The simulation pauses "when the elapsed time equals the
     bookmark time" (pp. 22-23).
  2. One dialog adds a bookmark, deletes one, or deletes them all (p. 23). It
     opens from the Special menu (p. 22) or from a toolbar button (p. 18).
  3. Opened in mid-experiment, the dialog offers "that moment in the
     simulation minus one second" as the default time. The manual gives the
     reason: "Clicking Add will cause the playback to pause before any changes
     you make, allowing you to try different options on playback" (p. 23).
  4. A bookmark may be set at any time earlier or later than the paused moment
     (p. 23).
  5. Bookmarks are saved with the experiment (pp. 22 and 183).
  6. Fast Fwd, on the Edit menu, "Takes you immediately forward to the next
     Bookmark or the end of the simulation" (p. 15).
  7. Appendix E gives a bookmark two uses: "a particular point in time in the
     evolution of a simulation where one wishes to pause, or a point to which
     to return (pause during replay)". It says bookmarks are "most helpful
     where issues of comparability arise", such as comparing the outcomes of
     different settings at one point in an anesthetic (p. 183).

  This repository's time bookmarks were taken from Gas Man's
  (`src/anesthesia_sim/app/bookmarks.py`, `PL-LPLD`), and have the first use: a
  run halts at one. A user returns to a bookmark by taking a branch there
  (`PL-B8MK`, `PL-W4XQ`). The second use needs a replay control, which is
  `ROADMAP.md` planned item 10 and is not built. A branch taken at a bookmark
  stands at the bookmark itself, where Gas Man's default pauses one second
  before it. No stored value rests on this reading.
- **Chapter 8, "The High Inspired Concentration Effect", printed pp. 86-94,
  says what a fixed lung volume leaves out.** Read through the corpus's text
  extraction on 2026-11-28 for `PL-80X7`. Uptake "tends to decrease lung volume
  below normal", and "additional gas is drawn into the lungs with each breath"
  to keep it constant (p. 86). Gas Man's Special menu item Disable Uptake
  removes that extra inspired gas. The alveolar curve then has "a curve shape
  representative of the response to trace or low anesthetic tension
  administration, no matter how high the actual concentration" (p. 92).
  `docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume" cites p. 92
  for what this model's fixed volume does, and the same section cites p. 127's
  oxygen consumption of 250 mL/min, which was checked again on 2026-11-28. Tier
  3: what the reference implementation does. No stored value rests on it.

Its bibliography's reference 45 is "Yasuda, N, Targ, AG and Eger, EI II.
Solubility of I-653, Sevoflurane, Isoflurane and Halothane in human tissues.
Anesthesiology. Vol. A615 (Abstract), 69" — the 1988 abstract, not the 1989
*Anesth Analg* paper of the same title. Its reference 23 is Lowe and Ernst
1981, printed with the initial "HF" there and "HJ" at references 22 and 24, so
that bibliography is internally inconsistent.

Route and depth: the corpus's section PDFs, read with `pdftotext -layout` on
2026-09-15 — the front matter, the table of contents, Appendices A–E and the
bibliography in full, and every section's boundary pages. Chapters 1–19 were
not read beyond those, except the pages named above: Chapter 2's pp. 15, 18
and 22-23, Chapter 10's liquid-injection section, Chapter 13's p. 127 and
Chapter 14's pp. 132-141.

### Schüttler & Schwilden 2008 — *Modern Anesthetics*

**Not held here. Held in the private corpus.** It was removed from this public
repository on 2026-09-06 as publisher-copyright material that the repository may
not redistribute (§ "Redistribution"). The project owner supplied it again on
2026-09-15, split into eight section PDFs, and chose to keep it in the corpus.

> Schüttler J, Schwilden H, editors. *Modern Anesthetics*. Handbook of
> Experimental Pharmacology, vol. 182. Berlin, Heidelberg: Springer; 2008.
> DOI [10.1007/978-3-540-74806-9](https://doi.org/10.1007/978-3-540-74806-9).

The whole volume, 497 pages. It reaches well beyond what the simulator models
today, and the project owner's note on the branch this arrived from
(`556d454`, 2026-08-25) is why it was kept: *"lots of relevant stuff in article
on anesthesia considerations for down the road plans like implementing IV and
anesthetic depth"*.

Those are already on the map rather than being new scope — `ROADMAP.md`'s
"Planned milestones" items 13 (IV pharmacokinetic and effect-site models) and
14 (a modular hypnosis/eBIS effect model). This is a starting point for
sourcing when either is promoted into a scoped milestone, and not a source that
has been read and checked yet.

**A chapter in an edited volume is cited as that chapter with its own authors,
never as the volume**, and every field needed to do so is now recorded.
PubMed indexes all 22 chapters as *Handb Exp Pharmacol.* 2008;(182):pages —
the volume number sits in the issue field, so a search restricted to volume 182
returns nothing — each with its own DOI, `10.1007/978-3-540-74806-9_N` for
chapter *N*, and a PMID; they run consecutively from 18175084 for chapter 1 to
18175105 for chapter 22. Verified against PubMed 2026-09-15, and again on
2026-10-06 through the PubMed MCP server for chapters 1 and 22 and the four
below: each record carries the PMID and page range written here and the DOI
the pattern above gives its chapter. The corpus folder holds the whole table;
four chapters are the ones this project would reach for first:

- **Hendrickx JFA, De Wolf A. Special aspects of pharmacokinetics of inhalation
  anesthesia.** pp. 159–86. PMID
  [18175091](https://pubmed.ncbi.nlm.nih.gov/18175091/), DOI
  [10.1007/978-3-540-74806-9_8](https://doi.org/10.1007/978-3-540-74806-9_8),
  checked against PubMed 2026-11-23. The circle system, why
  inhaled and intravenous kinetics are modelled differently, the F_A/F_I curve,
  the general anesthetic equation, and the delivered-to-inspired discrepancy
  under low fresh gas flow. **Same two authors as the De Wolf et al. 2012 *BMC
  Anesthesiology* Gas Man simulation** that every file under
  `src/anesthesia_sim/data/agents/` cites at tier 3 for its coefficients — a
  different work, four years earlier, and easy to conflate with it.
- **Bischoff P, Schneider G, Kochs E. Anesthetics drug pharmacodynamics.**
  pp. 379–408. PMID [18175101](https://pubmed.ncbi.nlm.nih.gov/18175101/).
- **Shafer SL, Stanski DR. Defining depth of anesthesia.** pp. 409–23. PMID
  [18175102](https://pubmed.ncbi.nlm.nih.gov/18175102/). Depth as the
  probability of non-response calibrated against stimulus strength.
- **Meyer J-U, Kullik G, Wruck N, Kück K, Manigel J. Advanced technologies and
  devices for inhalational anesthetic drug dosing.** pp. 451–70. PMID
  [18175104](https://pubmed.ncbi.nlm.nih.gov/18175104/). Vaporizers,
  desflurane's differential-pressure delivery, gas sensing, and closed-circuit
  feedback control.

The project's rule on citing sources (`.claude/rules/citing-sources.md`)
requires a record of the route and depth of reading. On 2026-09-15 the
corpus's section PDFs were read with `pdftotext -layout` for the front matter,
the full table of contents and every section's boundary pages. PubMed's
metadata and abstracts were read for all 22 chapters.

**Meyer et al.'s chapter is the one chapter read at full text**, so no other
chapter may yet be cited for a value. The machine survey read it on 2026-09-19
from the corpus's section dump `modern_anesthetics/08_Part_IV_Ch5-6_Index`, and
`docs/machine-survey.md` § "Sources" records the route and the pages quoted.
`docs/MODEL.md` § "Breathing circuit" cites it for the Zeus's surplus gas valve
(`PL-WJNS`).

Eight pages of Hendrickx and De Wolf's chapter have been read since. Pages 163
and 166 were read on 2026-09-26 (`PL-WMCJ`). On p. 163, Eger's five-compartment
model adds a lung and an "intertissue diffusion" compartment, "hypothesized to
be fat adjacent to well-perfused tissues", and the page cites Carpenter et al.
1986. Page 166 treats Yasuda et al.'s fourth compartment as intertissue
diffusion and quotes Hull against assigning any tissue to a fitted compartment.
Pages 165 and 166 were read on 2026-09-27 (`PL-FBY3`). Page 165 introduces
Ishibashi et al. 2006 and Wissing's compartmental parameters (Rietbrock et al.
2000). On p. 166, Ishibashi et al.'s parameters relate to cardiac output and
demographics in no straightforward way, Wissing calls allocating fitted
compartments to tissues "hardly feasible", and the chapter's authors find
compartmental and physiologic models fit equally well (Hendrickx et al. 2006a).
`docs/MODEL.md` and `docs/PARAMETERS.md` cite these pages for that
description and those cautions, and for no value.

Pages 161-162, 167, 169 and 171 were read on 2026-11-27 in full text from the
project's private reference collection, with pages 159-173 around them
(`PL-7R64`). Page 161 defines three concentrations. The delivered
concentration, $`F_D`$, is that of the gas entering the circle at the common
gas outlet. The gas is called the inspired mixture, $`F_I`$, once it enters the
inspiratory limb. The end-expired concentration that the gas analyser measures
at the Y-piece is $`F_A`$. Page 162 says that a fresh gas flow below minute
ventilation fills the bag or bellows with exhaled gas as well, so the inspired
mixture differs from the delivered one. Page 167 says that $`F_A/F_I`$ curves
"have been proven to be of great didactic value to introduce the novice to
'uptake and distribution'". The same page says that the curves do not show
actual uptake, and that they assume a high fresh gas flow with a constant
$`F_I`$. Page 169 says that rebreathed alveolar gas lowers $`F_I`$, so $`F_I`$
and $`F_D`$ drift apart. It also says that the area above the curve,
$`1 - F_A/F_I`$, approximates uptake better, citing Lin 1994. Page 171 shows
that $`F_I - F_A`$ equals uptake divided by alveolar minute ventilation, when
the small difference between inspired and expired alveolar ventilation is
ignored. `docs/MODEL.md` § "Units and symbols" and `docs/VERIFICATION.md` §
"Symbols" cite these pages for the symbols, for the path from delivered to
inspired to alveolar gas, and for the curve's teaching role. They take no
value from them.

### Targ, Yasuda & Eger 1989 — anesthetic solubility in a circuit's plastics and rubber

**Not held here. Held in the private corpus.**

> Targ AG, Yasuda N, Eger EI 2nd. *Solubility of I-653, sevoflurane,
> isoflurane, and halothane in plastics and rubber composing a conventional
> anesthetic circuit.* Anesth Analg 1989;69(2):218-25. PMID
> [2764290](https://pubmed.ncbi.nlm.nih.gov/2764290/).

What has been taken from it, with the pages, is in
`docs/references/targ-1989-circuit-plastics-and-rubber-solubility.md`: the
measured system volume, the order of the circuit components' partition
coefficients, the ideal wash-in line, and the authors' reading for desflurane.
It was read in full on 2026-09-13 and checked again on 2026-10-26 for
`PL-N701`.

### Yasuda, Targ & Eger 1989 — anesthetic solubility in human tissues

**Not held here. Held in the private corpus.**

> Yasuda N, Targ AG, Eger EI 2nd. *Solubility of I-653, sevoflurane,
> isoflurane, and halothane in human tissues.* Anesth Analg
> 1989;69(3):370-3. PMID [2774233](https://pubmed.ncbi.nlm.nih.gov/2774233/).

What has been taken from it, with the pages, is in
`docs/references/yasuda-1989-tissue-solubility.md`: the tissue:gas
coefficients that the agent files adopt, and both full tables, which test how
far the stored blood:gas coefficients lie from what this cohort implies. It
was read in full on 2026-11-23 for `PL-S5JJ`.

### Yasuda et al. 1991 — the two human kinetics papers

**Not held here. Held in the private corpus.**

> Yasuda N, Lockhart SH, Eger EI 2nd, Weiskopf RB, Liu J, Laster M, Taheri S,
> Peterson NA. *Comparison of kinetics of sevoflurane and isoflurane in
> humans.* Anesth Analg 1991;72(3):316-24. PMID
> [1994760](https://pubmed.ncbi.nlm.nih.gov/1994760/), DOI
> [10.1213/00000539-199103000-00007](https://doi.org/10.1213/00000539-199103000-00007).
>
> Yasuda N, Lockhart SH, Eger EI 2nd, Weiskopf RB, Johnson BH, Freire BA,
> Fassoulaki A. *Kinetics of desflurane, isoflurane, and halothane in humans.*
> Anesthesiology 1991;74(3):489-98. PMID
> [2001028](https://pubmed.ncbi.nlm.nih.gov/2001028/), DOI
> [10.1097/00000542-199103000-00017](https://doi.org/10.1097/00000542-199103000-00017).

**What has been taken from them, and where it is recorded**, so neither needs
reopening for these values. Their 30-minute wash-in and five-minute elimination
ratios are the reference values in
`tests/reference/test_published_wash_in_and_elimination.py`. Their
five-compartment fits - each fourth compartment's and fat group's mammillary
time constant and volume (Tables 4 and 5), the hybrid coefficients and time
constants (Tables 1 and 2), and each paper's reading of the fourth compartment
as fat reached by intertissue diffusion - are in `docs/MODEL.md` § "Known
limitations" with their pages, taken 2026-09-26 for `PL-WMCJ`.

Their fat-group blood-flow estimates (Table 5 of each, pp. 322 and 496), the
method behind them (*Anesth Analg* p. 319: tissue/blood partition coefficient
times fitted rate constant), the fitted volumes' shortfall against known
values (p. 323) and the post-release activity caveat on the terminal fits
(p. 319) are in the same section's fat-perfusion paragraph and in the
reference patient's Heinonen source entry, taken 2026-09-27 for `PL-HBH2`.

Their elimination sampling schedule (*Anesth Analg* p. 317), the mammillary
model's hepatic site - elimination from the vessel-rich group, k20 (p. 318) -
and the fitted k20 for each agent (Table 3 of each, pp. 321 and 495) are in
`tests/reference/test_late_washout_against_published_fits.py` and
`docs/VERIFICATION.md` § "The first 24 hours of elimination against the published mean
curves", taken 2026-09-27 for `PL-KK1Q`; the hybrid coefficients and their SDs
(Tables 1 and 2) were read again at the source the same day and match the
2026-09-26 record. Figures 3 and 4 of each, the multi-day washout curves on
logarithmic axes, were read qualitatively and no number was taken from them.

Route and depth, for the readings this paragraph lists: the *Anesth Analg*
paper through the corpus's text layer, pp. 317-23; the *Anesthesiology* paper
is a scan with no text layer, read as page images of pp. 493-96, p. 496 again
on 2026-09-27, and pp. 493-95 again the same day for `PL-KK1Q`. Its methods and
abstract pages were read too: pp. 490, 491, 492, 494 and 497 on 2026-09-13 for `PL-4QCJ`, p. 490 on
2026-10-18 for `PL-R0NL`, and pp. 489-91 again on 2026-10-26. Each extraction
note named below gives the pages it rests on.

Their F_A/F_I curves during administration (Figure 2 of each, pp. 320 and 493)
were read from the page images on 2026-10-18 for `PL-R0NL`, with the wash-in
protocol from each paper's methods (*Anesth Analg* p. 317 through the text
layer, *Anesthesiology* p. 490 as a page image). Every value read, the method
and its reading error are in `docs/references/yasuda-1991-figure-2-wash-in.md`,
and the values are `PUBLISHED_WASH_IN_TIME_COURSE` in
`tests/reference/test_published_wash_in_and_elimination.py`.

The *Anesth Analg* paper's 30-minute wash-in and five-minute elimination
ratios, the study they come from and the methods fact behind its tissue
coefficients are in
`docs/references/yasuda-1991-anesth-analg-sevoflurane-isoflurane-kinetics.md`,
with their pages, read 2026-10-26 for `PL-Z3V5`.

## Redistribution

**This repository is public.** A file here is therefore redistributed to
anyone, and the only files that may sit in this directory are ones whose own
licence permits that. Check a new file's licence before adding it; there is no
directory-wide policy to inherit, and "the repository is private" is no longer
available as the thing that makes personal use lawful.

**This directory currently holds no full texts.** The Jugel et al. 2014 entry
in § "The documents" records the one it once held.

**The list of document files this repository may hold.** `make check` refuses
any tracked file with a document extension, such as `.pdf`, `.epub` or
`.djvu`, that the list below does not name (`tools/full_text_check.py`). To add
a file, first record its licence in its entry in § "The documents". Then add a
line between the markers: the file's path in backticks, a colon, and the
licence. The list is empty, because the repository holds no such file.

<!-- full-text-check: licensed files begin -->
<!-- full-text-check: licensed files end -->

**Two publisher-copyright full texts were removed on 2026-09-06**: Baker &
Farmery 2011 and Schüttler & Schwilden 2008. They went by the
`git filter-repo` pass and force-push this section used to name as a
prerequisite. They were kept here under the project owner's personal access
while the repository was private; that stopped being the situation when
`PL-XYRN` opened the go-public gate, and the removal did not happen with it.
`PL-SHG5` carries what went wrong and what was rewritten.

**That removal is not finished, and this is where its state is recorded.** The
rewrite cleared `origin/main`, every branch and every tag, but GitHub's
`refs/pull/*/head` are read-only to a repository owner and went on pointing at
pre-rewrite commits. GitHub Support ticket 4733783, raised 2026-09-06, asks for
those to be removed; Support replied on 2026-09-12 naming 90 pull requests and
undertaking to delete their internal references. **Measured 2026-09-19, one
remains.** A single pull head still serves both works, out of 631 pull refs on
this repository — all 631 were checked, and no other carries either one. So
both are still fetchable by anyone holding the commit hash, and the rewrite has
narrowed the exposure rather than ended it. `PL-0SCG` names that ref, carries
the command that re-measures it, and is where the closing date will be written.
Until it closes, treat both works as still reachable from this public
repository.

Their entries stay in § "The documents", without the files.

## Where owner-supplied full texts live now

**A private companion repository: `stuthedew/open-anesthesia-sim-references`**
(`PL-XJ5P`, decided by the project owner 2026-09-13). The rule above closed the
only home this directory had for a source the project cannot otherwise reach,
and put nothing in its place; this is what now stands there. Its own index
holds each file's name and checksum.

It is *private*, because holding a publisher-copyright full text for personal
use is not redistribution. The corpus changes nothing in § "Redistribution",
and nothing is to be copied from the corpus into this repository.

**What may cross back, and why it is a different act.** The citation, and the
*facts* taken from the source: a value, its units, the table or page it sits on,
what was measured and in what population. Facts are not copyrightable in the
United States — *Feist Publications, Inc. v. Rural Telephone Service Co.*,
499 U.S. 340, 344–45 (1991), holding that "facts are not copyrightable" and
that copyright in a factual compilation is "thin", protecting only original
selection and arrangement. Short quotation for scholarly commentary is
separately supported by 17 U.S.C. § 107. Reproducing a table wholesale in its
published arrangement is neither of those things, and is not needed. So a
fact taken from a source stays in this repository with its citation, even
where the source itself cannot.

**The corpus holds no anesthesia machine manual.** So no machine value that
`docs/machine-survey.md` records can yet be checked against the manual page it
came from.
**A machine manual is requested one at a time, as the profile that needs it is built**,
and never in bulk ahead of that work (project owner, 2026-09-20). A machine's
profile is the set of its values that the simulator is given
(`docs/machine-abstraction.md`). A session that needs a manual asks the project
owner for it and names three things:

1. The manufacturer and the model, such as the Dräger Perseus A500.
2. The document and its revision: its title, its part or order number, and the
   edition or date printed on it. A manufacturer revises a manual without
   changing its title, so a value cited to "the Perseus manual" cannot be
   checked later.
3. The sections the profile needs, such as the technical data.

A manual of a few hundred pages can be larger than 25 MiB, the largest file
GitHub accepts through its web page. Such a file reaches the corpus by a push
from the command line, which accepts a file of up to 100 MiB ("About large
files on GitHub", GitHub Docs, read 2026-11-28). Like the two books in
§ "Extraction notes", a manual gets a folder of its own in the corpus, with a
catalogue of its chapters and page ranges, so that a later session opens only
the section it needs. A value read from it then owes an extraction note.

## Extraction notes

**Reading a source from the corpus therefore owes an extraction note in this
directory.** Without one the corpus is consulted once per *session* instead of
once per *source*, and each later session re-reads the same PDF at full
context; `CLAUDE.md` § "Prefer deterministic tooling over repeated model work"
is that argument applied to literature. The obligation and its home are settled
here.

**What an extraction note contains** (`PL-Z3V5`, 2026-10-26). Write one note
per source, as a Markdown file in this directory named for the first author,
the year and the subject. A reading of one part that stands on its own, such as
one figure read across two papers, may have a note of its own. A note gives,
in this order:

1. **The citation**, with its PMID or DOI.
2. **The route and depth**: that it was read in the private corpus, whether
   through the text layer or as page images, which printed pages, on what date,
   and for which item.
3. **The study** behind the values: who or what was measured, how many, and
   the conditions a reader needs to judge whether a value fits this model.
4. **Each value taken**: the quantity, its value with units and dispersion,
   n, and its locator, meaning the printed page and the table, figure or
   section. Say whether the source states the value or it was read from a
   figure. A value read from a figure also carries the method and its reading
   error.
5. **Where the repository uses each value**, and its standing under
   `docs/PARAMETERS.md` § "Source hierarchy: what may be cited as the authority for
   a value": adopted as the authority for a stored value, with its tier; used
   as a reference value in a test; or cited in `docs/MODEL.md` for a
   description or a caution, for no stored value.
6. **What was not taken**, and why, so a later session does not open the
   source again to find out.

A note records facts and short quotations. It never reproduces a table or a
figure in its published arrangement. Where a fact is already recorded with its
page in another file, the note names that file rather than copying the fact.
`yasuda-1991-anesth-analg-sevoflurane-isoflurane-kinetics.md` is the worked
example, and `yasuda-1991-figure-2-wash-in.md` is a note on a figure read from
page images.

Some sources keep their readings inside their entry in § "The documents"
instead: the Gas Man Workbook, Allott, Steward & Mapleson, Baker & Farmery,
Eger & Saidman, Jugel et al., Lowe & Ernst, and Schüttler & Schwilden. For
those, the entry is the whole record, and a later reading of the source is
added to it. Every other source gets a note file.

**Two of the corpus's holdings are whole books**, split into section PDFs so
none exceeds 100 pages: Schüttler & Schwilden 2008, *Modern Anesthetics*, and
the Gas Man Workbook, both with entries in § "The documents". Each lives in a folder of its own carrying a catalogue
of its chapters, page ranges and identifiers, and that catalogue is what to read
before opening a section — it will usually name the one file worth opening. A
science question with no obvious paper behind it starts there rather than from
memory.

How a session attaches and reads the corpus — `add_repo`, the shallow clone,
`poppler-utils` and `pdftotext -layout` — is in
`.claude/rules/citing-sources.md`, which loads on this directory, so it is not
repeated here. That file also says what to do when a terminal source is *not*
among the holdings: the corpus is what the project owner has supplied, not the
literature, and a miss means recording the gap and putting the reading to them.
