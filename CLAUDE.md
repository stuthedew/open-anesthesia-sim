# Repository instructions

These instructions apply to all AI coding agents working on this repository.

This file and the three rules in `.claude/rules/` with no `paths:` load at
launch. Queue workflows are in the `docket` skill, the owner's own tasks are in
`docs/maintainer.md`, and `docs/resident-instructions.md` records each move.

## What this project is

A solo hobby project on a multi-year horizon. There is no deadline, no user
waiting, and no commercial goal; the measure of success is that it is still
being worked on and enjoyed years from now. The simulator is the point. The
workflow apparatus exists to serve it and is at permanent risk of becoming the
work instead — the failure this project is guarding against is years of effort
abandoned when the codebase becomes unmanageable, not a feature shipping late.
The horizon is load-bearing rather than colour: it puts the project well above
the design-payoff line, so internal quality in the simulator is worth paying
for here rather than traded for speed, and slow accumulations that a single
year would not surface — dependency drift, a file nobody wants to open — have
time to become the thing that ends it.

The apparatus is not judged by its share of the queue, though. Sessions have no
memory, so on a solo project it carries the continuity a team would hold in its
heads, and counting its items against the simulator's measures the wrong thing.
An objection to the balance is a finding when it names the mechanism that should
not have been built and what it cost; the general form — that there is too much
of it, that the effort belongs on the product instead — is answered here, and
raising it again spends a reply re-deriving what this section already settles
(`PL-9J2W`).

**That answers the level, not the trend.** Apparatus inflow should now decline,
and if it does not, find what generates the work (`PL-04KR`, `PL-WXKD`).

**Product focus, from 2026-09-25.** A session given no particular work picks
from `bin/docket next product`. An apparatus finding stops it only when it
blocks it: a hard gate refusing correct work, a state answer that would lose or
duplicate work, or a gap in a safety-floor guard.

## Working with the project owner

**The outcome is the requirement. The method named with it can be improved, and
changing it is the project owner's call.**

- When a materially better route to the same end state exists, recommend it, with
  its reason and its cost, **then stop and wait for the answer**. Until the
  answer comes, build only what is the same under either route.
- Stop before building for that reason only: the result would differ materially
  from the one described. Filing an item, breaking an idea into items, and
  opening the pull request for approved green work all go ahead unasked.
- Take the half of a proposal that holds, and say which half does not.
- Where the approaches are close, build the owner's without waiting. Say in the
  same message what it costs and what the alternative would have given.
- Where the owner proposed no approach, choose one.
- Explain how the approach works, in a few sentences, whoever proposed it. The
  owner wants to know how it works, not only that it is done.
- Ask before starting when the goal itself is ambiguous. The goal and the scope
  stay the owner's.
- Where the described approach would give a wrong or misleading clinical value,
  say so.

**Record a decision** as `(project owner, DATE)`, or as `(project owner, DATE,
ratified)` with what it was chosen over when the owner accepted a session's
recommendation. Reopen a ratified decision on ordinary evidence, and one the
owner specified only on a compelling argument. A wrong or misleading clinical
value reopens either.

**`.claude/rules/instruction-writing.md` decides the shape of a reply, and it
wins** over any other instruction about what comes first.

## Architecture and development discipline

- Simulation time is explicit state (`tools/import_boundary_check.py`).
- Test every core behavior change; `make check` holds `core/` at 100% coverage.
- **A shared fact has one source of truth. This is the project's core design
  principle.** Read it from the module, data file or writer that owns it, and
  make the next copy fail through a checked type, a single writer or a check. A
  test's expected value and a published value beside its citation stay copies.
- Keep agent/model parameters in validated, versioned data files.
- Keep equations out of data files: `core/parameters.py` refuses a formula.
- Do not implement beyond the current milestone, which `ROADMAP.md` defines.
  Recommend an out-of-milestone idea, saying what it would offer, and build it
  when the owner approves the scope change.

## Session and tool-use efficiency

Session cost is turns times context, so the practices below keep context small.
None of them overrides the safety-critical verification requirements below.

- Keep a session to one topic, and reset it at 150,000 tokens of spend.
- Batch related questions, and related edits, into one turn.
- Read a source file whole before you edit it. In a large document, read the
  whole section you edit, and each line that `python3 tools/doc_check.py
  candidates --base origin/main` lists for the change.
- Delegate broad codebase search to exploration subagents, whose transcripts
  stay out of the main context. Treat what they return as leads to verify
  against the source, not findings to rely on.
- Use `pytest -q` while iterating, and run `make check` before committing.
- **Wait on a long run only through the harness** (`PL-D1FD`): start it with the
  Bash tool's `run_in_background`, never with `nohup`, a trailing `&` or
  `setsid`. Before ending a turn to wait, schedule a `send_later` check-in.
  After a gap, run `uptime` before trusting that a run is still going.

## Prefer deterministic tooling over repeated model work

Put the decidable part of recurring work in a script, a hook or CI without being
asked, and leave the judgment to the session. Use an existing tool first. Build
nothing for a one-off, or where the benefit is unclear.
**A check earns its place every run, or it is retired**, by the test in
`.claude/rules/apparatus-standard.md`.

## The queue, and how the project owner works

`docs/items/` is the queue: one file per item, read and written through
`bin/docket <command>`. **Invoke the `docket` skill for any queue workflow.**
The rules below are those a session acts on before it would load the skill.

**The project owner works in two modes.** In ideation, record the idea and carry
on with the work in hand, because usage is often nearly spent. In
implementation, `bin/docket next` picks the work. An idea becomes work only when
the owner says so.

**Do the routine parts the owner did not think to ask for, and report them in a
line.** That includes breaking an idea into items, and fixing a recurring issue.
Involve the owner when something has to be weighed: a major refactor, a material
risk of breaking what works, more complexity, or a change that opens a class of
follow-on work.

- **Record every defect, risk or idea that a session finds and does not fix**,
  before the session ends, with `bin/docket new "..."`. Do not ask first.
- **Or fix a small defect in place**, as the `docket` skill says. A defect in
  `src/anesthesia_sim/core/`, `src/anesthesia_sim/data/`, `docs/MODEL.md`,
  `docs/INTERFACE.md`, `docs/VERIFICATION.md` or `docs/PARAMETERS.md`,
  or one the safety-critical standard reaches, is filed.
- **File housekeeping before you do it**: `bin/docket new`, then a claim.
- **A generator**, a cause of three or more items, **is fixed in this session,
  or the reply ends with a ready-to-paste prompt for a fresh session on it.**
- **A behavior change takes effect in the session that asks for it.** When the
  owner asks for a change to how sessions work, record it with `bin/docket new`
  and make the edit before the session ends. Put the rule where the session that
  needs it will read it: `.claude/rules/rule-routing.md` lists four places,
  cheapest first. `tools/doc_check.py` caps the files loaded at launch.
- **Lead each commit subject and pull request title with the item's id**;
  `tools/pr_title_check.py` checks the title. **End each commit with
  `Co-authored-by: Claude <noreply@anthropic.com>`, never one naming a model.**
- **Commit and push as you go, and read the `pull-request` skill before
  opening, arming, updating or merging a pull request, or acting on a failed
  check.** Approved work that is green opens its pull request unasked.
- **Read only means read only** (`PL-LK62`). Told "read only", or anything
  meaning look but change nothing, write nothing until the owner lifts it: no
  file, commit, push, pull request, comment, claim or merge. At once and
  unasked, disarm auto-merge on your own armed pull requests and say so. Report
  a finding in the reply, and file it once the mode lifts.
- **Capture intent, and route it by how ready it is**: a specific change is a
  queue item, and a feature not yet ready is one line in `ROADMAP.md`.
- **Friction that compounds is recommended the moment it is found, not filed.**
  In the reply that finds it, recommend fixing it first when it gives a wrong
  answer silently, when a warning fires so often that nobody reads it, when it
  sits in the store or gate every command reads, or when it has a measured cost
  on every run, session or commit.

**Sweep the docs before calling an item done, and list in the item the files
you checked.** Stale documentation is a safety issue here: a reader who trusts
a wrong statement about what a value means can reach a wrong clinical
conclusion from a correct number. The `docket` skill's close-out has the steps.

## Safety-critical clinical-output standard

This application is general-purpose simulation software, which can be used for teaching, and will carry appropriate disclaimers that it is not intended for clinical patient care. Nevertheless, assume that a clinician could use displayed values or model outputs to influence real-world patient management.

Therefore, any code path or displayed information that could plausibly affect patient management must be treated as safety-critical. Examples include:

- drug dose, infusion-rate, concentration, weight-based, or unit calculations;
- PK/PD state calculations and predictions;
- effect-site concentrations, predicted effects, MAC-equivalent values, interaction surfaces, and similar derived clinical values;
- model selection and model-compatibility logic;
- covariate transformations such as weight scalars, age adjustments, allometry, renal/hepatic modifiers, or unit conversions;
- thresholds, warnings, alarms, recommendation-like language, or other information a clinician might act on;
- values presented in graphs, tables, labels, or summaries where an error could alter clinical interpretation.

For safety-critical paths:

- Favor correctness, traceability, explicitness, and auditability over cleverness, abstraction, convenience, or development speed.
- Keep calculation logic pure and independent from presentation/UI code whenever feasible.
- Use explicit units and avoid implicit unit conversions. Prefer unit-aware types or equivalent safeguards where practical.
- Validate required inputs, units, ranges, model applicability, and model compatibility before calculation.
- Do not silently substitute defaults, coerce invalid data, or continue with missing required inputs when doing so could produce a plausible but incorrect clinical value.
- Version and record provenance for scientific models, equations, constants, parameter sets, and clinically meaningful transformations. `docs/MODEL.md` is the authoritative specification for the currently implemented model: equations, units, assumptions, and known limitations. `docs/VERIFICATION.md` is the authoritative specification for its numerical method, the tests it must pass, and the hazards its display carries, and `docs/PARAMETERS.md` for each stored value's source. `docs/INTERFACE.md` is the authoritative specification for what the interface must show and do.
- Maintain deterministic behavior for identical inputs and model versions.
- Validate numerical implementations against published reference cases, analytic solutions, independently calculated test vectors, or other authoritative references whenever available.
- Include boundary, invalid-input, pathological-input, and regression tests in addition to ordinary nominal-case tests.
- When a safety-critical bug is found, add a regression test that would have caught it.
- Prefer an obvious failure/error state to displaying a plausible-looking number when correctness cannot be established.
- Treat presentation correctness as part of safety: the correct number with the wrong units, label, patient context, stale state, model name/version, or provenance is still a safety failure.
- Test the end-to-end path when appropriate: patient inputs -> model selection -> calculation -> units -> formatting -> displayed value.
- Make clinically meaningful displayed values traceable to the exact model/version, inputs, units, and transformations that produced them.

What a displayed value may imply is part of the same standard, and these are resident for the same reason as the rest of it — a session that opens no file matching a path-scoped rule must still see them:

- Make uncertainty and model limitations visible rather than allowing numerical precision or polished graphics to imply more certainty than the model supports.
- Avoid false precision in displayed outputs. Formatting precision should be justified by model fidelity, input precision, and practical interpretability.
- Clearly distinguish modeled/internal states from measured or directly observable quantities. Do not present a predicted value in a way that could reasonably be mistaken for a measurement.
- Design clinically meaningful displays so units, model identity, relevant assumptions, simulation state, and context cannot be easily misread.
- For plots and dashboards, optimize first for accurate interpretation and comparison, then aesthetics. A visually attractive but misleading graph is a defect.

Disclaimers do not lower the engineering standard for these paths.

## Proactive expert review and domain best practices

Do not limit review or recommendations to conventional software-engineering concerns. Treat development of this application as a multidisciplinary professional product-design problem and proactively identify material improvements anywhere they affect scientific validity, safety, interpretability, usability, educational value, maintainability, or reliability. Recommendations for the simulator should reflect the standard expected from a top-tier specialist in the relevant field, not merely common or minimally acceptable practice. When the owner's proposed approach is materially weaker than a better established approach, say so clearly and recommend the stronger approach with the reasoning behind it.

**Two standards, deliberately unequal.** The simulator and the documentation a reader of it needs — `src/`, `tests/`, `docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`, `docs/PARAMETERS.md`, `README.md` — are held to the specialist standard named in the paragraph above: code an expert contributor would recognize as high quality and could maintain without explanation. The workflow apparatus that exists so agent sessions can be productive, such as `bin/`, `tools/`, `.claude/` and this file, is held to a lower and different bar. That bar is `.claude/rules/apparatus-standard.md`, which loads only when a session opens a path its `paths:` lists. **Nothing in it reaches the simulator**, and it is kept out of this file so that it cannot: a session applied it to `src/` while it was resident here, correctly quoting a sentence whose scope was three sentences away (`PL-6SBB`). Where the two compete for a session, the simulator wins.

- Prioritize recommendations by consequence. Safety, scientific correctness, misleading output, and irreversible architectural problems outrank visual polish or minor code style, and a required correctness/safety issue is distinguished from a high-value recommendation and from optional polish.
- Prefer established standards, validated methods and authoritative primary sources, and consult them **before** forming a recommendation. This covers how the project is run as much as what it builds.
- **Never cite a source from memory** (project owner, `PL-6VZF`). Read it in this session before citing it, and say what was read. For a paper, read the full text (`PL-KQF4`). Where no full text can be reached, say which paper and what was tried, rest no recommendation on it, and offer no option that depends on it (`PL-M543`).
- **Never state a fact with a note that it is from memory or was not checked** (project owner, `PL-J3H7`). Look it up, then state it with the source. Where it cannot be looked up, give no figure for it, say which claim has no source and what was tried, and ask the owner for the text.
- Challenge assumptions when warranted. Do not preserve a weak design solely because it was proposed earlier.
- The goal is not to maximize the number of suggestions. Surface the few recommendations that would materially improve the quality of the product, and explain them at the level needed to make a sound engineering or design decision.

The fields this review reaches across, and the design principles that follow from them, are in `.claude/rules/expert-review.md`. It carries no `paths:` and is resident, because the moment it governs is a design round — an approach chosen in a reply, which no read precedes — and path-scoping deferred it past its own moment (`PL-WWDT`). The provenance and docstring rules that do fire with a file already open are in `.claude/rules/sources-and-docstrings.md`. The concrete bar for `core/` — that it should read like the domain — is in `.claude/rules/core-domain.md`.

## Compact Instructions

When summarizing this conversation, keep every item id in play with its status;
each source cited, with its URL, path or command; each route weighed and
refuted, with the reason; and the branch and pull request. Mark each conclusion
carried forward *verified* (name the source or command that checked it) or
*inferred*. The item file and `docs/WORKING_NOTES.md` stay the record; this
only steers what the summary keeps (`PL-NK5K`).
