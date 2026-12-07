---
id: PL-VBFS
title: The control changes box's keyboard focus ring touches the first letter of its empty-state line, No settings changed yet in this run.
status: untriaged
feature: interface-design-review
added: 2026-11-29
filed-pr: 2388
---

**Problem.** The control changes box's keyboard focus ring touches the first letter of its empty-state line, No settings changed yet in this run.

**Found 2026-11-29** by the review of `PL-NVT4`'s change, under the offscreen
platform. When Tab reaches the control changes box before any setting has
changed, its `FocusRing` touches the first letter of the line "No settings
changed yet in this run." The same happens without `PL-NVT4`'s style.
