---
id: PL-45B4
title: docs/machine-survey.md says neither ISO standard was read, while docs/MODEL.md quotes ISO 5360:2016 Table 2 and its footnote
priority: P3
effort: S
status: done
classes: defect, docs
feature: anesthesia-machine
milestone: v0.7.0
touches: docs/machine-survey.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-11
closed: 2026-11-28
pr: 2379
payoff: A reader checking the agent colours against ISO 5360 can find how the standard was read, instead of a survey that says it never was.
verify: grep -qF 'Two parts read, on 2026-11-28' docs/machine-survey.md
---

**Problem.** docs/machine-survey.md says neither ISO standard was read, while docs/MODEL.md quotes ISO 5360:2016 Table 2 and its footnote

Found by `PL-KZ60` on 2026-11-11.

`docs/machine-survey.md` § "Sources" says of ISO 80601-2-13:2022 and ISO 5360:2016: "Neither standard was read, and the route to both was a web search". `docs/MODEL.md`, in the paragraph on the agent selector's colour, quotes ISO 5360:2016 Table 2 ("Dimensions and colours of agent-specific bottle collars and connectors") and its footnote b, and refers to the standard's Scope. So somebody read ISO 5360 after the survey was written, and the survey's entry no longer tells a reader where that reading is recorded.

**Checked 2026-11-22**, at `d4e8200c`. The mismatch is still there. `docs/machine-survey.md` § "Sources" still says "**Neither standard was read, and the route to both was a web search**". The quotation of ISO 5360:2016 Table 2, its footnotes b and c and its Scope now sits in `docs/INTERFACE.md`, in the paragraph on the agent selector's colour, because #2109 (`PL-CTXZ`) moved it there from `docs/MODEL.md` on 2026-11-13. Both texts were already present at the freeze: `git show 0947408:docs/machine-survey.md` holds "Neither was read", and `git show 0947408:docs/MODEL.md` holds the footnote c quotation "Munsell colour is the original". The quotation first appears at this clone's history horizon, so the shallow clone cannot show who read the standard or how.

**Why it matters.** A reader who checks the agent colours against their source finds the survey saying that nobody read the standard, while the interface specification quotes its table word for word. They cannot tell whether the quotation came from the standard itself or from a secondary source, so they cannot judge how far to trust the colour each agent is drawn in. No displayed value changes.

**Done when.** The survey's ISO 5360 entry points to the reading that `docs/INTERFACE.md` relies on, with its route and how much of the standard was read, or says why it cannot. The item that first quoted Table 2 is the place to look for the route. Nothing in the survey rests on what either standard requires, so no other claim in it changes.

**Generator check.** A one-off. The misread fact is which sources the project has read, and at what depth. `PL-KZ60` (checking each survey claim against how far its source was read) already swept that fact for the survey, and no head's `misread:` line states it.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. `docs/machine-survey.md` says that neither ISO standard was read, and `docs/INTERFACE.md` now quotes ISO 5360:2016 Table 2, so one of the two statements is untrue.

**Done 2026-11-28.** The route was found and the standard was read. The commit that first quoted Table 2 (`417491fe`, `PL-002`, 2026-08-24) says it was "verified against ISO 5360:2016 Table 2 directly rather than against secondary sources", and neither it, its pull request (#12, no body) nor `PL-002`'s brief records how the text was reached. So this session read the standard itself: `standards.iteh.ai` answered on 2026-11-28, and its published preview of ISO 5360:2016 (`https://cdn.standards.iteh.ai/samples/68417/323ee18a5006432a870a6c09a72f60ec/ISO-5360-2016.pdf`, 11 PDF pages) holds the cover, the foreword and clauses 1 to 6. The Scope (clause 1, printed page 1) and Table 2 with footnotes a to e (printed page 5) were read in full. Every phrase that `docs/INTERFACE.md` quotes (Table 2's title, footnote b, footnote c's "Munsell colour is the original" and "nearest available colour sample", the desflurane "N.S." collar angle, the Scope's exclusion of desflurane dimensions) and every Munsell notation in its table (6,25Y 8,5/12, 7,5P4/12, 10B 4/10) matches the preview. `webstore.ansi.org`'s preview answered 403 on 2026-11-28.

`docs/machine-survey.md` now records the reading and its depth in § "Sources", names the earlier quotation and its missing route, adds a dated sentence to rule 4 of § "How a value gets into this document", and drops ISO 5360 from § "What is missing", because the Scope answers the question that bullet asked. ISO 80601-2-13 stays unread, and its entry says so.

**Files checked in the docs sweep:** `docs/machine-survey.md` (the whole file, for every mention of either standard), `docs/INTERFACE.md` (the agent-colour paragraphs and their quotations), `src/anesthesia_sim/app/theme.py` (the provenance comment, whose quotations also match), `docs/machine-abstraction.md` and `docs/MODEL.md` (no mention of either standard's reading).
