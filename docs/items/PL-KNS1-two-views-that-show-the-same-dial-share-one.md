---
id: PL-KNS1
title: Two Views that show the same dial share one preview, so one can end the other's or call a value that is in force not applied
priority: P3
effort: S
status: ready
classes: defect
feature: implicit-state-machines
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/views.py
deferred-from: v0.8.0 - found on 2026-12-26 by the reviews of PL-DV2W; needs the same dial in two Areas at once, and no curve or value is wrong
added: 2026-12-26
filed-pr: 2466
payoff: a preview's label is true whichever View set the dial
---

**Problem.** Two Views that show the same dial share one preview, so one can end the other's or call a value that is in force not applied

**What happens.** A run keeps one preview for each control, so two setting controls Views that show the same dial share it. Two cases follow from that, both seen on `main` and after `PL-DV2W`:

1. A handle is held in one View while a value for the same control is typed in the other. Whichever ends first takes the preview away from the other, which then holds a value that the charts do not draw.
2. 6.0 is typed in one View and not applied, and the other View then sets 6.0. The charts go on drawing a preview labeled "not applied", for a value that is now in force.

**Why it matters.** In the second case the label is false until the first box is closed. The curves are right in both, because a preview of the setting in force matches the run. Each case needs the same dial in two Areas at once.

**Done when.** A preview ends only for the dial that asked for it, in whichever View, no preview is labeled "not applied" for the setting in force, and a test covers each case.

**Generator check.** No new cause. `PL-DV2W` made a preview name its control, and this is the same fact with the View left out. Ask whether the key should be the View and the control together.

**How it was found.** Two adversarial reviews of `PL-DV2W` on 2026-12-26 drove the real dashboard on Qt's offscreen platform.
