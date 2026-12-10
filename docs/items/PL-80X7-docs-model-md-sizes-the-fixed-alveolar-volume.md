---
id: PL-80X7
title: docs/MODEL.md sizes the fixed-alveolar-volume assumption against agent uptake alone, omitting the respiratory-quotient volume change of comparable size
priority: P2
effort: S
status: done
classes: defect, docs
feature: model-spec-accuracy
milestone: v0.7.0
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

**Owner question and research, 2026-11-29.** The owner was asked whether `docs/MODEL.md` should say that, early in an induction at the highest vaporizer settings, the model's alveolar concentration can read up to about a tenth lower than a patient's, or should size only the case of sevoflurane at 2%. On 2026-11-29 he asked for best practice to be researched first, and for the obvious answer to be taken if the research gave one. What was read, and how deeply:

1. The FDA guidance "Assessing the Credibility of Computational Modeling and Simulation in Medical Device Submissions" (17 November 2023), read in full from `https://www.fda.gov/media/154985/download` through `pdftotext`. Section VI.D, printed p. 35: "It is important to explicitly state any limitations of the model and provide a rationale for why they do not reduce confidence in using the model for the COU, referring to the credibility evidence or other scientific knowledge as appropriate." The guidance is nonbinding and written for device submissions, so it is evidence of practice rather than a rule this project is bound by.
2. `CLAUDE.md`'s safety-critical standard asks the same: "Make uncertainty and model limitations visible rather than allowing numerical precision or polished graphics to imply more certainty than the model supports."
3. Eddy et al., "Model transparency and validation", ISPOR-SMDM Task Force-7, Med Decis Making 2012;32:733-743 (doi:10.1177/0272989X12454579) and Value Health 2012;15:843-850 (doi:10.1016/j.jval.2012.04.012). Only the abstracts were read, through PubMed: they list limitations among what a model's nontechnical description must give. The full text was not reached: the Value in Health site answered 403, and the Harvard and Bristol repository records hold only the abstract. Nothing here rests on it.
4. Taheri and Eger, Anesth Analg 1999;89:774-780 (doi:10.1097/00000539-199909000-00047). The abstract, read through PubMed, says 4% rather than 0.5% desflurane given with 65% nitrous oxide did not speed desflurane's own rise of FA/FI, in groups of six. The article's full text was refused (journals.lww.com 403), and the thesis copy on escholarship.org was read only through a fetch tool's summary, because the site refused a direct download. By this section's formula, 4% desflurane removes about 2.1% of alveolar ventilation, which groups of six would not be expected to resolve, so the finding agrees with the stated bound and does not test the bound at 18%.
5. Korman and Mapleson, "Concentration and second gas effects: can the accepted explanation be improved?", Br J Anaesth 1997;78:618-625 (doi:10.1093/bja/78.5.618). Only the abstract was read, through PubMed; bjanaesthesia.org answered 403. It says the lungs can make up the volume taken up by drawing in more gas, breathing out less, or shrinking, and that accounts which assume the first are unbalanced, since a constant-volume ventilator rules it out.

The research settles the question: a known limitation is stated, with its size, so "State the size" is taken, as built. Point 5 found a defect in the paragraph the owner was asked about: it said only that a patient's lungs draw in inspired gas. The paragraph now names all three ways and says which gives the largest effect. That rests on a volume and agent balance worked here, not on the abstract. With $`\dot V_A`$ inspired and expired in the model and $`U`$ the volume the blood removes, drawing in $`\dot V_A + U`$ adds $`U F_I`$ of agent per minute to the model's balance. Breathing out $`\dot V_A - U`$, or keeping inspired and expired equal while the volume shrinks at the rate $`U`$, adds $`U F_A`$. During uptake $`F_A < F_I`$, so the first way gives the largest difference, which is the bound the paragraph states. The nitrous oxide paragraph's "inspired gas is drawn in to replace the volume" now points to the same three ways.

**Rewritten for its readers, 2026-11-29.** The owner, shown the reworded paragraph, asked: "Can you rewrite using best practice technical writing for humans?" The whole section was rewritten, because the guides' first advice, to put the conclusion first, applies to the section and not to one paragraph. These guides were read in full in the session, each through its own page:

1. Digital.gov's plain language guides (US General Services Administration, adapted from PlainLanguage.gov), pages "Principles", "Writing for understanding", "Clear and short", "Style" and "Lists" (digital.gov/guides/plain-language/). They say to summarize up front, use tables and lists, give each paragraph one topic and a topic sentence, keep one idea to a sentence, use examples, and introduce a list with a lead-in sentence.
2. Google's developer documentation style guide, pages "Highlights" and "Lists" (developers.google.com/style/). It says to introduce a list with a complete sentence, to number a list only when it is a sequence, and to leave out end punctuation on items with no verb.
3. Nielsen Norman Group: Schade, "Inverted Pyramid: Writing for Comprehension" (2018); Nielsen, "How Users Read on the Web" (1997); Loranger and Moran, "Writing Digital Copy for Domain Experts" (2017). They say to start with the conclusion, because 79% of test users scanned a new page, and that medical and scientific experts also scan, want the summary at the top with the detail layered below it, and want facts and citations.
4. Gopen and Swan, "The Science of Scientific Writing", American Scientist, 1990, read in full from a reprint on a Columbia University course page. It says to keep a subject next to its verb, to give context before new information, and to put the new information at the end of the sentence.

What changed, and why each change follows from them:

1. The section opens with the result: early in an induction, the model's alveolar value reads low by less than 3% at 2% sevoflurane, less than 5% at desflurane's MAC and less than 10% at the highest settings, each as a share of the patient's value. An example at 2.00% sevoflurane shows that the figures are shares of the value and not percentage points, which a clinician could otherwise assume. Each bound is $`u/(1+u)`$, where $`u`$ is the share of alveolar ventilation that uptake and gas exchange remove together: 2.7% to 3.0% for sevoflurane at 2%, 4.6% to 4.8% for desflurane at 6.6%, and 10.6% to 10.8% for desflurane at 18%, which give 2.6% to 2.9%, 4.4% to 4.6% and 9.5% to 9.8%. The earlier text said "about 5%" for desflurane at 6.6%, which was the share of ventilation, and "about a tenth" at the highest settings.
2. The three ways are a bulleted list, not a numbered one, because they are not a sequence. The Gas Man sentence names the way it models instead of pointing to "the first way".
3. The shares at the three vaporizer maxima moved from one sentence into the table, so the six cases can be compared at a glance.
4. The reasons and the detail follow under two run-in headings, "Why the model reads low." and "How large the gap is.", which is the form `docs/MODEL.md` uses elsewhere.
5. The sentence on a ventilator that delivers a set volume moved to the top, beside the figures it qualifies. Each figure there is stated as "less than", so the separate sentence calling them upper bounds was cut.

No stored value changed. Each figure was recomputed from the stored blood flow, ventilation, solubilities and dial maxima.

**Owner's read, 2026-12-07.** Asked whether the rewritten section tells a clinician clearly how far the model's alveolar value can be from a patient's early in an induction, and why, with "Use the rewrite" recommended over keeping the earlier wording, the owner answered at 14:43 UTC: "Agree with best practice recs". The rewrite stays as committed (project owner, 2026-12-07, ratified, over keeping the earlier wording). No text changed after his read.
