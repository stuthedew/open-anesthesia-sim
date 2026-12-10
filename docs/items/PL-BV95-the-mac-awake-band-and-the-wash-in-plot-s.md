---
id: PL-BV95
title: The MAC-awake band and the wash-in plot's equilibrium line are named only in their legends, as the 1 MAC line was before PL-02Z0; name each on its plot
status: untriaged
feature: presentation-safety
added: 2026-12-10
filed-pr: 2423
---

**Problem.** The MAC-awake band and the wash-in plot's equilibrium line are named only in their legends, as the 1 MAC line was before PL-02Z0; name each on its plot

**Found 2026-12-10, building PL-02Z0.** The concentration chart now draws "1 MAC" just above the 1 MAC line's left end, under the traces (`ConcentrationChart` in `app/qt_chart.py`). The MAC-awake band on the same chart, and the equilibrium line on the wash-in plot (`WashInChart`), are still named only in their legends (`MAC_AWAKE_BAND_LEGEND_TEMPLATE`, `EQUILIBRIUM_LEGEND_LABEL`). A user whose eye is on the plot has to look away to the legend to tell either from a trace. PL-02Z0's brief lists the three direct-labelling sources it read, and the same placement rules apply: next to the mark, clear of each trace's newest value and of the axis labels, and drawn under the traces.

**Done when.** The MAC-awake band and the wash-in equilibrium line each carry their name on their plot, the name never hides a trace, and it is painted whole inside the plot at the plot's least size.
