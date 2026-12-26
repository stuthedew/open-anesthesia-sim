---
id: PL-3QCX
title: Correct the statements in the developer documents that the instruction audit found false
priority: P3
effort: S
status: done
classes: docs, defect
feature: executable-instructions
milestone: v0.7.7
touches: docs/ARCHITECTURE.md, docs/apparatus.md, docs/maintainer.md, docs/worker.md, CONTRIBUTING.md
deferred-from: v0.8.0 - filed 2026-12-26, after the 2026-12-10 freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2472
payoff: a contributor or session that follows the developer documents is told what the code and GitHub's settings do now
verify: grep -qF 'A third required job, `merge-hold`' CONTRIBUTING.md
---

**Problem.** The audit of agent-facing text (Order item 89, 2026-12-26) found statements in the developer documents that the code or the settings contradict. Each was checked again before it was changed.

**Why it matters.** Sessions and contributors act on these documents. A worker that named its branch as `docs/worker.md` said would have been invisible to the tools that look for `claude/` branches.

**Done when.** Each statement below is true, or gone.

**Corrected 2026-12-26.**

1. `docs/ARCHITECTURE.md`: `core/validation.py` has four sign-and-finiteness guards, not three, so the count is gone. The halt gate covers every slot that reads or changes a run, not every slot. The app writes three things outside its own tree, `failures.log` among them, not two. `app/qt_chart.py` and `app/qt_widgets.py` were listed among modules that load no toolkit, and both draw with Qt.
2. `docs/maintainer.md`: the paths that wait for an `Owner-read:` record left out `docs/VERIFICATION.md` and `docs/PARAMETERS.md`. The text now names `READ_PATHS`, which holds the list. `tools/model_doc_review.py` sends four specification documents, not two.
3. `CONTRIBUTING.md`: `main` requires three checks, not one. GitHub's branch protection, read 2026-12-26, lists `checks`, `pr-title` and `merge-hold`.
4. `docs/worker.md`: a batch branch is now named `claude/batch-...`, because `claims.AGENT_BRANCH_PREFIX` is `claude/`, and the document said `codex/batch-...`. The reason that a session has no second route to delete a branch is now `.claude/hooks/gh_write_guard.py`, because sessions no longer have the GitHub MCP tools that it named.
5. `docs/apparatus.md`: `.claude/settings.json` wires four scripts, not five, so the count is gone. The account of `tools/import_boundary_check.py` said that it measures four claims, and its table holds many more entries than four. The account repeated each entry's reason, which the table already gives, so it now points to the table. The list of tools that read the network was incomplete and changed nothing a reader does, so it is gone.

**Checked and left as it was.** `docs/worker.md` forbids `# type: ignore` and `noqa`, and `verify.SUPPRESSIONS` does not list them. The sentence is an instruction to a worker, not a statement about that list, so the two do not conflict.

**Still open.** `docs/ARCHITECTURE.md` § "Data flow" says that the other display modules load no toolkit, and nothing checks it. `PL-M9CY` adds that check, as a test that imports the modules with Qt made unavailable.

**Generator check.** An instance of `PL-4FBP`'s fact, the link between a sentence in a document and the code it restates. Where the code holds the list, the text now points to it, so those sentences cannot go stale again.
