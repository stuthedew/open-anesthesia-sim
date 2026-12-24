---
id: PL-CLT6
title: The page-state walk does not reach five of the banners the run can show, nor a refused preview or a refused Reset
priority: P2
effort: M
status: untriaged
classes: defect, test
feature: presentation-safety
deferred-from: v0.8.0 - the walk it extends was built on 2026-12-24, after the 2026-12-10 freeze, so the gap it names did not exist at the freeze
added: 2026-12-24
filed-pr: 2443
---

**Problem.** The page-state walk does not reach five of the banners the run can show, nor a refused preview or a refused Reset

**Problem.** `test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state`
in `tests/integration/simulation_view/test_simulation_view_page.py` walks the
states the page can show and checks the room each leaves a Workspace's lesson
(`PL-C5TS`, 2026-12-24). Five of the banners that `app/dashboard_frame.py`
writes are not among those states, and neither is a refused preview nor a
refused Reset:

1. `UNDRAWN_FAILURE_NOTICE_TEMPLATE`, `STARTED_OVER_UNDRAWN_FAILURE_NOTICE_TEMPLATE`
   and `CHARTS_WITHHELD_UNDRAWN_FAILURE_NOTICE_TEMPLATE`, which a halt shows
   until the first frame of the stopped run has been drawn. The walk's
   dashboard has drawn 300 s of frames before any state starts, so reaching
   these needs a run whose frame is refused as well as halted.
2. `APPROACHING_LIMIT_NOTICE_TEMPLATE`, the countdown shown while a run is
   still advancing towards the supported run length. The walk's own
   supported-run-length state shortens that length so the run stops exactly at
   it, so the countdown has gone by the time the page is read.
3. `COMPARED_RUN_NOTICE_TEMPLATE`, which puts a run's name in front of another
   banner while two runs show. The walk's two-run state shows no banner, so no
   state combines the two.
4. A refused preview, which `dashboard_frame.notice` takes as `refused_preview`
   and shows while a held dial's preview is refused (`PL-412F`), and a refused
   Reset, which takes the place of the way out in a stopped run's banner. Both
   are arguments to the banner rather than templates, so
   `test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason` does
   not count them.

**Why it matters.** The three undrawn-failure banners carry about 378
characters against 234 for the drawn halt, and the compared-run wrapper makes
any banner longer again, so they are the tallest banners the page can show and
the likeliest to take a lesson's room. A state the walk does not reach is one
that `_LESSON_LOSES_ROOM` treats as showing the lesson whole, so nothing fails
while they go unmeasured.

**Done when.** Each of the states above is in `_PAGE_STATES`, or
`_BANNER_STATES` says why it cannot be reached and names a test that covers it,
and what each leaves the lesson is measured in both Linux test fonts and
recorded. The refused preview and the refused Reset need a way to be counted
too, because they reach the banner as arguments rather than as templates.

**Found by.** The two blind review passes on `PL-C5TS`, 2026-12-24. Both named
the same gap.
