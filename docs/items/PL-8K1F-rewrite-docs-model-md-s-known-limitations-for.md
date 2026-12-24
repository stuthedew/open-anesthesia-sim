---
id: PL-8K1F
title: Rewrite docs/MODEL.md's Known limitations for the five-compartment model and the body equations, with the range the model is claimed over
priority: P1
effort: S
status: blocked
classes: science, docs
feature: patient-model
touches: docs/MODEL.md
blocked-by: PL-XXWY, PL-SMJV
deferred-from: v0.7.0 - filed 2026-11-27 as v0.8.0's Required scope (PL-8NDZ), after Gate 3 froze. Not live: checked 2026-11-27 at 009da829, the tree has no patient age or weight input and no fifth compartment, so no displayed value is wrong until this work starts
added: 2026-11-27
payoff: docs/MODEL.md's limitations describe the model that ships, not the one it replaced
---

**Problem.** `docs/MODEL.md` § "Known limitations" describes what leaving out
the fifth compartment costs, and how the lung store is sized from round
numbers with no source. Both become false once the five-compartment model
ships, and the body equations bring limitations of their own that the section
does not mention.

**Why it matters.** `ROADMAP.md` § "v0.8.0 - the patient, on the
five-compartment model", Required scope entry 7. A clinician who trusts a
stale limitation can misread a correct value. A model is also claimed only for
the ground its data covers: "The qualification will only be valid for
situations covered by the qualification dataset" (European Medicines Agency,
EMA/CHMP/458101/2016, p. 13).

**What the section has to say.** What the five-compartment model still leaves
out; that the body equations come mostly from White adults aged 20 to 50
(Berton et al. 2022, *Clin Pharmacokinet* 61:1251-70, PMC9439993); that
underweight adults, below a body mass index of 18.5, are outside the range;
that the extra loss of lung volume in obesity under anaesthesia is not
modelled (Eger and Saidman 2005, *Anesth Analg* 100:1020-33, p. 1028); and
where the sensitivity analysis is (`PL-SMJV`).

**Done when.** Known limitations states the range the model is claimed over
and what it leaves out, and no sentence describes the four-compartment model
or the stored reference body as current.

**Re-scoped 2026-12-24** by `PL-VZHT`, from the owner's confirmed record. What changed is named above.

**Generator check.** None: filed by the v0.8.0 scoping round (`PL-8NDZ`) from its approved scope, not by a finding.
