---
id: PL-JD10
title: The alveolar-ventilation input records no gas condition, so Lerou and Booij's 3.601 L/min and today's stored 4.0 L/min may differ by 10.7%
priority: P1
effort: S
status: untriaged
classes: safety
deferred-from: v0.8.0 - not live: checked 2026-12-26 against the tree, nothing yet stores the specified ventilation and today's stored 4.0 L/min drives the only shipped body, so no user sees a value mixed between two gas conditions until PL-PTYM builds the new body
added: 2026-12-26
filed-pr: 2501
payoff: the ventilation that drives the alveolar rise is stored in the condition the model says it is in, so the displayed wash-in is not 10 percent out
---

**Problem.** The alveolar-ventilation input records no gas condition, so Lerou and Booij's 3.601 L/min and today's stored 4.0 L/min may differ by 10.7%

**Problem.** `docs/MODEL.md` § "Units and symbols" states that every gas volume
and flow in the model is in litres at 20 °C and 760 mmHg, dry. The stored
alveolar ventilation of 4.0 L/min in `data/patients/reference_adult.json` comes
from the Gas Man default patient and records no gas condition. The v0.8.0
specification puts Lerou and Booij's 3.601 L/min in the same slot, and that
figure is at body temperature, saturated. Lerou and Booij's own factor
(`K_BSAD` = 0.89273, Table 1, p. 15) puts it at 3.215 L/min in the model's
stated condition, 10.7% lower.

**How it was found.** A blind generalist review pass on the v0.8.0
specification, 2026-12-26 (`PL-5PNY`).

**Why it matters.** Alveolar ventilation sets how fast the alveolar fraction
rises, and 10.7% of it is larger than the whole wash-in shift the specification
reports, where one cohort already sits at 0.70 standard deviations below its
published mean. A ventilation at one condition driving volumes at another is a
unit error that produces a plausible number, which is the failure the
safety-critical standard names.

**What was tried.** The Gas Man Workbook's patient page (p. 127) gives the
ventilation with no condition beside it. `docs/MODEL.md` already converts an oxygen
uptake from STPD to BTPS where it accounts for gas exchange, so the document
handles conditions elsewhere and not here.

**Done when** `docs/PARAMETERS.md` records the gas condition of the stored
alveolar ventilation, `docs/MODEL.md` says whether the model's ventilation is
at ambient dry or body saturated, and the specified 3.601 L/min is stored in
whichever condition that is.

**Generator check.** Two values share the fault, today's 4.0 L/min and the
specified 3.601. Any later ventilation equation would share it too, because the
respiratory literature publishes ventilation at body conditions and this model
declares ambient, so recording the condition once in `docs/PARAMETERS.md` is
what stops it recurring.
