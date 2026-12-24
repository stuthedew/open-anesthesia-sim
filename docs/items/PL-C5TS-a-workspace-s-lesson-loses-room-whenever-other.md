---
id: PL-C5TS
title: A Workspace's lesson loses room whenever other content on the page grows with what it shows, and each such state is found by a defect before a test finds it
priority: P1
effort: M
status: done
classes: defect, ux
feature: presentation-safety
milestone: v0.7.4
touches: src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/dashboard_frame.py, tests/integration/simulation_view/test_simulation_view_page.py, docs/INTERFACE.md
deferred-from: v0.7.0 - filed after the gate froze; a design change held until after the cut at the coordinator's word, and not safety or science
added: 2026-12-07
closed: 2026-12-24
pr: 2443
filed-pr: 2402
payoff: a Workspace's lesson keeps the room it needs whatever the page is showing, and a new state is caught by a test before a user meets it
tests: tests/integration/simulation_view/test_simulation_view_page.py::test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state, tests/integration/simulation_view/test_simulation_view_page.py::test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason
root-cause-of: PL-2DMD, PL-11K6, PL-KCQX, PL-YXBZ, PL-95TL
generator: spent - check: test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state walks the states the page can show and fails where one takes the lesson's room that docs/INTERFACE.md does not record, and test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason fails where a banner has no state; the five banners the walk does not reach are PL-CLT6
misread: How much room a Workspace's lesson has while other content on the page grows with what it shows
---

**Problem.** A Workspace's lesson, such as Induction's wash-in plot or Maintenance's compartment containers, gets the height that the rest of the page leaves it. Other content on the page changes size with what it shows: the run's banner above the Areas opens and closes, a View can show a note, a refusal can quote what the user typed, the readout rows grow in a narrow window, and each platform draws in a different font. `PL-R0BJ` pinned the height budget at the 1366 by 700 reference window and closed on 2026-10-25, with each test measuring the page in one state. Four defects since then each found one more state in which the lesson lost room or a value was cut off:

1. `PL-2DMD`, filed 2026-11-29. In a window 1136 by 760 px, each readout card's value overlapped the line under it and was cut off, because the readout rows were given less height than their text needs at that width.
2. `PL-11K6`, filed 2026-11-29. A refused setting's banner pushed Induction's wash-in plot out of its Area at 1440 by 900 and Maintenance's containers out at 1366 by 768.
3. `PL-KCQX`, filed 2026-11-29. The line under an open setting box pushed the same two lessons out of their Areas.
4. `PL-YXBZ`, filed 2026-11-29. A long paste, quoted whole in the banner, could make the banner wider than the window.

`PL-95TL`, filed 2026-12-07 and open, asks the same question of a halted run's banner and of two compared runs' banners. The fit tests in `tests/integration/simulation_view/test_simulation_view_page.py` each measure one state: `test_each_shipped_workspace_shows_its_lesson_whole_with_one_run`, `test_each_shipped_workspace_shows_its_lesson_whole_while_a_setting_is_typed` and `test_each_shipped_workspace_shows_its_lesson_whole_and_uncovered_while_a_typed_value_is_refused`.

**Why it matters.** The banner shows at the moments a user most needs the plot: a refused setting, the countdown to the longest supported run, and a halt (`PL-11K6`). `docs/INTERFACE.md` § "Values that must stay reachable" now lets the lesson scroll inside its own Area by the banner's height at two window sizes, and says so (`PL-11K6`, decided 2026-12-07). A state that no test measured can still push a value out of view or cut it off, which `CLAUDE.md`'s safety-critical standard counts as a failure. This is the shape of the cause that `PL-RF2S` removed from the run's values: the fixes so far each added a test of one more state, and the next state was found by the next defect.

**Found by.** The design review of the four busiest interface files (`PL-DZHD`, 2026-12-07), as the one group of past defects whose design change was never built.

**Research, 2026-12-07.** Each source was read on that date.

1. Gas Man was searched first, as `.claude/rules/expert-review.md` asks. A web search for how Gas Man places its messages found nothing to read. Its source repository, `rasman/gasmanonline`, could not be reached from the session, and the project's Gas Man comparison of 2026-11-13 (`/mnt/project-files/v0.7.0/gasman-comparison/report.md`) does not cover messages.
2. Blender's manual, "Status Bar" (https://docs.blender.org/manual/en/latest/interface/window_system/status_bar.html). A report message, "Informational messages or warnings, such as after saving a file", appears in the status bar at the bottom of the window. Report messages "disappear after a short time", and a click on one shows "the full message in the Info Editor". So a report takes no room from the editors.
3. GNOME Human Interface Guidelines, "Banners" (https://developer.gnome.org/hig/patterns/feedback/banners.html) and "Toasts" (https://developer.gnome.org/hig/patterns/feedback/toasts.html). A banner is for "persistent states", and its title "should be short and to the point". "Don't use a banner to communicate events, one-time messages, or short-lived states: use notifications or toasts instead." A toast is "transient and user dismissible", is "typically ... shown in response to a user action", and sits "towards the bottom of their parent window" rather than "over a particular area".
4. web.dev, "Optimize Cumulative Layout Shift" (https://web.dev/articles/optimize-cls), a guide for web pages rather than a product. For a banner that would shift the content below it: "reserve sufficient space in the viewport for it in advance ... Alternatively, ensure the element is not part of the document flow by overlaying the content where this makes sense."

**What the research means here.** The run's banner carries two kinds of message. Some are states: a halt, a stop at the longest supported run and the countdown to it. Others are events, each the answer to something the user just did: a refused setting, a refused typed value, a refused preview. The GNOME guidelines give the two kinds different homes, and Blender reports where the report takes no room from the editors. The project already took the overlay route once: `PL-KCQX` replaced the line under a setting box with `qt_widgets.EntryNote`, a note raised over the window's other widgets, so it pushes nothing.

**Decision needed, after the v0.7.0 cut.** Where a run's events and states are reported, so that the room a Workspace's lesson has no longer depends on what else the page is showing. The banner is a required output in `docs/INTERFACE.md` § "Minimum displayed outputs", so where it sits and how much of it shows is the owner's call (`PL-KBBJ`). The options, each with what a user would see:

1. **Keep the banner where it is, and test every state.** The user sees no change: at the two smallest listed sizes the lesson still scrolls inside its Area while a banner shows. One test replaces the three one-state tests. It builds its states from the types that decide what the page shows (`RunStatus`, each kind of refusal, one or two runs, the longest text a refusal can quote, the narrowest window the page allows, and both fonts that CI draws in), so that a new state is a new value the test reaches instead of a new test somebody has to think of.
2. **Report events as a transient note that takes no room, and keep the banner for states.** A refused setting would appear as a short note over the bottom of the window, as GNOME's toasts and Blender's report messages do, and the banner would show only a halt, a stop or a countdown, held to one line with the full text one click away. The lesson would then move only while the run is stopped or about to stop. This changes where a required output shows, and its one-line height must be measured against the 14 px and 24 px that `PL-11K6` found the two lessons have to spare. It still needs option 1's test, for the banner's states.
3. **Keep the banner's room while it is hidden.** The page would never move, but `PL-11K6` measured the banner and its spacing at 42 px, and the two lessons have only 14 px and 24 px to spare, so both lessons would scroll at those two sizes all the time, with or without a banner.

**Recommendation, 2026-12-24, after measuring both halves of option 2: option
1, and the banner's shape goes to the interface pass.** Option 2 asked for its
one-line height to be measured against the room the two lessons have. Both
halves of that height have now been measured, and together they sink it. The
text of a one-line banner is 15 px, which leaves Induction 8 px to spare and
Maintenance 3 px short. The click that option 2 puts the rest of the text
behind needs a control on that line, and the smallest one this app may draw is
24 px square: that is `theme.NOTE_BUTTON_SIDE`, the side of the round "i"
button, which is the minimum target size WCAG 2.2 success criterion 2.5.8 asks
for, so it cannot be made smaller. The button the halt banner already uses,
`FailureDetails.toggle`, reports a size hint of 29 px. So option 2's banner is
24 px at best, which leaves Induction 1 px short and Maintenance 12 px short,
and 29 px as the app draws such a button today, which leaves them 6 px and
17 px short. Option 2 therefore does not keep either lesson whole, which is what
it was recommended for.

Option 2 also carries a cost that was not written down before. It moves the
refused setting out of the banner and into a transient note, and the sentence
it moves is the one that tells a user that the value they typed did not take
effect: "The simulation is unchanged and keeps its previous setting." Today that
sentence stays in the banner until the next applied setting. GNOME's toasts are
"always transient", and the box's own note hides with the box
(`test_a_flow_left_in_its_box_as_text_that_is_not_a_step_is_reported_in_the_banner`
asserts it), so under option 2 nothing on screen would still say so once the
note had gone. A user who typed a fresh gas flow, looked away and came back
would read the setting in force as the one they typed. That is the hazard
`PL-KCQX` was built to remove, so option 2 cannot take the refusal out of the
banner unless something persistent keeps that word.

So the room has to come from somewhere other than the banner's own height.
Option 1 is what to build now: it changes nothing a user sees, and its one test
makes each state's loss a measured fact instead of the next defect. Where the
room comes from is the interface pass's question, with two candidates already
on the queue: `PL-9WDN`'s rule on standing text, which would return the height
of one of the schematic's six standing caption lines, and `PL-C14T`'s Area
budget in Maintenance at 1366 by 768. Neither height has been measured here.

**Done when.** One test builds every state from those types and checks each shipped Workspace's lesson at each listed window size in both fonts, and the three one-state tests are gone. Option 1 is what gets built: the measurements of 2026-12-24 leave it the only option standing, and it moves no required value, so it needs no decision of the owner's. Where the room for a whole lesson comes from stays open, under `PL-9WDN` and `PL-C14T`.

**Generator check.** This item is the head. The fact misread is how much room a Workspace's lesson has while other content on the page grows with what it shows. `PL-R0BJ` stated a narrower form of it, the budget at the 1366 by 700 reference window in compare mode, and its fix measured one state per test. Its four members are not repeated here. The four defects above were filed after it closed, so its fix did not hold, and `PL-95TL` is the fifth. No other head's `misread:` states this fact (`bin/docket generators --misread`, read 2026-12-07).

**Checked 2026-12-10** (`PL-2Y1L`). The macOS CI job measured the same loss on a Mac. Under Qt's `cocoa` platform on a GitHub macOS runner (run 48529379733 of a throwaway probe), a halted run's banner with its details open is 172 px tall at 1440 by 900, against 144 px in DejaVu Sans and 152 px in Inter. In the Induction Workspace that leaves the wash-in plot's Area a view 92 px tall for a plot 120 px tall, so no scroll position shows the plot whole on a Mac. In the Linux test fonts the view is 125 px (Inter) to 139 px (DejaVu Sans). With two runs compared and no banner, the view is 81 px in Inter and 82 px in DejaVu Sans at 1366 by 768, 1440 by 900 and 1536 by 864, for the same 120 px plot. `docs/INTERFACE.md` now records the macOS case, and the halted-details test accepts it only under `cocoa` at that one size.

**Held until after the v0.7.0 cut**, at the coordinator's word for every change this review recommends (2026-12-07). The lesson cannot be lost meanwhile: `docs/INTERFACE.md` already lets it scroll inside its own Area, and `PL-95TL` measures the banners nobody has measured.

**Measured 2026-12-24: a one-line banner is 15 px tall, which is enough for
Induction and 3 px short for Maintenance.** v0.7.0 was tagged on 2026-12-10, so
the hold above has lifted, and option 2 asked for this measurement before it
could be chosen. The shipped Workspaces were built offscreen in the container's
font, with one run at 300 s, and the room each lesson has left before its foot
leaves its Area was read at each step.

| What the banner shows | Its height | Induction at 1440 by 900 | Maintenance at 1366 by 768 |
| --- | --- | --- | --- |
| Nothing | 0 px | 14 px to spare, plot whole | 24 px to spare, containers whole |
| One short line, no details line | 15 px | 8 px to spare, plot whole | 3 px short, containers cut |
| A halted run, details closed | 65 px | 21 px short, plot cut | 32 px short, containers cut |

A one-line banner therefore keeps Induction's wash-in plot whole, and leaves
Maintenance's row of containers 3 px short. The two Workspaces lose different
amounts to the same banner because their Areas divide the lost height
differently. Three pixels is within the room that dropping one of the
schematic's six standing caption lines would return, which `PL-9WDN`'s draft
rule on standing text recommends for its own reasons.

**What the banner says today, read 2026-12-24.** A halted run's banner is one
paragraph of four sentences: "Simulation stopped — the model produced a value
it cannot hold, such as a negative amount of agent. This is a fault in the
simulator, not a change in the patient. The values shown are the last completed
step. Reset to start a new run." It wraps to two lines at 1440 by 900, 30 px,
with the details line under it making 65 px. Option 2 would hold that to one
line and put the rest one click away, so the third sentence, which says that
the values on screen are the last completed step, would no longer be on screen
by itself. That is why the choice is the owner's.

**Research re-read 2026-12-24, and one source that could not be read on
2026-12-07 can be read now.**

1. Gas Man's own source, the closest analog, was unreachable from the session
   that researched this on 2026-12-07. It can be read now:
   `rasman/gasmanonline` at commit `d3a2dd3`. Gas Man's main window creates no
   status bar and shows no strip in its simulation views. Every message it has
   is a modal dialog: 31 `QMessageBox` calls in `src/gasman_main/gasdoc.cpp`, 5
   in `gasmainwindow.cpp` and 3 in `gaspanelview.cpp`, covering a file it
   cannot read, a scenario it cannot parse, and a condition changed during a
   replay. So the closest analog takes no height from its views for any
   message, state or event alike. It does that with a modal dialog, which
   interrupts, rather than with a transient note.
2. GNOME Human Interface Guidelines, Banners
   (https://developer.gnome.org/hig/patterns/feedback/banners.html), read in
   full. "A banner is a strip along the top of a view, which contains a title
   and an optional button. They are used to communicate persistent states."
   "Don't use a banner to communicate events, one-time messages, or
   short-lived states: use notifications or toasts instead." "Banners have a
   single title, which should be short and to the point ... Try to avoid
   lengthy explanations, and instead stick to precise factual statements." Our
   four-sentence halt banner is a lengthy explanation by that guideline, so
   option 2's one line is what the guideline already asks for.
3. GNOME Human Interface Guidelines, Toasts
   (https://developer.gnome.org/hig/patterns/feedback/toasts.html), read in
   full. "Toasts are popup banners that contain a label and sometimes a
   button. They are always transient and user dismissible." "Toasts are
   transient and are therefore best suited to communicating individual events,
   as opposed to ongoing states." "Toasts should be positioned towards the
   bottom of their parent window, and should be horizontally centered. They
   shouldn't be placed over a particular area."

**One conflict the research leaves.** GNOME puts a toast at the bottom of the
window, over whatever is there. This project refuses anything that floats over
the run rows and the readouts, and uses an inline disclosure instead
(`PL-029`). A toast for a refused setting would have to sit where it covers
neither, or take the shape `PL-KCQX` already built, a note raised beside the
box the user typed in.

**Measured 2026-12-24: the control that option 2's click needs.** The
measurement above read the text of a one-line banner, 15 px, with no control on
the line. A throwaway test then built the same page and read the two controls
the app could put there. `theme.NOTE_BUTTON_SIDE` is 24 px, the side of the
round "i" button beside the agent selector, and its comment records that this is
the minimum target size WCAG 2.2 success criterion 2.5.8 asks for, so no
smaller control is allowed. `FailureDetails.toggle`, the outlined "Show details"
button the halt banner already carries, reports a size hint and a minimum size
hint of 29 px. The recommendation above is revised on these two numbers.

**Built 2026-12-24: one test walks the states the page can show.**
`test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state` in
`tests/integration/simulation_view/test_simulation_view_page.py` replaces the
three one-state tests that option 1 named. It takes its states from
`_PAGE_STATES`, which the types that decide what the page shows give it: a halt
of each `FailureKind`, a run stopped at the supported run length, each refusal
that `dashboard_frame.notice` reports in the banner, the note a refused typed
value raises over the window, each setting card's open box, the longest text a
box takes quoted in a refusal, and one or two runs. A new member of
`FailureKind` becomes a new case without anybody writing a test for it, because
the halt states are built by a comprehension over the enum.

Each state is read from the page as one of four outcomes, worst last: the
lesson is whole on screen, it is whole once its own Area is scrolled, it is
taller than its Area's view so no scroll shows it whole, or it is not shown and
the Area's too-small notice stands in its place. `_LESSON_LOSES_ROOM` records
the worst outcome each state may reach at each window size, and a state that is
not in that record must show the lesson whole. So a state that comes to take
the lesson's room fails the test, and the failure names the state, the size,
how far below the Area's view the lesson's foot sits, and what to do. A state
that comes out better than its record passes, which is what lets one record
cover fonts that draw the banner at different heights.

**Measured 2026-12-24 in both Linux test fonts.** Each figure is how far below
its Area's view the lesson's foot sits, in the container's Inter and then in
CI's DejaVu Sans. "Whole" means the lesson fits. The window sizes are the ones
at which a Workspace must show its lesson whole with one run.

| State | Induction 1440 by 900 | Maintenance 1366 by 768 | The other four sizes |
| --- | --- | --- | --- |
| Nothing else shown, a box open, or a refused value's note | whole | whole | whole |
| A refused setting | 7 px, whole | 18 px, 2 px | whole |
| The longest text a box takes, refused | 7 px, whole | 18 px, 2 px | whole |
| A run stopped at the supported run length | whole | 12 px, whole | whole |
| A halt, each of the five kinds | 21 px, 9 px | 32 px, 16 px | whole |
| Two runs compared | 188 px, 182 px, taller than its Area | not shown | see below |

The banner and the page's spacing under it take 77 px in Inter and 74 px in
DejaVu Sans for a halt, 57 px for the supported run length, and 42 px and 40 px
for a refused setting. Every state that loses room is brought whole into view by
scrolling the lesson's own Area, except Induction with two runs, where the
wash-in plot is taller than its Area's view. With two runs the Maintenance
schematic is not shown at 1366 by 768 and at 1536 by 864 in either font, nor at
1440 by 900 in Inter, where its Area shows the too-small notice instead; in
DejaVu Sans at 1440 by 900 it is shown and is 385 px taller than its Area's
view, so that size is recorded as the cut outcome, which also permits the
notice. At 1920 by 1080 two runs leave each lesson whole once its Area is
scrolled, by 212 px and 177 px in Maintenance and 51 px and 32 px in Induction.

**Two findings the walk turned up.** First, the banner for a run stopped at the
supported run length takes the lesson's room at 1366 by 768 in Maintenance, and
`docs/INTERFACE.md` named only the refused setting's banner and the halted
run's. `PL-95TL` asked the question of the halted run's banner and of two
compared runs'; this is a third banner, and it is now recorded in that document
with what it costs. Second, the longest text a setting's box takes, quoted whole
in a refusal, leaves the banner as tall as a short refusal does at every width
tested, so `PL-YXBZ`'s fix holds in height as well as in width. That is recorded
in the document too.

**What the walk leaves out, and why.** A halt whose details the user has opened
is not in `_PAGE_STATES`. Which sizes then show the lesson whole depends on the
font, and macOS's own font cannot be measured in a session container, so a
record of one outcome per size could only be guessed for it.
`test_a_halted_run_s_open_details_move_each_lesson_no_further_than_the_banner_s_height`
checks that state in a way that does not depend on the font, and keeps what
only it checks: that the too-small notice names hiding the details first, and
that closing them gives the lesson back.

**What it costs to run.** The three tests it replaces ran 18 cases in 14.9 s.
The walk runs 72 cases in 78.5 s in Inter and 70.8 s in DejaVu Sans, so the
file's fit tests cost about a minute more each run. The whole suite takes about
16 minutes, so that is about 6% more, paid in the two Linux jobs and in the
macOS job.

**Shared helper moved.** `_a_failing_check` and
`_reject_the_next_accounting_check` moved from
`tests/integration/simulation_view/test_simulation_view_run_stops_itself.py`
into `tests/integration/simulation_view/simulation_view_support.py`, with no
change to either, so that the walk can drive a real accounting halt through the
core's own guard rather than build a second failing check beside the first.

**Blind review, two passes, 2026-12-24.** Both passes named the same first
fault: the walk's list of banner states was written out by hand, and
`dashboard_frame` writes nine banners rather than the four the walk reached.
The ones it misses are the three for a halt before any frame of the stopped run
has been drawn, the countdown towards the supported run length, and the wrapper
that puts a run's name in front of another banner while two runs show. Their
text is longer than the halt banner that already costs the Maintenance lesson
32 px, so they are where a lesson is most likely to go out of reach, and a state
the walk never reaches is one that `_LESSON_LOSES_ROOM` treats as showing the
lesson whole, so nothing said the states were missing.

The fix is `test_every_banner_the_page_can_write_has_a_state_or_a_recorded_reason`,
which reads the banner templates out of `app/dashboard_frame.py` with the
`ast` module, from the four functions that build the run's banner, and fails
unless each one either names the state that shows it or carries a line saying
why the walk cannot reach it. Removing one entry from `_BANNER_STATES` failed
it with "the banners the page can write have changed:
['APPROACHING_LIMIT_NOTICE_TEMPLATE'] are new", so the check does what it says.
It runs in 0.3 s. `PL-CLT6` is the item for bringing the five unreached
banners, a refused preview and a refused Reset into the walk.

The other findings, each verified against the tree before it was acted on:

1. **Both walks over the setting cards could check nothing.** The two tests
   that were deleted each ran `assert cards` first, and the walks did not. An
   Area too short for its View hides every card, so those two states would have
   passed with no assertion run. The test now counts what the walk yields and
   fails where a walk reached no state at all, which covers every walk added
   later rather than only these two.
2. **An Area that shows the lesson cut was counted as better than one that
   shows its too-small notice.** It is worse: a container or a share bar shown
   without the caption that says what the shares are of could be misread, which
   is why the schematic's Area shows the notice instead (`PL-GWTR`, `PL-8PL4`).
   The order is reversed, and two runs in Maintenance at 1440 by 900 is recorded
   as the cut outcome, which is what CI's font gives.
3. **Only one run's lesson was measured.** `_lesson_widgets` keys its result by
   name, so with two runs it kept the last of each kind. `_every_lesson_widget`
   now returns every shown widget of the lesson, and `_lesson_reach` groups them
   by the Area that holds them and takes the worst outcome. Measured the same
   day: with two runs Induction draws both runs in one wash-in plot, and
   Maintenance draws one schematic for each run inside one Area, so the walk now
   reads four widgets in Maintenance and two in Induction. A first attempt
   counted Areas against runs and failed at 1920 by 1080 for that reason.
4. **The banner for a run stopped at the supported run length is three lines,
   not two.** Measured on the page: its label is 45 px tall where a line is
   15 px, against 30 px for the refused setting's two lines and 65 px for the
   halt's three lines and its details line. `docs/INTERFACE.md` said two, which
   would have had a later session size an Area one line short. It now says
   three.
5. **The accounting halt does show its own, longer banner.** Checked on the
   page: `rejected_accounting` is set and the banner is the rejected-accounting
   wording, which is 74 characters longer than the other four kinds'. It wraps
   to the same three lines at every width tested, which is why all five kinds
   measure alike.

**Whether a share bar may show without its caption is for the project owner.**
With two runs compared in Maintenance at 1440 by 900, CI's font draws the
schematic 385 px taller than its Area's view, so a user sees containers and
their share bars with the caption that says what the shares are of below the
Area's edge. `PL-8PL4` put that caption there because a share read without it
could be taken for a share of the agent in the patient alone. This is how the
application behaves on `main` today and no change here alters it; the walk is
what measured it. `PL-9WDN` and `PL-C14T` are where the room would come from.

**Documents checked before closing.** `docs/INTERFACE.md`, which names the
three deleted tests in three places and now names the walk, records the banner
for a run stopped at the supported run length and what it costs, and says that
the longest text a box takes leaves the banner as tall as a short refusal does.
`docs/MODEL.md`, `docs/VERIFICATION.md`, `docs/PARAMETERS.md` and `README.md`
name none of these tests and say nothing about the room a Workspace's lesson
has, so none of them changes. `PL-LS34`'s `tests:` field named the deleted
open-box test and now names the walk. The other closed items that name a
deleted test, `PL-11K6`, `PL-KCQX`, `PL-H100`, `PL-GWTR`, `PL-7LZ7` and
`PL-2Y1L`, name it in prose that records what was true when they closed, so
they are left as they are.

**A third finding, from the macOS job on pull request #2443.** The walk runs in
the macOS layout job as well, and two of its cases failed there on the first
run: in Induction at 1440 by 900 and in Maintenance at 1366 by 768, both with a
run stopped at the supported run length. macOS's system font draws that
banner's three lines taller than either Linux font, which costs the Induction
wash-in plot 19 px, and leaves the Maintenance Area shorter than the
schematic's minimum, so the Area shows its too-small notice in place of the
lesson. `_LESSON_LOSES_ROOM` now records the worst of the three fonts for both,
as its own note says it holds, and `docs/INTERFACE.md` records what the banner
costs on a Mac. `PL-GB2Z` is the item for giving the Maintenance schematic its
room back; the Induction case is a scroll the document already allows.
