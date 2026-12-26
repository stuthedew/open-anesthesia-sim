---
id: PL-Q4B2
title: No field of a sources entry says how much of the source was read, so five notes give no reading depth and nothing refuses the next one
priority: P3
effort: M
status: done
classes: docs
feature: executable-instructions
milestone: v0.7.8
touches: src/anesthesia_sim/data, src/anesthesia_sim/core/parameters.py, tests/unit/test_parameters.py, docs/PARAMETERS.md, docs/ARCHITECTURE.md, .claude/rules/citing-sources.md
added: 2026-12-26
closed: 2026-12-26
pr: 2490
payoff: a reader of a stored value sees whether the paper or only its abstract stands behind it
tests: tests/unit/test_parameters.py::test_every_shipped_source_says_how_much_of_it_was_read, tests/unit/test_parameters.py::test_rejects_a_read_depth_outside_the_vocabulary
---

**Problem.** No field of a sources entry says how much of the source was read, so five notes give no reading depth and nothing refuses the next one.

**Why it matters.** A figure taken from an abstract cannot be checked against the conditions under which it was measured. A reader who weighs a stored value needs to know whether the paper or only its abstract stands behind it. `.claude/rules/citing-sources.md` has asked each note for this since before 2026-11, and `PL-8ZD7`, `PL-FBY3` and `PL-KQF4` each corrected a place where it was missing or out of date.

**What was built.** Each `sources` entry has a `read_depth` field with four values, which `READ_DEPTHS` in `src/anesthesia_sim/core/parameters.py` defines: `full-text`, `part`, `abstract` and `database-record`. The loader refuses any other value, and it refuses a file at the current schema version that leaves the field out. A test requires the field of every shipped entry, and requires one document to have the same depth in every file that cites it. No simulated or displayed value changes.

**How the 56 entries were classified.** Each depth comes from the entry's own note, or from the note for the same document in another file. Five notes gave no depth: Eger 1987, Strum and Eger 1987, Johnston 1994, Lerman 1984, and Malviya and Lerman 1990. Their PubMed records were read on 2026-12-26 (PMIDs 3631593, 3605675, 8067562, 6465597 and 2339795). The figures in the notes match the abstracts, and each note now says that only the abstract was read. `full-text` means that the reader had the whole document, not that every page was read. That is why the Gas Man Workbook, Nickalls and Mapleson 2003 and Katoh 1993 are `full-text`: the private corpus holds each one, and the notes name the tables and pages that were read.

**Why the older schema versions still load.** The field is new and changes the meaning of no other key, so each family's window now accepts the version before it, as `SupportedSchemaVersions` allows with a stated reason. An older file loads with `read_depth` None. That also keeps `tests/reference/test_sevo_patient.py`, whose payload is at the older version, as it is.

**Also corrected.** `docs/PARAMETERS.md` said that agent files must be version 4, though the loader has required version 5 since `PL-LBVN`. The sentence is gone, because the numbers are in `core/parameters.py`.

**Where the idea came from.** It is one of the leads in `PL-4643`, the instruction audit of 2026-12-26, which counted 13 of 56 entries with no depth by a stricter reading of the notes.

**Generator check.** The fact misread is how much of a source was read. Prose in each note was its only home, and the field now holds it.

**Blind review, 2026-12-26.** Two passes read the change without this file.

1. Should-fix, both passes: a file at the current version that left the field out loaded with no error. Fixed. The loader now refuses it.
2. Should-fix: the documents defined the field by what the reader had read, and the code by what the reader had. Fixed. All of them now say what the reader had, and the note names the passages that were read.
3. Should-fix: the Johnston 1994 note said that the study confirmed 18% as the vaporizer's maximum, and the abstract says only that settings from 1% to 18% were tested. Fixed. The note now points to the manufacturer's specification sheet for the range.
4. Optional: do not widen the schema window. Rejected, because the field is new and every other key means the same.
5. Optional: an entry whose depth is `null` got a message that did not name the accepted values. Fixed.
6. Optional: the De Wolf 2012 notes in the three agent files gave no route or date. Fixed, from the reading of 2026-09-13 that the machine file records.

**Done when.** Every shipped entry has the field, and a test fails for one that lacks it.

**Documents checked 2026-12-26.** `docs/PARAMETERS.md`, `docs/ARCHITECTURE.md`, `docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`, `docs/machine-abstraction.md`, `docs/machine-survey.md`, `README.md`, `CONTRIBUTING.md` and `.claude/rules/citing-sources.md`, searched for `authority_for`, for `schema_version` and for the names of the fields. The first two and the rule describe the format, and each was changed.
