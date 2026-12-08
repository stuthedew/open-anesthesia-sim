---
id: PL-T8P5
title: mac_axis_ticks takes a chart top unrelated to its MAC, and builds one tick per step up to that top, about 1e306 ticks for the smallest MAC under a 2.7% top
status: untriaged
feature: floating-point-domain
added: 2026-12-08
---

**Problem.** mac_axis_ticks takes a chart top unrelated to its MAC, and builds one tick per step up to that top, about 1e306 ticks for the smallest MAC under a 2.7% top

**Found 2026-12-08 by `PL-LHCL` step (d)**, when the draw in
`tests/unit/test_supported_range_edges.py` began to hand every function that
takes a `MacPercent` the values the type admits. `app/formatting.py`'s
`mac_axis_ticks(max_percent, mac_percent)` takes the chart's top as a plain
`float`, apart from the MAC. When no step in `MAC_AXIS_STEP_LADDER_MAC` keeps
the axis within `MAX_MAC_AXIS_INTERVALS`, it falls back to the coarsest step
and still builds one tick for each step up to the top. A top of 2.7% over the
smallest MAC that builds, about 5.6e-307%, asks for about 1e306 ticks, so the
call never returns.

**Not reachable from the interface today.** Both callers pass
`chart_axis_top_percent(mac, ceiling)`, a multiple of the same MAC, so the span
is at most the highest ceiling, 4.5 MAC. The draw therefore places the axis
against the standard top for the drawn MAC (`ALONGSIDE` in that test), as the
callers do.

**Likely fix.** Take the `ChartCeiling` instead of a free top, and compute the
top inside, so a caller cannot pass a top that disagrees with the MAC. Nine
test call sites and two callers in `app/chart_frame.py` and
`app/compartment_schematic.py` change. `tests/unit/test_formatting.py`'s test
that a top of zero or below gives no ticks would go, because a ceiling is
always above zero.
