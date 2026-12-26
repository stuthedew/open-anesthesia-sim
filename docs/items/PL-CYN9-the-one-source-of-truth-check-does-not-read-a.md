---
id: PL-CYN9
title: The one-source-of-truth check does not read a path typed inside a tuple, so a tool can hold its own copy of where the simulator lives
status: untriaged
touches: tools/fact_home_check.py
added: 2026-12-26
filed-pr: 2464
---

**Problem.** The one-source-of-truth check does not read a path typed inside a tuple, so a tool can hold its own copy of where the simulator lives

**Reproduced 2026-12-26.** `tools/us_spelling_check.py` had
`PROSE_TREES = ("src/anesthesia_sim", "tests")` and a second tuple of the four
specification documents, although `tools/product_paths.py` is the one home of
each. `tools/fact_home_check.py` passed it, and its docstring says that a path
inside a tuple is not read. The copy was replaced in the commit that filed this
item (`PL-CD5H`).

**What else holds one.** A search of module-level tuples, lists, sets and
dictionaries for a path that `product_paths` names also found `"src"` in
`tools/duplicate_code_check.py`, `"tests"` in `tools/type_ignore_check.py`, and
the exemption table's keys in `tools/us_spelling_check.py`. Docket's own modules
cannot import `tools/`, so theirs are not copies.

**Why it matters.** A tool that types the path keeps reading the old place after
the package moves, and reports no errors because it finds no files.

**Done when.** The check refuses a path that `product_paths` names inside a
module-level tuple, list or set under `tools/`, or this item is dropped because
the copies it would catch are fewer than its false findings.
