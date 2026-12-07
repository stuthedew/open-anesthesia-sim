---
id: PL-2BSH
title: claim tells a session to delete its branch's copy of an item, and docket check refuses that deletion
status: untriaged
feature: claim-record
added: 2026-12-07
filed-pr: 2393
---

**Problem.** When two branches carry the same item file, `bin/docket claim` on the later one refuses and says: "Remove this branch's copy in a commit of its own, wait for that pull request to merge, bring the default branch in, and claim PL-WBL6 then" (`claiming.py`, the refusal for a second add). On 2026-12-07 the other thread building `PL-WBL6` got that refusal and asked this thread to remove the copy from `claude/project-thread-2aiwxd` instead, since that copy came first. The removal commit was then refused at push by `bin/docket check`: "PL-WBL6 is in HEAD's history and absent from its tree, with no `dropped` record left behind - no commit deletes it, so a merge resolution did". So neither branch can remove its copy, and the claim's advice cannot be followed on the branch it names.

**What is wrong in each reader.** `vcs.lost` lists every id whose file any commit on the ref ever held and the tree no longer holds. It does not look at whether a commit of its own deleted the file, so the message's "no commit deletes it" is false for a deletion like this one. Its docstring says it exists to catch a merge resolution that drops an item, which a plain deletion commit is not.

**Next step.** Decide whether `vcs.lost` should leave out an id that a non-merge commit deleted in a commit of its own, or whether `claim` should advise something else, such as leaving the copy in place and resolving the conflict at the later merge. Until then a session whose item file was copied onto another branch cannot follow the claim's advice.

**How it was found.** This thread removed `PL-WBL6`'s copy at the other thread's request on 2026-12-07, and the push check refused it. The commit was undone before any push.
