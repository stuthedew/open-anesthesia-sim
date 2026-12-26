---
id: PL-LQ6H
title: A claim that ended when its item was closed comes back when the item is reopened, over the session that has claimed it since
priority: P2
effort: M
status: done
classes: defect
feature: implicit-state-machines
milestone: v0.7.8
touches: subprojects/docket/src/docket/claims.py, subprojects/docket/src/docket/cli.py, subprojects/docket/README.md, subprojects/docket/tests/test_claims.py, subprojects/docket/tests/test_multisession.py
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
closed: 2026-12-26
pr: 2481
payoff: a session that claimed an item correctly is never told to give it back
tests: subprojects/docket/tests/test_multisession.py::test_a_reopened_item_stays_with_the_session_that_has_claimed_it_since, subprojects/docket/tests/test_multisession.py::test_a_session_that_reopens_its_own_item_can_claim_it_again
---

**Problem.** A claim that ended when its item was closed comes back when the item is reopened, over the session that has claimed it since

**What happens.** Session A claims an item, then marks it done or blocked on its own branch, which ends its claim. Session B claims the item, and every command names B as the holder. A then sets the item back to ready. A's old claim is live again with its earlier time, B is told to stop, and B's next claim is refused.

**Cause.** `claims.holdings` works a claim out from the branch each time. A claim that lapsed or was yielded needs a new claim to come back, and the module says so. A claim that ended through the item's status comes back when the status does, and nothing says so.

**Why it matters.** Session B did everything right and loses its work. Closing an item on a branch and reopening it because a check failed is ordinary.

**Design, 2026-12-26: a claim that has ended stays ended.** The module already says this of a lapse, and a yield works the same way. Read the item's status at each commit of the branch that touches its file after the claim, and not only at the branch's tip. The first commit at which `releases` is true ends the claim for good. Reopening the item then needs a new `bin/docket claim`, which is refused if another branch holds it. No new record is needed, because the commits already hold the fact. Correct the module's paragraph "A claim ends in one of five ways" to say that no ended claim comes back.

**Done when.** The rule is written beside the other two and a test covers the sequence above, for a close and for a block. A session that reopens its own item with nobody else on it can claim it again. The random test of several sessions also blocks, reopens and takes over items.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with the real command line.

**Built 2026-12-26, with two corrections to the design.**

1. **What ends the claim is the change that the commit made, and not
   `releases`.** `releases` compares a blocked status with the default branch's
   copy as it is today. A branch that blocked its item would then get its claim
   back when somebody blocked the same item on `main`. `claims._status_ends`
   compares the status with the one that the same commit replaced. An edit to
   an item that somebody else blocked leaves the status as it was, so it still
   ends nothing (`PL-0JDP`). The tip is still read with `releases`, as before.
2. **`bin/docket set` says that the claim has ended.** A session that reopens
   its item now holds nothing until it claims again. It would not have known,
   and `bin/docket next` would have offered the item to another session. The
   message prints only where a commit on this branch ended the claim. The
   refusal to cut a release under a reopened release item gives the same
   advice.

**What the random test showed.** It now also blocks, reopens and takes over
items, and every failure over its 20 seeds was a fault in the test and not in
the claims.

- Blocking an item gives a branch a hold that is not a claim, so two branches
  can each hold one item, one by a claim and one by its status. The test now
  counts only claims when it asks that an item has one holder.
- A claim written after all of a branch's work stays live once the branch
  merges, until its lease ends. A claim is a commit that changes no file, so
  nothing in the squash shows that it merged. `claims._landed_through` accepts
  this limit on purpose (`PL-7XGR`), and the test now allows for it.

**What it costs.** The commits are read only for an item that the branch
claimed, changed since, and does not show as closed or blocked now.

**Documents checked:** `subprojects/docket/README.md` § "Who holds an item"
(changed), and `start.md`, `release.md`, `close-out.md` and `coordinator.md`
under `.claude/skills/docket/modes/`, which say nothing about reopening a
claimed item.
