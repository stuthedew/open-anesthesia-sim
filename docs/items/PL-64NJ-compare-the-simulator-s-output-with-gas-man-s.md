---
id: PL-64NJ
title: Compare the simulator's output with Gas Man's own engine, now that its source is public (rasman/gasmanonline, GPL-3.0)
priority: P1
effort: L
status: ready
classes: science, test
feature: gas-man-open-source
touches: tests/reference, docs/MODEL.md
deferred-from: v0.7.0 - not live: checked 2026-11-22, the item adds a comparison and names no wrong value on screen; the six tensions are still held by the published-data tests in tests/reference/, and the known differences from Gas Man are deliberate
added: 2026-11-14
payoff: Each difference between our curves and Gas Man for the same case is either explained in the model specification or found and fixed, so a user using both tools knows why they differ.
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
