# Architecture overview

This document describes how the code under `src/anesthesia_sim/` is organized
and how data flows through it. It is a map for contributors, not a scientific
specification. To find where a change belongs, start at § "Where new code
belongs", the last chapter.
§ "Layering" says what an Area, a View and a Workspace are.
For the equations and units, see [`docs/MODEL.md`](MODEL.md). For each stored
value's source, see `docs/PARAMETERS.md` § "Parameter provenance". For the
numerical method, see `docs/VERIFICATION.md` § "Numerical method". For version
history and milestones, see [`ROADMAP.md`](../ROADMAP.md). For the origin of the interface's area and
workspace model, see [`docs/interface-provenance.md`](interface-provenance.md).
That document says which parts of Blender were studied, under which license
rules, and what this project deliberately does differently.

## Layering

The codebase is split into four independent layers. The direction of imports
enforces the split, and the import check (`tools/import_boundary_check.py`)
verifies it at every `make check`. Never edit code to get around that check.

```text
data/  --loaded by-->  core/  --read by-->  app/
                                             ^
                    layout/  --read by-------+
```

- **`core/`** is the scientific simulation. It has no dependency on the UI
  toolkit, no wall-clock time, and no I/O beyond reading the packaged JSON
  files in `data/`. Every quantity it produces is deterministic for identical
  inputs.
- **`app/`** is the PySide6 user interface. It advances no part of the model.
  It reads immutable snapshots from `core/` through the controller
  (`app/controller.py`), and the chart also reads the states it plots through
  `SimulationController.drawn_window`. It derives a value only for display: a
  fraction as a percent or a MAC multiple, a drawn value in its axis unit, the
  F_A/F_I ratio, and the liquid agent used as a cost at the user's price.
  Each of these sits in a module that loads no toolkit and has its own tests:
  `app/formatting.py`, `app/chart_frame.py`, `app/wash_in.py` and
  `app/agent_cost.py`. `app/compartment_schematic.py` computes each
  container's fill and each compartment's share of the agent held, and
  `tests/unit/test_compartment_schematic.py` tests it. `app/` forwards user
  input back as setter calls.
- **`layout/`** is the area layout as a value. A window is divided into
  **Areas**, and each Area holds one **View**: a widget such as a chart or the
  setting controls. Any View can occupy any Area. A **Workspace** is a named
  layout, holding each View's saved state and the run it is pinned to. A
  pinned Workspace's Views of the runs draw that run alone, and the tabs
  above the Areas switch between Workspaces. `layout/` records which View occupies which part
  of each window, and it provides the operations a user performs on the
  layout (`PL-C842`, `PL-1FT6`).

  `layout/` imports no toolkit, so every operation is tested without a
  `QApplication`. The only part of `core/` that it reads is
  `core/checked_number.py`, for the way that module names a refused value. In
  `layout/`, only the store (`store.py`) writes outside the tree. It writes the
  user's saved Workspaces, as § "User state: the saved Workspaces" describes.
  The one list of the View kinds that a layout may name is
  `app/view_registry.py` (`PL-R1WQ`), because the `layout/` package holds no
  such list.
- **`data/`** holds the cited parameter files that `core/` reads, and the
  shipped Workspaces, which `layout/` reads. § "Data files (`data/`)" describes
  both.

Three rules rest on this layering. The first is that simulation code stays
independent of the UI toolkit. This section states that rule, and the import
check enforces it (`PL-ZYHX`). The second is that no simulation calculation
belongs in a UI callback. `.claude/rules/ui-calculations.md` states that rule,
and it loads with every file under `app/`. The third is that model parameters
live in validated, versioned data files and never as executable code.
`CLAUDE.md` § "Architecture and development discipline" states that rule, and
the parameter loader rejects a formula where a number is expected
(§ "Data files (`data/`)").

**What the import check rejects.** Under `core/`, it rejects `PySide6`,
`pyqtgraph`, `numpy` and any import of `app/`. Under `layout/`, it rejects
`PySide6`, `pyqtgraph` and any import of `app/`. Anywhere under `src/`, it
rejects the former dependencies `flet` and `flet-charts`. § "Dependencies" says
why each declared package is present. The check also enforces other
boundaries, such as keeping the wall clock out of `core/`. The full list, each
boundary with its reason, is `BOUNDARIES` in `tools/import_boundary_check.py`.

## Package map

A script (`tools/doc_check.py`) checks this map against the tree on disk. A
module added without a line in the map fails `make check`, and so does a line
left behind after its module is deleted.

```text
src/anesthesia_sim/
├── user_files.py        # the atomic write of a user's file, shared by the Workspaces and the preferences stores (§ "User state: the saved Workspaces", PL-93B3)
├── app_metadata.py      # app name, bundle id, and the version the header shows: the installed distribution's version, plus the commit where the running code is not a clean checkout of the released tag, because between two releases every build otherwise displays the same string and a fix confirmed by eye cannot be told from the code it replaced
├── core/                # scientific simulation — no toolkit dependency
│   ├── validation.py              # shared input-validation guards (raise SimulationConfigurationError; a value that is not a number at all is a TypeError, as for every checked type)
│   ├── checked_number.py          # what a checked type, and the three sign-and-finiteness guards in validation.py, are built from: an int or a float and nothing else, never a value built as another checked quantity, with minus zero held as zero; the bases every checked number and checked tuple share; and how a refusal names a value
│   ├── checked_record.py          # how a record in core/ is saved by a pickle or a copy, as its field values by name, and rebuilt through its checks: restored_through_checks for a dataclass, require_state_by_name for a record that rebuilds itself
│   ├── concentration.py           # fraction vs percent: the two forms, and the only crossing
│   ├── units.py                   # seconds, minutes, hours, milliseconds, and liters to milliliters and cubic meters: the factors between them, each written once
│   ├── supported_ranges.py        # the declared domain: FreshGasFlow, AlveolarVentilation and CardiacOutput, which cannot hold a flow outside it, CaseInstant, which cannot hold an instant outside the run length, StepCount, a whole nonnegative count, and the guards that refuse a run outside it
│   ├── simulation_step.py         # the run's step, one second, written once (SIMULATION_STEP_S)
│   ├── numerical_envelope.py      # where core's arithmetic is shown correct: CompartmentVolume and PartitionCoefficient, which cannot hold a volume or a coefficient outside it, and the one place the tissue:blood quotient is formed
│   ├── blood_flow.py              # a tissue group's perfusion fraction and its blood flow: PerfusionFraction, which cannot hold a fraction of 0 or less or a fraction above 1, and BloodFlow, which is built only as a PerfusionFraction of a CardiacOutput
│   ├── agent_amount.py            # an amount of agent and a change in one: AgentAmount, which cannot hold a negative or non-finite amount, and AgentChange, which cannot hold a non-finite change
│   ├── agent_capacity.py          # how much agent a compartment holds at one atmosphere: AgentCapacity, which is built only from the compartment's volume and its partition coefficient, 1 for a gas phase; and the guards that hold each compartment's amount within its capacity
│   ├── rounding.py                # how far a computed value can be from the exact one: the bound for one propagator, for one step and for a run of n steps, and each fixed allowance that a comparison in core/ or app/ reads (PL-GJ1W)
│   ├── exceptions.py              # exception hierarchy; every core failure is inside it
│   ├── parameters.py              # load + validate agent/patient/machine JSON data
│   ├── liquid_agent.py            # the 20 °C reference condition's molar volume, LiquidDensity, and the conversion of an amount of vapor into the milliliters of liquid agent it came from (PL-KZ99); the vapor-to-liquid ratio is a VapourPerLiquid and the result a LiquidVolume, each a checked type
│   ├── circuit.py                 # breathing circuit compartment
│   ├── alveolar.py                # alveolar gas compartment
│   ├── blood.py                   # venous blood compartment
│   ├── tissue.py                  # one perfusion-limited tissue group
│   ├── exponential_approach.py    # the first-order approach to a held input, each compartment's own closed-form step in the advance methods of blood.py, tissue.py and circuit.py; not how a run advances, which is AgentUptakeSystem.advance alone: formed from the value held for a step closing up to half the gap and from the equilibrium beyond, exact at zero flow and at a full approach; an amount advances over a TimeConstant, which is inf where nothing flows, and the circuit's fraction over a TimeConstantsElapsed
│   ├── patient.py                 # PatientCompartments: VRG + muscle + fat + venous blood
│   ├── mac.py                     # the MAC a run divides by: mac_for_patient builds a PatientMac, the MAC and the age it is for, from the agent and the patient; the agent's MAC at age 40 for the reference adult (PL-LBVN)
│   ├── governing_equations.py     # MODEL.md's balance equations as one system matrix
│   ├── matrix_exponential.py      # exp(A dt) for a compartment system; no physiology in it
│   ├── uptake_system.py      # couples circuit + alveoli + patient; AgentUptakeSystem.advance is a run's step, one exact propagation of the whole system
│   ├── run_definition.py               # a run's settings over time, as stretches; it computes no state
│   ├── prediction.py              # predicted_states and predicted_states_at: the preview's states past the reach
│   ├── agent_simulation_validation.py  # mass-balance / agent-accounting tracker; the relative error and its limit are each a ShareOfAgentHandled, a checked type
│   ├── stored_states.py           # StoredStates: the state each step wrote, one per whole second of a run
│   └── simulation.py              # SimulationState: explicit elapsed time (bounded) + AgentUptakeSystem + its StoredStates
├── app/                  # user interface - PySide6 and pyqtgraph since PL-25KS (ROADMAP.md § "Completed: v0.4.26 - the interface moves to Qt")
│   ├── controller.py               # SimulationController: run controls, read-only snapshots; ResumePoint and BranchedCase: where a branch opened, and the trunk it belongs to
│   ├── run_series.py               # the vocabulary a run's drawn values are addressed by, and the window one frame reads them from: RecordedQuantity, RecordedSeries, DrawnWindow; toolkit-independent
│   ├── unconditional_set.py        # docs/INTERFACE.md's unconditional set as data: UnconditionalValue, its tiers, SubstanceInstance and INHALED_AGENT, read by the region that holds it (PL-NWTM); window_region, what each top-level window's region owes (PL-W54S); toolkit-independent
│   ├── control_record.py           # what a run's settings are addressed by and the change a run records: ControlInput, CONTROL_INPUT_DISPLAY_UNITS and CONTROL_INPUT_UNITS, control_value (which settings field holds each control's value, PL-000W), ControlChange; toolkit-independent
│   ├── display_units.py            # DisplayUnit: each unit the interface states, with its recorded spelling, the label beside a value and its chart axis title, so the record, the panel, the formatters and the chart read one member (PL-G84G); toolkit-independent
│   ├── failures.py                 # FailureKind, the kind of failure an exception reports, which picks the halt banner's plain words, and the failure log a launch keeps in the user's data directory; toolkit-independent (PL-TWZY, PL-XWCH)
│   ├── bookmarks.py                # what a user marks a case at, held in two collections: TimeBookmark (an instant), MacTarget (a height on one compartment), BookmarkSet; toolkit-independent, and it detects a crossing between two readings it is handed (§ "What a branch is, and what it shares with its parent")
│   ├── branch_controls.py          # the words on the controls that open a branch, which the Branch View draws and the controller's refusals name; imports nothing
│   ├── simulation_view.py          # SimulationView on PySide6: what runs share - the unconditional region above the layout container, which refuses a run lacking a declared value, the compartment selection every View is shown, the chart frame a tick assembles for each window a chart View asks for (PL-L59K), the case's bookmark standings and branch offer, worked out once a tick and handed to every View of the case as values (PL-9YPR, PL-RF2S), the render tick, and the Workspaces: the tab strip over the Areas switches among them, and a pinned Workspace's Views of the runs draw its run alone while its Views of the case still show the case (PL-2KXB, PL-1D3Z), and Tab's order through all of these in reading order, set again after a draw that changed which widgets it holds (PL-B45W); no domain logic
│   ├── area_layout.py              # AreaLayout: the one module that builds QSplitters, every one from a layout.LayoutModel; a drag on a border becomes LayoutModel.resize and every splitter follows the new model (PL-W9P6), stopping in WARNING at an Area's least size, moving one border alone with Shift and undone by Escape; a border in the tab order moves one step per arrow key, and the Area menu's Resize entry gives one the focus (PL-M352); focus_order lists each Area's chooser and then its View's controls, in reading order (PL-B45W); a right-click on each Area's header opens an AreaMenu that splits, joins, swaps or closes it, and a corner drag splits or joins it, or with Ctrl swaps it, with a preview drawn over the Areas (PL-2KXB, PL-R5G4); each Area is an AreaFrame whose header holds a ViewChooser listing every registered kind, and a choice is LayoutModel.set_view (PL-50PZ); each Area's View is built by its registry entry's factory, saved when replaced, and drawn from each ViewTick (PL-TH35); an Area whose View kind is not registered, or whose factory fails, shows an AreaNotice instead (PL-R1WQ); no Area is drawn below its need, a View taller than its Area scrolls inside the Area's ViewScroll (PL-CBYS), and an Area that cannot be given its need shows the size it needs (PL-K285), and its header and pinned row stay at the top of its part in view while the page scrolls it (PL-DKQ5), as does an Area whose box is shorter than its View's legible height, the least in which the View shows its smallest part whole (PL-GWTR); load draws another Workspace from its layout and View state, and a pinned Workspace's run is named in the header of every Area that shows the runs, or stated absent in place of each View of the runs, while an Area showing a View of the case names no run (PL-2KXB, PL-1D3Z)
│   ├── workspace_tabs.py           # WorkspaceTabs: the Workspace tab strip above the Areas, drawn from a WorkspaceSet it does not own; shipped tabs first, a rule, then the user's own; each tab's menu entry worked out before it is shown, Delete and Reset asking first, and rename in place (PL-QW1Z, PL-2KXB); a Layout menu, opened by a right-click on the strip outside a tab, lists every Workspace and holds the current one's entries, and Ctrl+PgUp and Ctrl+PgDn step through them (PL-M352, PL-R5G4); the entries that save and restore Workspaces are in § "User state: the saved Workspaces" (PL-DWHG)
│   ├── view_contract.py            # the View contract every View implements: the View protocol, the ViewContext it is built from, the FrameRequest naming the window and width it draws, the ViewTick it is drawn from, which names every displayed run by its RunPresentation on a frame and on a halt alike, carries each chart's frame as drawn, kept or withheld, and carries no snapshot (PL-RF2S), and carries the case's marks and branch offer as a CasePresentation (PL-9YPR, PL-RF2S), the ViewScope each View declares, which says whether it shows the runs or the case (PL-1D3Z), ViewRequests for a change to shared state, to a named run's setting or for a frame, including the agent cost View's unit and the user's price for an agent (PL-B396, PL-1P15), PreferencesInForce, the user's preferences each tick shows every View (PL-B396), and the saved-state version check (PL-TH35)
│   ├── views.py                    # the shipped Views, each a QWidget satisfying view_contract.View: ConcentrationView, WashInView, ParameterControlsView, AccountingView (PL-TH35), BookmarksView and BranchView, the Views of the case, which each build their own panel and write it from the tick's CasePresentation (PL-9YPR, PL-RF2S), and CompartmentSchematicView, which shows one RunSchematic per displayed run (PL-RNYV), and AgentCostView, which shows one RunAgentCost per displayed run in the unit the user's preferences hold, with a selector that asks the dashboard to change it (PL-B396), the cost at the user's price, and the form that sets that price (PL-1P15); the four Views of a run build their own widget for each displayed run and write it whole from the run's RunPresentation on every tick, with a frame or without one (PL-RF2S); each chart View holds and saves its own time window and writes the lines that depend on it from its own frame (PL-L59K)
│   ├── view_registry.py            # the View registry: each View kind's tag, written once as a literal, its RegisteredView entry with the factory that builds it, and RETIRED_TAGS for a tag renamed or removed; REQUIRED_REACHABLE, the kinds a build fails on import without (PL-50PZ); the text of the missing-kind and failed-build notices (PL-R1WQ)
│   ├── run_view.py                 # one run's widgets, controller and handlers, and show_presentation, the one writer of those widgets; RunView, instantiated once per run (the seam PL-B9PY drew)
│   ├── run_presentation.py         # everything one run's panel shows at one moment, as one value: RunPresentation, built by drawn_run for a frame and by halted_run for a halt, with the compartment values kept or withheld together (PL-RF2S); toolkit-independent
│   ├── halt_gate.py                # halt_gate: every slot of RunView and SimulationView is called through it (§ "Failures and halts", PL-HJKN); toolkit-independent
│   ├── run_surfaces.py             # two of the widgets that draw one run's values in an Area, each built any number of times from nothing but the values it draws: ParameterControls and AccountingPanel (PL-9LNF); the Views build and write them (PL-RF2S); the third such widget, RunSchematic, is in qt_schematic.py, and the fourth, RunAgentCost, in qt_agent_cost.py
│   ├── qt_widgets.py               # PySide6 leaf widgets that decide nothing: MetricPanel, ReadoutRow, ParameterSlider, NoticeLabel, NewCaseDialog, BookmarksPanel, ForkPanel, initial_window_geometry
│   ├── formatting.py               # modeled value -> displayed string: a percent, and a multiple of the running agent's 1 MAC; and a figure the user typed read back as a decimal (entered_figure); toolkit-independent
│   ├── currency_code.py            # the rules for a currency: its code is three capital letters, which the preferences store and the cost formatters both read (PL-1P15), and its amounts show to its minor unit, which CLDR gives through Babel; the one module that imports Babel (PL-7R8S); toolkit-independent
│   ├── preferences.py              # the user's preferences.json: an AgentPrice per agent, the agent cost View's unit, and the axis top that every concentration chart and the schematic share (§ "User state: the user's preferences", PL-93B3, PL-7LZ7); toolkit-independent
│   ├── playback.py                 # playback rate -> the simulated time each tick owes a run, and the whole steps the run takes for it; toolkit-independent
│   ├── dashboard_frame.py          # what the dashboard claims about one run at one instant, as plain values: the status word, the notice and its precedence, the readouts and their glosses, the setting controls, the transport enablement, the accounting panel, the control-change list, the two bookmark listings, the captions, the new-case question, and the name and description a screen reader is given for each plot (PL-T9RB, PL-R1M6); toolkit-independent
│   ├── chart_frame.py              # what one frame of the plots at one time window draws, as plain values: the trace table, the window, the axes' ticks, the references, the marks, the wash-in stretches and the hover text; toolkit-independent
│   ├── compartment_schematic.py    # what each container of the compartment schematic is filled to and labeled with, from one snapshot: its fill on the chart's own scale, whether it is off that scale, its tension, its amount and its share of all the agent (PL-RNYV, PL-8PL4), and the name and description a screen reader is given for it (PL-R1M6); toolkit-independent
│   ├── compartment_selection.py    # CompartmentSelection: which compartments the chart draws, as a value the dashboard owns and the legend shows (PL-VN6M); held inside the compared cap, and a user's click over it drops the longest-standing; toolkit-independent
│   ├── agent_cost.py               # what the agent cost View shows for one run, from one snapshot: the delivered agent in milliliters of liquid equivalent and in liters of vapor, each with its unit named and a caption saying what it measures; converts only the delivered agent, reading the amount and the agent's ratio from one snapshot (PL-B396); the cost at the user's price, with the figures it multiplied and where the price came from, or why no cost is shown, all from one price record, and the price form's reading of what the user typed (PL-1P15); toolkit-independent
│   ├── qt_agent_cost.py            # RunAgentCost on Qt: one run's instant line, delivered amount and caption, in the unit its View sets (PL-B396), and its cost readout at the user's price (PL-1P15); computes no value
│   ├── qt_agent_price.py           # PriceEntry on Qt: the agent cost View's form for the user's price per agent, which asks the dashboard through ViewRequests.agent_price and shows why an entry was refused (PL-1P15), and RefusedEntriesDiscard, the View's offer to discard the refused entries of the preferences file (PL-7KXN)
│   ├── qt_schematic.py             # SchematicCanvas on Qt: one run's six containers in the readout row's order, the tissue groups drawn in parallel between an arterial and a venous line, each filled in its trace color to the reading's fill and labeled in text, with a bar under each label filled to the compartment's share of the agent, all six bars one length (PL-S79P, PL-8PL4); ContainerNames, the six compartments' names, each over its own container; and RunSchematic, the widget that adds the instant line, the run's name while compared, and the scale, off-scale and share captions (PL-RNYV), and whose heading of instant line, share caption and names stays at the top of the part in view as the Area scrolls (PL-3NGZ); the canvas paints a container, a label line or a share bar only while it is whole in view and clear of the heading, and states why the containers are hidden in their place (PL-GWTR); computes no value
│   ├── pinned_heading.py           # PinnedHeadingSection: a column of rows whose heading is laid over it and kept at the top of the column's part in view while the Area or the page scrolls, so no row is seen without its heading (PL-3NGZ), with its general label at the part's left edge; each Area's header and pinned row are one (PL-DKQ5), and so is each list of bookmarks (PL-3QSX); in_view, the part of a widget its ancestors leave in view and no heading around it covers; pin_on_scroll, which moves the headings after a box scrolls or its scroll range changes; clear_of_heading, the part of a row in view and not under the heading (PL-GWTR); scroll_clear_into_view, which scrolls a box to show a widget clear of the headings; slid, which tells the layout that a sideways scroll changed the width a heading is drawn at, so the layout checks each Area's box again (PL-WV2L)
│   ├── qt_chart.py                 # the concentration chart, the wash-in plot, the legend and the time base selector on pyqtgraph and Qt, moved per frame to match a chart_frame.ChartFrame, the legend showing a CompartmentSelection and the selector a time base it is handed; each chart says when it owes a frame at a wider width (PL-9LNF); declares no color and formats no value
│   ├── chart_time_base.py          # how wide the chart's window is and how it is ruled; toolkit-independent
│   ├── control_timeline.py         # recorded control changes -> the acts a user sees; toolkit-independent
│   ├── wash_in.py                  # F_A/F_I and the domain it holds on; toolkit-independent
│   ├── theme.py                    # every display token: palette, cited ISO 5360 agent colors, type sizes, spacing, dash patterns; toolkit-independent
│   ├── stylesheets.py              # every stylesheet a widget is given, composed from theme.py's tokens, so each visual decision is written once; toolkit-independent
│   ├── qt_style.py                 # InterfaceStyle: Qt's Fusion style with four control edges drawn over in MUTED at 3:1 (a scroll bar's handle, a check box's box, an entry's and a spin box's border), and the focus ring where Fusion marks the focus, which main() installs only where the platform's style is Fusion (PL-NVT4)
│   └── main.py                     # PySide6 entry point (§ "What a branch is, and what it shares with its parent" and the two User state chapters); the window opens maximized (PL-Z4K6) over a sized, centered normal geometry (PL-005)
├── layout/               # the area layout as a value: which View occupies which part of each window - no toolkit dependency (PL-C842, PL-1FT6)
│   ├── tree.py                     # the values a layout is built from - AreaId, ViewKind, Area, Split, Window - each refusing what could not be one, and the one form a tree takes
│   ├── sizing.py                   # how a layout is drawn in whole pixels: each Area held at its View's need, its siblings giving way, and which Areas are too small and held at their floor instead, a size that fits the header and the too-small notice at the width the Area is drawn at (PL-K285, PL-Y65Q, PL-16BG), and the greatest height a border drag can give an Area (largest_height, PL-GWTR); pure functions of a tree and an extent
│   ├── model.py                    # LayoutModel: every window's tree; split, join, resize, swap and set_view, each returning a new layout; the borders() line a drag moves
│   ├── serialization.py            # the layout, a Workspace and the set of them as JSON: each body, and the versioned documents - the set's is the file the application writes
│   ├── workspace.py                # Workspace and WorkspaceSet: a named layout with each View's saved state per Area and kind and the run it is pinned to, and the ordered set a user works in; removing the last Workspace is refused by the type (PL-WV9K)
│   ├── run_identity.py             # RunId, a run's identity as the session that placed it and its number there, and RunIdentities, the session's counter; what a run is called and what a Workspace pins (PL-7Z84)
│   ├── migrations.py               # SchemaVersion, a version checked once when it is read (PL-8JV2); LAYOUT_SCHEMA_VERSION, and the steps that read a set document an older build wrote, each one version; version 2 added each Workspace's pinned run, and the chain is checked at import (PL-SSQW Q5, PL-7Z84)
│   ├── store.py                    # WorkspaceStore: the user's workspaces.json - the atomic save on "Save as default", and what a launch does with a file that is missing, older, newer, invalid or unreadable, none of it silent (PL-SSQW)
│   ├── shipped.py                  # the shipped Workspaces read from data/workspaces/ by the same code that reads the user's file, one file per Workspace, held to the current schema_version (PL-KXTL)
│   └── exceptions.py               # what the package refuses, and what each refusal means to a caller
└── data/                 # versioned, cited parameter files, and the shipped Workspaces
    ├── agents/{sevoflurane,isoflurane,desflurane}.json
    ├── machines/reference_circle_system.json
    ├── patients/reference_adult.json
    └── workspaces/{default,induction,maintenance}.json
```

## Data files (`data/`)

`data/` holds versioned, schema-validated parameter files (JSON) with
citations. Every agent, patient and machine parameter that a shipped run uses
comes from one of these files. The conversion of vapor to liquid agent uses
physical constants and a 20 °C reference condition, which are defined in
`core/liquid_agent.py`. § "Where new code belongs" says how to add an agent,
patient or machine profile.

Each value belongs in exactly one of three directories of `data/`, by what it
describes:

- `data/agents/` for what the drug does.
- `data/patients/` for who is being anesthetized.
- `data/machines/` for the apparatus that delivers the drug, namely the
  breathing system's volume, the default fresh gas flow and, where a profile
  states one, the range of fresh gas flow that the machine can deliver.

Filing a machine parameter in a file under `data/patients/` would misstate where
it comes from (`PL-4YY1`).

When the code builds the compartments for an agent from the data files
(`AgentUptakeSystem.for_agent()`), it passes each value explicitly. Each value
that a data file states is a required argument of its compartment, with no
default, so `core/` holds no second copy of it (`PL-M85T`). One default is left.
When a machine file states no fresh gas flow, a run opens at the flow that
`core/circuit.py` defines (`TEACHING_DEFAULT_FRESH_GAS_FLOW_L_MIN`). A test keeps
that default equal to the flow in the shipped machine file
(`test_the_flow_default_matches_the_shipped_machine_file`). A value written only
in `core/` would be invisible to the check of where each value comes from
(`tools/doc_check.py`), which sees only constants in data files.

Each file holds a `schema_version`, an `id`, the parameter values, and a
`sources` array of citations. Each entry in `sources` has the fields `citation`,
`url`, `note` and the three below (`core.parameters.SourceReference`):

- `tier` is one of the three tiers that `docs/PARAMETERS.md` § "Source hierarchy"
  defines (`core.parameters.SOURCE_TIERS`).
- `adopted` says whether the file names the source as the authority for a value
  it stores, whatever the source's tier.
- `authority_for` lists the stored values for which the source is the
  authority, each named by the dotted key path that the provenance table uses.

A file that adopts no primary source carries a top-level `provenance_gap` that
says so.

The code that reads the files (`core/parameters.py`) rejects a file that:

- lacks a required field, or uses an unsupported schema version
  (`_validate_schema_version`).
- gives a `tier` outside the three tiers, or an `adopted` that is not a JSON
  boolean.
- gives an `authority_for` that is empty when `adopted` is true, or not empty
  when it is false.
- names in `authority_for` something that is not one of the file's stored
  values, or names a stored value twice.
- holds a value outside its validated range, such as a non-positive volume, or
  tissue perfusion fractions that do not sum to 1
  (`require_perfusion_fractions_sum_to_one`).
- gives a formula where a number is expected, which the typed payloads in
  `core/parameters.py` reject.
- carries a key that the schema does not declare, such as a field whose name
  gives another unit. This includes a key inside a nested object, such as
  `tissue_gas_partition_coefficients` or a `sources` entry.
- declares an `id` other than the agent or machine id it was loaded for
  (`load_agent_parameters`, `load_machine_parameters`).

Every payload model inherits `_StrictPayload`, which forbids an undeclared key
rather than silently discarding it, so the schemas are strict at every nesting
level. As a result, a data file cannot document one model while the app runs
another.

A script reads every `authority_for` and prints the source and tier behind each
stored value, file by file and in total (`python3 tools/source_tier_counts.py`).
Its output gives the counts that `docs/PARAMETERS.md` states, but the script does not
check them. It never blocks a change, by the project owner's decision
recorded on `PL-9LXK`.

`data/workspaces/` holds the shipped Workspaces. These are layout rather than
parameters: `layout/shipped.py` reads them, and nothing in `core/` does, so
nothing above in this chapter applies to them. § "User state: the saved
Workspaces" describes the shipped set.

## Data flow

**Startup / parameter loading**, in `SimulationController._build_state()`:

```text
data/agents/<agent_id>.json                 ──┐
data/patients/reference_adult.json          ──┤
data/machines/reference_circle_system.json  ──┴─> core/parameters.py
                                        (parse + validate schema, units, ranges)
                                        │
                                        ▼
                      AgentUptakeSystem.for_agent(agent_id)
                          (circuit + alveoli + patient compartments)
                                        │
                                        ▼
                              SimulationState (adds elapsed_s)
                                        │
                                        ▼
                            app/controller.SimulationController
```

`core/parameters.py` is the only module that reads the JSON files, which it
does through `importlib.resources`. It checks each file before it constructs
`AgentParameters` / `ReferenceAdultParameters` /
`BreathingCircuitParameters`, and § "Data files (`data/`)" lists what the check
rejects. `app/controller.py`, `app/dashboard_frame.py` and `app/run_view.py`
also call `load_agent_parameters`, for values such as the agent's name. They
take the agent's 1 MAC from `mac_for_patient` in `core/mac.py`, which builds it
from the agent and the patient. Each call reads and checks the file again. Nothing downstream derives
these values again.

**Each simulation step**, `AgentUptakeSystem.advance()` advances the whole
coupled system at once. It does so by one exact propagation, rather than by
a sequence of separate exchanges between compartments or a generic numerical
integrator:

1. `core/governing_equations.py` assembles the system matrix `A`. Each entry
   is one term of one balance equation in `docs/MODEL.md` § "Equations". It
   is built as a `SystemMatrix`, which checks once that it is square, finite
   and has no negative entry off its diagonal.
2. `core/matrix_exponential.py` computes `exp(A dt)`. This is the system's
   exact propagator, because every setting is held constant across a step.
   It is built as a `Propagator`, which checks once that it is finite, has no
   negative entry and is not the zero matrix.
   The result is cached against the settings it was built for, and it is
   rebuilt when one of those settings changes.
3. One matrix-vector product, `matrix_exponential.propagate()`, advances the
   agent fraction in each of the six compartments. The same solution also
   gives the agent delivered and the agent exhausted during the step.
4. The agent-accounting validator (`AgentSimulationValidator`) adds those two
   amounts to its running totals and checks mass balance. It raises
   `AgentSimulationValidationError` if the check fails. The error carries the
   failing check, because the step is then rolled back and the run's own
   accounting no longer holds the rejected step's totals (`PL-HF4B`).

The package is arranged around the split of concerns between steps 1 and 2. The
equations file, `core/governing_equations.py`, contains the physiology and no
arithmetic. The exponential file, `core/matrix_exponential.py`, contains the
arithmetic and no physiology.

**The controller (`SimulationController`, in `app/controller.py`) stands
between the interface and the core.** It owns a `SimulationState`. It exposes
`start()` / `pause()` / `reset()` / per-parameter setters, and it produces an
immutable `SimulationSnapshot` on request. Its one default is the agent,
sevoflurane. It has no default setting and no bounds of its own. Every
unspecified setting comes from what
`AgentUptakeSystem.for_agent()` built from the data files. When the core
rejects a setting, such as a delivered concentration above the agent's
vaporizer maximum, the error is raised out of the core. At this boundary, the
controller neither clamps the setting nor replaces it with a default.

Conservation of agent also belongs to the core. The core's circuit-volume
setter (`set_circuit_volume`) conserves agent itself (`PL-006`). Before
`PL-006`, the controller read the circuit's stored agent out and put it back
around `set_circuit_volume`. That left `core/` exposing a public primitive
that did not conserve agent, and only the one caller that knew to compensate
kept the invariant. The controller calls the setter once, from `_build_state()`,
to apply the volume the session was built with, and no live setter exists
above it. The circuit volume is a fixed model parameter rather than a control
(`PL-GYH2`). So the per-parameter setters named above are the four that the
interface offers, and no fifth one exists. `docs/INTERFACE.md` § "The circuit
and alveolar gas volumes have no supported range" gives the argument.

The snapshot is the run's state at one instant. It holds a fixed number of
values, however long the run has been going. Values across the run are
returned separately, by `drawn_window(start_s, stop_s, columns)`. That method
reads the stored states at the seconds that a chart is about to plot, across the
axis the caller names, and returns them as a `DrawnWindow`. So the amount of
data that passes from the controller to the view is limited by the display, not
by the length of the run. The snapshot once carried every sample that the run
had recorded. A frame's cost therefore grew with the length of the run, while
the chart discarded all but the few hundred samples inside its axis (`PL-0VM7`).

The snapshot does carry the run's control-change timeline (`ControlChange`),
with one entry per setting that the model was actually stepped under.
Re-applying the timeline therefore reproduces the run rather than approximating
it. A timeline's length is bounded by how often a user touches a control, not
by how long they watch.

The snapshot carries each compartment's agent amount as one record,
`CompartmentAgentAmounts`, keyed by the compartment's `RecordedQuantity`
(`PL-KFTM`). `app/compartment_schematic.py` labels each container of the
compartment schematic from it (`PL-RNYV`), and each container's share and
share bar are drawn from it (`PL-S79P`, `PL-8PL4`). `snapshot()` reads each amount from that
compartment's `agent_amount_l` in `core/`, so the interface computes no amount
of its own. The record is keyed rather than ordered, so a container looks its
amount up by the compartment it draws and cannot be handed a neighbor's.
Because amounts are not in the state vector, `snapshot()` pairs each key with
its `core/` object by hand, beside the traces' pairing in
`run_series.COMPARTMENT_STATE_INDEX`. The reference test against the coupled
oracle is what catches a wrong pair. A later model that holds several
substances keys the same record by substance too, rather than adding fields.

The record holds the parts and not their total. The snapshot's
`stored_agent_l` is still the accounting check's reading, `core/`'s one sum of
the six amounts (`AgentUptakeSystem.total_stored_agent_l`), because summing the
record again in `app/` would be a second sum of the same fact. Instead, a unit
test checks that the six amounts, added in `core/`'s order, equal
`stored_agent_l` to the last bit, and a reference test compares each amount
with oracles that do not read `core/`.

**A run stores the state of every second it reaches** (PL-MH9J). Each step
appends the state it wrote to the run's `StoredStates` (`core/stored_states.py`),
one state for each whole second, with the compensation terms of the two running
totals and the agent balance's squaring allowance beside it. Every reader of a reached second takes that state: the
readouts, the chart through `SimulationController.drawn_window`, the test of a
mark, and a branch's opening. Nothing computes such a state a second time, so
two readers cannot disagree. `docs/INTERFACE.md` § "Each second has one stored
state" states the rule, and § "A run stores the state of every second it
reaches" gives the memory figures.

The controller also holds the run's settings as a `RunDefinition`
(`core/run_definition.py`): the stretches of unchanged settings and the second
each opened at. It computes no state. A branch reads it for its provenance, the
stretch that reached the fork, and the control panel for the settings in force.
`run_segments` hands out the stretches as frozen segments, which can be read but
not advanced, so nothing above the controller can move the record's reach past
where the run got to.

**The preview is the one computed state** (PL-Z6C8).
`SimulationController.preview_window` predicts the seconds past the reach with
`core/prediction.py` from the stored state at the reach, under the previewed
settings. It takes one-second steps for the first hour and predicts only the
drawn seconds after it. The predicted states go only into the window the chart
draws.

Which seconds `drawn_window` draws is a presentation-correctness concern,
because a chart that stepped over a control change or a peak would show a curve
the simulation never produced. So the rules that place the instants are stated in
`docs/INTERFACE.md` § "What the chart draws" and are tested on their own. The
drawn seconds are anchored to an absolute grid measured from the case's zero,
rather than to their position within the window. So a window that follows the
run keeps every column it had and gains at most one (`drawn_seconds` in
`app/chart_time_base.py`). Between two columns the chart also draws the second
of each compartment's peak and trough, and of the F_A/F_I ratio's
(`extreme_seconds`, PL-BLZJ, PL-DN13). The search runs over whole arrays, so a
24-hour window of 86,400 seconds stays fast enough to redraw every frame
(PL-N7CP).

The chart-frame module (`app/chart_frame.py`) is the layer above the drawn
window. It holds the rule of one column per pixel, with that rule's
minimum column count (`chart_columns`). It reads the window once per run for
every trace, and converts each drawn value into the unit of its own axis. It is
a layer of its own because which quantity a line carries is a correctness
claim, as the placing of the instants is. That claim is declared once, beside
the traces themselves, in `chart_frame.COMPARTMENT_TRACES`. The unit conversion
belongs to the layer that knows the axis. The six compartment traces are drawn
in percent, and the wash-in ratio in its own dimensionless unit.

`app/run_view.py` and `app/simulation_view.py` read a run through its
controller. They read the snapshot, the narrower `status()`, `settings()` and
`record()` readings of it, and the bookmark standings. They read the points at
which a branch may open from the `BranchedCase`. `app/chart_frame.py` reads
the chart's states, by calling `drawn_window`. A `RunView` builds one run's
agent selector and transport controls. A dial moved in a View of the setting
controls reaches `RunView.request_setting`. Each setting, an agent change and
Start go through `_apply_setting` to the controller. Pause and Reset call the
controller directly. The
`SimulationView` drives the charts that every run shares. Each transformation
that they apply is a module of its own: `app/formatting.py`,
`app/chart_frame.py` with `app/qt_chart.py`, `app/dashboard_frame.py` with
`app/qt_widgets.py`, `app/control_timeline.py`, `app/playback.py` and
`app/wash_in.py`. Each is separate because it decides presentation
*correctness* rather than layout, and must be readable and testable with no
toolkit loaded. § "Package map" gives each one's role. `app/formatting.py`
uses the resolutions that `docs/INTERFACE.md` § "Displayed precision" derives.

`app/control_timeline.py` reads a control record that is faithful to the run,
in which a run of key presses or held steps on one slider appears as several
settings. A drag applies once, at the release. So collapsing such a run into
one displayed act is a claim about what the user did, not a tidier rendering
of what the model saw.

In `app/wash_in.py`, the wash-in quotient has a domain. It is undefined before
any agent reaches the circuit. Above 1, or after a step at zero alveolar
ventilation, it is not a wash-in fraction. So the module returns the value and the reason together, and the chart draws
the trace in segments that break where the domain does. `docs/INTERFACE.md`
§ "F_A/F_I as a displayed ratio" is the specification.

In `app/playback.py`, a playback rate is realized only as a step *count*, never
as a larger step. The module counts the simulated time that each tick owes the
run, in whole milliseconds, and the run takes one step for each whole second
owed. The part of a second left over after a tick is carried to the next tick,
so the run advances at the rate it displays. A run that advanced at any other
rate would be a presentation failure that looks like a working feature.

The MAC divisor is passed to the formatter as an argument, from
`SimulationSnapshot.agent_mac_percent`, rather than being looked up. The
divisor is what makes a displayed multiple specific to the agent, so it
travels with the value it divides. The agent's MAC-awake travels the same
way and for the same reason, as `SimulationSnapshot.agent_mac_awake` beside
that divisor. The chart's MAC-awake band is one of these values multiplied by
the other, so pairing two different agents' values would place a correct
number at the wrong height.

Stepping and drawing run on separate timers with separate intervals
(`SIMULATION_TICK_INTERVAL_MS` and `RENDER_INTERVAL_S`), so simulation time stays
a function of the steps taken rather than of how long a frame took.
§ "Failures and halts" says what the timers do on a halt.

## What a branch is, and what it shares with its parent

A **branch** is a second live run of the same case, opened at a state the first
run passed through. The run it was taken from is the **trunk**, and the instant
at which it was taken is its **fork**. The whole structure, `BranchedCase`, is
one trunk with N branches. Sub-forks, meaning branches of a branch, are
excluded, not merely unimplemented (project owner, 2026-08-25). They multiply
without bound and offer little over branching from the trunk again.

This section is the object map of `BranchedCase`, its runs and the
`RunDefinition` each run carries. What a branch *guarantees* is stated and
measured in one place only:
`docs/INTERFACE.md` § "Each second has one stored state" and § "What this
requires of a branch". They say that a branch holds a copy of its parent's
stored states up to the fork and steps on from the state stored there, on the
case's own clock, so no clock is re-based and no conversion is performed.

Five things in `app/controller.py` implement a branch:

- `SimulationController.resumed_at(instant_s)` makes a branch at any whole
  second that the trunk has reached (`PL-FST0`). The interface passes it only
  the trunk's keyframes: the opening and each setting change. It builds a
  second controller through the ordinary constructor, with the settings of the
  trunk's stretch still open at `instant_s`, so the branch runs under a change
  recorded there. It then
  gives the new controller the trunk's stored states up to `instant_s`
  (`StoredStates.through`), places its system at the state stored there with
  the stored compensation terms, and returns the controller paused. The trunk is read and never written. So
  the two runs share no compartment, no accounting and no clock, and that is
  what lets both be advanced.
- `SimulationController.resumed_here()` makes a branch where the paused trunk
  stands, whether or not it stopped on a bookmark halt (`PL-Y2SL`). The two
  methods share `_branch_from`, so this method makes the branch that the bullet
  above describes, and only the place where the fork may be taken differs. So a
  setting that the user changed on the trunk while it stood there is on the
  branch (`PL-HSP8`, `PL-ZR49`). The method deliberately takes no instant,
  because the fork is wherever the clock stands. So a caller has no value with
  which to name an instant the run has not reached.
  The method refuses a running trunk, a failed one, and one standing at its
  opening (§ "Failures and halts" says what a failed run and a halt are). It
  also refuses one at the supported run length, where a branch would have no
  step to take. `here_fork_point` returns its result from the same check, so an
  offer built from it cannot disagree with `resumed_here`. By the **crossing
  rule**, a step crosses a mark when the mark lies between the readings on
  either side of it. The branch opens on the crossing of the step it stands on,
  meaning the marks that step crossed. That crossing is computed again from the
  marks as they are at each read, in the same way for every branch. So a mark
  added inside the halting step counts as passed on the branch, just as it does
  on the trunk (`PL-2N43`, `PL-XV0D`).
- `SimulationController.resumed_at_mark(bookmark)` makes a branch at a time
  bookmark that the trunk has passed. The run may have halted there, or the
  user may have marked the instant after the clock went past it (`PL-W4XQ`).
  It gives the branch that a halt on that mark would have given, taken late.
  The fork is the marked instant, which is the end of the step that reached the
  mark, and `TimeBookmark.steps_to_reach` gives the count of that step.
  The branch opens from the trunk's stored state there, exactly as a fork
  after a halt does. The method takes the mark rather than an instant, for the
  same reason that `resumed_here` takes nothing. `mark_fork_points` lists the
  marks it accepts, each with the instant at which its branch would open. A
  mark on the supported run length is not listed, and `_resume_point` rejects a
  fork there for every method, because the branch would have no step to take
  and its Reset would return it to the same stop (`PL-VHQX`).
- `ResumePoint` records where the branch came from. It holds the trunk stretch
  that the step reaching the fork ran under, the fork's instant and the
  stored state there, the case's step count at the fork, and the amount of
  agent present when the case's accounting period started. It holds no
  crossing, because a crossing stored with the marks it named would
  go on naming a mark that was removed and added back (`PL-XV0D`). So at each
  read, the branch asks again what the step ending at its fork crossed.
  `opened_from` is `None` on a trunk and a `ResumePoint` on a branch, so every
  run knows which kind it is. The stretch's opening and the fork are two
  instants for every fork except one at the case's opening (`PL-B8MK`,
  `PL-ZR49`). `reset()` goes back through the same `_open_at`, with the
  settings the branch runs under. So a reset opens the branch on the same
  provenance and keeps the entries it opened with. After them, it records each
  setting that differs from the one the branch opened under (`PL-K5BS`,
  `PL-ZR49`).
- `BranchedCase` holds a trunk and the branches taken from it. It is what makes
  two controllers one case rather than two unrelated sessions. It also makes the
  one-trunk shape a matter of structure rather than of a refusal: the trunk is
  the only run that `BranchedCase` will fork, so a sub-fork is not an operation
  it can express. `resumed_at` keeps its own refusal for a caller that holds a
  branch directly.

**What a branch inherits, and why each is not re-chosen.** A branch inherits the
agent and the patient, because changing either would make it a second case
rather than a second management of this one. `set_agent` already starts a new
run for that reason, and it refuses outright on a branch. A branch inherits the
circuit volume, applied before any state is, because
`BreathingCircuit.set_circuit_volume` conserves agent by rewriting the inspired
fraction. A volume set afterwards would move the branch off the state it opened
at.

When `SimulationController.resumed_at` opens a branch, the branch inherits the
four live controls, read from the settings of the trunk's stretch, which hold
each value as it was set. The rebuilt branch is then checked against those
settings rather than trusted. The check covers every setting the stretch carries,
and the agent's displayed references, since the agent and patient are read again
from their data files. A refusal names each setting or displayed reference that
differs, with both of its values (`PL-NC62`). That list is for a developer, so
it goes in the exception's note and the failure log, and the user reads a
notice that names both possible causes, changed data or a fault, and what to do (`PL-72X2`). For every way of branching, one
rule decides which stretch the branch names as its provenance: the stretch that
the step reaching the fork ran under. After the case's opening, no later change
on the trunk can replace that stretch. The branch runs under the stretch still
open at the fork, which is what the dial says there
(`docs/INTERFACE.md` § "What this requires of a branch", `PL-ZR49`).

A branch inherits the bookmarks but not the trunk's control timeline, and one
test settles both. A mark is a question about what is still to come, and a
comparison is two managements answering one question. If a user had to
re-enter the marks, two branches could be compared at two different heights
with nothing saying so. The timeline is not inherited, because the branch's
record is of what the user does to *it*. The only entries that the branch's
timeline opens with are copies of the trunk's changes at the instant the
branch was taken (`RunRecord.opened_with`). A reset keeps them, and records
after them each setting that the user changed and the reset kept.

`opened_from` records where the fork was taken. Read the fork instant only
from `began_at_s`, which is zero on a trunk and the fork instant on a branch.
The property exists because the settings record's first stretch is the one
that reached the fork, which can open earlier, so the fork cannot be inferred
from it (`PL-B8MK`).

**One time frame, and every reader is in it.** A branch continues the case's
step count. So `snapshot().elapsed_s`, every control-change stamp,
`drawn_window`'s seconds, the seconds of the stored states *and* the seconds
`run_segments` hands out are all in case time. A branch's settings record opens
with the trunk's stretch that reached the fork, at that stretch's own second.
So nothing read from a branch needs a conversion to be placed on the case's
axis, and no reader has to know which kind of run it holds.

A branch once had a second time frame, offset from the case's by
`SimulationController.origin_s`. `advance` and `drawn_window` subtracted that
offset, and `run_segments` warned about it. The branch's drawn columns were
anchored to its own zero, so they landed at case instants the trunk never draws
(`PL-2R2C`). The frame was removed, with `origin_s` and both subtractions
(`PL-ZMRT`), and that solved the problem without a separate fix.

**Where a branch may be taken.** There are three places: at a keyframe, where
the paused trunk stands, and at a time bookmark the trunk has passed. Each is
reached by its own method of `BranchedCase` rather than through one list:
`fork_at`, `fork_here` and `fork_at_mark`.

The first is at any keyframe the trunk holds. These are listed by
`BranchedCase.fork_points_s` and taken with `fork_at`. The keyframes are the
trunk's opening at induction and each later instant at which a setting was
changed. Such an instant is listed as soon as the change is made, and it
leaves the list if the settings are put back before the next step runs.
`fork_at` itself accepts any whole second that the trunk has reached
(`PL-FST0`), and the interface passes it only these instants. The two methods
below fork at a marked second and where the paused trunk stands. Every method
reproduces the trunk exactly, because every method opens from the trunk's
stored states.

The second is **where the paused trunk stands**, with `fork_here` (`PL-Y2SL`).
A user who pauses to think tries something else from that instant in one
action, without marking it first (project owner, 2026-10-12). A bookmark halt is
one such pause. `app/bookmarks.py` defines what a user may mark (`PL-LPLD`).
`SimulationController.advance` halts a run on the step that crosses a mark
(`PL-CTD7`). It reads every compartment on either side of each step, and pauses
the run where a mark lies between the two readings.

Where a run stands is not, in general, a setting change. On a 120 s run with
two control changes, 3 of the 121 seconds it can stand at are setting changes.
The trunk stored a state for every one of them, so the branch opens from the
stored state at the fork (`StoredStates.through`), and nothing is recorded on
the trunk. Marking a run or branching from it therefore never changes the
trunk's later states.

The paused point is a permission rather than a standing offer. It ends when the
trunk starts again, because the point where a running trunk stands moves with
every step. A failed trunk offers no paused point either, because a failure is
not a pause. Nor does a trunk at the supported run length, which is a stop
rather than a pause and leaves a branch no step to take. Nor does a trunk
standing at its opening, where `fork_at` already opens a branch. The paused
point is not part of a widened `fork_points_s`, because such a list would
change its members as the run moved. A caller holding an instant from it could
then ask for a fork at an instant the run no longer stands on.

The third is at any **time bookmark the trunk has passed**. These are listed by
`BranchedCase.mark_fork_points` and taken with `fork_at_mark` (`PL-W4XQ`). This
is what a user paused at three hours does after marking the one-hour point.
The instant is behind the clock. The trunk holds no keyframe there and is not
standing on it, and nothing in the bookmark fork's construction needed either.
The branch opens on the step on which the mark is reached, which is the instant
a halt would have stopped the run on. The branch opens from the state the trunk
stored for that second, so the branch is the one the halt would have given.
Unlike the paused point, this list does not end at the next step. A mark joins
the list when the clock reaches it, or when a mark is set behind the clock. It
leaves the list when the user unmarks it or the trunk starts over. Every
mark leaves the list when the trunk's dashboard fails (§ "Failures and
halts"). A MAC target is not on the
list, because it has no instant. A fork at a height is taken through
`fork_here`, where the height's halt stops the run.

### How a user takes one, and how a comparison ends

`app/main.py` builds the `BranchedCase` and opens the dashboard over its
trunk. So the application is a *case* from its first frame, not a run that
might later be made into one (`PL-VKJW`). Four things follow from this. Each
is a property of the display, not of the model:

- **The branch control belongs to the case**, so the dashboard
  (`SimulationView`) builds it, as it builds the bookmark panel, and no run's
  view (`RunView`) does. Each is shown in a View of its own, `views.BranchView`
  and `views.BookmarksView`. More than one Area can show either. The
  dashboard works out what both show once a tick and hands every such View
  the same values, as the tick's `view_contract.CasePresentation`, and each
  View builds and writes its own panel from them (`PL-9YPR`, `PL-RF2S`).
  A function decides what the control shows
  (`dashboard_frame.fork_offer`), and a widget draws it
  (`qt_widgets.ForkPanel`). A user pauses at the decision point, or marks it
  and is stopped there, and then forks at that point, so the Default and
  Induction Workspaces, the two shipped Workspaces that show both, place the
  bookmarks before the branch control. Returning to a mark
  forks the run rather than truncating it. The trunk is kept, and the change is
  made on a branch drawn beside it. A user who wants to try something else
  from the same point uses the branch's own Reset (project owner, 2026-10-12,
  ratified, over truncating the run at the mark after a confirm as Gas Man
  does, `PL-ZW0J`).
- **A selector and a "Branch here" button, because the ways into a fork last
  for different lengths of time** (`PL-TYWQ`, `PL-Y2SL`). The selector offers
  two kinds of row in one list, earliest first. The first kind is each of the
  trunk's keyframes (`BranchedCase.fork_points_s`), taken through `fork_at`.
  The second kind is every time bookmark that the trunk has passed
  (`BranchedCase.mark_fork_points`), taken through `fork_at_mark` (`PL-W4XQ`).
  A mark's row is labeled with the instant at which its branch opens and with
  "on your mark", in the halt label's wording, so the row never states where
  the mark itself lies. Below the selector, a second button takes the branch at
  the point where the paused trunk is, through `fork_here`. The button is on
  the panel whenever `BranchedCase.here_fork_point` offers that point and no
  comparison is shown. It is labeled "Branch here: 1h23m", with the instant at
  which the branch will open. When a mark stopped the trunk there, the label is
  "..., stopped on your mark". A branch taken from any row or from the button
  opens under the dial settings at its instant, so two controls labeled with
  one instant open under the same settings (`PL-ZR49`).

  Pausing records no keyframe, so the paused point adds nothing to
  `fork_points_s`. The selector therefore never loses a row as the run moves.
  It gains a row when a setting is changed and when the clock passes a mark.
  It loses a row when the user unmarks that mark, when the settings changed
  at a keyframe are put back before the next step runs, or when the trunk
  starts over. It loses every row when the trunk's dashboard fails
  (§ "Failures and halts"). The project owner chose
  this shape (2026-09-21, ratified, over one list that grows a row while the
  run is halted; and 2026-10-12, ratified, over a row at the top of the
  selector selected by default). The reasons are these. A row that vanishes
  from a list can be noticed only by comparing the list with a remembered one,
  which is the stale-state case that `.claude/rules/expert-review.md` names. A
  control that vanishes, by contrast, can be noticed on sight. And a default
  selection that jumped to the paused point would move a choice the user had
  made.

  The button passes no instant to `fork_here`, which takes none. That method
  exists to prevent one hazard: a fork asked for at an instant on which the run
  does not stand. Because the
  button names no instant, that hazard cannot be expressed through the
  interface either. `fork_offer` takes the paused point from the **trunk**,
  not from the displayed runs, because `fork_here` forks the trunk and refuses
  a branch. A panel drawn from a branch's paused point would offer a fork that
  the case cannot take.
- **`SimulationView.add_run` is how a run reaches the dashboard after
  construction** (`PL-VKJW`), so a branch taken during a session has
  somewhere to be drawn. Each run reads its name, and so whether runs are
  compared and its agent locked, from the dashboard whenever it builds a
  presentation (`SimulationView._run_name`). The name travels in the
  presentation with the run's values, so the run's own panel and every View
  write the name and the values in one call (`PL-RF2S`). Each legend learns
  the new run set from the frame that the change requires, and the run's
  panel and each View learn the new names from the same frame, or from the
  halt that follows it. The cap is `MAX_DISPLAYED_RUNS`, which is two.
- **One comparison at a time, and Reset is the way out.** There is no run
  selector, because `ROADMAP.md` § "Explicitly out of scope for v0.5.0" defers
  it. So a second branch could only replace the displayed one, while the first
  went on living inside `BranchedCase`. The branch control is refused while two
  runs are shown. The refusal is visible, and its reason can be read. Resetting
  the *trunk* takes every branch off the dashboard and rebuilds the case on the
  restarted run, because a trunk that has started over never passed through
  the instant at which a branch was taken. Where a branch has run past its
  fork, or holds a control change made since it opened, the trunk's Reset asks
  first (`PL-W5WX`, `SimulationSnapshot.has_recorded_run`). The question comes
  from `SimulationView._trunk_reset_question`, which `RunView.ask_before_reset`
  hands to the trunk's view. Resetting a *branch* returns it to its own fork
  and leaves the comparison in place. **The lock says which of those two
  Resets it means, in the words shown on the screen** (`PL-WG73`).
  `comparing_fork_lock_text` fills its sentence from the run's label and the
  Reset button's label, `run_label` and `RESET_LABEL`, so an instruction cannot
  name a control that is not there. An earlier lock that said "Reset the case"
  failed because the Reset a user reaches for is the branch's, on the run
  they are trying to end. That press returns the branch to its fork, while the
  lock stays exactly where it was.

**No agent may be chosen while two runs are shown** (`PL-QRD1`). A branch's
`set_agent` refuses outright, so its `RunView` shows the agent chip in place of
the selector. The trunk's `set_agent` *succeeds*, which is the worse case. The
switch restarted the trunk, but `BranchedCase` went on listing a branch of a
run that no longer existed. `assemble_chart_frame` then refused the frame over
the shared MAC axis. So the method that halts every run
(`SimulationView._halt_every_run`, § "Failures and halts") failed both runs
because of an input to one of them. The trunk's selector is therefore locked
while a comparison is shown too (project owner, 2026-09-20, ratified, over
keeping the selector live and growing `RunView._confirm_new_case`'s dialog a
clause about the branches it would orphan). This follows the preference in
`.claude/rules/expert-review.md` for an interface that prevents the error over
one that reports it afterwards. The decision was ratified rather than
specified, because the case put to the owner was a session's own
recommendation. So ordinary evidence is enough to put it back to them: a
user who wants to change agent mid-comparison, a measurement, or a cost the
case did not carry. `dashboard_frame.transport` carries all three locks and
names the longest-lasting one that applies, so the chip never sends a user
to Pause for a lock that Pause cannot lift.

### What a branch comparison asserts, and which part of it is structural

**The full statement is in `docs/INTERFACE.md` § "What a branch comparison asserts,
and what it does not".** It is stated there because it is a claim about the
model, not about how the code is arranged. This section covers only the part of
that claim that the structure of `BranchedCase` decides, which is three things.

**The comparison is a trunk and one branch of it, and the structure enforces
this.** `BranchedCase` forks only its trunk, so it cannot express a branch of
a branch. The display shows at most two runs (`MAX_DISPLAYED_RUNS`), and there
is no run selector. So what is on screen is always one case managed two ways.
It is never a survey of N managements, and never one branch compared with
another. A contributor who generalizes the drawing into a wider facility goes past
what the structure can build.

**What may be attributed to the settings that differ is exactly the
complement of what a branch inherits.** A branch carries across the agent,
the patient, the circuit volume, the four live controls up to the fork, and
the bookmarks. It then keeps them fixed: `set_agent` refuses on a branch and
is locked on the trunk while two runs are shown. The control timeline is the
one thing not carried across. It opens with only the trunk's changes at the
fork, if any. So the difference between two runs after the fork is the
difference between two control timelines. The inheritance list above is the
audit of that claim, not a convenience.

**The shared history is the same object, not a reproduction of one.** A branch
holds a copy of the trunk's stored states up to the fork (`StoredStates.through`),
and both runs sit in the case's single time frame. So the runs agree before the fork by construction, not
because they meet a tolerance. `docs/INTERFACE.md` § "What this requires of a
branch" is where that is stated and measured, and the residual it leaves is
zero. The structure does *not* supply any bound on what happens after the fork.
Neither run is a prediction for a patient at any point, because the model
contains one reference adult and no variability around it. So a difference
between the two runs is a property of the model, not an expected clinical
difference. That last point is the one that a user reading a drawn comparison is
most likely to need. `docs/INTERFACE.md` § "What a branch comparison asserts, and
what it does not" is where it is argued.

## Failures and halts

Every failure that `core/` reports is a subclass of
`AnesthesiaSimulationError` (`core/exceptions.py`), never a bare
`ValueError`. That lets the interface recognize a simulation failure and act
on it. The hierarchy has two kinds, which mean different things and get
different treatment:

- `SimulationConfigurationError` means that a value was rejected before it
  changed anything. The guards in `core/validation.py` raise it. So do the
  constructors of the checked types that `core/checked_number.py` lists, when
  a number fails the type's own check. Compartment
  constructors and setters raise it too. So does a compartment field written
  directly, because its record checks every write in `__setattr__` (`PL-19Y0`).
  The parameter-file loaders raise it as well. The view's `_apply_setting`
  catches it, restores the control from the snapshot, and says that the setting
  was refused. The run is untouched and keeps going. Three cases raise
  `TypeError` instead, as a programming error rather than a refused setting. The
  first is a setter, or a compartment field written directly, that is handed a
  value not built as its type. The second is a checked type built from something
  it does not accept. That means a `bool`, a `Decimal` or a string for any
  checked type, and a `float` for each checked type that is a subclass of
  `int`, which is built from an `int` alone. For all of them, it also means a value already built as another checked
  quantity. The checked type raises before it reads the range
  (`core/checked_number.py`). The third is the three sign-and-finiteness guards in
  `core/validation.py`. They also reject an `int` past the float range by name.
  They do not let `math.isfinite` raise `OverflowError` while converting it
  (`PL-3800`). A concentration that the display builds is not a setting. If one
  is refused there, the run halts. No supported setting causes such a refusal
  (`PL-7DJK`).
- `SimulationExecutionError` means that the run cannot continue. Its
  subclasses `SimulationNumericalError` and `AgentSimulationValidationError`
  mean that a step began and could not be completed. Another subclass,
  `SimulationDomainLimitError`, means that the run reached the supported run
  length and that no further step was attempted.
  `AgentUptakeSystem.advance()` is what makes the distinction between the two
  kinds. It checks its own arguments first. Then it restates any guard failure
  raised during the step as a `SimulationNumericalError`, and it keeps the
  original as `__cause__`. It is also what makes the step atomic. It captures
  every dynamic value before the step and restores them all on any failure. So
  what is left behind is the last completed step, rather than a state vector
  written into some compartments and not others.
  Each compartment captures its own state (`capture_state()` /
  `restore_state()`). So a dynamic field added without a matching capture is
  an omission local to that compartment. `docs/VERIFICATION.md`, "Step atomicity",
  is the contract.

Both timer slots pass the halt gate, as every other slot does (`halt_gate`, in
`app/halt_gate.py`, `PL-HJKN`). The gate turns any exception raised inside a
slot into a halt. `RunView.step_tick` steps the run and
`SimulationView.render_tick` presents it. On any exception, the first halts its
run and the second halts every run. They do so because a `TypeError` from a
refactor is exactly as silent inside a Qt slot as a modeling failure is.

A halt is one of two kinds: a failure, or a stop at the supported run length.
One function (`dashboard_frame.halt_disposition`) decides which kind an
exception calls for. The run's view routes the halt by that decision
(`RunView.halt`). A failure goes through
`SimulationController.fail()`. When a `SimulationDomainLimitError` is raised on
a path that the controller does not step itself, such as a setting, it goes
through `halt_at_supported_limit()`. A run that steps onto the supported run
length meets no exception. The controller halts it on the step that arrives
there (`SimulationController.advance()`). The snapshot reads the limit from the
run's own state (`PL-5291`). No branch or Reset lands on the limit, because a
fork there is rejected (`_resume_point`, `PL-VHQX`), as § "What a branch is,
and what it shares with its parent" says.

Failing a run (`fail()`) sets a third run state, after running and paused. The
snapshot carries the error as `failure_reason` and its kind as `failure_kind`,
which `app/failures.py` sorts from the error's type. The dashboard renders the
run as "Stopped — simulation error", with a banner over the values worded from
the kind and the error behind its Show details button. A halted run must
never look like a pause, because a pause is a run that continues when asked and
a halt is a run that cannot continue.

The supported-limit halt is a fourth run state, distinct from the failure. The
snapshot carries it as `supported_limit_reason`, and the status reads
"Stopped — supported run length reached" in place of the failure wording. It is
kept separate because nothing went wrong. The run is at a completed step, at a
time the model claims to represent, and the next step would be refused in
exactly the same way.

Neither halt can be resumed. A halt is cleared only by `reset()` or by
starting a fresh run with `set_agent()`. But `reset()` can itself refuse, when
the settings record is one the definition cannot open on. It refuses before it
clears anything. The run's Reset handler halts the run on that refusal through
the same path (`RunView._handle_reset`, `PL-M4M0`). In every other halt, the
banner names Reset as the way out. So the banner for a refused Reset says
instead that no setting can repair the refusal, and that closing and reopening
the application starts a new run (`PL-01GY`).

One function (`run_presentation.halted_run`) states a halt from the run's
record, a `RunRecord` that `SimulationController.record()` returns. It builds
no compartment value, because the snapshot's own `Fraction`s are among the
values that can cause a halt. The record and the snapshot both extend the run's
status (`RunStatus`), which carries both halts. For a failure, the banner that
this function writes (`dashboard_frame.halt_notice`) says that no frame of the
stopped run has been drawn. The first frame that draws replaces that banner
(`PL-7DJK`). For a stop at the supported run length, the banner has the same
wording whether or not a frame has drawn.

A control used on a run whose snapshot cannot be built causes a halt, because
the control's slot passes the halt gate. Without the gate, the toolkit would
only print the exception. A slot of the run's own panel (`RunView`) halts that
run and shows the halt from the run's record (`_halt_run`, `record()`). So on
such a run, the agent selector goes back to the agent that the record names.
The snapshot cannot name that agent, because building the snapshot is what
failed (`PL-V2HC`). A slot of the dashboard's shared part (`SimulationView`)
halts every run, because it acts on the case. Wrapping each slot in its own
`try` by hand left six slots without one, each found by a separate review
(`PL-HJKN`). So a test fails on any connected slot that does not pass the gate
(`test_every_slot_that_touches_a_run_passes_the_halt_gate`).

Everything on screen that belongs to one run is written from one value, a
`RunPresentation` (`app/run_presentation.py`). One method
(`RunView.show_presentation`) writes the run's own panel from it: the status
word, the transport, the agent identity, the delivered line, the control-change
panel, the banner and the readouts. The Views write the run's panels in the
Areas from the same value: the four dials, the accounting panel, the
compartment schematic and the agent cost panel (`app/views.py`). The
`RunPresentation` is built from the snapshot a frame drew from (`drawn_run`) or,
when no frame can draw, from the run's record (`halted_run`). On the widgets
that the record fills, a halted run shows what a frame would show. A dial
dragged into the halt shows the value the run holds, rather than the value from
before the drag (`PL-85LJ`). An agent changed just before the halt is named on
every identity widget (`PL-1YDD`). The control-change panel lists the record
that the run holds (`PL-DTJQ`).

Every View is handed the runs on a halt, as it is on a drawn frame
(`SimulationView._halt_every_run`, `PL-RF2S`). The tick it is handed then
draws no frame. A View that shows a run's values still writes them from the
tick's presentations. So a View never shows a halted run differently from the
run's own panel, a run removed while frames fail is dropped from every View,
and a View that a user chooses while frames fail shows the runs. Each chart
is handed the last frame drawn for its window, as `run_presentation.ShownFrame`.
The frame is kept while every displayed run is the one it was drawn from, with
the same runs in the same order and none started over since
(`shown_without_a_frame`). A chart that already shows the kept frame draws
nothing, so a dragged dial still leaves the charts to the next frame
(`PL-018`, `PL-R2YM`). Otherwise the frame is withheld: the chart shows an
empty plot with no trace, no 1 MAC line, no MAC-awake band and no axis labels,
and says why. A run's banner on a halt says whether the charts are withheld,
from the same rule (`kept_frames_match`). The frames are kept as soon as every
View has drawn them, before any run's own panel is written, because a panel
that refuses the frame has already written its readouts from it. So the charts
and the readouts keep the same frame. A tick in a Workspace pinned to a run
that is not open keeps no frame, and a halt keeps no frame that shows a held
dial's preview (`kept_on_a_halt`). A chart that does not show the kept frame
yet is withheld instead of drawing it when no frame was kept for its window
and it holds none, or when the frame was sampled for a narrower plot
(`views._withholds`).
The tick carries no run's snapshot. A value every displayed run shares, such
as the MAC-awake band's published fraction, is read from the frame, which
refuses runs on two agents. A tick with no frame still carries
the case's panels. A bookmarks View or a branch View whose first tick has no
frame takes its copy from that tick, and the copy shows the panels as the halt
rewrote them.

A View that raises on a tick with no frame does not keep the tick from the
Views after it. The adapter hands the tick to every View, and then raises the
first exception (`AreaLayout.refresh`). On a tick with a frame, the adapter
stops at the first View that raises, and the halt that follows hands every
View the runs. The halt then tries the frame once more. When that attempt
fails too, a View may already have drawn it, so the halt hands every View the
runs again. Every View then shows the frame that each run's own panel shows.

Four parts of a `RunPresentation` can be computed only for a frame, and are held
together in `RunValues`: the readouts and the clock read with them, the
compartment schematic, the delivered agent of the cost panel, and the accounting
panel. A halt writes all four as the last frame wrote them, so values shown
together still describe one step. When the run has started over, by a Reset or
an agent change, and no frame has drawn since, a halt withholds all four
together. Each readout card and the clock withhold their values, the schematic
and the delivered agent show no amount, and the accounting panel withholds its
verdict and amounts. After an accounting halt, the accounting panel shows the
rejected step's check, whether or not a frame draws. On a halt with no start
over, the charts keep the last frame, with their off-scale and wash-in lines
and both legends. After a start over, or a removed run, with no frame drawn
since, the charts withhold that frame as described above. A stopped run refuses a dial, so the
dials keep the settings the run holds (`PL-3B34`). Where a run's dials cannot
be built, the setting controls View shows no dial for that run and says so in
their place, and the delivered line withholds its values (`PL-SV2Q`).

One test checks that each value on screen and what qualifies it come from one
step (`test_every_value_and_its_qualifiers_on_screen_come_from_one_state`,
`PL-J5GC`). Another checks that nothing on screen keeps a value from an earlier
state (`test_every_registered_view_draws_a_state_alike_whatever_it_drew_before`
in `tests/integration/test_view_contract.py`, `PL-RF2S`). It shows a table of
states in turn to one dashboard: two compared runs, both open questions, a new
branch in the place of a discarded one, a halt after a Reset and a halt after
an agent change with no frame drawn since, and a halt that keeps the last
frame. It shows each state again to a new dashboard built over the same runs,
and the two must read alike. The reading covers every widget's text, value,
enabled state and style sheet, every painted string, every item each plot
draws with its pen and fill, and the pen of each legend swatch. A pen is read
because a trace's width and dash say which run and which compartment it is.
The test also hands every
tick of the walk to a new View of each registered kind, once after each other
tick and once alone, and requires the same. It finds the widgets and plot
items by a walk, so a widget or View added later is checked without anyone
listing it. A companion test requires every field of the tick a View is
handed to change between two states shown one after the other. So a field
added later fails until a state of the table changes it
(`test_each_field_of_a_view_tick_changes_between_two_states_of_the_walk`).

The legends are told what a frame drew only once both plots have drawn it, so
when the frame that a click asked for fails, the legend boxes still name the
curves on the plot (`PL-G3K7`). Halting every run rewrites the branch controls
from the case, so a failed trunk offers no branch from where it stands
(`SimulationView._halt_every_run`, `PL-MMNX`). It also rewrites the bookmark
standings from each run's controller, so a mark that the failed run will never
reach is not listed as still to come (`PL-YHR3`). The halt then hands every
View of the case a tick carrying the new values, so every Area showing either
panel is rewritten from them. A test halts every run and then reads every
control outside a run's view that is still shown and enabled. It fails on any
such control that a named exemption does not cover with the reason it acts on
no run, and on an exemption that no longer covers a live control. So a
control added later to a View fails the test unless the halt disables or
hides it, or someone writes the reason it may stay live
(`test_every_dashboard_control_is_restated_on_a_halt`, `PL-5JTH`). The trunk
records that its dashboard failed, so it then also offers no keyframe and no
passed mark. A branch opened at one of them would be drawn by the same
dashboard, which could fail the same way. An exception raised in one of the
dashboard's own slots is recorded the same way as a frame that fails, because
it too belongs to no single run (`SimulationController.record_failed_frame`,
`PL-T2Q2`, `PL-HJKN`).

A run can stop itself inside its own step tick, on a mark or on arriving at the
supported run length. Such a run asks for no frame, and nothing else needs to
ask for one. The render tick draws whenever a displayed run's `record()`
differs from the one its view last wrote (`RunView.owes_a_frame`). It also
draws when the set of runs differs from the set it last drew over. Each view
stores the record at the moment it writes it, on a halt as on a frame. So a
frame that keeps failing is attempted once rather than on every tick
(`PL-X7D5`, `PL-T995`). Neither timer stops on either halt. The render timer
and the trunk's step timer are started once, when the window opens. A branch's
step timer is started when the branch is added (`SimulationView.add_run`). A
halted run leaves them firing and
finding nothing to do. So a run that is reset and started again is stepped
without anything having to be restarted.

## User state: the saved Workspaces

The application writes two things outside its own tree: the user's saved
Workspaces, and the user's preferences, which § "User state: the user's
preferences" below describes. The store in `layout/store.py` keeps the whole
set of Workspaces (`WorkspaceSet`) in a single JSON file, under one
`schema_version`. For each Workspace, the set holds its layout, each View's
saved state, and the run that the Workspace is pinned to, if any. It also holds
the order of the Workspaces and which one is active. No run's data is saved. A
pin names a run only by its identity, so in a later session the pinned run
is absent (`PL-7Z84`). The design follows `PL-SSQW` (project owner, 2026-09-27,
ratified) and question Q4 of `PL-WV9K` (project owner, 2026-09-27, specified).

- **Where.** The file is saved in the directory that Qt reports for `QStandardPaths.AppDataLocation`. On macOS the directory is
  `~/Library/Application Support/<Org>/<App>`. On Windows it is
  `%APPDATA%\<Org>\<App>`, in the Roaming folder, because the file holds no
  window geometry and its sizes are fractions. On Linux it is
  `~/.local/share/<Org>/<App>`. In these paths, `<Org>` is the organization name
  and `<App>` the application's display name, both defined in `app_metadata`
  (`APP_ORGANIZATION_NAME` and `APP_DISPLAY_NAME`). If a platform reports no
  directory, the session saves nothing and tells the user so.

  The store is given its directory and does not work one out itself. Qt reports
  the directory once the organization and application names are set, so the
  entry point (`app/main.py`) sets them before it asks (`PL-DWHG`). For a
  headless or portable run, the environment variable `ANESTHESIA_SIM_USER_DIR`
  overrides the directory. It is the only override, and it is applied in
  `store.user_data_directory`.
- **When.** As with Blender's startup file, the store writes only when the
  user chooses "Save as default" in the Layout menu or a tab's menu, never
  when something changes (`WorkspaceStore.save`). A first run leaves no trace.
  "Save as default" first asks a question that names the file it will write.
  The two entries next to it write nothing: "Restore shipped Workspaces" and
  "Reset all layouts" (`PL-DWHG`). These three entries come last in both menus.

  The save writes a temporary file beside the target and `fsync`s it. It then
  copies the current file to `workspaces.json.previous`, so that one prior
  generation survives. Finally it `os.replace`s the target, and makes a best
  effort to `fsync` the directory. As a result, only a crash in the middle of
  the replace can leave the current file torn. Both stores take the temporary
  file's write and `fsync`, and the directory's `fsync`, from the module that
  writes a user's file (`user_files.py`). Each store calls `os.replace` itself,
  and only the Workspaces store makes the copy. A failed save raises
  `WorkspaceFileError`, which names the path and the reason. The error is shown
  where the action was invoked, on the line under the Workspace tabs that shows
  what the store reported (`app/workspace_tabs.py`).
- **The shipped set** that the store falls back to is three Workspaces in
  `data/workspaces/`, one JSON file each, in the saved file's format
  (`PL-KXTL`). In `layout/shipped.py`, they are read by the same code that
  reads the saved file. That module requires them to be at the current
  `schema_version`, because a shipped file is never migrated. "Reset this
  Workspace" reads one shipped file again, by its id.
- **What a launch does with the saved file** depends on the file's
  `schema_version` and on whether the file can be read. The entry point loads
  the set (`open_workspaces` in `app/main.py`). The store returns the whole
  outcome in `store.Loaded`, so that the interface can show it on the line
  under the Workspace tabs. There are five cases.
  - *none*: the launch shows the shipped set and says nothing, unless
    `workspaces.json.previous` exists (`_without_current_file`). If that file
    validates, the launch shows its set and says so. If it cannot be used, the
    launch shows the shipped set and says why. If a newer build wrote it, the
    launch also turns saving off for the session and says so.
  - *older*: the launch migrates the file in memory with
    `layout/migrations.py`, one step per version. The user is told only
    where a step lost information. At the next save, the file as it was
    before migration is kept once as `workspaces.v<N>.json`.
  - *newer*: the launch refuses the file (`UnsupportedSchemaVersion`) and
    leaves it untouched. It shows the shipped set and turns saving off for the
    session. A notice names the file and both versions.
  - *unreadable*: the launch handles a file it cannot read (`OSError`) as it
    handles a newer one (`WorkspaceStore._load`). It sets aside a file that is
    not UTF-8 text (`UnicodeDecodeError`), as it does an invalid one.
  - *invalid at a version this build reads*: the launch sets the file aside
    unchanged as `workspaces.invalid-<UTC time>.json` (`_set_aside`). It loads
    `workspaces.json.previous` if that file validates, and the shipped set
    otherwise. A notice says which one it loaded. Saving stays on, except in
    two cases: the file could not be set aside, or a newer build wrote
    `workspaces.json.previous`. In both, the launch turns saving off for the
    session and says so.

  One more case depends on `workspaces.json.previous` alone. When the launch
  reads the saved file and a newer build wrote `workspaces.json.previous`, the
  launch shows the saved set and turns saving off for the session, because a
  save would overwrite that previous file (`WorkspaceStore._load`). A notice
  says so.

  A saved View of a kind that this build has not registered is not a file
  error. The file loads, and `app/area_layout.py` draws a notice in the Area
  that holds the View (`PL-R1WQ`).

  The parameter loader (`core/parameters.py`) accepts a file at one schema
  version only. That rule is right for files that ship with the code but wrong
  for a file that the user wrote, so the store does not use it.

## User state: the user's preferences

A preference belongs to the user, not to a layout, so the preferences are
kept in their own file, `preferences.json`. It sits beside the layouts file,
`workspaces.json`, in the user's data directory, outside this repository
(`PL-MQHN`, `PL-93B3`). Only the preferences module (`app/preferences.py`)
reads and writes the file. That module imports no Qt.
<!-- absent: preferences.json workspaces.json -->

The file holds at most one price for each shipped agent (`AgentPrice`), the
unit in which the agent cost View shows the delivered agent, milliliters of
liquid or liters of vapor, and the top of the MAC axis that every
concentration chart and compartment schematic is drawn to, 1.5, 3 or 4.5 ×MAC
(`ChartCeiling`, `PL-7LZ7`). `docs/INTERFACE.md` § "A cost at the user's price"
specifies what a price carries and what is refused. The project ships no price.

- **What a launch does with the file.** Startup code in `app/main.py` opens the
  preferences store (`open_preferences`) in the directory it finds for the
  layouts file (`PL-B396`). The store's load method (`PreferencesStore.load`)
  returns the preferences to use, whether saving is on, and any notice, in one
  `LoadedPreferences` result. With no file, there is no price or notice, the
  unit is milliliters of liquid, and the top is 3 ×MAC. If a newer build wrote the file, or the
  file cannot be read or checked entry by entry, saving is turned off for the
  session, so the file is left as it is. The notice says why. Otherwise, each
  entry is checked. A refused price is not used, and no default takes its
  place. A refused unit falls back to milliliters of liquid. Either way, the
  notice says what was refused and why. Until the user replaces a refused
  entry, each save writes it back unchanged, and the agent cost View shows the
  notice about it. Under the notice, the View offers to discard every refused
  price and unit (`ViewRequests.refused_entries_discard`). A refused top falls
  back to 3 ×MAC, and every chart and schematic names it under its "Axis top"
  control until the user chooses a top (`chart_ceiling_notice`). A file of
  schema version 1, which has no top, opens at 3 ×MAC without a notice. The user confirms the
  discard first, because it cannot be undone (`PL-7KXN`).
- **Who uses the preferences.** The dashboard holds the preferences, as it
  holds the compartment selection. It passes them to every View in each tick
  (`ViewTick`). The agent cost View uses the prices and the unit (`PL-B396`).
  It asks the dashboard to change the unit (`ViewRequests.agent_cost_unit`), so
  two agent cost Views always show the same unit. The dashboard assembles every
  chart frame and every run's schematic at the top (`PL-7LZ7`). Each chart and
  the schematic asks it for another top (`ViewRequests.chart_ceiling`), so all
  of them always draw at one top.
- **When the file is written.** The preferences store writes the whole file when
  asked (`PreferencesStore.save`). The dashboard saves as soon as the user
  picks the agent cost View's unit (`PL-B396`), sets or removes a price
  (`PL-1P15`), discards the refused entries (`PL-7KXN`) or chooses an axis top
  on any chart or schematic (`PL-7LZ7`), as Blender saves its preferences on
  change. Nothing is
  written until the user does one of these.
- **How a save works.** A save takes the same atomic write as the saved
  Workspaces, through `user_files.py`. No previous version is kept,
  because the file is small and the user can set a price
  again. When a save fails, the change lasts only for the session, and the agent
  cost View says so.

## Dependencies

**`pyproject.toml` declares four runtime dependencies:** `PySide6-Essentials`,
`pyqtgraph`, `numpy` and `pydantic`. pyqtgraph already depends on numpy, but
the project declares numpy too, as it does every package that it imports. `flet`
and `flet-charts` are former dependencies (`PL-3SQT`). The import check, not
the list of declared dependencies, is what keeps them out of `src/`
(§ "Layering").

**In `src/`, numpy is used only for the chart's arrays.** The Qt chart module
(`app/qt_chart.py`) hands pyqtgraph every curve's points as `numpy.ndarray`s,
the form that pyqtgraph's performance guidance asks for (`PL-TCNT`). The import
check keeps numpy out of `core/` (§ "Layering"), so the model's propagator
stays in pure Python, as `docs/VERIFICATION.md` § "The reproducibility guarantee"
describes. The chart-frame module (`app/chart_frame.py`) does not import numpy
either, because a frame holds plain values and only the toolkit layer converts
them to arrays. The tests also use numpy: one decomposes the model's
open-circuit system with `numpy.linalg.eig`
(`tests/reference/test_late_washout_against_published_fits.py`, `PL-921Y`).

**On Linux, the Qt wheels need shared objects from six OS packages.** Running
`ldd` on 2026-09-16 showed that the wheels' `Qt/lib/libQt6Gui.so.6` and
`Qt/plugins/platforms/libqoffscreen.so` link to the shared objects below, which
resolve outside the wheels that `pyproject.toml` installs. `readelf -d` on
`libQt6Gui.so.6` of `pyside6-essentials` 6.11.2 added the glib row on
2026-11-21, and the same command on 6.12.0 listed the same objects on
2026-11-22, and the same day `import PySide6.QtGui` failed in a container with
`libglib-2.0.so.0` hidden. The table's first five packages bring in
`libX11.so.6`, `libfreetype.so.6` and `libz.so.1`, which the wheels also link,
as their own dependencies.

| shared object | Debian/Ubuntu package |
| --- | --- |
| `libEGL.so.1` | `libegl1` |
| `libGL.so.1`, `libGLX.so.0`, `libGLdispatch.so.0` | `libgl1` |
| `libxkbcommon.so.0` | `libxkbcommon0` |
| `libdbus-1.so.3` | `libdbus-1-3` |
| `libfontconfig.so.1` | `libfontconfig1` |
| `libglib-2.0.so.0`, `libgthread-2.0.so.0` | `libglib2.0-0t64` on Ubuntu 24.04, which also answers to `libglib2.0-0` |

Only `libegl1` is normally missing, because an ordinary desktop already has the
other five. `README.md` § "Running it" therefore names only that package. The
CI workflow (`.github/workflows/quality.yml`) also installs only `libegl1`,
because its own comment records that the `ubuntu-latest` image has the other
five (`PL-VHLZ`). A minimal container is neither an ordinary desktop nor that
image, so check it for all six packages. macOS and Windows need nothing extra.

**A bundled build will bring license obligations, and nothing is violated today
(`PL-3SQT`).** `pyside6_essentials` and `shiboken6` both declare
`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`, at 6.11.2 when checked on
2026-09-16 and at 6.12.0 when checked on 2026-11-22. Neither wheel ships the
license text: on both dates, their `dist-info` metadata held no `licenses`
directory and no `License-File:` entry. This repository is Apache-2.0 and has no
`NOTICE` file. The LGPL obligations are dynamic linking, a recipient's ability
to relink, and conveying the license text. They attach when a binary is
*conveyed*. This project conveys none, because building from source is the only
way to run it (`README.md` § "Running it") and `uv` installs each wheel from
PyPI for each user. A bundled build is part of the packaging work in
`ROADMAP.md`.

pyqtgraph is MIT, and numpy is `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND
CC0-1.0`. Both are dependencies in `pyproject.toml`, and both wheels ship their license
text.

## Development scripts and hooks

A separate document, [`docs/apparatus.md`](apparatus.md), maps the scripts
under `tools/`, the hooks under `.claude/hooks/` and the third-party text that
their tests read. All three exist so that agent sessions can build the
simulator, and nothing under `src/` imports them. That document is held to the
apparatus standard in `.claude/rules/apparatus-standard.md`, not to the
specialist standard in `CLAUDE.md` that applies to this document (`PL-KRGY`).

## Tests (`tests/`)

- **`tests/unit/`** — tests of one module's behavior in isolation, such as a
  compartment, a validator, a parameter loader and the displayed-value
  formatters. The controller drives a whole run, so its tests are in
  `tests/integration/`. About half of this directory's files test the
  repository's own tooling instead: the scripts in `tools/`, the hooks and
  the CI workflows. A file that imports `anesthesia_sim` is a simulator test.
  A file that does not is a tooling test, held to the lighter standard in
  `.claude/rules/apparatus-standard.md`, and `tools/workflow_paths_check.py`
  applies that rule. One test checks what the dashboard would show on each
  tick, with no toolkit loaded (`test_dashboard_frame.py`). Another
  checks the one value a run's panel is written from, on a frame and on a
  halt (`test_run_presentation.py`). Every
  operation and refusal of the area layout is tested in `test_layout_model.py`,
  `test_layout_serialization.py`, `test_layout_workspace.py`,
  `test_layout_migrations.py`, `test_layout_sizing.py`,
  `test_layout_shipped.py`, `test_layout_run_identity.py` and
  `test_layout_store.py`, which runs against
  `tmp_path`.
- **`tests/integration/`** — components wired together as the app assembles
  them, such as the controller driving a full agent-uptake system
  (`AgentUptakeSystem`). The directory's tests of the Qt interface include
  these:
  - A test draws the Qt chart headless against a real run, and reads back the
    plotted items and the painted pixels (`test_qt_chart.py`).
  - A test covers the dashboard's leaf widgets (`test_qt_widgets.py`).
  - A test drives the whole dashboard against real controllers, and reads back
    every widget's text, enablement and visibility (`tests/integration/simulation_view/`).
  - A test renders the whole dashboard headless at one fixed size, and reads
    back the painted pixels and the laid-out geometry (`test_qt_rendering.py`).
    It also writes the kind of screenshot that the instructions for running
    the app explain how to take (`.claude/skills/run-the-app/SKILL.md`,
    `PL-YCWZ`, `PL-CQRL`).
  - A test checks what the interface draws when the *host* is set to a dark
    appearance (`test_dark_appearance.py`). It sets a dark host's palette on
    the `QApplication`, whereas the other tests set a palette on one widget.
    It does so because the code under test declares palettes (`PL-RKRY`).
  - A test holds every string the dashboard shows, and every name and
    description a screen reader is told (`PL-96MX`), at fixed points of a
    run of each agent with the default settings, to a stored list
    (`test_interface_wording.py`, with the list in
    `approved_interface_strings.json` beside it). Digits are masked, so the
    test holds wording and not the model's values. A change to that wording
    fails until the list is rewritten and committed, so each changed string
    shows in the pull request's diff. The test module says how, and which
    changes wait for the project owner (`PL-NRP7`). The test also brings about the states that only an event shows, such
    as a setting change, a mark, a price, a refused setting and each halt or
    failure notice, and records the strings that no default point shows
    (`PL-86VL`, `PL-4G79`).
- **`tests/reference/`** — analytic or independent reference cases that the
  implementation must reproduce. Examples are the closed-form circuit wash-in
  solution, the sevoflurane patient reference scenario, and the from-scratch
  RK4 integration of the coupled system in `test_coupled_dynamics.py`.
  These are the regression tests referred to throughout the release gate in
  `docs/VERIFICATION.md` § "Release gate". A reference case may import the parameter loaders, but it
  must not take its expected value from a solver in `core/`. The expected value
  is worth having because it was derived independently of the code it checks.
- **`tests/benchmarks/`** — measurement harnesses, which the test runner does
  not collect. A harness that imports PySide6 and the simulator's package
  belongs here rather than in `tools/`, because it runs only inside the project
  virtualenv. `make check`, CI and the hooks run some `tools/` scripts with a
  bare `python3` outside the virtualenv, so every script there may import only
  the standard library.

  One harness drives a real dashboard frame by frame under Qt's `offscreen`
  platform (`frame_cost.py`). For each frame it times the simulation
  (`controller.advance`), the assembly (`SimulationView.present`) and the paint
  (`QApplication.processEvents`). Running `uv run python
  tests/benchmarks/frame_cost.py` therefore shows how the time splits between
  the simulation and the interface with one command, rather than on a throwaway
  harness written for a fifth time (`PL-ZG5J`). It takes about three seconds and
  prints the timings for a person to judge. A collected test in the same
  directory checks that the harness still runs and still reports the stages it
  names (`test_frame_cost.py`). That test asserts nothing about a duration,
  because a threshold would measure the runner rather than the code.

The test suite renders on a runner with no display, because the test
configuration in `tests/conftest.py` selects Qt's `offscreen` platform plugin
before any `PySide6` import. On Linux that plugin needs the OS libraries that
§ "Dependencies" lists. A `QT_QPA_PLATFORM` already set in the environment
wins. CI uses that to run the layout tests again on a macOS runner under Qt's
`cocoa` platform, in macOS's own style and font. The test configuration there
keeps each window off the runner's small screen, so that it is not shrunk to
fit that screen (`PL-2Y1L`).

## Where new code belongs

- A new physiological compartment or coupling → `core/`. Document its
  equations in `docs/MODEL.md` § "Equations" and its reference cases in
  `docs/VERIFICATION.md` § "Required tests" first, as `CLAUDE.md` requires.
- A new agent, patient or machine profile → a new validated, cited file under
  the matching subdirectory of `data/`, and any parsing support the file needs
  in `core/parameters.py`. A new agent or machine is also listed by its id in
  `AGENT_DATA_FILENAMES` or `MACHINE_DATA_FILENAMES` there, because nothing
  loads a file those lists do not name. Do not hardcode its values in `core/`.
  A compartment takes such a value as a required argument, with no default
  that restates it. `BreathingCircuit` takes its volume this way (`PL-M85T`).
- A number the code needs → one home, and every use reads the number through
  its name. A scientific value lives in a cited data file under `data/`. A
  factor between units lives in `core/units.py`. Any other number is a
  module-level constant in the module that owns the quantity. Other modules
  import that constant and never declare it a second time. The literal check
  (`tools/literal_home_check.py`) rejects the two forms that a copy takes. The
  first is a bare numeric literal other than 0, 1 and 2, anywhere under
  `src/anesthesia_sim/`. The second is a numeric constant defined in more than
  one module. The check's baseline lists the literals that existed before the
  check, and the baseline only shrinks. A finding names any constant with the
  same value. It does not decide whether that constant is the same quantity,
  which stays the reader's call (`PL-40SJ`).
- A new View → a class in `app/views.py`. The class is a `QWidget`, satisfies
  the `View` protocol in `app/view_contract.py`, and is built from a
  `ViewContext` alone. It is drawn from each `ViewTick`, which it is handed
  on a drawn frame and on a halt. A View that shows a run's values builds its
  own widget for each run that the tick names, and writes it whole from that
  run's `RunPresentation` on every tick. It asks for a change to shared state
  or to a run's setting through the context's requests, and it never holds
  that state itself. A View never shows a value from the unconditional set, the
  values that `docs/INTERFACE.md` § "Minimum displayed outputs" requires on screen
  at all times. The module docstring of `app/view_contract.py` states the
  contract, and `ConcentrationView` is the example to read from end to end.
  What the View shows is computed in a module of its own under `app/` that
  imports no toolkit and has a unit test, as `app/agent_cost.py` is. The widget
  that draws it goes in a `qt_` module of its own, as `app/qt_agent_cost.py` is.
  Then give the View a tag, written as a literal in `app/view_registry.py`.
  Beside the tag, add a `RegisteredView` entry that names the class as its
  factory. Saved layouts name a View by its tag, so the tag never changes.
  When a View is renamed or removed, its tag goes into `RETIRED_TAGS` with the
  release that retired it. That old tag is never registered again
  (`PL-R1WQ`). Each Area holds one View, and its chooser lists the new kind
  of View at once (`PL-50PZ`). A test builds the View, checks it against the
  protocol, and checks that it reads back the state it saves
  (`tests/integration/test_view_contract.py`). Another test in that file
  hands the new kind every state of its walk after each other one, so the
  View is checked for a value left from an earlier state without being
  named (`PL-RF2S`). When the View reads a new field of `ViewTick` or of a
  value it carries, add a state to that walk's table that changes the field.
- A new display panel or control → three places. What the panel *claims* goes
  in `app/dashboard_frame.py`, as a plain value with a test in
  `tests/unit/test_dashboard_frame.py`. The widget that draws it goes in
  `app/qt_widgets.py`, and that widget decides nothing. The code that places
  it goes in `app/run_view.py` or `app/simulation_view.py`.
  When a panel of one run states a value that only a frame can compute, the
  panel is also a field of `RunValues` in `app/run_presentation.py`, so that a
  halt writes it with the run's other values. Give that field a withheld form:
  what it shows when a halt comes before any frame has drawn since the run
  started over.

  To choose between `app/run_view.py` and `app/simulation_view.py`, first ask
  *whose* panel it is. A panel that states a particular run's numbers, and
  that must stay on screen in every layout, belongs to `RunView`. Such panels
  include the readouts, the transport, and the record of what was changed
  during the run. Each run gets its own `RunView`, and the dashboard places
  the panel by looping over its runs. A panel of one run that a user may
  place in an Area belongs to a View instead, as the setting controls and the
  accounting panel do.

  A panel about the chart that both runs are drawn on belongs to
  `SimulationView` or to the chart View that draws it. Such panels include an
  axis, a legend, a reference, and the compartment selection. A chart's time
  window belongs to that chart View alone (`PL-L59K`). A control that asks one
  question of the whole case, rather than of either run, also belongs to
  `SimulationView`. The marks editor is the worked example (`PL-LPLD`). It
  writes each mark to every displayed run, so that the copies the controllers
  hold stay equal. The editor sits in the Bookmarks View rather than in a
  window, and the dashboard keeps what the user has entered in it, so every
  copy of the View shows the same entry (`PL-CHX0`). The branch control is the
  second example (`PL-VKJW`). The instants it offers are the trunk's
  keyframes, the marks the trunk has
  passed, and the instant at which the paused trunk stands. A copy of it in
  each run would give a branch a control that could
  only refuse. The bookmarks and the branch control are shown in Views. The
  dashboard's shared part (`SimulationView`) works out what they show and
  hands it to each View of the case on the tick, as a
  `view_contract.CasePresentation` (`PL-9YPR`, `PL-RF2S`). Getting this routing wrong misleads the user. A run's panel
  put on the dashboard would state one branch's numbers over both runs. A
  shared control duplicated into each run would let a user interpret a
  comparison under two different settings.

  In `app/run_view.py` or `app/simulation_view.py`, read only what
  `SimulationSnapshot` already carries and what a `DrawnWindow` already
  returns. A window holds its states per substance. A trace addresses one
  value in those states as a `RecordedSeries`, not as a named field. A
  `RecordedSeries` is a pair of a substance and a `RecordedQuantity`. If the
  UI needs a value that does not exist yet, add it in `app/controller.py`,
  and compute it in `core/`, never in the view. A panel that needs the run,
  rather than the instant, asks
  `SimulationController.drawn_window(start_s, stop_s, columns)` for the span
  it draws. It never asks for the whole run. § "Data flow" says why.

  **For anything an Area holds, the View contract replaces the routing question
  of *whose* panel it is.** That question belongs to the fixed layout, where it
  routes a surface by which of two containers holds it. An Area holds one View,
  and any View can occupy any Area, so inside an Area the question has no
  answer. For a View, follow the new-View entry above (`PL-TH35`). This entry
  still decides **where the code goes** for what stays outside the Areas: the
  unconditional region. The setting controls were a second such surface until
  `PL-2KXB` made them a View. The bookmarks and the branch control were a
  third until `PL-9YPR` made them Views. Inside an
  Area, this entry's *reason* still applies, though its routing does not. A
  run's panel must not state one branch's numbers over both runs. A control
  shared between runs must not be duplicated into each run. Both are properties
  of the value rather than of the container, so they apply to a View exactly as
  they apply to a panel today. The project's rule file for interface areas
  (`.claude/rules/ui-areas.md`) decides **what shape a View is in**, and it
  loads with any file under `app/`, `layout/` or `data/workspaces/`. A View is
  a widget that is given what it draws. It does not assume its size, its
  neighbors, or that it is alone.

  Breaking a surface out into a second top-level window is wanted but not
  scheduled. `ROADMAP.md` § "Explicitly out of scope for v0.6.0" says where it
  stands. Once it is built, the routing question gains a second half: *which
  window* a surface is instantiated in. Until then, `app/area_layout.py` builds
  every Area in the main window. `docs/INTERFACE.md` § "Minimum displayed
  outputs" answers the *which window* half, not this entry.
- A new way of *rendering* a value that a user interprets →
  `app/formatting.py`. Examples are a unit, a decimal count, or a marker for
  what the display cannot resolve. Write it as a pure function with its own
  test, and record the reason in `docs/INTERFACE.md` § "Displayed precision".
- A new stylesheet, or a change to how a widget is styled → a function in
  `app/stylesheets.py` that returns the stylesheet string. The function
  composes the string from the values in `app/theme.py`, and it is called
  where `setStyleSheet` is called. A new color is first added as a token in
  `app/theme.py`. Neither module imports the toolkit.
  `tests/unit/test_stylesheets.py` requires every `setStyleSheet` call under
  `app/` to pass a composer (`PL-Y4YX`). A widget may paint a color from a
  palette role, such as an entry's fill or a check box's indicator. That
  color is declared with `qt_widgets.declare_interface_colours` instead,
  never with a stylesheet (`.claude/rules/ui-color.md`). An edge that Qt's
  Fusion style works out from a palette role, and that misses its contrast
  minimum, is drawn over in `app/qt_style.py`'s `InterfaceStyle`
  (`PL-NVT4`).
- A new chart series, or a change to how one is drawn → two modules. What the
  series *claims* goes in `app/chart_frame.py`. How pyqtgraph paints it goes in
  `app/qt_chart.py`. A new *compartment* trace is declared in
  `chart_frame.COMPARTMENT_TRACES`. Its entry there gives the quantity the
  trace draws and how it is drawn. The words that name the trace and the gloss
  its hover text carries are read by that quantity from
  `run_series.COMPARTMENT_NAMES` and `run_series.COMPARTMENT_GLOSSES`, which
  the readout reads too, so a new compartment also needs an entry in each
  (`PL-GRC6`). The table belongs to the
  chart, not to any one run. `assemble_chart_frame` reads it once per run, for
  the substance that the run's snapshot names. The run is recorded under that
  substance's identifier. `ChartFrame.visible` is the dashboard's
  `CompartmentSelection`. The legend shows that selection and asks to change
  it, but does not hold it (`PL-VN6M`). Once more than one run is on the chart,
  `ChartFrame.visible` is that selection narrowed by `compared_compartments` to
  `COMPARED_COMPARTMENT_CAP`. So `app/qt_chart.py` keeps one curve per run per
  trace and moves each curve to match. Nothing is edited directly. The *width*
  of a curve is read through `chart_frame.run_trace_style`. That function takes
  the width that the table declares for the compartment, and draws the first of
  two runs wider.
  While two runs are drawn, that width is the run's own channel. The table
  records what a compartment looks like, so a new trace declares no width for a
  run.

  A series that draws no state of the run stays out of that table by
  construction. Examples are a clinical reference and a control mark. A
  reference is placed by `app/chart_frame.py` and drawn by `app/qt_chart.py`,
  and it reads no state of the run. A control mark is a third kind of series,
  for a stronger version of the same reason: it draws no value at all, only a
  simulated time.
  A series outside the table must meet a labeling requirement instead.
  `docs/INTERFACE.md` § "Interface boundary" sets that requirement in place of the
  drawn-point rule. A trace of a *derived* quantity with a domain, such as the
  wash-in ratio, also stays out of the table. The table binds a line to one
  `RecordedSeries`, and a value that is sometimes absent has no such series to
  bind to. Such a trace must state its domain instead, at the point of display
  and in `docs/INTERFACE.md`. For the wash-in ratio, that statement is in
  `docs/INTERFACE.md` § "F_A/F_I as a displayed ratio".
