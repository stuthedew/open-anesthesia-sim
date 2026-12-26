---
paths:
  - "/src/anesthesia_sim/core/**"
---

# The bar for `core/`: it should read like the domain

A clinician who knows uptake and distribution should recognize the physiology
in the code without a translation step: names that match the literature, units
carried in the identifier (`gas_volume_l`, `alveolar_ventilation_l_min`), and
the equation visible rather than buried under its own guards. Where a guard, a
facade or a naming choice makes the model harder to see, the model wins.

**"Would a reader who knows the domain guess this?"** is the test for a name or
a boundary.

This is the bar for how the code reads. `CLAUDE.md`'s safety-critical
clinical-output standard still decides what the code must establish before it
produces a number.

## The instance to read first

**Read `src/anesthesia_sim/core/tissue.py` end to end before adding or changing
a compartment.** It is the fullest instance of the pattern. Notice what its
state record holds and what it leaves out, how it refuses a bad field at every
write, how each property cites the section of `docs/MODEL.md` that defines its
equation, and what `advance()` says about the conditions it raises on.
`time_constant_s` is there for the reader and not for the arithmetic, and its
docstring says so. A method like that is worth keeping.

## A quantity with a check of its own is a type, checked once

**Parse, don't validate** (project owner, 2026-10-04, `PL-M7QH`). A value whose
check is its own, such as a supported range or a whole count, enters `core/`
through a constructor that runs the check and returns a type nothing else
produces. Every signature and record field past that point takes the type.
Nothing downstream checks the `float` again, so the equations stay clear of
guards. A check repeated at each way in fails when a new way in forgets it
(`PL-HSFV`).

**Read `FreshGasFlow` in `src/anesthesia_sim/core/supported_ranges.py` before
writing another.** Two facts about Python shape the pattern:

- A `NewType` is erased at run time, so it proves nothing about a range. Use
  one only where there is no range to prove, as `MacMultiple` does.
- Arithmetic on a `float` subclass returns a plain `float`. Check a derived
  value where it becomes a guarded parameter, by building the type there.

**Where it stops.** A record that refuses its own fields at every write is
already a parsed type for them, as `tissue.py`'s `__setattr__` shows. A relation
between fields belongs to the record that holds them, and not to any one
quantity: tissue flows that sum to cardiac output, or an amount that must not
exceed a compartment's capacity. The shared sign-and-finiteness guards in
`src/anesthesia_sim/core/validation.py` stay with each record that holds the
field, until a record is found that lets a bad sign through (`PL-0YYV`). That
happened for the stored amounts of agent, which are now `AgentAmount`
(`PL-LHCL`).
