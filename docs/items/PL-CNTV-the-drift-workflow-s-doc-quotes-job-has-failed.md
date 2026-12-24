---
id: PL-CNTV
title: The drift workflow's doc-quotes job has failed on main every week since 2026-11-23: five quotations of code.claude.com pages, four in docs/maintainer.md and one in .claude/hooks/webfetch-quote-note.sh, are no longer on the pages they cite
status: untriaged
added: 2026-12-24
---

**Problem.** The drift workflow's doc-quotes job has failed on main every week since 2026-11-23: five quotations of code.claude.com pages, four in docs/maintainer.md and one in .claude/hooks/webfetch-quote-note.sh, are no longer on the pages they cite

**Found 2026-12-24** in the session-start hook's report, while `PL-3QYG`'s
measurement ran. The weekly runs of `drift.yml` from #18 (2026-11-23) to #23
(2026-12-21) all failed in this job, except #20, which skipped it. Run on
2026-12-24 at `72f8b8fd`, `python3 tools/doc_quote_check.py` names five
quotations, one more than run #23:

| File | Page it cites | Quotation starts |
| --- | --- | --- |
| `docs/maintainer.md` | `model-config.md` | "Opus 5.5 at medium matches or exceeds" |
| `docs/maintainer.md` | `claude-projects.md` | "Cloud threads use a default Anthropic-hosted environment" |
| `docs/maintainer.md` | `settings.md` | "not read. Both stay on your machine" |
| `docs/maintainer.md` | `claude-code-on-the-web.md` | "You pick a cloud session's permission mode" |
| `.claude/hooks/webfetch-quote-note.sh` | `tools-reference.md` | "For most fetches, it then runs the prompt" |

**Done when** each page has been read again, each quotation is corrected or its
claim withdrawn, and the job passes when it is run by hand on `main`. `PL-J2VF`
is the last time this happened, and how it was fixed.
