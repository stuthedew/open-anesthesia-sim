---
id: PL-4173
title: Berton et al. 2022 Table 1's kidney-weight equation gives no usable kidney mass for a woman: it is negative below 2.611 m2 of body surface area at 40 years and reaches at most 0.2996 kg anywhere in the supported range, against the paper's own text that kidney weight rises with body mass index in both sexes, and PubMed holds no erratum
priority: P1
effort: S
status: ready
classes: science
feature: patient-model
touches: docs/MODEL.md, docs/PARAMETERS.md
deferred-from: v0.8.0 - not live: checked 2026-12-26 against the tree, no code reads Berton's equations and no displayed value comes from them, so no user can see a wrong kidney mass until PL-PTYM builds the body model
added: 2026-12-26
filed-pr: 2501
payoff: a woman's kidney mass comes from a source instead of from a man's equation, so the vessel-rich group's volume is right for both sexes
---

**Problem.** Berton et al. 2022 Table 1's kidney-weight equation gives no usable kidney mass for a woman: it is negative below 2.611 m2 of body surface area at 40 years and reaches at most 0.2996 kg anywhere in the supported range, against the paper's own text that kidney weight rises with body mass index in both sexes, and PubMed holds no erratum

**Problem.** Berton et al. 2022 (*Clin Pharmacokinet* 61:1251-70, PMC9439993)
Table 1 gives kidney mass in kg as `-0.11 - 0.48 x Sex + 0.003 x Age + 0.18 x
BSA`, with `Sex` 1 for a woman. For a woman of 40 years that is negative for
any body surface area below 2.611 m2, and the largest mass it reaches anywhere
in v0.8.0's supported range is 0.2996 kg, for an 80-year-old woman of 2.00 m
and 240 kg. On a grid over the whole range (age 18 to 80, height 145 to 200 cm,
body mass index 18.5 to 60) it was zero or less for 60% of the women in it.

**How it was found.** Computing the v0.8.0 body model over its whole supported
range while writing the specification (`PL-5PNY`), 2026-12-26.

**Why it matters.** A negative organ mass is impossible, and the kidneys are
about 6% of the vessel-rich group's volume, so the error moves that group's
time constant by about the same share. The specification leaves the sex term
out until a correction is read, which models a woman's kidneys at a man's mass
for her surface area.

**What was tried.** The paper's own section "Kidney Weight" says kidney weight
rises with body mass index "in both sexes", so the printed equation disagrees
with the text beside it. Figure 4a plots the predicted female line against
observed data, but it is an image and no figure data is published. A PubMed
search for an erratum on 2026-12-26 returned nothing.

**Done when** either a corrected coefficient is read in a source and
`docs/PARAMETERS.md` records it, or the project owner confirms that the sex
term stays out and `docs/MODEL.md` records the error that leaves for women.

**Generator check.** One printed equation in one paper; the companion slip in the same table (the fat mass index, recorded in `docs/PARAMETERS.md`) makes two, but both are read against the same source in one pass, so no mechanism keeps producing them.
