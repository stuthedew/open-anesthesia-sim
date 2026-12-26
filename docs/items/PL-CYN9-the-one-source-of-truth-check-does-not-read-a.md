---
id: PL-CYN9
title: The one-source-of-truth check does not read a path typed inside a tuple, so a tool can hold its own copy of where the simulator lives
priority: P2
effort: S
status: done
classes: defect
feature: one-source-of-truth
milestone: v0.7.8
touches: tools/fact_home_check.py, tools/doc_check.py, tools/duplicate_code_check.py, tools/type_ignore_check.py, tools/config_home_check.py, tools/us_spelling_check.py, tests/unit/test_fact_home_check.py
deferred-from: v0.8.0 - filed on 2026-12-26, after the 2026-12-10 freeze; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2494
filed-pr: 2464
payoff: a workflow tool cannot keep reading an old place after the simulator's files move
tests: tests/unit/test_fact_home_check.py::test_a_product_path_typed_inside_a_table_is_refused, tests/unit/test_fact_home_check.py::test_a_path_table_with_no_second_copy_is_accepted
reenters: PL-40SJ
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

**Counted before building, 2026-12-26.** The tables at the top of the files
under `tools/` spelled a path that `product_paths` names eight times. Two were
in `tools/doc_check.py`, one each in `tools/duplicate_code_check.py` and
`tools/type_ignore_check.py`, and four in `tools/us_spelling_check.py`. All
eight were copies, so the rule has no false finding to weigh against them.

**Built 2026-12-26, one step wider than asked.** The check reads the keys of a
dictionary as well as a tuple, a list and a set, because four of the eight
copies were keys. It compares whole paths only. A path below one that
`product_paths` names, such as `tests/unit`, is a fact of its own. Seven of the
eight copies now import the name. The eighth, in `tools/type_ignore_check.py`,
was one entry in a list of the test trees that pytest collects, so the check
now reads that list from `docket.toml`. `tools/config_home_check.py` no longer
compares the two, because there is no second copy.

**Generator check.** An instance of the fact "the value of a named constant,
read from its one definition rather than typed again at the use", which
`PL-40SJ`'s `misread:` states and `PL-H5T9` was filed under before. `PL-40SJ`
closed on 2026-10-03, so this is recorded as `reenters: PL-40SJ`. `PL-S08Z`
named this gap when it closed on 2026-10-25. The rule built here refuses the
next copy.

**Documents checked:** the docstring of `tools/fact_home_check.py` (changed),
and `docs/apparatus.md` and `.claude/rules/apparatus-standard.md`, which
describe the check without saying what it leaves out.
