---
name: model-review
description: Run the model review, which scores closed items by how their work held up and recommends model and effort settings. Use it when the owner starts one, monthly, after a generator or cluster appears, or when asked outside a review to analyse what the blind review passes caught, which tools/blind_review_report.py counts.
---

# model-review

The model review answers one question for the owner: which model and effort
setting does each kind of item need? It answers it from measured outcomes,
not from impressions. The owner set four goals on 2026-10-17, in this order:
reliability first and savings second; no burden on item or project sessions;
a review that brings findings to the owner unasked; and predictors of failure
that the review discovers rather than ones somebody named in advance
(`PL-63CB`).

So this skill loads only when a review starts, and costs every other session
nothing. A working session records nothing about itself. Everything the review
reads comes from records that already exist: the item store, git, the session
ledger, the CI run history and the harness's own session records.

## When to run it

Run it monthly, and after any generator or cluster appears. At each run,
check every generator recorded since the last run (project owner, 2026-10-19,
ratified, over a weekly or a quarterly cadence). A 30-day outcome window means
a shorter cadence would mostly re-score the same items. The first run also
backfills the ledger and takes the first full CI snapshot.

## What the review may conclude, and the bar for each

These rules were set by the project owner on 2026-10-17 (ratified, over
resident prose, over a tool that computes the analysis, and over a
self-assessment by each session).

- **A downgrade needs a pre-registered trial.** Moving an item type to a
  cheaper model or a lower effort needs a trial registered before it starts,
  in the form § "Pre-register a trial" gives below. The trial must show that
  the cheaper setting is not worse by more than a margin the owner set before
  it began, and the margin for safety-critical work is zero (`PL-1WTY`). The
  result applies to that item type only.
- **An upgrade needs one traced cluster.** A generator or cluster whose
  members were worked on a cheaper setting is enough to trial the stronger
  one.
- **Zero failures is not proof of safety.** With no failures in n trials, the
  95% upper bound on the failure rate is about 3/n (Hanley JA, Lippman-Hand A.
  If nothing goes wrong, is everything all right? JAMA 1983;249(13):1743-1745).

  | Clean items in a row (n) | Upper 95% bound on the failure rate, 1 - 0.05^(1/n) |
  | --- | --- |
  | 3 | 63% |
  | 10 | 26% |
  | 30 | 9.5% |
  | 60 | 4.9% |
  | 100 | 3.0% |

- **Confounding by indication.** `Item.model_guidance` sends safety, science
  and open-decision items to the strongest model by rule. So the hardest items
  are worked on the strongest model, and a naive comparison is biased against
  it. Compare within an item's attributes, and take the clean answer from a
  prospective assignment within one type where both settings are plausible.
  Never randomize safety-critical work (Psaty BM et al. J Am Geriatr Soc
  1999;47(6):749-754).
- **An association is a hypothesis.** Every association the screen finds is
  reported as something to trial prospectively, never as a conclusion.
- **Compare settings on the outcomes below, never on a count of citations.**
  On 2026-10-25, 415 of 605 closed implementation items (68.6%) had a later
  `defect` or `refactor` item naming their id, because briefs here cite ids as
  context and as examples (`PL-J7YG`).

## Refresh the records first

1. **The CI run history.** Run `python3 tools/ci_runs.py refresh`. GitHub
   deletes a workflow run 90 days after it ran, so `docs/ci-runs.tsv` keeps
   one row per run: run id, workflow, run number, attempt, event, branch, head
   commit, linked pull requests, status, conclusion, the two times, and the
   steps a failed run failed, read from its jobs (`PL-SW87`). The
   tool asks for every day from the day before the newest row, keeps every row
   GitHub no longer returns, and keeps a pull request link that GitHub has
   dropped because the branch was deleted. It reads a day that reaches
   GitHub's 1,000-run listing cap in halves, down to one second, and refuses a
   second still at the cap rather than read it short (`PL-JT1C`). Commit the
   file.
   Runs before 2026-08-22 were already deleted when the first snapshot was
   taken on 2026-10-19.
2. **The session ledger.** `docs/session-ledger.tsv` has one row per session
   in this repository (`docs/maintainer.md` § "The session ledger records
   what model and effort worked each item" has what each column means).
   Refresh it in three steps, so that no model retypes a value:
   1. Page through `list_sessions` (`mine: true`, `limit: 100`) from the
      `claude-code-remote` MCP server. A page is too large to show inline, so
      the harness saves it to a file. Parse that file with a script. Keep a
      session when any of its sources is this repository, not only its first.
   2. Fetch every Projects thread with `get_session`. `list_sessions` leaves
      threads out, because they carry the `hearth-thread` tag, and a session
      cannot pass the `tags` filter. Run `uv run python tools/model_review.py
      --missing-sessions`, which prints each session that a merged pull
      request names and the ledger lacks. It reads the pull request's own
      commits where the squash commit names no session. Run it again after the
      rows are added, until it says that the ledger has every session.
   3. Rewrite the file, sorted by creation time. Keep every row whose session
      the harness no longer returns, because the ledger exists so that this
      record outlives the harness's.
3. **The effort trial's arms.** `docs/effort-trial-arms.tsv` keeps each trial
   session's arm once it has been read (`PL-JYC2`). Run `python3
   tools/effort_trial.py pending` after the ledger, which prints the sessions
   that still need reading. The script appends each row; never type an arm by
   hand. A row once written is never changed.
   - **A cloud session.** Save its `list_events` pages with `kinds: ["system",
     "user"]`, oldest first, then run `python3 tools/effort_trial.py record
     SESSION FILE...`. Where it finds no line, check that every page was saved
     before recording the session with `--none`.
   - **A Projects thread.** Its session-start line is not among its events.
     Save a page with `kinds: ["result"]` and `limit: 100`, going back a page
     until one holds a `result` event, and run `record --derive`. It works
     the arm out from the hook's session id. A thread that is still in its first
     turn has no `result` event yet, so leave it for the next review.

## Run the script

`uv run python tools/model_review.py > <file>` prints every count and
statistic of the review in about half a minute. Copy its numbers into the
run's entry, and never retype or recompute one by hand. Its docstring defines
the population, the join, the windows and the failure, and
`tools/trial_stats.py` holds the statistics. Each list it prints of a gap, such
as closed items with no session, goes into the entry.

- Run it once more with `--as-of <date of the last run>` and compare the
  result with what that run published. Report both numbers and the reason
  wherever they differ.
- `--rows <file>` writes one row per closed item, for the screen below.
- A correction to a number is a change to the script with a test, not an
  edit of the entry.

It reports these outcomes. The window is 30 days for an implementation item
and 90 days for a design item, whose classes include `planning` or whose brief
records a decision the owner took.

- **A fix that did not hold** is the primary outcome: a later item whose
  `reenters:` names the item, or a `recurrences:` entry of its own. That is
  triage's judgment. `reenters:` was first written on 2026-10-11, so the
  script compares only items merged from then on.
- **Red CI runs** while the item's pull request was open, less the runs that
  failed only steps in `HOLD_STEPS`, which fail by design until a later hand
  step. Look through the names of the steps that failed since the last run,
  and add a new hold to that list in the script.
- **Churn** on the files the pull request changed: the lines that later
  commits changed within the window, divided by the lines it added (relative
  churn: Nagappan N, Ball T. Use of relative code churn measures to predict
  system defect density. ICSE 2005).
- **A decision reopened**, for a design item. The script matches words, so
  read each item it lists and report only those whose decision was in fact
  reopened. A design verdict is provisional until its 90 days are over, and
  the report says which ones are.

## Look for what the script does not name

The predictors of failure are found by the screen, not named in advance. The
script screens every feature the records hold, and controls the false
discovery rate with the Benjamini-Hochberg procedure at q = 0.10 (Benjamini Y,
Hochberg Y. J R Stat Soc B 1995;57(1):289-300). The rest is judgment:

1. Read the briefs of the fixes that did not hold, which the script lists for
   the trial, and the rows from `--rows`. Look for a feature it does not test,
   such as the words of a brief or a kind of file. Where one looks promising,
   add it to `features_of` in the script, so that it is counted among the
   comparisons and the next review tests it as well.
2. Report every association that survives as a hypothesis for a
   pre-registered trial.
3. Report what nobody asked: a model over-used on trivial work, a kind of
   session with high cost and little output, or a feature whose apparatus cost
   outran what it paid the product.

## Effort monitoring

From 2026-10-19 every session opens at `high`, as the owner's own judgment
(`docs/maintainer.md` § "Match effort to the standard the work is held to",
`PL-6XZG`). The owner asked to be told when there is statistically
significant evidence that working at `high` caused real-world issues, such as
a poor design choice that needed rework or behavior nobody intended. Each
monthly run does this:

1. **Unit and groups.** The unit is a closed item, joined to its sessions
   through the ledger. Items worked only at `high` form one group, and items
   worked only at `xhigh` or `max` form the other, within one model at a
   time. Two models' items never share a group (project owner, 2026-11-11,
   `PL-7KF5`). The script makes this comparison for the items outside the
   randomized trial, within week, origin, lane and size.
2. **Adequate data first.** Until a look can cross its boundary, report the
   counts and "not yet adequate", not a result. The script computes the
   failures needed, the look's boundary and whether any split of the failures
   between the arms could cross it. It prints no outcome by arm, and you do
   not look for one. When it says that a comparison is due, build the model in
   the trial's plan before reading the arms.
3. **Say what it cannot show.** From 2026-09-22 to 2026-10-19 the ledger holds
   Opus 5.5 sessions at `high` (189), `max` (242) and `xhigh` (59). But 174 of
   the 189 at `high` are Projects threads, a different way of working, and
   only 71 of the 242 at `max` are. So compare within origin as well. The
   groups also differ in date, project phase (product focus began 2026-09-25)
   and the apparatus around them. A significant difference is therefore an
   association that points at a cause, not proof of one, and the report says
   so.
4. **The randomized trial, from 2026-10-24 04:00 UTC.** Each new session is
   assigned `xhigh` or `high` by a hash of its id (`docs/maintainer.md`,
   `PL-HYRM`). The trial's record in `docs/model-review.md` is its analysis
   plan: who is in it, the strata, the margin and the boundaries. The script
   carries out the plan, and reports the sessions by the level they ran at
   as well as by the arm they drew. When a model first appears in the
   ledger, check that it accepts both levels, and report a model that does
   not apart.
5. **When to stop.** Once the trial has the failures its plan needs, put
   ending it to the owner with the result. Put it to them at the run on
   2027-04-24 in any case, six months in, with the counts and what more data
   would buy. The trial ends only on the owner's word. This is a placeholder
   rule, set by `PL-HYRM` on 2026-10-19, for the owner to change.
6. **Report.** When a corrected test crosses its boundary, put it to the
   owner: the effect with its 95% confidence interval, the counts, the
   confounders, and a recommendation. For the randomized trial there are two
   such tests, whether `high` is within the margin and whether it fails more
   often, and the trial's record says how each is read.

## Check that each blind review pass still finds faults

Close-out step 9 runs one blind generalist review pass on every simulator pull
request, and a second on one that changes the model's code, its parameter
files or a specification document (`PL-TDV9`). Each pass costs about a quarter of a
median simulator item, so each run of the review checks that each pass still
finds faults the session accepts (`PL-0BRY`):

1. Run `uv run python tools/blind_review_report.py --since <n>`, where `<n>` is
   the newest pull request the last run's report counted. Then run it again
   with no `--since`, for the total since `#1767`.
2. Write both outputs into the run's entry in `docs/model-review.md`, with
   the pull requests the report could not count in full.
3. Compare the total with the bar below, and say the result in one line.
4. Report the script's table "Re-entries after blind review", which counts
   the reviewed work that came back as an item. It leaves out a re-entry
   whose item file the reviewed pull request itself added, because a pass or
   the authoring session found that fault before the merge (`PL-PW83`). What
   is left is the measure that the authoring session's own judgment cannot
   bias. `--by-passes` splits it by the passes owed, and takes some minutes.
   Recording `repeat` does not make it possible to estimate how many faults
   both passes missed: capture-recapture estimates were not accurate enough
   with fewer than four inspectors, and could underestimate badly (Briand LC,
   El Emam K, Freimut BG, Laitenberger O. IEEE Trans Softw Eng
   2000;26(6):518-540, doi:10.1109/32.852741).

**The bar for raising the second pass with the owner** is a placeholder set
when `PL-0BRY` was filed, for the owner to change. It decides only when the
review brings the question to the owner, who still decides it. Once 20 pull
requests that owed two passes carry records split by pass, count pass 2's new
findings marked `blocking` or `should-fix`; the report prints that count on its
own line. `PL-TBQS` kept the second pass because, over 20 replayed pull
requests, runs 2 and 3 named 3 later-filed defects that run 1 missed. So fewer
than 3 across those 20 means pass 2 is finding less than the replay that
justified it, and the review brings the owner the case for retiring it. Three
or more keeps it, and the review says so in one line.

The counts of fixed, filed and rejected are the authoring session's judgment
of each finding, not a blind check's. `PL-TCBJ`'s blind checker agreed with 59
of a panel's 62 findings, which suggests that judgment is usually right. Say
whose judgment it is when reporting the counts.

## Pre-register a trial

Write the trial into `docs/model-review.md` under "Trials", before its first
item is worked, in this form. A trial with any field blank has not started.

```text
### Trial: <item type> on <setting> instead of <setting>
Registered: <date>, by <session or owner>
Item type: <the rule that decides membership, read from the store>
Assignment: <how each item gets its setting, and who may override it>
Sample size: <n per arm, and the calculation behind it>
Outcome: <which measure above, and its window>
Margin: <for a downgrade, the largest rise in the outcome the owner accepts>
Decision rule: <the result that changes the default, and the one that does not>
Stop early if: <the harm that ends it, such as a safety-relevant defect>
```

## The report

Write each run's findings into `docs/model-review.md` under a dated heading,
newest first, and keep earlier runs as they were written. A run's entry holds:

- what was refreshed, with row counts for the ledger and the CI history;
- the script's own numbers, with each difference from the last run's published
  numbers and its reason;
- the effort monitoring result, or "not yet adequate" with the counts;
- the blind review report's two tables, and the result against its bar;
- each finding, with its evidence, its n and its confidence interval, marked
  either "trial this" or "change the default", each a decision for the owner;
- what nobody asked, as the screen's last step describes;
- which design verdicts are still provisional.

Then bring the owner only the findings that need a decision, each in one read:
the question, the recommendation and what it rests on.
