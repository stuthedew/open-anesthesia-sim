---
id: PL-5PNY
title: Specify the five-compartment model and the body built from age, sex, height and weight, before any code changes
priority: P1
effort: L
status: ready
classes: science, docs
feature: patient-model
touches: docs/MODEL.md, docs/PARAMETERS.md
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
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
