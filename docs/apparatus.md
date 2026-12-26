# Apparatus map

This document maps the workflow apparatus. The apparatus is the scripts, hooks
and checks that exist so that agent sessions can be productive. It is not the
simulator that those sessions build. This document must meet the bar in
`.claude/rules/apparatus-standard.md`. It does not have to meet the specialist
standard that `CLAUDE.md` sets for the simulator's documents. The simulator's
own map is [`docs/ARCHITECTURE.md`](ARCHITECTURE.md). That map covers the
simulator's layering, its package map, its data flow, and where new code
belongs. The queue's commands and item format are in
[`subprojects/docket/README.md`](../subprojects/docket/README.md).

These three sections were part of `docs/ARCHITECTURE.md` until `PL-KRGY` moved
them here on 2026-10-11. The move was made so that the simulator's map would
stop carrying the apparatus's inventory, and so that the items that work on
that inventory would stop being treated as work for both lanes.

## Developer tooling (`tools/`)

These tools sit outside the packaged application, and the application does not
import them.

```text
tools/
├── agent_identity_check.py  # Refuse a control that carries agent identity and can be rendered disabled.
├── ast_identity.py  # Say whether each file's code is the same at two revisions, docstrings and comments aside.
├── blind_review.py  # Set up the blind generalist review passes a simulator branch owes, and print their briefs.
├── blind_review_report.py  # Report, pass by pass, what blind review found on the simulator pull requests merged since one.
├── branch_sweep.py  # Archive, then delete, every agent branch whose work is finished.
├── check_support.py  # What the source checks under `tools/` share: a scoped walk, a ratcheting baseline and a `main`.
├── ci_runs.py  # Keep `docs/ci-runs.tsv`, the record of this repository's CI runs, from being lost (`PL-4SFQ`).
├── config_home_check.py  # Refuse a configuration fact whose copy no longer matches its home.
├── context_reading.py  # Read this session's own context size, live, from its transcript.
├── contrast_check.py  # Compute the interface's color-contrast ratios and hold them to WCAG 2.2 AA.
├── core_vocabulary_check.py  # Hold `src/anesthesia_sim/core/` to the vocabulary of `docs/VERIFICATION.md` § "Symbols".
├── dead_ends.py  # Print `docs/dead-ends.md`'s entries for the session-start digest.
├── diff_mutation.py  # Mutation-test the functions a branch changes, and print the mutants that its tests miss.
├── doc_check.py  # Deterministic checks for the documentation this repository must keep true.
├── doc_quote_check.py  # Report each recorded quotation of Claude Code's documentation that its page no longer contains.
├── doc_quotes.toml  # Quotations of Claude Code's documentation that this repository relies on.
├── duplicate_code_check.py  # Refuse a block of code copied between two modules, against a baseline that only shrinks.
├── effort_trial.py  # Assign this cloud session's effort level for the owner's effort trial.
├── email_screen.py  # Keep a person's email address out of what this repository sends to GitHub (`PL-7K31`).
├── fact_home_check.py  # Refuse a second reader of a fact the apparatus already answers, and say where the first is.
├── fixture_id_check.py  # Refuse a `PL-` literal the store could never have minted, or a second spelling of its grammar.
├── full_text_check.py  # Refuse a tracked document file, such as a PDF, whose licence nobody recorded.
├── generator_check.py  # Surface the clusters worth a session's judgment about a root cause.
├── github_refusals_check.py  # Fail where GitHub would let through an action that a session must never take (`PL-39Y1`).
├── glyph_check.py  # Refuse a character the client cannot draw from any string that reaches a reader.
├── headless_worker.py  # Work delegable queue items headless, one per run, on the monthly API credit.
├── hook_blocks.py  # Copy the guards' local refusal log into the repository, and count what each guard refused.
├── import_boundary_check.py  # Hold `src/anesthesia_sim/` to the import boundaries declared in `BOUNDARIES`.
├── left_behind_check.py  # Name the commits a branch carries past the head its merged pull request merged.
├── literal_home_check.py  # Hold every number in `src/anesthesia_sim/` to one named home.
├── main_ci_status.py  # Say when the default branch's last quality run failed or was cancelled, and otherwise nothing.
├── model_doc_review.py  # Have a strong model read the specification against the stored data once, as one message batch.
├── model_home_check.py  # Refuse a model id written outside `docket.toml`'s `[models]` table.
├── model_rewrite.py  # List what a rewrite of the specification still cites and what it has dropped, and move sections.
├── new_prose.py  # Set each passage of prose a branch changed beside its old text, and list the facts it removed.
├── open_pull_requests.py  # Print the branch name of every open pull request, and its number, one per line.
├── package_map_check.py  # Write the package maps from each file's own summary line, or refuse a map that differs.
├── possessive_section_check.py  # Report a possessive citation that names a section, which `§` should carry.
├── pr_body_check.py  # Report where a squash commit lost its pull request's body, and recover it into the tree.
├── pr_record_check.py  # Refuse a pull request until every item it closes records its own number.
├── pr_title_check.py  # Refuse a pull request whose title does not lead with the ids it closes.
├── product_paths.py  # Where the simulator's package lives, for the tools that read it.
├── regex_baseline.py  # The regular expressions the tree held without a reason when `tools/regex_check.py` landed.
├── regex_check.py  # Refuse a regular expression written without a reason beside it, and say what to try first.
├── required_checks_check.py  # Reconcile the jobs that report a status check on `pull_request` against the required list.
├── restated_constants.py  # Name each test that copies a supported-range limit's value instead of importing its name.
├── ruff.toml  # Hold the formatter to the oldest Python that the files under `tools/` must run on.
├── rules_paths_check.py  # Refuse a `.claude/rules/` path glob that is not anchored, or that points at nothing.
├── skill_start_eval.py  # Measure whether a skill starts on the requests it should, in fresh headless sessions.
├── skill_start_prompts.json
├── source_tier_counts.py  # Print how many stored values rest on a source of each tier, read from the data files.
├── tag_release.py  # Tag the current release on the commit that cut it, where `origin` lacks the tag.
├── type_ignore_check.py  # Evaluate `warn_unused_ignores` over the trees the type-check gate excludes.
├── update_armed.py  # Bring `main` into every armed pull request it has moved past, so auto-merge can land it.
├── us_spelling_check.py  # Refuse a British spelling in prose that the project has moved to US spelling.
└── workflow_paths_check.py  # Refuse a file whose side of the lane boundary nobody decided, or decided against its imports.
```

`tools/package_map_check.py` writes this map, and the map of
`src/anesthesia_sim/` in `docs/ARCHITECTURE.md`. Do not edit either by hand.
Each line gives a tracked file or directory and its own summary: the first line
of a Python file's docstring, of a directory's `__init__.py` docstring, or of a
TOML file's opening comment. A JSON file has only its name. `make check` runs
the tool with `--write`. CI runs it without, and refuses a map that differs, a
Python file, TOML file or directory with no summary, and a summary longer than
one line. So a new tool needs a docstring and no edit here.

`tools/doc_check.py` checks the documents against the code. It checks the
provenance table in `docs/PARAMETERS.md` against the data files. It
also resolves every path and section heading that the documentation cites. Its
`check_data_note_citations` does the same for the strings of each data file under
`src/anesthesia_sim/data/`, such as a `sources` note, which cite a path bare and a
section as the document's path followed by the title in single quotes. It also
holds a test function a note names to the files the note cites.

Its `check_source_tiers` check compares the same data files with
`docs/PARAMETERS.md` § "Source hierarchy". Every `sources` entry declares three
things: a `tier` from the closed vocabulary, an `adopted` flag, and an
`authority_for` list. The list must be non-empty exactly when the entry is
adopted. It must name only the file's own stored values, and none of them
twice. A file with no entry that is both `primary` and `adopted` records a
`provenance_gap`. The check decides only what a file *declares*. Deciding
whether a citation labelled `primary` really is a primary measurement of the
quantity needs somebody who has read the paper. A tool that guessed at that,
by author, by journal or by a denylist on a product name, would be
authoritative and wrong. The provenance table check already works on the same
split. It decides that a documented key exists and has the stated value. It
never decides that the value is right.

`tools/pr_title_check.py` and `tools/pr_record_check.py` are the two halves of
the lesson from `PL-2XTF`, as `PL-HMZZ` divided it again. A squash merge takes
its subject from the pull request title. So a title that names none of the
items it closes lands a subject that says nothing about them. That happened
once, on a title generated by a user interface, which closed three items. The
title check stops it while the title can still be edited. The title does not
carry provenance. Which pull request closed an item used to be recovered from
that subject, and then from the item file's own history. Every new shape of
history misled the recovery until the recovery got an exception of its own. Now
the branch that closes an item writes the pull request number onto the closure.
The record check refuses the pull request until every closure carries that
number. It does this at the one point in the workflow that knows the pull
request's own number.

`.github/workflows/merge-hold.yml` asks `bin/docket arm --merge-hold` for
every pull request (`PL-39Y1`). It runs on `pull_request_target`, so the job
and the rule are `main`'s copies, and a pull request cannot edit either. It
fails while `bin/docket arm` would hold the pull request for a claim, for an
unrecorded simulator change or for the owner's read. It runs nothing the pull
request brought, so it does not count the blind review passes. `main` requires
the check, and `tools/github_refusals_check.py` fails where it does not
(`PL-KH7Y`).

The title check runs in `.github/workflows/pr-title.yml`, which takes the
title from `PR_TITLE`. It also runs in `make check` and `make pr-title`, which
pass `--discover` and read the title from the branch's own open pull request
instead (`PL-J3BB`). Until then it ran only in CI. That made it the one gate
that a session could not run before pushing. The check compares the title
against *what the branch closes*. A branch closes more items as it goes, so a
correct title goes stale the moment the next item closes on it. Every way the
lookup can fail is a silent skip: no token, no network, or no pull request
open yet. So `make check` stays green offline.

A second guard of this kind ran until 2026-11-21. It refused a `claude/*`
branch that no item id named, one whose work claimed nothing, and a claim
that ordered behind another live claim. The project owner retired it because
none of its 12 refusals in CI caught a mistake (`PL-HS2T`, from the count in
`PL-LY24`). `bin/docket flight` still lists a branch that no id names, and a
branch with work and no claim.

`tools/contrast_check.py` checks the interface against the accessibility target
that `docs/INTERFACE.md` states, WCAG 2.2 Level AA. It reads the color constants
with `ast` rather than importing them, because the interface imports PySide6,
and a bare checkout or a hook has no PySide6 to import. It reads the constants
from every module under `app/`, the theme first and then the rest in path
order, rather than from two named paths (`PL-BXB2`). Since `PL-2CS8`, every
color is declared in `app/theme.py`. `check_colors_live_in_the_theme` fails the
build on a color declared anywhere else. That covers a named constant, and also
a hex color written inline, whether in a call or inside a longer string such as
a stylesheet (`PL-PXT7`). Every module is still parsed for colors as well. So a
color put back outside the theme is measured rather than lost, which is the
failure that `PL-2CS8` was filed for. A color in the theme that no contrast
entry names is an error too, since nothing would measure it (`PL-JXH1`). The
tool's `REQUIREMENTS` table is the
specification. Each entry names the colors that appear on screen together, the
success criterion, the minimum, and the reason. The reason cites, by symbol,
the code that draws those colors. Most entries are one foreground against one
background. Some elements have an edge that either of two channels can carry.
The agent badges are an example: each is a fill with a border in the agent's
own text color. Such an entry declares both channels and is judged by the
better one. The reason is that measuring such an element one channel at a time
reports a false shortfall, whichever channel is picked (`PL-GNN1`). The tool
evaluates that table and decides nothing else. Which colors matter, which
channels an element really has, and whether a non-color channel is genuinely
redundant are judgments. `.claude/rules/ui-color.md` carries those judgments.
The tool does decide one thing about the prose, which is the half that a script
can decide. A description may cite no line number, and every symbol it names
must exist in some module under `app/`. Those citations were line numbers until
`PL-GJDW`. All fourteen had rotted into unrelated code, so the tool's own
coverage could not be audited while it looked audited. Requirements that fall
short today are listed against the item that closes each one. A listed
shortfall that starts passing is an error, so a fix cannot leave its excuse
behind.

The tool measures one thing beyond the `REQUIREMENTS` table, and that one is a
hard error rather than a shortfall that can be listed. `TRACE_FLOOR` requires
each of the six chart traces to reach 3:1 against the panel under **four**
vision models. The first is the color as displayed. The other three simulate
protanopia, deuteranopia and tritanopia with the Brettel 1997 projection in
`DICHROMACY_TRANSFORMS`. The fourth model is the project's own bar rather than
the criterion's, because SC 1.4.11 is defined on the color that a display
emits. It is worth the extra arithmetic because `MUSCLE_COLOR` measured 3.19:1
on screen and 2.98:1 for a deuteranope. No normal-vision check could see that
difference (`PL-GVXP`). `--matrix` prints the pairwise separation across all
four models. That output is the evidence that these six traces cannot be
separated by color at all, and that the line style is doing the work.
`docs/INTERFACE.md` § "The six compartment traces" carries the tables, and the
limits on how far a simulated ratio may be relied on.

`tools/agent_identity_check.py` closes the one gap that the table structurally
cannot cover: a colour that the project never declares. Flet/Material painted a
disabled control's label in the theme's disabled-content grey. A Qt style does
the same from its palette's disabled role. Neither grey appears in any module
that `contrast_check.py` reads. So a requirement went on measuring the enabled
pair and reporting a pass. Meanwhile the agent's name sat grey on its own ISO
5360 fill for the whole of every run (`PL-61WW`). The rule this tool enforces
is the project owner's, from 2026-09-08. No control that carries agent identity
may be *rendered* disabled. So this project never claims the exemption that SC
1.4.3 gives an inactive component. That exemption settles a conformance claim.
It does not settle whether a reader can identify the running agent. The word
*rendered* is the one the rule depends on. A control may be `disabled` where it
is also `visible = not <the same expression>`. In the Qt spelling, which the
check reads since `PL-25KS`, a control may be `setDisabled(E)` where it is also
`setHidden(E)`. Either way, the control then draws nothing. The identity set is
not a second list to keep in step. It is whatever
`RunView._apply_agent_color_scheme` writes, because that method is already the
single writer of agent colour. A control can be given an agent colour outside
that method. In the Flet spelling, that happens where the control is
constructed. In Qt's, it happens through a `setStyleSheet` or `setItemData`
call afterwards. A control coloured that way and never written by the method is
the check's other error. That error is what keeps the coverage claim true
rather than merely asserted. The check reads every module under `app/` and
names none by path (`PL-V53R`). It finds the writer in whichever module holds
it, and requires exactly one. None is an error, and two means a second writer
of agent colour. Rule 1 reads the pairing inside the writer's own class, since
`self.X` names an attribute of that class. Rule 2 reads every method of every
class in every module except the writer. It skips the writer because the writer
can only write its own controls, and its body is the identity set itself. A
tree in which no `disabled` write can be read at all is an error rather than a
pass (`PL-0PJG`). The success line states how many such writes were read,
across how many modules, and how many were on identity controls. It also states
how many colourings rule 2 read in each spelling. So the success sentence
cannot be printed from nothing. Like the two tools above, this check decides
nothing else. Whether a control's identity is legible, and whether a pairing is
the right one for it, remain judgments.

**What a Qt port costs these two, measured rather than estimated (`PL-JRS3`).**
The dependency is split, and not in the way the question assumed. One tool
reads *values* and survives. The other reads Flet's *control objects* and goes
silent. This was measured on 2026-09-14. The measurement rewrote
`app/theme.py` and `app/simulation_view.py` on the AST, replacing every Flet
property assignment with the PySide6 setter call that supplants it. It then
ran both tools against the result.

`contrast_check.py` survives. Its colour input is module-level
`NAME = "#RRGGBB"` constants, which no toolkit owns. Every way of removing a
declared constant is loud. Renaming `FAT_COLOR` failed with the constant
named. Moving `SimulationView` to its own module failed with 68 unresolved
citations, from the symbol rule that `PL-J7C5` added for an unrelated reason.
`PL-B9PY` records that the port makes that move from the start. The tool's one
hole was **additive**, and `PL-BXB2` closed it before the port could open it.
A colour declared in a module other than the two that the tool then read was
measured by nothing and missed by nothing. A new chart-panel module holding a
selection colour at 1.07:1 on the panel passed with `0 errors`. The tool now
reads every module under `app/`. So that colour is measured and refused, and
an inline hex literal outside the theme is refused with it. The moved-class
probe resolves its citations instead of failing. The report's first line says
how many modules the tool read.

`agent_identity_check.py` did not survive, and its failure was worse than
silence. Rule 1 reads `self.X.disabled = EXPR` paired with
`self.X.visible = not EXPR`. PySide6 spells both as calls, so
`property_writes` returned nothing and the pairing loop ran zero times. On a
tree where all six identity controls are driven by `setEnabled()`, with no
paired hide, the check printed this line and exited 0:
"6 control(s) carry the agent colour, none of them rendered disabled". That
was an affirmative claim about a tree it had not measured. A reader could not
tell it apart from the same sentence when earned. `PL-0PJG` closed that gap
ahead of the port. Now a tree in which no `disabled` write is
read, in any class of any module, is an error. The error names the spelling
that the check does not read. So that probe fails on the first port commit
rather than passing through it, and the success line carries the count it rests
on. Whether the older tool went quiet depended on a choice that the port makes
incidentally. Porting the colour writes as well trips rule 2, and moving the
class trips the empty-set guard. Both of those failures are loud. But rule 2
then misdiagnoses: it reports that the writer "never writes" controls that it
does write, through `setStyleSheet`.

So the port's cost side gains one entry rather than two, and that entry is
specific. Rule 1 of `agent_identity_check.py` is inside the port's scope: it
must be taught the setter spelling. The empty-measurement error now demands
that teaching in the first commit that changes the spelling. Both tools were
widened to every module under `app/` ahead of the port (`PL-BXB2`, `PL-V53R`).
So the decomposition itself costs neither tool anything. `PL-25KS` paid that
one entry. Rule 1 now reads `setDisabled`/`setEnabled` paired with
`setHidden`/`setVisible`, as well as the property spelling. The identity set
counts every method that the single writer calls on a control, `setStyleSheet`
included.

`tools/glyph_check.py` covers the half of presentation correctness that no
string assertion here can check. Every such assertion compares text that the
same font-less Python process produced. So the suite is blind to whether the
client can *draw* what it is given. `→` (U+2192) has no glyph in the Flutter
client. On 2026-09-04 it drew as a replacement box in the control-change list,
in the arrow of `5.60% -> 0.95%` (`PL-8XPQ`). That arrow shows the direction of
a setting change, which is the one thing that line exists to state. The rule
is default-deny. Every non-ASCII character in a string that can reach a reader
must appear in `CONFIRMED`. Each entry there records what somebody rendered
and saw. The list is per character rather than per Unicode block, because
Latin-1 Supplement admits `¤`, `þ` and `ð` beside the `·`, `±` and `×` that this
interface has actually shown. A block set would admit thousands of characters
on the evidence of three. The tool reads three trees, not the one the item
first named. `app/` draws the strings. `core/` raises text that the view
prints verbatim: `_apply_setting` renders `f"Setting refused —
{error}"` from a `SimulationConfigurationError`. `data/` holds
`display_name`, which reaches the readouts and is the one place an edit lands
without touching Python. Documentation is exempt by a structural test: a string
that is a bare expression statement. That test is what keeps `§` out of a list
meant to record what was rendered. Like the tools above, this tool decides
nothing else. Whether an unlisted character *would* render needs a real client,
so the tool refuses and never approves.

`tools/import_boundary_check.py` measures four claims that the source makes
about itself. First, `_StrictPayload`'s docstring says that the
`_...Payload`/public-dataclass pairs exist so that the rest of `core/` never
imports Pydantic. Second, `docs/VERIFICATION.md` "The reproducibility guarantee" says
that a run is a function of its inputs and of the number of steps taken, and of
nothing else. So the run loop reads no clock. Third, `docs/ARCHITECTURE.md`
§ "Layering" keeps simulation code independent of the UI toolkit. That rule was
a `CLAUDE.md` bullet until `PL-ZYHX` retired it to this tool on 2026-10-17.
`ROADMAP.md` § "Completed: v0.4.26 - the interface moves to Qt" turned the rule
into a figure, that exactly three modules imported Flet. That roadmap section
reasoned from the figure while the port ran. Fourth, `docs/ARCHITECTURE.md`
§ "Layering" says that the layers are enforced by import direction. No boundary
measured that for `core/` reaching into `app/` until a boundary could name a
module inside this package (`PL-YXFF`). Before that, a boundary named a root
package, and both layers are in the same root package, `anesthesia_sim`.
Nothing checked any of these claims. So a leak into a compartment would have
left the paragraphs looking verified while they were false, which is worse than
the coupling itself. The Flet count was true and unenforced until `PL-9KDK`.
`PySide6`, `pyqtgraph` and `numpy` are kept out of `core/` from before the
first import of any of them exists. So the port's first commit is measured,
rather than the rule being written after it. Its `BOUNDARIES` table is the
specification, and the tool decides nothing beyond it. Which packages ought to
be confined, and where an exception belongs, are judgments. They are written in
the table with the reason beside them. Three further states are errors. Each
closes a way the check could pass while meaning nothing: an allowance naming a
file that no longer exists, an allowance no longer used, and a declared tree
matching no source files at all.

The boundaries cover different trees, and the asymmetry is deliberate. The
Pydantic boundary covers `app/` as well as `core/`, so the rule says *exactly
one module in this package imports Pydantic*. The `time`, `datetime`, `random`,
`secrets` and `uuid` boundaries stop at `core/`, and they permit no module at
all there. They stop at `core/` because the guarantee they defend explicitly
allows the interface its wall clock. What the guarantee forbids is a tick's
real duration reaching the run. A test pins that asymmetry end-to-end. So
widening the tree to the whole package would fail on an import the design
permits, rather than passing quietly (`PL-J833`). The toolkit boundaries follow
the clock's shape, because `app/` is where a widget belongs. The exception is
Flet's two root packages, `flet` and `flet_charts`. Their boundaries cover the
whole package and permit no module at all, because the port is complete
(`PL-25KS`) and nothing under `src/` may import Flet again (`PL-7SVX`). While
the port ran, those boundaries named the three modules that the roadmap
counted. There were two boundaries because the Flet chart module imported
`flet_charts` without `flet`. So one boundary on `flet` alone would have
counted only two of the modules. The boundaries were the port's checklist,
through the tool's own unused-entry error. Each module that the port freed of
either package dropped its entry in the same commit, and the last module took
the allowances with it.

`tools/main_ci_status.py` gates nothing: no check fails because of what it
prints. It is also not the only tool here that reads the network.
`required_checks_check.py` reads the network too, and it is a gate. So do the
`--recover` and `--compare` modes of `pr_body_check.py`. (This document said
`main_ci_status.py` was the only one until the docs sweep in `PL-T83R`. The
comment above it in the tree had named `required_checks_check.py` beside it
ever since that tool landed. This document deliberately states no count,
because the last two attempts at one both went stale.)
A pull request's checks run on its branch, and the quality run on `main`
checks the merged tree. When that run fails, it fails on a run that no pull
request shows. `main` was red across three consecutive merges while every
session believed the tree was clean (`PL-0ZGK`). So the loop is closed from
the reading end. `.claude/hooks/docket-digest.sh` calls
`main_ci_status.py` at session start. The tool prints one line when the last
verdict on `main` was not a success. It prints another when a run newer than
that verdict was cancelled (`PL-JTHW`). It prints one when the time of CI's
pytest step has drifted from its recorded baseline, or could not be read
(`PL-YY32`). And it prints one naming each `drift.yml` job whose newest result
on `main` is not a pass, or saying that those runs could not be read
(`PL-JTWV`).

`tools/context_reading.py` is the other tool that gates nothing, for a
different reason. `main_ci_status.py` reports on the repository. So it *could*
have been a check, and it is deliberately not one. `context_reading.py`
reports on the session that runs it. That is not a property of the tree, so
`make check` could never have an opinion about it. Wiring it into `make check`
would fire it on every commit to say something that is true of no commit.
`CLAUDE.md` retires checks of that shape rather than building them. A session
runs it when deciding whether to start an item, because that is the only
moment its result changes anything.

**The line names the step that failed, which is what makes it actionable.**
`PL-T83R` sorted all 819 completed push runs of `quality.yml` on `main`, from
2026-08-22 to 2026-09-20, by the step that failed. Of the 109 failures, 93
were a step that ran every open item's `verify:` command again, and 14 were
the bare `bin/docket check`. One was a pytest failure that asserted on
`ROADMAP.md`, and one was a startup failure. **Not one of them was a defect
in `src/`.** `PL-QTZG` removed the step that re-ran the commands on
2026-11-21, so the line now names the failing steps and interprets nothing.

The failure *rate* was left alone in the same pass, and the reasoning is worth
keeping. `PL-T83R` was filed on a narrower window, 2026-09-05 to 2026-09-16,
which holds 74 of those 109 failures. Over that window, 32.7% of the pushes
that reached a verdict failed. That looks like a check nobody could act on.
But the 74 failures behind that rate are 8 episodes. Merges keep arriving
while `main` is red, so the per-push rate counts one outage once for each
merge. Two episodes hold 87% of the red time, and each ended with one cheap
commit. Suppressing the class of failure would have cost 93 findings, and
every one of them was real.

Two properties make it safe to run the tool unconditionally, and tests enforce
both. **It is silent unless there is something to act on.** The tool prints
nothing and exits 0 in four cases: a green `main`, no network, a non-GitHub
remote, or a malformed response. Silence matters because a line that appears
in every session trains a reader to skim the part of the output where a real
advisory appears. And **a `cancelled` run is not a
verdict**. The tool reports the newest run that actually reached a
conclusion. That skip mattered until `PL-SMN4`. Before then, every push to
`main` shared one concurrency group. So a merge that arrived while an earlier
one was still pending evicted it. Across the eleven days that arrangement
lasted, 31 of the 257 completed push runs on `main` ended `cancelled` without
starting any job. `quality.yml` now gives each push to `main` a group of its
own, which ends the eviction. A run that reaches this tool as `cancelled` is
now a hand cancellation or a lost runner. The commit behind such a run has
no verdict, and the tool says so (`PL-JTHW`). The tool is
unauthenticated. The repository is public, so the tool reads no token and
needs none, which keeps a credential off a path that runs at session start.
The GitHub read deliberately does not live in `docket`, whose rule is that
every read must work from a bare offline tree.

`tools/type_ignore_check.py` covers what the type-check gate cannot.
`[tool.mypy] files` names `src`, `tools`, `.claude/hooks` and
`subprojects/docket/src`. Every `type: ignore` in the repository sits outside
that set. So the `warn_unused_ignores` that `strict = true` turns on never
read a single one. `type_ignore_check.py` runs mypy separately over `tests/` and
`subprojects/docket/tests/`, and takes two things from the output. The first
is an inert directive. The second is an unresolved import, which makes live
directives look inert. So an unresolved import invalidates the result rather
than adding to it. Those trees report several dozen type errors, which are why
the gate excludes them, and the tool passes them without reading them. It
gives `type: ignore` the guarantee that `RUF100` gives for `noqa`, delivered
through the other tool.

`tools/doc_check.py` checks every markdown file in the checkout, not only the
documentation proper, against the math syntax that GitHub renders. It catches
two failures, and both are silent. The first is LaTeX's `\(...\)` and
`\[...\]`. CommonMark strips these to bare parentheses before any math parser
sees them. The second is an expression split across a source line break. It
renders as literal text on both sides, because inline math is parsed within a
single line. The same rule also reports an expression whose opening backtick
has been claimed by a code span that opened before it. That leaves the
expression's tail as literal text (`PL-9TZH`). `docs/MODEL.md` carried 97
cases of the first failure and three of the second, including its whole symbol
table. Before either rule runs, the tool blanks fences, indented code blocks,
code spans and well-formed expressions. So writing *about* the broken syntax
is not the same as writing it. The tool recognises an indented block by
CommonMark's rule. Inside a list item, that means four columns past the item's
content, so an item's own prose indented by four columns is still read. The
tool reads every markdown file, because rendering is not a claim that is
checked against the tree, so it matters in every file. A queue item renders
on GitHub like anything else, and seven queue items had copied the broken form
out of `docs/MODEL.md`.

`doc_check.py` also checks the release-train table in `ROADMAP.md` against a
row grammar. Each step is one of four kinds: a milestone carrying a version, a
patch track, a numbered gate, or an unnumbered marker. The versions, gates and
step numbers must run in order. That table is the project's only statement of
which milestone is current and which is next. So a tool must be able to read
it, not only a person. Otherwise a hyphen typed in place of its em dash would
silently reclassify a release as a marker. The check does not cover what the
rows *mean*, and it cannot. Whether the prose beside a step is still true is
left to the reader.

The grammar itself lives in `subprojects/docket/src/docket/roadmap.py`, and
`doc_check.py` imports it. `docket wave` reads the same table to report which
beat of the planning cadence is due. A second copy of the rules would silently
drift from the first, in the one document that says which milestone is
current.

One thing `doc_check.py` reports rather than checks is the number of lines of
instruction that every session loads before it has read anything. Those lines
are `CLAUDE.md` plus the rule files under `.claude/rules/` that carry no
`paths:` frontmatter. The tool also reports whether that total has grown
against the default branch. Growth is an advisory, never an error. A threshold
would be met by deleting a rule to reach a number. And no number the tool
could hold would know which rules a session must see before it reads
anything. Where each rule belongs is left to the reader, the same way
`docket stranded` leaves its own judgment to the reader.

`doc_check.py` also checks every count that a frozen list states about itself
against the entries in the list. `ROADMAP.md` states a release's list size in
its group headings and in the two table rows that name the release. The same
number once appeared in six places. Admitting four entries on 2026-09-01 meant
correcting nine numbers by hand, and then eight of them again an hour later.
The check deliberately does not read counts written in prose. A checker cannot
tell a claim about today's list from a dated fact about the day the list was
frozen. So the prose states no count, and the number appears only where its
position fixes its meaning. A count can agree with the entries under a heading
while the heading files them under the wrong claim. So the current gate's
"Cleared by vX.Y.Z itself" group is checked against the `Required scope` that
states what a milestone clears by itself. In v0.6.0, two entries that its
scope named had been filed under § "Cleared before" (`PL-J6HP`).

A frozen list can be internally consistent and still be missing entries. So
the check also reads membership, against the queue rather than against the
file. The gate rule makes one class of finding unconditional. An item classed
`safety` or `science`, or one at `P0`, re-enters the *current* gate however
long after the freeze it was noticed. Every other class depends on whether its
problem predates the freeze, which is a judgment. Only the unconditional half
is checked, and only in the direction that can be decided. The check reports
an open item of that class whose id the current milestone's section does not
place, either on its frozen list or under `Required scope`. The check does
not decide what such an item should *become*. So the finding is an advisory,
and it names the two dispositions it accepts rather than choosing one. The check
exists because the rule used to run only when a session thought of it. Eleven
qualifying items were filed in the two days after Gate 1 froze, and none of
them reached the list. Meanwhile every count in the file agreed, and
`docket wave` reported the written list correctly the whole time: 84 open of
121, with no `P1` at all, because both classes are pinned to the top band
(`PL-KTKP`).

The same module reads the *version* table in `ROADMAP.md`. `doc_check` checks
the three statements of the current version against each other. There must be
one row per released version, and exactly one row marked as the current
baseline. A "Current baseline:" heading must name that same version, and that
version must match `pyproject.toml`. This exists because a release can bump
the version file and leave the plan naming its predecessor. That happened on
two consecutive releases.

Tags *are* compared, in three directions. A completed release for which git
holds no tag is an error. A release tag that no row of the version table names
is an error. And the roadmap's own count of deliberately untagged versions is
checked against git. A tag that is present is also checked for where it
points. It must be on the commit that added its release's notes, which is that
release's cut. For a release cut before notes were written, it must be on a
tree that declares its version (`PL-YKSD`, `PL-QHCW`). The check will not
speak when it cannot tell a missing tag from an unfetched one, because a check
that fails on how somebody fetched the repository gets switched off. So it
says nothing when the checkout holds no tags at all. It withholds the findings
that a truncated clone could have invented. And it says nothing about the
release being cut right now, whose tag goes on a merge commit that does not
exist yet (`PL-J295`, `PL-R7C0`). That last silence is safe for a reason. The
version stops being the baseline as soon as a newer one lands, and from then
on a missing tag is an error. That is when an untagged release first costs
anything. `docket release` is the other half. It refuses to cut a release
while the previous one is untagged, at a moment when tags are certainly
available.

`check_resident_instructions` measures the resident instruction set: the text
every session loads at launch, before it has read anything. That is
`CLAUDE.md`, the rules under `.claude/rules/` that carry no `paths:`, and what
the session-start digest adds. It prints the total on every run, with each
file's change against the tip of the default branch. `check_resident_cap` fails the check when `CLAUDE.md` and the rules with no
`paths:` hold more than `RESIDENT_CAP` characters, or when a change raises that
cap (project owner, 2026-11-20, ratified, over leaving the size to the rule
that each edit names what it replaces, `PL-G3KZ`). A skill's description and
the digest are printed and not capped. Two advisories can
follow the total, and both stay quiet while the change is less than
`MATERIAL_RESIDENT_DELTA` characters. The first names growth. The session that
added the text then routes it to the cheapest thing that delivers it when it
is needed (a check, the `docket` skill or a path-scoped rule). Or the session
keeps it and says why a session could break it before it would look anything
up. The second names a change that both grew and shrank the set, because text
cut to pay for an addition never shows as growth in the total.
`CLAUDE.md` § "The queue, and how the
project owner works" states the routing rule, and
`docs/resident-instructions.md` records what each resident block was tested
against.

Every tool here depends on nothing outside the standard library, and parses
under whatever bare `python3` is on PATH. `make check` runs the tools that
parse no repository source directly in that way. CI's floor section runs
`python3 tools/doc_check.py check` before any virtualenv exists. Both have to
work in a checkout with no virtualenv. That is why these tools are held to a
floor, the oldest Python they must run under, of **Python 3.11**. It is not the
version that `pyproject.toml` requires. The floor is not a number chosen here.
`doc_check.py` imports `docket.roadmap` for the release train, and
`docket.config`, `docket.model` and `docket.store` for the queue. So the floor
is whatever `subprojects/docket/pyproject.toml` declares in `requires-python`.

`.claude/hooks/` is held to the same floor for the same reason. Its
`ruff.toml` inherits the pin from `tools/ruff.toml` rather than restating it.
Claude Code also invokes a hook as bare `python3`. So a hook moved out of
`tools/` would otherwise be formatted for the repository's newer target, and
the interpreter that runs it could no longer parse it.
`tests/unit/test_tools_portability.py` covers both directories by path rather
than by filename, so the guard covers the next hook without being extended.

Some of them are nonetheless *invoked* only under `uv run python`, and a few
are invoked both bare and under it (see below). The distinction is worth
keeping straight, because it is about what a tool reads rather than what it
needs. `type_ignore_check.py` and `duplicate_code_check.py` are the odd ones out,
each for a reason of its own. The first shells out to mypy and the second runs
pylint, so each needs the virtualenv that its tool runs in.

The rest share one reason. `import_boundary_check.py`,
`contrast_check.py`, `agent_identity_check.py`, `workflow_paths_check.py`,
`core_vocabulary_check.py`, `glyph_check.py`, `fixture_id_check.py`,
`literal_home_check.py`, `regex_check.py` and `us_spelling_check.py` each parse
repository source with
`ast`, and that source targets the Python that `pyproject.toml`'s
`requires-python` names. For example, `app_metadata.py` writes
`except OSError, subprocess.SubprocessError:` without parentheses. That form
comes from PEP 758, added in 3.14, so it is a `SyntaxError` to the 3.11
parser. The PEP 695 type parameters in `app/bookmarks.py` are a `SyntaxError`
there too. And the `feature_version` argument of `ast.parse` only narrows the
syntax it accepts. It cannot extend it. A tool that parses repository source
can only run under an interpreter that understands that source. All of them
still meet the promise above: standard library only, and parseable at the
floor. The portability suite enforces that promise, which is why they stay in
its scope while being absent from the CI floor section.

`contrast_check.py` is the reason the group is worth naming, rather than
leaving each tool's own docstring to explain it. It ran bare until `PL-L17Q`.
It was green only because the two files it then read happened to carry no
3.12+ syntax. One PEP 695 generic added to either file would have failed the
floor section on a tool nobody had touched. The module docstring of
`tests/unit/test_tools_portability.py` states the rule that this group is
an instance of. A tool that joins them belongs on the `uv run python` lines in
both `Makefile` and `.github/workflows/quality.yml`, never in that workflow's
floor section.

`doc_check.py` and `possessive_section_check.py` are the exception, run both
ways. Both parse repository source: they read every module's docstrings for
the citations in them. The floor section runs them bare all the same. There,
each one names the files that the floor parser cannot read on a "Not checked"
line, and passes rather than failing on them. Both gates also run them through
`uv run python`, and that run is the one that checks those files. Until
`PL-MB3F`, the floor skipped those files without a word. `make check` ran both
tools bare, and the possessive check read neither `app/bookmarks.py` nor
`app_metadata.py` in either gate.

`tools/ruff.toml` is what keeps these tools parseable at the floor. The
repository's target Python has PEP 758, added in 3.14, which makes the parentheses in
`except (OSError, TimeoutError):` redundant. So a `ruff format` aimed at that
target removes them, and 3.11 can no longer parse the file. The test suite
cannot see that break, because it runs under the project virtualenv, and only
the bare-`python3` invocation fails. `tools/ruff.toml` extends the
repository's rules and overrides only `target-version`.
`tests/unit/test_tools_portability.py` enforces three things. It checks the
file's pinned version against the declared floor. It checks that every file
here parses at the floor. And it checks that every import here comes from the
standard library or the in-tree `docket`. The import check catches the same
failure one step earlier, since a package that resolves only inside the
project virtualenv is a `ModuleNotFoundError` under bare `python3`. A tool
added later inherits all three checks. `subprojects/docket/` carries the same
guards for the same reason.

All of those checks are approximations that run under the project virtualenv.
They use a syntax gate rather than an older parser, and they use the wrong
interpreter's `sys.stdlib_module_names`. The floor section of the
`checks-part-1` job in `.github/workflows/quality.yml` performs the real run
they stand in for. It runs `actions/setup-python` at the declared floor,
then <!-- floor-commands -->
`python3 tools/doc_check.py check`, `python3 tools/possessive_section_check.py`,
`python3 tools/rules_paths_check.py`,
`python3 tools/package_map_check.py`,
`python3 tools/fact_home_check.py`, `python3 tools/config_home_check.py`,
`python3 tools/model_home_check.py`, `python3 tools/full_text_check.py`
and `bin/docket check` under it. On a pull request, `bin/docket ci-scope` runs
under it first. It decides whether the run takes the item-only fast path
(`PL-DXD4`) or skips the costly tests (`PL-STM6`). <!-- /floor-commands -->
`check_floor_list` in `tools/doc_check.py` checks the commands between those
two markers against the steps that the floor section runs (`PL-5N7T`).
`bin/docket check` joined the section under `PL-PBP5`, with a check of
`docs/dead-ends.md` that `PL-8F5B` has since removed. That item found them
enforced by `make check` alone. `check_gate_parity` in
`tools/doc_check.py` now refuses that asymmetry in both directions. So this
list cannot fall behind the Makefile's again without the gate saying so. The
floor section runs ahead of the uv install rather than in a job of its own
(`PL-D551`). That is what keeps the no-virtualenv claim true, because at that
point no virtualenv exists. `contrast_check.py` was in the section too until
`PL-L17Q`, and it is deliberately not there now, for the input-versus-dependency
reason given above. Running at the floor decides syntax, imports and runtime
behavior at once, with no list to keep current. A fourth test checks that
section's pinned version against `requires-python`. So raising the floor cannot
leave CI exercising an interpreter that the project no longer supports. The
approximations stay because they name the offending file and import, they run
before a push, and they cover what those commands never do.

## Wired hooks (`.claude/hooks/`)

`.claude/settings.json` wires five scripts as hooks. They live in
`.claude/hooks/`, not in `tools/`, and the reason is a guard rather than
tidiness. `.claude` is a *protected directory* in Claude Code's own list, so a
write to anything under it is never approved automatically. The write prompts
for approval, or in auto mode it goes to the classifier ([protected
paths](https://code.claude.com/docs/en/permission-modes#protected-paths), read
2026-09-05). A `permissions.allow` entry cannot lift that requirement, because
the safety check runs before allow rules are evaluated. So the directory is the
guard, and a hook put anywhere else is silently left outside it.
`stop_hook_patch.py` sat in `tools/` until `PL-W4H9`. That is exactly the gap
the item names: a script that rewrites another hook, editable without review.
`docket-digest.sh` and `webfetch-quote-note.sh` are documented where their
behavior is, in their own headers. So are the two git hooks in
`.claude/hooks/git/`, which `stop_hook_patch.py` installs rather than
`.claude/settings.json` wiring them.

Every other check on a tool call starts at `guard.sh` (`PL-9KSJ`).
`.claude/settings.json` wires it once for each set of tools, with the name of a
group: `pre-edit`, `pre-bash`, `pre-mcp` or `post-bash`. `guard.sh` starts
`guard.py` with the call on standard input, and `guard.py` runs every guard of
the group on it from one Python start. `GROUPS` in `guard.py` lists each
group's guards and the module that holds each rule. Seven of those modules
sit beside it: `floor_interpreter_guard.py`, `gate_status_guard.py`,
`detached_run_guard.py`, `gh_write_guard.py`, `push_check_guard.py`,
`docket_branch_guard.py` and `owner_ask_guard.py`. The other two are `tools/regex_check.py` and
`tools/email_screen.py`. The linter, the type checker and the
one-source-of-truth check read all of them (`PL-S3TF`). The call arrives on
standard input because an environment variable carried it before, and Linux
refuses one past 128 KiB, so a long heredoc switched the guards off
(`PL-B5K1`).

A guard that crashes, or runs past its deadline in `GROUPS`, lets the call
through, and `guard.py` adds a note that names the guard and the error. Each
guard used to fail in silence, so a broken guard looked like one that had
checked the call and found nothing wrong (`PL-9KSJ`). One guard refuses
instead. When the gh guard cannot judge a Bash call that names `gh`, that
call is refused (`PL-3986`). `guard.sh` gives the same note when `python3` is
missing or dies before `guard.py` decides.
`tests/unit/test_guard.py` fails any hook in `.claude/settings.json` that does
not start at `guard.sh`, unless the test names the hook with its reason.

A guard may rewrite a call instead of refusing it. The owner-ask guard adds the
recorded question to a thread's message about a pull request that waits on the
owner's read (`PL-X4MD`). `hook_input.output` sends a rewrite as
`updatedInput` with `permissionDecision: "allow"`, and only where no guard
refuses the call. Where two guards rewrite one call, it goes out unchanged
with a note, since neither rewrite saw the other's.

Three Python files in the directory hold no rule of their own.
`hook_input.py` reads the payload and builds every refusal, as the next
paragraph says. `thread_hooks.py` copies the repository's
hooks into a Projects thread, whose own settings it is wired in, and its header
says how. `shell_split.py` is the third. The Bash guards import it to find
where one shell command ends (`PL-PVW2`). The parsing itself is done by
docket's `subprojects/docket/src/docket/shell.py`, which `shell_split.py` finds
from its own location. It is the one lexer that docket and the guards share
(`PL-JNYL`). Docket also decides which word of a git call is its command.
`push_check_guard.py` reads
`subprojects/docket/src/docket/gitargv.py`, the same table that `docket.vcs`
reads. Once the push guard has found a push, it reads the default base and
git's results through `docket.vcs` (`PL-ZXCN`). So the code that decides what
the guards refuse lies outside the protected directory, and an edit to it is
approved like any other edit. A pull request that changes this code is armed
to merge on green, as one that changes `.claude/hooks/` is. Both follow the
owner's rule of 2026-10-12 that workflow items need no merge confirmation
(`PL-KPM2`).

Every Python-backed guard refuses through `hook_input.deny`, in
`.claude/hooks/hook_input.py`, which also appends one line to a log on the
machine: the time, the session id, the guard's name and the rule that refused,
never the command (`PL-SG93`). The email guard refuses through `screen` in
`tools/email_screen.py`, which calls `deny` too, and
`tests/unit/test_hook_blocks.py` fails any other Python file that builds a
refusal of its own (`PL-HHKC`). The two git hooks cannot answer Claude Code,
so each refuses by its exit status and logs through
`python3 .claude/hooks/hook_input.py --log`, and the screen of a push's
commits logs through `log_refusal`, as `deny` does. `bin/docket record` runs `tools/hook_blocks.py copy` as
`docket.toml`'s `record_command`, which copies the lines the repository lacks
into `docs/hook-blocks/<branch>.tsv`. `python3 tools/hook_blocks.py count`
prints each guard's refusals from those files, which is what a keep, simplify
or retire verdict on a guard is read from.

`.claude/hooks/stop_hook_patch.py` is the one hook here that is not a check and
does not run under `make check`. It is wired as a SessionStart hook. It edits a
file that this repository does not own: `~/.claude/stop-hook-git-check.sh`. A
cloud container writes that file at start and runs it at every `Stop`. That
Stop hook counts unpushed commits against `origin/<branch>` whenever that ref
*resolves locally*. So after a branch is merged, its surviving tracking ref
makes the Stop hook demand a push. That push would recreate a dead branch
identical to `main`. The corrected check counts the commits that no remote ref
holds instead. The correction is a hook rather than a patch the project owner
applies, because the file is not theirs to change. A container rewrites the
file at every start. The user settings on the owner's own machine never reach a cloud session. An
environment setup script runs before Claude Code launches, and it is skipped
once the environment cache exists. The patch script matches one whole line,
and it rewrites nothing if that line is absent or appears twice. So an
upstream change produces a clean miss that reports itself, rather than a
partial edit to a script that every stop executes. `PL-WW08` carries the
diagnosis and the measurements.

The SessionStart hook does a second thing for the same reason, and the two are
one job. Counting the commits that no remote ref holds only works if this
checkout *has* such refs. The harness provisions the clone by fetching only the
default branch, at depth 50 (`PL-2H0K`). So `remote.origin.fetch` names only
the default branch, and `git push` never writes
`refs/remotes/origin/<branch>`. Every commit on a pushed branch then appears
unpushed, however many times it has been pushed. The hook widens that refspec.
This repairs the clone rather than the test. It also keeps the stop check
offline, instead of trading it for a network call at every `Stop`. The hook
only ever widens the refspec, and it neither fetches nor prunes. So it cannot
destroy a ref that `bin/docket stranded` needs. `PL-3SGR` and `PL-483K` are
the two reproductions.

The third thing it does is install the git hooks in `.claude/hooks/git/` into
the clone's hooks directory (`PL-1ZZ0`). `reference-transaction` refuses a
session's command that would delete a remote-tracking ref, and `pre-push`
refuses a session's push that deletes a branch on the remote or carries an
email address in its new commits. Each checks what git is about to do, so the
spelling of the command does not matter. A hook of the same name that this
repository did not write is left in place, and the session is told it is
unguarded. `git push --no-verify` skips `pre-push`, so the push guard refuses
a session's push that carries it. A work-in-progress push that should skip the
push guard's checks is written `PUSH_CHECKS=skip git push`, and `pre-push`
still screens it (`PL-5R11`).

## Third-party text (`tests/unit/markdown-specs/`)

The CommonMark 0.31.2 specification and cmark-gfm's GitHub Flavored Markdown
0.29 specification are vendored unmodified. Each file is named for the release
tag it was fetched at. They are here because
`tests/unit/test_inline_reference.py` uses their examples as a corpus. The test
checks that the inline Markdown parsing in `tools/doc_check.py` agrees with
markdown-it-py on every example in that corpus. It also checks each file against the SHA-256
of what that tag published (`PL-R417`).
`subprojects/docket/tests/test_markdown_reference.py` checks that
`docket.markdown.emphasis` and `docket.release.code_spans` agree with
markdown-it-py on the same examples (`PL-47NJ`, `PL-T3GW`). Both specifications are
licensed CC-BY-SA 4.0. Each file's front matter states this, with the
licence's address. The licence lets a copy be shared whole, unmodified, with
its notices kept (§ 2(a)(1), § 3(a)(1)). It attaches its ShareAlike condition
only to an adaptation (§ 3(b)), and these copies are not adaptations. So the
repository's Apache-2.0 licence does not apply to them, and their licence does
not apply to the repository
(https://creativecommons.org/licenses/by-sa/4.0/legalcode.en, read
2026-10-10).

