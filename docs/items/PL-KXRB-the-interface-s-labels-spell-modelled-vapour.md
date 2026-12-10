---
id: PL-KXRB
title: The interface's labels spell modelled, vapour, litres and millilitres the British way, while PL-XF89 settled the tree on US spelling and PL-SRXT moves docs/MODEL.md's own prose to it
priority: P3
effort: M
status: done
classes: defect, ux
milestone: v0.7.0
touches: src/anesthesia_sim/app, tests/unit, tests/integration, docs/MODEL.md, docs/INTERFACE.md, README.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-09
closed: 2026-11-28
pr: 2378
payoff: A user sees one spelling across the interface and the documents that quote it, so a label quoted in docs/MODEL.md still matches the screen once PL-SRXT moves that document to US spelling
tests: tests/unit/test_preferences.py::test_a_unit_is_read_in_the_file_s_spelling_and_the_interface_s, tests/unit/test_preferences.py::test_every_unit_the_view_offers_survives_a_save_and_a_load, tests/unit/test_preferences.py::test_the_notice_of_refused_preferences_says_what_the_reader_can_do, tests/unit/test_display_units.py::test_the_cost_views_unit_names_are_the_members_full_spellings, tests/unit/test_dashboard_frame.py::test_the_readout_row_names_the_substance_its_numbers_belong_to, tests/integration/test_interface_wording.py::test_a_changed_line_that_only_a_screen_reader_hears_differs_from_the_approved_list
---

**Problem.** The interface's labels spell modelled, vapour, litres and millilitres the British way, while PL-XF89 settled the tree on US spelling and PL-SRXT moves docs/MODEL.md's own prose to it

**What a user sees.** The interface's text spells these words the British
way, and no interface string uses the US form. Counted on 2026-11-09 over the
string literals in `src/anesthesia_sim/app/` that are not docstrings: vapour
14, litres 8, millilitres 7, modelled 6 and millilitre 3, against none for
vapor, liters, milliliters or modeled. Examples are the readout heading
"Modelled concentrations: {agent}" (`COMPARTMENT_SUBSTANCE_TEMPLATE` in
`src/anesthesia_sim/app/dashboard_frame.py`), "Modelled, not measured" in the
same file, and the unit names "litres of vapour" and "millilitres of liquid" in
`src/anesthesia_sim/app/formatting.py` and `display_units.py`. The same screens
say "Vaporizer output" (`AGENT_COST_HEADING` in `agent_cost.py`), so one View
already mixes the two spellings. The code's own docstrings write "modeled".

**Why it matters.** `PL-XF89` settled the project's self-description against
the tree's US spelling (closed 2026-09-13), and `PL-SRXT` moves
`docs/MODEL.md`'s own prose to it. `PL-SRXT` keeps every quoted interface
label exactly as the screen shows it, so while the interface stays British the
specification must keep two spellings side by side. A user who sees
"vapour" on screen and "vapor" in the document may wonder whether they name
two different things.

**Done when.** Every string in `src/anesthesia_sim/app/` that a user can
read uses US spelling: modeled, vapor, liter and milliliter. The tests that
assert those strings, and every quotation of them in `docs/MODEL.md`,
`docs/INTERFACE.md` and `README.md`, change in the same branch, so a quoted label still matches the
screen. Docstrings and comments are outside this item. The wording and the
units shown do not change, only the spelling.

**Generator check.** One-off. The fact is which spelling the project's text
uses. `PL-XF89` decided it for `README.md` and `pyproject.toml`, and `PL-SRXT`
applies it to `docs/MODEL.md`. That is two items on one fact, and no head's
`misread:` states it. Not a re-entry of `PL-XF89`, whose scope was the
project's one-line self-description and which closed more than 30 days ago.

**Checked 2026-11-09 against the tree at the freeze (`PL-GW0P`).** Present:
at `817a4d88`, `dashboard_frame.py` already held "Modelled" seven times and
`formatting.py` held "vapour" or "litres" fourteen times. The item is classed
`ux` only, which is not debt, so v0.7.0's gate does not take it.

**Found by** the 2026-11-09 triage pass, while checking `PL-SRXT`.

**Checked 2026-11-22** against `d4e8200`: still applies. `COMPARTMENT_SUBSTANCE_TEMPLATE` in `src/anesthesia_sim/app/dashboard_frame.py` still reads "Modelled concentrations: {agent}", and `formatting.py` still spells the unit `"litres of vapour"`. A search of quoted strings under `src/anesthesia_sim/app/` finds 43 with a British form and none with a US form. Since #2109, most quotations of these labels are in `docs/INTERFACE.md`, which the done-when does not yet name beside `docs/MODEL.md` and `README.md`.

**Reclassified 2026-11-28.** From `ux` to `defect, ux`, under `PL-W0WC`'s definition of a defect. The interface's labels do not meet the decision that the tree uses US spelling (`PL-XF89`).

**Done 2026-11-28.** Every string in `src/anesthesia_sim/app/` that a user can
read now says modeled, vapor, liter and milliliter. The quotations of those
strings in `docs/MODEL.md`, `docs/INTERFACE.md` and `README.md` changed with
them, and the approved list of interface strings was rewritten and checked to
differ only in spelling. One set of words keeps the British form on purpose:
the three values of `AgentAmountUnit` in `formatting.py`, which are the words
the preferences file stores for the chosen unit. Changing them would make every
file saved by v0.6.24 or earlier be refused at the next launch. The file
therefore keeps those words, a file that names a unit in the new spelling reads
as the same unit, and every notice and refusal names a unit by its display
spelling from `AGENT_AMOUNT_UNIT_DISPLAY`. The same branch moved `README.md`'s
own prose to US spelling, as a fix in place. Checked: `docs/MODEL.md`,
`docs/INTERFACE.md`, `docs/PARAMETERS.md`, `docs/VERIFICATION.md`, `README.md`
and `ROADMAP.md`, searched for each changed string as it read before. The
other matches are the documents' own prose, which `PL-0217` moves to US
spelling, or closed records such as release notes. `PL-1VWD` holds the three
refusal messages in `core/` that still spell the words the British way.
