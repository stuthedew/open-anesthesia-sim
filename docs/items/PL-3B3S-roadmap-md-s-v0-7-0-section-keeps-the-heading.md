---
id: PL-3B3S
title: ROADMAP.md's v0.7.0 section keeps the heading 'v0.7.0 - the schematic' after v0.7.0 shipped, without the 'Completed:' every other shipped milestone carries, and sits ahead of the shipped milestones; renaming it means updating the 29 files that cite the old heading, 2 of them in src/
status: untriaged
feature: roadmap-structure
added: 2026-12-10
filed-pr: 2430
---

**Problem.** ROADMAP.md's v0.7.0 section keeps the heading 'v0.7.0 - the schematic' after v0.7.0 shipped, without the 'Completed:' every other shipped milestone carries, and sits ahead of the shipped milestones; renaming it means updating the 29 files that cite the old heading, 2 of them in src/

**Where it was found.** Cutting v0.7.0 (`PL-P21M`), 2026-12-10.

**What is wrong.** `PL-W0TS` (#2058) gave every shipped milestone's section a heading that starts "Completed:" and put the shipped sections after § "Planned milestones", oldest first. v0.7.0 shipped on 2026-12-10, but its section is still headed "v0.7.0 - the schematic" and still sits between § "The debt gate" and § "v0.8.0 - the patient, on the five-compartment model". The cut left it there, as the v0.6.0 cut did, because renaming it is not a release edit. `tools/doc_check.py` now holds a quotation after a section mark to the document's headings by prefix (`PL-Q2DK`), so a rename breaks each citation of the old title: 3 in `ROADMAP.md`, 2 in `docs/INTERFACE.md`, 2 in `src/anesthesia_sim/app/` (`preferences.py`, `agent_cost.py`), 1 in `tests/integration/test_agent_cost_view.py`, and 24 item briefs (`grep -rln '"v0.7.0 - the schematic' .`).

**Done when.** The heading reads "Completed: v0.7.0 - the schematic", the section sits after § "Completed: v0.6.0 - the layout is the reader's", and every citation of the old title names the new one, with `tools/doc_check.py check` clean.
