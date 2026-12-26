---
id: PL-5PNY
title: Specify the five-compartment model and the body built from age, sex, height and weight, before any code changes
priority: P1
effort: L
status: done
classes: science, docs
feature: patient-model
touches: docs/MODEL.md, docs/PARAMETERS.md
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
closed: 2026-12-26
pr: 2501
payoff: the five-compartment model and the body built from the patient's characteristics are specified from sources read in full before any code changes
---

**Problem.** The specification covers one body, the reference adult, on the
four-compartment model. v0.8.0 adds a fifth compartment and builds the body
from the patient's age, sex, height and weight, and none of that is specified.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 1. The project's rules require
equations, units, assumptions and reference cases to be defined before the
scientific core changes. The four-compartment form overestimates uptake early
and underestimates it after 30 to 45 minutes (Hendrickx and De Wolf 2008,
*Modern Anesthetics*, ch. 8, p. 164), and every one of Yasuda's 14 human data
sets needed a fifth compartment (Yasuda et al. 1991, *Anesth Analg* 72:316-24).

**What the specification fixes:**

1. The intertissue compartment is a parallel compartment at fat solubility,
   2.9 L in the reference adult (Eger and Saidman 2005, *Anesth Analg*
   100:1020-33, Table 3, p. 1024), and it grows with the fat compartment
   (p. 1029).
2. Its blood flow is a share of cardiac output, not flow added on top. In
   Yasuda's Table 5 the five compartments' flows sum to the measured total
   clearance of 3.6 L/min (p. 321).
3. Eger and Saidman's figures feed it by diffusion from the vessel-rich and
   muscle groups, while Table 3 and Yasuda give it a flow equivalent. The
   specification chooses one and records why, from the sources.
4. Each organ's mass and blood flow comes from the patient's age, sex, height
   and weight (Berton et al. 2022, *Clin Pharmacokinet* 61:1251-70, Table 1,
   PMC9439993), summed into the vessel-rich group, muscle, fat and the lungs.
   The split of cardiac output follows from those flows; today's 76/18/6 split
   is Gas Man's.
5. Cardiac output falls with age (Schlender et al. 2016, *Clin Pharmacokinet*
   55:1573, Table 3, PMC5107207), and alveolar ventilation and functional
   residual capacity come from the same four characteristics (Lerou and Booij
   2001, *Br J Anaesth* 86:12-28, equations 22 to 28, p. 24).
6. Lung tissue and pulmonary blood join the alveolar gas as one central store.
   Davis and Mapleson's standard man, from ICRP Reference Man, gives 464 mL of
   lung tissue and 506 mL of pulmonary blood at 70 kg (*Br J Anaesth*
   1981;53:399-405, Table I, p. 401). Adopt these or name a better source read
   in full.
7. `docs/PARAMETERS.md` gives each new value its source, page and tier.

All the papers named are in the private reference corpus or on PubMed Central,
read in full.

**Done when.** `docs/MODEL.md` states the five-compartment equations, the body
equations, their units and their assumptions, and `docs/PARAMETERS.md` gives
every new value a source read in full, with its page.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.

**Promoted 2026-12-26**, when `PL-64NJ` closed. That comparison with Gas Man's
own engine was the only recorded blocker, and nothing else in the tree holds
this item: `docs/MODEL.md` still names intertissue diffusion only as a
limitation it does not model, `docs/PARAMETERS.md` still gives values for one
reference adult, and no module under `src/anesthesia_sim/core/` carries a fifth
compartment. The debt gate for v0.8.0 is still open, which decides when this
item is picked up and not whether it can be.

**Started 2026-12-26 on the project owner's go-ahead** (project owner,
2026-12-26). He chose "Start v0.8.0 now" on a decision card at 17:12Z, over
waiting for the paused interface design work. The two gate entries that choice
moves past, `PL-9WDN` and `PL-C14T`, each carry `deferred-from: v0.8.0`
recording it; both are classed outside `safety` and `science`, so the roadmap's
ordinary deferral route applies, and each deferral also records the check that
no user sees a wrong value from it.

**Re-confirmed 2026-12-26 against the tree: still true, with two corrections to
the citations.** Both files had changed since the brief was filed, but nothing
in them makes the work different. Two page citations in `ROADMAP.md`'s Required
scope are wrong and the specification uses the right ones: Yasuda et al.'s
Table 5 is on printed page 322, not 321 (the page markers in the corpus text put
Tables 1 to 4 on 321 and Table 5 on 322), and Berton et al.'s Table 1 prints the
fat mass index as fat-free mass index minus body mass index, which the paper's
own section 3.1 and the definition of the two indices both contradict.

**Sources read in full, 2026-12-26.** Eger and Saidman 2005, Yasuda et al. 1991
(*Anesth Analg*), Davis and Mapleson 1981 and Lerou and Booij 2001 from the
private reference corpus; Berton et al. 2022 (PMC9439993), Schlender et al. 2016
(PMC5107207) and Ashby-Thompson et al. 2020 (PMC7375836) from PubMed Central.
Ashby-Thompson was the body-surface-area source that the first round recorded as
a gap: Berton chose it over DuBois and DuBois, and four of their equations
depend on it.

**What was checked, not asserted.**

- The whole body model was computed over the supported range (age 18 to 80,
  height 145 to 200 cm, body mass index 18.5 to 60, weight 35 to 300 kg). The
  unassigned share of cardiac output stays between 0.0121 and 0.0786 and is
  never negative. The mass the organ equations do not account for is 2.11 kg at
  the reference patient but goes to -2.61 kg for a woman of 2.00 m at a body mass
  index of 18.5, so the organ equations can sum to more than body weight at the
  tall, light corner.
- Lerou and Booij's equations 22 to 28 reproduce their own Table 2 (p. 21)
  exactly at their model patient: alveolar ventilation 3.601 L/min BTPS,
  functional residual capacity 2.263 L, alveolar space 2.623 L.
- Eger and Saidman's Table 3 reproduces from its own columns: the intertissue
  group's 2.9 L at 12.6 mL per 100 mL per minute and a fat:blood coefficient of
  29 gives its published 230 min for desflurane.
- Yasuda's four fitted blood flows times their fitted volumes sum to 3.588 L/min
  for sevoflurane, against the measured total body clearance of 3.6 +- 0.6 L/min
  on p. 322, which is what the roadmap's third bullet claims.
- The existing model was run at the specified reference patient's flows and
  volumes, with the intertissue group and the unassigned flow left out. All four
  published wash-in cohorts stay inside one standard deviation and three move
  closer: sevoflurane +0.16 to -0.70 SD, isoflurane +0.31 to -0.56 and +0.38 to
  -0.40, desflurane +0.79 to -0.24.

**One structural question the sources do not settle, decided here.** Eger and
Saidman give the intertissue group a blood flow so that one uptake formula
covers every tissue, and describe its filling as diffusion from neighbouring
tissue. As an extra blood flow it cannot be supplied: at a body mass index of 60
the rate it asks for is about a quarter of cardiac output, which Berton's organ
flows have already spent, and the mixed-venous fraction would go negative. The
specification therefore draws the diffusion part from the vessel-rich and muscle
groups, split in proportion to their blood flows, and only the group's own share
of the adipose flow from arterial blood. That is both papers' stated mechanism,
it keeps the blood flows summing to cardiac output at every patient in range,
and it keeps the group's time constant inside Yasuda's measured spread.
Because the delivery rate is set per litre of tissue, the volume cancels out of
the time constant, so that agreement is one comparison against measurement and
not one per body size. The split between the two source groups is a construction
and `PL-SMJV` should measure what it is worth.

**Corrected after the blind review passes, 2026-12-26.** Both passes found that
the printed equation drove the diffusing part from the arterial fraction while
the prose said the agent leaves the vessel-rich and muscle groups. They were
right, and an arterial difference would have moved agent out of the intertissue
group early in an elimination, when the vessel-rich group sits above it and the
arterial blood below both. The equation now takes each diffusing part from the
fraction in its source group, and the two source groups' equations carry the
matching losses. Five other findings were acted on: the alveolar equation is
written out rather than said not to change, the missing lung tissue:gas
coefficient and the ventilation's gas condition are stated as gaps and filed, the
supported range and a refusal for a body heavier than the patient are stated, the
wash-in comparison says how cardiac output was handled, and the blood-flow
paragraph says the percentages depend on the patient and gives the arithmetic
behind leaving the portal organs out. Two findings were checked and not acted on:
`PL-J9NQ` is a defect and needs no roadmap entry, which `bin/docket check`
confirms, and Berton's percentages are functions of the patient rather than
fixed, so a varying remainder is not a contradiction.

**Filed and not fixed:** `PL-JD10` (the alveolar ventilation's gas condition is
not recorded, and the two figures differ by 10.7%), `PL-SWLY` (no agent file
holds a lung tissue coefficient, which the central compartment needs), `PL-4173`
(Berton's kidney equation gives no usable mass for a woman), `PL-J9NQ` (the core
refuses a flow-fraction set that does not sum to 1, so the unassigned flow cannot
be written), `PL-0M7X` (the vessel-rich
group equilibrates about 2.4 times faster than the published fits and no
document says so).

**Documents swept 2026-12-26:** `docs/MODEL.md` (the new section added, and
pointers written into section "One 70 kg adult", "Lung tissue and pulmonary
blood", "Cardiac output and flow distribution are fixed", "The fat group's blood
flow" and "Intertissue diffusion: the missing fourth compartment"),
`docs/PARAMETERS.md` (the new provenance section added, and a pointer written
into section "One 70 kg adult"), `ROADMAP.md` (read; its Required scope's two
wrong page citations are corrected in the specification and recorded above),
`docs/INTERFACE.md` and `docs/VERIFICATION.md` (searched 2026-12-26 for every
statement about the patient, the reference adult, body composition and the
number of tissue groups; both say the simulated patient is always the stored
reference adult and that nothing scales a volume or a flow from a weight, age,
sex or body composition, which stays true because none of this specification is
implemented. `PL-NPR0` is the item for the verification document).

**Session note.** This item's `model:` line asks for `xhigh` effort and the
session ran at `high`, which a session cannot raise for itself.
