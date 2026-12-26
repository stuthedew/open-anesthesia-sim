---
id: PL-9WDN
title: The interface has no written design language: no type scale, spacing scale or rule for surfaces, colour and standing text, so each View is styled on its own and the whole reads as unprofessional
priority: P1
effort: M
status: needs-decision
classes: ux, planning
feature: interface-design-review
touches: src/anesthesia_sim/app/theme.py, src/anesthesia_sim/app/stylesheets.py, docs/INTERFACE.md
deferred-from: v0.8.0 - not safety or science (classes: ux, planning). The project owner chose on 2026-12-26 to start v0.8.0 rather than wait for the written design language, which he paused the same day. No user sees a wrong value from it, checked 2026-12-26 against the tree: its one open child PL-BV95 asks for the MAC-awake band and the wash-in equilibrium line to be named on their plots rather than only in their legends, so both are labelled today and no displayed value is wrong
added: 2026-11-26
payoff: a user meets one consistent screen, where size, spacing and colour each mean one thing, instead of surfaces styled one at a time
root-cause-of: PL-8PL4, PL-02Z0, PL-BV95
generator: live - no written rule says where a figure's mark carries its name, so each new mark can file the next item until this one writes the rule
misread: Where a mark on a figure gets its name: beside the mark, or only in a key away from it
---

**Problem.** The interface has no written design language: no type scale, spacing scale or rule for surfaces, colour and standing text, so each View is styled on its own and the whole reads as unprofessional

**How it was found.** Test-driving main at `971a9cb9` on 2026-11-26, the
project owner said the interface "still feels amateur" as a whole, that
iterating on it feels like polishing, and asked what UI/UX best practice is
for this kind of software and what a best-practice design language is.

**Why it matters.** A screen that looks unfinished costs a teaching tool its
credibility with the residents and faculty it is for, and each fix made to one
surface alone leaves the whole as uneven as before.

**What the screen shows, measured 2026-11-26** on the Maintenance Workspace
at 3h8m11s of a sevoflurane run, rendered offscreen at 1500 by 1000
(`/mnt/project-files/v0.7.0/design-language/1-now-annotated.png`):

1. The brightest element is the version string, in a yellow pill.
2. The readouts are seven separate rounded cards, and the control-change
   record is an eighth at a different height.
3. The concentration chart's legend is five lines of prose above the plot,
   naming line styles in words, so the plot gets about half its View.
4. The schematic carries six standing caption lines.
5. The largest block of saturated colour is the share bar (`PL-8PL4`).
6. View headings are 12 px bold, smaller than the 14 px readout labels.
7. The Parameters View nests cards inside its panel, and each value sits
   above its slider.
8. Half the schematic's Area is empty while the chart is cramped.

Visible widgets alone use 10 combinations of size, weight, slant and colour,
at 12, 13, 14 and 22 px, before the chart's and the schematic's painted text.
Nothing written states which size, weight or surface a new element takes, so
each View chose its own.

**What a design language is.** It is a short written set of rules that every
surface follows: a type scale, a spacing scale, one way to make a surface,
colour roles with fixed meanings, and the patterns for things that recur, such
as a readout, a chart and a control.

**Sources read in full on 2026-11-26, and what each gives.**

1. Apple Human Interface Guidelines, Typography
   (https://developer.apple.com/design/human-interface-guidelines/typography):
   macOS body text is 13 pt and the minimum 10 pt; the built-in macOS styles
   are Title 3 15 pt, Headline 13 pt bold, Body 13, Callout 12, Subheadline 11
   and Footnote 10. "Minimize the number of typefaces you use", and "Adjust
   font weight, size, and color as needed to emphasize important information".
2. Apple HIG, Color: "Avoid using the same color to mean different things."
   Layout: "Group related items ... you might use negative space, container
   shapes, or separator lines", and "Align elements to make them easier to
   scan".
3. Nielsen Norman Group, visual hierarchy
   (https://www.nngroup.com/articles/visual-hierarchy-ux-definition/): use
   "no more than 3 sizes"; "Don't use too many colors"; a container helps
   grouping, but "These additional elements can create visual clutter, so use
   them sparingly"; check the result with a squint test and with target users.
4. Nielsen's heuristics (https://www.nngroup.com/articles/ten-usability-heuristics/):
   number 8, "Every extra unit of information in an interface competes with
   the relevant units of information"; number 4, consistency and standards.
5. Nielsen Norman Group, aesthetic-usability effect
   (https://www.nngroup.com/articles/aesthetic-usability-effect/): users
   perceive attractive products as more usable, and the effect "can mask UI
   problems during usability testing". So looks are worth paying for, and
   are not evidence of usability.
6. ISA-101 high-performance HMI, as described in "Going Gray: A New HMI
   Standard" (https://control.com/technical-articles/going-gray/): "Color
   should be used sparingly and only where attention is needed such as alarms
   and abnormal equipment and / or instrument modes or states", on mostly
   grey graphics. The standard itself is paywalled and was not read.
7. Wilke, Fundamentals of Data Visualization (https://clauswilke.com/dataviz/),
   ch. 19 and 20: avoid "coloring for the sake of coloring", and "Whenever
   possible, design your figures so they don't need a legend", by labelling
   lines directly.
8. IBM Carbon, spacing and type (carbon-design-system/carbon-website on
   GitHub): a spacing scale of 2, 4, 8, 12, 16, 24, 32 px and up, and a
   "productive" type set for "product spaces, where users benefit from a more
   condensed treatment of content to maintain focus on tasks".

**Recommendation, put to the owner 2026-11-26.** Stop correcting surfaces one
at a time. Run planned-milestone item 33, the interface pass, which
`ROADMAP.md` already places right after v0.7.0, and start it by writing the
design language below into one short document, with its values as tokens in
`app/theme.py` and a check that refuses a size, colour or radius outside them.
Then restyle every surface against it in one pass. Do not adopt a third-party
design system whole: Carbon and Material are web systems, and their Qt ports
are outside dependencies. Borrow their scales instead.

[superseded 2026-12-26: the nine draft rules, seven here and two added on
2026-11-27 below, are replaced by the eight rules of the design round of
2026-12-24.]

1. Neutral chrome. Colour only for agent identity (ISO 5360), compartment
   identity in data, and a state that needs attention.
2. One family, two weights, three text sizes taken from the macOS styles
   (11, 13 and 15 px), plus one size for readout values. No italics to carry
   meaning.
3. Group by space and alignment, with one level of container. The readouts
   become one strip, and no card sits inside another.
4. One spacing scale in steps of 4 and 8 px.
5. Charts label their own lines and reference lines; no legend block.
6. A label, unit or axis title carries meaning; any longer explanation goes
   behind an information button (`.claude/rules/ui-reader.md`).
7. Controls and required values stay in one place across Workspaces, which
   `PL-YS8M` raises for the Parameters controls.

`/mnt/project-files/v0.7.0/design-language/2-restyle-mockup.png` is an HTML
mock-up of the same screen and values under these rules. It is a starting
point for item 33's design round, not a decided look.

**Answered 2026-11-27: the interface pass is the next feature after v0.7.0,
and it starts with this design language** (project owner, 2026-11-27,
ratified, over going on correcting one surface at a time). He answered "Agree
with recs" in this thread and "Agree with best practice" in the project chat.
The seven rules above are the starting draft for item 33's design round, not
decided values: the round settles the sizes, the spacing steps and the
colours, then writes them as tokens and a check before any surface is
restyled.

[superseded 2026-12-26: answered beneath the design round below.]
**Decision needed.** Item 33's design round, after the v0.7.0 cut: the type
sizes, spacing steps, container rule and colour meanings of the design
language, drafted from the seven rules above and shown as one annotated screen
before any token is written. `blocked-by` cannot say "after a release is cut",
because a version there waits only for the milestone to be scoped, so the wait
is stated here and in `ROADMAP.md` item 33.

**Generator check.** None recorded. The open `interface-design-review` items
each fix one surface's own fault. Whether the missing design language caused
three or more of them is for item 33's design round to judge, because that
round reads each of them against the draft rules.

**Done when.** One short document states the design language: the type
sizes and weights, the spacing steps, the one level of container, what colour
may mean, how charts label their lines, and where standing text goes. Its
values are tokens in `app/theme.py`, and a check refuses a size, colour or
radius in `app/` that is not one of them. Restyling each surface against it is
item 33's later work, filed as items in its design round.

**Added 2026-11-27: two more draft rules for item 33's design round**
(`PL-HWZK`). They join the seven above as a starting draft.

8. A label is a noun of one to three words in sentence case, with no full
   stop. Siemens iX, form-field labels
   (https://ix.siemens.io/docs/guidelines/language/forms-and-form-fields/form-field-labels,
   read 2026-11-27): "Use short labels, ideally 1-3 words", "Use nouns, not
   verbs, for labels whenever possible", and "Use sentence casing for all
   labels without periods".
9. Every control is either a setting or an action. A control that describes
   something the user did is neither (project owner, 2026-11-27; the owner's
   own rule, with no published source).

The design round also settles look, wording and placement from cited sources,
under the rule that replaced the placeholder rule on 2026-11-27
(`.claude/rules/instruction-writing.md` rule 14).

**Design round, 2026-12-24: the values, each settled from a source or a
measurement.** The owner answered on 2026-12-26, as the end of this item
records. What the interface uses now comes first, then the sources, then the recommendation.

**What the interface uses now**, measured on `54748f7c` with Qt's offscreen
platform in the Inter font (sevoflurane at 2%, 15 minutes):

1. Each shipped Workspace shows 10 combinations of size, weight, slant and
   color, and Maintenance with two runs shows 11. Text is 12, 13, 14 and 22 px.
   Section headings are 12 px bold, smaller than the 14 px readout labels.
2. `app/theme.py` uses spacings of 2, 4, 6, 8, 12, 14 and 16 px, and
   `app/stylesheets.py` adds 10 px. Corners are rounded by 2, 8, 10 and 12 px.
3. The teal of the filled part of a slider (`ACCENT`, `#17A192`) is almost the
   color of the Alveolar trace (`#159789`): their contrast is 1.13:1.
   Maintenance shows both at once. `PRIMARY` (`#176B87`) is the color of the
   Circuit trace, and also of the current tab's line and of a selected menu
   row.
4. `app/main.py` sets no font, so unsized text follows the desktop: 13 px San
   Francisco on a Mac, 12 px Inter in the container, and DejaVu Sans on the CI
   runner.
5. A readout's width changes as its digits change. At 22 px semibold Inter,
   "1.11%" is 55 px wide and "0.88%" is 71 px. With tabular digits (one width
   for every digit) both are 71 px.

**What the sources say.** Each page or guideline below was read on 2026-12-24.
The comparison starts with simulators, then Blender, then the platform guides,
as `.claude/rules/expert-review.md` asks.

1. **Gas Man** (Philip JH, two annotated figures at
   https://atlasofscience.org/gas-man-computer-simulation-mimics/). The graph
   names each curve with a letter on the curve, in the curve's color, and also
   keeps a column of check boxes that show and hide the curves.
2. **Blender.** Its interface guidelines
   (https://developer.blender.org/docs/features/interface/human_interface_guidelines/,
   pages "Color" and "Best Practices") say to avoid accent colors where the
   user's attention is not needed, and to keep the interface calm. Blender has
   shipped Inter as its default interface font since version 4.0
   (https://developer.blender.org/docs/release_notes/4.0/user_interface/). Its
   source sets panel titles and widget text at one size
   (`UI_DEFAULT_TITLE_POINTS` and `UI_DEFAULT_TEXT_POINTS` in
   `UI_interface_c.hh`, both 11).
3. **Microsoft Windows**
   (https://learn.microsoft.com/en-us/windows/apps/design/signature-experiences/typography,
   and the pages "geometry", "color" and `basics/content-basics`). Caption text
   is 12 px and body text 14 px, and the strong form of body text is 14 px
   semibold. The least sizes are 12 px regular and 14 px semibold. "Italic is
   excluded because it can reduce readability and legibility, particularly for
   people with dyslexia." Controls and in-page boxes have 4 px corners.
   Spacings are 8, 12 and 16 px. It recommends the Windows default font.
4. **Apple** (https://developer.apple.com/design/human-interface-guidelines/,
   pages "Typography", "Color", "Layout" and "Boxes"). The macOS default is
   13 pt and the minimum 10 pt. A headline is body size in bold. "Avoid using
   the same color to mean different things." "Adding nested boxes to define
   subgroups can make your interface feel busy and constrained." Color the
   background of the prominent button only, not of several controls. A custom
   font is allowed when it is legible.
5. **GNOME** (https://developer.gnome.org/hig/guidelines/typography.html).
   Minimize the number of sizes and weights, and avoid italics. Its default
   font is built from Inter. It recommends the system font, and sizes that
   follow the user's own text setting.
6. **IBM Carbon** (`carbon-design-system/carbon-website`, pages "Spacing",
   "Type sets" and "Color"). Its type set for product screens is based on
   14 px. Its spacing steps begin 2, 4, 8, 12, 16 and 24 px. It allows a dark
   header over a light page.
7. **Nielsen Norman Group.** Use no more than three sizes
   (https://www.nngroup.com/articles/visual-hierarchy-ux-definition/). Borders
   and boxes that only decorate add clutter
   (https://www.nngroup.com/articles/common-region/). Information that a task
   depends on does not go in a tooltip, which a touch screen does not normally
   open (https://www.nngroup.com/articles/tooltip-guidelines/).
8. **NUREG-0700 Rev. 3** (https://www.osti.gov/servlets/purl/1644018), on
   displays in general. Characters should be at least 16 minutes of arc high
   (1.3.1-4), and italic faces are to be avoided (1.3.1-2). "Each curve should
   be identified directly by an adjacent label rather than by a separate
   legend", except where curves are too close together (1.2.5-2). Each color
   represents one category of data (1.3.8-9). A display should have no
   unnecessary borders (1.3.7-3). These guidelines are about reading a screen,
   so they apply to a modeled value as much as to a live one.
9. **Wilke**, *Fundamentals of Data Visualization*, § 20.2
   (https://clauswilke.com/dataviz/redundant-coding.html). A legend always puts
   an extra burden on the reader, so label a line directly. A name printed in a
   color that is too light is hard to read.
10. **The NCSA article whose style the owner likes** (`PL-HS9M`) gives no size,
    spacing or color. The look itself was sampled from its screenshots on
    2026-11-10.

**Why body text is 14 px and not the draft's 13.** Inter's capitals are 0.73
of its size. The table gives their height in minutes of arc, against
NUREG-0700's minimum of 16. Its guideline 11.3.1.2-3 gives 50 cm as the least
viewing distance.

| Screen and distance | 11 px | 12 px | 13 px | 14 px |
| --- | --- | --- | --- | --- |
| 14-inch laptop, 1366 by 768, 50 cm | 12.5 | 13.6 | 14.8 | 15.9 |
| 24-inch monitor, 1920 by 1080, 60 cm | 12.7 | 13.8 | 15.0 | 16.1 |
| 14-inch MacBook, 1512 by 982 points, 50 cm | 11.0 | 12.0 | 13.0 | 14.0 |

14 px is the first size to reach the minimum on the first two screens, to
within a tenth of a minute. On the MacBook none of these sizes reaches it, and
14 px comes closest. 12 px is below the minimum on all three, so no number is
set in it. The draft's 11 px is below Microsoft's least size as well.

**Whether 14 px fits.** The height of the concentration chart's plot was
measured with body text and the reference values at 14 px, the names in the
chart's key at 12 px, and the key's row captions and line-style words removed.
One run is shown.

| Workspace and window | Plot now | Plot at 14 px |
| --- | --- | --- |
| Default, 1366 by 768 | 265 px | 257 px |
| Induction, 1366 by 768 | 250 px | 233 px |
| Maintenance, 1366 by 768 | 226 px | 233 px |
| Default, 1440 by 900 | 397 px | 389 px |
| Induction, 1440 by 900 | 397 px | 365 px |
| Maintenance, 1440 by 900 | 382 px | 365 px |

The same measurement showed three more costs:

1. The narrowest width the window can take grows from 1170 to 1236 px with one
   run, and from 1261 to 1343 px with two.
2. With two runs at 1366 by 768, the page scrolls 160 px in Maintenance, up
   from 78 px, and 305 px in Default, up from 253 px. At 13 px, the size a Mac
   gives the text today, it already scrolls 146 px and 290 px. No card had been
   removed yet in any of these figures.
3. The schematic's compartment names do not fit at 14 px. The View scrolled
   sideways by 64 px at 1366 by 768. With the names at 12 px it fits.

**Recommendation (session, 2026-12-24; ratified 2026-12-26).** Adopt
the eight rules below, and draw them as one annotated screen before any code is
written. They replace the nine draft rules above.

1. **Type.** One font, Inter, shipped with the app. Three sizes: 22 px semibold
   for a readout's value, 14 px for body text, and 12 px for small text. A
   heading is 14 px semibold. There are two weights, regular and semibold, and
   no italics. Every number and its unit is 14 px or larger. Small text is for a
   gloss under a name, a caption, the names in the chart's key and the names on
   the schematic. Digits are tabular wherever a value changes in place.
2. **Spacing.** The steps are 2, 4, 8, 12, 16 and 24 px. Use 4 px inside a
   group, 8 px between a control and its neighbor, 12 px between groups, and
   16 px from the window's edge to its content. 2 px is only for the inside of
   a control and the focus ring.
3. **Surfaces.** An Area is the only box. It is white on a white page, with a
   1 px `GRIDLINE` border, a title strip of `#F8F9FB` and 4 px corners. The
   readouts and the control-change record form one strip with thin dividers
   instead of eight cards. The parameters lose their cards. No box sits inside
   an Area, and a corner is square where two edges meet. A round handle or a
   round button keeps its circle.
4. **Color.** Each color has one job. Ink (`INK`) is for text, and gray
   (`MUTED`) for secondary text. Navy `#224063` is for what a user can act on
   or has selected: the filled part of a slider, the current tab's line, a
   selected row, and one filled button at a time. Brown (`WARNING`) keeps the
   jobs that `docs/INTERFACE.md` gives it, the disclaimer included. The
   ISO 5360 color appears only on the control that names the agent, so the
   version label loses its yellow. A compartment's color appears only on that
   compartment's own line, container and share bar. "Running" and "Valid"
   become ink, because the word carries the state.
5. **Charts.** Each line, band and mark carries its name next to it. A name is
   written in ink and joined to its line by a short leader in the line's color,
   because the Alveolar and Muscle colors are 3.61:1 and 3.43:1 on white, and
   text needs 4.5:1. Where lines end too close together, the names spread apart
   and the leaders lead back to them. The check boxes stay on screen in one
   group, as the owner decided on 2026-09-13 (`PL-YTX9`) and as Gas Man has
   them. Each shows its line sample and its compartment name, and no longer
   spells out the line style, which the sample has shown since `PL-THXF`. A
   screen reader still hears the style.
6. **Standing text.** A label, a unit or an axis title carries the meaning
   first. An explanation goes behind the round "i" button, which opens it in the
   page on a click, Space or Enter, and never only on hover. Every statement that
   `docs/INTERFACE.md` requires stays on screen in full.
7. **Labels.** A label is a noun of one to three words in sentence case with no
   full stop, and every control is a setting or an action (draft rules 8
   and 9).
8. **Place.** A required value and a control keep one place in every Workspace
   (draft rule 7).

**Decided in the round, with the reason.**

- **Inter is shipped with the app rather than taken from the system.** Blender
  does this, while Microsoft and GNOME recommend the system font. Blender ranks
  first here because it is the closer product. Shipping the font also gives
  every computer the same text widths, where the Mac, the container and CI now
  measure three different fonts. Inter is under the SIL Open Font License 1.1,
  which allows bundling with a copy of the license. The variable font file is
  877 KB (the copy in `google/fonts`).
- **The NCSA style's navy band across the top is left out.** The top row holds
  the run's state, and the brown of "Stopped — simulation error" is 1.57:1 to
  2.27:1 on the band's two navies, where text needs 4.5:1. The gray labels there
  are 2.14:1 to 3.09:1. So a navy row needs a second set of text, alert and
  control colors. On 2026-09-20 the owner ratified one palette over adding a
  second one for dark screens (`PL-KRZW`). A band in a row of its own costs
  about 33 px, one line of 14 px text with 8 px above and below. Maintenance has
  24 px to spare at 1366 by 768.
  The rest of that style is kept: the white page, the thin borders, the title
  strips, the 4 px corners and the navy accent.
- **The disclaimer keeps its color**, because the project owner decided that on
  2026-09-14 (`docs/INTERFACE.md` § "Color as a cue: agent colors and the alert
  color").
- **No standing line moves in this round.** Some of the schematic's caption
  lines guard against misreading a container's height as an amount. The item
  that restyles each surface lists the lines it would move behind the "i"
  button, and puts to the owner any that guard against misreading a value.

**What this does not settle.**

- **`PL-C14T`** (the schematic held at 110 px with two runs) still needs one of
  its three routes. At 1366 by 768 its notice now asks for 174 px, so it is
  64 px short. Removing the cards returns part of that, and 14 px text takes
  some back.
- **A larger desktop text size.** The app's unsized text follows the desktop's
  font setting today, and a fixed size would stop that. The item that builds the
  tokens has to scale all three sizes together with the desktop's setting, or
  record why Qt cannot.
- **`PL-MF90`** (choose one token set and one component set) loses its first half
  to this item. The type, spacing, surfaces and accent are decided here, and it
  keeps the controls with every state and the four domain components.

**What follows a go-ahead.** One annotated screen comes first. Then these are
filed as items: the document (`docs/DESIGN_LANGUAGE.md`, one page) with the
tokens and the check, and one restyling item for each surface. The tokens become
three closed sets in `app/theme.py`, one each for type, spacing and corners, so
that a style can only name a member. `tools/contrast_check.py` already refuses a
color outside the theme. The new check refuses a type size, a spacing or a
corner in `app/` that is not a member.

**Generator check, answered 2026-12-24.** This item is the cause of three others
that found the same fault, one mark at a time: a mark on a figure was named only
in a key or a list away from it. They are `PL-8PL4` (the share bar's segments),
`PL-02Z0` (the 1 MAC line) and `PL-BV95` (the MAC-awake band and the equilibrium
line, still open). No written rule said where a mark's name goes, so each figure
chose, and each new mark can file the next item until rule 5 is written. The
other `interface-design-review` items were compared with the draft rules by
title, and by brief where the title concerned type, surfaces or a key. Three more
touch the rules, and each has a cause of its own: `PL-PZD9` (a reason drawn at
the size of a value), `PL-K4CZ` (the key taller than the plot) and `PL-T8DF` (a
line outside its panel).

**Decision needed (2026-12-24).** Whether to go ahead with the eight rules and
draw the annotated screen.

**Answered 2026-12-26: go ahead with the eight rules** (project owner,
2026-12-26, ratified, over the nine draft rules and over leaving each surface
styled on its own). His words were "Agree with best practice", in reply to the
recommendation. That covers the two choices the reply named as ones he might
overrule: the navy band is left out, and Inter is shipped with the app.

**What is still his to judge** is the annotated screen, which comes before any
token is written. This item stays claimed, and its pull request stays a draft,
until he has seen it.

**The annotated screen, 2026-12-26.** It is
`/mnt/project-files/v0.8.0/design-language/new-screen-annotated.png`, with the
plain version beside it (`new-screen.png`) and the page that draws both in
`source/`. It is an HTML mock-up of Maintenance with one run, and its lines and
values come from the simulator (sevoflurane at 2%, 15 minutes).

A script read every piece of text on the mock-up. It found the three sizes, the
two weights and no italics, and no two texts overlapped at 1440 by 900 or at
1366 by 768. Every line of text on today's screen is still there except the
key's three row captions, the line-style words and the build number after the
version.

**What drawing it settled.** Each point narrows a rule above and changes none.

1. **Line names need a column of their own (rule 5).** The names sit between
   the end of the run and the ×MAC axis, 130 px wide. At 1440 by 900 the lines'
   area is 440 px wide, down from 578 px, and 373 px high, up from 334 px. The
   time axis has no tick in that column, and the 1 MAC line and the MAC-awake
   band end where the run ends, so the column is not taken for time that has
   not been simulated.
2. **The control-change mark stays named in the key (rule 5).** The chart can
   draw 24 of these marks (`MAX_CHART_CONTROL_MARKS`), and a name at each would
   collide. NUREG-0700 guideline 1.2.5-2 makes the same exception for curves
   that are too close together. The branch mark keeps its own name on the plot,
   which is one of the two cues that tell it from a control change.
3. **Tabular digits are for values only (rule 1).** Inter's tabular setting
   also widens the hyphen, so "Vessel-rich group" is drawn with gaps around it.
4. **The schematic's five caption lines become three (rule 6)**, because two
   pairs fit on one line each at 14 px. The words are the same. At 1366 by 768
   the containers are then 63 px high and every caption is in view. Today they
   are 72 px high, and four caption lines are below the edge of the View.
5. **The filled button is Pause while the run plays and Start while it does
   not (rule 4)**, because that is the one action the state is waiting for.
6. **`docs/INTERFACE.md` § "Color as a cue" says that the header carries the
   agent's color.** The item that restyles the version label changes that
   sentence. ISO 5360 asks that a color be the right one where it is used, so
   leaving it off the label breaks nothing the section relies on.

The mock-up does not show two runs, the Default and Induction Workspaces, a
stopped run or the other two agents. Each restyling item draws its own surface
in those states.

**The screen was not accepted, and the work is set aside, 2026-12-26** (project
owner, 2026-12-26). His words were "eh. It's a polished turd. i don't have any
more energy for this at the moment." So no token, check or restyling item is
built from that screen. He did not say whether the eight rules still apply, so
treat them as open too.

**Do not ask him about this item until he raises it again.** He gave no reason
beyond those words. The session's own reading, which he has not confirmed, is
that the mock-up kept today's layout and every line of standing text, and
changed only type, color and boxes. A round that resumes this starts with what
the screen is for and what it can leave out or move, before it draws anything.

**Decision needed (set aside 2026-12-26).** What the interface's design
direction is. **Recommendation:** none is owed while the item is set aside,
because the last one was not accepted and its replacement needs new design work.
