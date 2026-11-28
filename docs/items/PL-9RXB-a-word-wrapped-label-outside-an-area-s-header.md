---
id: PL-9RXB
title: A word-wrapped label outside an Area's header and pinned row can still end a line with a number whose unit starts the next line, such as the chart's saved-axis-top notice breaking between 3 and ×MAC
status: untriaged
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/workspace_tabs.py, tests/integration/test_qt_widgets.py, tests/integration/test_view_contract.py, tests/integration/simulation_view/test_simulation_view_foreground.py, tests/integration/approved_interface_strings.json, docs/INTERFACE.md
added: 2026-11-28
filed-pr: 2372
---

**Problem.** A word-wrapped label outside an Area's header and pinned row can still end a line with a number whose unit starts the next line, such as the chart's saved-axis-top notice breaking between 3 and ×MAC

`PL-BQB6` (`#2372`) made each line of an Area's header and of its View's pinned row keep a number on one line with the word after it. A wrapping label there joins each whole number to the word after it with a no-break space, unless that word is a dash (`number_kept_with_its_unit` in `app/qt_widgets.py`), following Google's developer documentation style guide, "Units of measurement" (https://developers.google.com/style/units-of-measure, read 2026-11-28). A label that `styled_label` builds with `wrap=True` is an ordinary word-wrapped `QLabel` and does not. So the concentration chart's notice about a saved axis top that is not one of the choices ("... the numbers 1.5, 3 or 4.5 ×MAC, so every chart and schematic shows 3 ×MAC ...", `_state_notice` in `app/views.py`) can end a line with "3" and start the next with "×MAC", while the schematic's copy of the same notice cannot. Found on 2026-11-28 by `tests/integration/test_view_contract.py`, whose expected text for the two copies now differs by those no-break spaces.

**Direction.** Count the word-wrapped labels whose text can hold a number followed by its unit, and give them the same no-break spaces, either in `style_label` or in a label class that applies them in `setText` as `OneLineWhereRoomLabel` does. The approved interface wording list changes where a listed string holds such a space.
