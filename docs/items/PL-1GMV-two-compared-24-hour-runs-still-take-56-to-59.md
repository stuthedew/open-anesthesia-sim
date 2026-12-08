---
id: PL-1GMV
title: Two compared 24-hour runs still take 56 to 59 ms a frame on a GitHub macOS runner after PL-N7CP, above the 50 ms that keeps a dragged dial's preview within 0.1 s; the rest of the 24-hour cost is the extra points drawn and each run's fraction series
priority: P3
effort: M
status: ready
classes: perf
feature: frame-cost-harness
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/chart_frame.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-08
filed-pr: 2411
payoff: the charts keep up with a dragged dial when two 24-hour runs are compared on a Mac
---

**Problem.** Two compared 24-hour runs still take 56 to 59 ms a frame on a GitHub macOS runner after PL-N7CP, above the 50 ms that keeps a dragged dial's preview within 0.1 s; the rest of the 24-hour cost is the extra points drawn and each run's fraction series

**Measured 2026-12-08**, with `tests/benchmarks/frame_cost.py --runs 2 --warm-up-minutes 1400` on a throwaway workflow on GitHub's `macos-latest` runner (Apple M1, virtual, offscreen). The interface part of a frame (assembly and paint) took a median of 59.3 and 56.2 ms in two rounds after `PL-N7CP`, against 166.5 and 161.7 ms before it. On a thread's cloud container (4 CPUs, Intel Xeon at 2.30 GHz) it took 45.1 to 49.9 ms, against 92.2 to 94.8 ms before. The workflow file is `/mnt/project-files/v0.7.0/pl-n7cp/n7cp-mac-frame-cost.yml` in the project's shared folder. The runner is not the owner's Mac, and how close the two are was not measured.

**Where the rest of the cost is.** The same frame over one hour takes 26.5 to 28.7 ms on the container. A profile of both (`profile_diff.py` in the same folder) shows the 24-hour frame drawing about 48% more points: `RunDefinition.state_at` runs 18,705 times against 12,599, and `Concentration.__new__` 112,460 times against 75,824. Each drawn point costs its conversions to percent and MAC, the off-scale check and Qt's drawing. Each run's fraction series over 86,400 seconds adds about 3 ms, which is bound by memory: reading it through a numpy strided copy was tried and saved nothing. The extra points are inferred to be the peaks, troughs and crossings added between columns, which a longer window holds more of; this was not counted directly.

**Why it matters.** `docs/INTERFACE.md` § "A preview of an unapplied setting" promises the charts follow a dragged dial within 0.1 s while a frame takes less than 50 ms. A slower frame is followed by a pause as long as itself, so the interface stays correct, but the preview falls behind the hand late in a long case when two runs are compared.

**First step.** Count the drawn points by kind (column edges, peaks and troughs, crossings) for a 1-hour and a 24-hour window, to confirm where the extra points come from. Then weigh two routes: keep the run that is not being dragged from being rebuilt every frame, or make each drawn point cheaper. A cache of drawn values is stale-state risk on a displayed clinical value, so it needs a test that the cached window matches a fresh one.

**Generator check.** Not a generator. It is the remainder of `PL-N7CP`'s measurement, one cost on one path, and no head's `misread:` names the cost of a drawn point.

**Done when.** A whole frame with two compared 24-hour runs, chart frame and drawing included, takes less than 50 ms on the macOS runner, and a test holds the change that brought it there.
