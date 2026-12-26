---
id: PL-XMTB
title: A mutation comparison that was stopped early passes when it is run again, without testing anything
status: untriaged
feature: implicit-state-machines
touches: tools/diff_mutation.py, tests/unit/test_diff_mutation.py
added: 2026-12-26
---

**Problem.** A mutation comparison that was stopped early passes when it is run again, without testing anything

**What happens.** `tools/diff_mutation.py --verdict` checks that a branch has not weakened a test. In the run, a real test was replaced with `assert True`. The comparison was killed after 2.2 s, and the same command was run again. The second run took 3.3 s, exited 0, reported `"uncaught": []` and said that there was "nothing to keep catching". Not stopped, the same command names the weakened test.

**Cause.** The key that says "this comparison can be resumed" is written before the two copies of the tree are built. On the second run, "no mutant was ever generated" reads the same as "every mutant has been run", because `not_checked` returns an empty list for both.

**Why it matters.** It is a check that passes with nothing behind it. `docket.toml` tells a session to run the same command again after a time limit, so the second run is the normal next step. The first run has to stop before the first result is written, which was within the first few seconds here. A first run that ends because mutmut is not installed leads to the same pass.

**Not checked.** Whether `bin/docket verify` then accepts the branch follows from reading `verify.mutation_check` and was not run.

**Done when.** A comparison is resumed only from a stage that was finished, "nothing generated" is never reported as a pass, and a test stops the first run before any result exists.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a clone of this repository.
