---
id: PL-DH8W
title: Test that compartment volumes sum to the body and blood flows sum to cardiac output at every patient the model accepts
priority: P1
effort: M
status: blocked
classes: science
feature: patient-model
touches: tests, src/anesthesia_sim/core
blocked-by: PL-PTYM
added: 2026-12-24
filed-pr: 2437
payoff: the body equations are shown to hold together at every patient the model accepts, not only at the reference adult
---

**Problem.** The conservation tests check one body, the reference adult. Once
the compartment volumes, the blood flows, the cardiac output and the
ventilation are all computed from the patient's four characteristics, each of
them is a result rather than a stored number, and nothing checks that they
still add up.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 4. Reporting practice for
physiologically based models asks for exactly this: "The maintenance of
mass-balance as well as blood flow balances within the model should be
supported" (European Medicines Agency, EMA/CHMP/458101/2016, p. 14). A body
whose compartments do not sum to the patient's mass, or whose flows do not sum
to cardiac output, gives a plausible curve for a patient who does not exist.

**Done when.** A test asserts, over a spread of patients the model accepts and
at each limit of its range, that the compartment volumes sum to the body's
volume, that the compartment blood flows sum to cardiac output, and that the
agent is conserved across every compartment, each to the precision the
conservation tests already use.

**Generator check.** None: filed by the v0.8.0 re-scoping round (`PL-VZHT`) from the owner's confirmed scope, not by a finding.
