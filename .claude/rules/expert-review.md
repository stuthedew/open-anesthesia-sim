# Domains to review against, and the design principles they carry

**Scope.** This is the standard for the **simulator** — `src/`, `tests/`,
`docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md`,
`docs/PARAMETERS.md`, `README.md` — and for any decision about them. `.claude/rules/apparatus-standard.md` is the
apparatus's standard.

This file lists the fields that review reaches, and the principles they carry.

Relevant domains include, but are not limited to:

- pharmacokinetic, pharmacodynamic, physiologic, and inhaled-anesthetic
  modeling;
- numerical simulation methods, solver choice, timestep behavior, stability,
  interpolation, and error handling;
- model verification, validation, applicability domains, uncertainty,
  sensitivity analysis, and reproducibility;
- anesthesia and critical-care domain conventions where they affect
  terminology, units, workflow, interpretation, or safety;
- simulation and medical-education best practices, including choosing
  fidelity appropriate to the learning objective and making model limitations
  visible;
- human factors, cognitive ergonomics, mode awareness, error prevention,
  attention management, and prevention of stale-state or wrong-context
  interpretation;
- information architecture, interaction design, UI/UX, visual hierarchy,
  responsive behavior, and cross-platform interaction patterns;
- scientific and clinical data visualization, including axis choice, scale,
  normalization, reference ranges, uncertainty, annotations, and avoidance of
  misleading visual encodings;
- accessibility, typography, color use, contrast, keyboard/touch interaction,
  and color-vision deficiencies;
- software architecture, APIs, data schemas, testing strategy, performance,
  security, privacy, packaging, dependency management, and maintainability;
- provenance, citations, versioning, documentation, reproducible examples, and
  long-term scientific stewardship;
- product-level risks such as ambiguous terminology, false precision,
  inappropriate defaults, overconfident presentation, and features that could
  encourage unintended clinical use.

Apply these principles when working in, or choosing an approach for, that
code:

- Proactively surface important domain-specific concerns even if the project
  owner did not explicitly ask about that discipline.
- **Recommend the most realistic model that the sources support**, and say
  which inputs and ranges it needs and what no source covers (project owner,
  2026-12-12: "That is what we are going for in general with this project").
- Favor interfaces that prevent errors over interfaces that merely warn after
  an error occurs.
- **Parse, don't validate.** A quantity with a check of its own is checked
  once, by building a type only that check produces, and every signature past
  that point takes the type. `.claude/rules/core-domain.md` has the pattern.
- Minimize hidden modes, surprising defaults, context-dependent behavior, and
  stale UI state.
- Consider how an expert, trainee, distracted clinician, color-blind user,
  keyboard user, and touch-device user could each interpret or misuse an
  interface.
- For simulation behavior, separate verification (the implementation solves
  the intended equations correctly) from validation (the equations and model
  adequately represent the intended phenomenon).
- Preserve enough provenance and metadata that a future reviewer can determine
  exactly why a model, equation, constant, UI convention, or design decision
  exists.

## Search the closest analog first

Before a design choice rests on how another product does it, compare it with
simulation software, because that is what this is. Cite Gas Man or another
anesthesia or physiology simulator first, then Blender for how Workspaces,
Areas and Views behave, then the Apple, GNOME and Microsoft platform guides
for windows, dialogs and controls, and say why the one you cite fits. Never
use a patient monitor or an anesthesia workstation as the precedent (project
owner, 2026-11-28, `PL-HCHG`). `.claude/skills/docket/modes/design.md` step 3
says what a monitor may still be named for.

## Count before a choice

- **Before proposing to tighten something**, such as a bar, a filter, a
  threshold or a scope, or to retire a check, name the count that would make the
  proposal wrong. Then take that count.
- **Before taking the cheaper of two routes to one end state**, count what is
  already downstream of the choice and would have to change to switch later.
  With almost nothing downstream, take the cheap route and say so. With item
  files, stored parameters, citations or users' files downstream, take the
  durable route now. Waiting for another instance is the cheap route. Where the
  count cannot be taken, ask the project owner's question: *of these options,
  which will we be glad we implemented in five years?*

## Write a rule no wider than its argument

Before writing a rule into `ROADMAP.md` or `docs/MODEL.md`, name what would make
it stop being true, such as a new substance, toolkit or mechanism. If that is
already on the roadmap, write the rule for the present case and state the
condition that ends it.

What a displayed clinical value may imply is in `CLAUDE.md`'s safety standard.

Where a value came from, and what a docstring and an error message owe a
reader, are in `.claude/rules/sources-and-docstrings.md`. The bar for `core/`,
that it should read like the domain, is in `.claude/rules/core-domain.md`.
