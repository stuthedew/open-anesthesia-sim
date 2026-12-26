---
paths:
  - "/docs/items/**"
  - "/docs/WORKING_NOTES.md"
  - "/.claude/skills/**"
  - "/.claude/rules/**"
---

# When a citation that has drifted is a finding, and when it is not

A sentence that names a path, a line, a symbol, or another item's title or
status can stop being true when the tree changes (project owner, 2026-09-19,
ratified, over marking each such sentence as live or dated across the apparatus
documents; `PL-G424` holds the counts).

## The decision

**A closed item's brief is a historical record.** It says what was true when
the work was done. Drift in a `done` or `dropped` brief is **not a finding**:
leave it, file nothing about it, and do not count it when sizing a cluster.

**An open item's brief and the standing documents are live**, and a session
acts on them. Repair drift there in place, in the commit you are already
making. The repair needs no item of its own and does not count towards the cap
of two in `.claude/skills/docket/modes/start.md` § "Fix a small defect in
place". Declare the file in the current item's `touches` first.

**Cite a symbol, a heading or a quoted string, never a line number** -
`app/chart_frame.py`'s `trace_style`, not a line of that file. A line number is
wrong the next time anything is inserted above it, and so is the number that
replaces it.

## What the script decides, and what stays yours

`tools/doc_check.py` fails a live document that cites a line past the end of
its file, or a path that git once held and no longer does. Two forms tell it
that a citation is deliberate:

- An `<!-- absent: path -->` marker under the paragraph, where a brief names a
  removed file on purpose.
- A closed fenced block, where an item's subject is itself a broken citation
  and the brief quotes it.

Whether a line that exists still says what the prose claims is yours to check.
So is prose drift that is not a citation, such as a stale measurement or a
heading that still reads "Open" over a resolved thread. File it under
`CLAUDE.md`'s capture rule, except in a closed brief.

## Record whether the owner ratified or specified a decision

This completes the bullet in `CLAUDE.md` § "Working with the project owner".
Write a decision taken on a session's recommendation as `(project owner, DATE,
ratified)`, and name in one clause what it was chosen over. Write one that the
owner specified as `(project owner, DATE)`.

The plain form means "specified" only from 2026-09-16. A plain record dated
earlier does not say which kind it is, so reopen it on ordinary evidence, and
say that the kind is unrecorded (`PL-GDN7`).
