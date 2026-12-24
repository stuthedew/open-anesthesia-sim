---
id: PL-SMJV
title: Record in docs/VERIFICATION.md how far the displayed curves move when each uncertain body value is varied across its published spread
priority: P1
effort: M
status: blocked
classes: science, docs
feature: patient-model
touches: docs/VERIFICATION.md, tests
blocked-by: PL-PTYM
added: 2026-12-24
filed-pr: 2437
payoff: a reader can see how far the displayed curves move when an uncertain body value is varied across its published spread
---

**Problem.** The body values the model reads carry their own uncertainty, and
nothing records what that uncertainty does to the curves a user reads. Berton
et al.'s source studies were "adult individuals aged between 20 and 50 years"
who were "predominantly White" (*Clin Pharmacokinet* 2022;61:1251-70,
PMC9439993), so the organ masses and blood flows for anyone else carry more
spread than the figures suggest.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 6. "Procedures for assessing
uncertainty (e.g., using sensitivity analysis) of the PBPK model parameters
should be provided" (US Food and Drug Administration, Physiologically Based
Pharmacokinetic Analyses - Format and Content, 2018, p. 6). Without it, the
displayed precision of a curve implies a certainty the model does not have,
which `CLAUDE.md`'s safety-critical standard forbids.

**Done when.** `docs/VERIFICATION.md` records, for each uncertain body value,
the spread its source publishes and how far a named displayed curve moves at
each end of that spread; the figures come from a test or a script in the tree
rather than from a session's own arithmetic; and `docs/MODEL.md` points a
reader to the analysis where it states the model's limitations.

**Generator check.** None: filed by the v0.8.0 re-scoping round (`PL-VZHT`) from the owner's confirmed scope, not by a finding.
