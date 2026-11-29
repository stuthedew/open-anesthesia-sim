---
id: PL-2DMD
title: In a window 1136 by 760 px, each readout card's large value overlaps the multiple-of-MAC line under it, and the bottom of a value such as 0.00% is cut off, seen under the offscreen test font with and without PL-NVT4's style; confirm on a real display
status: untriaged
feature: interface-design-review
added: 2026-11-29
filed-pr: 2388
---

**Problem.** In a window 1136 by 760 px, each readout card's large value overlaps the multiple-of-MAC line under it, and the bottom of a value such as 0.00% is cut off, seen under the offscreen test font with and without PL-NVT4's style; confirm on a real display

**Found 2026-11-29** by the review of `PL-NVT4`'s change, which drew the
dashboard at nine window sizes under the offscreen platform, the smallest of
them 1136 by 760 px. At that size, in every readout card
the large value overlaps the multiple-of-MAC line under it, and the bottom of
the value's glyphs is cut off. The same pixels appear with and without
`PL-NVT4`'s style, so that change did not cause it. The offscreen font only
approximates the font on a real display, so the first step is to confirm it
there, and to find the smallest window size at which it happens. A value
whose digits are cut off can be misread.
