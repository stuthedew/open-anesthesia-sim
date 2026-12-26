---
id: PL-LQ6H
title: A claim that ended when its item was closed comes back when the item is reopened, over the session that has claimed it since
status: untriaged
feature: implicit-state-machines
touches: subprojects/docket/src/docket/claims.py, subprojects/docket/tests/test_claims.py, subprojects/docket/tests/test_multisession.py
added: 2026-12-26
---

**Problem.** A claim that ended when its item was closed comes back when the item is reopened, over the session that has claimed it since

**What happens.** Session A claims an item, then marks it done or blocked on its own branch, which ends its claim. Session B claims the item, and every command names B as the holder. A then sets the item back to ready. A's old claim is live again with its earlier time, B is told to stop, and B's next claim is refused.

**Cause.** `claims.holdings` works a claim out from the branch each time. A claim that lapsed or was yielded needs a new claim to come back, and the module says so. A claim that ended through the item's status comes back when the status does, and nothing says so.

**Why it matters.** Session B did everything right and loses its work. Closing an item on a branch and reopening it because a check failed is ordinary.

**Recommendation.** Treat it like a lapse or a yield, so that only a new claim brings it back.

**Done when.** The rule is written beside the other two, a test covers the sequence above, and the random test of several sessions also blocks, reopens and takes over items.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in throwaway repositories, with the real command line.
