---
id: PL-0217
title: The interface, verification and parameter documents still mix British and US spelling in their own prose (modelled, vapour, litre), though PL-XF89 settled the tree on US spelling and PL-SRXT moved docs/MODEL.md to it
priority: P3
effort: M
status: done
classes: defect, docs
feature: prose-quality
milestone: v0.7.0
touches: docs/INTERFACE.md, docs/VERIFICATION.md, docs/PARAMETERS.md, pyproject.toml, src/anesthesia_sim/app/currency_code.py, src/anesthesia_sim/app/formatting.py, tests/unit/test_formatting.py, tests/reference/test_interface_figures.py, tests/reference/test_mac_awake_washout_figures.py, tests/reference/test_parameter_source_figures.py, tests/reference/test_published_vapour_to_liquid.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-22
closed: 2026-11-28
pr: 2383
payoff: a reader of the interface, verification and parameter documents meets one spelling of each word, so no one wonders whether two spellings mean two things
verify: grep -qF '#### The exempt gridline gray' docs/INTERFACE.md
---

**Problem.** The interface, verification and parameter documents still mix British and US spelling in their own prose (modelled, vapour, litre), though PL-XF89 settled the tree on US spelling and PL-SRXT moved docs/MODEL.md to it

**Found 2026-11-22**, closing `PL-SRXT` (US spelling in `docs/MODEL.md`), whose scope was that one document. Whole-word `grep -o -i -w` counts on the branch that closed it: `docs/INTERFACE.md` has modelled 41, vapour 37, litre or litres 15 and millilitre or millilitres 51; `docs/VERIFICATION.md` 5, 5, 6 and 7; `docs/PARAMETERS.md` 2, 12, 13 and 2. `PL-SRXT` left them because three other branches were sorting those documents at the time.

**Why it matters.** Mixed spelling in one document makes it look unedited, and a reader may wonder whether "modelled" and "modeled" mark two different things.

**Done when.** The own prose of `docs/INTERFACE.md`, `docs/VERIFICATION.md` and `docs/PARAMETERS.md` uses US spelling: modeled, vapor, liter, milliliter, behavior. Text quoted from the interface, from a source or from a code name stays as written there, as `PL-SRXT` did. A label the screen shows with British spelling, such as "mL vapour", stays inside its quotation until `PL-KXRB` (the interface's own labels) changes the screen and its quotations together. A heading changes only with every citation of it.

**Generator check.** One-off: the remainder of `PL-SRXT`, split out by document. No head's `misread:` states the fact.

**Reproduced 2026-11-23.** A whole-word count of modelled, vapour, litre(s) and millilitre(s) on `main` at `d219e317` finds 145 in `docs/INTERFACE.md`, 23 in `docs/VERIFICATION.md` and 29 in `docs/PARAMETERS.md`.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. The three documents do not meet the decision that the tree uses US spelling (`PL-XF89`).

**Done 2026-11-28.** The own prose of `docs/INTERFACE.md`,
`docs/VERIFICATION.md` and `docs/PARAMETERS.md` now uses US spelling. A
search for the British forms finds only quotations of sources, which stay as
written: ISO 5360's wording in `docs/INTERFACE.md`, Kalmar's sentence and
Biro's title in `docs/PARAMETERS.md`, and Lerou's title in
`docs/VERIFICATION.md`. Two headings change with every citation of them:
§ "The exempt gridline gray", cited from
`tests/reference/test_interface_figures.py`, and § "Agent amounts in
milliliters, and the cost", cited from `src/anesthesia_sim/app/formatting.py`,
`src/anesthesia_sim/app/currency_code.py`, `tests/unit/test_formatting.py` and
`pyproject.toml`. The reference tests that find a printed figure by the
sentence around it change their search patterns to the new spelling, with no
figure, tolerance or comparison changed. Files checked: the three documents,
`docs/MODEL.md`, `README.md`, and every file under `src/` and `tests/` that
cites one of the renamed headings.

**Owner's read, 2026-11-29.** The reference-test search strings that this
item, `PL-G05S` and `PL-4VHG` changed waited for the project owner's read,
asked as whether the tests that compare the model with published data may
find their figures by the new spelling and heading names. The owner's
answer: "Have all of these research best practice? If not, please do and then
if obvious answer then go with that, or re-present after" (project owner,
2026-11-29).
The research, read on 2026-11-29, gives one answer, so the new wording was
taken:

1. The Microsoft Writing Style Guide, "Use US spelling and avoid non-English
   words" (learn.microsoft.com, updated 2022-06-24): "When the spelling of
   English words varies by locale, use the US spelling."
2. The Google developer documentation style guide's word list
   (developers.google.com/style/word-list, updated 2026-11-19) names
   Merriam-Webster as its preferred dictionary and says to use the first form
   an entry lists, so "canceled" rather than "cancelled".
3. Meszaros, *xUnit Test Patterns* (Addison-Wesley, 2007), "Fragile Test",
   read as the chapter draft at xunitpatterns.com, which says the printed
   chapter, at page 239, may differ. A test that breaks because something it
   locates things by has changed has "Interface Sensitivity", and the remedy
   is to change how the test locates them, kept in one place, which "does not
   discourage necessary changes from being made". Keeping the old spellings
   so that the tests need not change is the case it warns against.
