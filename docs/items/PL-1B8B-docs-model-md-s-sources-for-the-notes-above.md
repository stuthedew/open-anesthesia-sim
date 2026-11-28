---
id: PL-1B8B
title: docs/MODEL.md's 'Sources for the notes above' block in Known limitations lists only the five vaporizer and altitude sources, but its heading claims every note in the section
priority: P3
effort: S
status: dropped
classes: docs
touches: docs/MODEL.md
added: 2026-09-20
closed: 2026-11-28
reason: fixed by #2232, which moved the block to docs/PARAMETERS.md under a heading that names only the altitude notes; found in the review of PL-W0WC's pull request
payoff: a reader checking where a Known-limitations note comes from is not sent to a source list that never held it
verify: grep -q 'Sources for the vaporizer' docs/MODEL.md
recurrences: 2026-11-21 PL-M3J9 withdrawn 2026-11-21 PL-S64T
---

**Problem.** docs/MODEL.md's 'Sources for the notes above' block in Known limitations lists only the five vaporizer and altitude sources, but its heading claims every note in the section

**Why it matters.** The block is a provenance statement, and it is read as one:
`.claude/rules/citing-sources.md` makes the route and depth of a reading the
thing a later reviewer checks a value against. A heading that claims to source
"the notes above" while listing five vaporizer and altitude sources tells a
reader checking any other note in § "Known limitations" that its source is in
that block, which it is not - so the reader either concludes the note is
sourced when it is not, or goes looking for a list that was never written.
`docs/MODEL.md` is the authoritative specification, so a wrong statement about
where a claim comes from is the failure `CLAUDE.md`'s provenance requirement
exists to stop.

**Reproduced 2026-09-20.** `docs/MODEL.md` § "Known limitations" carries `**Sources for the notes
above**, none of which is the authority for any`, and the block under it lists
the five vaporizer and altitude sources only.

**Done when.** The block's heading names the notes it actually sources - the
vaporizer and altitude ones - rather than every note in the section, so a
reader checking any other note is not sent to a list that does not hold it.

**Checked 2026-11-22** against `d4e8200`: still applies. § "Known limitations" still has the heading "**Sources for the notes above.**" with no subsection above it narrower than the whole section, and the list under it still holds only the vaporizer and altitude sources.

**Checked 2026-11-28.** Fixed by #2232 (`PL-N83Z`, which sorted the parameter document by reader), which merged after the check of 2026-11-22. The block is now in `docs/PARAMETERS.md` under the heading "Sources for the altitude notes above", so it no longer claims to give the sources of every note in a section. That meets the condition above, so the item is dropped. The review of `PL-W0WC`'s pull request found it.
