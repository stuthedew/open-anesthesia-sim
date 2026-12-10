---
id: PL-2BSH
title: claim tells a session to delete its branch's copy of an item, and docket check refuses that deletion
priority: P2
effort: S
status: done
classes: defect
feature: claim-record
milestone: v0.7.0
touches: subprojects/docket/src/docket/claiming.py, subprojects/docket/src/docket/checks.py, subprojects/docket/tests/test_claiming.py, subprojects/docket/tests/test_checks.py
deferred-from: v0.7.0 - captured after the freeze, and not safety or science
added: 2026-12-07
closed: 2026-12-07
pr: 2398
filed-pr: 2393
payoff: a session whose item was copied onto another branch can follow the claim's advice without the push check refusing it
tests: subprojects/docket/tests/test_checks.py::test_the_lost_item_error_names_a_deleting_commit_and_the_route_for_a_second_copy
---

**Problem.** When two branches carry the same item file, `bin/docket claim` on the later one refuses and says: "Remove this branch's copy in a commit of its own, wait for that pull request to merge, bring the default branch in, and claim PL-WBL6 then" (`claiming.py`, the refusal for a second add). On 2026-12-07 the other thread building `PL-WBL6` got that refusal and asked this thread to remove the copy from `claude/project-thread-2aiwxd` instead, since that copy came first. The removal commit was then refused at push by `bin/docket check`: "PL-WBL6 is in HEAD's history and absent from its tree, with no `dropped` record left behind - no commit deletes it, so a merge resolution did". So neither branch can remove its copy, and the claim's advice cannot be followed on the branch it names.

**What is wrong in each reader.** `vcs.lost` lists every id whose file any commit on the ref ever held and the tree no longer holds. It does not look at whether a commit of its own deleted the file, so the message's "no commit deletes it" is false for a deletion like this one. Its docstring says it exists to catch a merge resolution that drops an item, which a plain deletion commit is not.

**Next step.** Decide whether `vcs.lost` should leave out an id that a non-merge commit deleted in a commit of its own, or whether `claim` should advise something else, such as leaving the copy in place and resolving the conflict at the later merge. Until then a session whose item file was copied onto another branch cannot follow the claim's advice.

**Why it matters.** Two sessions that file or copy the same item onto two branches are told to do something the push check then refuses. Each has to work out a route on its own, and the check's message tells them something false about how the file went missing.

**Decided 2026-12-07.** The check is right to refuse the push. Until the default branch holds the other copy, a branch whose tree has lost the id has lost the item, whatever removed it, and the rule that an item file is never deleted still applies. What is wrong is the advice and the message. So `claim`'s refusal says to commit the removal but push it only after the other pull request has merged and the default branch has been brought in, when the tree holds the id again. The check's message stops saying that no commit deleted the file, and names both causes and both ways out: drop the item with a reason, or, where another pull request carries it, push the removal only once the default branch holds that copy.

**Done when.** `claim`'s refusal for a second add tells the session to push the removal only after the default branch, with the other copy, has been brought in. The lost-item error no longer says that no commit deleted the file, and says what to do in each case.

**Generator check.** One-off. The fact misread is whether a branch may push a tree without an item that another branch carries. `vcs.lost` reads it correctly, and only two messages stated it wrongly. No head's `misread:` names it (`bin/docket generators --misread`, read 2026-12-07).

**How it was found.** This thread removed `PL-WBL6`'s copy at the other thread's request on 2026-12-07, and the push check refused it. The commit was undone before any push.

**Docs checked 2026-12-07.** The `docket` skill and its modes, and `docs/worker.md`, none of which repeats the claim's advice or the lost-item message.
