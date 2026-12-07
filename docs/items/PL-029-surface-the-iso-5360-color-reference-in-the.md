---
id: PL-029
title: Surface the ISO 5360 color reference in the interface
priority: P3
effort: S
status: ready
classes: ux, docs
feature: vaporizer-controls
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/theme.py
deferred-from: v0.7.0 - a visible new control in the header, and v0.7.0 waits only on the owner's test drive, so the coordinator placed it after the cut on 2026-12-07
added: 2026-08-24
not-delegable: the work is choosing a surface that keyboard and touch users can reach, and a command reading run_view.py for standard_color_name passes equally for a hover-only tooltip, the surface the brief rules out
---

> **Groomed 2026-09-22 (`PL-Y4YG`): still owed; the surface has moved to Qt.**
> Nothing in the interface reads `standard_color_name`,
> `standard_color_munsell` or `standard_color_pantone` yet;
> `tests/unit/test_theme.py` is their only reader. The badge's writer is now
> `RunView._apply_agent_color_scheme` in `app/run_view.py`:
> `.claude/rules/ui-color.md` makes it the only writer of the ISO 5360
> identity pair and `tools/agent_identity_check.py` reads it to learn the
> identity set, so the name and source belong beside that method rather than
> in a second writer. `touches` names `app/run_view.py` in place of
> `app/simulation_view.py`. The **First step**'s trade-off is now Qt's:
> `setToolTip` is still hover-only, so a tooltip fails **Done when** for touch
> users, and `setAccessibleDescription` is exposed to assistive technology
> through `QAccessible` without being drawn. Visible text, or something a tap
> or a key reveals, is what can pass it.

**Problem.** `AgentColorScheme` records `standard_color_name`,
`standard_color_munsell`, and `standard_color_pantone` for every agent, but
nothing in the interface reads them. A user sees a colored badge with no
indication that the color reproduces a cited standard rather than being
decoration.
**Why it matters.** Not a correctness defect — the provenance is recorded in
`app/theme.py` and `docs/MODEL.md`. But a simulator that deliberately
reproduces a real safety feature teaches more when it says so: a user who
does not already know the ISO 5360 color convention cannot learn it from an
unlabeled colored badge.
**Where.** `app/simulation_view.py` (header badge and dropdown),
`app/theme.py`.
**First step.** Decide the surface. A tooltip on the badge is cheapest and
adds no persistent clutter, but tooltips are invisible to touch users and
usually to screen-reader users.
**Done when.** The agent's standard color name and its ISO 5360 source are
discoverable from the interface without reading the source, and the chosen
surface works for keyboard and touch users.

**Checked 2026-11-22** against `d4e8200`: still applies. Outside `app/theme.py`, nothing under `src/` reads `standard_color_name` or `standard_color_munsell`, so the interface still does not say that the agent colour is the ISO 5360 one.

**Surface researched 2026-12-07, and the build deferred until after the v0.7.0 cut.** Four guides agree that a tooltip may carry supplementary text such as this, and that it cannot be the only way to reach it on a touch screen. Nielsen Norman Group, "Tooltip Guidelines" (2019, https://www.nngroup.com/articles/tooltip-guidelines/): tooltips "are not normally available on touchscreens", and the touch alternative is a popup tip opened by touch or click on a "?" or "i" icon. GNOME HIG, Tooltips (https://developer.gnome.org/hig/patterns/feedback/tooltips.html): tooltips "aren't always accessible (such as when using a touch device)". Microsoft Learn, Tooltips (https://learn.microsoft.com/en-us/windows/apps/design/controls/tooltips): tooltip text "must be supplemental", and important text goes "directly in the UI". W3C, Understanding SC 1.4.13 (https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html): content shown on hover should also show on keyboard focus, and must be dismissible, hoverable and persistent. Apple's HIG, Offering help (https://developer.apple.com/design/human-interface-guidelines/offering-help), gives tooltips 60 to 75 characters and offers a popover tip for more. So the surface that meets **Done when** is a small "i" button beside the agent selector and beside the locked agent chip, which opens a short note on a click, a tap, or Enter or Space, such as "Yellow is the ISO 5360:2016 color for sevoflurane, as on its bottles and vaporizer." The same text can be the button's tooltip. A tooltip alone fails the touch half of **Done when**. The button adds a visible control to the header, so its layout must be tested in both CI fonts.

The coordinator decided on 2026-12-07 to build it after the v0.7.0 cut, so that the screen the owner is test-driving does not change under him, as for `PL-9WDN` and `PL-C14T`.
