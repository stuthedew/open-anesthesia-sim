---
id: PL-Y2CB
title: Design review: 24 defect items filed in eight weeks name the Area layout module; find the design cause or record that there is none
priority: P2
effort: M
status: done
classes: planning
feature: hotspot-review
milestone: v0.7.0
touches: src/anesthesia_sim/app/area_layout.py
deferred-from: v0.7.0 - filed after the gate froze; a design review, which changes nothing a user sees until a change it recommends is built
added: 2026-11-24
closed: 2026-12-07
pr: 2402
filed-pr: 2317
payoff: the interface files where most simulator defects land get a design change that prevents a group of them, instead of one fix per defect
---

**Problem.** The release cut's reading of where simulator defects land (`PL-36R0`) named `src/anesthesia_sim/app/area_layout.py` fifth on 2026-11-24. Of the items classed defect, safety or science and filed from 2026-09-29 to 11-23, 24 name it in `touches`. The file is 3,313 lines long. The file named beside it most often is `src/anesthesia_sim/app/simulation_view.py`, by 7 items, too few to share a review with the four files `PL-DZHD` takes.

**Why it matters.** Each of these defects was fixed on its own. A file that keeps collecting defects for different reasons usually has a design cause that no single item names. Kim, Zimmermann, Whitehead and Zeller, "Predicting Faults from Cached History", ICSE 2007, found that faults arrive in bursts in the same files. Gall, Hajek and Jazayeri, "Detection of Logical Coupling Based on Product Release History", found that files changed together reveal dependencies the code does not show. Xiao, Cai, Kazman, Mo and Feng, "Identifying and Quantifying Architectural Debt", ICSE 2016, doi:10.1145/2884781.2884825, found in seven projects that the five largest such design faults, each a group of files that change together, held 8% to 25% of the error-prone files and 20% to 61% of the maintenance effort. A declared file is an item's scope, not proof that the defect lay there, so this is a lead.

**What to do.**

1. List the items in the window whose `touches` name this file.
2. Group them by the fact each misread, from its `misread:` field where it has one (4 do), or else by the responsibility each touched, such as splitting sizes, joining Areas or dragging borders.
3. For each group of three or more, say whether one design change would have prevented most of it, such as one exact representation of a border's position in place of compared floating-point values.
4. Recommend each such change with what it costs and what it could break, or record that the defects are unrelated and the file is only large and busy.

**Done when.** The grouping and the recommendation are recorded here. Each recommended change is its own item, put to the owner where it is a major refactor, or this brief says why there is none. Closing this item covers this file in the release cut's reading until three more defects name it after it closed.

**Generator check.** None yet: this item looks for one.

**Review, 2026-12-07.** The grouping, what each group's design change was, and the recommendation follow. No new design change is owed for this file.

**The recount.** Counted from the store on 2026-12-07, with each item's classes as they stand that day. There are 34 items classed defect, safety or science, filed from 2026-09-29 to 2026-12-07, whose `touches` name `src/anesthesia_sim/app/area_layout.py`, and every one is closed. The file now has 3,980 lines, and 14 commits have changed it since 2026-11-24. The window this brief first used, to 2026-11-23, now gives 25 items where the brief counted 24. The review reads classes as they stand today and did not trace which one changed. Nine of the 34 were filed on or after 2026-11-24. The file named beside it most often is still `src/anesthesia_sim/app/simulation_view.py`, by 8 items.

**How the items were grouped.** As in `PL-DZHD`: each item went into one group by the fact it got wrong, following a generator head's `misread:` where one states that fact. A group's design change counts as held where no item of the group was filed after the change closed.

| What the defects got wrong | Items | Design change | Filed since it closed |
| --- | --- | --- | --- |
| An Area's drawn size, least size or border position | 15 | `PL-16BG`, `PL-501T` and `PL-YJ21` | 1, below three |
| A qualifier scrolled out of view while its value stays in view | 8 | `PL-DKQ5`, closed 2026-11-28 | none |
| What a screen reader or a keyboard user is told | 4 | `PL-9XGQ`, closed 2026-11-28 | none |
| Smaller groups and one-offs | 7 | none owed | not a group |

The groups, with their members:

1. **An Area's drawn size, least size or border position.** `PL-Q18P`, `PL-4L8B`, `PL-MXMG`, `PL-PHPZ`, `PL-YJ21`, `PL-97WX`, `PL-C9XP`, `PL-Y65Q`, `PL-9Z74`, `PL-MH5T`, `PL-XX18`, `PL-16BG`, `PL-501T`, `PL-7DXG`, `PL-2NNM`. Two facts were misread here, and each now has one statement that every reader goes through:
   - **Sizes and borders.** Each reader once worked out an Area's size and its floor with its own width, and the drag compared the pointer with its own estimate of where the splitters drew a border. `layout/sizing.py` now holds one rule. `apportion` lays out the splitters, `border_share` maps the pointer through the same rule (`PL-97WX`), a floor is a `Floor` whose `at()` needs the width it is drawn at (`PL-16BG`), and `AreaLayout._fits` reads each Area's size from `apportion` (`PL-501T`, closed 2026-11-16). That is the "one exact representation of a border's position" this brief suggested, already built. No item about sizes or borders has been filed since 2026-11-01.
   - **When a View's least size is read.** Qt hands out the layout requests that a frame posts on a later pass of its event loop, so a View's least size read too early is the size it needed before its first frame. `AreaLayout.follow_needs` reads each View's need only after those requests are handled (`PL-YJ21`, closed 2026-10-19). `PL-2NNM`, filed 2026-11-14, re-entered that fact after a Workspace switch. One re-entry in seven weeks is below the three that would make it a generator. The timing belongs to Qt's layout of the Views' own widgets, which any Area layout built on Qt has, so no change to this file removes it. Keeping one reader of it is the design, and that is in place.
2. **A qualifier scrolled out of view.** `PL-26BZ`, `PL-3NGZ`, `PL-DKQ5`, `PL-GWTR`, `PL-4XNT`, `PL-B3M6`, `PL-BQB6`, `PL-WV2L`. `AreaFrame` now holds each View's pinned row outside the View's scroll box by construction, and `tests/integration/test_area_header_page_scroll.py` scrolls the page through every position with every registered View at the top (`PL-DKQ5`). Every member was filed by 2026-11-28, the day the change closed, and none since.
3. **What a screen reader or keyboard user is told.** `PL-24SN`, `PL-B45W`, `PL-26K2`, `PL-XV64`. These belong to the accessibility group that `PL-DZHD` reviews, under `PL-9XGQ`'s walk of every shipped Workspace.
4. **Smaller groups and one-offs.** A Workspace pinned to a run: `PL-1D3Z`, `PL-7H9X`, two different facts. Stale docstrings: `PL-Q2DK`, `PL-PH3N`, `PL-LPCB`. A second copy of the layout model's walk to a split: `PL-VW5V`. The run-state redesign that touched this file: `PL-RF2S`.

**What the review found.** As `PL-DZHD` records from Xiao, Cai, Kazman, Mo and Feng, "Identifying and Quantifying Architectural Debt", ICSE 2016, doi:10.1145/2884781.2884825 (read in full on 2026-12-07), a debt is a shared assumption with no structural connection, and the debts that paper found were not simply the largest files. The geometry group was that kind of debt: several readers each assumed how wide an Area was drawn. `layout/sizing.py` is now the structural connection, and the group has had no member since. The file's later defects are the scrolling and accessibility groups, which are page-wide facts that land here because `AreaFrame` draws each Area's header and pinned row.

**Recommendation.** No refactor of `area_layout.py`, and no split of it by size. Of the open items on this file, `PL-3YND` is the one about its geometry code: `_fits` lays out the whole tree with `apportion` twice per Area on each bisection step of a stopped drag, a speed cost of reading the one rule. `PL-GJFL` (Shift on a border drag) and `PL-VJD2` (Maximize Area) are new behaviour.

**Closing this item** covers this file in the release cut's reading until three more defects name it after today.

**Docs checked 2026-12-07.** No document changes. `docs/ARCHITECTURE.md`'s lines for `app/area_layout.py` and `layout/sizing.py` were read and are still true. Neither names `apportion`, `border_share` or `follow_needs`, and neither needs to.
