---
id: PL-80X7
title: docs/MODEL.md sizes the fixed-alveolar-volume assumption against agent uptake alone, omitting the respiratory-quotient volume change of comparable size
priority: P2
effort: S
status: done
classes: defect, docs
feature: model-spec-accuracy
touches: docs/MODEL.md, docs/references/README.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-09-20
closed: 2026-11-28
pr: 2380
payoff: the fixed-alveolar-volume argument a nitrous-oxide scoping round is told to read sizes both terms that change alveolar volume, not one of the two
verify: grep -qF 'takes up more oxygen than it gives back as carbon dioxide' docs/MODEL.md
---

**Problem.** docs/MODEL.md sizes the fixed-alveolar-volume assumption against agent uptake alone, omitting the respiratory-quotient volume change of comparable size

 — found while closing `PL-WJNS`.

`docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume" justifies holding $`V_A`$ constant by
comparing the pulmonary uptake rate against alveolar ventilation: sevoflurane
at 2% removes 1.6% of each inspired alveolar volume, "which a fixed volume can
ignore and does", against nitrous oxide's 29%. The conclusion is almost
certainly right. The comparison is incomplete: the patient's respiratory gas
exchange also changes alveolar volume, at oxygen consumed minus carbon dioxide
produced — about 50 ml/min at a respiratory quotient of 0.8 for a 70 kg adult,
which is roughly 1.25% of the reference adult's 4 L/min alveolar ventilation
and therefore of the same order as the 1.6% the argument does weigh.

**Why it matters.** The section says the fixed volume is "correct rather than
merely convenient" for the agents this model ships, and that claim rests on a
one-term comparison against a two-term quantity. Adding the missing term does
not change the verdict — 1.6% and 1.25% together are still nothing beside 29% —
so this is a completeness defect in a published argument rather than a wrong
number, and no stored value or displayed output moves. It is worth correcting
because the section is the one a milestone scoping nitrous oxide is told to
read, and it is where the two standard formulations that lift the constraint
are written.

**Where.** `docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume", the paragraph beginning "The
alveolar volume is held constant" and the two-row comparison table under it.
Note the circuit-side statement in § "Breathing circuit" is *not* affected and
should not be changed to match: carbon dioxide nets to nothing at the circuit
boundary, because the absorbent removes what the blood returned.

**Done when.** The comparison names the respiratory-gas term, sizes it, and
says why the verdict is unchanged.

**Checked 2026-11-22** against `d4e8200`: still applies. The paragraph "The alveolar volume is held constant, and that is what excludes nitrous oxide" in `docs/MODEL.md` § "Alveolar gas" and the table under it still compare agent uptake alone with alveolar ventilation. Neither names the volume change from oxygen consumed minus carbon dioxide produced. No `PL-80X7` marker is in `docs/MODEL.md`. The paragraph was reworded in plain English by #1945 (`85c1ad63`), but its comparison did not change.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. `docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume" says that a fixed volume can ignore the 1.6% of ventilated volume that sevoflurane uptake removes. The comparison leaves out the volume change from oxygen taken up and carbon dioxide given off, which this brief sizes at 1.25%, so the argument it publishes is incomplete.

**Done 2026-11-28.** `docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume" now sizes the second term. Lerou and Booij's model patient, an anesthetized 70 kg man aged 40, takes up 201 ml/min STPD of oxygen and gives off 165 ml/min STPD of carbon dioxide, a respiratory exchange ratio of 0.82 (Br J Anaesth 2001;86:12-28, Table 2, printed page 21). The difference, 36 ml/min STPD, is 44 ml/min BTPS by their Table 4's factor of 1.21038 (printed page 23), which is 1.1% of the reference adult's 4 L/min alveolar ventilation. The paper was read at full text on 2026-11-28 from the private reference corpus, and its record was checked through PubMed (PMID 11575385). Together with sevoflurane's 1.6% the two terms remove less than 3% of the ventilated volume, against nitrous oxide's 29%, so the verdict is unchanged. The paragraph adds a `derived:` marker for the 1.1%, and the list of sources gains the paper.

Lerou and Booij's figures were chosen over the brief's 50 ml/min at a respiratory quotient of 0.8 because they belong to an anesthetized adult of the reference adult's weight and age, and the brief's figures had no source. They are a model paper's specification, not a measurement, and the paragraph calls them that. `verify:` changed from a search for this item's id to a search for the new sentence, because `docs/MODEL.md` is written for a clinician and carries no item ids.

**Blind review, 2026-11-28.** The two passes found two things in the first draft, and both are fixed on the branch.

1. The verdict "the two together remove less than 3% of the ventilated volume, and a fixed volume can ignore that" held only for sevoflurane at 2%, the most favourable shipped case. By the table's own formula, desflurane at 6.6%, its MAC at age 40, removes 3.5% by uptake, and at the three vaporizer maxima, with the alveolar concentration at the dial and no agent in venous blood, uptake would remove 6.5% (sevoflurane 8%), 8.1% (isoflurane 5%) and 9.5% (desflurane 18%). The table gained a desflurane row, and two new paragraphs say what the fixed volume leaves out: a patient's lungs draw in inspired gas to replace the volume removed, so early in an induction a patient's alveolar concentration runs higher than the model's by up to about that share, up to about a tenth at the highest settings. The direction is taken from the Gas Man Workbook, chapter 8, printed pp. 86 and 92, read through the corpus's text extraction on 2026-11-28. The size is the share itself: in the formulation that replaces the removed volume with inspired gas, the early quasi-steady alveolar fraction is higher by a factor of one plus the share, and in the formulation that lets the volume shrink it is higher by less than that. `docs/references/README.md` § "Philip — *Workbook for Gas Man*" records the reading.
2. The section gave 201 ml/min of oxygen two paragraphs above § "Low flow and the closed circuit", which gives about 240 ml/min from Brody's relation for the same patient, with no sentence reconciling them. The paragraph now names both, and the Gas Man Workbook's 250 ml/min for the 70 kg patient whose ventilation and cardiac output the reference adult takes (printed p. 127, checked 2026-11-28). At the same exchange ratio they make the gas-exchange term 1.3% and 1.4%, so with sevoflurane's 1.6% the two terms stay below 3%.

Files checked in the docs sweep: `docs/MODEL.md` § "Nitrous oxide and the fixed alveolar volume", § "Low flow and the closed circuit" (its 240 ml/min of oxygen is stated there as Brody's relation, which the section above now names, and the circuit-side argument is unaffected, as the brief says), the assumption list's line on the constant alveolar volume, § "What the model does not represent", and the list of sources; `docs/VERIFICATION.md` § "The alveolar gas equation in the code", whose two formulations the new paragraph's reasoning uses and which still applies; and `docs/references/README.md` § "Philip — *Workbook for Gas Man*".
