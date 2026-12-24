---
id: PL-B3SZ
title: Make patient sex and height inputs, so the body model can work out lean and fat mass
priority: P1
effort: M
status: blocked
classes: feature, science, safety
feature: patient-model
touches: src/anesthesia_sim/core, src/anesthesia_sim/data, src/anesthesia_sim/app, docs/MODEL.md, docs/INTERFACE.md, tests
blocked-by: PL-PTYM
added: 2026-12-24
filed-pr: 2437
payoff: a user sets the patient's sex and height as well as age and weight, so the body the agent fills is that patient's
---

**Problem.** The patient's inputs are age and weight, so two adults of the
same weight and different build get the same body, and the agent fills it the
same way.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 9. Fat is the compartment that
separates two patients of the same weight: its tissue:gas coefficients are 34
for sevoflurane, 70 for isoflurane and 13 for desflurane. How much of a body
is fat is worked out from sex and height as well as weight. Berton et al.
derive fat from a fat-free-mass equation that takes sex, age, height and
weight (*Clin Pharmacokinet* 2022;61:1251-70, Table 1, PMC9439993). Lerou and
Booij set oxygen uptake from weight, height, age and sex, and functional
residual capacity from height, age and sex (*Br J Anaesth* 2001;86:12-28,
equations 22 to 28, p. 24).

**The change.** Sex and height join age and weight as patient inputs, and the
body equations read all four. Sex is a covariate of body composition here,
not of MAC: MAC does not differ between women and men (Wadhwa et al. 2003),
and `docs/MODEL.md` keeps saying so.

**Done when.** A user can set sex and height; the body the model builds
differs between two patients of the same age and weight and different height
or sex; a test shows that difference in the fat compartment's volume; and
`docs/MODEL.md` and `docs/INTERFACE.md` describe the four inputs.

**Generator check.** None: filed by the v0.8.0 re-scoping round (`PL-VZHT`) from the owner's confirmed scope, not by a finding.
