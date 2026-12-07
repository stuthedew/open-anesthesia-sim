---
id: PL-PF0G
title: The dark-appearance test of the scroll bar's palette failed once in CI on a branch that changed no code (dark share 0.093, expected 0.0), and passed on main's same commit and in the container
status: untriaged
touches: tests/integration/test_dark_appearance.py
added: 2026-12-07
filed-pr: 2396
---

**Problem.** The dark-appearance test of the scroll bar's palette failed once in CI on a branch that changed no code (dark share 0.093, expected 0.0), and passed on main's same commit and in the container

**Seen 2026-12-07.** `tests/integration/test_dark_appearance.py::test_the_chrome_draws_the_theme_rather_than_the_host_palette` failed in `checks-part-1` on #2396 (job 146822716435, head 5e7299bb merged with main 94508da5): `assert _dark_share(bar, dark_host) == 0.0` read 0.09324065196548419. #2396 changes only Markdown. The same test passed on main 94508da5's own `checks-part-1` (job 146826706125) and in the container on origin/main (12 passed). So it is either order- or timing-dependent, or depends on something the merge ref differs in. Next step: run the file repeatedly under the CI font (DejaVu Sans) and with `-p randomly` or the CI split, to find whether the scroll bar repaints late after `declare_application_colours`.
