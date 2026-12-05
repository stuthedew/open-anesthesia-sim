---
id: PL-YXBZ
title: A very long paste into a setting's box is quoted whole in the note and the run's banner, which can push the plots out of their Areas
priority: P1
effort: S
status: needs-decision
classes: defect, safety
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, docs/INTERFACE.md, ROADMAP.md, tests/integration/test_qt_widgets.py, tests/integration/simulation_view/test_simulation_view_page.py
added: 2026-11-29
filed-pr: 2389
payoff: a long paste into a setting's box never pushes a required value off the screen
---

**Problem.** A setting's box takes as many characters as Qt's default allows, which is 32,767 (`QLineEdit.maxLength`, measured 2026-11-29). The note below the box and the run's banner quote the typed text whole (`PL-KCQX`). A pasted run of digits has no space to break at, so it sets the banner's least width. Measured on 2026-11-29 with the flow box's refusal: 40 digits give a banner at least 223 px wide, 400 digits 2,085 px, and 32,767 digits 169,483 px. A banner wider than the window could push the page sideways or the plots out of their Areas, which is the fault class `PL-KCQX` fixed for the note. The note itself is never wider than the window, and a word wider than the window is cut off at the window's edge.

**What the research found.** Microsoft's guidelines for text boxes say "Limit the length of the input text when you can. For example, if the valid input is a number between 0 and 999, use a numeric text box that is limited to three characters." They also say "Consider format flexibility when choosing the maximum input length" ("Text Boxes", Windows desktop UX guidelines, https://learn.microsoft.com/en-us/windows/win32/uxguide/ctrl-text-boxes, read 2026-11-29). The box accepts a step written with any number of trailing zeros, such as 4.00 for 4.0 (`typed_setting_position` in `src/anesthesia_sim/app/dashboard_frame.py`). `PL-LS34` refuses a long number such as the 30-character 6.4999999999999999999999999999 rather than rounding it onto a step. So a limit must leave room for both.

[superseded 2026-11-29: the research below found that cutting a paste to the limit can change the number it holds, and the decision below asks the question again.] **Question for the project owner.** Should a setting's box stop taking characters past a limit, so that a long paste is cut to that limit as it goes in?

[superseded 2026-11-29: refuted by the measurement below.] **Recommendation (Claude, 2026-11-29): yes, with a limit of 32 characters.** It follows Microsoft's guidance, and it holds the 30-character number above, so nothing that `PL-LS34` refuses on purpose becomes impossible to type. The banner for 40 digits was at least 223 px wide, so a 32-character paste gives a narrower one. The choice is the owner's because a user would see the box stop taking characters. The other route, quoting at most a fixed number of characters with an ellipsis, would leave the box holding text that the banner does not show.

**Measured 2026-11-29: a 32-character limit can change a pasted number without a word.** Qt's `maxLength` cuts a longer paste to the limit, and the box then holds a different number from the one pasted. Measured with `QLineEdit.setMaxLength(32)` and `paste()` under PySide6 in the container: "6.50000000000000000000000000000001", 34 characters, which the box refuses today because it is not one of the flow's steps, became "6.500000000000000000000000000000", which is the step 6.5. Thirty zeros followed by "6.5", 33 characters, became "0000000000000000000000000000006.", which is the step 6.0. Thimbleby and Cairns found the same fault in number entry on real devices, among them calculators that "ignore over-long number entry", and propose blocking such entry instead (Thimbleby H, Cairns P. Reducing number entry errors: solving a widespread, serious problem. J R Soc Interface. 2010;7(51):1429-39. doi:10.1098/rsif.2010.0112, full text read from PubMed Central, PMC2935596, on 2026-11-29). A `QValidator` that refuses any text over the limit refused the whole paste instead and left the box as it was, emitting `inputRejected`.

**Measured 2026-12-05: the banner widens the whole window, not only its Area.** At `main`'s `8589c41b`, the Induction Workspace was shown at 1440 by 900 under the offscreen platform, and the flow box was left by a Tab holding a run of digits. With 40 digits the window stayed 1,440 px wide. With 400 digits the banner's least width was 2,085 px and the window grew to 2,357 px. With 32,767 digits the window grew to 169,755 px. No scroll area scrolled sideways, so the page did not absorb the width. On a real screen the right part of the window would then lie past the screen's edge, with the values drawn there, until the next applied setting clears the banner and the user makes the window narrower. The probe was a throwaway test that called `_shipped_view_at` from `tests/integration/simulation_view/test_simulation_view_page.py`, and it was not kept.

**Why it matters.** `PL-KCQX` made the banner quote the typed text whole, so a long paste left in the box can now push values that the safety-critical standard requires off the screen. The unconditional values sit in one band across the top of the window (`docs/INTERFACE.md` § "Where the unconditional values sit on screen"), and the part of that band past the screen's edge is out of view.

**Decision needed.** How should a setting's box handle text longer than a step can ever be?

1. **Refuse the extra characters.** A key or a paste that would make the text longer than 32 characters puts nothing in the box, and the note says that the box takes at most 32 characters. Microsoft's guidance for text boxes supports a limit ("Limit the length of the input text when you can"), and Thimbleby and Cairns's demonstration "blocks entry of numbers that are too long using a limit that can be changed". Nothing is ever cut, so no pasted number turns into another.
2. **Take any length, and shorten only the quote.** The box takes the text as typed. At Return the note quotes its first 32 characters followed by an ellipsis, and so does the banner if the user leaves the box. GOV.UK's character count takes the same approach: it "does not restrict the user from entering information. The user can enter more than the character limit, but are told they've entered too many characters" (https://design-system.service.gov.uk/components/character-count/, read 2026-11-29). Nielsen Norman Group's error-message guidelines ask to "display the original text entered into a text field" (read 2026-11-29). Microsoft's guidelines for user interface text use an ellipsis on data to "Indicate that text is truncated" (https://learn.microsoft.com/en-us/windows/win32/uxguide/text-ui, read 2026-12-05).

Both keep the banner narrower than the window, and neither can apply a value the user did not type.

**Recommendation (Claude, 2026-11-29): take any length and shorten only the quote.** Every text that is not a step is then handled by one rule: it is refused at Return with a note, and reported if the user leaves the box. A paste is never cut on its way in, so what the box holds is always what the user put there. The choice is the owner's because a user sees the box behave differently under each, and the research does not settle it: the sources read support both.

**Done when.** A test shows that leaving a setting's box holding 32,767 digits leaves the window as wide as it was, and that the note and the banner each stay inside it. `docs/INTERFACE.md` § "A preview of an unapplied setting" says how the box handles a long text, in the form the owner chooses.

**Generator check.** The fact misread is the longest text that a refusal can quote. `PL-KCQX` quoted the typed text with no limit, and the box takes 32,767 characters by Qt's default. No head names this fact (`bin/docket generators --misread`, read 2026-12-05), and this is the first item to misread it, so it is not a generator.

**How it was found.** The second blind review pass of `PL-KCQX`, 2026-11-29.
