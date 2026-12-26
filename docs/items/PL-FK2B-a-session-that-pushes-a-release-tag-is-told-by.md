---
id: PL-FK2B
title: A session that pushes a release tag is told by git that it worked, although the tag never reaches GitHub
priority: P3
effort: S
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.7
touches: .claude/hooks/git/pre-push, tests/unit/test_git_hooks.py, .claude/skills/docket/modes/release.md
added: 2026-12-26
closed: 2026-12-26
pr: 2477
payoff: a session cannot report a release as tagged because git said so
tests: tests/unit/test_git_hooks.py::test_a_push_that_sends_a_tag_is_refused_and_sends_nothing
---

**Problem.** A session that pushes a release tag is told by git that it worked, although the tag never reaches GitHub

**Reproduced 2026-12-26.** The repository's `pre-push` hook, run in a scratch
clone with `CLAUDECODE` set, let a push of a tag through. What GitHub's side does
with one is `PL-N936`'s observation of 2026-09-06, which was not repeated: the
push is dropped, git's last line is `Everything up-to-date`, and `git push
--dry-run` reports `[new tag]`.

**Why it matters.** A session that believes git reports a release as tagged when
it is not. `modes/release.md` and `docs/worker.md` explain this to every session
that reads them.

**Done when.** `.claude/hooks/git/pre-push` refuses a session's push that sends a
ref under `refs/tags/`, and the refusal says that
`.github/workflows/tag-release.yml` tags the release and gives the `git
ls-remote` line that shows whether it did. The owner's own push, which has no
`CLAUDECODE`, is left alone. The paragraph in `release.md` goes.

**Generator check.** Not a generator: the item comes from an audit the owner asked for, and each of its rules is a separate fact. No head in `bin/docket generators --misread` states this one.

**Built 2026-12-26.** `pre-push` refuses a session's push that sends a ref under
`refs/tags/`, whichever command wrote it, and the refusal says what tags a
release and how to see that it did. A branch in the same push is not sent
either, because git sends all of a push or none of it once a hook refuses.

**Documents checked 2026-12-26.** `modes/release.md` lost the paragraph. Its
later sentence on what the owner runs stays, because it says why that step is
the owner's. `docs/worker.md` § "Ref operations a session cannot perform"
describes the same failure, and the thread that is rewriting that file holds it.
`docs/apparatus.md` says what each git hook refuses, and now names this.
