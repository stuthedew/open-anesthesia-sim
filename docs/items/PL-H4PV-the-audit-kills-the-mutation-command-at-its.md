---
id: PL-H4PV
title: The audit kills the mutation command at its limit with a plain subprocess timeout, which leaves mutmut's worker processes running
priority: P3
effort: S
status: untriaged
classes: defect, workflow
touches: subprojects/docket/src/docket/verify.py
deferred-from: v0.8.0 - found on 2026-12-24 while building PL-1BC0, after the 2026-12-10 freeze
added: 2026-12-24
filed-pr: 2445
payoff: a resumed mutation comparison has the container to itself, so the time it reports is the time the work takes
---

**Problem.** The audit kills the mutation command at its limit with a plain subprocess timeout, which leaves mutmut's worker processes running

**Problem.** `subprojects/docket/src/docket/verify.py` runs the mutation
command through `_run`, which gives `subprocess.run` a `timeout` of
`MUTATION_TIMEOUT_S`. A timeout there kills the command's own process. mutmut
runs each mutant in a worker process of its own, under a fork server, so the
workers are the command's children rather than the command itself, and a kill
of the parent leaves them to finish whatever they were running.

**Why it matters.** Found while building `PL-1BC0`, which makes a stopped
comparison resume into the trees it left behind. A worker left running from the
stopped run competes for the container's few cores with the sitting that
resumes, so the resume is slower than it looks and the time it reports is not
the time the work takes. Nothing measures how many workers survive a kill, or
for how long, so the size of this is unknown.

**What to weigh.** Starting the command in a process group of its own, with
`start_new_session=True`, and killing the group on a timeout, is the usual fix
and is a few lines. It changes how every audited command is stopped, not only
the mutation one, so the same change reaches the suite and the checks.

**Done when** a mutation command stopped at its limit leaves no mutmut worker
process running, shown by a test or by a measurement on a real run.

**Generator check.** Not a generator: one call site, found once.
