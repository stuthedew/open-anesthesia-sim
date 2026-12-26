---
id: PL-FK2B
title: A session that pushes a release tag is told by git that it worked, although the tag never reaches GitHub
priority: P3
effort: S
status: ready
classes: infra
feature: executable-instructions
touches: .claude/hooks/git/pre-push, tests/unit/test_git_hooks.py, .claude/skills/docket/modes/release.md
added: 2026-12-26
payoff: a session cannot report a release as tagged because git said so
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
