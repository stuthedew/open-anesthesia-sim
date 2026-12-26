---
id: PL-3QCX
title: Correct the statements in the developer documents that the instruction audit found false
status: untriaged
feature: executable-instructions
added: 2026-12-26
---

**Problem.** Correct the statements in the developer documents that the instruction audit found false

**Also check, from the blind review of PL-RNPK's branch (2026-12-26).** `docs/ARCHITECTURE.md` § "Data flow" says that the display modules it lists are testable with no toolkit loaded, and nothing checks it. `BOUNDARIES` in `tools/import_boundary_check.py` keeps the toolkit out of `core/` and `layout/` only. A boundary that lets only the modules that draw with Qt import it would hold the sentence.
