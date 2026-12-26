---
paths:
  - "/CLAUDE.md"
  - "/.claude/**"
---

# Where a rule about how sessions work is written

`CLAUDE.md` § "The queue, and how the project owner works" says that a behavior
change takes effect in the session that asks for it. Ask *at what moment a
session needs the rule, and what is the cheapest thing that delivers it then*.
There are four places, cheapest first (`PL-GDN7`):

1. **A check or a script**, wired into `make check`, a hook, or CI. It costs no
   resident context, and it never fails to fire. Deleting prose because
   something deterministic now enforces it is the strongest outcome here.
2. **A skill**, for a multi-step procedure whose trigger is the skill's own
   trigger.
3. **A path-scoped rule** - a `.claude/rules/*.md` with `paths:` frontmatter,
   which loads when a session reads, writes or edits a matching file. It suits
   a rule that matters only in part of the tree. A rule that must fire before a
   first write needs another place, because this one loads only after it.
4. **Resident in `CLAUDE.md`**, only for what a session could violate before
   it would think to look anything up.

Keep a rule that is wordy, and shorten it. Retire a rule only when a check now
catches its failure, on the test in `docs/resident-instructions.md` § "When a
resident rule is retired" (`PL-NJTZ`).
