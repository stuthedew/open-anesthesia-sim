---
id: PL-W5J2
title: Where a scroll box's keyboard focus ring crosses its vertical scroll bar's handle, which PL-NVT4 fills in MUTED, the ring changes those pixels by only 2.3:1 instead of 3:1, and while the pointer is on the handle the handle turns INK and that stretch of the ring vanishes into it
status: untriaged
feature: chrome-colour-audit
added: 2026-11-29
filed-pr: 2388
---

**Problem.** Where a scroll box's keyboard focus ring crosses its vertical scroll bar's handle, which PL-NVT4 fills in MUTED, the ring changes those pixels by only 2.3:1 instead of 3:1, and while the pointer is on the handle the handle turns INK and that stretch of the ring vanishes into it

**Found 2026-11-29** by the review of `PL-NVT4`'s change, measured under the
offscreen platform with the style installed. The `FocusRing` on the chart key
box, on each View's scroll area and on the page runs its right side over the
vertical scroll bar. Where it crosses the handle, the focus changes those
pixels from `MUTED` to `INK`, which is 2.30:1. On the panel the same ring
changes by 11.5:1. Before `PL-NVT4` the handle was near-white, so the whole
ring changed by about 11:1. The ring still shows on the other three sides, so
WCAG 2.2 SC 2.4.7 is met. `FocusRing`'s docstring holds every pixel of the
ring to a 3:1 change, after SC 2.4.13, and that is not true along the handle.
