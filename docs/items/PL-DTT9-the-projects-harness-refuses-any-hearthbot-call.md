---
id: PL-DTT9
title: The Projects harness refuses any hearthbot call whose input a hook changed, so owner_ask_guard's rewrite stops a thread's message that names a held pull request instead of attaching the question
status: untriaged
feature: owner-ask-by-state
touches: .claude/hooks/owner_ask_guard.py
added: 2026-12-10
filed-pr: 2425
---

**Problem.** The Projects harness refuses any hearthbot call whose input a hook changed, so owner_ask_guard's rewrite stops a thread's message that names a held pull request instead of attaching the question

**What happened (2026-12-10, `PL-73TD`).** A Projects thread whose pull
request waits on the owner's read called `update_progress_checklist` with a
checklist that said "draft pull request #2425". `owner_ask_guard` appended its
`NONE_RECORDED` line through `updatedInput`, and the harness refused the call:
"A settings hook changed this tool call's input. That is allowed only for
calls that run in the same environment as the hook, and this one does not, so
the call was not made. Retrying will not help while the hook keeps changing
the input." The same call without the words "pull request" and the number
went through.

**What it costs.** While a thread's pull request waits on the owner's read,
every progress note, checklist and reply that names a pull request is
dropped, unless its text already holds the recorded question word for word.
The thread sees the refusal, but nothing reaches the person, and the guard's
docstring says the 2026-11-04 check found the rewrite stored, so a session
that trusts the docstring expects the question to be attached.

**What to do.** Find what the harness now accepts. One route is to refuse
the call with a message that gives the session the question to include,
since a refusal changes no input. Then update the docstring's "How the
rewrite reaches the owner" paragraph to match.
