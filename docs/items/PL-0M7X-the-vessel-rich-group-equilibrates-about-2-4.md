---
id: PL-0M7X
title: The vessel-rich group equilibrates about 2.4 times faster than Yasuda et al. 1991 measured: 2.67 min on sevoflurane today and 2.55 min under the v0.8.0 body model, against their fitted 6.17 +- 2.65 min (Anesth Analg Table 4, p. 321) and Eger and Saidman's 5.65 min (Table 3, p. 1024), and no document records the disagreement
priority: P1
effort: S
status: ready
classes: science
feature: patient-model
touches: docs/MODEL.md, docs/PARAMETERS.md
deferred-from: v0.8.0 - not live: checked 2026-12-26 against the sources, the fitted time constant this compares with rests on a vessel-rich volume and flow that Yasuda et al. themselves reject on p. 323, and the model's displayed F_A/F_I agrees with the same volunteers' measurements within one standard deviation, so no displayed value is shown to be wrong
added: 2026-12-26
filed-pr: 2501
payoff: a clinician reading the vessel-rich trace can see how far its loading may be off, as they already can for fat
---

**Problem.** The vessel-rich group equilibrates about 2.4 times faster than Yasuda et al. 1991 measured: 2.67 min on sevoflurane today and 2.55 min under the v0.8.0 body model, against their fitted 6.17 +- 2.65 min (Anesth Analg Table 4, p. 321) and Eger and Saidman's 5.65 min (Table 3, p. 1024), and no document records the disagreement

**Problem.** The vessel-rich group's time constant is 2.67 min on sevoflurane
at the shipped reference adult and 2.55 min under the v0.8.0 body model.
Yasuda et al. 1991 fitted 6.17 +- 2.65 min to measured human washout
(*Anesth Analg* 72:316-24, Table 4, p. 321), and Eger and Saidman's Table 3
(p. 1024) uses 5.65 min. No document in this repository records that the
model's fastest tissue group equilibrates about 2.4 times faster than either.

**How it was found.** Computing the compartment time constants while writing
the v0.8.0 specification (`PL-5PNY`), 2026-12-26, from the stored partition
coefficients and both bodies' flows.

**Why it matters.** `docs/MODEL.md` already records the same kind of
disagreement for fat, in section "The fat group's blood flow" and section
"Intertissue diffusion: the missing fourth compartment". A clinician reading
the vessel-rich trace has no equivalent statement, so they cannot tell how far
the brain and viscera loading may be off.

**What the evidence is worth.** Yasuda's fitted volumes and flows are
disowned by their own authors: "our analysis clearly produces an underestimate
of tissue volumes" and "our blood flow estimates were too small for the VRG and
too large for the MG" (p. 323). Their 6.17 min rests on a vessel-rich volume of
7.4 L and a flow of 2.29 L/min (Table 5, p. 322), both of which that sentence
rejects. Eger and Saidman's 5.65 min comes from a table built for figures, not
from a measurement. Both bodies here instead agree with Davis and Mapleson's
and Berton's anatomical flows. So this is a statement to record, not a value to
adopt.

**Done when** `docs/MODEL.md` carries a paragraph, written for a clinician,
that states the measured and constructed vessel-rich time constants, the
model's own, and why the fitted figures are not adopted, and
`docs/PARAMETERS.md` carries the evidence behind it.

**Generator check.** The third compartment whose time constant is compared with a fitted one, after fat and the intertissue group, which `docs/MODEL.md` already records. The cause is that nothing holds the model's compartment time constants against the published fits at all; if the muscle group needs the same paragraph, that is the generator and this item becomes its head.
