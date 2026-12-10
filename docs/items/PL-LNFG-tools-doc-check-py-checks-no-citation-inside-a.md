---
id: PL-LNFG
title: tools/doc_check.py checks no citation inside a data file's sources note, so a provenance note under src/anesthesia_sim/data/ can name a test file or a docs/MODEL.md section that does not exist and make check still passes; desflurane.json named a missing tests/reference/test_published_wash_in.py until PL-DBGT repaired it, and the notes cite as bare paths and as docs/MODEL.md, 'Section', a form check_citations does not read (split from PL-DBGT's 2026-09-19 re-scope)
priority: P3
effort: M
status: done
classes: defect, test
feature: provenance
milestone: v0.7.0
touches: tools/doc_check.py, tests/unit/test_doc_check.py, docs/apparatus.md, docs/PARAMETERS.md
blocked-by: PL-R417
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-10-05
closed: 2026-11-28
pr: 2375
filed-pr: 1372
payoff: a provenance note under src/anesthesia_sim/data/ that names a test or a docs/MODEL.md section that does not exist fails make check, instead of standing for weeks as desflurane's did
tests: tests/unit/test_doc_check.py::test_a_note_naming_a_missing_test_file_is_an_error, tests/unit/test_doc_check.py::test_a_note_naming_a_missing_section_is_an_error, tests/unit/test_doc_check.py::test_this_repository_resolves_every_data_note_citation
reenters: PL-4FBP
---

**Problem.** tools/doc_check.py checks no citation inside a data file's sources note, so a provenance note under src/anesthesia_sim/data/ can name a test file or a docs/MODEL.md section that does not exist and make check still passes; desflurane.json named a missing tests/reference/test_published_wash_in.py until PL-DBGT repaired it, and the notes cite as bare paths and as docs/MODEL.md, 'Section', a form check_citations does not read (split from PL-DBGT's 2026-09-19 re-scope)

**Found 2026-10-05 working `PL-DBGT`**, whose 2026-09-19 re-scope named this
as its work before `PL-PT7M` classed that item as a live-document repair; it
is split out here rather than built there (`PL-DBGT` carries why).

**What a reader of the notes has to handle.** `check_citations` in
`tools/doc_check.py` resolves code-spanned paths, Markdown links and section
marks in the documents `read_docs` hands it. A data file's `note` strings do
not use those forms: they cite a path bare
(`tests/reference/test_published_wash_in_and_elimination.py`) and a section as
the document, a comma and the title in single quotes (`docs/PARAMETERS.md,
'Source hierarchy'`). Handing the notes to `check_citations` as they stand
would therefore check nothing.

**Measured 2026-10-05, after `PL-DBGT`'s repair.** Across
`src/anesthesia_sim/data/`, 44 `note` strings carry 48 bare path citations,
and the files carry 24 section citations in the quoted form. Every one
resolves, so the check would be preventive today. The one known miss,
`desflurane.json`'s nonexistent test path, stood from at least 2026-09-13
until this date.

**Premise re-checked at triage, 2026-10-05,** on `main` at `b67dace8`:
`check_citations` promises to resolve what "a documentation file" cites, and
`read_docs`, which hands it its input, returns Markdown documents alone; the
only reader of `src/anesthesia_sim/data/` in `tools/doc_check.py` is the
provenance table check, which reads each file's numbers and none of its
`note` strings. So nothing reads a note's citations today, as the title says.

**Why it matters.** A data file's `note` is the provenance record a reviewer
reads to learn why a clinical constant has the value it has and what verifies
it. A note naming a test that does not exist claims a verification nobody can
run, and one naming a `docs/MODEL.md` section that has moved sends the
reviewer to reasoning that is no longer there; `desflurane.json` carried the
first for three weeks with `make check` green. The notes are the one carrier of
provenance prose that no check reads.

**A new check, not a defect in one, so it waits for the generator pause.**
Reaching the notes means a reader of their own two citation forms over input
`check_citations` has never claimed to read, which is the new mechanism
`CLAUDE.md` § "What this project is" holds while any open item carries
`generator: live` - not a fix to what an existing reader gets wrong. On `main`
at `b67dace8`, `bin/docket generators` marks `PL-R417` (readers that take one
physical line for a whole statement) still generating, so `blocked-by:` names
it, as `PL-0Z0F` and `PL-JHHC` wait. Before promoting, check that `bin/docket
generators` marks no head "still generating"; building it sooner is the
owner's call, made by asking (`PL-6Q9L`).

**Generator check.** An instance of `PL-4FBP`'s fact, filed after that head
closed on 2026-09-19: the link between a document sentence and the tree fact
it restates. `PL-DBGT`, the drift this check would have caught, is in
`PL-4FBP`'s `root-cause-of:`; that head's convention reached `docs/MODEL.md`
and `README.md`, and `PL-G424`'s the apparatus documents, and neither reached
a data file's `note`. One instance after the close, so not a generator of its
own; recorded for `PL-04KR`'s re-entry reading. Not a member of `PL-R417`:
nothing here is a statement read across lines.

**Done when.** `make check` resolves every bare repository path and every
`docs/MODEL.md, 'Section'` citation in a `note` string under
`src/anesthesia_sim/data/`, reporting one that names nothing by its data file
and key path, and declining by name a note whose citation it cannot read; a
test in `tests/unit/test_doc_check.py` holds a note naming a missing test file
and one naming a missing section to an error each, and today's notes pass.

**Unblocked 2026-10-11, when `PL-R417` closed in `#1392`.** `PL-R417` was the last head `bin/docket generators` marked still generating, and with it closed the command marks none, so the pause this waited on ends when `#1392` merges. Read against the tree, nothing else holds it: no `note` string under `src/anesthesia_sim/data/` is read for citations yet.

**Disposition under PL-BLN0 (2026-11-09).** PL-BLN0 is the head over the
sentences that went stale when the code they restated changed. It binds every
paragraph of `docs/ARCHITECTURE.md` and of the last chapter of
`docs/interface-provenance.md` to the code it describes, and leaves the free
prose of `docs/MODEL.md` outside that binding, for the reason its brief gives.
This item needs a check of the citations inside a data file's sources note,
which the paragraph binding does not read. It stays its own item.

**Checked 2026-11-22** against `d4e8200`: still applies. `tools/doc_check.py` reads data files only for the provenance table, and no `note` string is read for citations. Today all 34 citations of the form `docs/MODEL.md, 'Section'` under `src/anesthesia_sim/data/` resolve, and so do the bare test paths. The check will matter more soon. The planned split of `docs/MODEL.md` moves sections that the notes cite, such as 'Parameter provenance', 'Source hierarchy' and 'The early wash-in curve against the published figures', to new documents.

**Reclassified 2026-11-28.** From `test` to `defect, test`, under `PL-W0WC`'s rule that a known gap in expected test coverage is a defect. A provenance note in `src/anesthesia_sim/data/` is the record that tells a reviewer what verifies a stored clinical value, and the check that holds every path a document cites to the tree does not read those notes. So `desflurane.json` named a test that did not exist for three weeks while every check passed. It is not `safety`: no value on screen depends on a note.

**Done 2026-11-28.** `tools/doc_check.py`'s `check_data_note_citations` reads every string in every JSON file under `src/anesthesia_sim/data/`, so `provenance_gap` and `citation` strings are read as well as `note`s. It reports three kinds of stale citation, each naming the data file and the key path, such as `sources[3].note`:

1. A bare path that the repository does not track. A path is read from the repository root where its first part is a tracked top-level directory, a dot-directory such as `.claude/` included, and from `src/anesthesia_sim/` where its first part is a directory of the package, as `core/parameters.py` and `data/patients/reference_adult.json` are cited. It reads `git ls-files`, so a file only on the disk does not count.
2. A section title quoted right after a Markdown document's path, in the forms the notes use: `DOC, 'Title'`, `DOC, section 'Title'`, `DOC section (b8), 'Title'` (which names the heading `(b8) Title`), `DOC's 'Title'` and `DOC 'Title'`. A title is matched the way `check_citations` matches a `§` mark.
3. A test function that no `def` defines in the Python files the same string cites, or anywhere under `tests/` where it cites none.

A file that is not valid JSON is declined by name. On `main` today every citation resolves, so the check is preventive, as this brief measured on 2026-10-05. The notes now cite more documents than `docs/MODEL.md`, since the split moved sections to `docs/PARAMETERS.md`, `docs/VERIFICATION.md` and `docs/INTERFACE.md`, and the check holds every one of them. Not read: a file at the repository root named with no directory, such as `ROADMAP.md`, and a section title separated from its path by other words, such as "docs/MODEL.md states the rule under 'Breathing circuit'". `docs/PARAMETERS.md` names both limits.

**Blind review, 2026-11-28.** Two passes ran on the pull request. Both said the check read the disk rather than the tracked files, and that it missed the package-relative paths, `.claude/` paths and the labelled machine-survey section the notes cite. One said a test named by function was not checked. All of those are fixed on the branch. Both said titles separated from their path are not read; that limit is now stated in `docs/PARAMETERS.md` rather than fixed, because no fixed lead-in marks where such a title starts.

Docs checked: `docs/apparatus.md` and `docs/PARAMETERS.md` now describe the check. `docs/references/README.md` and `.claude/rules/citing-sources.md` say what a note must contain and make no claim about what checks it, so they stay as they are.
