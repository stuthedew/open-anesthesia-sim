---
id: PL-V0W7
title: Nothing checks the seven counts in the list of rows that adopt a source other than Gas Man
priority: P3
effort: S
status: ready
classes: defect
feature: executable-instructions
touches: docs/PARAMETERS.md, tests/reference/
deferred-from: v0.8.0 - found after the freeze, and the seven counts are right today
added: 2026-12-26
filed-pr: 2475
payoff: every count in the parameter document's provenance subsection is held to the data files, not only the tier counts
---

**Problem.** `docs/PARAMETERS.md` § "Where this project stands" heads a list with
"The thirty-four rows that adopt a source other than Gas Man are of seven kinds",
and each of the seven entries states its own count: nine tissue:gas partition
coefficients, the eleventh reference-patient parameter, three vaporizer maxima,
six MAC-awake rows, nine liquid-density rows, three molar masses and three MACs
at age 40. They sum to the thirty-four the list is headed with.
`tests/reference/test_source_tier_count_figures.py` compares the thirty-four and
every tier count with the data files, but nothing reads the seven. One of them
can be changed, or can fall out of date when a value moves to another source,
without any check failing.

**Evidence, 2026-12-26.** Found while closing `PL-WLBJ`, which held the two
sentences that state the tier counts. The note to developers in the same
subsection now says that nothing checks these seven.

**The other counts in the same two subsections.** Four more counts of stored
values or of sources are checked by nothing, and they belong with the seven:
"The three MAC values ... which are tier 2" and "The two tier-3 citations are
Gas Man simulation studies" in `docs/MODEL.md` § "How sources are ranked", and
"The three stored MAC values" and "Two sources are cited beside the MAC values
but not adopted" in `docs/PARAMETERS.md` § "Where this project stands". The two
about citations count papers rather than stored values, so they need the
`sources` entries of each file, which `totals()` does not return.

**Why it matters.** A reader of that subsection uses the seven counts to see
where each stored value's authority comes from. A wrong count there sends a
reader to the wrong kind of source for a value, and the subsection is the place
the project states how well sourced its parameters are.

**What to do.** Decide first whether to hold the seven counts or to drop them
from the prose, because each entry names the kind of row anyway. To hold them,
each count needs the stored values it covers, which means reading the keys of
each kind from the provenance table rather than from the entry's words. Entry 2
states an ordinal, "the eleventh reference-patient parameter", not a count, so
one pattern per entry is needed either way.

**Generator check.** Not a generator. Three items now record a count or a
figure in the documentation that no check holds: `PL-WLBJ` for the tier counts,
closed with a test; `PL-2FQT` for how precisely a published figure is printed;
and this one. The cause each time is the same, that a check reads a value and
not the words around it, and the fix each time is one more test reading one
more sentence. Nothing generates new sentences of this kind faster than they are
held.

**Done when.** Changing any of the seven counts fails a test, or the prose no
longer states a count that nothing checks.
