---
paths:
  - "/src/anesthesia_sim/app/**"
---

# No simulation calculation in a UI callback

Where a callback under `app/` touches the model, it does one of two things.
It reads a snapshot from `core/`, through the controller, and draws it; or it
forwards what the reader set to a controller setter. It computes no model
quantity: no concentration, MAC multiple, flow, volume, time constant or
rate, and no third value made from two the snapshot already holds. If a
number would need `docs/MODEL.md` to explain it, `core/` computes it and the
interface reads it (project owner, 2026-10-03, ratified, `PL-ZYHX`).

A presentation transformation is allowed. It lives in a module of its own that
loads no toolkit, so that it is tested: `app/formatting.py` turns a fraction
into the percent and the multiple of 1 MAC that a reader sees, at the precision
`docs/INTERFACE.md` § "Displayed precision" derives.

`tools/import_boundary_check.py` checks which modules a file may import
(`PL-CD5H`). Nothing checks what a callback computes with the values it is
given, so that is yours to judge.
