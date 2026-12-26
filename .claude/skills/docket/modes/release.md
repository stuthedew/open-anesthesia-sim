# docket: release

Read this when freezing a milestone's debt gate, or when there is finished work
to ship.

## Mode: freeze a milestone's debt gate

`ROADMAP.md` § "The debt gate" is the rule: which classes are debt, when a gate
freezes, and what happens to a finding made afterwards. A gate freezes on the
later of two days: the day the milestone is scoped, and the day the milestone
before it ships.

```bash
bin/docket gate --feature teachable-case
```

It lists every open debt item, split by whether it carries the milestone's
feature. Whether an item is *really* debt, whether the gate should open, and
what goes into `ROADMAP.md` are yours. Write the lists into the milestone's own
section, with the date they were frozen:

1. **Write the "Cleared by vX.Y.Z itself" group from the milestone's `Required
   scope`.** The feature split is only a first cut, and the two differ in both
   directions (`PL-RFHH`). Put everything else in one group below it. Read each
   entry's lane from `bin/docket gate` or `bin/docket picks` when the list is
   worked, because a lane copied into `ROADMAP.md` goes stale (`PL-Z64T`).
2. **Open each entry with its bare id, never an id written as code.** The gate
   reads a bullet such as `` - `PL-B1C2` (S) ... `` as commentary, and nothing
   reports a missing entry that is not debt (`PL-18ZB`).
3. **Carry every open entry of the previous list, debt or not**, those the
   previous gate deferred included. The command's last group lists the ones that
   are not debt (`PL-JV5Q`).
4. **Give what each entry waits on one of its three homes**: the milestone's own
   `Required scope`, a place on the list beside the entry, or a deferral of the
   entry, written `bin/docket set <id> --deferred-from "vX.Y.Z - <why>"` with
   the hazard's state for a `safety` or `science` entry (`ROADMAP.md` §
   "Deferring to the next gate", `PL-D388`).

**Then sweep the frozen list for staleness before clearing it.** Nothing in the
store marks an entry whose problem was solved another way, and no script can
find one (`PL-LKGL`). Read each entry against the tree, drop what no longer
reproduces with its `reason`, and correct the briefs that overstate what is
left. **File the pass as a new item under `feature: gate-staleness-sweep`**,
because the last gate's sweep item reads `done` (`PL-D8KW`).

## Mode: ship a release

### Whether to offer a cut

**Offer it when the session is about what to do next**: the owner is choosing
what to work on, or has just finished something. In a design round, a triage
pass, a question about one mechanism or a review of one change, leave it out,
although the digest prints it in every session.

The occasion for a cut is a feature finishing. A release holds what is finished,
and none is cut while another session holds the release train (project owner,
2026-09-27, `PL-LPH9`). The digest and `bin/docket status` say when there is
enough finished work, and which number to use. That number is a patch where
`ROADMAP.md` has given the next minor number to an unfinished milestone (project
owner, 2026-11-22, `PL-49J8`). It is a suggestion for the owner to confirm.

Raise it the way a colleague would: what got done, what it completes, what the
version would be, and a question.

> "PL-010 and PL-011 landed, so chart-readout is finished — four items. That
> makes a natural v0.2.4. Want me to cut it?"

### When a milestone is ready

**A milestone's own release is cut only after its Definition of done has been
checked, bullet by bullet, against the tree**, in a session of its own that
reports which bullets hold and which do not, before the cut is filed (project
owner, 2026-09-27). A patch needs no such pass.

**A milestone that is ready to release is the next release, and no patch is
cut while it waits** (project owner, 2026-11-26, ratified, over cutting the
next patch while the milestone waits on the owner's test drive, `PL-FLXP`). A
patch cut from `main` then would ship the milestone's own work under another
number. While it waits:

1. Tell the owner once that it is ready to test-drive, name `main`'s commit at
   that moment, and cut nothing.
2. Land each fix the test drive asks for on `main` as an ordinary item. It
   ships in the milestone.
3. Cut the milestone at the owner's word. Record in the cut item the commit
   the owner drove, and list in the pull request body each item merged after
   it, so the owner sees what the release holds that they did not drive.
   Where a patch already took every finished item, the cut still goes ahead,
   and its notes say that no item finished after the release before it.

### Cut it

1. **File and claim a release item**, once a cut is wanted and before asking the
   owner to confirm the version (`PL-331V`):

   ```bash
   git fetch origin
   bin/docket new --resource release-train "Cut vX.Y.Z from the N items finished since vA.B.C"
   git add docs/items/ID-*.md && git commit -m "ID: file the release"  # the capture alone
   bin/docket claim ID                  # its pull request opens as a draft, per start.md
   bin/docket release X.Y.Z --dry-run   # a rival holder or cut surfaces here
   ```

   Give the dry run the version, because without one it stops before the checks
   run. Where `new` or the cut is refused because another branch holds the
   train, wait for that release to merge. Where that branch is abandoned, run
   `bin/docket stranded` before dropping the ref. Where this branch holds it,
   cut under the item that the message names.
2. **Regroup the features**, as the triage grooming pass does with `bin/docket
   feature --similar` (`PL-LRWK`).
3. **Run `make release VERSION=0.3.0`, never `bin/docket release` on its own**,
   which leaves `uv.lock` behind. It stops before committing, so that you can
   review the bump and the generated notes. Where a cut was interrupted, run the
   same number again, and it resumes (`PL-1MKQ`).
4. **Make the edits it prints.** `ROADMAP.md` needs a version-table row, the
   `current baseline` mark moved onto it, and a baseline section that says what
   the release was *for*. The row is one sentence that says what the release
   changed for a user (project owner, 2026-11-07, ratified, over keeping the
   long rows, `PL-LVN8`). Its Items cell holds the count as `N items` or `1
   item`, and its Details cell holds the cut item's id (`PL-DWGC`). The rest of
   the record goes in the cut item.
5. **Prove "nothing computational moved" with a command**, where a baseline
   section says so. Compare `git rev-parse vA.B.C:src/anesthesia_sim/core` with
   `HEAD`'s, and the same for `src/anesthesia_sim/data`. Equal hashes prove it.
   When either one moved, run `uv run python tools/ast_identity.py vA.B.C HEAD
   src/anesthesia_sim/core src/anesthesia_sim/data`, with the previous tag as
   `vA.B.C`. Exit 0 means that only docstrings and comments changed. Read each
   changed docstring then, because a docstring records units, a model version
   and provenance. Exit 1 means that some code changed, so the notes may not
   make the claim. Exit 2 proves nothing (`PL-VHHB`).
6. **Recover any pull request body a merge dropped**, with `origin` just
   fetched. Commit the files with the release's other edits (`PL-3PH2`):

   ```bash
   python3 tools/pr_body_check.py            # the verdict
   python3 tools/pr_body_check.py --recover  # only where it named any
   ```
7. **Run `make check`**, which proves that the edits landed. It fails on them
   when it is run any earlier.
8. **Close the release item after the cut, in its own commit** (`bin/docket set
   ID --status done --closed YYYY-MM-DD`), and mark the pull request ready in
   that push. A closed item releases its claim, so closing it first makes the
   cut refuse (`PL-KRS6`).

### After it merges

**The tag is the workflow's, not the owner's.**
`.github/workflows/tag-release.yml` puts it on the release's cut and pushes it
(`PL-2FY6`). A minute after the merge, read it back, and say in the reply what
it showed:

```bash
git ls-remote --tags origin refs/tags/v0.3.0
```

**Where the tag has not landed, the run failed or never ran, and its log says
which.** Say that the tag is outstanding until that command shows it. The next
release cannot be cut before then.

**Once the cause is fixed, running the workflow again is the session's, not
the owner's** (project owner, 2026-10-03, `PL-F23S`; its bounds ratified over
the owner's go after every red run and over asking before every dispatch).
Start a new run rather than re-running the red one, which runs the script as it
was before the fix. Where the session has a GitHub tool that dispatches a
workflow, dispatch `tag-release.yml` on `main`. `gh api` cannot, so a session
with no other route asks the owner to run it from Actions > tag-release > Run
workflow. The owner also settles a tag that origin already holds on another
commit. A session's own tag push is dropped without an error (`PL-N936`).
