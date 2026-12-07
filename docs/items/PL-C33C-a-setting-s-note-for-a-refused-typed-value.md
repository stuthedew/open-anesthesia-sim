---
id: PL-C33C
title: A setting's note for a refused typed value could offer the nearest steps for the user to pick, such as 6.5 and 6.6 for 6.55
priority: P3
effort: M
status: ready
classes: feature, ux
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, docs/INTERFACE.md, tests/integration/test_qt_widgets.py
added: 2026-11-29
filed-pr: 2389
payoff: a user who types a value between two steps can pick the nearest step instead of typing again
---

**Problem.** When the user presses Return on typed text that is not one of a setting's steps, the note below the box could offer the steps nearest to it as choices to pick, such as 6.5 L/min and 6.6 L/min for "6.55". Nielsen Norman Group's "Error-Message Guidelines" ask, "If possible, guess the correct action and let users pick it from a small list of fixes" (https://www.nngroup.com/articles/error-message-guidelines/, read 2026-11-29). The note now names the range and the step and leaves the user to type again (`PL-KCQX`).

**What it must keep.** Nothing may be applied until the user picks a choice, because the safety standard refuses to put a value the user did not enter on the dial without saying so. A choice for text that is not a number, such as "6,5", would be a guess at what the user meant, so it may be better to offer choices only for a number outside the range or between two steps. The note is drawn over the page and lets clicks through (`qt_widgets.EntryNote`), so choices in it would need the note to take clicks and keyboard focus.

**Why it matters.** A user who typed a value between two steps, or past the range, has to work out the nearest step and type again. Offering it saves that step and the chance of a second wrong entry.

**Done when.** After Return on a number that is not a step, the note offers the nearest steps as choices that a pointer and the keyboard can pick, a pick applies only that step, and nothing applies until the user picks. A test shows each of these.

**How it was found.** Checking `PL-KCQX`'s wording against the guidelines above, 2026-11-29.
