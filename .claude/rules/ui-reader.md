---
paths:
  - "/src/anesthesia_sim/app/**"
---

# Who reads this screen

**An anesthesia clinician.** Assume what a first-year anesthesia resident
already has: MAC, MAC-awake and the endpoint difference between them, what a
tissue compartment is, what a partition coefficient does, why a vessel-rich
group fills before fat (project owner, 2026-09-05 and 2026-09-08: "the audience
is an anesthesia provider, not a lay reader").

**So do not explain the domain on screen.** An explanation talks down to a
specialist, and a panel that has to be read before the plot can be seen is a
worse instrument than a clean one, however correct each sentence is
(`PL-6580`).

## What the safety standard asks for here, and what discharges it

`CLAUDE.md`'s clinical-output standard asks for traceability, model identity,
units and the line between modelled and measured. Meet it with **labels, units,
named reference values and axis titles**, not with sentences.
`format_mac_reference` in `src/anesthesia_sim/app/formatting.py` is the pattern:
it writes "1 MAC sevoflurane (age 40) = 1.8%", with no explanation beside it.

When you find yourself writing a sentence to satisfy the standard, ask which
label, unit, axis title or reference value would carry it instead. If none can,
the statement belongs in `docs/INTERFACE.md`, which holds the full form of each.

## Standing text and conditional text are different categories

**Standing** text renders on every run: section titles, legend rows, axis
titles, reference values, the educational-use disclaimer. Limit this text,
because each addition is small and nothing adds them up.

**Conditional** text appears only when its condition holds: a refused setting, a
run halted at the supported length, traces off the top of the axis, no
compartment selected. A sentence is appropriate there, because it reaches the
reader at the moment they need it. Keep a warning conditional: one that is
always visible stops being seen.

## Before adding any standing text to `app/`

1. Would a trained anesthesia clinician already know this? Then it does not go
   on screen at all.
2. Can a label, unit, axis title or reference value carry it? Then use that.
3. Is it a caveat about what the *model* does that this reader could not infer?
   Then it goes in `docs/MODEL.md`, with a label pointing at the quantity it
   qualifies.
4. Only if it passes all three does it earn a sentence, and that sentence is
   conditional text, tied to the state it warns about, unless it cannot be.

Trim in the change that adds the text, and not in a later review (`PL-B89V`).
