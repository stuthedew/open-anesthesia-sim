---
id: PL-T8J8
title: Keep the command and setting lists of docket's README from going out of date
priority: P3
effort: S
status: done
classes: docs, defect
feature: executable-instructions
milestone: v0.7.6
touches: subprojects/docket/README.md, subprojects/docket/tests/test_readme.py
deferred-from: v0.8.0 - filed 2026-12-26, after the 2026-12-10 freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2460
payoff: a session that looks up a docket command or setting is sent to the program's own list, which cannot be out of date
tests: subprojects/docket/tests/test_readme.py::test_every_command_the_readme_shows_is_one_the_parser_accepts, subprojects/docket/tests/test_readme.py::test_every_setting_the_readme_shows_is_one_docket_reads
---

**Problem.** `subprojects/docket/README.md` holds a hand-written list of docket's commands and another of its settings, and both have gone out of date. The command list lacks `generators`, `inflow`, `show`, `status` and `trend`. The settings list lacks 16 settings. It also gives a `process_classes` without `housekeeping`, which the default holds, and shows `collected_test_paths = ["tests"]`, where the default is empty.

**Why it matters.** Both lists read as complete. A session that looks there for a command concludes that docket has none, and one that reads a default there gets a wrong one.

**Done when.** Each fact in the two lists has one home, and every command and setting that the README still shows as an example is one that docket accepts, by test.

**Decided 2026-12-26: delete the two lists rather than test that they are complete.** `docket --help` already prints every command with a line on each, from the parser itself. The fields of `docket.config.Config` already give every setting, its default and the reason for it. So a completeness test would have kept a second copy in step, and CLAUDE.md § "Architecture and development discipline" asks for one home. Google's documentation guide asks the same: "cut out everything unnecessary, including out-of-date, incorrect, or redundant information" (https://google.github.io/styleguide/docguide/best_practices.html, § "Minimum Viable Documentation", read 2026-12-26).

**Built 2026-12-26.** The README keeps a short example of each kind and names the two homes. `subprojects/docket/tests/test_readme.py` passes each example command to the real parser and loads the example settings. With `show` misspelt in one and `top_band_limit` in the other, both tests failed.

**What went with the lists.** The exit statuses of `docket arm` are in the docstring of `cmd_arm` in `cli.py`, and `docket arm --help` gives those of its two options. The rest of the deleted comments are in each command's `--help` or in the README's own section on the subject.

**Documents checked 2026-12-26.** `docs/apparatus.md`, `docs/maintainer.md`, `docs/WORKING_NOTES.md` and `docs/resident-instructions.md` cite the README, and none cites either list. No text left a file that loads at launch.

**Generator check.** Not a generator: the two lists are the whole of it, and both are gone.
