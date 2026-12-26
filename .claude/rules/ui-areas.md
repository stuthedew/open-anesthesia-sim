---
paths:
  - "/src/anesthesia_sim/app/**"
  - "/src/anesthesia_sim/layout/**"
  - "/src/anesthesia_sim/data/workspaces/**"
---

# Every main UI element is a View that any Area can hold

The window is divided into non-overlapping, resizable **Areas**. Each Area holds
one **View**, and the arrangements are kept as **Workspaces** that a reader
switches between. **Any main UI element is built as a View that an Area can
hold** (project owner, 2026-09-16).

Start from `docs/ARCHITECTURE.md` § "Where new code belongs", which has the
route for a new View, and from the module docstring of
`src/anesthesia_sim/app/view_contract.py`, which states what a View is given,
what it saves, and what it owes when there is nothing to draw. Before building
a layout operation, read the list "Explicitly out of scope for v0.6.0" in
`ROADMAP.md` § "Completed: v0.6.0 - the layout is the reader's".

## Interchangeable, not merely movable

An Area holds *one View and nothing else*, and any View can occupy any Area. So
every View presents the same contract (project owner, 2026-09-16), and a change
that serves another purpose leaves that contract as it is.

**Give a View a new capability in a shape that every View could take.** For a
heading, a caption, a per-View control, or a way of saying "there is nothing to
show yet", ask whether the next View needs the same thing. Then give it a name
and a shape the next View could use, even while only one View does.

## What a View owes the Area that holds it

Ask one question of a change: **if a reader split, resized, closed, swapped or
replaced the Area holding this View, what would break?** Five answers recur.

1. **A View is given what it draws, and never reaches for it.** It is built
   from a `ViewContext` and drawn from each `ViewTick`.
   `ConcentrationChart.draw(frame)` is the pattern: it takes one value and
   holds no controller, no parent and no global.
2. **State that the rest of the dashboard draws from does not live inside the
   View.** Ask who owns a value when two Areas show the same View, or when the
   View is closed and reopened. `TraceLegend` is the instance to copy: it shows
   the `CompartmentSelection` that the dashboard owns, and asks for a change
   through `ViewContext.requests` (`PL-VN6M`). A View saves its own drawing
   settings through `save_state`.
3. **A View can be built more than once and assumes it is not alone.** Key
   nothing on "the" chart, "the" legend or a class-level mutable value.
4. **A View does not assume its size.** It declares the minimum it needs on its
   registry entry (`PL-K285`), and content taller than its Area scrolls inside
   the Area's `ViewScroll` (`PL-CBYS`). Fixed geometry is for a swatch whose
   size is the point (`_LineSwatch`), never for a layout.
5. **A required value never moves into something closeable.** `docs/INTERFACE.md`
   § "Minimum displayed outputs" lists the values that no Workspace may remove.
   They sit in their own region outside the Areas (`PL-NWTM`).

## Where the vocabulary is fixed

Use Area, View and Workspace for this project's three things and no other
words, in the code, the documents and the interface alike (project owner,
2026-09-17, ratified, over `Editor`, `Component` and `Widget`, `PL-GPYV`).
Blender's own editors keep their name, `Editor`, where
`docs/interface-provenance.md` describes Blender.

Read that document before assuming that a Blender behaviour carries over here.
Most of the differences exist because Blender's behaviour would be unsafe with
clinical values on screen.
