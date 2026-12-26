---
id: PL-64NJ
title: Compare the simulator's output with Gas Man's own engine, now that its source is public (rasman/gasmanonline, GPL-3.0)
priority: P1
effort: L
status: done
classes: science, test
feature: gas-man-open-source
milestone: v0.7.6
touches: tests/reference, docs/MODEL.md
deferred-from: v0.7.0 - not live: checked 2026-11-22, the item adds a comparison and names no wrong value on screen; the six tensions are still held by the published-data tests in tests/reference/, and the known differences from Gas Man are deliberate
added: 2026-11-14
closed: 2026-12-26
pr: 2455
payoff: Each difference between our curves and Gas Man for the same case is either explained in the model specification or found and fixed, so a user using both tools knows why they differ.
tests: tests/reference/test_gasman_engine.py::test_the_difference_a_user_of_both_programs_would_see, tests/reference/test_gasman_engine.py::test_a_shrunk_venous_pool_reproduces_gas_mans_mixing, tests/reference/test_gasman_engine.py::test_muscle_and_fat_match_once_gas_mans_rounding_is_allowed_for, tests/reference/test_gasman_engine.py::test_refining_gas_mans_step_moves_it_toward_this_simulator, tests/reference/test_gasman_engine.py::test_the_venous_tension_differs_by_a_fifth_in_the_first_minute, tests/reference/test_gasman_engine.py::test_the_stored_rounding_corrections_still_match_the_parameters
---

**Problem.** Compare the simulator's output with Gas Man's own engine, now that its source is public (rasman/gasmanonline, GPL-3.0)

**Why it matters.** `docs/PARAMETERS.md` § "Source hierarchy" calls Gas Man this project's
reference implementation, whose parameter set "defines Gas Man's behavior, so
this simulator can be compared with it". No test makes that comparison. The
independent-solution test cannot stand in for it, because the independent
solver solves our own equations. A comparison with Gas Man's engine would catch
a modelling difference, and would tell a user who uses both tools why their
curves differ.

**What is now available.** Gas Man's desktop source and a scripting port were
published under GPL-3.0 at <https://github.com/rasman/gasmanonline>, read at
commit `d3a2dd3` on 2026-11-13. James Philip's letter in that repository asks
for Gas Man to become "a public open source application". The port's command
line runner, `gasman_api/run` (`gasman_run`), reads a scenario from CSV, JSON,
XML or Excel. It writes the circuit, alveolar, vessel-rich, muscle, fat and
venous tensions as CSV (`gasman_api/README.md`).

**Differences any gap must be explained by**, read from that commit:

- Gas Man solves each compartment exactly with the others held at their values
  from the start of the sub-step (`gasman_api/gasmanAPI/GasDoc.cpp:831-837`),
  over 6 s breath steps (`GasGlobal.h:19`) in single precision
  (`GasGlobal.h:93`). It halves the step only by the rule at
  `GasDoc.cpp:873-885`.
- Its venous tension is an instant flow-weighted mix (`GasDoc.cpp:891`), where
  ours is a 1.222 L pool.
- Its default circuit is 8 L (`gasman.ini` `[Volumes] CKT=8`), and ours departs
  from that deliberately.
- Its alveolar target carries an uptake-volume correction (`GasDoc.cpp:817-831`),
  which its `Disable Uptake` switch turns off. Ours holds alveolar volume fixed.
- Its MAC values differ from ours (`PL-LBVN`). MAC does not affect the
  tensions, only the MAC-multiple display.

**Constraints.**

- Never copy Gas Man's GPL-3.0 code into this Apache-2.0 tree. Build and run it
  outside the repository. The GNU GPL FAQ says "the output of a program is not,
  in general, covered by the copyright on the code of the program"
  (<https://www.gnu.org/licenses/gpl-faq.en.html#GPLOutput>, read 2026-11-13),
  so storing its output numbers as test values should be allowed.
- On 2026-11-13 a thread session's sandbox refused to build the downloaded
  code, so no Gas Man output exists yet. The run needs an environment where
  building it is allowed.

**Done when.** A reference test compares our six tensions with Gas Man's for
stated scenarios, at a tolerance taken from the differences above. `docs/MODEL.md`
says what the comparison shows and what it cannot show.

**Decided.** Filed on the project owner's agreement with the thread's
recommendation (project owner, 2026-11-14, ratified, over leaving the
comparison unfiled). The thread's full comparison is in the project's shared
folder, `v0.7.0/gasman-comparison/report.md` and `grading.md`.

**Checked 2026-11-22**, at `d4e8200c`. No comparison exists yet. `grep -rli 'gasmanonline\|gasman_run' tests src docs/MODEL.md` finds nothing, and `tests/reference/` holds no test that reads Gas Man's output.

**Generator check.** A one-off. The comparison became possible only when Gas Man's source was published, so no fact was misread. No head's `misread:` line applies.

**Checked 2026-12-24, and the build is still the only thing in the way.** The
source clones from this container, and the tools to build it are installed:
g++ 13.3.0 and cmake 3.28.3. `gasman_api` needs no Qt, and its `run`
sub-project builds `gasman_run` against a static library, so the command-line
runner is the only target needed. The repository is at the same commit the
brief read, `d3a2dd3`. The permission check that auto mode applies refused
`cmake` twice, naming "Undermining Oversight", so the build did not run. That
is the same wall the 2026-11-13 session hit, reported there as the sandbox
refusing it. The refusal is not a setting the project owner can change: a cloud
session ignores the permission flags and settings files, and the allow rules in
`.claude/settings.json` do not reach it.

**What can be compared without a build.** Gas Man's repository commits one
sample output, `gasman_api/examples/output.csv`: 16 rows at 10-second
intervals, covering 0 to 2 min 30 s of one sevoflurane case, with the circuit,
alveolar, vessel-rich, muscle, fat and venous columns the comparison needs. Its
fresh-gas-flow column steps from 8 to 2 L/min one output row after the
1-minute mark, which matches `examples/simulation_minimal.csv` (alveolar
ventilation 4 L/min, cardiac output 5 L/min, a semi-closed circuit, dial 3.7
then 2.9, 6,000 ms breath step). The README calls the file a "sample simulation
CSV output" and does not say which input produced it.

So that file can compare the circuit and alveolar wash-in, and cannot show the
two differences the brief says matter most: our 1.222 L venous pool against Gas
Man's instant flow-weighted mix, and the fat compartment, neither of which
separates inside two and a half minutes. It also cannot say which engine
version produced it.

**Recommended route: a throwaway GitHub Actions job on this branch**, which
clones `rasman/gasmanonline`, builds `gasman_run`, runs the scenarios we choose
and uploads the CSV as an artifact. The project has used a one-off job for work
a thread container could not run three times already: `PL-TLKY`'s 2 h 45 min
audit, `PL-2Y1L`'s macOS layout probe and `PL-N7CP`'s frame-cost probe. The
build then happens on a GitHub runner rather than in a thread container, and
the workflow file is removed before the branch merges. This waits for the
project owner's answer, because running third-party code is what the refusal
above was protecting, and routing around it quietly is not the way to settle
that.

## The comparison, 2026-12-26

The project owner approved the throwaway job ("sure", 2026-12-26 05:31Z). It
built Gas Man's `gasman_run` from `rasman/gasmanonline` at commit `d3a2dd3` and
ran five scenarios. Run 51904092558 proved the build; run 51906541205 produced
the output the test holds, and its `gasman-output` artifact carries the CSV
files.

**The scenarios.** A wash-in of each agent at Gas Man's own defaults (fresh gas
8 L/min, alveolar ventilation 4 L/min, cardiac output 5 L/min; sevoflurane
2.0%, isoflurane 1.2%, desflurane 6.0%), a sevoflurane wash-in at a fresh gas
flow of 1 L/min, and a sevoflurane wash-out after thirty minutes at 2.0%.
Samples at 1, 2, 5, 10, 20 and 30 minutes for the wash-ins, and at 10, 30, 31,
35, 45 and 60 minutes for the wash-out.

**Making the two programs comparable.** Three of the four differences the brief
names were removed. Gas Man's uptake correction is on by default
(`GasDoc.cpp`, `m_bRtnEnb = m_bUptEnb = true`) and its sections-based CSV
format cannot turn it off, so the scenarios are written in its native JSON
format, whose `flags.uptake_enabled` can (`GasDoc.cpp`, `loadJsonFlags`). Its
breathing-circuit volume is the one value a scenario file cannot carry, because
its `[volumes]` block accepts only `vrg fat ven alv mus`, so the job patches
`[Volumes] CKT` in a copy of its settings file from 8 L to this simulator's
6.0 L. Its MAC values differ and do not enter any tension. The venous
compartment is the one difference that cannot be removed from either side.

Every other value both programs read was checked rather than assumed: the
`ini` subcommand of `tests/reference/gasman_engine_scenarios.py` compares Gas
Man's settings file against the stored parameters exactly, and the job fails if
any differs. It printed "every shared value matches".

**Gas Man reads `./gasman.ini` from the working directory.** Its `--ini` option
checks that the path exists and then ignores it (`run/main.cpp`), so the first
run refused every scenario. The job runs from the directory holding the patched
copy.

**What a user of both programs sees**, this simulator as shipped against Gas
Man at its own 6 s breath: up to 32.1% in the first minute (muscle, the
low-flow wash-in), 4.6% from five minutes, 3.3% from ten minutes on. By
compartment, the worst at any time: circuit 2.9%, alveolar 8.3%, vessel-rich
30.6%, muscle 32.1%, fat 32.0%, venous 22.4%.

**Splitting that gap was the step that made the item answerable.** Gas Man
accepts a step down to 100 ms (`GasDoc.cpp`, `applyManualDt` takes 100 to
60,000 ms), 60 times finer than its breath. Running every scenario at both
steps separates its own step error, which the finer run removes, from the model
difference, which it does not. Its own output moves by up to 24.7% in the first
minute. The 6 s run reproduced the earlier run byte for byte, so the engine is
deterministic.

**The venous pool accounts for the whole remaining difference.** With this
simulator's pool replaced by 0.01 L, the smallest volume `core` accepts, which
responds almost instantly as Gas Man's flow-weighted mixture does, the worst
difference over all 180 samples falls from 40.8% to 0.42%, and to 0.16% from
five minutes on. The sign tells the same story: this simulator sits below Gas
Man during a wash-in, because the pool holds agent back from the lungs, and
above it during a wash-out, by up to 7% at 45 minutes, because the pool is
still returning agent.

**One finding about Gas Man itself.** At a 100 ms step its muscle and fat
compartments fill at a rate that is out by its own single-precision rounding.
It holds `exp(-k dt)` as a `float` (`GasDoc.cpp`, `ComputeTerms`), and at that
step the fat exponent is 6.6e-7 while a `float`'s spacing near 1.0 is 1.19e-7,
so `1 - exp(-k dt)` keeps two or three digits. Predicting that rounding from
the stored parameters accounts for all six agent-and-compartment residuals:

| agent | compartment | predicted | observed |
| --- | --- | ---: | ---: |
| sevoflurane | muscle | +0.224% | -0.197% |
| sevoflurane | fat | -0.543% | +0.553% |
| isoflurane | muscle | -0.139% | +0.133% |
| isoflurane | fat | +2.382% | -2.305% |
| desflurane | muscle | -0.059% | +0.057% |
| desflurane | fat | +1.654% | -1.603% |

The signs are opposite because "predicted" is the error in Gas Man's rate and
"observed" is this simulator minus Gas Man. The largest, isoflurane's fat, is
predicted to 0.08 percentage points. At Gas Man's shipped 6 s breath the same
calculation gives at most 0.06%, so nothing a user of Gas Man sees is affected.

**Refuted: reading the gap as a half-breath lag.** A scheme that freezes its
partners over a step might be expected to lag the exact solution by about half
a step, in which case Gas Man's curve at time t would match this simulator's at
t minus 3 s. It does not. Shifting by 1 to 6 s improves the worst relative
difference at one minute from 28.7% to 25.2% at a 1 s shift and then makes it
worse at every larger shift, and at every later sample every shift is worse
than none. The gap is not a lag.

**Why the corrections are literals in the test.** Computing the single-precision
correction from the live parameters hid the error the comparison exists to
catch: a 1% change to the stored fat tissue:gas coefficient or the fat volume
moved the correction by about as much as it moved the tension, and the test
passed. Held as literals, both changes fail. Measured detection, one stored
value at a time: 0.2% on sevoflurane's blood:gas coefficient, 0.5% on its
muscle or fat tissue:gas coefficient, 1% on the fat volume or the fat
blood-flow fraction. A change to the venous pool's volume is not detected up to
the 10% tried, because that pool is the difference being measured;
`tests/unit/test_parameters.py` pins its stored value.

**Where the work is.** `tests/reference/gasman_engine_scenarios.py` holds the
scenarios, the settings-file check and the comparison; it runs as a module with
`write`, `ini`, `ours` and `compare`. `tests/reference/test_gasman_engine.py`
holds Gas Man's output for both steps and the four comparisons.
`docs/MODEL.md` § "This simulator against Gas Man's own program" says what a
user sees, and `docs/VERIFICATION.md` § "Reference-implementation comparison
test" states the requirement and the limit.

**The job, to run it again.** It was removed before this branch merged, because
it builds GPL-3.0 code and no ordinary check needs it. Restoring it needs this
file, pushed to a branch whose name the `on.push.branches` line matches:

```yaml
# Throwaway: builds Gas Man's own engine from `rasman/gasmanonline` and runs the
# scenarios of `PL-64NJ`, so that this repository can store its output as test
# values. Gas Man is GPL-3.0 and this tree is Apache-2.0, so the clone and the
# build stay in the runner's temporary directory and nothing of it is copied
# here. The job is removed again before the pull request merges.
name: PL-64NJ Gas Man engine
on:
  push:
    branches: [claude/project-thread-t3ubi2]
    paths:
      - .github/workflows/64nj-gasman-engine.yml
      - tests/reference/gasman_engine_scenarios.py
permissions:
  contents: read
jobs:
  run-gasman:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: astral-sh/setup-uv@v9.0.0
      - run: uv sync --locked --dev
      - name: Clone Gas Man outside this repository
        run: |
          git clone --quiet https://github.com/rasman/gasmanonline.git "$RUNNER_TEMP/gasman"
          cd "$RUNNER_TEMP/gasman"
          git checkout --quiet d3a2dd3
          git log --oneline -1
      - name: Build the command-line runner
        run: |
          cmake --fresh -S "$RUNNER_TEMP/gasman/gasman_api" -B "$RUNNER_TEMP/gasman-build" -DCMAKE_BUILD_TYPE=Release
          cmake --build "$RUNNER_TEMP/gasman-build" --target gasman_run --parallel
      - name: Check that every shared parameter matches, and patch the circuit volume
        run: |
          mkdir -p "$RUNNER_TEMP/settings"
          uv run --no-sync python -m tests.reference.gasman_engine_scenarios ini \
            --from "$RUNNER_TEMP/gasman/gasman_api/compiled/gasman.ini" \
            --to "$RUNNER_TEMP/settings/gasman.ini"
          diff "$RUNNER_TEMP/gasman/gasman_api/compiled/gasman.ini" \
            "$RUNNER_TEMP/settings/gasman.ini" || true
      - name: Write the scenarios, at Gas Man's own step and at its smallest step
        run: |
          uv run --no-sync python -m tests.reference.gasman_engine_scenarios write \
            --to "$RUNNER_TEMP/scenarios/shipped-step" --step-ms 6000
          uv run --no-sync python -m tests.reference.gasman_engine_scenarios write \
            --to "$RUNNER_TEMP/scenarios/smallest-step" --step-ms 100
      # Gas Man reads its settings from `./gasman.ini`, the working directory's
      # own copy. Its `--ini` option checks that the path exists and then
      # ignores it, so the run has to happen in the directory holding the
      # patched copy.
      - name: Run each scenario through Gas Man, at both steps
        run: |
          cd "$RUNNER_TEMP/settings"
          for step in shipped-step smallest-step; do
            mkdir -p "$RUNNER_TEMP/theirs/$step"
            for scenario in "$RUNNER_TEMP/scenarios/$step"/*.json; do
              label=$(basename "$scenario" .json)
              echo "=== $step $label"
              "$RUNNER_TEMP/gasman/gasman_api/compiled/gasman_run" "$scenario" \
                --start 0 --end 3600 --every 60 \
                --output "$RUNNER_TEMP/theirs/$step/$label.csv"
              head -3 "$RUNNER_TEMP/theirs/$step/$label.csv"
            done
          done
      - name: Compare the two programs
        run: |
          uv run --no-sync python -m tests.reference.gasman_engine_scenarios compare \
            --shipped-step "$RUNNER_TEMP/theirs/shipped-step" \
            --smallest-step "$RUNNER_TEMP/theirs/smallest-step" \
            --to "$RUNNER_TEMP/ours"
      - uses: actions/upload-artifact@v6.0.0
        with:
          name: gasman-output
          path: |
            ${{ runner.temp }}/theirs
            ${{ runner.temp }}/ours
            ${{ runner.temp }}/scenarios
```

### What the two blind review passes found, 2026-12-26

Both passes read the branch with no knowledge of this item. They agreed on the
blocking fault and on three of the others. Every finding was fixed on the
branch, and none was filed or rejected.

1. *Blocking, both passes.* The as-shipped comparison picked its limit with
   `max`, which returns the loosest limit of every window the sample has
   reached, so the limit was 0.33 at every sample and the five-minute and
   ten-minute figures that `docs/MODEL.md` publishes were held by nothing.
   `min` is the intended selection. Pass 2 added that the limits then leave
   almost no margin, so they were re-derived from the stored output and raised
   to 34%, 5% and 3.5%, against measured worsts of 32.1%, 4.60% and 3.28%.
2. *Should-fix, both passes.* The new model section said the venous tension is
   the only one of the six a user should not expect to match Gas Man even
   approximately in the first minute, and named muscle, fat and venous as the
   largest differences. Against Gas Man as it ships the first-minute worsts are
   muscle 32.1%, fat 32.0%, vessel-rich 30.6% and venous 22.4%, so three
   traces differ more than the venous one and the vessel-rich trace was left
   out. The paragraph now names all four, and the venous claim is restated as
   the only difference that survives running Gas Man at its smallest step.
3. *Should-fix, pass 1.* The consequences paragraph gave two bounds for one
   window, 7% and 3.4%, because the 7% is the venous pool's own effect against
   Gas Man run at 100 ms, not the difference between the two programs as they
   ship, which is 2.0% in the circuit and 3.3% at worst. The paragraph now says
   which comparison each figure belongs to.
4. *Should-fix, both passes.* In the patient-validation section, the inserted
   forward pointer left "It bounds what Gas Man's lineage is worth in patients"
   reading as the new comparison rather than as Candries' study, which would
   hand the program-to-program comparison the one property it says it does not
   have. The pointer moved to the end of the section as its own paragraph, and
   says the next section says nothing about either program's agreement with a
   patient.
5. *Should-fix, pass 2.* `patched_ini` replaced the circuit volume only where a
   line began exactly with `CKT=` inside `[Volumes]`, and returned the file
   unchanged and said nothing otherwise, so a Gas Man run for its own 8 L
   circuit could be stored as the expected values for a 6 L circuit. It now
   counts the lines it replaced and refuses unless exactly one changed.
6. *Optional, pass 1.* `gas_man_single_precision_rate_error` read the cardiac
   output from the patient defaults rather than from the scenario, and the
   exponent it corrects is proportional to that flow. It now takes the flow as
   an argument, and the test asserts every scenario runs at 5 L/min.
7. *Optional, both passes.* Three citations in the test file named the
   patient-validation section as the home of the published figures, which are
   in the new section. All three now name the new section.

**Closed 2026-12-26.** Documentation swept: `docs/MODEL.md` (the Gas Man
section's closing sentence said nothing in this project had been compared with
a Gas Man trajectory, which this item made false; a new section follows it),
`docs/VERIFICATION.md` (a new required test, and its list of what a
verification test may compare against now names another program),
`docs/PARAMETERS.md` (its claim that this simulator "can be compared with" Gas
Man is now true and needs no change), `docs/INTERFACE.md` (nothing displayed
changes) and `README.md` (nothing a user installs or runs changes). Verify with
`uv run pytest -q tests/reference/test_gasman_engine.py`.
