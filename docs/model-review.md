# Model review register

This file is the model review's record. It holds each pre-registered trial
and each review's dated findings, newest first. The procedure that writes it is
`.claude/skills/model-review/SKILL.md`. Write a trial here before its first
item is worked, and never edit a run's findings after they are written: a later
run that revises one says so under its own date.

## Trials

### Trial: effort `xhigh` against `high` on Opus 5.5 cloud sessions

Registered: 2026-10-19, by the project owner (`PL-HYRM`), with the split
changed on 2026-10-24 (`PL-TN18`)
Item type: every closed item whose sessions are all cloud sessions with an
"Effort trial:" line in their session-start digest; Projects threads are not
assigned
Assignment: a hash of the session id, one session in four at `xhigh` until
`PL-TN18` merged on 2026-10-24 and one in two after; the app's effort picker
can only lower the level
Sample size: computed at the first run that has outcomes to compute it from,
as the skill's effort monitoring step 3 says
Outcome: the skill's outcome measures, within their windows
Decision rule: a corrected significant difference is put to the owner with its
effect, interval, counts and confounders; the owner decides
Stop early if: never by a session; the owner ends it, and the review puts the
question at the run on 2027-04-24 in any case
Amended 2026-11-03 (`PL-6LVZ`, `PL-WBW3`): a session moved to another level by
hand, including one working on a generator's cause under the owner's rule of
2026-11-02, is counted and left out of both arms. A Projects thread is in
neither arm whatever its digest line says, because a thread never reads the
effort cap
Amended 2026-11-11 (`PL-7KF5`, project owner): the trial runs on every model a
cloud session is started on, and a change of model does not end it. The hook
already draws an arm whatever the model. The two arms are compared within one
model at a time, with model as a stratum beside the split period, and two
models' sessions are never pooled in one group. When a model first appears in
the ledger, check that it accepts both `high` and `xhigh`; a model that does
not is reported apart
Amended 2026-11-24 (`PL-JT1C`): this analysis plan replaces the rule of
2026-11-03 for moved sessions and the first run's division of 0.05 across six
looks. The project owner agreed to points 1 to 3 and asked that points 4 and 5
follow best practice. Points 7 and 8 answer the owner's question of the same
day about the mix of item kinds, and rest only on items merged before the
trial began. `PL-JT1C` holds the sources.

1. A session moved to another level by hand stays in the arm it drew, because
   the draw is what was randomized (project owner, 2026-11-24, ratified, over
   leaving it out of both arms). The comparison with moved sessions left out is
   a secondary result.
2. The items that share a session form one cluster, because the session is
   what was randomized, and every variance allows for the clustering. The
   Cox model's cluster-robust variance takes a small-sample correction,
   because sessions are few (Wang, Turner and Li 2023).
3. Each monthly run from 2026-11-24 to 2027-04-24 is one look, and the
   significance level is spent by a Lan-DeMets function of O'Brien-Fleming
   type, two-sided, 0.05 in all. A look's information is the failures observed
   so far divided by the failures needed to detect a doubling (point 5). At six
   equal steps of information the boundaries would be |z| 4.80, 3.40, 2.79,
   2.45, 2.23 and 2.08. Each run computes its own boundary from its actual
   information. The looks raise the sample size by a factor of 1.0425, which a
   simulation of 400,000 trials confirmed (significance 0.049, power 0.800).
4. The primary outcome is a fix that did not hold, on implementation items,
   analysed as the time from merge to the first failure. Each item is followed
   until its first failure, 30 days after merge, or the run's date. The report
   plots each arm's cumulative share failed, rising, with 95% confidence bands
   and the number of items still followed. The headline effect is the
   difference between the arms in mean failure-free days over the first 30
   days (the restricted mean survival time). A Cox model stratified by split
   period and model gives the hazard ratio as a secondary result. The 30-day
   failure rate on items whose window has closed is reported too.
5. The smallest difference worth acting on is a hazard ratio of 1.3. It is the
   realistic one, and any real rise is important to the owner. The failures
   needed are 4(z₀.₉₇₅ + z₀.₈)² / (ln HR)², times 1.0425 for the looks and
   times the design effect (Schoenfeld 1981 and 1983). The items needed are that number
   divided by the 30-day failure rate of both arms pooled, which keeps the
   estimate blind to the comparison. Each run also gives the numbers for a
   hazard ratio of 1.5, 2.0 and 3.0.
6. Until a look crosses its boundary, the report gives the counts and the
   outcomes pooled across the arms, and says the data are not yet adequate. A
   look that crosses its boundary reports the effect and its 95% confidence
   interval at once. The run of 2027-04-24 reports the effect and its 95%
   confidence interval in any case, so that the owner sees how large a rise
   the data rule out.
7. The Cox model also adjusts for three facts about each item that triage
   records before a session works it: whether it is a defect, its size (S
   against M or L) and its lane. Before the trial, 18 of 221 defects (8.1%) failed within 30
   days against 3 of 155 other implementation items (1.9%), and 12 of 106 items
   of size M against 9 of 247 of size S. Adjusting for a known predictor of the
   outcome raises power, and adjusting for one that turns out not to predict it
   costs little (Kahan et al. 2014). No other covariate is added while failures
   are few, because too many covariates for the number of failures can raise
   the false-positive rate.
8. Whether `xhigh` helps more on one kind of item is reported only as a
   hypothesis for a later trial, and only once the overall comparison is
   adequate. The one kind named in advance is defects against all other
   implementation items. The stated expectation is the same hazard ratio in
   both, which already gives a larger absolute difference on defects because
   they fail more often. The difference is tested by an interaction term in the
   Cox model, never by a separate result within each kind, and no other kind is
   compared. A test within each subgroup found effects that were not there in
   7% to 66% of simulated trials, and detecting an interaction as large as the
   overall effect needs about four times the sample (Brookes et al. 2001).
   Design items, which include planning items, are already reported apart.

Amended again 2026-11-24 (`PL-1WTY`, project owner, ratified, over margins of
2.0 and 1.25 and over keeping the rule that a cheaper setting must be shown no
less correct): the trial now asks whether `high` is worse than `xhigh` by no
more than a margin set in advance. Points 9 to 12 replace point 5's hazard
ratio of 1.3 as the difference the trial is planned for, and point 3's
doubling as the measure of a look's information. `PL-1WTY` holds the sources.

9. The margin is a hazard ratio of 1.5 for `high` against `xhigh` on the
   primary outcome of point 4. At the 30-day failure rate of 5.9% seen before
   the trial, it lets `high` fail on up to 8.8% of items. `high` is shown
   non-inferior when the upper end of the two-sided 95% confidence interval
   for the hazard ratio lies below 1.5 (FDA 2016, section III.A). At each look,
   the statistic (ln 1.5 − ln of the estimated hazard ratio) divided by its
   standard error is compared with that look's boundary from point 3, which
   spends 0.025 on each side.
10. The failures needed are 4(z₀.₉₇₅ + z₀.₈)² / (ln 1.5 − ln HR)², times
    1.0425 for the looks and times the design effect, where HR is the true
    ratio. If the arms are truly equal, that is 200 failures, and a look's
    information is the failures observed divided by 200. Each run also gives
    the number if the true ratio is 1.3, about 1,600, because 1.3 is the gap
    between the two levels in Anthropic's published benchmark (`PL-JT1C`,
    decision 6).
11. An analysis by drawn arm is not conservative for this question. Sessions
    that ran at a level other than the one drawn make the arms look more
    alike, which favours a false finding of non-inferiority (FDA 2016, sections
    III.D.3 and IV.F). So non-inferiority is concluded only when the analysis
    by drawn arm (point 1) and the analysis by the level actually run both
    show it.
12. The owner's first question still applies. A look at which the log of the
    estimated hazard ratio, divided by its standard error, crosses that look's
    boundary shows that `high` fails more often. It is reported at once, even
    when `high` is also shown non-inferior, because `high` can fail more often
    and still fall within the margin. Both questions are read from the same
    estimate and standard error.

Amended again 2026-11-24 (`PL-RZMZ`, project owner: "Don't use max. It
overthinks" and "Our max level is extra"): safety- and science-classed work
now runs at `xhigh` whatever arm a session drew.

13. Items with a safety or science class are left out of both arms. A
    session that starts one moves to `xhigh`, so for those items the arms do
    not differ, and randomizing safety-critical work is what the model review
    skill forbids. Triage sets an item's classes before a session works it, so
    the exclusion does not depend on the arm. The review reports how many
    items it left out on each arm, as a check that it did not.

Amended again 2026-11-24 (`PL-C38D`, `PL-JYC2`, project owner, ratified, over
keeping the trial to cloud sessions and over stopping it): Projects threads
are assigned from this date by the same hash. In the 31 days to 2026-11-24
threads merged 498 implementation items and cloud sessions 100, so without
threads the trial gathers the failures point 10 needs about six times more
slowly (run of 2026-11-24, below).

14. A thread reads its user settings and not the repository's local settings,
    so its cap is written there. This was measured on 2026-11-24: a cap written
    into a thread's user settings lowered its level on the next request, and
    the same cap in the local settings changed nothing.
15. A cap only lowers a level, so a thread drawn `xhigh` runs at `xhigh` only
    when it was started at `xhigh`. It stays in the arm it drew (point 1 of the
    plan above), and point 11's analysis by the level actually run counts it at
    its start level, which the session record gives.
16. The item type now includes closed items whose sessions are all threads or
    all cloud sessions with an arm. An item worked by both a thread and a cloud
    session is counted and left out, as an item worked on two models is.
17. Origin, thread or cloud session, is a stratum beside model and split
    period, because a thread is a different way of working. Thread items count
    only from this date, so the two strata enter the trial at different times
    (`PL-JT1C`, decision 7).
18. A thread created before this date is in neither arm, whatever its digest
    says, because no cap it was given was ever read.
19. Each session's arm is read once from its events and kept in
    `docs/effort-trial-arms.tsv`, so a later run reads only new sessions and an
    arm survives the harness dropping its session.

Amended 2026-12-26 (`PL-3H3M`): no analysis changes, and no outcome by arm had
been read.

20. A thread's session-start line is not among the events the harness returns,
    so a thread's arm is worked out from its session id by the same rule that
    the hook applied. All 120 printed lines read on 2026-11-24 agree with that
    rule. This says which arm a thread drew. It does not prove that the hook
    ran in it, and the analysis by the level actually run rests on that.
21. `tools/model_review.py` carries out this plan. It prints outcomes only
    pooled across the arms until a look can cross its boundary.

Ended 2026-12-26 at 14:04 UTC, by the project owner: "Stop test actually"
(`PL-8BP3`). The run of that day had shown that the 200 failures the plan needs
were about 45 months away. The owner was offered a commoner measure, picked it,
and ended the trial seconds later. No comparison between the arms had been made
when the owner decided, so the results did not prompt the decision.

22. Sessions created after that time draw no arm, and items merged after it are
    not in the trial. Work outside the safety and science classes runs at
    `high`, as it did before the trial.
23. The items already in the trial are followed for their full 30 days, to
    2027-01-25. The first run after that prints the closing counts by arm. They
    cannot answer the trial's question, and they are published so that the
    trial does not go unreported.

## Runs

### Run of 2026-12-26

Run by a Projects thread for `PL-3H3M`. `tools/model_review.py` printed every
number and table below, with two exceptions. The blind review tables name
their own command, and the costs and counts under § "What nobody asked" were
read from the ledger and the CI history. The script counts what had merged when
it ran, so a rerun with `--as-of 2026-12-26` can include a few later merges of
that day.

**Recommendation: change no model and no effort level this month. Choose a
commoner measure for the effort trial, before anyone compares its arms**
(`PL-8BP3`, the owner's decision).

**What was refreshed.** `docs/ci-runs.tsv` holds 24,033 runs after
`tools/ci_runs.py refresh` added 2,779. The session ledger holds 1,575 rows
after 67 were added. Ten of those were sessions that the search by squash
commit had missed, because 26 of the 154 pull requests merged since 2026-11-24
lost their session link (`PL-RK4Y`). `docs/effort-trial-arms.tsv` is new and
holds 201 sessions, and every session of the trial now has a row but one: a
thread still in its first turn, `session_01GnrHQvXhoe5UJfV94bTfhi`. 2,976 closed
items had merged, 2,961 of them joined to sessions that are all in the ledger.

**The effort trial: not yet adequate.** 182 sessions drew an arm, and 1,004
closed items merged since the trial began. 654 of those were worked in threads
begun before threads joined, 25 by a session that drew no arm, 6 by a session
from before the trial, and 6 by the thread whose arm is not recorded. 3 name no
session.

| Arm | Model | Origin | Split | Sessions | Implementation items | Design items | Left out as safety or science |
| --- | --- | --- | --- | --- | --- | --- | --- |
| high | claude-fable-5-2 | cloud | one in two | 10 | 5 | 3 | 1 |
| high | claude-opus-5 | thread | one in two | 1 | 6 | 0 | 1 |
| high | claude-opus-5-5 | cloud | one in four | 4 | 1 | 1 | 0 |
| high | claude-opus-5-5 | cloud | one in two | 45 | 26 | 14 | 3 |
| high | claude-opus-5-5 | thread | one in two | 26 | 36 | 14 | 10 |
| high | claude-opus-5-6 | thread | one in two | 4 | 5 | 1 | 0 |
| xhigh | claude-fable-5-2 | cloud | one in two | 15 | 8 | 5 | 0 |
| xhigh | claude-opus-5 | thread | one in two | 1 | 0 | 3 | 0 |
| xhigh | claude-opus-5-5 | cloud | one in two | 46 | 56 | 4 | 8 |
| xhigh | claude-opus-5-5 | thread | one in two | 23 | 58 | 13 | 16 |
| xhigh | claude-opus-5-6 | thread | one in two | 7 | 9 | 1 | 2 |

3 of the 31 threads drawn `xhigh` ran at `high`, against 22 of the 61 cloud
sessions in the November run, so threads follow the arm they drew far more
closely. A thread's arm is worked out from its session id, as point 20 of the
plan now says.

| Origin | Arm | Ran at | Sessions |
| --- | --- | --- | --- |
| cloud | high | high | 58 |
| cloud | high | medium | 1 |
| cloud | xhigh | high | 22 |
| cloud | xhigh | xhigh | 39 |
| thread | high | high | 31 |
| thread | xhigh | high | 3 |
| thread | xhigh | xhigh | 28 |

*Outcomes, pooled across the arms.* 210 implementation items, 99 with a closed
30-day window. 8 did not hold, 2 of them among those 99. The estimated share
failed by day 30 is 3.8% (95% CI 1.9% to 7.5%), and the mean failure-free time
over the first 30 days is 28.9 days. 93 of the 210 had a red CI run. The items
fall into 100 clusters of sessions, the largest of 22 items.

| Fix | Merged | Re-entered by | Their effort points | Their sessions' whole cost |
| --- | --- | --- | --- | --- |
| PL-16BG | 2026-11-01 | PL-501T (2026-11-01) | 3 | $80.83 |
| PL-1RB0 | 2026-12-24 | PL-RK4Y (2026-12-24) | 1 | none joined |
| PL-LS34 | 2026-11-29 | PL-KCQX (2026-11-29) | 3 | $138.90 |
| PL-P83G | 2026-11-27 | PL-3NGZ (2026-11-27) | 3 | $515.70 |
| PL-PNSV | 2026-10-25 | PL-TBX9 (2026-10-25), PL-8MRM (2026-10-27) | 4 | $14.23 |
| PL-R1M6 | 2026-11-28 | PL-MP1X (2026-11-28) | 1 | $515.70 |
| PL-VT87 | 2026-11-27 | PL-W312 (2026-11-27) | 1 | $515.70 |
| PL-YSFX | 2026-11-28 | PL-XV64 (2026-11-28) | 1 | $54.47 |

*Six of those 8 were found before the merge.* The item's own pull request
filed them, so review caught them and they did not reach `main` unseen.
Without them the share failed is 1.0% (95% CI 0.2% to 3.8%). `PL-8BP3` holds
what that means for the trial.

*The sample size.* Of the 488 implementation items merged 2026-10-11 to
2026-10-25, 27 did not hold (5.5%), 11 of them only by filings in their own
pull request. Their design effect for sessions was 0.94, so 1.00 is used.

| So that | Failures | Items per arm at the rate it was planned from | Items per arm at the rate in the trial |
| --- | --- | --- | --- |
| A hazard ratio of 1.5 is ruled out, if truly 1.0 | 200 | 1,800 | 2,613 |
| A hazard ratio of 1.5 is ruled out, if truly 1.3 | 1599 | 14,444 | 20,978 |
| A hazard ratio of 1.3 is detected | 476 | 4,297 | 6,241 |
| A hazard ratio of 1.5 is detected | 200 | 1,800 | 2,613 |
| A hazard ratio of 2.0 is detected | 69 | 616 | 895 |
| A hazard ratio of 3.0 is detected | 28 | 246 | 356 |

111 implementation items joined the trial in the last 30 days. At that rate,
and with 3.8% of them failing, the 200 failures the plan needs are about 45
months away. The run of 2027-04-24 would have about 25. The project has slowed:
it merged 142 implementation items from 2026-11-24 to 2026-12-26, against 621
in the 31 days before.

| Look | Failures | Share of those needed | Boundary for \|z\| |
| --- | --- | --- | --- |
| 2026-11-24 | 2 | 1.0% | 19.55 |
| 2026-12-26 | 8 | 4.0% | 9.78 |

With 8 failures the test that `high` fails more often cannot exceed 3.64, and
the test that `high` is within the margin cannot exceed 2.69. Neither can cross
9.78, so no comparison between the arms was made.

**Outside the trial, the two levels cannot be told apart.** These are
implementation items merged since 2026-10-11, by the level the session was
started at. Within week, origin, lane and size, the odds that a fix did not
hold at `high` against `xhigh` or `max` on Opus 5.5 were 0.62 (95% CI 0.12 to
3.34), and the odds of a red CI run were 1.12 (0.47 to 2.69). Both intervals
include a large difference either way, so they neither show nor rule out one.

| Model | Level | Items with a closed window | Did not hold | With a red run |
| --- | --- | --- | --- | --- |
| claude-fable-5-1 | high | 12 | 0 | 3 of 12 |
| claude-fable-5-1 | xhigh or max | 1 | 0 | 0 of 1 |
| claude-fable-5-2 | high | 11 | 0 | 4 of 11 |
| claude-fable-5-2 | xhigh or max | 0 | 0 | 0 of 0 |
| claude-opus-5-5 | high | 731 | 26 | 192 of 731 |
| claude-opus-5-5 | xhigh or max | 140 | 9 | 32 of 140 |
| claude-opus-5-6 | high | 0 | 0 | 2 of 6 |
| claude-opus-5-6 | xhigh or max | 0 | 0 | 0 of 0 |

**What predicts trouble.** The screen made 47 comparisons, and 18 survived
Benjamini-Hochberg at q = 0.10. None is a reason to change a default.

| Feature | Outcome | With it | Compared | Odds ratio (95% CI) | p |
| --- | --- | --- | --- | --- | --- |
| more lines added than the median | had a red run | 259 | 642 | 3.89 (2.62 to 5.77) | 1.5e-11 |
| more files changed than the median | had a red run | 227 | 642 | 3.17 (2.14 to 4.69) | 9.7e-09 |
| priority P1 | did not hold | 145 | 1002 | 5.30 (2.54 to 11.03) | 8.3e-06 |
| its pull request closed several items | had a red run | 260 | 642 | 2.27 (1.54 to 3.33) | 3e-05 |
| lane crossing | had a red run | 136 | 642 | 2.34 (1.54 to 3.57) | 7.3e-05 |
| size M or L | had a red run | 253 | 642 | 2.14 (1.45 to 3.15) | 0.00013 |
| size M or L | did not hold | 265 | 1002 | 3.54 (1.81 to 6.95) | 0.00023 |
| class defect | did not hold | 552 | 1002 | 5.56 (2.14 to 14.40) | 0.00042 |
| lane unplaced | had a red run | 55 | 642 | 0.12 (0.03 to 0.43) | 0.0011 |
| no priority | had a red run | 79 | 642 | 0.34 (0.17 to 0.68) | 0.0025 |
| started at xhigh | did not hold | 139 | 899 | 3.30 (1.43 to 7.59) | 0.005 |
| class refactor | had a red run | 30 | 642 | 3.27 (1.43 to 7.48) | 0.005 |
| a longer brief than the median | had a red run | 410 | 642 | 1.79 (1.16 to 2.75) | 0.0082 |
| started at high | did not hold | 755 | 899 | 0.34 (0.15 to 0.77) | 0.0099 |
| class test | had a red run | 54 | 642 | 2.16 (1.18 to 3.93) | 0.012 |
| class ux | had a red run | 70 | 642 | 1.96 (1.11 to 3.46) | 0.02 |
| priority P2 | had a red run | 282 | 642 | 1.51 (1.04 to 2.19) | 0.029 |
| class docs | did not hold | 247 | 1002 | 0.21 (0.05 to 0.88) | 0.032 |

1. *Bigger changes have more red CI runs, and items of size M or L and P1 items
   fail more often.* Size and class are recorded before the work starts, and
   the trial's plan already adjusts for them.
2. *Items started at `xhigh` failed more often than those at `high`.* The
   owner's rules send the work of a generator, and safety work, to `xhigh`, so
   the harder work is there. That confounding by indication is the likelier
   reason, and these data cannot separate it from the level itself.
3. *Defects failed more often than other items.* `reenters:` and
   `recurrences:` are mostly filed against fixes, so part of this is how the
   measure is defined.

**All implementation items followed for 30 days**, by lane and size:

| Lane | Size | Items | Did not hold | Per 100 lines added | With a red run | Red runs per 100 lines added | Median churn per line added |
| --- | --- | --- | --- | --- | --- | --- | --- |
| crossing |  | 1 | 0 (0.0%) | 0.000 | 0.0% | 0.000 | 6.18 |
| crossing | L | 12 | 1 (8.3%) | 0.002 | 66.7% | 0.098 | 21.05 |
| crossing | M | 55 | 3 (5.5%) | 0.003 | 41.8% | 0.042 | 22.08 |
| crossing | S | 71 | 1 (1.4%) | 0.002 | 39.4% | 0.092 | 33.93 |
| product |  | 22 | 0 (0.0%) | 0.000 | 40.9% | 0.062 | 10.90 |
| product | L | 6 | 0 (0.0%) | 0.000 | 16.7% | 0.124 | 10.65 |
| product | M | 80 | 3 (3.8%) | 0.004 | 36.2% | 0.065 | 39.95 |
| product | S | 300 | 6 (2.0%) | 0.006 | 29.3% | 0.091 | 50.17 |
| unplaced |  | 48 | 0 (0.0%) | 0.000 | 2.1% | 0.009 | 207.53 |
| workflow |  | 5 | 0 (0.0%) | 0.000 | 40.0% | 0.108 | 2.20 |
| workflow | L | 2 | 0 (0.0%) | 0.000 | 50.0% | 0.067 | 15.18 |
| workflow | M | 110 | 13 (11.8%) | 0.026 | 19.1% | 0.059 | 12.67 |
| workflow | S | 290 | 10 (3.4%) | 0.014 | 22.4% | 0.078 | 15.07 |

**The blind review pass check: the second pass stays.** `uv run python
tools/blind_review_report.py --since 2317` counted 153 pull requests. 92 owed
one or more passes, and every one of them was counted in full.

| Pass | Pull requests | Findings | Fixed or filed | New | New, blocking or should-fix | Rejected | Pull requests with a new finding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 92 | 196 | 184 | 184 | 97 | 12 | 80 |
| 2 | 77 | 164 | 158 | 70 | 37 | 6 | 45 |
| 3 | 1 | 3 | 3 | 3 | 2 | 0 | 1 |
| 4 | 1 | 5 | 4 | 4 | 3 | 1 | 1 |
| 5 | 1 | 4 | 4 | 4 | 1 | 0 | 1 |
| 6 | 1 | 2 | 2 | 2 | 2 | 0 | 1 |
| 7 | 1 | 3 | 3 | 3 | 2 | 0 | 1 |

On the 77 that owed two passes, pass 2 found 37 new findings marked blocking or
should-fix, against a bar of 3. The counts are the authoring session's own
judgment of each finding.

Over all 700 pull requests merged after `#1767`, 336 owed one or more. `#1765`
could not be counted in full, because it owed one pass and has no record.

| Pass | Pull requests | Findings | Fixed or filed | New | New, blocking or should-fix | Rejected | Pull requests with a new finding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 291 | 631 | 608 | 608 | 341 | 23 | 264 |
| 2 | 229 | 501 | 487 | 221 | 111 | 14 | 149 |
| 3 | 4 | 10 | 10 | 10 | 4 | 0 | 4 |
| 4 | 2 | 6 | 5 | 5 | 3 | 1 | 2 |
| 5 | 1 | 4 | 4 | 4 | 1 | 0 | 1 |
| 6 | 1 | 2 | 2 | 2 | 2 | 0 | 1 |
| 7 | 1 | 3 | 3 | 3 | 2 | 0 | 1 |

44 older records total every pass together: 135 findings, 123 fixed, 11 filed
and 2 rejected. Those parts add to one more than the total, as the records
themselves do.

Of the 956 items merged after `#1767`, 15 have been re-entered by an item that
their own pull request did not file. 33 filings named one of the 956 as a fix
that did not hold, and 15 of the 33 were left out because the same pull request
filed them. The rows were not split by the passes owed.

**Design items.** 315 of 718 have a closed 90-day window. 56 of the 718 have been
re-entered or have recurred so far. The script listed three whose decision may
have been reopened since the last run. Read one by one, one was: `PL-0VBB`
found the case that `PL-P3GZ` had named as its own reason to reopen, that a
table no check holds would be found. `PL-LS34` extended `PL-5B1N`, and
`PL-K3T5` was built so as not to reopen `PL-X4MD`.

**What nobody asked.**

- The 63 sessions created since 2026-11-24 cost $3,806 by the harness's own
  figures, a median of $33 for a thread on Opus 5.5 (49 of them) and $21 on
  Opus 5.6 (12). The two threads on Opus 5 cost $505 between them. The models
  did different work, so this does not compare them.
- 368 of the 484 failed CI runs since 2026-11-24 failed only because a pull
  request was being held on purpose. The November run counted that hold as a
  failure of the work, and this script does not.
- The share of pull requests with a red run was 42% in ISO week 50 (15 of 36)
  and 52% in week 52 (15 of 29), against 24% in week 48 (28 of 118). These are
  few pull requests, so watch it at the next run.

**Compared with the earlier runs.** `--as-of` repeats a run on today's records.

| Run | Measure | Published | This script | Reason |
| --- | --- | --- | --- | --- |
| 2026-11-24 | Cloud sessions with an arm | 120 | 120 | Same |
| 2026-11-24 | Failures needed for hazard ratios of 1.3, 1.5, 2.0 and 3.0 | 476, 200, 69, 28 | 476, 200, 69, 28 | Same |
| 2026-11-24 | Implementation items in the trial | 100 | 97 | Items with a safety or science class are left out since point 13 of the plan, and two threads had joined by the end of that day |
| 2026-11-24 | Share failed by day 30 | 2.0% | 2.1% | The same 2 failures among 97 items |
| 2026-11-24 | Trial items with a red run | 46 of 100 | 42 of 97 | The deliberate hold was counted as a failure |
| 2026-11-24 | Items the trial was planned from | 29 of 489 failed | 27 of 488 | Not traced, because that script was not kept. Dating by the item's `closed:` date instead of its merge gives 29 of 487 |
| 2026-11-24 | Items re-entered after blind review | 30 items by 37 filings, 26 filings kept | 13 items by 16 filings | 11 filings are dated before the merge of the fix they name, and only 1 of those was in the same pull request |
| 2026-10-25 | Implementation items with a closed window | 881 | 775 | That run counted from the `closed:` date, and to 2026-09-26. Counting so gives 881 |

One statement in the November run was wrong. It says "No session was moved by
hand", and `session_01GnrHQughXJLbDYzsjg97ju` drew `high` and was moved to
`xhigh` on 2026-11-11. It stays in the arm it drew, so no count changes.

**Still provisional.** 138 implementation items whose 30-day window is open, 111
of them in the trial, and 403 design items.

### Run of 2026-11-24

Run by a Projects thread for `PL-JT1C`, the first run at which items in the
randomized effort trial have closed 30-day windows. The analysis scripts were
scratch work, kept out of the tree; each step below names the record it read.

**What was refreshed.** `docs/ci-runs.tsv` holds 21,254 runs after
`tools/ci_runs.py refresh` added 2,605. The refresh first refused 2026-11-22,
which held 1,076 runs, more than GitHub lists for one query, so the tool now
reads such a day in halves. The session ledger holds 1,508 rows after 264
were added and 1 updated, from two pages of `list_sessions` and `get_session`
for the 270 sessions named in `Claude-Session:` trailers that had no row.

**Who is in the trial.** The ledger holds 290 sessions created since
2026-10-24 04:00 UTC. 151 are Projects threads, which are in neither arm. Of
the 139 cloud sessions, 14 started before `PL-8MZ9` moved the draw into the
session-start hook at 21:06 UTC that day, so they print no arm, and 5 later
ones printed no "Effort trial:" line in the events read. 120 drew an arm. Every
arm agreed with the hash of the session id under the rule in force when the
session started. No session was moved by hand, and no session printed a
different arm later.

| Arm | Model | Split period | Sessions | Implementation items | Design items |
| --- | --- | --- | --- | --- | --- |
| `high` | Opus 5.5 | one in four at `xhigh` | 4 | 1 | 1 |
| `high` | Opus 5.5 | one in two at `xhigh` | 45 | 28 | 15 |
| `high` | Fable 5.2 | one in two at `xhigh` | 10 | 5 | 4 |
| `xhigh` | Opus 5.5 | one in two at `xhigh` | 46 | 58 | 10 |
| `xhigh` | Fable 5.2 | one in two at `xhigh` | 15 | 8 | 5 |

Fable 5.2 accepts both levels: the ledger records Fable 5.2 sessions at
`high` and at `xhigh`. Of the items merged since the trial began, 135 were
worked only by sessions with an arm, and none by sessions in both arms or on
two models. 638 were worked only in threads, 25 by a session with no arm, 6
by a session from before the trial, and 16 name no session.

**The level each session ran at.** 22 of the 61 sessions drawn `xhigh` ran at
`high`, because a level picked when a session is opened wins over the level
the hook writes. 1 of the 59 drawn `high` ran at `medium`. This makes the arms
more alike, so the comparison by drawn arm understates any difference
(`PL-VGVV`).

**Outcomes, pooled across the arms.** Of 100 implementation items, 32 have a
closed 30-day window, and 1 of them failed within it. Over all the follow-up, 2
items failed, both on the day they merged. The estimated share failed by 30
days is 2.0% (95% CI 0.5% to 7.8%), and the mean failure-free time over the
first 30 days is 29.4 days. 46 of the 100 had a red CI run while their pull
request was open, not counting the two hold steps. The items fall into 58
clusters of sessions, with a mean of 1.7 items and a largest of 9.

**Sample size: not yet adequate, and out of reach on cloud sessions alone.**
The smallest difference worth acting on is a hazard ratio of 1.3, as the
trial's record now says. Detecting it with 80% power, across six looks, needs
476 failures. The 30-day failure rate decides how many items that is. Before
the trial, 29 of 489 implementation items merged 2026-10-11 to 2026-10-25
failed within 30 days (5.9%), and their design effect for sessions was 0.95,
so 1.0 is used. The trial's own pooled estimate, 2.0%, rests on 2 failures.

| Hazard ratio | Failures needed | Items per arm at 5.9% | Items per arm at 2.0% | Months for the `high` arm on Opus 5.5, at 5.9% |
| --- | --- | --- | --- | --- |
| 1.3 | 476 | 4,010 | 11,888 | 143 |
| 1.5 | 200 | 1,679 | 4,978 | 60 |
| 2.0 | 69 | 575 | 1,704 | 20 |
| 3.0 | 28 | 229 | 678 | 8 |

The `high` arm on Opus 5.5 gains about 28 implementation items in 30 days and
the `xhigh` arm about 56. By 2027-04-24 that is about 170 and 341 items, so
about 30 failures at 5.9%, or 10 at 2.0%. A 95% confidence interval for the
hazard ratio would then span a factor of about 2.1, or 3.7, either way from
the estimate. Threads merged 498 implementation items in the same 31 days,
about five times the cloud sessions' 100. With threads in the trial, a doubling
would need about 2 to 6 months and a hazard ratio of 1.3 about 14 to 42.

**This look.** The trial has 2 of the 69 failures that its looks are
measured against, so its boundary is far above any value 2 failures could
give, and no comparison between the arms was made.

**The blind review pass check.** `uv run python tools/blind_review_report.py`
counted 547 pull requests merged after `#1767`. 244 owed one or more passes.
Pass 1 recorded 435 findings on 199 pull requests, 244 of them new and
marked blocking or should-fix. Pass 2 recorded 337 findings on 152, 74 of them
new and marked so. On the 150 pull requests that owed two passes, pass 2 found
72 new blocking or should-fix findings. That is above the bar of 3, so the
second pass stays. The report could not count `#1765` in full: it owed one
pass and has no `Blind-review:` record. No earlier run counted any pull
request, so no `--since` run was made. 30 items merged after `#1767` have a
later re-entry or recurrence. Of those 37 filings, 11 were filed on the
reviewed branch and are left out, which leaves 26. This run did not split them
by whether their pull request owed a pass.

**What nobody asked.**

- The trial's arms are read again from the harness's session events at each
  run. That took four background readers about 25 minutes each, and 8
  sessions needed a second try (`PL-JYC2`).
- `xhigh` sessions on Opus 5.5 merged 58 implementation items and `high`
  sessions 29, from 46 and 49 sessions. One cluster of sessions holds 9 items,
  so this count is not a result. It is reported because the item counts
  decide how fast each arm accrues.

**Still provisional.** Every trial item: 68 implementation items whose
30-day window is open, and all 35 design items, whose 90-day windows close
from 2027-01-22.

### Run of 2026-10-25, the first

Run by the "Complete workflow and CI items" thread for `PL-63CB`. The
analysis scripts were scratch work, kept out of the tree; each step below
names the record it read.

**What was refreshed.** `docs/ci-runs.tsv` holds 12,716 runs, from
2026-08-22, after `tools/ci_runs.py refresh` added 1,058. The session ledger
holds 1,244 rows after 56 were added and 3 updated: one page of
`list_sessions`, then `get_session` for the 18 thread sessions named in
`Claude-Session:` trailers that had no row.

**The join.** The store holds 2,113 closed items with `status: done` and a
`pr:`. 2,027 of them have a squash commit on `main` ending "(#N)", and 1,998
of those name at least one session that the ledger holds. 881 have a closed
30-day window. No design item has a closed 90-day window yet, so all 476
design verdicts are provisional. A run's red CI runs were joined through the
pull request's head branch and the time it was open, not only through the
run's `pull_requests` column. GitHub had already emptied that column for
almost every run whose branch was deleted, and only 1 item joined through it.

**Effort monitoring: not yet adequate.** No item worked only at `high` on
Opus 5.5 has a closed window, because `high` became the default on
2026-10-19 and the first window closes on 2026-11-18. 87 items worked at
`xhigh` or `max` on Opus 5.5 do. To detect a rise of 5 percentage points in
the rate at which a fix did not hold (from 4.1%), with a significance level of
0.05 divided across 6 monthly looks and 80% power, each group needs 595
items. The randomized trial has no outcome yet: the ledger holds 26 sessions
created after its start on 2026-10-24 at 04:00 UTC, none with a closed
window, so no arm lines were read.

Red CI runs need no window, since they are complete when the pull request
merges. Crude, items worked only at `high` on Opus 5.5 had a red run more often
(201 of 567, against 145 of 442 at `xhigh` or `max`). Stratified by the week
the item closed, its lane and its effort size, the Mantel-Haenszel odds ratio
is 1.16 (95% CI 0.77 to 1.75, p = 0.55). The crude difference is the time
trend described below, not the effort level.

**Findings.** Each is an association to trial, not a conclusion. The screen
made 73 comparisons, and 25 survived Benjamini-Hochberg at q = 0.10. Most are
the two confounders below, so only these are worth a decision.

1. **The rework measure does not discriminate. Change the measure.** 608 of
   881 items (69%) have a later `defect` or `refactor` item citing them inside
   their window, because briefs here cite ids freely. A measure that marks
   most items as failures cannot rank settings. The rate at which a fix did not
   hold, read from `recurrences:` and `reenters:`, is 36 of 881 (4.1%) and is
   the triage's own judgment, so this run uses it as the primary outcome. Filed
   to tighten the skill's definition.
2. **A fix did not hold more often on Opus 5.5 than on Opus 5: trial this.**
   16 of 87 against 20 of 794, odds ratio 8.7 (95% CI 4.4 to 17.4). The two
   models worked in different months, and `reenters:` was first written on
   2026-10-11, so a recent item was more likely to be judged at all. Workflow
   items (30 of 487 against 6 of 394) and `M` items (15 of 184 against 21 of
   697) show the same pattern. No change of default rests on this. It is the
   question the effort trial's later runs can answer, since both its arms are
   Opus 5.5.
3. **Red CI runs per pull request rose through the project, whatever the
   setting.** The share of closed items with a red run was 18% in ISO week 36,
   17% in week 38, 30% in week 39, 37% in week 41 and 49% in week 43. Part of
   week 43 is `#1773`, which broke the second test job on every apparatus pull
   request until `#1774` fixed it. That change is the confounder behind every
   red-run association with a model, an effort level or an origin. Filed to
   find what drives the rise.

   **Answered 2026-10-25 by `PL-2D1S`: the rise is two checks that fail by
   design.** Both landed in week 39 as steps of the required `pr-title` job.
   One fails a pull request until its closed items record its number, and the
   other, retired a day later, until its body was written into the tree.
   Together they made 195 of the 335 red runs on these pull requests since
   2026-09-21. Without them, the share with a red run was 12%, 11%, 22%, 10%
   and 22% in weeks 39 to 43, against 18%, 23% and 17% in weeks 36 to 38.
   `PL-SW87` keeps them out of this measure, and `PL-86DN` asks whether to
   remove the one still running.

**What nobody asked.**

- Projects threads did a third of the work. 716 of 2,113 closed items had a
  thread session: 533 at `high` on Opus 5.5, 115 at `max` on Opus 5.5 and 67
  on Fable 5.1. At least one thread in this project ran without the
  repository's hooks (`PL-CR81`), and such a thread has no session-start
  digest and no trial arm. While that holds, the trial's sample comes only
  from the other sessions.
- No `Blind-review:` trailer is on `main` yet. The trailer began with `#1767`,
  so the review-findings measure has no data until a simulator pull request
  carrying one merges.

**Still provisional.** All 476 design verdicts, and 1,232 implementation
verdicts whose 30-day window is still open.
