---
id: PL-NP4S
title: GitHub has blocked pull_request_target in public repositories since 2026-12-02, so the required merge-hold check never starts and no pull request can merge
priority: P2
effort: S
status: done
classes: defect, infra
feature: irreversible-actions-refused-at-github
milestone: v0.7.0
touches: .github/workflows/merge-hold.yml
added: 2026-12-05
closed: 2026-12-07
pr: 2401
filed-pr: 2391
payoff: pull requests can merge again, because the check main requires starts on every push
---

**Problem.** GitHub has blocked pull_request_target in public repositories since 2026-12-02, so the required merge-hold check never starts and no pull request can merge

**Found 2026-12-05**, waiting on pull request 2391 (`PL-W735`). Every run of
`merge-hold` since 2026-12-02 has ended in `startup_failure` with no jobs:
five on 2026-12-05, on the branches `claude/project-thread-4es69y`,
`claude/project-thread-2aiwxd` and `claude/project-thread-9mpmvf`. The runs on
2026-11-29 passed, and `merge-hold.yml` has not changed since `#2340`. The
`checks` and `pr-title` checks still run, because they trigger on
`pull_request`. `main` requires `merge-hold`, so every open pull request is
blocked.

**Cause.** GitHub's changelog of 2026-11-02, "pull_request_target blocked by
default December 2"
(https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2),
read on 2026-12-05: "Starting December 2, 2026, GitHub Actions will block
`pull_request_target` events by default in all public repositories, unless an
applicable Actions event policy explicitly allows them." This repository is
public.

**Fix.** Keep the trigger and allow it for this one workflow. The header of
`.github/workflows/merge-hold.yml` says why the trigger is
`pull_request_target`: the job and the rule it runs are read from `main`, so a
pull request cannot edit its own hold. The job checks out `main`, runs no code
from the pull request, and has a read-only token, which is the safe use that
GitHub's "Securely using pull_request_target" page describes
(https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).
Moving the job to `pull_request` would let a pull request edit the workflow
that holds it.

The setting is the owner's, because the Actions policy API is refused through
the sessions' proxy. GitHub's "Control workflow execution" page
(https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution),
read on 2026-12-05, gives the steps: in the repository's Settings, in the left
sidebar under Actions, click Policies, and create a policy that targets the
workflow path `.github/workflows/merge-hold.yml` and, under Restrict events,
allows `pull_request_target`. After that, the next push to each open pull
request starts `merge-hold` again.

**Done when.** A push to an open pull request starts `merge-hold`, and it
finishes with a pass or a hold rather than a startup failure.

**Generator check.** One-off: a change on GitHub's side, not something the
repository produced.

**2026-12-05, 14:15 UTC.** Six more `merge-hold` runs, from 04:12 to 05:11
UTC on the three open thread branches, also ended in `startup_failure`. This
push to pull request 2391 is the first after the owner was asked for the
policy, so its run shows whether the policy is in place.

**Why it matters.** `main` requires `merge-hold`, so while it cannot start no pull request merges, and every thread's finished work waits.

**Checked 2026-12-07, at triage.** The owner added the Actions policy at about 16:25 UTC. Of the 40 `merge-hold` runs from 16:47 to 20:27 UTC, 36 finished with a pass or a hold. One ended in `startup_failure` at 19:18 UTC and three stayed queued from 19:12 UTC, all inside GitHub's incident "Disruption with GitHub Actions" (19:29 to 20:09 UTC, githubstatus.com incident history, read 2026-12-07); before the policy every run failed to start. The Done-when holds, so the item closes. If startup failures return outside an Actions incident, file a new item.
