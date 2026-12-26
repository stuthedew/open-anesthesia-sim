---
id: PL-19YP
title: Measure which instruction text changes what a session does, by giving fresh agents the same task with the text and without it, and cut the text that changes nothing
priority: P2
effort: M
status: ready
classes: session-cost
feature: executable-instructions
touches: docs/resident-instructions.md
deferred-from: v0.8.0 - it changes how sessions are instructed, not the patient model, so the release does not wait on it
added: 2026-12-26
payoff: the owner knows from a comparison which instructions change what a session does, and sessions stop loading the rest
---

**Problem.** The project owner asked on 2026-12-26 to "prove empirically what text actually earns its context window". The repository keeps a rule loaded on an argument about when a session needs it (`docs/resident-instructions.md`). No run has measured whether a session behaves differently without the rule.

**Why it matters.** A rule that sessions already follow without being told costs context in every session and changes nothing. A rule that sessions break even when told needs a check, not more words. Only a comparison shows which rules are which.

**What to do.**

1. Before any run, write down the tasks, what counts as following each rule, how many runs each arm gets, and what result would cut a rule.
2. Give fresh agents the same task in two arms: with the instruction text, and without it. Confirm from each run's transcript what it had loaded.
3. Score each run with a script where the rule leaves a trace a script can read. Where it does not, use a reviewer that is not told which arm it reads.
4. Cut the text whose rule is followed equally often without it, unless the rule protects a clinical value. Report where the sample is too small to tell.

**Done when.** The method, the runs, the counts with their intervals, and the text that was cut are recorded in this item.

**Generator check.** None. The owner asked for the measurement.
