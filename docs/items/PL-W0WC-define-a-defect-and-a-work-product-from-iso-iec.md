---
id: PL-W0WC
title: Define a defect and a work product from ISO/IEC/IEEE 24765, class a known gap in expected test coverage as a defect, and re-class the open items the definition reaches
priority: P2
effort: M
status: done
classes: docs
milestone: v0.7.0
touches: .claude/skills/docket/modes/triage.md, docs/items, ROADMAP.md
added: 2026-11-28
closed: 2026-11-28
pr: 2371
payoff: a missing test that a stated rule expects counts as a defect, so a gap in a safety test holds a release instead of waiting unseen as test debt
verify: grep -qF 'A known gap in expected test coverage is a defect' .claude/skills/docket/modes/triage.md
---

**Problem.** The triage rules used the class `defect` without defining it. So a test that a stated rule expects, and that nobody wrote, was classed `test`, which is not debt. Such an item did not count against a release gate, and a check that passed while a behaviour it should cover went untested looked as sound as one that covered it. The project owner raised this on 2026-11-28: a known gap in expected test coverage gives false reassurance, and is more urgent than a typo.

**Why it matters.** The gate and every defect count read the class. While a missing safety test is classed `test`, a release can ship without it and nothing reports that it did.

**What was decided.** The project owner agreed on 2026-11-28 to three rules, now in `.claude/skills/docket/modes/triage.md` beside the rule for second copies of a fact:

1. A defect is a work product that does not meet a requirement or specification that applies to it now. The definition is ISO/IEC/IEEE 24765:2017 entry 3.1081, after IEEE 1044-2009, and the ISTQB glossary gives the same. The standard defines a work product as an artifact that a process produces. The rule says what counts as one here and what does not.
2. A known gap in expected test coverage is a defect, and `safety` as well where the untested behaviour, if wrong, would put a wrong, stale, unreadable or mislabelled value in front of a user. A test that no stated rule asks for stays `test`.
3. A reclassified item keeps its `added:` date, and its brief carries a dated `**Reclassified 2026-11-28.**` paragraph. The owner asked that the counts treat these as old problems with a new label, not as new defects.

**Sources read on 2026-11-28.**

1. ISO/IEC/IEEE 24765:2017, entries 3.1081 "defect", "work product", "testware" and "technical debt", read at full text from `https://swehb.nasa.gov/download/attachments/16450104/c071952_ISO_IEC_IEEE_24765_2017.pdf?api=v2`.
2. ISTQB Glossary of terms, version 3.2, Foundation Level terms, entries "defect" and "testware", from `https://sl-stb.org/docs/ISTQB%20Glossary%20of%20terms%20used%20in%20FL2018.pdf`.
3. Avgeriou, Kruchten, Ozkaya and Seaman, Dagstuhl Seminar 16162 report, 2016, doi:10.4230/DagRep.6.4.110, full text. Page 112 gives the definition of technical debt as a liability limited to internal qualities.
4. Herzig, Just and Zeller, "It's Not a Bug, It's a Feature: How Misclassification Impacts Bug Prediction", ICSE 2013, pages 392-401, full text from `https://www.st.cs.uni-saarland.de/publications/files/herzig-icse-2013.pdf`. They found 33.8% of over 7,000 bug reports misclassified, and that 39% of files marked defective never had a bug.
5. Atlassian, "Viewing an Issue's Change History", Jira 6.2 documentation, `https://confluence.atlassian.com/display/JIRA062/Viewing+an+Issue%27s+Change+History`. A change of a field records the person, the time, and the old and new values. Here git history keeps the same record, so no new field was added.

**How the counts date a reclassified item.** `bin/docket inflow` and `bin/docket hotspots` (`subprojects/docket/src/docket/hotspots.py`, which counts items classed `defect`, `safety` or `science` by `added:`) both date an item by its `added:` field, and the model review scores closed items by `reenters:` and `recurrences:`, not by class. Keeping `added:` is therefore enough for none of them to show a reclassified item as new.

**The sweep of 2026-11-28.** The 87 other open items were read against the definition. Nineteen changed class, and each brief says why under the dated paragraph:

1. Fifteen gained `defect` beside their other classes and are not `safety`: PL-0217, PL-3QSX, PL-45B4, PL-80X7, PL-9MG5, PL-KXRB, PL-MKCD, PL-XRZH, PL-V9L3, PL-G05S, PL-NVT4, PL-0SCG, PL-4NF3 (from `housekeeping`, which cannot sit beside a debt class), and the test gaps PL-VHBW and PL-LNFG. Each is deferred from v0.7.0's gate with the reason in its `deferred-from`.
2. Three test gaps became `defect, safety` at P1 and joined v0.7.0's frozen list (`ROADMAP.md`). PL-FKN7, no test that a compared run's change reaches the screen, and PL-R17Y, no test that a dropped run's panels leave the dashboard, hold the gate, because only the tests themselves can show the hazard is not live. PL-L46W, the vaporizer maxima tested only against the data files' own quotation, is deferred: the Datex-Ohmeda Tec 5 manual gives the same 5% and 8% maxima.
3. PL-7YMX became `defect` at P2 and closed in this pull request.

Two more were found already fixed by another change and were dropped: PL-4DDW by #2223 and PL-1B8B by #2232. The review of this pull request found both.

The rest kept their classes. Five were already `defect`: PL-2Y1L, PL-BQB6, PL-C14T, PL-LS34 and PL-VGVV. Every item classed `safety` or `science` is already counted by every defect count, so none of them was changed. Items classed `feature`, `planning` or `anticipated` are planned new capability. The other `test`, `refactor`, `perf`, `docs`, `infra`, `ux` and `housekeeping` items name no requirement they fail. PL-0DRD and PL-H1D9 were the closest cases, and each brief carries a dated paragraph saying why it stayed. PL-4XNT and PL-WV2L are untriaged and are left to triage under the new rule. The sweep judged `safety` only under the test-gap rule.

**Done when.** The three rules are in `.claude/skills/docket/modes/triage.md`, each open item the definition reaches carries its new class and a dated paragraph, and each newly debt item is placed by v0.7.0's gate or deferred from it.

**Generator check.** One-off. The cause is a class the rules never defined, and the definition is the fix. No head's `misread:` names how an item's class is decided; the nearest, `PL-7TB2`, is about how a workflow filing's priority band records severity.
