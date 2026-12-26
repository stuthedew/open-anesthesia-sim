---
paths:
  - "/src/**"
  - "/tests/**"
  - "/docs/MODEL.md"
  - "/docs/INTERFACE.md"
  - "/docs/VERIFICATION.md"
  - "/docs/PARAMETERS.md"
  - "/docs/references/**"
---

# Where a value came from, and what a docstring owes a reader

## A reference implementation is not a source

A **reference implementation measured nothing**. Gas Man is this project's
reference implementation, and a paper that reprints its parameter set, such as
De Wolf et al. 2012 or Weber et al. 2021, measured nothing either. "It comes
from Gas Man" names a program's parameter set and not a measurement, in a reply
as much as in a file. Where a stored value is one of theirs, say so, name what
the primary literature reports instead, and give the difference.

Such a value may still be *adopted* as the authority for a constant, on a
recorded decision, and some are. `python3 tools/source_tier_counts.py` lists
them, so check it before saying that the practice is refused here.

Read `docs/PARAMETERS.md` § "Source hierarchy: what may be cited as the
authority for a value" before you write or review a provenance note. It holds
the three tiers, and what a note owes for an adopted value: the tier, why no
primary source was adopted, and, where one was available, whose decision it was
and when.

## What a docstring and an error message owe a reader

**A function that refuses says so.** Its docstring names which conditions it
rejects and which exception it raises.
`AlveolarCompartment.set_alveolar_ventilation` is the shape: it names what it
rejects, and points at `src/anesthesia_sim/core/supported_ranges.py` rather than
restating the range.

**A refusal names what was refused.** An error message states the condition,
the value that failed it, and where to read why the limit sits where it does.
`src/anesthesia_sim/core/supported_ranges.py` is the worked example, and `shown`
in `src/anesthesia_sim/core/checked_number.py` writes the value.

**A refusal a user reads also says what to do next**, such as the range a
setting must fall in, or the action that clears the state (project owner,
2026-11-27, ratified, over naming the condition and the value alone, from
NUREG-0700 Rev. 3 guideline 2.7.3-1, `PL-HWZK`).

Each of these adds a fact that a reader cannot get anywhere else. Add that fact
and no commentary around it.

## Write these files plainly

`.claude/rules/plain-writing.md` decides how every text is worded. These parts
apply only with one of these files open (`PL-GDN7`).

**Where each kind of statement goes.**

- `docs/MODEL.md` is written for a clinician, and holds no note for developers
  (`PL-48MX`). State a model limitation only where it could change what a
  clinician concludes from a displayed value (`PL-BS6N`).
- `docs/VERIFICATION.md` holds the numerical method, and the tests that hold
  the model to its statements (`PL-6PPZ`).
- `docs/PARAMETERS.md` holds a stored value's source and the evidence behind a
  limitation.
- `docs/PARAMETERS.md` and `docs/INTERFACE.md` may end a section with a note
  for developers, which names the tests and code behind it. The paragraph opens
  with "**For developers.**" (`PL-W8FL`).
- Decision history goes in the item.

**Take the reason for a chosen value from a record.** Where a docstring, a
comment or a note for developers explains a chosen value, such as a tolerance
or a limit, take the reason from the code or test that uses the value, or from
a cited record. When the reason is not at hand, trace the value's history
first, with `git log -S` and the items. Search for the value as the code
writes it: a 0.5% tolerance was `5e-3` in the test that used it. When the
trace finds no reason, file an item for the missing record, and say in the
text what the trace found. Never state a reason that no record holds.

**A paragraph of `docs/MODEL.md`**, for a clinician. The project owner accepted
it on 2026-11-04 (`PL-ZDZ0`).

"The smallest change the MAC readout can show is therefore 0.018
percentage points of sevoflurane, 0.0117 of isoflurane and 0.066 of desflurane,
never less than the percent readout's. The two readouts round separately, so
the MAC value can occasionally change while the percent stays the same."

**A docstring**, for a developer. Say what the function returns or does, with
its unit, then what it refuses, then anything a developer would get wrong
without being told. Leave out what the signature, the body or a named type
already shows. Write each part in whole sentences.

"Return this group's blood flow $`Q_i = f_iQ`$ at a cardiac output, in
L/min. `docs/MODEL.md` § "Blood flow to the tissue groups" defines it. The group stores no flow
of its own, so no write can leave its flow out of step with the cardiac output
(`PL-HQF5`). Raises: TypeError: `cardiac_output_l_min` was not built as a
`CardiacOutput` (`core/supported_ranges.py`)."
