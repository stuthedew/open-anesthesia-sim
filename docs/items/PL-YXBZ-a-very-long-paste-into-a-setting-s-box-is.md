---
id: PL-YXBZ
title: A very long paste into a setting's box is quoted whole in the note and the run's banner, which can push the plots out of their Areas
status: untriaged
feature: presentation-safety
added: 2026-11-29
filed-pr: 2389
---

**Problem.** A setting's box takes as many characters as Qt's default allows, which is 32,767 (`QLineEdit.maxLength`, measured 2026-11-29). The note below the box and the run's banner quote the typed text whole (`PL-KCQX`). A pasted run of digits has no space to break at, so it sets the banner's least width. Measured on 2026-11-29 with the flow box's refusal: 40 digits give a banner at least 223 px wide, 400 digits 2,085 px, and 32,767 digits 169,483 px. A banner wider than the window could push the page sideways or the plots out of their Areas, which is the fault class `PL-KCQX` fixed for the note. The note itself is never wider than the window, and a word wider than the window is cut off at the window's edge.

**What the research found.** Microsoft's guidelines for text boxes say "Limit the length of the input text when you can. For example, if the valid input is a number between 0 and 999, use a numeric text box that is limited to three characters." They also say "Consider format flexibility when choosing the maximum input length" ("Text Boxes", Windows desktop UX guidelines, https://learn.microsoft.com/en-us/windows/win32/uxguide/ctrl-text-boxes, read 2026-11-29). The box accepts a step written with any number of trailing zeros, such as 4.00 for 4.0 (`typed_setting_position` in `src/anesthesia_sim/app/dashboard_frame.py`). `PL-LS34` refuses a long number such as the 30-character 6.4999999999999999999999999999 rather than rounding it onto a step. So a limit must leave room for both.

**Question for the project owner.** Should a setting's box stop taking characters past a limit, so that a long paste is cut to that limit as it goes in?

**Recommendation (Claude, 2026-11-29): yes, with a limit of 32 characters.** It follows Microsoft's guidance, and it holds the 30-character number above, so nothing that `PL-LS34` refuses on purpose becomes impossible to type. The banner for 40 digits was at least 223 px wide, so a 32-character paste gives a narrower one. The choice is the owner's because a user would see the box stop taking characters. The other route, quoting at most a fixed number of characters with an ellipsis, would leave the box holding text that the banner does not show.

**How it was found.** The second blind review pass of `PL-KCQX`, 2026-11-29.
