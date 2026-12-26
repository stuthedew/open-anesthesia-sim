"""Tests for deriving in-flight work from the branches a checkout holds.

Git is injected rather than invoked, so these run without a repository and
assert the filtering rather than the plumbing. That the commands are spelled
in a way git accepts is proved against a real checkout in `test_cli.py`.
"""

from __future__ import annotations

import ast
import hashlib
import os
import subprocess
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from docket.checks import Report
from docket.claims import BY_LANDING, LIVE, agent_branch, holdings, work_outside_queue
from docket.config import Config
from docket.store import ID_PATTERN
from docket.vcs import (
    _PATHSPEC_BYTES,
    BRANCH_ID_RE,
    FETCH_FAILED,
    FETCHED,
    REWRITTEN,
    SILENT,
    UNFETCHABLE,
    UNFETCHED,
    BaseRelease,
    Branch,
    BranchCut,
    BranchState,
    CarriedCommit,
    FailingPullRequest,
    FailingPullRequests,
    Fetch,
    FilingCommit,
    FlightFiles,
    FlightReport,
    GitRunner,
    GoneReport,
    Landing,
    MergedPullRequest,
    NewestPullRequest,
    OpenPullRequests,
    OrphanedBranch,
    OrphanedReport,
    PullRequestLookup,
    RemoteHeads,
    RewriteReport,
    Runner,
    SettledBranch,
    SettledReport,
    StrandedItem,
    StrandedReport,
    SubjectPullRequest,
    Unlisted,
    _commits_by_landing,
    _cut_date,
    _items_at,
    _landed_since,
    _landing_split,
    _Landings,
    _LandingSplit,
    _pathspec_chunks,
    _run_git,
    _standing,
    _superseded,
    _unlanded_refs,
    _written_since,
    base_copies,
    batch_header,
    behind_remote,
    branch_state,
    call_git,
    change_landed,
    changed_items,
    changed_path_args,
    closed_by,
    closures_on_base,
    cut_window,
    cut_written,
    cuts_in_flight,
    default_base,
    default_branch,
    failing_pull_requests,
    fetch_remote,
    filed_with_work,
    files_in_flight,
    filing_parents,
    github_slug,
    github_token,
    gone_paths,
    head_branch,
    landed_whole,
    listed_paths,
    logged_fields,
    lost,
    merged_pull_requests,
    open_pull_requests,
    orphaned,
    records_on_base,
    released_on_base,
    remote_heads,
    resolved,
    since_filed,
    snapshot,
    stranded,
    subject_pull_request,
    tags,
    tracked_files,
    tracked_under,
    uncommitted_paths,
    unquoted_path,
    untracked_path_args,
    with_newest_pull_request,
    working_paths,
)
from docket.verify import changed_paths

ROOT = Path("/nowhere")
BASE = "origin/main"


def _tree_lines(entries: Mapping[str, str]) -> str:
    """`git ls-tree -r` output for a fake tree, as `path -> the text it holds`.

    `_item_blobs` reads the object id out of the listing so that two copies of
    one item can be told apart without opening either, which is what keeps
    `stranded` to a handful of `git show` calls. That id is content-addressed
    in git, so it is content-addressed here: two paths holding the same bytes
    get the same id and a path whose text changes gets a different one. A fake
    that has only paths to give passes the path as its own text, which is
    sound for every read that never compares two of them.

    The `-z` form, each entry ended with NUL, which every listing of a tree
    sends so that a path git would quote arrives as written (`PL-4YDJ`).
    """
    return "".join(
        f"100644 blob {hashlib.sha1(text.encode()).hexdigest()}\t{path}\0"
        for path, text in entries.items()
    )


def _tree_ref(args: list[str]) -> str:
    """The tree an `ls-tree` read names: its first argument that is not an option."""
    return next(arg for arg in args[1:] if not arg.startswith("-"))


def _blob(entry: str | tuple[str, str]) -> str:
    """The blob an `adds` entry names, whether or not it also names a path."""
    return entry[0] if isinstance(entry, tuple) else entry


def _path(entry: str | tuple[str, str]) -> str:
    """The path an `adds` entry names, or one derived from its blob.

    Most tests care only whether a blob landed, so they pass the blob alone and
    the path is noise; the ones about `orphaned` report paths to a reader and
    have to name them.
    """
    return entry[1] if isinstance(entry, tuple) else f"some/{entry}"


def _name_only(changes: tuple[str | tuple[str, str], ...], args: list[str]) -> str:
    """What `git diff --name-only` prints for `changes`, a rename given as `(old, new)`.

    Git pairs a deleted path with a similar added one and prints the pair as its
    new name alone. `--no-renames` prints the deletion and the addition, and it
    is what every read of which paths a change touched sends
    (`vcs.changed_path_args`). Measured on git 2.43.0, 2026-09-25: a retitle git
    scores `R078` prints one name under `--name-only` and both, sorted, under
    `--no-renames`. A fake that printed a rename one way whatever it was asked
    let a test pass against a git that does not behave that way (`PL-J16N`).
    `-z`, which that read sends too, ends each path with NUL (`PL-PVW2`), and
    a read without it gets each path ended by a newline. `show --format=
    --name-only` prints the same listing as `diff`, measured on git 2.43.0,
    2026-09-27, so one formatter answers both.

    Every fake here prints a `--name-only` listing through this, so a flag a
    read gains or drops is modelled once rather than in each fake: `PL-NK1L`'s
    `-z` was nine hand-written answers in this file (`PL-3LLZ`).
    """
    apart = "--no-renames" in args
    paths: list[str] = []
    for change in changes:
        if isinstance(change, tuple):
            paths.extend(change if apart else change[1:])
        else:
            paths.append(change)
    end = "\0" if "-z" in args else "\n"
    return "".join(f"{path}{end}" for path in sorted(paths))


def _raw(records: Iterable[tuple[str, str] | tuple[str, str, str]], args: list[str]) -> str:
    """What `git diff --raw` and `log --raw` print, a record per changed file.

    `(oid, path)` is a file added and `(before, after, path)` one modified, by
    the blobs it held. The `-z` form alone: each record's status fields end
    with NUL and its path with another, measured on git 2.43.0, 2026-09-27.
    Every `--raw` read sends `-z` (`vcs.changed_path_args`), and a read that
    stopped would be handed a shape it no longer parses, so the formatter
    refuses it instead (`PL-3LLZ`). Neither kind prints differently under
    `--no-renames`, which only splits a rename this does not model.
    """
    assert "-z" in args, f"a `--raw` read without -z, which no fake here models: {args}"
    printed = []
    for record in records:
        if len(record) == 2:
            oid, path = record
            printed.append(f":000000 100644 {'0' * 40} {oid} A\0{path}\0")
        else:
            before, after, path = record
            printed.append(f":100644 100644 {before} {after} M\0{path}\0")
    return "".join(printed)


def _numstat(rows: Iterable[tuple[int, int, str]], args: list[str]) -> str:
    """What `git diff --numstat` prints for rows of `(added, deleted, path)`.

    The `-z` form alone, each row ended with NUL, measured on git 2.43.0,
    2026-09-27; refused without it, for `_raw`'s reason.
    """
    assert "-z" in args, f"a `--numstat` read without -z, which no fake here models: {args}"
    return "".join(f"{added}\t{deleted}\t{path}\0" for added, deleted, path in rows)


def _log_names(commits: Iterable[tuple[str, str, Sequence[str]]], args: list[str]) -> str:
    """What `log --format=%x1e%H%x1f%s --name-only` prints for `(hash, subject, paths)`.

    The `-z` form, measured on git 2.43.0, 2026-10-18: each commit's format
    line ended with NUL, then one `\\n` and each path ended with NUL, and a
    merge, which names no path, as its format line alone. `vcs.orphaned` asks
    this walk with `-z` but without `changed_path_args` (`PL-JTCQ`), and a read
    that stopped would be handed a shape it no longer parses, so the formatter
    refuses it.
    """
    assert "-z" in args, f"a `--name-only` walk without -z, which no fake here models: {args}"
    return "".join(
        f"\x1e{commit}\x1f{subject}\0"
        + ("\n" + "".join(f"{path}\0" for path in paths) if paths else "")
        for commit, subject, paths in commits
    )


def _default_run(args: list[str], root: Path) -> str:
    """What git answers here when a fake's own tests have no opinion: nothing.

    Every fake below that has not answered a read by its last line falls
    through to this, so a read added to `vcs.py` that they should all answer
    one way is taught here once, where `PL-YDL6` taught one to four fakes
    separately (`PL-3LLZ`). A fake answers what its own tests turn on before
    it gets here; one that must not be asked anything else raises, or answers
    `SILENT`, and never reaches it.

    **Only an answer every fake falling through would give belongs here.** Any
    other answer is a fake answering a question its tests never considered,
    which is how a test comes to pass for the wrong reason. That is why the
    fakes resolving `BASE` keep their own `rev-parse`: moved here, it would
    newly resolve the base for fakes whose tests never asked. Today the one
    uniform answer is the empty string, which is what each fake returned by
    hand before this.
    """
    return ""


def _runner(
    refs: list[str],
    merged: list[str] | None = None,
    unrelated: tuple[str, ...] = (),
    adds: dict[str, list[str] | list[tuple[str, str]]] | None = None,
    on_base: set[str] | None = None,
    touched: dict[str, list[tuple[str, tuple[str, ...]]]] | None = None,
    tips: dict[str, dict[str, tuple[str, str]]] | None = None,
    duplicated: tuple[str, ...] = (),
    copies: dict[str, str] | None = None,
):
    """A git that holds `refs`, for `orphaned` to read.

    `unrelated` names the refs whose merge-base with the default branch does
    not resolve - a truncated clone's missing history, which git answers with
    a failure rather than an empty result.

    `tips` maps a ref to the two-dot diff between the default branch's tip and
    its own, per path, as `(added, deleted)` counts - which is what says whether
    a path `adds` reports as never landed is one the base is still missing.
    Left out, every such path differs by an addition, which is what a branch
    genuinely carrying work looks like.

    `duplicated` names the refs whose divergence from the default branch is one
    rewritten history: the same commits twice over, which content comparison
    cannot tell from a merge.

    `copies` maps `<rev>:<path>` to what `git show` prints for it: the two
    copies of a path whose tip diff only removes lines, which `_superseded`
    reads for a statement the base lacks (`PL-F7Z6`).

    `adds` maps a ref to the blobs it introduces since its fork point and
    `on_base` names the blobs the default branch wrote since then, which is
    what separates a branch whose work has landed from one still carrying it.
    The fake answers the base's object walk from it too, which `claims` reads.
    `touched` maps a ref to its commits as (subject, paths), newest first,
    which is what `orphaned` reads to tell a commit the merge took from one
    nothing took.
    """

    def run(args: list[str], root: Path) -> str:
        if args[0] == "rev-parse":
            return f"{BASE}\n" if args[-1] == BASE else ""
        if args[0] == "show" and copies is not None:
            return copies.get(args[1], "")
        if args[0] == "for-each-ref":
            if any(arg.startswith("--merged=") for arg in args):
                return "\n".join(merged or [])
            return "\n".join(refs)
        if args[0] == "merge-base":
            return "" if args[-1] in unrelated else "0123456789abcdef\n"
        if args[0] == "rev-list" and "--objects" in args:
            # The object walk the landing split reads, in the shape git writes
            # it: one oid per line, a path after it for anything but a commit.
            return "\n".join(f"{blob} some/path/{blob}" for blob in sorted(on_base or set()))
        if args[0] == "diff" and "--numstat" in args:
            # The tip comparison: `diff --numstat --no-renames <base> <ref> --`
            # then the paths asked about. A path git does not name is one the
            # two tips agree on, so the fake omits it rather than reporting zeros.
            asked = args[args.index("--") + 1 :]
            per_path = (tips or {}).get(args[args.index("--") - 1])
            rows: list[tuple[int, int, str]] = []
            for path in asked:
                if per_path is None:
                    rows.append((1, 0, path))
                    continue
                counts = per_path.get(path)
                if counts is not None:
                    rows.append((counts[0], counts[1], path))
            return _numstat(rows, args)
        if args[0] == "diff" and "--diff-filter=D" in args:
            # The deletions a ref made since its fork: none, in these branches.
            return ""
        if args[0] == "diff":
            return _raw(
                ((_blob(entry), _path(entry)) for entry in (adds or {}).get(args[-2], [])), args
            )
        if args[0] == "log":
            if "--raw" in args:
                # `_written_since`: what the base's commits wrote since the fork.
                return _raw(
                    ((blob, f"some/path/{blob}") for blob in sorted(on_base or set())), args
                )
            if "--left-right" in args:
                # The rewrite fingerprint: the same author date and subject on
                # both sides of the divergence, which is what a rewrite leaves
                # and what forking and committing cannot produce. `--reverse`
                # puts the oldest first, and that is the commit the rule reads.
                walked = args[-2].split("...")[-1]
                if walked not in duplicated:
                    return ""
                # `%x00` between the fields, spelled explicitly: a `\0` written
                # against a digit is read as an octal escape, which is how the
                # author date `100` first reached this as a backspace.
                kept = ("1750000000", "p1", "a commit the rewrite kept")
                return "\n".join(
                    "\x00".join((side, short, *kept))
                    for side, short in (("<", "aaaaaaa"), (">", "bbbbbbb"))
                )
            if "--name-only" in args:
                # `orphaned` decides on this walk - a commit *none* of whose
                # paths reached the base - so the fake has to answer it.
                walked = args[-2]
                return _log_names(
                    (
                        (f"{walked}@{position}", subject, paths)
                        for position, (subject, paths) in enumerate((touched or {}).get(walked, []))
                    ),
                    args,
                )
            wanted = [arg for arg in args if arg.startswith("--find-object=")]
            if wanted:
                held = wanted[0].split("=", 1)[1] in (on_base or set())
                return "fedcba9876543210\n" if held else ""
        return _default_run(args, root)

    return run


HARNESS = "origin/claude/roadmap-release-write-failure-nhsjwo"


def test_the_branch_id_pattern_is_the_stores_grammar() -> None:
    """The branch-name read uses the store's grammar, so the two cannot drift apart.

    `BRANCH_ID_RE` used to spell the alphabet out a second time in lower case,
    which the check that refuses second spellings could not see (`PL-PB8V`).
    Embedding `ID_PATTERN` is what moves this read with any change to the
    alphabet; the two tables pin that the move changed nothing it matched.
    """
    assert ID_PATTERN in BRANCH_ID_RE.pattern

    for name, held in (
        ("claude/pl-k7qx-short-slug", "PL-K7QX"),
        ("claude/PL-K7QX", "PL-K7QX"),
        ("pl-001", "PL-001"),
        ("claude/fix_pl-8888_again", "PL-8888"),
    ):
        match = BRANCH_ID_RE.search(name)
        assert match is not None, name
        assert match.group(1).upper() == held

    for name in (
        "claude/pl-aaaa-slug",
        "claude/pl-k7qx1-slug",
        "claude/pl-12-slug",
        "claude/xpl-k7qx-slug",
        "claude/pl-k7qxslug",
        "claude/pl-k7qxa-slug",
        "claude/pl-k7qx.slug",
        "claude/eager-gauss-3kxw0u",
    ):
        assert BRANCH_ID_RE.search(name) is None, name


def test_a_pathspec_too_long_for_one_command_line_is_split_rather_than_sent() -> None:
    """The bound the hoist needs, and it is a safety bound rather than a speed one.

    Asking about a whole ref's paths at once puts them all on one command line.
    An argv over the platform's `ARG_MAX` does not fail loudly: `subprocess`
    raises, `_run_git` answers the empty string, and a `--numstat` that names
    no paths reads as "the tips agree about every one of them" - so every
    in-flight mark the ref carries would be dropped, which is the direction
    this module must never fail in. Splitting on a byte budget removes the
    failure mode rather than making it rarer.

    The budget holds about a thousand queue paths, so this is reachable only by
    a branch far larger than any this store has seen; the test fabricates one.
    """
    paths = tuple(
        f"docs/items/PL-{index:04d}-a-fabricated-item-file-name.md" for index in range(4000)
    )
    chunks = list(_pathspec_chunks(paths))

    assert len(chunks) > 1
    assert sum(len(chunk) for chunk in chunks) == len(paths)
    assert [path for chunk in chunks for path in chunk] == list(paths)
    for chunk in chunks:
        assert sum(len(path) + 1 for path in chunk) <= _PATHSPEC_BYTES


def test_a_split_pathspec_answers_every_path_it_was_given() -> None:
    """Splitting changes how many times git is asked, never what it is told.

    Each chunk's absences are read against that chunk alone, because "git did
    not name this path" means "the tips agree" only about paths that call
    actually asked for. Read against the union it would be a silent false
    positive for every path answered in some other chunk.
    """
    paths = tuple(
        f"docs/items/PL-{index:04d}-a-fabricated-item-file-name.md" for index in range(4000)
    )
    agreed = {paths[0], paths[2500], paths[-1]}
    asked: list[tuple[str, ...]] = []

    def run(args: list[str], root: Path) -> str:
        chunk = tuple(args[args.index("--") + 1 :])
        asked.append(chunk)
        return _numstat(((3, 1, path) for path in chunk if path not in agreed), args)

    superseded = _superseded(HARNESS, BASE, paths, ROOT, run)

    assert len(asked) > 1
    assert superseded == agreed


def _removal_runner(path: str, base: str, ref: str | None):
    """A git whose two tips differ on `path` by removals alone, each copy shown as given.

    `None` for the branch's copy is a `show` git did not answer.
    """

    def run(args: list[str], root: Path) -> str:
        if args[0] == "diff":
            return _numstat([(0, 1, path)], args)
        if args[0] == "show":
            shown = {f"{BASE}:{path}": base, f"{HARNESS}:{path}": ref}[args[1]]
            return SILENT if shown is None else shown
        return _default_run(args, root)

    return run


def test_a_path_the_branch_deleted_stays_superseded_in_any_format() -> None:
    """A deleted copy holds nothing, whether or not a reader here reads its format (`PL-F7Z6`)."""
    path = "config/settings.toml"

    assert _superseded(HARNESS, BASE, (path,), ROOT, _removal_runner(path, "a = 1\n", "")) == {path}


@pytest.mark.parametrize(
    ("path", "base", "ref"),
    [
        ("notes.md", "One.\n\nTwo.\n", None),
        (
            "notes.md",
            "---\nid: X\nno field reads this\n---\nOne.\n\nTwo.\n",
            "---\nid: X\nno field reads this\n---\nOne.\n",
        ),
        ("tool.py", "x = 1\ny = 2\nleft = 'open\n", "x = 1\nleft = 'open\n"),
        ("config/settings.toml", "a = 1\nb = 2\n", "a = 1\n"),
    ],
    ids=["git did not show it", "a line no field reads", "the parser refuses it", "no reader here"],
)
def test_a_removal_no_statement_read_answered_leaves_its_path_outstanding(
    path: str, base: str, ref: str | None
) -> None:
    """Each silence of the statement read keeps the path reported (`PL-F7Z6`).

    Every copy here cuts a whole statement, which a read that answered would
    call superseded. A `show` git did not answer is the dangerous one: its
    silence strips to the empty string a deleted copy prints.
    """
    assert _superseded(HARNESS, BASE, (path,), ROOT, _removal_runner(path, base, ref)) == set()


@pytest.mark.parametrize(
    ("base", "ref", "superseded"),
    [
        ("## Allowed\n\nx\n\n## Refused\n\ny\n", "## Allowed\n\nx\n\ny\n", False),
        ("## Allowed\n\n### On Sundays\n\nx\n", "## Allowed\n\nx\n", False),
        ("Allowed\n---\n\nx\n\nRefused\n---\n\ny\n", "Allowed\n---\n\nx\n\ny\n", False),
        ("- ## Allowed\n\n  x\n\n  ## Refused\n\n  y\n", "- ## Allowed\n\n  x\n\n  y\n", False),
        ("## Allowed\n\nx\n\n## Refused\n\ny\n", "## Allowed\n\nx\n", True),
        (
            "## Allowed\n\nx\n\n## Unused\n\n## Refused\n\ny\n",
            "## Allowed\n\nx\n\n## Refused\n\ny\n",
            True,
        ),
    ],
    ids=[
        "a heading between two sections",
        "a sub-heading",
        "a setext heading",
        "a heading a list item holds",
        "a whole last section",
        "a heading over no statement",
    ],
)
def test_a_removed_heading_is_a_change_to_the_section_it_ended(
    base: str, ref: str, superseded: bool
) -> None:
    """`PL-HLS1`: a statement is read under the headings whose sections hold it.

    Every ref here only cuts lines. Cutting `## Refused` moves `y` into the
    section above, a rule the base refused now allowed, and read without its
    heading each statement the ref held was one the base held too, so the ref
    read as holding nothing more and `stranded` dropped the edit. Cutting a
    section whole, or a heading with nothing under it, moves nothing, and the
    base still holds everything the ref holds.
    """
    path = "notes.md"
    item = "---\nid: PL-0001\ntitle: On main\nstatus: ready\n---\n\n"

    found = _superseded(HARNESS, BASE, (path,), ROOT, _removal_runner(path, base, ref))

    assert found == ({path} if superseded else set())
    assert _standing(item + base, item + ref) == ("behind" if superseded else "ahead")


def test_tags_are_read_from_the_repository() -> None:
    read = tags(ROOT, runner=lambda args, root: "v0.1.0\nv0.2.0\n")

    assert read.names == frozenset({"v0.1.0", "v0.2.0"})
    assert read.known


def test_a_ref_name_holding_a_line_separator_is_read_as_one_ref(tmp_path: Path) -> None:
    """`PL-K1D6`: git accepts U+2028 in a ref name and prints it raw.

    Read with `splitlines()`, the tag `v1`, U+2028, `x` came back as tags `v1`
    and `x`, and the branch as two unreadable refs, out of `unlanded`.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("base", a_txt="a\n")
    tag, branch = "v1\u2028x", "claude/a\u2028b"
    repo.git("tag", tag)
    repo.git("checkout", "-q", "-b", branch)
    repo.commit("work", b_txt="b\n")
    repo.git("checkout", "-q", "main")

    refs = _unlanded_refs("main", repo.root, _run_git, include_remote=False)

    assert tags(repo.root).names == frozenset({tag})
    assert (refs.candidates, refs.unlanded, refs.unreadable) == ([branch], [branch], set())


def test_a_repository_holding_no_tags_answers_with_an_empty_set() -> None:
    """The answered emptiness, which `release.is_untagged` holds to nothing."""
    read = tags(ROOT, runner=lambda args, root: "")

    assert read.names == frozenset()
    assert read.known


def test_a_git_that_will_not_say_which_tags_exist_declines_rather_than_answering_none() -> None:
    """The two used to be one value, and the release gate acts on the difference.

    `is_untagged` reads an empty set as "this project does not tag" and holds
    the project to nothing - correct for a repository that answered, and free
    passage for one that did not: the cut went ahead with the tag gate skipped
    and nothing said. `cmd_release` refuses on `declined` now, so the direction
    turns on this distinction and not on a set that means both (`PL-ZPDM`).
    """
    silent = tags(ROOT, runner=lambda args, root: SILENT)

    assert silent.names == frozenset()
    assert not silent.known
    assert "tag --list" in silent.declined


def test_a_git_that_will_not_diff_declines_rather_than_reporting_no_changed_items() -> None:
    """An empty set that means "git would not say" carries its reason (`PL-ZPDM`).

    A branch that changed no item produces the same empty set, and a caller
    has to tell the two apart.
    """
    silent = changed_items(ROOT, BASE, runner=lambda args, root: SILENT)

    assert silent.identifiers == frozenset()
    assert not silent.known
    assert "did not answer" in silent.declined

    # A git that ran and found nothing is the other case, and still an answer:
    # this branch changed no item file, which is a fact about the branch.
    answered = changed_items(ROOT, BASE, runner=lambda args, root: "")

    assert answered.identifiers == frozenset()
    assert answered.known


def _refs(known: dict[str, str]):
    """A git that resolves exactly the refs given, and counts what they say."""

    def run(args: list[str], root: Path) -> str:
        if args[:2] == ["rev-parse", "--verify"]:
            return known.get(args[-1], "")
        if args[:2] == ["rev-list", "--count"]:
            return known.get(args[-1], "")
        return _default_run(args, root)

    return run


def test_the_default_base_prefers_the_ref_the_branch_forked_from() -> None:
    """A local `main` in a fresh clone is not what the branch diverged from."""
    runner = _refs({"origin/main": "abc123", "main": "def456"})

    assert default_base(ROOT, runner=runner) == "origin/main"


def test_the_default_base_falls_back_to_a_local_branch() -> None:
    base = default_base(ROOT, runner=_refs({"main": "def456"}))

    assert base == "main"
    # Reached by git answering `no` for both remote candidates, which is an
    # answer: this is the checkout the fallback is *for*, so it is not a guess.
    assert resolved(base)


def test_a_repository_resolving_no_default_branch_says_the_base_was_guessed() -> None:
    """The literal `main` handed back for a checkout that has no `main` (`PL-73P0`).

    It still answers, and it still answers `main`, because sixteen reads in this
    module interpolate the base into a message and the empty string names
    nothing. What has changed is that the answer carries the mark, so a caller
    comparing against it can tell the ref was picked rather than read.
    """
    base = default_base(ROOT, runner=_refs({}))

    assert base == "main"
    assert not resolved(base)


def test_a_base_reached_by_falling_past_an_unanswered_probe_is_a_guess() -> None:
    """A real ref can still be the wrong one, and this is the costly case.

    `main` resolves, so nothing here looks broken - but the probe for
    `origin/main` went unanswered, and the remote ref may be sitting there
    unread. A fresh clone's local `main` can trail the remote by many commits,
    and a diff taken against it reports everything that landed in between as
    this branch's own work: the measured instance named 20 paths outside an
    item's commission where the true answer was 4.
    """

    def run(args: list[str], root: Path) -> str:
        if args[-1] == "origin/main":
            return SILENT
        return "def456" if args[-1] == "main" else _default_run(args, root)

    base = default_base(ROOT, runner=run)

    assert base == "main"
    assert not resolved(base)


def test_a_base_every_candidate_was_read_for_is_not_marked() -> None:
    """The ordinary path stays unmarked, or the mark means nothing.

    A guard against the cheap way to pass the tests above: marking every answer
    would satisfy them and would make `resolved` useless to every caller.
    """
    assert resolved(default_base(ROOT, runner=_refs({"origin/main": "abc123"})))
    assert resolved(default_base(ROOT, runner=_refs({"origin/main": "a", "main": "b"})))


def test_the_default_branch_is_the_default_base_by_its_name_on_the_remote() -> None:
    """What GitHub's API and `git fetch origin` take, read off the ref (`PL-9KLN`)."""
    assert default_branch(ROOT, runner=_refs({"origin/main": "a", "main": "b"})) == "main"
    assert default_branch(ROOT, runner=_refs({"origin/master": "abc123"})) == "master"
    assert default_branch(ROOT, runner=_refs({"main": "def456"})) == "main"


def test_a_guessed_default_branch_is_still_marked_as_one() -> None:
    """The name is cut from the ref, which drops the mark, so it is put back."""
    guessed = default_branch(ROOT, runner=_refs({}))

    assert guessed == "main"
    assert not resolved(guessed)
    assert resolved(default_branch(ROOT, runner=_refs({"origin/main": "abc123"})))


def test_a_local_base_behind_its_remote_is_counted() -> None:
    runner = _refs({"origin/main": "abc123", "main..origin/main": "7"})

    assert behind_remote(ROOT, "main", runner=runner) == 7


def test_a_base_current_with_its_remote_counts_zero() -> None:
    runner = _refs({"origin/main": "abc123", "main..origin/main": "0"})

    assert behind_remote(ROOT, "main", runner=runner) == 0


def test_a_remote_base_is_not_judged_against_a_remote_of_its_own() -> None:
    assert behind_remote(ROOT, "origin/main", runner=_refs({"origin/origin/main": "x"})) is None


def test_a_base_with_no_counterpart_on_the_remote_is_not_judged() -> None:
    assert behind_remote(ROOT, "topic", runner=_refs({})) is None


def _pr_runner(shallow: str, subjects: list[str]):
    def run(args: list[str], root: Path) -> str:
        if args[:2] == ["rev-parse", "--is-shallow-repository"]:
            return shallow + "\n" if shallow else ""
        if args[0] == "rev-parse":
            return "origin/main\n"
        if args[0] == "log":
            return "\n".join(subjects)
        return _default_run(args, root)

    return run


SUBJECTS = [
    "Merge pull request #86 from stuthedew/claude/scope-gate-freeze",
    "PL-ZQ9C: record the pull request (#87)",
    "Release v0.2.7",
]


def test_both_merge_subject_forms_name_their_pull_request() -> None:
    history = merged_pull_requests(ROOT, runner=_pr_runner("false", SUBJECTS))

    assert history.known
    assert history.numbers == frozenset({86, 87})


def test_a_shallow_clone_declines_and_says_why() -> None:
    """Its missing commits are the oldest, so it would report settled work as broken."""
    history = merged_pull_requests(ROOT, runner=_pr_runner("true", SUBJECTS))

    assert not history.known
    assert "shallow" in history.declined
    assert history.numbers == frozenset()


def test_a_shallow_clone_is_not_deepened_to_get_an_answer() -> None:
    """`docket check` runs from a bare tree with no network; it must stay that way."""
    asked: list[list[str]] = []

    def run(args: list[str], root: Path) -> str:
        asked.append(args)
        return (
            "true\n"
            if args[:2] == ["rev-parse", "--is-shallow-repository"]
            else _default_run(args, root)
        )

    merged_pull_requests(ROOT, runner=run)

    assert not any(args[0] in ("fetch", "clone", "remote") for args in asked)


def _since_runner(log: str, shallow: str = "false") -> Runner:
    def run(args: list[str], root: Path) -> str:
        if args[:2] == ["rev-parse", "--is-shallow-repository"]:
            return shallow + "\n"
        return log if "log" in args else _default_run(args, root)

    return run


def test_since_filed_counts_a_commit_once_per_path_and_only_beneath_it(tmp_path: Path) -> None:
    """A directory counts a commit once however many files it changed, and a sibling never.

    `docs/items` must not count a change to `docs/itemsX/`, which a bare
    prefix test would, and a path deleted since filing is the one reported
    gone rather than merely absent (`PL-TQN2`).
    """
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("a\n")
    log = "\x1fc1\0\nM\0src/a.py\0A\0src/b.py\0\x1fc2\0\nM\0docs/itemsX/y.md\0D\0gone.py\0"

    report = since_filed(
        tmp_path,
        ("src/", "src/a.py", "docs/items", "gone.py"),
        date(2026, 8, 5),
        runner=_since_runner(log),
    )

    assert report.known
    assert [(p.path, p.exists, p.commits, p.deleted) for p in report.paths] == [
        ("src/", True, 1, False),
        ("src/a.py", True, 1, False),
        ("docs/items", False, 0, False),
        ("gone.py", False, 1, True),
    ]


def test_since_filed_declines_on_a_shallow_clone_and_keeps_what_the_tree_says(
    tmp_path: Path,
) -> None:
    """Its missing commits are the oldest, which this read is about - so no count, not zero."""
    (tmp_path / "a.py").write_text("a\n")

    report = since_filed(
        tmp_path, ("a.py", "b.py"), date(2026, 8, 5), runner=_since_runner("", "true")
    )

    assert not report.known
    assert "shallow" in report.declined
    assert [(p.path, p.exists, p.commits) for p in report.paths] == [
        ("a.py", True, None),
        ("b.py", False, None),
    ]


def test_gone_paths_names_a_stale_touches_path_with_the_newest_commit_to_change_it(
    tmp_path: Path,
) -> None:
    """Newest first, so the first commit naming a path is the one that took it out.

    Only absent paths are put to git, once each; a directory is held by any file
    beneath it, and `docs/items` is not held by `docs/itemsX/`, which a bare
    prefix test would say it is. A path no commit names is a file the work will
    create, and is left out (`PL-8JY7`).
    """
    (tmp_path / "kept.py").write_text("k\n")
    log = "\x1fc2\0\ngone.py\0\x1fc1\0\ngone.py\0old/x.py\0docs/itemsX/y.md\0"
    asked: list[list[str]] = []

    def run(args: list[str], root: Path) -> str:
        asked.append(args)
        return _since_runner(log)(args, root)

    report = gone_paths(
        tmp_path, ["kept.py", "gone.py", "old/", "docs/items", "planned.py", "gone.py"], runner=run
    )

    assert report.known
    assert report.gone == (("gone.py", "c2"), ("old/", "c1"))
    [walk] = [args for args in asked if "log" in args]
    assert walk[walk.index("--") + 1 :] == ["docs/items", "gone.py", "old/", "planned.py"]


def test_a_stale_touches_read_asks_git_nothing_where_every_path_is_present(tmp_path: Path) -> None:
    """Nothing present can be gone, so even a shallow clone has its answer without git."""
    (tmp_path / "a.py").write_text("a\n")

    def run(args: list[str], root: Path) -> str:
        raise AssertionError(f"asked git {args}")

    assert gone_paths(tmp_path, ["a.py"], runner=run) == GoneReport()


def test_a_stale_touches_read_declines_on_a_shallow_clone_or_a_silent_git(tmp_path: Path) -> None:
    """Either way the history is unread, and a partial reading must not pass as a clean one."""

    def silent(args: list[str], root: Path) -> str:
        return SILENT if "log" in args else _since_runner("")(args, root)

    shallow = gone_paths(tmp_path, ["gone.py"], runner=_since_runner("\x1fc1\0\ngone.py\0", "true"))
    unanswered = gone_paths(tmp_path, ["gone.py"], runner=silent)

    assert (shallow.known, shallow.gone) == (False, ())
    assert "shallow" in shallow.declined
    assert (unanswered.known, unanswered.gone) == (False, ())
    assert "did not answer" in unanswered.declined


def test_a_git_that_cannot_say_whether_the_checkout_is_complete_declines() -> None:
    history = merged_pull_requests(ROOT, runner=lambda args, root: "")

    assert not history.known
    assert "complete" in history.declined


def test_a_checkout_with_no_readable_default_branch_declines() -> None:
    history = merged_pull_requests(ROOT, runner=_pr_runner("false", []))

    assert not history.known


def test_a_hash_that_merely_looks_like_a_number_is_not_a_pull_request() -> None:
    subjects = ["Fix the thing #71 mentioned", "Merge branch 'main' into topic"]
    history = merged_pull_requests(ROOT, runner=_pr_runner("false", subjects))

    assert history.known and history.numbers == frozenset()


def _tree_runner(
    trees: dict[str, dict[str, str]],
    titles: dict[str, str] | None = None,
    forks: dict[str, dict[str, str]] | None = None,
):
    """A git that holds the given trees, as `ref -> {item file: contents}`.

    Deliberately almost no commit graph: no `--merged`, no ancestry, nothing a
    shallow clone would answer wrongly. If these tests pass with a runner that
    cannot answer a containment question, the implementation is not asking
    one.

    `forks` is the tree each ref forked from, for the one history question
    `stranded` does put (`_Landings`, `PL-WVSX`): whether the ref wrote a copy
    since its fork, and whether the base did. A ref with no entry here has no
    fork git can name, and its copies are read by text alone. Without that
    question the base rewriting its own prose leaves the ref holding lines the
    base lacks - which on text alone is indistinguishable from the ref having
    written them.

    A tree keyed `HEAD` is the checkout's own, and is deliberately not listed
    by `for-each-ref`: git lists refs under `refs/heads` and `refs/remotes`,
    and `HEAD` is neither.
    """
    forked = forks or {}

    def raw(before: Mapping[str, str], after: Mapping[str, str], args: list[str]) -> str:
        """`--raw` records for every item file whose text differs between two trees."""
        return _raw(
            (
                (
                    hashlib.sha1(before.get(name, "").encode()).hexdigest(),
                    hashlib.sha1(text.encode()).hexdigest(),
                    f"docs/items/{name}",
                )
                for name, text in after.items()
                if before.get(name) != text
            ),
            args,
        )

    def run(args: list[str], root: Path) -> str:
        if args[0] == "for-each-ref":
            return "\n".join(ref for ref in trees if ref != "HEAD")
        if args[:2] == ["rev-parse", "--verify"]:
            return "abc123\n" if args[-1] in trees else ""
        if args[0] == "merge-base":
            return f"fork-of-{args[2]}\n" if args[2] in forked else ""
        if args[0] == "log" and "--raw" in args:
            # What the base wrote since the ref's fork: the fork's tree
            # against the base's, which `^fork-of-<ref> <base>` names.
            fork = next(arg for arg in args if arg.startswith("^fork-of-"))
            base = args[args.index(fork) + 1]
            return raw(forked[fork.removeprefix("^fork-of-")], trees.get(base, {}), args)
        if args[0] == "diff" and "--raw" in args:
            # What the ref wrote since its fork: the fork's tree against its own.
            ref = next(arg for arg in args if arg.startswith("fork-of-")).removeprefix("fork-of-")
            return raw(forked[ref], trees.get(ref, {}), args)
        if args[0] == "ls-tree":
            return _tree_lines(
                {
                    f"docs/items/{name}": text
                    for name, text in trees.get(_tree_ref(args), {}).items()
                }
            )
        if args[0] == "show":
            ref, _, path = args[1].partition(":")
            return trees.get(ref, {}).get(path.rsplit("/", 1)[-1], "")
        return _default_run(args, root)

    return run


def _document(identifier: str, title: str) -> str:
    return f"---\nid: {identifier}\ntitle: {title}\nstatus: untriaged\n---\n\n**Problem.** x\n"


MAIN = {"PL-0001-on-main.md": _document("PL-0001", "On main")}


def test_an_item_only_on_a_branch_is_reported() -> None:
    runner = _tree_runner(
        {
            "origin/main": MAIN,
            "origin/claude/abandoned": {
                **MAIN,
                "PL-K7QX-lost-thought.md": _document("PL-K7QX", "A lost thought"),
            },
        }
    )

    report = stranded(ROOT, {"PL-0001"}, runner=runner)

    assert [(i.identifier, i.title) for i in report.items] == [("PL-K7QX", "A lost thought")]
    assert report.items[0].branches == ("origin/claude/abandoned",)
    assert report.items[0].path == "docs/items/PL-K7QX-lost-thought.md"


def test_an_item_the_default_branch_holds_is_not_stranded() -> None:
    """However its commits got there - a squash merge contains none of them."""
    runner = _tree_runner({"origin/main": MAIN, "origin/claude/squashed": MAIN})

    assert stranded(ROOT, set(), runner=runner).items == ()


def test_an_item_this_checkout_already_holds_is_not_reported_back_to_it() -> None:
    """The session that captured it can see it; it is at risk, not lost."""
    branch = {**MAIN, "PL-K7QX-just-captured.md": _document("PL-K7QX", "Just captured")}
    runner = _tree_runner({"origin/main": MAIN, "claude/this-session": branch})

    assert stranded(ROOT, {"PL-0001", "PL-K7QX"}, runner=runner).items == ()


def test_an_item_that_landed_after_this_branch_forked_is_not_stranded() -> None:
    """A stale working tree lacks it, so the default branch has to be read too."""
    landed = {**MAIN, "PL-M3PP-landed-later.md": _document("PL-M3PP", "Landed later")}
    runner = _tree_runner({"origin/main": landed, "origin/claude/other": landed})

    assert stranded(ROOT, {"PL-0001"}, runner=runner).items == ()


def test_every_branch_holding_a_copy_is_named() -> None:
    """A branch named nowhere strands nothing; naming one copy would break that."""
    branch = {**MAIN, "PL-K7QX-two-copies.md": _document("PL-K7QX", "Two copies")}
    runner = _tree_runner(
        {"origin/main": MAIN, "claude/local": branch, "origin/claude/local": branch}
    )

    report = stranded(ROOT, {"PL-0001"}, runner=runner)

    assert report.items[0].branches == ("claude/local", "origin/claude/local")


def test_a_file_that_is_not_an_item_is_ignored() -> None:
    runner = _tree_runner({"origin/main": MAIN, "origin/topic": {**MAIN, "README.md": "notes"}})

    assert stranded(ROOT, {"PL-0001"}, runner=runner).items == ()


def test_the_number_of_refs_read_is_part_of_the_answer() -> None:
    """ "Nothing stranded" from two refs and from twenty are different claims."""
    runner = _tree_runner({"origin/main": MAIN, "origin/a": MAIN, "origin/b": MAIN})

    assert stranded(ROOT, {"PL-0001"}, runner=runner).refs_read == 3


def test_no_git_declines_rather_than_reporting_a_clean_store() -> None:
    report = stranded(ROOT, set(), runner=lambda args, root: "")

    assert not report.known
    assert report.items == ()


def test_a_default_branch_with_no_items_declines() -> None:
    """Otherwise every item on every branch reads as stranded: long, alarming, wrong."""
    runner = _tree_runner(
        {"origin/main": {}, "origin/topic": {"PL-K7QX-x.md": _document("PL-K7QX", "x")}}
    )

    report = stranded(ROOT, set(), runner=runner)

    assert not report.known
    assert "origin/main" in report.declined


# The item `#325` landed while a checkout eight minutes behind was reading, and
# the branch GitHub deleted on that merge.
MERGED = {**MAIN, "PL-XLQ5-triaged-and-merged.md": _document("PL-XLQ5", "Merged as #325")}
DELETED_ON_MERGE = "origin/claude/deleted-on-merge"


def test_a_merged_and_deleted_branch_is_not_reported_as_stranded() -> None:
    """The 2026-09-05 false report, stated as the difference the base makes.

    `PL-XLQ5` merged at 01:13 and GitHub deleted the head branch; this checkout
    held a tracking ref for it and an `origin/main` fetched at 01:05, so at
    01:16 the item read as existing only on a branch. The recovery command that
    finding prints was run, and restored the pre-triage copy over the triaged
    one the merge had just landed (`PL-KBFN`).

    The deleted remote branch is not the signal and cannot be - a merge deletes
    the branch too, so both histories look identical from the ref's absence.
    What separates them is whether the base holds the item, which is only a
    true answer on a base something refreshed. Both halves are asserted here
    because the second is the finding: the same trees give opposite answers
    across one fetch, so how fresh the base is belongs in the answer - which
    the snapshot the report is read against carries, as `Snapshot.fresh`.
    """
    stale = _tree_runner({"origin/main": MAIN, DELETED_ON_MERGE: MERGED})
    fresh = _tree_runner({"origin/main": MERGED, DELETED_ON_MERGE: MERGED})

    assert [i.identifier for i in stranded(ROOT, {"PL-0001"}, runner=stale).items] == ["PL-XLQ5"]
    assert stranded(ROOT, {"PL-0001"}, runner=fresh).items == ()


def test_whether_the_comparison_point_was_refreshed_is_part_of_the_answer() -> None:
    """Said once, by the snapshot the report is read against (`PL-Z909`).

    `stranded` takes no word for it and its report carries no copy of it, so no
    report can say its refs are this command's own fetch when the snapshot says
    they are not: a fetch that answered is fresh, and no fetch is not.
    """
    runner = _tree_runner({"origin/main": MAIN, DELETED_ON_MERGE: MERGED})
    now = datetime(2026, 9, 26, 2, 0, tzinfo=UTC)

    assert not snapshot(ROOT, now=now, runner=runner).fresh
    assert snapshot(ROOT, now=now, fetch=Fetch(FETCHED), runner=runner).fresh


# An item file `main` holds and a branch has written to. This is the commoner
# loss: the file is created once and appended to by every session that learns
# something about it, so the unmerged *section* outnumbers the unmerged file
# (`PL-KSCW`).
APPENDED = {
    "PL-0001-on-main.md": _document("PL-0001", "On main")
    + "\n**Found again 2026-09-20.** A fourth instance, and the count it implies.\n"
}

# The same item after `main` closed it, which is what a branch forked before
# the triage pass is holding an earlier answer to (`PL-MBTZ`).
CLOSED_ON_MAIN = {
    "PL-0001-on-main.md": (
        "---\nid: PL-0001\ntitle: On main\nstatus: done\n"
        "closed: 2026-09-13\npr: 549\n---\n\n**Problem.** x\n"
    )
}


def test_stranded_reports_an_item_modified_only_on_a_branch() -> None:
    """`PL-KSCW`: the file is on the base, and the section is on the branch alone.

    `PL-879R`'s brief was missing a whole section that way - a fourth failure
    shape and the population it implied, written onto
    `origin/claude/focused-dijkstra-outqzu` by the session that found it. The
    id test this read used to make cannot see it: the item is on `main`, so
    the item is not stranded, and only 68 lines of it were.
    """
    runner = _tree_runner({"origin/main": MAIN, "origin/claude/abandoned": APPENDED})

    report = stranded(ROOT, {"PL-0001"}, runner=runner)

    assert report.items == ()
    assert [(edit.identifier, edit.branches) for edit in report.edits] == [
        ("PL-0001", ("origin/claude/abandoned",))
    ]
    assert report.edits[0].path == "docs/items/PL-0001-on-main.md"
    assert report.edits[0].base_path == "docs/items/PL-0001-on-main.md"


def test_a_branch_copy_the_base_has_closed_since_is_not_reported() -> None:
    """`PL-MBTZ`, as it ran on 2026-09-14 and as `PL-XLQ5` was actually dealt.

    `main` held `PL-THPB` at `done`, with a `closed:` date and a `verify:`;
    `origin/claude/next-version-release-o2zzaf` held the `untriaged` copy it
    had forked with. The branch carried nothing `main` lacked, and the reader
    was handed a `git checkout` of it - which restores an untriaged item over
    a closed one and discards everything the closure recorded.
    """
    runner = _tree_runner({"origin/main": CLOSED_ON_MAIN, "origin/claude/release": MAIN})

    report = stranded(ROOT, {"PL-0001"}, runner=runner)

    assert report.items == ()
    assert report.edits == ()


def test_a_ref_reopening_a_closed_item_with_a_block_field_is_ahead() -> None:
    """A field the fold declines arrives empty, so nothing can say the base holds it (`PL-63Y5`).

    The closure arm compared fields alone, and a ref that reopened the item
    with `touches:` written as a block list one path longer answered behind,
    so `stranded` hid the path; PyYAML reads that list as two paths. A
    `reason: |` block scalar did the same. Both now answer ahead, as the
    removal arm already did for one at an equal status.
    """
    base = "---\nid: PL-0001\ntitle: On main\nstatus: done\ntouches: a\n---\n\n**Problem.** x\n"
    block_list = base.replace("status: done", "status: ready").replace(
        "touches: a", "touches:\n  - a\n  - src/new_module.py"
    )
    dropped = base.replace("status: done", "status: dropped\nreason: x")
    block_scalar = dropped.replace("status: dropped\nreason: x", "status: ready\nreason: |\n  y")

    assert _standing(base, block_list) == "ahead"
    assert _standing(dropped, block_scalar) == "ahead"
    assert _standing(base.replace("done", "ready"), block_list) == "ahead"
    name = "PL-0001-on-main.md"
    runner = _tree_runner(
        {"origin/main": {name: base}, "origin/claude/reopened": {name: block_list}}
    )
    assert [edit.identifier for edit in stranded(ROOT, {"PL-0001"}, runner=runner).edits] == [
        "PL-0001"
    ]


def test_a_branch_copy_the_base_has_only_added_to_is_not_reported() -> None:
    """The base holds every line the branch holds and more, so nothing is behind."""
    runner = _tree_runner({"origin/main": APPENDED, "origin/claude/older": MAIN})

    assert stranded(ROOT, {"PL-0001"}, runner=runner).edits == ()


def test_a_copy_the_base_has_held_and_moved_past_is_not_reported() -> None:
    """The base rewrote its own prose, so the branch holds lines the base lacks.

    On the text alone that is indistinguishable from the branch having written
    them, and it is the commonest shape in this store: 2,158 of the 2,180
    branch copies differing from `main` on 2026-09-21 are one the base has
    held. Reading them by text instead called 873 of them ahead. What tells
    them apart is the branch's own history: this copy is the one it forked
    with, and it has not written the file since (`PL-WVSX`). Where git cannot
    say what the branch forked with, the copy is read by text, and reported.
    """
    rewritten = {"PL-0001-on-main.md": _document("PL-0001", "On main").replace("x", "rewritten")}
    trees = {"origin/main": rewritten, "origin/claude/older": MAIN}

    forked = stranded(
        ROOT, {"PL-0001"}, runner=_tree_runner(trees, forks={"origin/claude/older": MAIN})
    )
    unread = stranded(ROOT, {"PL-0001"}, runner=_tree_runner(trees))

    assert forked.edits == ()
    assert [edit.identifier for edit in unread.edits] == ["PL-0001"]


def test_an_edit_this_session_is_holding_is_not_reported_back_to_it() -> None:
    """`known_ids` applied to content: a copy `HEAD` holds is one the session can see."""
    runner = _tree_runner({"origin/main": MAIN, "claude/this-session": APPENDED, "HEAD": APPENDED})

    assert stranded(ROOT, {"PL-0001"}, runner=runner).edits == ()


def test_two_copies_that_each_carry_something_read_as_ahead() -> None:
    """Neither contains the other, and the reader is handed the diff either way.

    Calling this behind would hide the branch's half; the report says only
    that the branch has something the base has not, which is true of it.
    """
    base = _document("PL-0001", "On main") + "\nThe base's own paragraph.\n"
    ref = _document("PL-0001", "On main") + "\nThe branch's own paragraph.\n"

    assert _standing(base, ref) == "ahead"
    assert _standing(base, base) == "equal"


DIGEST_ITEM = """---
id: PL-0001
title: An item in the store
priority: P2
effort: S
status: ready
verify: uv run pytest
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def _store() -> Report:
    from docket.model import parse_item

    return Report(items=[parse_item(DIGEST_ITEM)])


def _digest(
    stranded: StrandedReport | None = None,
    flight: FlightReport | None = None,
    left: OrphanedReport | None = None,
) -> str:
    from docket.render import format_digest

    return format_digest(_store(), flight, None, None, stranded, (), left)


def test_the_digest_names_an_item_only_a_branch_holds() -> None:
    """The one line telling a session the queue it is reading is not all of it."""
    lost = StrandedItem(
        identifier="PL-K7QX",
        title="A lost thought",
        path="docs/items/PL-K7QX-lost.md",
        branches=("origin/claude/abandoned",),
    )

    stated = [
        line for line in _digest(StrandedReport(items=(lost,))).splitlines() if "PL-K7QX" in line
    ]

    assert len(stated) == 1
    assert "A lost thought" in stated[0]
    assert "bin/docket stranded" in stated[0]


def test_the_digest_stays_silent_when_nothing_is_only_on_a_branch() -> None:
    """It is resent on every turn, so it earns its line or does not take one."""
    assert "only on a branch" not in _digest(StrandedReport(refs_read=4))


# A checkout that read one ref and could not read another - the container this
# project's sessions run in, which on 2026-08-31 held exactly one such ref
# (`origin/Review_articles`) while `docket next` said nothing about it.
UNREAD = FlightReport(
    branches=(Branch(name="origin/claude/pl-k7qx-live", item_id="PL-K7QX"),),
    unreadable=("origin/claude/beyond-the-horizon-abcdef",),
    base=BASE,
)
READ = FlightReport(branches=UNREAD.branches, base=BASE)


def test_the_ids_a_caller_ranks_by_are_only_what_the_walk_could_prove() -> None:
    """The unread ref contributes no id, and the report still carries that it exists."""
    assert UNREAD.ids == {"PL-K7QX"}
    assert UNREAD.unreadable == ("origin/claude/beyond-the-horizon-abcdef",)


def test_the_digest_says_when_a_ref_went_unread() -> None:
    """The defect in one line: every session reads the digest, few run `flight`.

    Without it the digest names what is in flight and stays silent about the
    ref that may be carrying more, which reads as "nothing else is in flight"
    rather than as "one ref could not be asked".
    """
    stated = [
        line for line in _digest(flight=UNREAD).splitlines() if "could not be compared" in line
    ]

    assert len(stated) == 1
    assert "1 ref could not be compared with origin/main" in stated[0]
    assert "bin/docket flight" in stated[0]


def test_the_digest_stays_silent_when_every_ref_was_read() -> None:
    """It is resent on every turn, so it earns its line or does not take one."""
    assert "could not be compared" not in _digest(flight=READ)


def test_the_digest_names_a_ref_nothing_can_attribute() -> None:
    """It is the digest that has to carry it, and only in the case that earns it.

    Every session reads the digest and few run `flight`, which is the whole
    argument for the unread line above. The 2026-09-04 decline feared the
    mirror image - a line nobody acts on, resent on every turn - and the count
    that settled it is that no ref in this repository was unattributed that
    day (`PL-B73C`).
    """
    unattributed = FlightReport(
        branches=UNREAD.branches, unattributed=("origin/Review_articles",), base=BASE
    )
    stated = [
        line
        for line in _digest(flight=unattributed).splitlines()
        if "attributable to no item" in line
    ]

    assert len(stated) == 1
    assert "origin/Review_articles" in stated[0]
    assert "file an item or delete the branch" in stated[0]


def test_the_digest_stays_silent_when_every_unlanded_ref_names_something() -> None:
    """The steady state, and the reason no suppression rule was built."""
    assert "attributable to no item" not in _digest(flight=READ)


def test_the_queue_listing_says_when_a_ref_went_unread() -> None:
    from docket.render import format_list

    assert "1 ref could not be compared with origin/main" in format_list(_store(), UNREAD)
    assert "could not be compared" not in format_list(_store(), READ)


def test_the_status_view_says_when_a_ref_went_unread() -> None:
    from docket.render import format_status

    assert "1 ref could not be compared with origin/main" in format_status(_store(), None, UNREAD)
    assert "could not be compared" not in format_status(_store(), None, READ)


def test_the_delegable_list_says_when_a_ref_went_unread() -> None:
    """Both halves of it: a worker handed a list, and a worker handed none."""
    from docket.model import NO_DELEGATION
    from docket.render import format_delegable

    assert "1 ref could not be compared" in format_delegable(_store(), UNREAD, NO_DELEGATION)
    assert "1 ref could not be compared" in format_delegable(
        Report(items=[]), UNREAD, NO_DELEGATION
    )
    assert "could not be compared" not in format_delegable(_store(), READ, NO_DELEGATION)


def test_the_unread_line_counts_the_refs_and_names_where_they_are_listed() -> None:
    from docket.render import format_unread

    both = FlightReport(unreadable=("origin/one", "origin/two"), base=BASE)

    assert format_unread(both).startswith("2 refs could not be compared with origin/main")
    assert format_unread(both).endswith("`bin/docket flight` names them.")
    assert format_unread(FlightReport()) == ""


def _commits(*entries: tuple[str, str, str, str, str]) -> str:
    """A symmetric difference as `git log --left-right --format=%m..%p..%s` prints it.

    Oldest first, which is what `--topo-order --reverse` gives and what the
    rewrite rule reads: `<` for a commit only the base holds, `>` for one only
    the branch holds. The parent field carries one hash for an ordinary commit
    and two for a merge.
    """
    return "".join("\0".join(entry) + "\n" for entry in entries)


def _branch_runner(
    branch: str = "claude/pl-k7qx-live",
    behind: int = 0,
    ahead: int = 0,
    landed: tuple[str, ...] = (),
    unrelated: bool = False,
    base_exists: bool = True,
    divergence: str = "",
):
    """A git holding one checked-out branch at a known position against the base.

    `unrelated` is the case the counts guard exists for: `merge-base` finds
    nothing, and `rev-list --left-right --count` would still answer - with the
    length of each side of two unrelated histories, which reads exactly like a
    position. `divergence` is what the symmetric difference holds, which is a
    different read and the one that tells a rewrite from a fork.
    """

    def run(args: list[str], root: Path) -> str:
        if args[:3] == ["rev-parse", "--abbrev-ref", "HEAD"]:
            return f"{branch}\n"
        if args[0] == "rev-parse":
            return f"{args[-1]}\n" if args[-1] == BASE and base_exists else ""
        if args[0] == "merge-base":
            return "" if unrelated else "0123456789abcdef\n"
        if args[0] == "rev-list":
            return f"{behind}\t{ahead}\n"
        if args[:2] == ["log", "--topo-order"]:
            return divergence
        if args[0] == "log":
            return "\n".join(f"{identifier} Something that landed" for identifier in landed)
        return _default_run(args, root)

    return run


def test_branch_state_reports_the_position_when_the_base_has_not_moved() -> None:
    state = branch_state(ROOT, runner=_branch_runner(ahead=2))

    assert state.disposition == "current"
    assert (state.branch, state.base, state.behind, state.ahead) == (
        "claude/pl-k7qx-live",
        BASE,
        0,
        2,
    )
    assert state.landed == ()


def test_branch_state_says_restart_when_the_branch_is_behind_with_nothing_of_its_own() -> None:
    """Its work merged or it never had any, and `checkout -B` is safe either way."""
    state = branch_state(ROOT, runner=_branch_runner(behind=4))

    assert state.disposition == "restart"


def test_branch_state_says_merge_when_the_branch_is_behind_and_carrying_work() -> None:
    """The case that costs the rework cycle: work of its own, on a base that moved."""
    state = branch_state(ROOT, runner=_branch_runner(behind=4, ahead=2))

    assert state.disposition == "merge"


def test_branch_state_says_pull_on_the_default_branch_itself() -> None:
    state = branch_state(ROOT, runner=_branch_runner(branch="main", behind=3))

    assert state.disposition == "pull"
    assert state.is_default


def test_branch_state_declines_rather_than_counting_two_unrelated_histories() -> None:
    """`rev-list --left-right --count` does not fail on refs sharing no history.

    It reports the whole length of each side, which reads like a position and
    is not one - and a fabricated "98 ahead" argues against merging in exactly
    the case the line exists to catch. So the fork point is proven first.
    """
    state = branch_state(ROOT, runner=_branch_runner(behind=98, ahead=98, unrelated=True))

    assert state.disposition == ""
    assert "shares no readable history" in state.declined
    assert (state.behind, state.ahead) == (0, 0)


def test_branch_state_names_the_items_that_landed_while_the_branch_sat() -> None:
    """The counts say the base moved; this says what moved, which is the question."""
    state = branch_state(
        ROOT, runner=_branch_runner(behind=2, ahead=1, landed=("PL-K7QX", "PL-9Y42"))
    )

    assert state.landed == ("PL-K7QX", "PL-9Y42")


# --- a rewritten history, which the counts alone read as ordinary divergence -
#
# `filter-repo` and `filter-branch` rebuild every commit, so a branch left on
# the old history is counted as hundreds behind *and* hundreds ahead. Merging,
# resetting or `checkout -B` onto the base - the three things that count
# invites - each lose whatever the branch pushed into the rewrite's window,
# which is the incident behind `PL-YGF3`.

REWRITE = _commits(
    ("<", "aaa1111", "1788256800", "p0", "PL-0001 The first commit"),
    (">", "bbb1111", "1788256800", "p0", "PL-0001 The first commit"),
    ("<", "aaa2222", "1788343200", "aaa1111", "PL-0002 The second commit"),
    (">", "bbb2222", "1788343200", "bbb1111", "PL-0002 The second commit"),
    ("<", "aaa3333", "1788688800", "aaa2222", "PL-9Y42 Landed after the rewrite"),
    (">", "bbb3333", "1788602400", "bbb2222", "PL-K7QX Capture what only this branch holds"),
)


def test_a_rewritten_base_is_told_apart_from_a_branch_that_is_merely_behind() -> None:
    """The divergence begins in commits the base also holds, under other hashes.

    Same author date and same subject on both sides: that is what a rewrite
    preserves and what a fork cannot fabricate. What is left over - here one
    capture - is the only copy of itself anywhere.
    """
    state = branch_state(ROOT, runner=_branch_runner(behind=3, ahead=3, divergence=REWRITE))

    assert state.disposition == REWRITTEN
    assert state.rewrite is not None
    assert state.rewrite.duplicated == 2
    assert state.rewrite.own == (("bbb3333", "PL-K7QX Capture what only this branch holds"),)
    assert state.rewrite.total == 3


def test_an_ordinary_divergence_makes_no_rewrite_claim() -> None:
    """A branch that sat while the base moved matches nothing, and merging is right."""
    ordinary = _commits(
        (">", "bbb1111", "1788256800", "p0", "PL-K7QX Do the thing"),
        ("<", "aaa2222", "1788343200", "p0", "PL-9Y42 Validate wash-in"),
    )
    state = branch_state(ROOT, runner=_branch_runner(behind=1, ahead=1, divergence=ordinary))

    assert state.rewrite is None
    assert state.disposition == "merge"


def test_a_commit_cherry_picked_from_the_base_is_not_a_rewritten_history() -> None:
    """The rule reads the *oldest* divergent commit, not any duplicate anywhere.

    A branch that forked, did its own work and then took a commit from the base
    holds a duplicate too. It is not on stale history, and telling it to
    cherry-pick its way onto a new base would be an answer to a question it
    does not have.
    """
    picked = _commits(
        (">", "bbb1111", "1788256800", "p0", "PL-K7QX Do the thing"),
        ("<", "aaa2222", "1788343200", "p0", "PL-9Y42 Validate wash-in"),
        (">", "bbb2222", "1788343200", "bbb1111", "PL-9Y42 Validate wash-in"),
    )
    state = branch_state(ROOT, runner=_branch_runner(behind=1, ahead=2, divergence=picked))

    assert state.rewrite is None
    assert state.disposition == "merge"


def test_a_rewrite_with_no_fork_point_is_reported_rather_than_declined() -> None:
    """The usual shape, and the one the fork-point guard used to swallow whole.

    Measured 2026-09-06: a `filter-branch --index-filter` rewrite of a
    four-commit repository leaves *no* merge base, so this arrived at the
    decline about a `--depth` fetch - advice that does nothing to a rewritten
    clone, and that leaves the reader holding the reflex the item is about.
    Proving the two sides are one duplicated history is what makes the counts
    mean something here.
    """
    state = branch_state(
        ROOT, runner=_branch_runner(behind=3, ahead=3, unrelated=True, divergence=REWRITE)
    )

    assert state.disposition == REWRITTEN
    assert state.declined == ""
    assert (state.behind, state.ahead) == (3, 3)
    # Nothing "landed" across a history this one shares no commit with.
    assert state.landed == ()


def test_two_commits_sharing_a_date_and_a_subject_match_one_on_the_base_once() -> None:
    """Under-reporting what is held only here is the failure that costs commits."""
    repeated = _commits(
        ("<", "aaa1111", "1788256800", "p0", "Fix the typo"),
        (">", "bbb1111", "1788256800", "p0", "Fix the typo"),
        (">", "bbb2222", "1788256800", "bbb1111", "Fix the typo"),
    )
    state = branch_state(ROOT, runner=_branch_runner(behind=1, ahead=2, divergence=repeated))

    assert state.rewrite is not None
    assert state.rewrite.own == (("bbb2222", "Fix the typo"),)


def test_the_rewritten_branch_line_replaces_the_advice_that_would_lose_the_work() -> None:
    """Both ordinary commands are destructive here, so neither is offered."""
    from docket.render import format_branch_state

    printed = format_branch_state(
        BranchState(
            branch="claude/pl-k7qx-live",
            base=BASE,
            behind=699,
            ahead=703,
            rewrite=RewriteReport(
                duplicated=702, own=(("2966d9b", "PL-8PS6 Capture the fresh gas flow range"),)
            ),
        )
    )

    assert "rewritten history, not divergence" in printed
    assert "2966d9b PL-8PS6 Capture the fresh gas flow range" in printed
    assert "git checkout -B claude/pl-k7qx-live-rewritten origin/main" in printed
    assert "git cherry-pick 2966d9b" in printed
    # Tags are the half a branch-only cleanup misses: they still point into the
    # old history, and `git fetch` will not move one that already exists.
    assert "git fetch --tags --force origin" in printed
    assert f"git merge {BASE}" not in printed
    assert "git checkout -B claude/pl-k7qx-live origin/main" not in printed


def test_every_commit_held_only_here_is_listed_and_picked() -> None:
    """A truncated recovery command is the failure this whole report prevents.

    It would look complete and drop exactly what it was printed to save, and no
    shorter honest form exists: no git command lists the commits held only
    here, because telling them from the duplicated ones is the read this module
    just did.
    """
    from docket.render import format_branch_state

    own = tuple((f"c{index:07d}", f"PL-000{index} Commit {index}") for index in range(9))
    printed = format_branch_state(
        BranchState(
            branch="claude/pl-k7qx-live",
            base=BASE,
            behind=40,
            ahead=49,
            rewrite=RewriteReport(duplicated=40, own=own),
        )
    )

    assert all(f"{short} {subject}" in printed for short, subject in own)
    picked = next(line for line in printed.splitlines() if "cherry-pick" in line)
    assert all(short in picked for short, _ in own)


def test_a_merge_commit_held_only_here_says_what_cherry_pick_needs() -> None:
    """`git cherry-pick` refuses a merge without `-m`, and one of the two commits
    the incident lost was the merge that resolved the branch's conflicts."""
    from docket.render import format_branch_state

    printed = format_branch_state(
        BranchState(
            branch="claude/pl-k7qx-live",
            base=BASE,
            behind=9,
            ahead=11,
            rewrite=RewriteReport(
                duplicated=9,
                own=(("2966d9b", "Merge origin/main into claude/pl-k7qx-live"),),
                merges=True,
            ),
        )
    )

    assert "cherry-pick -m 1" in printed


def test_a_rewrite_the_branch_added_nothing_to_is_moved_across_whole() -> None:
    """A local copy of the default branch left on the old history: nothing to save."""
    from docket.render import format_branch_state

    printed = format_branch_state(
        BranchState(
            branch="main", base=BASE, behind=700, ahead=699, rewrite=RewriteReport(duplicated=699)
        )
    )

    assert "Nothing is held only here" in printed
    assert f"git checkout -B main {BASE}" in printed
    assert "git fetch --tags --force origin" in printed
    assert "cherry-pick" not in printed


def test_branch_state_declines_on_a_detached_head() -> None:
    state = branch_state(ROOT, runner=lambda args, root: "HEAD\n")

    assert state.disposition == ""
    assert "no branch is checked out" in state.declined


def test_branch_state_declines_when_the_checkout_has_no_base_to_compare() -> None:
    state = branch_state(ROOT, runner=_branch_runner(base_exists=False))

    assert state.disposition == ""
    assert state.declined


def test_the_branch_state_line_prints_the_command_for_each_state() -> None:
    """The recovery command is printed, never run: `checkout -B` discards commits."""
    from docket.render import format_branch_state

    restart = format_branch_state(BranchState(branch="claude/pl-k7qx-live", base=BASE, behind=4))
    merge = format_branch_state(
        BranchState(branch="claude/pl-k7qx-live", base=BASE, behind=4, ahead=2)
    )

    assert "git checkout -B claude/pl-k7qx-live origin/main" in restart
    assert f"git merge {BASE}" in merge
    assert "rebase" not in restart + merge


def test_the_branch_state_line_says_when_nothing_refreshed_the_base() -> None:
    """A position measured against a ref nobody refreshed is a report, not a claim.

    The caveat is the snapshot's one sentence, handed in by the caller as
    `rests_on` (`PL-XBV4`), so `branch` words it exactly as every other read
    command does; the renderer prints it beneath the position and invents
    nothing where the caller passed nothing.
    """
    from docket.render import format_branch_state

    state = BranchState(branch="main", base=BASE, behind=1)
    caveat = "Nothing refreshed the refs for this answer (`--no-fetch`): read from the clone."
    stale = format_branch_state(state, rests_on=caveat)
    fresh = format_branch_state(BranchState(branch="main", base=BASE, behind=1))

    assert f"  {caveat}" in stale
    assert "refreshed" not in fresh


# --- which closures already stand on the base, and what the base records -----
#
# The number does not exist when the closure is committed - it travels with its
# work, which is what stops a merge taking the fix and leaving the item open -
# and the branch writes it onto the closure while its pull request is open,
# before the merge (`PL-HMZZ`). So the base is asked two things of one tree
# read per closure in question: does the closure stand there, and what does its
# copy record. Nothing here reads history; the readings that once derived the
# number from merge subjects and item-file history are gone with their tests.

CLOSED = "---\nid: {id}\ntitle: T\nstatus: done\n---\n"


OPEN_ITEM = "---\nid: {id}\ntitle: T\nstatus: ready\n---\n"


RECORDED_CLOSURE = "---\nid: {id}\ntitle: T\nstatus: done\npr: {pr}\n---\n"


def _base_tree_runner(on_base: dict[str, str], log: list[list[str]] | None = None):
    """A git whose default branch holds `on_base`, file name to text, and nothing else.

    `ls-tree` lists that same tree, which is what the read falls back to when a
    name does not resolve: an item the base holds under another name.
    """

    def run(args: list[str], root: Path) -> str:
        if log is not None:
            log.append(args)
        if args[0] == "rev-parse":
            return f"{BASE}\n" if args[-1] == BASE else ""
        if args[0] == "for-each-ref":
            return f"{BASE}\n"
        if args[0] == "show":
            revision, _, path = args[-1].partition(":")
            return on_base.get(path.split("/")[-1], "") if revision == BASE else ""
        if args[0] == "ls-tree":
            return "".join(
                f"100644 blob {index:040x}\tdocs/items/{name}\0"
                for index, name in enumerate(on_base)
            )
        return _default_run(args, root)

    return run


def test_a_landed_closure_is_reported_with_the_number_the_base_records() -> None:
    run = _base_tree_runner({"PL-K7QX-a.md": RECORDED_CLOSURE.format(id="PL-K7QX", pr=148)})

    report = closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run)

    assert report.landed == frozenset({"PL-K7QX"})
    assert report.unlanded == frozenset()
    assert report.numbers == {"PL-K7QX": 148}


def test_a_landed_closure_the_base_holds_without_a_number_records_none() -> None:
    # A closure that reached the base before the rule, or past the check: the
    # caller's error, and nothing here guesses a number for it.
    run = _base_tree_runner({"PL-K7QX-a.md": CLOSED.format(id="PL-K7QX")})

    report = closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run)

    assert report.landed == frozenset({"PL-K7QX"})
    assert report.numbers == {}


def test_a_closure_the_base_holds_open_is_still_in_flight() -> None:
    run = _base_tree_runner({"PL-K7QX-a.md": OPEN_ITEM.format(id="PL-K7QX")})

    report = closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run)

    assert report.landed == frozenset()
    assert report.unlanded == frozenset({"PL-K7QX"})


def test_a_closure_the_base_has_no_copy_of_is_in_flight_too() -> None:
    # An item captured and closed on the same branch: no file on the base, and
    # the fallback finds no other name for it either.
    report = closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=_base_tree_runner({}))

    assert report.known
    assert report.unlanded == frozenset({"PL-K7QX"})


def test_a_closure_the_base_holds_under_another_name_is_read_there() -> None:
    """A title edit renames the file, and a landed closure must not read as unlanded.

    Harmless while nothing wrote on the strength of it; `docket record N` now
    does, and would have replaced this closure's `pr: 148` with the branch's own
    number.
    """
    log: list[list[str]] = []
    run = _base_tree_runner(
        {"PL-K7QX-the-old-title.md": RECORDED_CLOSURE.format(id="PL-K7QX", pr=148)}, log
    )

    report = closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-the-new-title.md"}, runner=run)

    assert report.landed == frozenset({"PL-K7QX"})
    assert report.numbers == {"PL-K7QX": 148}
    assert [args for args in log if args[0] == "ls-tree"], "the base's ids were never listed"


def test_the_base_s_ids_are_listed_only_when_a_name_fails_to_resolve() -> None:
    # One `git show` per closure is the whole cost on a healthy store.
    log: list[list[str]] = []
    run = _base_tree_runner({"PL-K7QX-a.md": CLOSED.format(id="PL-K7QX")}, log)

    closures_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run)

    assert not [args for args in log if args[0] == "ls-tree"]


def test_no_closure_in_question_costs_no_tree_read() -> None:
    log: list[list[str]] = []

    closures_on_base(ROOT, {}, runner=_base_tree_runner({}, log))

    assert not [args for args in log if args[0] in ("show", "ls-tree", "log")]


def _lost_runner(tree: list[str], history: list[str], *, shallow: str = "false"):
    """A git whose `ref` tree holds `tree` and whose history holds `history`.

    `history` is spelled the way `rev-list --objects` prints it - `<sha> SP
    <path>`, newest commit first - because the ordering is load-bearing: the
    first blob seen for an id is the last content it had, and that is what the
    report hands back for recovery.
    """

    def run(args: list[str], root: Path) -> str:
        if args[0] == "ls-tree":
            return _tree_lines({path: path for path in tree})
        if args[0] == "rev-list":
            return "\n".join(history)
        if args[0] == "rev-parse" and args[-1] == "--is-shallow-repository":
            return shallow
        return _default_run(args, root)

    return run


def test_lost_finds_an_item_the_history_holds_and_the_tree_does_not() -> None:
    """The case a merge resolution creates: no commit deletes it, the tree just stops having it."""
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-kept.md"],
            history=[
                "aaa111 docs/items/PL-K1K1-kept.md",
                "bbb222 docs/items/PL-B2B2-dropped-by-a-merge.md",
            ],
        ),
    )

    assert [item.identifier for item in report.items] == ["PL-B2B2"]
    assert report.items[0].blob == "bbb222"
    assert report.items[0].path == "docs/items/PL-B2B2-dropped-by-a-merge.md"
    assert report.known


def test_lost_does_not_report_a_renamed_item_file() -> None:
    """A title change renames the file, adding one path and removing another.

    By path that reads as a loss, which is why the comparison is by id. The
    same trap `stranded` documents, met here from the other direction.
    """
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-the-new-title.md"],
            history=[
                "aaa222 docs/items/PL-K1K1-the-new-title.md",
                "aaa111 docs/items/PL-K1K1-the-old-title.md",
            ],
        ),
    )

    assert report.known
    assert report.items == ()


def test_lost_hands_back_the_newest_blob_of_a_file_that_changed() -> None:
    """Recovery should restore the item as it last stood, not as it was captured."""
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-kept.md"],
            history=[
                "newest0 docs/items/PL-B2B2-edited-then-lost.md",
                "oldest0 docs/items/PL-B2B2-edited-then-lost.md",
                "aaa111 docs/items/PL-K1K1-kept.md",
            ],
        ),
    )

    assert [item.blob for item in report.items] == ["newest0"]


def test_lost_ignores_paths_outside_the_store() -> None:
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-kept.md"],
            history=[
                "aaa111 docs/items/PL-K1K1-kept.md",
                "ccc333 docs/archive/PL-C3C3-not-an-item-any-more.md",
                "ddd444 README.md",
            ],
        ),
    )

    assert report.known
    assert report.items == ()


def test_lost_declines_rather_than_reporting_every_id_when_the_store_cannot_be_read() -> None:
    """An unreadable tree would make the whole history read as lost - long, alarming and wrong."""
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(tree=[], history=["aaa111 docs/items/PL-K1K1-kept.md"]),
    )

    assert not report.known
    assert "whole history would read as lost" in report.declined
    assert report.items == ()


def test_lost_marks_a_truncated_clone_so_a_clean_answer_is_not_overclaimed() -> None:
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-kept.md"],
            history=["aaa111 docs/items/PL-K1K1-kept.md"],
            shallow="true",
        ),
    )

    assert report.items == ()
    assert report.truncated


def test_lost_treats_an_unanswerable_shallow_question_as_truncated() -> None:
    """`is_shallow` returns None when git will not say; absence proves nothing."""
    report = lost(
        ROOT,
        items_dir="docs/items",
        runner=_lost_runner(
            tree=["docs/items/PL-K1K1-kept.md"],
            history=["aaa111 docs/items/PL-K1K1-kept.md"],
            shallow="",
        ),
    )

    assert report.truncated


REV = "abc123"


def _closed_by_runner(
    touched: tuple[str | tuple[str, str], ...],
    trees: dict[str, str],
    *,
    resolves: bool = True,
    parent: bool = True,
    log: list[list[str]] | None = None,
):
    """A git whose `trees` map `<ref>:<path>` to the text held there.

    `touched` is what the commit changed under the item directory, which is
    what `git diff --name-only` against the first parent answers, a rename
    listed as `_name_only` says git lists it. `resolves` and `parent` are the
    two ways the read declines: a revision this checkout does not hold, and
    one whose parent it does not hold.
    """

    def run(args: list[str], root: Path) -> str:
        if log is not None:
            log.append(args)
        if args[0] == "rev-parse":
            if args[-1].startswith(f"{REV}^^"):
                return f"{REV}~1\n" if parent else ""
            return f"{REV}\n" if resolves else ""
        if args[0] == "diff":
            return _name_only(touched, args)
        if args[0] == "ls-tree":
            prefix = f"{_tree_ref(args)}:"
            return _tree_lines({k[len(prefix) :]: k for k in sorted(trees) if k.startswith(prefix)})
        if args[0] == "show":
            return trees.get(args[-1], "")
        return _default_run(args, root)

    return run


def test_a_commit_that_writes_done_closed_the_item() -> None:
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",),
        {
            f"{REV}:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX"),
            f"{REV}^:items/PL-K7QX-a.md": OPEN_ITEM.format(id="PL-K7QX"),
        },
    )

    report = closed_by(REV, ROOT, items_dir="items", runner=run)

    assert report.known
    assert report.paths == {"PL-K7QX": "items/PL-K7QX-a.md"}


def test_an_item_already_done_at_the_parent_was_not_closed_here() -> None:
    """The stricter half of the question, and the one a number depends on.

    A pull request records its number on what it closed, never on what was
    already closed when it branched - a later edit to a finished item's brief
    touches the file and must not be read as the closure.
    """
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",),
        {
            f"{REV}:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX"),
            f"{REV}^:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX"),
        },
    )

    assert closed_by(REV, ROOT, items_dir="items", runner=run).closed == ()


def test_a_closed_item_renamed_by_the_commit_was_not_closed_by_it() -> None:
    """A title edit renames the file, so the path proves nothing; the id does.

    Comparing paths would find nothing at the new name in the parent tree and
    read that as a closure, stamping this commit's number over the one that
    actually closed the item.
    """
    run = _closed_by_runner(
        (("items/PL-K7QX-old.md", "items/PL-K7QX-new.md"),),
        {
            f"{REV}:items/PL-K7QX-new.md": CLOSED.format(id="PL-K7QX"),
            f"{REV}^:items/PL-K7QX-old.md": CLOSED.format(id="PL-K7QX"),
        },
    )

    assert closed_by(REV, ROOT, items_dir="items", runner=run).closed == ()


def test_an_item_this_commit_created_and_closed_counts() -> None:
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",), {f"{REV}:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX")}
    )

    assert closed_by(REV, ROOT, items_dir="items", runner=run).paths == {
        "PL-K7QX": "items/PL-K7QX-a.md"
    }


def test_a_commit_that_only_captures_closes_nothing() -> None:
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",), {f"{REV}:items/PL-K7QX-a.md": OPEN_ITEM.format(id="PL-K7QX")}
    )

    report = closed_by(REV, ROOT, items_dir="items", runner=run)

    assert report.known
    assert report.closed == ()


def test_a_touched_file_that_is_not_an_item_is_ignored() -> None:
    run = _closed_by_runner(("items/README.md",), {f"{REV}:items/README.md": "not an item"})

    assert closed_by(REV, ROOT, items_dir="items", runner=run).closed == ()


def test_only_the_files_the_commit_touched_are_read() -> None:
    """What keeps this at a handful of tree reads rather than one per item."""
    log: list[list[str]] = []
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",),
        {
            f"{REV}:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX"),
            f"{REV}:items/PL-B1C2-b.md": CLOSED.format(id="PL-B1C2"),
            f"{REV}^:items/PL-B1C2-b.md": CLOSED.format(id="PL-B1C2"),
        },
        log=log,
    )

    closed_by(REV, ROOT, items_dir="items", runner=run)

    assert not [args for args in log if args[0] == "show" and "PL-B1C2" in args[-1]]


def test_a_revision_with_no_parent_here_declines_rather_than_answering() -> None:
    """At `fetch-depth: 1` there is nothing to compare against.

    Answering anyway would read as "everything done here was closed here",
    which would stamp one pull request number across the whole store.
    """
    run = _closed_by_runner(
        ("items/PL-K7QX-a.md",),
        {f"{REV}:items/PL-K7QX-a.md": CLOSED.format(id="PL-K7QX")},
        parent=False,
    )

    report = closed_by(REV, ROOT, items_dir="items", runner=run)

    assert not report.known
    assert "parent is outside this checkout" in report.declined
    assert report.closed == ()


def test_a_revision_this_checkout_does_not_hold_declines() -> None:
    run = _closed_by_runner((), {}, resolves=False)

    report = closed_by(REV, ROOT, items_dir="items", runner=run)

    assert not report.known
    assert "names no commit here" in report.declined


def _files_runner(diffs: dict[str, list[str]], counts: dict[str, int] | None = None):
    """A git that answers `diff --name-only` and `rev-list --count` per ref.

    A ref absent from `diffs` answers with the empty string `_run_git` returns
    for a failure, which is the case the guard has to tell from a branch that
    genuinely changed nothing.
    """

    def run(args: list[str], root: Path) -> str:
        if args[0] == "diff":
            ref = args[-1].split("...")[-1]
            return _name_only(tuple(diffs.get(ref, [])), args)
        if args[0] == "rev-list":
            ref = args[2].split("..")[-1]
            return f"{(counts or {}).get(ref, 0)}\n"
        raise AssertionError(f"unexpected git call: {args}")

    return run


def _flight(*branches: tuple[str, str], unreadable: tuple[str, ...] = ()) -> FlightReport:
    return FlightReport(
        branches=tuple(Branch(name=name, item_id=item) for name, item in branches),
        unreadable=unreadable,
        base=BASE,
    )


def test_a_branch_reports_the_files_it_has_changed() -> None:
    run = _files_runner({"origin/feature": ["src/app/view.py", "docs/MODEL.md"]})

    files = files_in_flight(ROOT, _flight(("origin/feature", "PL-K7QX")), runner=run)

    assert files.base == BASE
    assert [entry.branch for entry in files.branches] == ["origin/feature"]
    assert files.branches[0].paths == ("docs/MODEL.md", "src/app/view.py")
    assert files.branches[0].item_ids == ("PL-K7QX",)


def test_two_items_on_one_branch_are_reported_once_naming_both() -> None:
    run = _files_runner({"origin/feature": ["a.py"]})

    files = files_in_flight(
        ROOT, _flight(("origin/feature", "PL-K7QX"), ("origin/feature", "PL-41B2")), runner=run
    )

    assert len(files.branches) == 1
    assert files.branches[0].item_ids == ("PL-41B2", "PL-K7QX")


def test_a_ref_whose_commits_went_unread_is_not_diffed() -> None:
    """The merge-base a three-dot diff needs is the one that already failed."""
    run = _files_runner({})

    files = files_in_flight(
        ROOT, _flight(("origin/truncated", "PL-K7QX"), unreadable=("origin/truncated",)), runner=run
    )

    assert files.branches == ()
    assert files.unreadable == ("origin/truncated",)


def test_an_empty_diff_on_a_branch_holding_commits_is_named_unread() -> None:
    """`_run_git` answers a failure with the empty string a clean branch gives.

    Reporting the first as the second would say a branch changes nothing when
    the truth is that nothing could be read about it.
    """
    run = _files_runner({}, counts={"origin/feature": 3})

    files = files_in_flight(ROOT, _flight(("origin/feature", "PL-K7QX")), runner=run)

    assert files.branches == ()
    assert files.unreadable == ("origin/feature",)


def test_an_empty_diff_on_a_branch_whose_commits_change_no_file_is_reported_as_empty() -> None:
    """A branch that has only been claimed: a claim is an empty commit (`PL-Z5WB`)."""
    run = _files_runner({}, counts={"origin/feature": 0})

    files = files_in_flight(ROOT, _flight(("origin/feature", "PL-K7QX")), runner=run)

    assert [entry.paths for entry in files.branches] == [()]
    assert files.unreadable == ()


def test_a_report_with_no_base_reads_nothing() -> None:
    """No base means the flight read itself declined; there is nothing to diff."""
    files = files_in_flight(ROOT, FlightReport(), runner=_files_runner({}))

    assert files == FlightFiles()


# A branch whose pull request merged and which was then pushed to again: the
# base holds `landed.txt` and has never held `pushed-after.md`.
PARTLY = "claude/pl-k7qx-partly-landed"


def _orphaned(
    adds: dict[str, list[tuple[str, str]]],
    on_base: set[str],
    refs: list[str] | None = None,
    merged: list[str] | None = None,
    touched: dict[str, list[tuple[str, tuple[str, ...]]]] | None = None,
    tips: dict[str, dict[str, tuple[str, str]]] | None = None,
    duplicated: tuple[str, ...] = (),
    copies: dict[str, str] | None = None,
) -> OrphanedReport:
    return orphaned(
        ROOT,
        runner=_runner(
            refs or [PARTLY],
            merged,
            adds=adds,
            on_base=on_base,
            touched=touched,
            tips=tips,
            duplicated=duplicated,
            copies=copies,
        ),
    )


def test_a_branch_pushed_to_after_its_pull_request_merged_is_reported() -> None:
    """The failure this exists for: one commit that no merge will ever take.

    A pull request merges the head it was opened against. A commit pushed to
    the branch afterwards is merged by nothing, conflicts with nothing and
    fails no check - and unless it happened to touch `docs/items/`, nothing in
    this project noticed before `orphaned` (`PL-3D2M`).
    """
    report = _orphaned(
        adds={PARTLY: [("a1", "landed.txt"), ("a2", "pushed-after.md")]},
        on_base={"a1"},
        touched={
            PARTLY: [
                ("PL-ZSV6 the rule pushed after the merge", ("pushed-after.md",)),
                ("PL-K7QX the work the pull request took", ("landed.txt",)),
            ]
        },
    )

    assert [branch.ref for branch in report.branches] == [PARTLY]
    assert report.branches[0].outstanding == ("pushed-after.md",)
    assert report.branches[0].landed == ("landed.txt",)
    assert [commit.subject for commit in report.branches[0].commits] == [
        "PL-ZSV6 the rule pushed after the merge"
    ]


def test_a_branch_that_revised_its_own_file_before_merging_carries_nothing() -> None:
    """The branch changed its mind once, and nothing was left behind (`PL-XLQ5`).

    An early commit wrote one version of a file and a later commit on the same
    branch rewrote it. The squash carried only the final version, so the
    intermediate blob is one the default branch has genuinely never held - and
    `_landing_split`, which asks after historical blobs, calls it outstanding.

    Observed 2026-09-05 on `origin/claude/next-workflow-item-c2b07p`,
    immediately after `PL-X3WZ` merged as `#324`: four files reported while
    `git diff origin/main HEAD` was empty. The tip comparison is that two-dot
    diff, and it is empty here for the same reason.
    """
    report = _orphaned(
        adds={PARTLY: [("a1", "landed.txt"), ("a2", "revised.py")]},
        on_base={"a1"},
        touched={
            PARTLY: [
                ("PL-X3WZ rename the helper", ("revised.py",)),
                ("PL-X3WZ introduce the helper", ("landed.txt",)),
            ]
        },
        tips={PARTLY: {}},
    )

    assert report.branches == ()
    assert report.rewritten == ()


def test_a_branch_whose_file_the_base_then_added_to_carries_nothing() -> None:
    """Supersession on the *base*, which is the expensive direction (`PL-XLQ5`).

    `PL-1VFK` (`#437`) recovered two stranded items by re-applying them and
    appended a recovery note to one in the same commit, so the blob the branch
    introduced for that file is one `main` has never held while `main`'s copy is
    a strict superset of it. The `recover:` line this report would hand a reader
    is a `git checkout` of the branch's older copy over the newer one, which
    deletes the note.

    Going from the base to the ref therefore only *removes* lines, and that is
    what the counts say: nothing is missing from the base. Each statement the
    branch's copy holds is one the base's holds too, which is what makes the
    count's reading true (`PL-F7Z6`); the guard in `tests/unit/test_doc_check.py`
    pins the copy that cut a line out of a statement instead.
    """
    path = "docs/items/PL-6YYR-recovered.md"
    branch_copy = _document("PL-6YYR", "Capture the release tag")
    note = "\n**Recovered.** Re-applied by `PL-1VFK` in `#437`, which is all\nthe base added.\n"
    report = _orphaned(
        adds={PARTLY: [("a1", "landed.txt"), ("a2", path)]},
        on_base={"a1"},
        touched={
            PARTLY: [
                ("PL-6YYR capture the release tag", (path,)),
                ("PL-K7QX the work the pull request took", ("landed.txt",)),
            ]
        },
        tips={PARTLY: {path: ("0", "3")}},
        copies={f"{PARTLY}:{path}": branch_copy, f"{BASE}:{path}": branch_copy + note},
    )

    assert report.branches == ()


def test_a_branch_whose_only_landed_commit_is_docket_record_output_is_not_merged() -> None:
    """Convergence is not a merge, and a whole commit of it is still not a merge (`PL-JBRC`).

    `PL-5TRV` narrowed the merge verdict to "the base took one of this branch's
    commits whole", because two sessions running `bin/docket record` write
    byte-identical lines and each then holds content the other landed. That
    leaves one shape: a commit *entirely* made of `record` output, every path of
    which agrees with the base by convergence rather than by merge.

    A branch carrying one of those and one genuinely outstanding commit then
    reads as a merged pull request with work left behind - and the recovery the
    `docket` skill prescribes for that deletes the ref an open pull request was
    raised against, which is `PL-5TRV`'s harm by a narrower route.
    """
    report = _orphaned(
        adds={PARTLY: [("a1", "docs/items/PL-K7QX-recorded.md"), ("a2", "src/live.py")]},
        on_base={"a1"},
        touched={
            PARTLY: [
                ("PL-K7QX the work this session is still doing", ("src/live.py",)),
                (
                    "PL-K7QX record the merged pull request number",
                    ("docs/items/PL-K7QX-recorded.md",),
                ),
            ]
        },
    )

    assert report.branches == ()


def test_a_branch_on_duplicated_history_is_not_reported_as_orphaned() -> None:
    """A rewrite changes every hash and no byte, so content cannot tell it from a merge.

    `PL-YGF3` observed exactly this on `claude/fresh-gas-flow-range-4bom2g`.
    The hazard is not the report itself - its recovery copies a file - but the
    recipe the `docket` skill prescribes for a branch whose pull request merged,
    which deletes the ref. On pre-rewrite history that ref holds the only copy
    of the commits it carries, so it is named apart from the branches that lead
    a reader there (`PL-Y31G`).
    """
    report = _orphaned(
        adds={PARTLY: [("a1", "landed.txt"), ("a2", "pushed-after.md")]},
        on_base={"a1"},
        touched={
            PARTLY: [
                ("PL-ZSV6 the rule pushed after the merge", ("pushed-after.md",)),
                ("PL-K7QX the work the pull request took", ("landed.txt",)),
            ]
        },
        duplicated=(PARTLY,),
    )

    assert report.branches == ()
    assert report.rewritten == (PARTLY,)


def test_a_branch_that_has_landed_nothing_is_ordinary_work_in_flight() -> None:
    """The signature of a live session, and the one this must stay silent on.

    Measured on this repository the day the rule was written: the single live
    branch introduced seventeen paths and the default branch held none of
    them. A rule that fired there would fire in most sessions and be read past
    in all of them.
    """
    assert (
        _orphaned(adds={PARTLY: [("a1", "one.txt"), ("a2", "two.txt")]}, on_base=set()).branches
        == ()
    )


def test_a_branch_whose_work_all_landed_never_reaches_the_report() -> None:
    """It is excluded as landed before this read begins, not cleared by it."""
    assert (
        _orphaned(
            adds={PARTLY: [("a1", "one.txt"), ("a2", "two.txt")]}, on_base={"a1", "a2"}
        ).branches
        == ()
    )


def test_a_ref_whose_commits_went_unread_is_named_rather_than_answered() -> None:
    """The truncated clone an agent session starts from, reported as a gap."""
    report = orphaned(
        ROOT,
        runner=_runner(
            [PARTLY], adds={PARTLY: [("a1", "landed.txt")]}, on_base={"a1"}, unrelated=(PARTLY,)
        ),
    )

    assert report.branches == ()
    assert report.unreadable == (PARTLY,)
    # Not among the refs read, which the all-clear counts (`PL-WDQN`).
    assert report.refs_read == 0


def test_a_checkout_that_can_read_no_ref_declines_rather_than_answering() -> None:
    """Nothing read is not the same claim as nothing found."""
    report = orphaned(ROOT, runner=_runner([], merged=[]))

    assert not report.known
    assert "no branch refs" in report.declined


def test_a_checkout_whose_every_branch_has_merged_answers_cleanly() -> None:
    """The opposite case, which an empty candidate list reports identically.

    Git listing nothing and git listing only merged branches are opposite
    answers - a check that could not run, and one that ran and found the
    repository sound - so `_Refs` counts the listing before the filter.
    """
    report = orphaned(ROOT, runner=_runner([PARTLY], merged=[PARTLY]))

    assert report.known
    assert report.branches == ()


def test_the_digest_names_a_commit_pushed_after_its_pull_request_merged() -> None:
    """The other half of the line above, for everything that is not an item.

    A dropped commit touching `docs/items/` reached the next session through
    the stranded line; one touching a skill, a rule or `src/` reached nobody
    (`PL-3D2M`). Both now arrive the same way, in text every session reads
    before it does anything else.
    """
    left = OrphanedReport(
        branches=(
            OrphanedBranch(
                ref="claude/pl-k7qx-do-the-thing",
                landed=("work.py",),
                outstanding=("rule.md", "docs/items/PL-ZSV6-a-rule.md"),
                commits=(),
            ),
        ),
        refs_read=1,
    )

    stated = [line for line in _digest(left=left).splitlines() if "pl-k7qx" in line]

    assert len(stated) == 1
    assert "2 files" in stated[0]
    assert "bin/docket stranded" in stated[0]


def test_the_digest_stays_silent_when_no_branch_has_been_left_behind() -> None:
    """The ordinary case, and the one a line resent every turn must not cost."""
    assert "after its pull request merged" not in _digest(left=OrphanedReport(refs_read=2))


def test_a_commit_the_merge_took_and_merged_is_not_work_left_behind() -> None:
    """The regression this check earned on its own first live firing.

    `origin/claude/snapshot-run-history-copy-dw6djz` carried the v0.3.8 release
    commit. `#312` squash-merged it while `#311` was landing edits to the same
    `ROADMAP.md` prose, so the merge wrote the combined text and three of that
    commit's ten paths no longer matched anything the base had held - and the
    branch was reported as carrying lost work while `main` was *ahead* of it.

    One commit, partly landed, is a merge that happened. Only a commit *none*
    of whose paths reached the base is work nothing took (`PL-JHJ3`).
    """
    report = _orphaned(
        adds={
            PARTLY: [
                ("a1", "pyproject.toml"),
                ("a2", "docs/releases/v0.3.8.md"),
                ("b1", "ROADMAP.md"),
            ]
        },
        on_base={"a1", "a2"},
        touched={
            PARTLY: [
                ("Release v0.3.8", ("pyproject.toml", "docs/releases/v0.3.8.md", "ROADMAP.md"))
            ]
        },
    )

    assert report.branches == ()


def test_a_branch_whose_changes_the_base_already_holds_is_not_partly_merged() -> None:
    """The false verdict `#372` drew while it was open, and nothing had merged.

    `claude/triage-fwyuus` was reported as having "already taken the rest of its
    work" while its pull request was open and `origin/main` carried none of its
    triage. What matched was `bin/docket record`: eight of its first commit's
    twelve files changed only by a `pr:` line, and the sessions behind `#366`
    and `#369` had written the same line - the command is deterministic, so both
    sides wrote identical bytes. Eight of twelve agreed with the base and the
    detector read agreement as merge (`PL-5TRV`).

    Content agreement cannot tell a merge from a convergence, and no comparison
    of those eight blobs ever will. What can be told apart is the *unit*: a
    squash merge takes whole commits, so a branch whose pull request merged has
    a commit every path of which the base holds. Convergence lands scattered
    files inside commits and leaves no whole one, which is what the shape below
    asserts - the branch has a wholly outstanding commit, and would have been
    reported for it, and no commit the base took whole.
    """
    report = _orphaned(
        adds={
            PARTLY: [
                ("r1", "docs/items/PL-3JN2-one.md"),
                ("r2", "docs/items/PL-7QW5-two.md"),
                ("w1", "docs/items/PL-7PLY-the-real-work.md"),
                ("w2", "docs/WORKING_NOTES.md"),
            ]
        },
        on_base={"r1", "r2"},
        touched={
            PARTLY: [
                ("PL-7PLY triage the queue", ("docs/WORKING_NOTES.md",)),
                (
                    "PL-7PLY triage, and record the numbers the base also recorded",
                    (
                        "docs/items/PL-3JN2-one.md",
                        "docs/items/PL-7QW5-two.md",
                        "docs/items/PL-7PLY-the-real-work.md",
                    ),
                ),
            ]
        },
    )

    assert report.branches == ()


def test_a_branch_whose_commits_cannot_be_walked_is_not_reported() -> None:
    """No commit to name is no finding to hand a reader, and it says so by silence."""
    assert (
        _orphaned(
            adds={PARTLY: [("a1", "landed.txt"), ("a2", "pushed-after.md")]}, on_base={"a1"}
        ).branches
        == ()
    )


def _base_runner(declared: str = '[project]\nversion = "0.3.8"\n', notes: tuple[str, ...] = ()):
    """A git holding one base ref, its version file, and its release notes.

    Its own runner rather than `_runner`'s: this read asks git two questions
    that one asks none of, and threading them through a helper built for the
    branch walk would make every test there carry arguments it has no use for.
    """

    def run(args: list[str], root: Path) -> str:
        if args[0] == "rev-parse":
            return f"{BASE}\n" if args[-1] == BASE else ""
        if args[0] == "show":
            return declared
        if args[0] == "ls-tree":
            return "".join(f"docs/releases/{name}\0" for name in notes)
        return _default_run(args, root)

    return run


def test_the_base_reports_the_version_and_the_notes_it_holds() -> None:
    report = released_on_base(
        ROOT,
        version_file="pyproject.toml",
        notes_dir="docs/releases",
        runner=_base_runner(notes=("v0.3.7.md", "v0.3.8.md")),
    )

    assert report == BaseRelease(
        base=BASE, version="0.3.8", notes=frozenset({"v0.3.7.md", "v0.3.8.md"}), known=True
    )


def test_notes_are_named_without_the_directory_git_prints_them_under() -> None:
    """The directory is the caller's own constant; repeating it invites two spellings."""
    report = released_on_base(
        ROOT,
        version_file="pyproject.toml",
        notes_dir="docs/releases",
        runner=_base_runner(notes=("v0.3.8.md",)),
    )

    assert report.notes == frozenset({"v0.3.8.md"})


def test_a_base_whose_version_file_cannot_be_read_is_unknown_rather_than_empty() -> None:
    """PL-66FP: a gap in the evidence must not read as a clean bill of health."""
    report = released_on_base(
        ROOT, version_file="pyproject.toml", notes_dir="docs/releases", runner=_base_runner("")
    )

    assert not report.known
    assert report.notes == frozenset()


def test_a_base_whose_version_file_is_not_toml_is_unknown_rather_than_version_less() -> None:
    """A file nothing can read is not one that declares no version (`PL-3DD9`)."""
    report = released_on_base(
        ROOT,
        version_file="pyproject.toml",
        notes_dir="docs/releases",
        runner=_base_runner('version = "0.3.8\n'),
    )

    assert not report.known
    assert report.version == ""


def test_a_base_holding_no_notes_at_all_is_still_a_real_answer() -> None:
    """No notes is what a project that has never cut one looks like."""
    report = released_on_base(
        ROOT, version_file="pyproject.toml", notes_dir="docs/releases", runner=_base_runner()
    )

    assert report.known
    assert report.notes == frozenset()


def test_the_base_is_read_from_the_ref_rather_than_the_working_tree() -> None:
    """The working tree is this session's own cut, which would answer about itself."""
    log: list[list[str]] = []

    def run(args: list[str], root: Path) -> str:
        log.append(args)
        return _base_runner()(args, root)

    released_on_base(ROOT, version_file="pyproject.toml", notes_dir="docs/releases", runner=run)

    assert ["show", f"{BASE}:pyproject.toml"] in log
    assert ["ls-tree", "-z", "--name-only", BASE, "docs/releases/"] in log


def test_an_explicit_base_is_read_instead_of_the_default_one() -> None:
    log: list[list[str]] = []

    def run(args: list[str], root: Path) -> str:
        log.append(args)
        return _base_runner()(args, root)

    report = released_on_base(
        ROOT,
        version_file="pyproject.toml",
        notes_dir="docs/releases",
        base="origin/release",
        runner=run,
    )

    assert report.base == "origin/release"
    assert ["rev-parse", "--verify", "--quiet", BASE] not in log


def _cut_runner(
    notes: dict[str, list[str]],
    merged: tuple[str, ...] = (),
    head: str = "",
    when: str = "2026-09-04T11:34:00+00:00",
):
    """A git whose refs each carry the release-notes paths `notes` gives them.

    Every ref also adds a blob of its own that the base has never held, which
    is what keeps `_unlanded_refs` from reading it as landed - the release
    files alone would not, since a merged release's notes are on the base by
    then, which is the case `on_base` exists for.
    """
    refs = list(notes)

    def run(args: list[str], root: Path) -> str:
        if args[0] == "rev-parse":
            if args[-1] == BASE:
                return f"{BASE}\n"
            return f"{args[-1]}@tip\n" if args[-1] in refs else ""
        if args[0] == "for-each-ref":
            if any(arg.startswith("--merged=") for arg in args):
                return "\n".join(merged)
            return "\n".join(refs)
        if args[0] == "merge-base":
            # `cuts_in_flight` asks whether HEAD contains a ref's tip; git
            # echoes the merge base, so a tip HEAD holds comes back unchanged.
            if args[-1] == "HEAD":
                return f"{args[-2]}\n" if args[-2] == f"{head}@tip" else "elsewhere\n"
            return "fork\n"
        if args[0] == "rev-list":
            return "onbase some/path\n"
        if args[0] == "diff" and "--diff-filter=D" in args:
            # `_Landings.landing` asks which paths a ref deleted: none here.
            return ""
        if args[0] == "diff" and "--name-only" in args:
            ref = next(arg for arg in args if "..." in arg).split("...")[-1]
            return _name_only(tuple(notes.get(ref, [])), args)
        if args[0] == "diff":
            ref = args[-2]
            return _raw(((f"{ref}blob", f"some/{ref}"),), args)
        if args[0] == "log":
            return f"c1\x1f{when}\n"
        return _default_run(args, root)

    return run


def test_a_ref_carrying_release_notes_the_base_lacks_is_cutting_that_version() -> None:
    """PL-66FP: the notes file is the one artifact a release cut cannot happen without."""
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner({"origin/claude/a": ["docs/releases/v0.3.9.md"]}),
    )

    assert report.branches == (
        BranchCut(ref="origin/claude/a", versions=("0.3.9",), cut=date(2026, 9, 4), mine=False),
    )


def test_a_ref_cuts_only_the_versions_its_notes_are_named_for_oldest_first() -> None:
    """`PL-M6GY`: any added leaf read as a version, and versions ordered by name."""
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner(
            {
                "origin/claude/a": [
                    "docs/releases/README.md",
                    "docs/releases/v0.5.10.md",
                    "docs/releases/v0.5.9.md",
                ],
                "origin/claude/b": ["docs/releases/README.md"],
            }
        ),
    )

    assert [(branch.ref, branch.versions) for branch in report.branches] == [
        ("origin/claude/a", ("0.5.9", "0.5.10"))
    ]


def test_a_version_the_base_already_holds_is_not_in_flight() -> None:
    """The squash-merge case: the branch stays unlanded long after its release merged.

    Measured 2026-09-04 against this repository - the branch whose v0.3.9
    release had merged twenty minutes earlier was still listed by
    `_unlanded_refs`, so without this the guard fires on every release after
    the first and nobody reads it.
    """
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        on_base=frozenset({"v0.3.9.md"}),
        runner=_cut_runner({"origin/claude/a": ["docs/releases/v0.3.9.md"]}),
    )

    assert report.branches == ()


def test_this_checkouts_own_cut_is_marked_rather_than_reported_as_a_rival() -> None:
    """Telling a session to yield to itself is the one answer this must never give."""
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner({"claude/mine": ["docs/releases/v0.4.0.md"]}, head="claude/mine"),
    )

    assert [branch.mine for branch in report.branches] == [True]


def test_a_ref_touching_no_release_notes_is_not_cutting_anything() -> None:
    report = cuts_in_flight(
        ROOT, notes_dir="docs/releases", runner=_cut_runner({"origin/claude/a": []})
    )

    assert report.branches == ()


def test_every_version_a_ref_carries_is_named() -> None:
    """A branch that cut twice is two collisions, not one."""
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner(
            {"origin/claude/a": ["docs/releases/v0.3.9.md", "docs/releases/v0.4.0.md"]}
        ),
    )

    assert report.branches[0].versions == ("0.3.9", "0.4.0")


def test_a_merged_ref_is_not_read_at_all() -> None:
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner(
            {"origin/claude/a": ["docs/releases/v0.3.9.md"]}, merged=("origin/claude/a",)
        ),
    )

    assert report.branches == ()


def test_an_unreadable_ref_is_named_rather_than_reported_clean() -> None:
    """A gap in the evidence is not a clean bill of health."""

    def run(args: list[str], root: Path) -> str:
        if args[0] == "merge-base" and args[-1] != "HEAD":
            return ""
        return _cut_runner({"origin/claude/a": ["docs/releases/v0.3.9.md"]})(args, root)

    report = cuts_in_flight(ROOT, notes_dir="docs/releases", runner=run)

    assert report.unreadable == ("origin/claude/a",)
    assert report.branches == ()


def test_a_cut_whose_date_cannot_be_read_is_reported_without_one() -> None:
    """The date separates a live session from an abandoned branch; its absence is not fatal."""
    report = cuts_in_flight(
        ROOT,
        notes_dir="docs/releases",
        runner=_cut_runner({"origin/claude/a": ["docs/releases/v0.3.9.md"]}, when=""),
    )

    assert report.branches[0].cut is None


# --- a closed item's recorded `verify:` --------------------------------------
#
# The other half of a closure: not "has it landed" but "does it still record
# the command that proved it". Git is injected here like everywhere else, so
# these assert the narrowing and the id resolution rather than the plumbing.

RECORDED = "---\nid: {id}\ntitle: T\nstatus: done\nverify: {verify}\n---\n"


def _record_runner(
    on_base: dict[str, str],
    committed: tuple[str | tuple[str, str], ...] = (),
    uncommitted: tuple[str | tuple[str, str], ...] = (),
    base_paths: tuple[str, ...] = (),
):
    """A git whose base holds `on_base`, keyed by the path the base stores it under.

    `committed` and `uncommitted` are the paths the two diffs report, so a case
    can put an edit in either place, a rename listed as `_name_only` says git
    lists it. `base_paths` is what `ls-tree` lists, which defaults to the keys
    of `on_base` and is given explicitly only where a test needs the base to
    hold a path the tree does not.
    """
    listing = base_paths or tuple(on_base)

    def run(args: list[str], root: Path) -> str:
        if args[0] == "rev-parse":
            return "aaa111\n"
        if args[0] == "diff":
            paths = committed if any(arg.endswith("...HEAD") for arg in args) else uncommitted
            return _name_only(paths, args)
        if args[0] == "ls-tree":
            return _tree_lines({path: path for path in listing})
        if args[0] == "show":
            _, _, path = args[-1].partition(":")
            return on_base.get(path, "")
        return _default_run(args, root)

    return run


def test_only_the_closed_items_this_checkout_changed_are_read() -> None:
    # Every closed item is offered - two hundred of them here - and a `git
    # show` each on every `make check` is what the diff exists to avoid.
    reads: list[list[str]] = []
    inner = _record_runner(
        {"docs/items/PL-K7QX-a.md": RECORDED.format(id="PL-K7QX", verify="pytest a")},
        committed=("docs/items/PL-K7QX-a.md",),
    )

    def run(args: list[str], root: Path) -> str:
        reads.append(args)
        return inner(args, root)

    report = records_on_base(
        ROOT, {"PL-K7QX": "PL-K7QX-a.md", "PL-B2B2": "PL-B2B2-b.md"}, runner=run
    )

    assert report.commands == {"PL-K7QX": "pytest a"}
    assert [a for a in reads if a[0] == "show"] == [["show", "origin/main:docs/items/PL-K7QX-a.md"]]


def test_an_uncommitted_edit_is_read_as_well_as_a_committed_one() -> None:
    # `make check` runs before the commit as often as after it, and the moment
    # before is when restoring the recorded command is free.
    run = _record_runner(
        {"docs/items/PL-K7QX-a.md": RECORDED.format(id="PL-K7QX", verify="pytest a")},
        uncommitted=("docs/items/PL-K7QX-a.md",),
    )

    assert records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run).commands == {
        "PL-K7QX": "pytest a"
    }


def test_nothing_changed_here_reads_no_trees_at_all() -> None:
    # The ordinary branch touches no closed item, and pays a diff for the
    # answer rather than a listing and a read.
    reads: list[list[str]] = []
    inner = _record_runner({"docs/items/PL-K7QX-a.md": RECORDED.format(id="PL-K7QX", verify="x")})

    def run(args: list[str], root: Path) -> str:
        reads.append(args)
        return inner(args, root)

    report = records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run)

    assert report.records == ()
    assert report.base == "origin/main"
    assert not [a for a in reads if a[0] in {"ls-tree", "show"}]


def test_a_retitled_item_is_found_by_id_rather_than_by_path() -> None:
    # Retitling renames the file, so the working tree's path need not exist on
    # the base. By path that reads as an item the base does not hold, which
    # would let a rewrite through on exactly the branch that renamed it.
    run = _record_runner(
        {"docs/items/PL-K7QX-old-title.md": RECORDED.format(id="PL-K7QX", verify="pytest a")},
        committed=(("docs/items/PL-K7QX-old-title.md", "docs/items/PL-K7QX-new-title.md"),),
    )

    assert records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-new-title.md"}, runner=run).commands == {
        "PL-K7QX": "pytest a"
    }


def test_an_item_the_base_has_never_held_is_not_reported() -> None:
    # An item captured and closed on this branch has no recorded command to
    # contradict, which is what lets a closure travel with its own work.
    run = _record_runner({}, committed=("docs/items/PL-K7QX-a.md",), base_paths=())

    assert records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run).records == ()


def test_an_item_still_open_on_the_base_is_not_reported() -> None:
    # A closure in flight is not yet a record, so its command is still the
    # session's to write.
    run = _record_runner(
        {"docs/items/PL-K7QX-a.md": OPEN_ITEM.format(id="PL-K7QX")},
        committed=("docs/items/PL-K7QX-a.md",),
    )

    assert records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=run).records == ()


def test_a_checkout_with_no_default_branch_declines_rather_than_passing() -> None:
    # An empty result meaning "could not look" must never render as "looked,
    # found nothing" - the standing rule for every reader in this module.
    report = records_on_base(ROOT, {"PL-K7QX": "PL-K7QX-a.md"}, runner=lambda args, root: "")

    assert not report.known
    assert "no default branch" in report.declined


# --- the branch whose pull request already merged ----------------------------
#
# `PL-8M8H`. `disposition` picked between four states from the commit counts,
# and a squash merge leaves the branch containing none of the commits that
# landed its content - so a merged branch that gains one commit reads `ahead=1,
# behind=N`, which is `MERGE`. That is what the session holding `#284`'s
# follow-up commit was told, and merging the base in and pushing is what it did;
# nothing merges a merged pull request again, so the commit landed nowhere.


def _landed_runner(
    *,
    branch: str = "claude/pl-k7qx-live",
    behind: int = 2,
    ahead: int = 1,
    adds: tuple[tuple[str, str], ...] = (),
    on_base: frozenset[str] = frozenset(),
    commits: tuple[tuple[str, tuple[str, ...]], ...] = (),
    divergence: str = "",
):
    """A git holding a branch position *and* the content behind it.

    `_branch_runner` answers the counts and nothing else, which is all the four
    original states needed. This one also answers the two reads the landing
    verdict makes: the blobs the base wrote since the fork (`adds` and
    `on_base` together decide the split), and the commit walk (`commits`, as
    subject and paths, newest first).

    `adds` is `(blob oid, path)` for each path the branch introduces since its
    fork point; `on_base` names the oids the base wrote since then, which is
    the whole of what separates a merged branch from one still carrying work.
    """

    def run(args: list[str], root: Path) -> str:
        if args[:3] == ["rev-parse", "--abbrev-ref", "HEAD"]:
            return f"{branch}\n"
        if args[0] == "rev-parse":
            return f"{args[-1]}\n" if args[-1] == BASE else ""
        if args[0] == "merge-base":
            return "0123456789abcdef\n"
        if args[:3] == ["rev-list", "--left-right", "--count"]:
            return f"{behind}\t{ahead}\n"
        if args[:2] == ["rev-list", "--objects"]:
            return "\n".join(f"{oid} {path}" for oid, path in adds if oid in on_base)
        if args[0] == "diff" and "--raw" in args:
            return _raw(adds, args)
        if args[:2] == ["log", "--topo-order"]:
            return divergence
        if args[0] == "log" and "--raw" in args:
            return _raw(((oid, path) for oid, path in adds if oid in on_base), args)
        if "--name-only" in args:
            return _log_names(
                (
                    (f"c{position}", subject, paths)
                    for position, (subject, paths) in enumerate(commits)
                ),
                args,
            )
        if args[0] == "log":
            return ""
        return _default_run(args, root)

    return run


#: One squash-merged commit: the base's history holds the blob it introduced.
MERGED_WHOLE = {
    "adds": (("a1", "src/landed.py"),),
    "on_base": frozenset({"a1"}),
    "commits": (("PL-K7QX the work the pull request took", ("src/landed.py",)),),
}


def test_a_branch_whose_work_the_base_already_holds_is_told_to_restart() -> None:
    """The defect, in its smallest form: `MERGE` where the truth is `LANDED`.

    The counts say `behind=2, ahead=1`, which is `MERGE` under the old rule and
    was for every squash-merged branch, because `RESTART` fires at `ahead == 0`
    and a squash leaves the branch containing all of its own commits.
    """
    state = branch_state(ROOT, runner=_landed_runner(**MERGED_WHOLE))

    assert (state.behind, state.ahead) == (2, 1)
    assert state.landed_whole is True
    assert state.disposition == "landed"


def test_a_branch_carrying_work_the_base_has_never_held_still_merges() -> None:
    """The ordinary case, which must not move: work of its own, on a base that moved."""
    state = branch_state(
        ROOT,
        runner=_landed_runner(
            adds=(("b1", "src/live.py"),),
            on_base=frozenset(),
            commits=(("PL-K7QX the work this session is doing", ("src/live.py",)),),
        ),
    )

    assert state.landed_whole is False
    assert state.disposition == "merge"


def test_a_landed_commit_that_only_wrote_to_the_queue_is_not_merge_evidence() -> None:
    """Two sessions running `bin/docket record` write identical lines (`PL-JBRC`).

    Convergence is not a merge, and the recovery a `landed` verdict leads to
    deletes the ref - so the queue-only narrowing `orphaned` already carries is
    inherited rather than re-derived, which is what the project owner's
    part-two decision requires.
    """
    state = branch_state(
        ROOT,
        runner=_landed_runner(
            adds=(("a1", "docs/items/PL-K7QX-recorded.md"),),
            on_base=frozenset({"a1"}),
            commits=(
                (
                    "PL-K7QX record the merged pull request number",
                    ("docs/items/PL-K7QX-recorded.md",),
                ),
            ),
        ),
    )

    assert state.landed_whole is False
    assert state.disposition == "merge"


def test_a_rewritten_history_outranks_the_landed_verdict() -> None:
    """A rewrite changes every hash and no byte, so content cannot tell it from a merge.

    `PL-Y31G` is one of the two false-positive shapes the part-two decision
    names. Ordering `LANDED` below `REWRITTEN` excludes it at no cost, and the
    recovery matters: the rewritten block keeps commits held nowhere else,
    where a restart discards them.
    """
    state = branch_state(
        ROOT, runner=_landed_runner(behind=3, ahead=3, divergence=REWRITE, **MERGED_WHOLE)
    )

    assert state.disposition == "rewritten"


def test_the_landing_verdict_is_not_asked_where_it_could_not_change_the_advice() -> None:
    """Three git calls the session-start hook would pay on every session for nothing.

    `CURRENT`, `PULL`, `RESTART` and `REWRITTEN` are unaffected by the content,
    so only the arm that would otherwise say `MERGE` asks.
    """
    asked: list[list[str]] = []
    inner = _landed_runner(behind=4, ahead=0, **MERGED_WHOLE)

    def run(args: list[str], root: Path) -> str:
        asked.append(args)
        return inner(args, root)

    state = branch_state(ROOT, runner=run)

    assert state.disposition == "restart"
    assert state.landed_whole is False
    assert not any(args[:2] == ["rev-list", "--objects"] for args in asked)
    assert not any("--raw" in args for args in asked)


def test_the_landed_branch_line_refuses_the_merge_it_replaces() -> None:
    """`MERGE` is the `else` fallthrough, so a state with no arm renders as its advice.

    That is the one way this change could fail silently: the right verdict
    printing the wrong instruction, with no error anywhere.
    """
    from docket.render import format_branch_state

    printed = format_branch_state(
        BranchState(branch="claude/pl-k7qx-live", base=BASE, behind=2, ahead=1, landed_whole=True)
    )

    assert f"git merge {BASE}" not in printed
    assert "its pull request merged" in printed
    assert f"git checkout -B claude/pl-k7qx-live {BASE}" in printed
    assert f"git diff {BASE}...HEAD" in printed


# --- the release cut's own window -------------------------------------------


def _cut_window_runner(
    *,
    added: tuple[str, ...] = (),
    landed: tuple[str, ...] = (),
    fork: str = "abc123",
    written: str = "c0ffee",
):
    """A git whose `HEAD` adds the `added` notes at `written`, and whose base gained `landed`."""

    def run(args: list[str], root: Path) -> str:
        if args[:2] == ["rev-parse", "--verify"]:
            return f"{BASE}\n" if args[-1] == BASE else ""
        if args[0] == "rev-parse":
            return f"{BASE}\n" if args[-1] == BASE else ""
        if args[0] == "diff" and "--name-only" in args:
            return _name_only(added, args)
        if args[0] == "merge-base":
            return f"{fork}\n" if fork else ""
        if args[0] == "log" and "--diff-filter=A" in args:
            return f"{written}\n" if written else ""
        if args[0] == "log":
            assert f"{written}..{BASE}" in args, "measured from the commit adding the notes"
            return "\n".join(f"{identifier} Something that landed" for identifier in landed)
        return _default_run(args, root)

    return run


def test_a_checkout_carrying_a_cut_names_the_version_and_what_landed_since() -> None:
    """The seam `PL-028F` describes: notes written at the cut, tag on the merge."""
    window = cut_window(
        ROOT,
        runner=_cut_window_runner(
            added=("docs/releases/v0.3.8.md",), landed=("PL-D9WD", "PL-66FP")
        ),
    )

    assert window.version == "0.3.8"
    assert window.landed == ("PL-D9WD", "PL-66FP")
    assert window.declined == ""


def test_a_capture_landing_during_the_cut_is_not_named_after_the_absorb_route() -> None:
    """A capture landing during the cut leads a subject and closes nothing (`PL-WKLJ`).

    A re-cut stamps only finished work, so an open id stayed named after the
    absorb route. Its status is read from the base's copy, and an id the base
    holds no copy of is kept and named as unread rather than dropped.
    """
    copies = {
        "PL-D9WD": "---\nid: PL-D9WD\ntitle: T\nstatus: done\n---\n",
        "PL-C4PT": "---\nid: PL-C4PT\ntitle: T\nstatus: untriaged\n---\n",
    }
    inner = _cut_window_runner(
        added=("docs/releases/v0.3.8.md",), landed=("PL-D9WD", "PL-C4PT", "PL-GH0S")
    )

    def run(args: list[str], root: Path) -> str:
        if args[0] == "ls-tree":
            return "".join(
                f"100644 blob {'0' * 40}\tdocs/items/{identifier}-t.md\0" for identifier in copies
            )
        if args[0] == "show":
            name = args[1].split(":", 1)[1].rsplit("/", 1)[-1]
            return copies.get(name.split("-t.md")[0], "")
        return inner(args, root)

    window = cut_window(ROOT, runner=run)

    assert (window.landed, window.unread) == (("PL-D9WD", "PL-GH0S"), ("PL-GH0S",))


def test_a_checkout_cutting_nothing_carries_no_window() -> None:
    """One session in a release cuts; every other one pays a single `git diff`."""
    window = cut_window(ROOT, runner=_cut_window_runner(landed=("PL-D9WD",)))

    assert (window.version, window.landed, window.declined) == ("", (), "")


def test_a_cut_whose_fork_point_is_unreadable_declines_rather_than_reading_as_empty() -> None:
    """Empty would mean "nothing landed in the window", which is the wrong answer."""
    window = cut_window(
        ROOT, runner=_cut_window_runner(added=("docs/releases/v0.3.8.md",), fork="")
    )

    assert window.version == "0.3.8"
    assert window.landed == ()
    assert "no readable history" in window.declined


def test_a_cut_whose_notes_no_commit_reads_as_adding_declines() -> None:
    """`PL-C0C0`: the window is measured from that commit, so without one it is not measured."""
    window = cut_window(
        ROOT, runner=_cut_window_runner(added=("docs/releases/v0.3.8.md",), written="")
    )

    assert window.version == "0.3.8"
    assert window.landed == ()
    assert "docs/releases/v0.3.8.md" in window.declined


def test_a_cut_window_takes_the_newest_version_by_number_rather_than_by_name() -> None:
    """`PL-M6GY`: taken as the last of the names sorted, `0.5.9` outranked `0.5.10`."""
    window = cut_window(
        ROOT,
        runner=_cut_window_runner(added=("docs/releases/v0.5.9.md", "docs/releases/v0.5.10.md")),
    )

    assert window.version == "0.5.10"


def test_a_readme_added_beside_the_notes_is_not_a_cut() -> None:
    """`PL-M6GY`: its stem read as a version called `README`."""
    alone = cut_window(ROOT, runner=_cut_window_runner(added=("docs/releases/README.md",)))
    beside = cut_window(
        ROOT,
        runner=_cut_window_runner(added=("docs/releases/README.md", "docs/releases/v0.3.8.md")),
    )

    assert (alone.version, alone.landed, alone.declined) == ("", (), "")
    assert beside.version == "0.3.8"


# `filed_with_work`: the shape `PL-3CBS`'s landed-work advisory cannot reach -
# an item captured and worked in one commit, which never passes through `ready`
# and so never acquires the `verify:` command that advisory is keyed on.


def _filing_runner(shallow: str, log: str, changed: dict[str, list[str]] | None = None):
    """Git for a store whose item files were added by the commits `log` describes."""

    def run(args: list[str], root: Path) -> str:
        if args[:2] == ["rev-parse", "--is-shallow-repository"]:
            return shallow + "\n" if shallow else ""
        if args[0] == "rev-parse":
            return "origin/main\n"
        if args[0] == "log":
            return log
        if args[0] == "show":
            return _name_only(tuple((changed or {}).get(args[-1], [])), args)
        return _default_run(args, root)

    return run


# #635's shape: one commit files six items and lands 385 lines of `vcs.py`.
# `PL-QQQQ` is the item the same commit filed and did not name - the ordinary
# capture in passing, and the case the subject clause exists to suppress. The
# `-z` form `item_additions` asks for: the format line ended with NUL, then one
# `\n`, and each status and each path ended with NUL.
FILED_LOG = "".join(
    (
        "\x1eff4be610\x01PL-XD3C, PL-MMVF, PL-0J9K: make digest's git calls",
        " measurable (#635)\0\n",
        "A\0docs/items/PL-0J9K-git-cat-file-batch.md\0",
        "A\0docs/items/PL-MMVF-memoize-the-runner.md\0",
        "A\0docs/items/PL-QQQQ-something-else-entirely.md\0",
    )
)

FILED_CHANGED = {
    "ff4be610": [
        "docs/items/PL-0J9K-git-cat-file-batch.md",
        "docs/items/PL-MMVF-memoize-the-runner.md",
        "subprojects/docket/src/docket/vcs.py",
        "subprojects/docket/tests/test_vcs.py",
    ]
}


def test_an_item_filed_by_a_commit_that_also_changed_code_is_reported() -> None:
    report = filed_with_work(
        frozenset({"PL-0J9K"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner("false", FILED_LOG, FILED_CHANGED),
    )

    assert report.known
    filing = report.filings["PL-0J9K"]
    assert filing.commit == "ff4be610"
    assert filing.pull_request == 635
    assert filing.paths == (
        "subprojects/docket/src/docket/vcs.py",
        "subprojects/docket/tests/test_vcs.py",
    )


def test_an_item_the_filing_subject_does_not_name_is_not_reported() -> None:
    """The clause that does the work: without it this matched 248 of 319 open items.

    `PL-QQQQ` was filed by the same commit and is not named by it - the ordinary
    case of a finding captured while doing unrelated work, which `CLAUDE.md`
    asks for and which is 78% of this store (`PL-SWP3`).
    """
    report = filed_with_work(
        frozenset({"PL-QQQQ"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner("false", FILED_LOG, FILED_CHANGED),
    )

    assert report.known
    assert report.filings == {}


def test_a_pure_capture_commit_is_not_reported() -> None:
    """A commit whose whole diff is the queue worked nothing, however it is titled."""
    report = filed_with_work(
        frozenset({"PL-0J9K"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner(
            "false", FILED_LOG, {"ff4be610": ["docs/items/PL-0J9K-git-cat-file-batch.md"]}
        ),
    )

    assert report.known
    assert report.filings == {}


# A store where `PL-RSTR` was filed by `PL-SWP1`'s work, then deleted and
# restored by a commit led by `PL-HSKP`. Newest first, as `git log` lists them.
REFILED_LOG = "".join(
    (
        "\x1eaaa2\x01PL-HSKP: restore an item a merge resolution deleted\0\n",
        "A\0docs/items/PL-RSTR-restored.md\0",
        "\x1eaaa1\x01PL-SWP1: inventory the readers of one fact\0\n",
        "A\0docs/items/PL-RSTR-restored.md\0",
        "A\0docs/items/PL-0TW0-second-finding.md\0",
        "\x1eaaa0\x01PL-CPT1, PL-CPT2: capture two ideas\0\n",
        "A\0docs/items/PL-CPT1-one.md\0",
        "A\0docs/items/PL-CPT2-two.md\0",
    )
)


def test_filing_parents_credits_the_commit_that_first_added_an_item() -> None:
    """A restore adds the file again, and did not produce the item (`PL-CJGH`).

    `tools/generator_check.py` kept the newest addition, so 13 items re-added
    on `main` by 2026-11-03 credited their spawn to the commit that restored
    them.
    """
    filed = filing_parents(ROOT, "HEAD", "docs/items", runner=_filing_runner("false", REFILED_LOG))

    assert not filed.declined
    assert filed.parents["PL-RSTR"] == {"PL-SWP1"}
    assert filed.parents["PL-0TW0"] == {"PL-SWP1"}


def test_filing_parents_gives_a_plain_capture_no_parent() -> None:
    """A capture leads with the ids it creates, so two captured together are not each other's."""
    filed = filing_parents(ROOT, "HEAD", "docs/items", runner=_filing_runner("false", REFILED_LOG))

    assert filed.parents["PL-CPT1"] == frozenset()
    assert filed.parents["PL-CPT2"] == frozenset()


def test_filing_parents_declines_in_a_shallow_clone() -> None:
    """The boundary commit adds every older file, so it would read as filing them all."""
    filed = filing_parents(ROOT, "HEAD", "docs/items", runner=_filing_runner("true", REFILED_LOG))

    assert filed.parents == {}
    assert "shallow clone" in filed.declined


def test_a_shallow_clone_declines_rather_than_reporting_nothing_filed() -> None:
    """Its missing commits are the oldest, so an old item would read as filed by nobody."""
    report = filed_with_work(
        frozenset({"PL-0J9K"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner("true", FILED_LOG, FILED_CHANGED),
    )

    assert not report.known
    assert "shallow" in report.declined
    assert report.filings == {}


def test_a_checkout_with_no_readable_history_declines() -> None:
    report = filed_with_work(
        frozenset({"PL-0J9K"}), ROOT, prefix="docs/items", runner=_filing_runner("false", "")
    )

    assert not report.known
    assert "no default branch" in report.declined


def test_no_untriaged_items_asks_git_nothing() -> None:
    asked: list[list[str]] = []

    def run(args: list[str], root: Path) -> str:
        asked.append(args)
        return _default_run(args, root)

    assert filed_with_work(frozenset(), ROOT, prefix="docs/items", runner=run).known
    assert asked == []


def test_the_digest_sends_an_unlanded_claim_to_stranded_rather_than_refusing_it() -> None:
    """The two lines that used to contradict each other about one branch (`PL-3CTW`)."""
    flight = FlightReport(
        branches=(
            Branch(name="origin/claude/held", item_id="PL-K7QX", on_base=True),
            Branch(name="origin/claude/filed", item_id="PL-3CTW", on_base=False),
        ),
        base="origin/main",
    )

    lines = _digest(flight=flight).splitlines()

    carried = [line for line in lines if "In flight on a branch" in line]
    assert len(carried) == 1
    assert "PL-K7QX" in carried[0]
    assert "PL-3CTW" not in carried[0]

    named = [line for line in lines if "PL-3CTW" in line]
    assert named
    assert all("In flight on a branch" not in line for line in named)
    assert any("bin/docket stranded" in line for line in named)
    assert not any("do not start" in line for line in lines)


def test_flight_marks_a_claim_whose_item_the_base_does_not_hold() -> None:
    """`bin/docket flight` is the command the digest sends a reader to (`PL-3CTW`)."""
    from docket.render import format_flight

    report = FlightReport(
        branches=(
            Branch(name="origin/claude/filed", item_id="PL-3CTW", on_base=False),
            Branch(name="origin/claude/held", item_id="PL-K7QX", on_base=True),
        ),
        base="origin/main",
    )

    lines = format_flight(report, datetime(2026, 9, 19, tzinfo=UTC)).splitlines()

    assert "filed there" in next(line for line in lines if "PL-3CTW" in line)
    assert "filed there" not in next(line for line in lines if "PL-K7QX" in line)
    assert any("bin/docket stranded" in line for line in lines)


def _carrying(*branches: Branch, unreadable: tuple[str, ...] = ()) -> FlightReport:
    return FlightReport(branches=branches, unreadable=unreadable, base=BASE)


def test_a_settled_branch_is_named_apart_from_the_live_ones() -> None:
    """The row leaves the list the age is meant to separate, and says why."""
    from docket.render import format_flight

    report = _carrying(
        Branch("origin/claude/finished", "PL-NB35", datetime(2026, 9, 13, tzinfo=UTC)),
        Branch("origin/claude/working", "PL-VV16", datetime(2026, 9, 21, tzinfo=UTC)),
    )
    settled = SettledReport(
        branches=(
            SettledBranch(
                "origin/claude/finished", ("PL-NB35",), datetime(2026, 9, 13, tzinfo=UTC)
            ),
        )
    )
    printed = format_flight(report, datetime(2026, 9, 21, tzinfo=UTC), settled)
    live, _, finished = printed.partition("On 1 branch every item it carries is already closed")
    assert "origin/claude/working" in live
    assert "origin/claude/finished" not in live
    assert "origin/claude/finished" in finished
    assert "no pull request is open for it" in finished
    assert "Nothing here is being worked" in finished
    # The one reading it must never invite, however the rest is worded.
    assert "safe to merge" not in printed
    assert "ready to merge" not in printed


def test_an_unasked_reading_says_a_pull_request_may_be_open() -> None:
    from docket.render import format_flight

    printed = format_flight(
        _carrying(Branch("origin/claude/finished", "PL-NB35", datetime(2026, 9, 13, tzinfo=UTC))),
        datetime(2026, 9, 21, tzinfo=UTC),
        SettledReport(
            branches=(
                SettledBranch(
                    "origin/claude/finished", ("PL-NB35",), datetime(2026, 9, 13, tzinfo=UTC)
                ),
            ),
            asked=False,
        ),
    )
    assert "no pull request is open" not in printed
    assert "could not be read here" in printed
    assert "Nothing here is being worked" in printed


def test_a_report_whose_every_branch_has_finished_says_so_rather_than_nothing() -> None:
    """`No branch claims an item` would be false: one does, and it is finished."""
    from docket.render import format_flight

    printed = format_flight(
        _carrying(Branch("origin/claude/finished", "PL-NB35", datetime(2026, 9, 13, tzinfo=UTC))),
        datetime(2026, 9, 21, tzinfo=UTC),
        SettledReport(
            branches=(
                SettledBranch(
                    "origin/claude/finished", ("PL-NB35",), datetime(2026, 9, 13, tzinfo=UTC)
                ),
            )
        ),
    )
    assert "No branch claims an item" not in printed
    assert "No branch is carrying an item anybody is still working." in printed


#: The instant `PL-3QM9` was observed at, which every age below is read from.
READ_AT = datetime(2026, 9, 21, 0, 29, tzinfo=UTC)


def _row_aged(last_commit: datetime | None, reviews: OpenPullRequests | None = None) -> str:
    """The one row `flight` prints for a branch whose last commit is `last_commit`."""
    from docket.render import format_flight

    report = _carrying(Branch("origin/claude/working", "PL-VV16", last_commit))
    return format_flight(report, READ_AT, None, reviews).splitlines()[2]


@pytest.mark.parametrize(
    ("elapsed", "said"),
    [
        (timedelta(seconds=30), "last commit under a minute ago"),
        # Two clocks disagree by seconds, and a session's own commit read back a
        # moment later is not a clock fault.
        (timedelta(seconds=-30), "last commit under a minute ago"),
        (timedelta(minutes=1), "last commit 1 minute ago"),
        (timedelta(minutes=59, seconds=59), "last commit 59 minutes ago"),
        (timedelta(hours=1), "last commit 1 hour ago"),
        (timedelta(hours=23, minutes=59), "last commit 23 hours ago"),
        (timedelta(hours=24), "last commit 1 day ago"),
        (timedelta(days=3, hours=23), "last commit 3 days ago"),
    ],
)
def test_an_age_is_elapsed_time_in_the_unit_its_size_calls_for(
    elapsed: timedelta, said: str
) -> None:
    """Rounded down at every boundary, which reads a branch younger rather than older."""
    assert _row_aged(READ_AT - elapsed).endswith(said)


def test_a_commit_across_midnight_is_aged_by_the_clock_not_the_calendar() -> None:
    """`PL-3QM9`: 54 minutes before the read, and the day before it."""
    row = _row_aged(datetime(2026, 9, 20, 23, 34, 46, tzinfo=UTC))
    assert row.endswith("last commit 54 minutes ago")


def test_an_age_is_measured_across_offsets_as_one_instant() -> None:
    """Two sessions can be in two zones; the subtraction must not care."""
    minus_five = timezone(timedelta(hours=-5))
    row = _row_aged(datetime(2026, 9, 20, 19, 19, tzinfo=minus_five))
    assert row.endswith("last commit 10 minutes ago")


def test_a_commit_dated_after_now_says_a_clock_is_wrong_rather_than_giving_an_age() -> None:
    row = _row_aged(READ_AT + timedelta(minutes=5))
    assert row.endswith("last commit dated later than now - one of the two clocks is wrong")


def test_a_row_says_which_pull_request_is_open_on_its_branch() -> None:
    minutes_old = READ_AT - timedelta(minutes=7)
    asked = OpenPullRequests(numbers={"origin/claude/working": 757}, asked=True)
    unnumbered = OpenPullRequests(numbers={"origin/claude/working": None}, asked=True)
    none_open = OpenPullRequests(asked=True)

    assert _row_aged(minutes_old, asked).endswith(
        "last commit 7 minutes ago  pull request #757 open"
    )
    assert _row_aged(minutes_old, unnumbered).endswith("pull request open")
    assert _row_aged(minutes_old, none_open).endswith("no pull request open")
    # Not asked is not "none open": the row carries no clause at all.
    assert _row_aged(minutes_old, OpenPullRequests()).endswith("last commit 7 minutes ago")


def test_the_digest_says_how_long_each_branch_has_sat_rather_than_forbidding_it() -> None:
    """`PL-7TVT`: "do not start these again" presumed a session behind every branch."""
    from docket.render import format_digest

    flight = FlightReport(
        branches=(
            Branch("origin/claude/old", "PL-3CTW", READ_AT - timedelta(days=3, hours=2)),
            Branch("origin/claude/new", "PL-K7QX", READ_AT - timedelta(minutes=7)),
        ),
        base=BASE,
    )

    lines = format_digest(_store(), flight, now=READ_AT).splitlines()

    line = next(line for line in lines if "In flight on a branch" in line)
    assert "by time since its last commit: PL-3CTW 3 days, PL-K7QX 7 minutes." in line
    assert "not proof anybody is on it" in line
    assert "`bin/docket flight` adds each one's pull request" in line
    assert not any("do not start" in line for line in lines)


def _remotes_only(*remotes: str) -> Runner:
    """A git that knows these remotes and nothing else, which is all the match reads."""

    def run(args: list[str], root: Path) -> str:
        return "\n".join(remotes) if args[:1] == ["remote"] else _default_run(args, root)

    return run


def test_a_tracking_ref_is_matched_to_the_branch_its_pull_request_names() -> None:
    report = _carrying(
        Branch("origin/claude/reviewing", "PL-NB35"), Branch("origin/claude/typing", "PL-VV16")
    )

    found = open_pull_requests(
        ROOT, report, opened=lambda: {"claude/reviewing": 757}, runner=_remotes_only("origin")
    )

    assert found.asked
    assert found.known
    assert dict(found.numbers) == {"origin/claude/reviewing": 757}


def test_a_forge_that_could_not_be_asked_is_not_read_as_none_open() -> None:
    report = _carrying(Branch("origin/claude/typing", "PL-VV16"))

    unasked = open_pull_requests(ROOT, report, runner=_remotes_only("origin"))
    refused = open_pull_requests(ROOT, report, opened=lambda: None, runner=_remotes_only("origin"))

    for reading in (unasked, refused):
        assert not reading.asked
        assert not reading.known


def test_the_forge_is_not_asked_when_no_branch_is_carrying_anything() -> None:
    def opened() -> dict[str, int | None]:
        raise AssertionError("asked the forge about nothing")

    assert not open_pull_requests(ROOT, _carrying(), opened=opened).asked


def test_unread_remotes_decline_rather_than_reading_every_branch_as_none_open() -> None:
    report = _carrying(Branch("origin/claude/reviewing", "PL-NB35"))

    def silent(args: list[str], root: Path) -> str:
        return SILENT

    found = open_pull_requests(ROOT, report, opened=lambda: {"claude/reviewing": 1}, runner=silent)

    assert not found.asked
    assert found.declined


def _failing(*entries: FailingPullRequest) -> FailingPullRequests:
    return FailingPullRequests(failing=entries, asked=True)


STUCK = FailingPullRequest("claude/stuck", 1845, "'checks'", ("origin/claude/stuck",))


def test_flight_names_an_armed_pull_request_whose_required_check_failed() -> None:
    """`PL-0T8L`: `#1845` sat red for about 24 hours while its row read "open"."""
    from docket.render import FAILING_MEANS, format_flight

    report = _carrying(Branch("origin/claude/stuck", "PL-0T8L", READ_AT - timedelta(hours=24)))
    reviews = OpenPullRequests(numbers={"origin/claude/stuck": 1845}, asked=True)

    printed = format_flight(report, READ_AT, None, reviews, failures=_failing(STUCK))

    assert printed.splitlines()[2].endswith(
        "last commit 1 day ago  pull request #1845 armed, required check not passed: 'checks'"
    )
    assert "#1845 open" not in printed
    assert FAILING_MEANS in printed
    # Checks that did not fail leave the row as it was, and add nothing.
    passing = format_flight(
        report, READ_AT, None, reviews, failures=FailingPullRequests(asked=True)
    )
    assert passing.splitlines()[2].endswith("pull request #1845 open")
    assert FAILING_MEANS not in passing


def test_an_armed_pull_request_failing_on_a_branch_no_row_names_is_listed_apart() -> None:
    """A stuck pull request whose branch carries no item is still named, not dropped."""
    from docket.render import format_flight

    report = _carrying(Branch("origin/claude/working", "PL-VV16", READ_AT))
    failing = _failing(FailingPullRequest("claude/housekeeping", 1900, "'pr-title'"))

    printed = format_flight(report, READ_AT, failures=failing)

    assert "1 armed pull request on a branch that no row above names:" in printed
    assert (
        "  claude/housekeeping  pull request #1900 armed, required check not passed: 'pr-title'"
        in printed
    )


def test_an_armed_pull_request_whose_checks_could_not_be_read_is_not_called_passing() -> None:
    """Once a row can say "failed", a row saying "open" claims the checks passed."""
    from docket.render import FAILING_UNREAD, format_flight

    report = _carrying(Branch("origin/claude/working", "PL-VV16", READ_AT))

    assert FAILING_UNREAD in format_flight(report, READ_AT, failures=FailingPullRequests())
    # No command configured asks nothing, and claims nothing about checks.
    assert FAILING_UNREAD not in format_flight(report, READ_AT)


def test_an_armed_pull_request_is_matched_to_the_tracking_ref_of_its_branch() -> None:
    report = _carrying(
        Branch("origin/claude/stuck", "PL-0T8L"), Branch("origin/claude/fine", "PL-VV16")
    )
    answer = {"claude/stuck": (1845, "'checks'"), "claude/elsewhere": (1900, "")}

    found = failing_pull_requests(
        ROOT, report, failing=lambda: answer, runner=_remotes_only("origin")
    )

    assert found.asked
    assert dict(found.by_ref()) == {"origin/claude/stuck": STUCK}
    assert [entry.branch for entry in found.failing if not entry.refs] == ["claude/elsewhere"]


def test_an_armed_pull_request_lookup_that_could_not_look_is_not_read_as_none_failing() -> None:
    report = _carrying(Branch("origin/claude/stuck", "PL-0T8L"))

    def silent(args: list[str], root: Path) -> str:
        return SILENT

    refused = failing_pull_requests(
        ROOT, report, failing=lambda: None, runner=_remotes_only("origin")
    )
    unmatched = failing_pull_requests(
        ROOT, report, failing=lambda: {"claude/stuck": (1845, "")}, runner=silent
    )

    assert not refused.asked
    assert not unmatched.asked


def test_the_digest_names_an_armed_pull_request_whose_required_check_failed() -> None:
    """The digest asks the forge this one question, and speaks only when it must."""
    from docket.render import DIGEST_FAILING_UNREAD, format_digest

    stuck = Branch("origin/claude/stuck", "PL-K7QX", READ_AT - timedelta(hours=24))
    flight = FlightReport(branches=(stuck,), base=BASE)

    lines = format_digest(_store(), flight, now=READ_AT, failures=_failing(STUCK)).splitlines()
    quiet = format_digest(_store(), flight, now=READ_AT, failures=FailingPullRequests(asked=True))
    unread = format_digest(_store(), flight, now=READ_AT, failures=FailingPullRequests())

    assert (
        "  Pull request #1845 on claude/stuck, which carries PL-K7QX, is armed, but a required "
        "check has not passed: 'checks'. It will not merge until the check passes."
    ) in lines
    assert "required check" not in quiet
    assert DIGEST_FAILING_UNREAD in unread


# `change_landed`, the one test of whether the base already holds a change
# (`PL-GHHW`). Real repositories rather than `_runner`, because the whole
# question is what git's three-way merge makes of two histories, and a fake
# would only restate the answer the test exists to check. Every test builds
# the same shape: a branch ports a one-line fix, and the base takes the same
# fix through another pull request whose squash also carries more.
_LINES = "".join(f"{n}\n" for n in range(1, 31))


class _Repo:
    """A scratch repository on `main`, committing whole files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "T")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=self.root, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, message: str, **files: str) -> str:
        for name, text in files.items():
            (self.root / name.replace("_", ".")).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def read(self, name: str) -> str:
        return (self.root / name).read_text(encoding="utf-8")


def test_a_subject_holding_a_carriage_return_is_read_as_one_subject(tmp_path: Path) -> None:
    """A raw `\\r` in a subject is part of it, not a line end (`PL-0R4M`).

    Git keeps the `\\r` a message was given, and `subprocess.run(text=True)`
    turned it into `\\n` before `_landed_since` split the log, so the second
    half read as a subject of its own and `PL-B1C2`, which leads nothing, was
    reported as landed.
    """
    repo = _Repo(tmp_path / "repo")
    fork = repo.commit("base", a_txt="a\n")
    repo.commit("PL-K7QX one\rPL-B1C2 two", b_txt="b\n")

    assert _run_git(["log", "-1", "--format=%s"], repo.root) == "PL-K7QX one\rPL-B1C2 two\n"
    assert _landed_since(fork, "main", repo.root, _run_git) == ("PL-K7QX",)


def test_a_blob_holding_crlf_reads_as_read_text_reads_its_file(tmp_path: Path) -> None:
    """A blob keeps the translation git's records lost, whichever path serves it (`PL-0R4M`).

    Its `\\r` is the file's, and every reader pairs a blob with the file on
    disk or with a patch's lines, both read as `read_text` reads them.
    """
    repo = _Repo(tmp_path / "repo")
    (repo.root / "f").write_bytes(b"a\r\nb\rc\n")
    repo.git("add", "-A")
    repo.git("commit", "-qm", "crlf")
    on_disk = (repo.root / "f").read_text()

    assert on_disk == "a\nb\nc\n"
    assert _run_git(["show", "HEAD:f"], repo.root) == on_disk
    with GitRunner() as runner:
        assert runner._blob("HEAD:f", repo.root) == on_disk


def test_an_ambiguous_name_is_no_object_and_keeps_the_batch(tmp_path: Path) -> None:
    """`<name> ambiguous` reads as no file there, as `missing` does (`PL-S9JK`).

    `GitRunner._blob` read it as a header it could not parse and dropped the
    batch for the whole root, while `verify._blobs` read it as no file: one
    `cat-file --batch` line, two answers. Both read it through `batch_header` now.
    Real git, with two blobs found to share a four-digit prefix, because the
    line under test is the one git prints.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", f="f\n")
    seen: dict[str, bytes] = {}
    for number in range(5000):
        body = f"{number}\n".encode()
        prefix = hashlib.sha1(b"blob %d\0" % len(body) + body).hexdigest()[:4]
        if prefix in seen:
            break
        seen[prefix] = body
    else:
        pytest.fail("no two of 5,000 blobs share a four-digit prefix")
    for blob in (seen[prefix], body):
        subprocess.run(
            ["git", "hash-object", "-w", "--stdin"], cwd=repo.root, input=blob, check=True
        )

    with GitRunner() as runner:
        assert runner._blob(prefix, repo.root) == ""
        assert str(repo.root) not in runner._unbatchable
        assert runner._blob("HEAD:f", repo.root) == "f\n"
    assert batch_header(f"{prefix} ambiguous\n".encode()) is None
    assert batch_header(b"HEAD:a b.md missing\n") is None
    assert batch_header(b"1f2e blob 3\n") == ("1f2e", "blob", 3)
    with pytest.raises(ValueError):
        batch_header(b"fatal: something else\n")


# What the landing split is judged against: the blobs the base's commits wrote
# since the fork (`PL-RLTK`). Real repositories, because the question is which
# blobs git's own log says the base wrote, which a fake would only restate.


def test_a_restore_to_content_main_held_before_the_fork_is_not_landed(tmp_path: Path) -> None:
    """A branch putting a file back to an earlier version has not merged (`PL-RLTK`).

    `#1118`'s shape: the base wrote a file and then replaced it, and a branch
    forked after the replacement restored the first version. That blob is one
    the base's history holds, which is what `landed_whole` used to judge by,
    so `bin/docket branch` told a session holding an open pull request that it
    had merged and to restart. The base wrote nothing of the branch's since
    the fork, so nothing of it has landed.
    """
    repo = _Repo(tmp_path / "repo")
    first = "on: pull_request\n"
    repo.commit("the workflow as the base first wrote it", workflow_yml=first)
    repo.commit("the base replaces it", workflow_yml="on: pull_request_target\n")
    repo.git("switch", "-qc", "topic")
    repo.commit("PL-K7QX put the workflow back", workflow_yml=first)
    repo.git("switch", "-q", "main")
    repo.commit("the base moves on", other_txt="other\n")
    fork = repo.git("merge-base", "main", "topic")
    written = _written_since(fork, "main", repo.root, _run_git)

    assert _landing_split("topic", fork, written, repo.root, _run_git) == ((), ("workflow.yml",))
    assert landed_whole("main", repo.root, _run_git, ref="topic") is False


def test_a_restore_to_the_horizon_tree_does_not_read_as_landed(tmp_path: Path) -> None:
    """A truncated clone's boundary commit is not a root that wrote its whole tree (`PL-29RM`).

    `main` merged a side line forked from below the branch's fork, and the
    clone's horizon cuts that line. Git shows the cut commit with no parents,
    so `log --raw` lists its whole tree as added, the first version of the
    workflow among it. The branch restoring that version then read as landed,
    `#1118`'s shape again. A full clone shows the same commit adding one file.
    """
    origin = _Repo(tmp_path / "origin")
    first = "on: pull_request\n"
    root = origin.commit("the workflow as the base first wrote it", workflow_yml=first)
    origin.commit("the base replaces it", workflow_yml="on: pull_request_target\n")
    origin.git("switch", "-qc", "topic")
    origin.commit("PL-K7QX put the workflow back", workflow_yml=first)
    origin.git("switch", "-qc", "side", root)
    cut = origin.commit("side one", s1_txt="s1\n")
    origin.commit("side two", s2_txt="s2\n")
    origin.git("switch", "-q", "main")
    origin.git("merge", "-q", "--no-edit", "side")
    origin.commit("the tip", tip_txt="tip\n")
    work = tmp_path / "work"
    for args, cwd in (
        (["clone", "-q", "--depth=4", "--branch", "main", origin.root.as_uri(), str(work)], None),
        (["fetch", "-q", "origin", "topic:refs/remotes/origin/topic"], work),
    ):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)
    fork = _run_git(["merge-base", "origin/main", "origin/topic"], work).strip()

    written = _written_since(fork, "origin/main", work, _run_git)

    assert cut in (work / ".git" / "shallow").read_text(encoding="utf-8").split()
    assert _landing_split("origin/topic", fork, written, work, _run_git) == ((), ("workflow.yml",))
    # The cut commit's own write goes unread with its tree, the safe side.
    assert written < _written_since(fork, "main", origin.root, _run_git)


def test_a_squash_of_the_branch_is_landed_after_the_base_edits_it(tmp_path: Path) -> None:
    """The narrower evidence still convicts the merge `landed_whole` exists for.

    A squash writes the branch's content in a commit after the fork, and a
    later edit to the same file leaves that write in the walk, so the answer
    does not decay the way comparing against the base's tip would.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    repo.git("switch", "-qc", "topic")
    repo.commit("PL-K7QX the work", work_txt="work\n")
    repo.git("switch", "-q", "main")
    repo.git("merge", "-q", "--squash", "topic")
    repo.git("commit", "-qm", "PL-K7QX the work (#1)")
    repo.commit("a later edit to the same file", work_txt="work, revised\n")

    assert landed_whole("main", repo.root, _run_git, ref="topic") is True


def test_a_roadmap_only_commit_is_queue_work_to_both_readers(tmp_path: Path) -> None:
    """A commit writing only `ROADMAP.md` is no merge evidence (`PL-86H3`).

    A triage pass places an item on the gate in `ROADMAP.md` and writes nothing
    else. `claims.work_outside_queue` read that as queue work, while
    `landed_whole` read only the items directory as the queue and took the
    commit, squashed onto the base, as proof the branch had merged.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n", ROADMAP_md="# Roadmap\n")
    repo.git("switch", "-qc", "topic")
    repo.commit("PL-K7QX: put it on the gate", ROADMAP_md="# Roadmap\n\n- PL-K7QX\n")
    repo.git("switch", "-q", "main")
    repo.git("merge", "-q", "--squash", "topic")
    repo.git("commit", "-qm", "PL-K7QX: put it on the gate (#1)")

    assert work_outside_queue(repo.root, "main~1", "topic", Config()) is False
    assert landed_whole("main", repo.root, _run_git, ref="topic") is False


def test_landed_whole_reads_no_supersession(tmp_path: Path) -> None:
    """The verdict reads only the landed half, so the other half costs no git call (`PL-F5CF`).

    The branch has one commit the base took whole, one the base never took, and
    one note the base extended. The note's change from the base only removes
    lines, so `_superseded` would read both copies of it with `git show`. The
    verdict does not depend on that answer, so `landed_whole` must not ask.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    repo.git("switch", "-qc", "topic")
    repo.commit("PL-K7QX the work", work_txt="work\n")
    repo.commit("PL-K7QX a note", note_md="One paragraph.\n")
    repo.commit("PL-K7QX more work", more_txt="more\n")
    repo.git("switch", "-q", "main")
    repo.git("checkout", "topic", "--", "work.txt")
    repo.git("commit", "-qm", "PL-K7QX the work (#1)")
    repo.commit("the base extends the note", note_md="One paragraph.\n\nAnother paragraph.\n")
    asked: list[list[str]] = []

    def recording(args: list[str], root: Path) -> str:
        asked.append(args)
        return _run_git(args, root)

    # The premise: the note is a removals-only path, which `_superseded` reads
    # with a pair of `git show` calls before it drops it from the outstanding half.
    assert _superseded("topic", "main", ("note.md",), repo.root, recording) == {"note.md"}
    assert [args[0] for args in asked].count("show") == 2
    asked.clear()

    assert landed_whole("main", repo.root, recording, ref="topic") is True
    assert not [args for args in asked if args[0] == "show" or "--numstat" in args]


def test_a_squashed_rename_is_read_as_written_by_the_base(tmp_path: Path) -> None:
    """What the base's commits wrote, not which objects its history reaches.

    A rename carries a blob the fork's tree already holds under the old name,
    so `rev-list --objects ^<fork> <base>`, the lead the item first named,
    leaves it out and would call a squashed rename unlanded. The squash's own
    commit writes it under the new name, and that is what the split reads.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="kept\n")
    repo.git("switch", "-qc", "topic")
    repo.git("mv", "old.txt", "new.txt")
    repo.git("commit", "-qm", "PL-K7QX rename it")
    repo.git("switch", "-q", "main")
    repo.git("merge", "-q", "--squash", "topic")
    repo.git("commit", "-qm", "PL-K7QX rename it (#1)")
    fork = repo.git("merge-base", "main", "topic")
    written = _written_since(fork, "main", repo.root, _run_git)

    assert repo.git("rev-parse", "topic:new.txt") not in repo.git(
        "rev-list", "--objects", f"^{fork}", "main"
    )
    assert _landing_split("topic", fork, written, repo.root, _run_git) == (("new.txt",), ())


ITEM = "docs/items/PL-0001-on-main.md"
OTHER = "docs/items/PL-0002-closed-on-main.md"


def _write(repo: _Repo, message: str, files: Mapping[str, str]) -> str:
    """One commit of whole files by path, since `_Repo.commit` cannot spell an item file's."""
    for path, text in files.items():
        target = repo.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    repo.git("add", "-A")
    repo.git("commit", "-qm", message)
    return repo.git("rev-parse", "HEAD")


def test_stranded_reports_a_branch_restoring_an_item_to_an_earlier_version(tmp_path: Path) -> None:
    """A copy the branch put back to an earlier version is a change; the fork's own copy is not.

    `stranded` skipped every copy whose blob the base's history had ever held,
    and a restore to an earlier version is exactly that: reported by nothing,
    and lost with the branch (`PL-WVSX`). The stale branch is why the filter
    could not simply go - it holds the same blob - and only the branch's own
    history since its fork tells the two apart. A restore that reopens a closed
    item stays unreported, on `_standing`'s closure rule, whose docstring
    carries the count.
    """
    repo = _Repo(tmp_path / "repo")
    first = _document("PL-0001", "On main")
    other = _document("PL-0002", "Closed on main")
    closed = other.replace("status: untriaged", "status: done\nclosed: 2026-09-27")
    at_first = _write(repo, "the items as first written", {ITEM: first, OTHER: other})
    _write(
        repo,
        "the base rewrites one and closes the other",
        {ITEM: first.replace("x", "rewritten"), OTHER: closed},
    )
    repo.git("switch", "-qc", "restoring")
    _write(repo, "PL-0001 put the first prose back", {ITEM: first})
    repo.git("switch", "-qc", "reopening", "main")
    _write(repo, "PL-0002 reopen it", {OTHER: other})
    repo.git("switch", "-qc", "fresh", "main")
    _write(repo, "PL-0001 new prose", {ITEM: first.replace("x", "new")})
    repo.git("switch", "-qc", "stale", at_first)
    _write(repo, "unrelated", {"other.txt": "other\n"})
    repo.git("switch", "-q", "main")

    report = stranded(repo.root, set(), runner=_run_git)

    assert report.known, report.declined
    assert [(edit.identifier, edit.branches) for edit in report.edits] == [
        ("PL-0001", ("fresh", "restoring"))
    ]


def test_every_landed_reader_answers_from_the_branch_s_own_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`landed_whole`, `claims._landed_through` and `stranded` share one landed test (`PL-927J`).

    Each had a blob set of its own, and the two still reading every blob the
    base's history holds took a branch putting files back to pre-fork content
    for a merge (`PL-P64J`, `PL-WVSX`). One shape, three readers: unlanded
    while the base holds the restored content only from before the fork,
    landed once a squash writes it after - and the routing is pinned by
    patching the one test, which moves all three at once.
    """
    repo = _Repo(tmp_path / "repo")
    first = _document("PL-0001", "On main")
    _write(repo, "as first written", {ITEM: first, "src/flag.py": "ON = True\n"})
    _write(
        repo,
        "the base replaces both",
        {ITEM: first.replace("x", "rewritten"), "src/flag.py": "ON = False\n"},
    )
    repo.git("switch", "-qc", "topic")
    repo.git("commit", "-q", "--allow-empty", "-m", "PL-0001: start\n\nClaim: PL-0001 topic")
    restore = _write(repo, "PL-0001: put both back", {ITEM: first, "src/flag.py": "ON = True\n"})
    _write(repo, "PL-0001: and go on", {"src/more.py": "MORE = True\n"})
    repo.git("switch", "-q", "main")
    now = datetime.now(UTC)

    def verdicts() -> tuple[bool, tuple[str, ...], tuple[str, ...]]:
        return (
            landed_whole("main", repo.root, _run_git, ref="topic"),
            tuple(hold.released_by or hold.state for hold in holdings(repo.root, now=now).holds),
            tuple(edit.identifier for edit in stranded(repo.root, set(), runner=_run_git).edits),
        )

    real = _Landings.landing

    def everything_landed(self: _Landings, ref: str) -> _LandingSplit | None:
        found = real(self, ref)
        return None if found is None else _LandingSplit(landed=found.landed + found.outstanding)

    before = verdicts()
    monkeypatch.setattr(_Landings, "landing", everything_landed)
    patched = verdicts()
    monkeypatch.undo()
    repo.git("merge", "-q", "--squash", restore)
    repo.git("commit", "-qm", "PL-0001: put both back (#1)")
    after = verdicts()

    assert before == (False, (LIVE,), ("PL-0001",))
    # A branch wholly landed is read for no claims at all, so the item is unheld.
    assert patched == (True, (), ())
    assert after == (True, (BY_LANDING,), ())


def test_a_path_listing_is_read_one_way(tmp_path: Path) -> None:
    """Every changed-path read names each path as written, whatever it holds (`PL-PVW2`).

    Step 3 of the head's split. Before `changed_path_args` asked for `-z` and
    `listed_paths` read it, the readers split git's listing four ways and each
    broke a different path: whitespace broke `a b.py` in two (`PL-NK1L`),
    `str.splitlines` broke one holding U+2028, U+2029 or U+0085 (`PL-PQ0R`), and
    git quoted a path holding a tab, newline, `"` or `\\` whatever the reader
    did, and one outside ASCII until `PL-8HSX`, so `verify`'s protected-path
    audit passed `src/anesthesia_sim/core/café.py` as "none touched". Each read
    below is one a reader makes, and each names every path the same way.
    """
    names = ("a b.py", "c\u2028d.py", "e\u2029f.py", "g\x85h.py", "café.py")
    names += ("t\tab.py", 'q"t.py', "b\\s.py", "n\nl.py")
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    (repo.root / "src").mkdir()
    for number, name in enumerate(names):
        (repo.root / "src" / name).write_text(f"VALUE = {number}\n", encoding="utf-8")
    repo.git("add", "-A")
    repo.git("commit", "-qm", "odd names")
    # Git lists by byte, and UTF-8 keeps code-point order, so `sorted` is git's.
    written = tuple(sorted(f"src/{name}" for name in names))

    listing = _run_git(changed_path_args("diff", "--name-only", "HEAD~1", "HEAD"), repo.root)
    shown = _run_git(changed_path_args("show", "--format=", "--name-only", "HEAD"), repo.root)
    landed, outstanding = _landing_split("HEAD", "HEAD~1", frozenset(), repo.root, _run_git)

    assert listed_paths(listing) == written
    assert listed_paths(shown) == written
    assert (landed, outstanding) == ((), written)
    # A path the numstat names is one the tips disagree on, so none is superseded;
    # a path the parse broke would be missing from it and read as agreeing.
    assert _superseded("HEAD", "HEAD~1", written, repo.root, _run_git) == set()
    assert changed_paths(repo.root, "HEAD~1") == written


def test_working_paths_names_an_untracked_non_ascii_file_as_written(tmp_path: Path) -> None:
    """`ls-files` quoted `new é.py` while the diff halves beside it did not (`PL-Y2L6`)."""
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    (repo.root / "new é.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo.root / "seed.txt").write_text("changed\n", encoding="utf-8")

    assert listed_paths(_run_git(untracked_path_args(), repo.root)) == ("new é.py",)
    assert {"new é.py", "seed.txt"} <= set(working_paths(repo.root).paths)


def test_a_staged_edit_restored_in_the_working_copy_is_listed(tmp_path: Path) -> None:
    """Both readers of a checkout's changed paths list a staged edit (`PL-QNHZ`).

    The edit is staged and its working copy then restored to `HEAD`, so `git
    status` prints `MM` and `diff HEAD` prints nothing. `verify.changed_paths`
    listed the path through `status --porcelain`, and `working_paths` did not.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    (repo.root / "seed.txt").write_text("staged\n", encoding="utf-8")
    repo.git("add", "seed.txt")
    (repo.root / "seed.txt").write_text("seed\n", encoding="utf-8")

    assert listed_paths(_run_git(changed_path_args("diff", "--name-only", "HEAD"), repo.root)) == ()
    assert uncommitted_paths(repo.root, _run_git) == ("seed.txt",)
    assert "seed.txt" in working_paths(repo.root).paths
    assert changed_paths(repo.root, "HEAD") == ("seed.txt",)


def test_item_files_below_the_store_are_no_items(tmp_path: Path) -> None:
    """The one listing of a ref's item files reads the store's own level only (`PL-86H3`).

    `store.read_items` reads no subdirectory. `_item_blobs` listed the tree
    recursively and counted `docs/items/sub/PL-BBBB-b.md`, while the one-level
    listing `claims` and `claiming` read did not.
    """
    repo = _Repo(tmp_path / "repo")
    (repo.root / "docs" / "items" / "sub").mkdir(parents=True)
    (repo.root / "docs" / "items" / "PL-K7QX-a.md").write_text("a\n", encoding="utf-8")
    (repo.root / "docs" / "items" / "sub" / "PL-B1C2-b.md").write_text("b\n", encoding="utf-8")
    repo.commit("PL-K7QX: capture")

    assert _items_at("HEAD", repo.root, "docs/items", _run_git) == {
        "PL-K7QX": "docs/items/PL-K7QX-a.md"
    }
    assert _items_at("HEAD", repo.root, "docs/items/", _run_git) == {
        "PL-K7QX": "docs/items/PL-K7QX-a.md"
    }


def test_filed_with_work_reads_a_path_holding_a_space() -> None:
    """`.split()` read `src/a b.py` as `src/a` and `b.py`, two paths neither there (`PL-NK1L`)."""
    changed = {"ff4be610": ["docs/items/PL-0J9K-a.md", "src/a b.py"]}

    report = filed_with_work(
        frozenset({"PL-0J9K"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner("false", FILED_LOG, changed),
    )

    assert report.filings["PL-0J9K"].paths == ("src/a b.py",)


def test_a_path_that_is_not_utf8_reads_as_unanswered_rather_than_raising(tmp_path: Path) -> None:
    """Printed as written, a Latin-1 `café.py` is a byte no UTF-8 decode reads (`PL-8HSX`).

    Quoted, it had been `"caf\\351.py"`; unquoted, `subprocess.run` raised out
    of `_run_git`, whose contract is that nothing does.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="seed\n")
    blob = repo.git("hash-object", "-w", "seed.txt").encode()
    # Through the index alone, so no filesystem is asked to hold the name.
    cacheinfo = b"100644," + blob + b",caf\xe9.py"
    subprocess.run(
        [b"git", b"update-index", b"--add", b"--cacheinfo", cacheinfo], cwd=repo.root, check=True
    )
    repo.git("commit", "-qm", "add a Latin-1 name")

    listing = _run_git(changed_path_args("diff", "--name-only", "HEAD~1", "HEAD"), repo.root)

    assert listing is SILENT


def _edit(text: str, **replace: str) -> str:
    """`text` with each whole line named by its number replaced."""
    swapped = {f"{number[1:]}\n": f"{line}\n" for number, line in replace.items()}
    return "".join(swapped.get(line, line) for line in text.splitlines(keepends=True))


def _ported(tmp_path: Path) -> tuple[_Repo, str]:
    """A branch whose one commit ports line 10's fix, forked before the base took it."""
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", f_txt=_LINES)
    repo.git("checkout", "-qb", "port")
    port = repo.commit("PL-0001: port the fix", f_txt=_edit(_LINES, n10="ten"))
    repo.git("checkout", "-q", "main")
    return repo, port


def test_a_port_the_base_took_with_more_is_found_and_named(tmp_path: Path) -> None:
    """`PL-GHHW` itself: the squash carries the fix, another edit and 97 lines.

    Patch identity cannot see this, since the squash's diff is not the port's,
    and `_superseded` cannot either, since the base's copy is ahead of the
    branch's rather than a superset of it. The three-way replay can.
    """
    repo, port = _ported(tmp_path)
    more = "".join(f"{n}\n" for n in range(100, 197))
    landing = repo.commit(
        "PL-0002: the other fix, carrying the same line (#934)",
        f_txt=_edit(_LINES, n10="ten", n12="twelve") + more,
    )

    found = change_landed(port, "main", repo.root)

    assert found is not None
    assert found.commit == landing
    assert found.pull_request == 934


def test_a_change_the_base_took_and_then_rewrote_has_still_landed(tmp_path: Path) -> None:
    """Held once is held: the recovery would revert the rewrite, not restore work."""
    repo, port = _ported(tmp_path)
    took = repo.commit("PL-0002: the same fix (#934)", f_txt=_edit(_LINES, n10="ten"))
    repo.commit("PL-0003: rewrite the line (#935)", f_txt=_edit(_LINES, n10="TEN"))

    found = change_landed(port, "main", repo.root)

    assert found is not None
    assert found.commit == took


def test_a_silenced_replay_never_names_a_later_landing(tmp_path: Path) -> None:
    """Git not answering for the first holder is not the second one being first.

    Both base commits hold the change, so falling through to the second would
    still say "landed" - and name the wrong pull request.
    """
    repo, port = _ported(tmp_path)
    repo.commit("PL-0002: the same fix (#934)", f_txt=_edit(_LINES, n10="ten"))
    repo.commit("PL-0003: another line (#935)", f_txt=_edit(_LINES, n10="ten", n20="twenty"))
    replays = 0

    def first_replay_unanswered(args: list[str], root: Path) -> str:
        nonlocal replays
        if args[0] == "merge-tree":
            replays += 1
            if replays == 1:
                return SILENT
        return _run_git(args, root)

    found = change_landed(port, "main", repo.root)
    assert found is not None and found.pull_request == 934
    assert change_landed(port, "main", repo.root, runner=first_replay_unanswered) is None


def test_a_change_the_base_never_took_has_not_landed(tmp_path: Path) -> None:
    repo, port = _ported(tmp_path)
    repo.commit("PL-0002: something else (#934)", f_txt=_edit(_LINES, n20="twenty"))

    assert change_landed(port, "main", repo.root) is None


def test_a_conflict_reads_as_not_landed(tmp_path: Path) -> None:
    """The base changed the same line another way: git answers exit 1, never a tree."""
    repo, port = _ported(tmp_path)
    repo.commit("PL-0002: a different fix (#934)", f_txt=_edit(_LINES, n10="10.0"))

    assert change_landed(port, "main", repo.root) is None


def test_a_git_without_merge_base_reads_as_not_landed(tmp_path: Path) -> None:
    """Git before 2.40 has no `--merge-base`, so it answers nothing - never "landed"."""
    repo, port = _ported(tmp_path)
    repo.commit("PL-0002: the same fix (#934)", f_txt=_edit(_LINES, n10="ten"))

    def old_git(args: list[str], root: Path) -> str:
        return SILENT if args[0] == "merge-tree" else _run_git(args, root)

    assert change_landed(port, "main", repo.root) is not None
    assert change_landed(port, "main", repo.root, runner=old_git) is None


def _merged_with_a_port(tmp_path: Path) -> tuple[_Repo, str]:
    """`#938`'s shape: a branch's own work plus a port another pull request landed first.

    The branch commits its work and a port of a fix. The fix lands on the base
    through `#934`, which also carries more, and then the branch squash-merges
    as `#938` - which had nothing to carry for the ported file, so the base's
    copy of it is ahead of the branch's.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", f_txt=_LINES, g_txt="old\n")
    repo.git("checkout", "-qb", "claude/laughing")
    repo.commit("PL-0001: the work", g_txt="new\n")
    port = repo.commit("PL-0001: port the fix", f_txt=_edit(_LINES, n10="ten"))
    repo.git("checkout", "-q", "main")
    repo.commit(
        "PL-0002: the fix (#934)",
        f_txt=_edit(_LINES, n10="ten", n12="twelve") + "".join(f"{n}\n" for n in range(100, 197)),
    )
    repo.git("merge", "-q", "--squash", "claude/laughing")
    repo.git("commit", "-qm", "PL-0001: the work (#938)")
    return repo, port


def test_a_change_the_base_took_inside_a_larger_commit_is_not_left_behind(tmp_path: Path) -> None:
    """The finding `PL-GHHW` was filed on, with the checkout it would have printed."""
    repo, _ = _merged_with_a_port(tmp_path)

    report = orphaned(repo.root)

    assert report.known, report.declined
    assert report.branches == ()


def test_orphaned_still_reports_work_pushed_after_the_merge_beside_such_a_port(
    tmp_path: Path,
) -> None:
    """Only the port is cleared; a commit nothing took is still the finding."""
    repo, port = _merged_with_a_port(tmp_path)
    repo.git("checkout", "-q", "claude/laughing")
    lost = repo.commit("PL-0001: pushed after the merge", h_txt="lost\n")
    repo.git("checkout", "-q", "main")

    report = orphaned(repo.root)

    [branch] = report.branches
    assert [commit.commit for commit in branch.commits] == [lost]
    assert port not in {commit.commit for commit in branch.commits}


@pytest.mark.parametrize("deletes", [False, True], ids=["edits", "edits-and-deletes"])
def test_orphaned_reports_a_left_behind_commit_that_also_deletes_a_file(
    tmp_path: Path, deletes: bool
) -> None:
    """`PL-TFF9`: a deleted path counts in the walk, so its commit is still reported.

    The fork holds `old.txt` and `b.txt`. The branch adds `a.txt`, which the
    base squash-merges, and then pushes a commit that edits `b.txt`. A
    deletion writes no blob, so `old.txt` was in neither half of the split,
    and a commit that also deleted it was neither reported nor taken whole.
    The squash also took a commit that deleted `c.txt`, which now counts as
    taken whole. Read as unclassified, it was the branch's only whole commit,
    so `landed_whole` was false and nothing was reported at all.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="old\n", b_txt="b\n", c_txt="c\n")
    repo.git("checkout", "-qb", "claude/work")
    repo.git("rm", "-q", "c.txt")
    repo.commit("PL-0001: the work, retiring c", a_txt="a\n")
    repo.git("checkout", "-q", "main")
    repo.git("merge", "-q", "--squash", "claude/work")
    repo.git("commit", "-qm", "PL-0001: the work (#1)")
    repo.git("checkout", "-q", "claude/work")
    taken = landed_whole("main", repo.root, _run_git)
    if deletes:
        repo.git("rm", "-q", "old.txt")
    lost = repo.commit("PL-0001: pushed after the merge", b_txt="edited\n")
    repo.git("checkout", "-q", "main")

    report = orphaned(repo.root)

    assert report.known, report.declined
    [branch] = report.branches
    assert [commit.commit for commit in branch.commits] == [lost]
    assert set(branch.outstanding) == ({"b.txt", "old.txt"} if deletes else {"b.txt"})
    assert taken


def test_a_deletion_the_base_made_on_its_own_is_no_evidence_of_a_merge(tmp_path: Path) -> None:
    """A branch's deletion that another pull request also made proves no squash (`PL-TFF9`).

    The branch never merged: one commit deletes `old.txt`, which a different
    pull request also deleted on the base, and one commit is real work. Read as
    taken whole, the deletion made the branch look merged with work left
    behind, and that report's recipe deletes the ref.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="old\n", b_txt="b\n")
    repo.git("checkout", "-qb", "claude/live")
    repo.git("rm", "-q", "old.txt")
    repo.git("commit", "-qm", "PL-0001: retire old")
    repo.commit("PL-0001: the work", w_txt="w\n")
    repo.git("checkout", "-q", "main")
    repo.git("rm", "-q", "old.txt")
    repo.git("commit", "-qm", "PL-0002: retire old too (#5)")
    repo.commit("PL-0003: other work (#6)", b_txt="edited\n")
    repo.git("checkout", "-q", "claude/live")

    assert not landed_whole("main", repo.root, _run_git)
    repo.git("checkout", "-q", "main")
    report = orphaned(repo.root)
    assert report.known, report.declined
    assert report.branches == ()


def test_a_later_merge_touching_the_file_is_not_work_left_behind(tmp_path: Path) -> None:
    """A one-path commit its own squash took stays landed when a later merge edits the file.

    `PL-WNQT`'s shape. A one-line docstring fix was squash-merged (`#570`) into
    a copy the base had already added to, and `#572` then changed another line
    of that file. The squash wrote a blob the branch never held, and after
    `#572` the base's copy is no longer a superset of the branch's. A commit
    with one path gives the partial rule nothing to count, so the commit read
    as left behind, and its recipe was a checkout that would have reverted
    `#572`. The replay is what clears it: with `change_landed` unanswered, as
    on git before 2.40, the commit makes up the whole report.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", f_txt=_LINES)
    repo.git("checkout", "-qb", "claude/lucid")
    repo.commit("PL-0001: the work", g_txt="work\n", h_txt="more\n")
    fix = repo.commit("PL-0001: the docstring names a method", f_txt=_edit(_LINES, n10="ten"))
    repo.git("checkout", "-q", "main")
    repo.commit("PL-0002: add to the file (#569)", f_txt=_LINES + "31\n")
    repo.git("merge", "-q", "--squash", "claude/lucid")
    repo.git("commit", "-qm", "PL-0001: the work (#570)")
    repo.commit("PL-0003: a later edit (#572)", f_txt=_edit(repo.read("f.txt"), n25="twenty-five"))

    def no_replay(args: list[str], root: Path) -> str:
        return SILENT if args[0] == "merge-tree" else _run_git(args, root)

    report = orphaned(repo.root)

    assert report.known, report.declined
    assert report.branches == ()
    [unreplayed] = orphaned(repo.root, runner=no_replay).branches
    assert [commit.commit for commit in unreplayed.commits] == [fix]


# --- `stranded` reads the change as well as the copy (`PL-NPWP`) --------------
#
# A squash that merges a branch's edit to an item with another edit writes a
# copy the branch never held, so the split leaves the branch's copy outstanding
# however long ago it landed, and a base that rewords it since makes the text
# call it ahead. `change_landed` reads the change itself.

FINDING = "\n**Found again 2026-09-20.** A fourth instance, and the count it implies.\n"
RETITLED = "docs/items/PL-0001-sharper.md"


def _squashed_then_reworded(tmp_path: Path) -> tuple[_Repo, str]:
    """`PL-NPWP`'s shape, with the branch's one commit.

    The branch appends a finding to an item. Another pull request moves the
    item's `status:` first, so the squash writes a copy the branch never held,
    and the base then rewords the finding.
    """
    repo = _Repo(tmp_path / "repo")
    first = _document("PL-0001", "On main")
    _write(repo, "seed", {ITEM: first})
    repo.git("switch", "-qc", "claude/finding")
    finding = _write(repo, "PL-0001: a finding", {ITEM: first + FINDING})
    repo.git("switch", "-q", "main")
    ready = first.replace("status: untriaged", "status: ready")
    _write(repo, "PL-0002: triage it (#1)", {ITEM: ready})
    repo.git("merge", "-q", "--squash", "claude/finding")
    repo.git("commit", "-qm", "PL-0001: a finding (#2)")
    reworded = ready + FINDING.replace("fourth", "fifth")
    _write(repo, "PL-0003: reword the finding (#3)", {ITEM: reworded})
    return repo, finding


def test_a_copy_a_squash_took_and_the_base_reworded_is_not_reported(tmp_path: Path) -> None:
    """`PL-NPWP`: every commit the branch wrote the item in is one the base took.

    The text alone calls the branch's copy ahead, since it holds the finding as
    first worded, and the item was reported for as long as the ref stood.
    `change_landed` names the squash. A commit pushed to the branch after the
    merge is one nothing took, so that copy is still reported.
    """
    repo, finding = _squashed_then_reworded(tmp_path)
    repo.git("switch", "-qc", "claude/pushed-after", "claude/finding")
    _write(repo, "PL-0001: pushed after the merge", {ITEM: repo.read(ITEM) + "\n**And.** y\n"})
    repo.git("switch", "-q", "main")
    on_main = _run_git(["show", f"main:{ITEM}"], repo.root)
    on_branch = _run_git(["show", f"claude/finding:{ITEM}"], repo.root)
    landing = change_landed(finding, "main", repo.root)

    report = stranded(repo.root, set(), runner=_run_git)

    assert _standing(on_main, on_branch) == "ahead"
    assert landing is not None and landing.pull_request == 2
    assert report.known, report.declined
    assert [(edit.identifier, edit.branches) for edit in report.edits] == [
        ("PL-0001", ("claude/pushed-after",))
    ]


def test_a_retitle_the_base_took_leaves_a_note_written_under_the_old_name_reported(
    tmp_path: Path,
) -> None:
    """Every commit that wrote the item counts, under either name a retitle gave it.

    The branch adds a note under the item's first name, then retitles it, and
    the base cherry-picks the retitle alone. Asked only of the commits that
    wrote the item's current name, the retitle would have cleared the copy and
    the note would be lost with the branch. The brief is long beside the note,
    so that git pairs the file's two names as a rename on both sides.
    """
    repo = _Repo(tmp_path / "repo")
    steps = "".join(f"\n**Step {n}.** As the brief first wrote it.\n" for n in range(1, 9))
    first = _document("PL-0001", "On main") + steps
    _write(repo, "seed", {ITEM: first})
    repo.git("switch", "-qc", "claude/retitle")
    note = _write(repo, "PL-0001: a note", {ITEM: first + "\n**Note.** y\n"})
    repo.git("mv", ITEM, RETITLED)
    sharper = repo.read(RETITLED).replace("title: On main", "title: Sharper")
    retitle = _write(repo, "PL-0001: retitle it", {RETITLED: sharper})
    repo.git("switch", "-q", "main")
    repo.git("cherry-pick", retitle)

    report = stranded(repo.root, set(), runner=_run_git)

    assert change_landed(retitle, "main", repo.root) is not None
    assert change_landed(note, "main", repo.root) is None
    assert [(edit.identifier, edit.path) for edit in report.edits] == [("PL-0001", RETITLED)]


def test_a_change_git_would_not_place_leaves_the_copy_reported(tmp_path: Path) -> None:
    """A silence keeps the copy, the direction every other one in `stranded` takes.

    A listing git did not answer names no commit, which must not read as every
    commit taken, and a git older than 2.40 has no `--merge-base`, so
    `change_landed` places nothing. Either way the copy is reported, and the
    read says it was partial.
    """
    repo, _ = _squashed_then_reworded(tmp_path)

    def unlisted(args: list[str], root: Path) -> str:
        return SILENT if args[0] == "log" and "--no-merges" in args else _run_git(args, root)

    def old_git(args: list[str], root: Path) -> str:
        return SILENT if args[0] == "merge-tree" else _run_git(args, root)

    for runner in (unlisted, old_git):
        report = stranded(repo.root, set(), runner=runner)
        assert [edit.identifier for edit in report.edits] == ["PL-0001"], runner.__name__
        assert report.declined, runner.__name__


# --- the forge's word on a merged pull request (`PL-8BR0`) --------------------
#
# A squash lands none of a branch's commits by hash, and a commit that only
# wrote to the queue is no content evidence of a merge (`PL-JBRC`), so a branch
# whose captures-only pull request squash-merged read `MERGE`, and `CURRENT`
# once it had merged the base in - and its next capture landed nowhere. The
# forge's word on the newest pull request is the evidence; whether the branch
# still stands on the head it merged at is git's, so these use real git.

#: The branch every scenario below captures on.
CAPTURE_BRANCH = "claude/capture-q7x2m4"


def _capture(repo: _Repo, identifier: str, subject: str) -> str:
    """Commit a new item file under `docs/items`, the way a capture does, and return the commit."""
    items = repo.root / "docs" / "items"
    items.mkdir(parents=True, exist_ok=True)
    document = f"---\nid: {identifier}\ntitle: {identifier}\nstatus: untriaged\n---\n"
    (items / f"{identifier}-captured.md").write_text(document, encoding="utf-8")
    repo.git("add", "-A")
    repo.git("commit", "-qm", subject)
    return repo.git("rev-parse", "HEAD")


def _squashed_capture(tmp_path: Path) -> tuple[_Repo, str]:
    """A capture branch whose pull request squash-merged, checked out, and the head it merged at."""
    repo = _Repo(tmp_path / "repo")
    _capture(repo, "PL-0001", "base")
    repo.git("checkout", "-qb", CAPTURE_BRANCH)
    head = _capture(repo, "PL-0002", "PL-0002: capture a finding")
    repo.git("checkout", "-q", "main")
    repo.git("merge", "--squash", "-q", CAPTURE_BRANCH)
    repo.git("commit", "-qm", "PL-0002: capture a finding (#12)")
    repo.git("checkout", "-q", CAPTURE_BRANCH)
    return repo, head


def _forge(state: str, head: str, number: int = 12):
    """A lookup answering as the forge would, whatever branch and base it is handed."""

    def lookup(branch: str, base: str) -> PullRequestLookup:
        return PullRequestLookup(NewestPullRequest(number=number, state=state, head=head))

    return lookup


def test_a_merged_captures_only_branch_is_told_to_restart(tmp_path: Path) -> None:
    """Scenario f, in git: the content reading says merge, and the forge's word says restart.

    Each step is the next thing the session in the item did: it captured
    again on the merged branch, merged the base in when told to, and claimed
    an item there. Every commit past the head the pull request merged at is
    carried - the empty claim marked, since `git cherry-pick` refuses one
    without `--allow-empty` - and the merge of the base is not.
    """
    repo, head = _squashed_capture(tmp_path)
    merged = _forge("merged", head)

    state = branch_state(repo.root)
    assert (state.behind, state.ahead) == (1, 1)
    # The defect's precondition: a queue-only commit is no content evidence.
    assert state.disposition == "merge"

    told = with_newest_pull_request(state, merged, repo.root)
    assert told.disposition == "landed"
    assert told.merged is not None
    assert (told.merged.number, told.merged.head, told.merged.carried) == (12, head, ())

    second = _capture(repo, "PL-0003", "PL-0003: capture another")
    told = with_newest_pull_request(branch_state(repo.root), merged, repo.root)
    assert told.disposition == "landed"
    assert told.merged is not None
    assert told.merged.carried == (CarriedCommit(second, "PL-0003: capture another", False),)

    repo.git("merge", "-q", "--no-edit", "main")
    counted = branch_state(repo.root)
    assert (counted.behind, counted.disposition) == (0, "current")
    told = with_newest_pull_request(counted, merged, repo.root)
    assert told.disposition == "landed"
    assert told.merged is not None
    assert [commit.sha for commit in told.merged.carried] == [second]

    repo.git(
        "commit", "-q", "--allow-empty", "-m", f"PL-0003: start\n\nClaim: PL-0003 {CAPTURE_BRANCH}"
    )
    claim = repo.git("rev-parse", "HEAD")
    told = with_newest_pull_request(branch_state(repo.root), merged, repo.root)
    assert told.merged is not None
    assert [(commit.sha, commit.empty) for commit in told.merged.carried] == [
        (second, False),
        (claim, True),
    ]


def test_an_open_pull_request_outranks_the_content_reading_of_a_merge() -> None:
    """`PL-RLTK`'s symptom where the forge answers: content alone called an open one merged."""
    run = _landed_runner(**MERGED_WHOLE)
    state = branch_state(ROOT, runner=run)
    assert state.disposition == "landed"

    told = with_newest_pull_request(state, _forge("open", "abc123", number=7), ROOT, runner=run)

    assert told.open_pull_request == 7
    assert told.merged is None
    assert told.disposition == "merge"


def test_a_head_a_merge_commit_put_on_the_base_is_left_to_the_content_reading(
    tmp_path: Path,
) -> None:
    """After a merge commit, a branch restarted on the base descends from the head as well.

    So descent cannot tell a branch that restarted from one that did not, and
    the reading stands aside rather than send a restarted branch round again.
    """
    repo = _Repo(tmp_path / "repo")
    _capture(repo, "PL-0001", "base")
    repo.git("checkout", "-qb", CAPTURE_BRANCH)
    head = _capture(repo, "PL-0002", "PL-0002: capture a finding")
    repo.git("checkout", "-q", "main")
    repo.git("merge", "-q", "--no-ff", "--no-edit", CAPTURE_BRANCH)
    repo.git("checkout", "-q", CAPTURE_BRANCH)
    _capture(repo, "PL-0003", "PL-0003: capture another")

    told = with_newest_pull_request(branch_state(repo.root), _forge("merged", head), repo.root)

    assert told.merged is None
    assert told.pull_request_declined == ""
    assert told.disposition == "merge"


def test_a_branch_restarted_on_the_squash_is_not_sent_round_again(tmp_path: Path) -> None:
    """Its new commit does not descend from the head, and waits on a new pull request."""
    repo, head = _squashed_capture(tmp_path)
    repo.git("checkout", "-q", "-B", CAPTURE_BRANCH, "main")
    _capture(repo, "PL-0003", "PL-0003: capture another")

    told = with_newest_pull_request(branch_state(repo.root), _forge("merged", head), repo.root)

    assert told.merged is None
    assert told.disposition == "current"


@pytest.mark.parametrize("state", ["closed", "none"])
def test_a_pull_request_that_did_not_merge_leaves_the_content_reading(
    tmp_path: Path, state: str
) -> None:
    repo, head = _squashed_capture(tmp_path)

    def lookup(branch: str, base: str) -> PullRequestLookup:
        return PullRequestLookup() if state == "none" else _forge(state, head)(branch, base)

    told = with_newest_pull_request(branch_state(repo.root), lookup, repo.root)

    assert (told.merged, told.open_pull_request, told.pull_request_declined) == (None, None, "")
    assert told.disposition == "merge"


def test_a_lookup_that_could_not_ask_is_said_and_leaves_the_content_reading() -> None:
    run = _landed_runner(**MERGED_WHOLE)
    state = branch_state(ROOT, runner=run)

    def refused(branch: str, base: str) -> PullRequestLookup:
        return PullRequestLookup(declined="`forge --newest` exited 1")

    told = with_newest_pull_request(state, refused, ROOT, runner=run)

    assert told.pull_request_declined == "`forge --newest` exited 1"
    assert told.merged is None
    assert told.disposition == "landed"


def test_git_going_silent_on_the_head_is_said_rather_than_read_as_not_carried(
    tmp_path: Path,
) -> None:
    """A carried list missing a commit is a `cherry-pick` line that drops it (`PL-8BR0`)."""
    repo, head = _squashed_capture(tmp_path)
    _capture(repo, "PL-0003", "PL-0003: capture another")

    def silent_log(args: list[str], root: Path) -> str:
        return SILENT if args[:2] == ["log", "--no-merges"] else _run_git(args, root)

    told = with_newest_pull_request(
        branch_state(repo.root), _forge("merged", head), repo.root, runner=silent_log
    )

    assert told.merged is None
    assert "#12 merged at" in told.pull_request_declined
    assert told.disposition == "merge"


@pytest.mark.parametrize(
    "state",
    [
        BranchState(branch="claude/pl-k7qx-live", base=BASE, behind=2, ahead=0),
        BranchState(branch="main", base=BASE, behind=1, ahead=1),
        BranchState(branch="claude/pl-k7qx-live", base=BASE, declined="no base", absent=True),
        BranchState(
            branch="claude/pl-k7qx-live", base=BASE, behind=3, ahead=3, rewrite=RewriteReport()
        ),
    ],
    ids=["nothing-ahead", "default-branch", "declined", "rewritten"],
)
def test_the_forge_is_not_asked_where_its_answer_could_not_move_the_advice(
    state: BranchState,
) -> None:
    def lookup(branch: str, base: str) -> PullRequestLookup:
        raise AssertionError("the forge was asked")

    def run(args: list[str], root: Path) -> str:
        raise AssertionError(f"git was asked {args}")

    assert with_newest_pull_request(state, lookup, ROOT, runner=run) is state


def test_the_merged_branch_line_carries_every_commit_and_never_merges() -> None:
    """The recovery is built from the list, so the list is printed whole.

    `--allow-empty` only where an empty commit is carried: `git cherry-pick`
    stops at a claim without it, and would carry nothing past it.
    """
    from docket.render import format_branch_state

    carried = (
        CarriedCommit("a" * 40, "PL-0003: capture another", False),
        CarriedCommit("b" * 40, "PL-0003: start", True),
    )
    merged = MergedPullRequest(number=12, head="c" * 40, carried=carried)
    state = BranchState(branch=CAPTURE_BRANCH, base=BASE, behind=0, ahead=3, merged=merged)

    printed = format_branch_state(state)

    assert printed.startswith(f"Branch: {CAPTURE_BRANCH}, current with {BASE} (3 ahead).")
    assert f"#12 merged at {'c' * 9}" in printed
    assert "do NOT merge and push" in printed
    assert "    aaaaaaaaa PL-0003: capture another\n    bbbbbbbbb PL-0003: start\n" in printed
    assert f"git checkout -B {CAPTURE_BRANCH} {BASE}" in printed
    assert "git cherry-pick --allow-empty aaaaaaaaa bbbbbbbbb" in printed
    assert "git merge" not in printed

    work_only = format_branch_state(replace(state, merged=replace(merged, carried=carried[:1])))
    assert "git cherry-pick aaaaaaaaa" in work_only
    assert "--allow-empty" not in work_only

    nothing = format_branch_state(replace(state, behind=2, merged=replace(merged, carried=())))
    assert nothing.startswith(f"Branch: {CAPTURE_BRANCH} is 2 behind {BASE} and 3 ahead.")
    assert "Restart it before the next commit" in nothing
    assert f"git checkout -B {CAPTURE_BRANCH} {BASE}" in nothing
    assert "cherry-pick" not in nothing
    assert "git merge" not in nothing


def test_the_restart_recipe_says_what_the_push_meets() -> None:
    """A restart's first push meets the old branch wherever the remote kept it (`PL-K3W5`).

    git refuses it as non-fast-forward and its hint points at `git pull`, which
    merges the merged history back in. So every landed recipe names the
    refusal before it arrives and refuses the pull.

    It prints no forced push (`PL-39Y1`). Until 2026-11-11 it printed `git push
    --force-with-lease --force-if-includes`, and GitHub now refuses a forced
    push on every branch. The recipe hands the old branch to the project owner
    to archive and delete, and prints the plain push to run once it is gone.
    The end-to-end run is in `test_cli.py`.
    """
    from docket.render import format_branch_state

    carried = (CarriedCommit("a" * 40, "PL-0003: capture another", False),)
    merged = MergedPullRequest(number=12, head="c" * 40, carried=carried)
    state = BranchState(branch=CAPTURE_BRANCH, base=BASE, behind=0, ahead=2, merged=merged)
    push = f"  git push -u origin {CAPTURE_BRANCH}"
    printed = {
        "carried": format_branch_state(state),
        "nothing-carried": format_branch_state(replace(state, merged=replace(merged, carried=()))),
        "forge-unasked": format_branch_state(
            BranchState(branch=CAPTURE_BRANCH, base=BASE, behind=2, ahead=1, landed_whole=True)
        ),
    }
    bound = {"carried": "c" * 9, "nothing-carried": "c" * 9, "forge-unasked": BASE}

    for shape, text in printed.items():
        assert "refused as non-fast-forward" in text, shape
        assert "Never `git pull`, which merges the merged history back in" in text, shape
        assert push in text, shape
        assert text.index(push) > text.index(f"git checkout -B {CAPTURE_BRANCH} {BASE}"), shape
        assert f"git log --oneline {bound[shape]}..origin/{CAPTURE_BRANCH}`" in text, shape
        assert "--force" not in text and " -f " not in text, shape
        assert f"+{CAPTURE_BRANCH}" not in text and "+HEAD" not in text, shape
        assert "never force the push" in text, shape
        assert "ask the project owner to archive and delete the old branch" in text, shape
        assert text.index(push) > text.index("ask the project owner"), shape
    assert "that push is refused" in printed["carried"]
    assert printed["carried"].index(push) > printed["carried"].index("git cherry-pick aaaaaaaaa")
    assert "the first push after it is refused" in printed["nothing-carried"]
    assert "the first push after it is refused" in printed["forge-unasked"]


# --- a subject is one line, whatever it holds (`PL-139L`) --------------------
#
# `str.splitlines` breaks at `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028 and
# U+2029 as well as at a newline, and git prints every one of them unchanged
# inside `%s`. So each reader of subject-bearing log output splits on `\n`
# alone, and the text after a pasted form feed cannot read as a subject of its
# own - one opening with an id, or ending with a pull request's number.

#: Every character `str.splitlines` breaks at that git does not.
LINE_BREAKS_GIT_DOES_NOT_MAKE = ("\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")


@pytest.mark.parametrize("separator", LINE_BREAKS_GIT_DOES_NOT_MAKE)
def test_a_line_separator_inside_a_subject_does_not_start_another_subject(
    tmp_path: Path, separator: str
) -> None:
    """Read through git itself, which is what puts the separator in the subject.

    The first two subjects name a number only past the separator, or only
    before it, so a reader cutting there finds merges git never recorded. The
    third is the control: the number a whole subject ends with is found.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", seed_txt="0\n")
    repo.commit(f"PL-0001: quote a title{separator}Merge pull request #99 from a/b", seed_txt="1\n")
    repo.commit(f"PL-0002: land the fix (#12){separator}and say why", seed_txt="2\n")
    repo.commit(f"PL-0003: quote a title{separator}and land it (#34)", seed_txt="3\n")

    history = merged_pull_requests(repo.root)

    assert history.known, history.declined
    assert history.numbers == frozenset({34})


def test_an_id_past_a_line_separator_is_not_read_as_landed_on_the_base() -> None:
    branch = _branch_runner(behind=1, ahead=1)

    def run(args: list[str], root: Path) -> str:
        if args[0] == "log" and "--format=%s" in args:
            return "PL-K7QX: quote a pasted title\u2028PL-9Y42 is mentioned, not landed\n"
        return branch(args, root)

    assert branch_state(ROOT, runner=run).landed == ("PL-K7QX",)


def test_a_subject_differing_only_past_a_line_separator_is_not_duplicated_history() -> None:
    """Cut there, two commits share a date and a subject, and this side's own work hides.

    Under-reporting what is held only here is the failure that costs commits.
    """
    divergence = _commits(
        ("<", "aaa1111", "1788256800", "p0", "PL-0001 The first commit"),
        (">", "bbb1111", "1788256800", "p0", "PL-0001 The first commit"),
        ("<", "aaa2222", "1788343200", "aaa1111", "PL-K7QX Record\u2028what the base took"),
        (">", "bbb2222", "1788343200", "bbb1111", "PL-K7QX Record\u2028what only this holds"),
    )
    state = branch_state(ROOT, runner=_branch_runner(behind=2, ahead=2, divergence=divergence))

    assert state.rewrite is not None
    assert state.rewrite.own == (("bbb2222", "PL-K7QX Record\u2028what only this holds"),)


def test_a_filing_subject_holding_a_line_separator_keeps_its_pull_request() -> None:
    subject = "PL-0J9K: file the item\u2028and fix the reader it names (#635)"
    log = f"\x1eff4be610\x01{subject}\0\nA\0docs/items/PL-0J9K-git-cat-file-batch.md\0"
    changed = {
        "ff4be610": [
            "docs/items/PL-0J9K-git-cat-file-batch.md",
            "subprojects/docket/src/docket/vcs.py",
        ]
    }

    report = filed_with_work(
        frozenset({"PL-0J9K"}),
        ROOT,
        prefix="docs/items",
        runner=_filing_runner("false", log, changed),
    )

    filing = report.filings["PL-0J9K"]
    assert filing.subject == subject
    assert filing.pull_request == 635


def test_a_landing_subject_holding_a_line_separator_names_its_pull_request(tmp_path: Path) -> None:
    repo, port = _ported(tmp_path)
    repo.commit(
        "PL-0002: the same fix\u2028and a pasted note (#934)", f_txt=_edit(_LINES, n10="ten")
    )

    found = change_landed(port, "main", repo.root)

    assert found is not None
    assert found.pull_request == 934


# --- the fetch's outcome, and the moment a command answers from (PL-XBV4) ----


def _clone_of_a_remote(tmp_path: Path) -> Path:
    """A clone whose `origin` is a real repository beside it, with no fetch made yet."""
    origin = tmp_path / "origin"
    origin.mkdir()

    def git(*args: str, cwd: Path = origin) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    git("-c", "init.defaultBranch=main", "init", "-q")
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", key, value)
    git("commit", "-q", "--allow-empty", "-m", "base")
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    return work


def test_fetch_remote_reports_whether_the_remote_answered(tmp_path: Path) -> None:
    """`PL-8Z1T`: the outcome is the answer, read off git's exit status rather than discarded.

    Three outcomes against real git: a remote that answers, one that does
    not, and none configured - the last not tried at all, because git's
    refusal there is about the checkout and not the network. The moment the
    refs were last refreshed is read before the fetch, since a fetch that
    fails truncates `FETCH_HEAD` on its way out (measured against git 2.43).
    """
    work = _clone_of_a_remote(tmp_path)
    fetch_head = work / ".git" / "FETCH_HEAD"
    assert not fetch_head.exists(), "a clone writes no FETCH_HEAD"

    assert fetch_remote(work) == Fetch(FETCHED, None)
    assert fetch_head.read_text(encoding="utf-8").strip(), "an answered fetch lists its refs"
    dated = fetch_remote(work)
    assert dated.outcome == FETCHED and dated.refs_at is not None

    subprocess.run(
        ["git", "remote", "set-url", "origin", str(tmp_path / "gone")],
        cwd=work,
        check=True,
        capture_output=True,
    )
    failed = fetch_remote(work)
    assert failed.outcome == FETCH_FAILED
    assert failed.refs_at is not None, "read before the failure truncated the record"
    assert fetch_head.stat().st_size == 0, "the failure truncated it"
    assert fetch_remote(work) == Fetch(FETCH_FAILED, None), "and nothing dates the refs now"

    subprocess.run(["git", "remote", "remove", "origin"], cwd=work, check=True, capture_output=True)
    assert fetch_remote(work) == Fetch(UNFETCHABLE, None)


def test_a_git_call_that_reaches_the_remote_gets_the_network_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-TFY2`: a fetch got the ten seconds a local read gets, and gave up on a working remote.

    A fetch from a cloud container took 15 s on 2026-11-03, so every read
    command reported stale refs. The bound is taken from the command name past
    git's own options, so `-C <path> fetch` is a network call too, and a caller
    that names a bound keeps it.
    """
    bounds: list[tuple[str, float]] = []

    def record(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        timeout = kwargs["timeout"]
        assert isinstance(timeout, float | int)
        bounds.append((" ".join(argv[1:]), timeout))
        return subprocess.CompletedProcess(argv, 0, b"", b"")

    monkeypatch.setattr("docket.vcs.subprocess.run", record)
    _run_git(["fetch", "--quiet", "origin"], tmp_path)
    _run_git(["-C", str(tmp_path), "ls-remote", "--heads", "origin"], tmp_path)
    _run_git(["log", "-1"], tmp_path)
    call_git(["fetch", "origin"], tmp_path, timeout=120)
    assert [bound for _, bound in bounds] == [60, 60, 10, 120], bounds


def test_snapshot_dates_the_refs_it_did_not_fetch(tmp_path: Path) -> None:
    """The snapshot places the refs in time from what the checkout records, never the clock.

    Fetched, the refs are `now`; not fetched, they are as old as `FETCH_HEAD`
    says, or undated where a clone has never fetched; failed, they are as old
    as the fetch before the failure, which the caller read first; and with no
    remote there is nothing to date, whatever the caller said.
    """
    work = _clone_of_a_remote(tmp_path)
    now = datetime(2026, 9, 26, 2, 0, tzinfo=UTC)

    fresh = snapshot(work, now=now, fetch=Fetch(FETCHED))
    assert (fresh.fetch, fresh.refs_at, fresh.fresh) == (FETCHED, now, True)
    assert fresh.branch.branch == "main" and fresh.branch.base == "origin/main"
    assert not fresh.declined

    undated = snapshot(work, now=now)
    assert (undated.fetch, undated.refs_at, undated.fresh) == (UNFETCHED, None, False)

    subprocess.run(["git", "fetch", "-q", "origin"], cwd=work, check=True, capture_output=True)
    at = datetime(2026, 9, 26, 1, 30, tzinfo=UTC)
    os.utime(work / ".git" / "FETCH_HEAD", (at.timestamp(), at.timestamp()))
    assert snapshot(work, now=now).refs_at == at

    failed = snapshot(work, now=now, fetch=Fetch(FETCH_FAILED, at))
    assert (failed.fetch, failed.refs_at, failed.fresh) == (FETCH_FAILED, at, False)

    subprocess.run(["git", "remote", "remove", "origin"], cwd=work, check=True, capture_output=True)
    alone = snapshot(work, now=now)
    assert (alone.fetch, alone.refs_at) == (UNFETCHABLE, None)


# --- what the remote holds, listed once per command (PL-MT3R) ----------------


def test_remote_heads_lists_every_branch_and_fails_rather_than_listing_none(tmp_path: Path) -> None:
    """One listing answers every branch, and a remote it could not ask is never one with none.

    A branch the remote lacks is `""` only where the remote answered; where it
    did not - an `origin` that cannot be reached, or none at all - the listing
    says why and every tip is unknown, because a remote read as holding no
    branches would make every tracking ref one it had deleted.
    """
    work = _clone_of_a_remote(tmp_path)
    origin = tmp_path / "origin"
    subprocess.run(["git", "branch", "claude/x"], cwd=origin, check=True, capture_output=True)
    tip = subprocess.run(
        ["git", "rev-parse", "main"], cwd=origin, check=True, capture_output=True, text=True
    ).stdout.strip()

    listed = remote_heads(work)
    assert listed == RemoteHeads(tips={"main": tip, "claude/x": tip}, asked=True)
    assert (listed.tip("claude/x"), listed.tip("claude/gone")) == (tip, "")

    subprocess.run(
        ["git", "remote", "set-url", "origin", str(tmp_path / "gone")],
        cwd=work,
        check=True,
        capture_output=True,
    )
    unreached = remote_heads(work)
    assert (unreached.asked, unreached.known, unreached.tip("main")) == (True, False, None)
    assert unreached.failed == "`git ls-remote --heads origin` did not answer"

    subprocess.run(["git", "remote", "remove", "origin"], cwd=work, check=True, capture_output=True)
    alone = remote_heads(work)
    assert (alone.asked, alone.known, alone.tip("main")) == (True, False, None)
    assert alone.failed == "this checkout has no `origin` remote to ask"
    assert RemoteHeads().tip("main") is None, "nothing asked is unknown, not empty"


def test_a_cut_on_a_branch_the_remote_deleted_is_in_flight_only_without_a_listing(
    tmp_path: Path,
) -> None:
    """What `cuts_in_flight` names, a fresh clone reads identically only with the listing.

    The remote deletes a branch cutting v0.4.0 after this clone fetched it,
    and no fetch prunes, so the tracking ref stays. A listing that answered
    reads it as nobody's cut; no listing, or one that failed, reads the refs
    as they are. A local branch of the same name is this checkout's own, which
    no listing of the remote speaks for, so it is left alone.
    """
    work = _clone_of_a_remote(tmp_path)
    origin = tmp_path / "origin"

    def git(cwd: Path, *args: str) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    git(origin, "checkout", "-qb", "claude/cut")
    (origin / "docs" / "releases").mkdir(parents=True)
    (origin / "docs" / "releases" / "v0.4.0.md").write_text("# v0.4.0\n", encoding="utf-8")
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "Cut v0.4.0")
    git(origin, "checkout", "-q", "main")
    git(work, "fetch", "-q", "origin")
    git(origin, "branch", "-q", "-D", "claude/cut")

    def cuts(remote: RemoteHeads | None) -> list[tuple[str, tuple[str, ...]]]:
        found = cuts_in_flight(work, notes_dir="docs/releases", remote=remote)
        assert found.known, found.declined
        return [(branch.ref, branch.versions) for branch in found.branches]

    listed = remote_heads(work)
    assert cuts(None) == [("origin/claude/cut", ("0.4.0",))]
    assert cuts(RemoteHeads(asked=True, failed="no network")) == cuts(None)
    assert cuts(listed) == []

    git(work, "branch", "claude/cut", "origin/claude/cut")
    assert cuts(listed) == [("claude/cut", ("0.4.0",))]


# --- the default branch's newer copy of an item (PL-Y48N) --------------------


def _item_document(identifier: str, status: str, note: str = "") -> str:
    return f"---\nid: {identifier}\ntitle: {identifier}\nstatus: {status}\n---\n\nx\n{note}"


def test_base_copies_reads_the_bases_copy_of_each_item_it_moved_after_the_fork(
    tmp_path: Path,
) -> None:
    """`PL-Y48N`: which copy is newer is read off the fork, one item at a time.

    A branch behind `main`, where `main` closed one item the branch never
    touched, closed another the branch had edited, blocked a third the branch
    had edited, and retitled and closed a fourth; the branch edited a fifth,
    and `main` blocked a sixth that the working tree has edited without
    committing. Only the base's side counts as moved, the working tree's
    uncommitted edit counts as the checkout's own, and a checkout's own edit
    stands everywhere except over a closure, which `holdings` releases every
    claim on whatever the branch's copy says.
    """
    repo = _Repo(tmp_path / "repo")
    items = repo.root / "docs" / "items"
    items.mkdir(parents=True)

    def write(name: str, status: str, note: str = "") -> None:
        (items / name).write_text(_item_document(name[:7], status, note), encoding="utf-8")

    for name in (
        "PL-B1B1-a.md",
        "PL-C2C2-b.md",
        "PL-D3D3-c.md",
        "PL-F4F4-d.md",
        "PL-G5G5-e.md",
        "PL-H6H6-old.md",
    ):
        write(name, "ready")
    repo.commit("seed")
    repo.git("checkout", "-qb", "work")
    for name in ("PL-C2C2-b.md", "PL-D3D3-c.md", "PL-F4F4-d.md"):
        write(name, "ready", "a note from the branch\n")
    repo.commit("PL-C2C2: notes")
    repo.git("checkout", "-q", "main")
    write("PL-B1B1-a.md", "done")
    write("PL-D3D3-c.md", "done")
    write("PL-F4F4-d.md", "blocked")
    write("PL-G5G5-e.md", "blocked")
    (items / "PL-H6H6-old.md").unlink()
    write("PL-H6H6-new.md", "done")
    repo.commit("PL-B1B1: close-outs landing")
    repo.git("checkout", "-q", "work")
    write("PL-G5G5-e.md", "ready", "not committed yet\n")

    copies = base_copies(repo.root, "main", items_dir="docs/items")

    assert not copies.declined
    assert sorted(copies.copies) == ["PL-B1B1", "PL-D3D3", "PL-F4F4", "PL-G5G5", "PL-H6H6"]
    decided = {
        key: (copy.status, copy.changed_here, copy.supersedes("ready"))
        for key, copy in copies.copies.items()
    }
    assert decided == {
        "PL-B1B1": ("done", False, True),
        "PL-D3D3": ("done", True, True),
        "PL-F4F4": ("blocked", True, False),
        "PL-G5G5": ("blocked", True, False),
        "PL-H6H6": ("done", False, True),
    }
    retitled = copies.of("pl-h6h6")
    assert retitled is not None and retitled.path == "docs/items/PL-H6H6-new.md"
    assert "status: done" in retitled.text
    # A closure in this checkout's own copy stands: the base's is not newer there.
    closed = copies.of("PL-D3D3")
    assert closed is not None and not closed.supersedes("dropped")

    narrowed = base_copies(repo.root, "main", items_dir="docs/items", keys=["PL-B1B1"])
    assert list(narrowed.copies) == ["PL-B1B1"]

    repo.git("stash", "-q")
    repo.git("checkout", "-q", "main")
    assert base_copies(repo.root, "main", items_dir="docs/items").copies == {}


# --- one reading of each repeated predicate (PL-PVW2) ---------------------------


def test_pull_request_number_reads_both_subject_shapes() -> None:
    """Both of GitHub's shapes give the number, and say which shape gave it (`PL-YYDT`).

    `Landing.pull_request` read the squash shape alone and gave None to the 99
    `Merge pull request #N from` subjects on `main`, while `FilingCommit` gave N.
    """
    merge = "Merge pull request #71 from owner/branch"
    squash = "PL-6P0F: generator_check reads a subject's leading ids (#1069)"
    assert subject_pull_request(merge) == SubjectPullRequest(71, squash=False)
    assert subject_pull_request(squash) == SubjectPullRequest(1069, squash=True)
    assert subject_pull_request(f"  {squash}  ") == SubjectPullRequest(1069, squash=True)
    assert subject_pull_request("PL-6P0F: a direct push names no pull request") is None
    assert subject_pull_request("PL-6P0F: (#12) mid-subject is not a squash") is None
    # A number GitHub never gives is read as `model.pr_number` reads one (`PL-JT7Y`).
    assert subject_pull_request("PL-6P0F: a zero-padded number (#07)") is None
    assert subject_pull_request("Merge pull request #0 from owner/branch") is None
    for subject, number in ((merge, 71), (squash, 1069)):
        assert Landing("abc1234", subject).pull_request == number
        assert FilingCommit("PL-B1B1", "abc1234", subject, ()).pull_request == number


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/o/r.git",
        "https://github.com/o/r",
        "https://github.com/o/r.git/",
        "https://GitHub.com/o/r",
        "https://x-access-token:abc@github.com/o/r.git",
        "git@github.com:o/r.git",
        "github.com:o/r",
        "ssh://git@github.com/o/r.git",
        "ssh://git@github.com:22/o/r.git",
        "  https://github.com/o/r.git\n",
    ],
)
def test_github_slug_reads_every_shape_the_parsers_disagreed_on(url: str) -> None:
    """A token, a port, a trailing slash and scp form all fall away to `o/r` (`PL-2TV9`)."""
    assert github_slug(url) == "o/r"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://gitlab.com/o/r.git",
        "https://github.com.evil.example/o/r.git",
        "https://github.com/o",
        "https://github.com/o/r/pulls",
        "/srv/mirrors/bare.git",
        "file:///srv/mirrors/o/r.git",
        "http://proxy@127.0.0.1:8080/git/o/r",
    ],
)
def test_github_slug_declines_what_is_not_one_github_repository(url: str) -> None:
    """Anything but exactly `owner/name` on github.com is None, never a guess."""
    assert github_slug(url) is None


def test_github_token_prefers_gh_token_and_skips_an_empty_one() -> None:
    """`gh`'s own precedence; an empty variable counts as unset, as `or` read it before."""
    assert github_token({"GH_TOKEN": "a", "GITHUB_TOKEN": "b"}) == "a"
    assert github_token({"GH_TOKEN": "", "GITHUB_TOKEN": "b"}) == "b"
    assert github_token({"GITHUB_TOKEN": "b"}) == "b"
    assert github_token({}) is None


def test_tracked_files_raises_where_git_ran_in_a_checkout_and_did_not_list_it(
    tmp_path: Path,
) -> None:
    """`PL-J4YY`: a tree a check could not list is one it cannot vouch for.

    A `.git` git cannot read is a checkout git runs in and refuses, which is
    neither a tree that is not a checkout nor one git cannot be launched in, so
    walking it would answer for files nobody asked git about.
    """
    (tmp_path / ".git").write_text("not a gitdir\n", encoding="utf-8")
    (tmp_path / "kept.md").write_text("x\n", encoding="utf-8")

    with pytest.raises(Unlisted, match="did not answer"):
        tracked_files(tmp_path)


def test_a_list_asked_through_a_runner_that_git_does_not_answer_raises_too(tmp_path: Path) -> None:
    """`PL-52VK`: the caller's own runner is asked, and its silence is not an empty repository."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "kept.md").write_text("x\n", encoding="utf-8")

    for ask in (tracked_files, lambda root, **asked: tracked_under(root, "", ".md", **asked)):
        with pytest.raises(Unlisted, match="did not answer"):
            ask(tmp_path, runner=lambda args, root: SILENT)


def test_tracked_files_walks_a_checkout_it_could_not_list_when_told_not_to_raise(
    tmp_path: Path,
) -> None:
    """The reader that would rather over-read than raise gets the walk, `SKIP_DIRS` out."""
    (tmp_path / ".git").write_text("not a gitdir\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "kept.md").write_text("x\n", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "kept.pyc").write_bytes(b"")

    assert tracked_files(tmp_path, raise_unlisted=False) == ["docs/kept.md"]
    assert tracked_under(tmp_path, "docs", ".md", raise_unlisted=False) == [
        tmp_path / "docs" / "kept.md"
    ]


def test_head_branch_is_read_by_one_function(tmp_path: Path) -> None:
    """Which branch `HEAD` is on has one reader, `vcs.head_branch` (`PL-KL6B`).

    Seven readers asked git themselves. On a detached `HEAD` each spelt "no
    branch" its own way, and only four stripped a remote's prefix. So no other
    module in docket or the tools beside it asks `rev-parse --abbrev-ref HEAD`,
    and the one reader returns `""` on a detached `HEAD`.
    """
    top = Path(__file__).resolve().parents[3]
    sources = [*(top / "subprojects/docket/src/docket").glob("*.py"), *(top / "tools").glob("*.py")]
    askers = sorted(
        str(path.relative_to(top))
        for path in sources
        if '"--abbrev-ref", "HEAD"' in path.read_text(encoding="utf-8")
    )
    assert askers == ["subprojects/docket/src/docket/vcs.py"]

    repo = _Repo(tmp_path / "repo")
    tip = repo.commit("base", a_txt="a\n")
    assert head_branch(repo.root, _run_git) == "main"
    repo.git("checkout", "-q", "--detach", tip)
    assert head_branch(repo.root, _run_git) == ""


def test_a_branch_named_in_another_case_is_an_agent_branch() -> None:
    """`Claude/x` sits in the agent namespace to every reader (`PL-KL6B`)."""
    assert agent_branch("Claude/x")
    assert agent_branch("claude/x")
    assert not agent_branch("feature/claude")


def test_a_rebased_cut_is_dated_by_its_author_date(tmp_path: Path) -> None:
    """A cut's date is the author date, which a rebase leaves alone (`PL-KL6B`).

    `cuts_in_flight` read the committer date and `claims.holdings` the author
    date, so the two dated a rebased cut differently.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("base", a_txt="a\n")
    (repo.root / "docs" / "releases").mkdir(parents=True)
    (repo.root / "docs" / "releases" / "v1.2.3.md").write_text("notes\n", encoding="utf-8")
    repo.git("add", "-A")
    subprocess.run(
        ["git", "commit", "-qm", "cut"],
        cwd=repo.root,
        check=True,
        env={
            **os.environ,
            "GIT_AUTHOR_DATE": "2026-01-01T12:00:00Z",
            "GIT_COMMITTER_DATE": "2026-02-01T12:00:00Z",
        },
    )
    written = cut_written("main", "docs/releases/", "1.2.3", repo.root, _run_git)
    assert written.commit == repo.git("rev-parse", "HEAD")
    assert written.at == datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert _cut_date("main", "docs/releases", "1.2.3", repo.root, _run_git) == date(2026, 1, 1)


def test_an_item_file_git_would_quote_is_read_by_its_path(tmp_path: Path) -> None:
    """`PL-4YDJ`: the one listing of a ref's item files names each by its real path.

    Without `-z` git listed `PL-BCDF-café.md` as
    `"docs/items/PL-BCDF-caf\\303\\251.md"`. The id was still found, so
    nothing looked wrong, but the path it mapped to names no file, and the
    `git show` that follows it reads nothing.
    """
    repo = _Repo(tmp_path / "repo")
    (repo.root / "docs" / "items").mkdir(parents=True)
    (repo.root / "docs" / "items" / "PL-BCDF-caf\u00e9.md").write_text("a\n", encoding="utf-8")
    (repo.root / "docs" / "items" / "PL-GHJK-plain.md").write_text("b\n", encoding="utf-8")
    repo.commit("PL-BCDF, PL-GHJK: capture")

    assert _items_at("HEAD", repo.root, "docs/items", _run_git) == {
        "PL-BCDF": "docs/items/PL-BCDF-caf\u00e9.md",
        "PL-GHJK": "docs/items/PL-GHJK-plain.md",
    }


def test_a_non_ascii_path_is_read_as_git_wrote_it(tmp_path: Path) -> None:
    """`PL-JTCQ`: the walk `orphaned` classifies commits by names each path as written.

    A commit touching only `src/café.py`, a path the base holds, took nothing
    the base lacks. Read without `-z`, the path arrived quoted, matched neither
    set, and the commit went unclassified.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("base", seed_txt="seed\n")
    base = repo.git("rev-parse", "HEAD")
    (repo.root / "src").mkdir()
    (repo.root / "src" / "caf\u00e9.py").write_text("x = 1\n", encoding="utf-8")
    repo.commit("PL-K7QX: the work")

    left, took_one_whole = _commits_by_landing(
        "HEAD", base, frozenset({"src/caf\u00e9.py"}), frozenset(), repo.root, _run_git, Config()
    )

    assert left == ()
    assert took_one_whole


def test_a_quoted_path_loses_its_quoting_and_a_plain_one_is_kept() -> None:
    """Git's C-style quoting, as a patch header prints it under `-z` too (`PL-MR8Z`)."""
    assert unquoted_path('"b/caf\\303\\251.py"') == "b/caf\u00e9.py"
    assert unquoted_path('"a\\tb \\"c\\" d\\\\e"') == 'a\tb "c" d\\e'
    assert unquoted_path("b/plain.py") == "b/plain.py"


def test_a_backslash_before_digits_that_are_not_octal_is_read_without_raising() -> None:
    """`PL-PNGQ`: `isdigit` let the non-octal `\\189` reach `int(..., 8)`, which raised."""
    assert unquoted_path('"a\\189"') == "a189"


def test_a_log_listing_is_split_into_each_commit_and_its_fields() -> None:
    """The `-z` shape: the header ended with NUL, one newline, then each field ended with NUL."""
    listing = "\x1eaaa\0\nsrc/caf\u00e9.py\0tools/a\tb.py\0\x1ebbb\0\x1eccc\0\nREADME.md\0"

    assert logged_fields(listing) == [
        ("aaa", ("src/caf\u00e9.py", "tools/a\tb.py")),
        ("bbb", ()),
        ("ccc", ("README.md",)),
    ]


#: The flags that make git print a path in a listing, which it C-quotes
#: unless the read also asks for `-z`.
PATH_LISTING_FLAGS = frozenset(
    {"--name-only", "--name-status", "--numstat", "--raw", "--stat", "ls-tree", "ls-files"}
)


def _path_listings_without_z(path: Path) -> list[str]:
    """Each argv literal in one module that asks git for a path listing and not for `-z`."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    built: set[int] = set()
    for node in ast.walk(tree):
        # `changed_path_args` adds `-z` to whatever it is given.
        name = getattr(node, "func", None)
        if isinstance(node, ast.Call) and getattr(name, "id", getattr(name, "attr", "")) == (
            "changed_path_args"
        ):
            built.add(id(node))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.List | ast.Tuple):
            elements = node.elts
        elif isinstance(node, ast.Call) and id(node) not in built:
            elements = node.args
        else:
            continue
        words = {
            element.value
            for element in elements
            if isinstance(element, ast.Constant) and isinstance(element.value, str)
        }
        if (flags := words & PATH_LISTING_FLAGS) and "-z" not in words:
            found.append(f"{path.name}:{node.lineno} {sorted(flags)}")
    return found


def test_every_path_listing_read_in_docket_asks_for_z() -> None:
    """`PL-4YDJ`: no read in docket or the tools takes git's quoted spelling of a path.

    Without `-z` git C-quotes a path holding a byte above 0x7f, a tab, `"` or
    `\\`, and three items were each a reader that took the quoted spelling for
    the path. This refuses the next one where it is written, rather than where
    a sweep finds it. A read whose argv is built by `changed_path_args`, which
    adds `-z`, passes; a patch, which git quotes under `-z` too, is read
    through `unquoted_path` and lists no path this way.
    """
    repository = Path(__file__).resolve().parents[3]
    modules = sorted((repository / "subprojects" / "docket" / "src" / "docket").glob("*.py"))
    modules += sorted((repository / "tools").glob("*.py"))

    assert modules, "no module was found to read"
    assert [found for module in modules for found in _path_listings_without_z(module)] == []


def test_orphaned_reports_a_post_merge_commit_that_only_deletes_a_file(tmp_path: Path) -> None:
    """`PL-N80K`: the deletion is the branch's only work the base has not taken.

    The branch adds `a.txt`, which the base squash-merges, and then pushes a
    commit that deletes `old.txt` and changes nothing else. The content split
    is then all landed, so the branch read as taken whole and was never asked
    about.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="old\n", b_txt="b\n")
    repo.git("checkout", "-qb", "claude/work")
    repo.commit("PL-0001: the work", a_txt="a\n")
    repo.git("checkout", "-q", "main")
    repo.git("merge", "-q", "--squash", "claude/work")
    repo.git("commit", "-qm", "PL-0001: the work (#1)")
    repo.git("checkout", "-q", "claude/work")
    repo.git("rm", "-q", "old.txt")
    repo.git("commit", "-qm", "PL-0001: retire old.txt after the merge")
    lost = repo.git("rev-parse", "HEAD").strip()
    repo.git("checkout", "-q", "main")

    report = orphaned(repo.root)

    assert report.known, report.declined
    [branch] = report.branches
    assert [commit.commit for commit in branch.commits] == [lost]
    assert set(branch.outstanding) == {"old.txt"}


def _branch_that_adds_and_deletes(tmp_path: Path) -> _Repo:
    """A base holding `old.txt`, and `claude/work`, which adds `a.txt` and deletes `old.txt`."""
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="old\n", b_txt="b\n")
    repo.git("checkout", "-qb", "claude/work")
    repo.commit("PL-0001: the work", a_txt="a\n")
    repo.git("rm", "-q", "old.txt")
    repo.git("commit", "-qm", "PL-0001: retire old.txt")
    repo.git("checkout", "-q", "main")
    return repo


def test_a_ref_whose_deletion_the_base_never_took_is_not_taken_whole(tmp_path: Path) -> None:
    """`PL-80SM`: an edit the base holds does not carry a deletion the base never took.

    The base writes the branch's `a.txt` by another route and keeps `old.txt`.
    `taken_whole`, which `claims` asks of a claim's commits, read the content
    split alone and called the branch taken. `_unlanded_refs` called the same
    branch unlanded.
    """
    repo = _branch_that_adds_and_deletes(tmp_path)
    repo.commit("PL-0002: the same a.txt, by another route (#2)", a_txt="a\n")

    landings = _Landings("main", repo.root, _run_git)
    refs = _unlanded_refs("main", repo.root, _run_git, include_remote=False)

    assert landings.landing("claude/work") == _LandingSplit(landed=("a.txt",), kept=("old.txt",))
    assert not landings.taken_whole("claude/work")
    assert (refs.unlanded, refs.taken) == (["claude/work"], [])


def test_a_deletion_the_base_took_stays_landed_after_the_path_is_written_again(
    tmp_path: Path,
) -> None:
    """`PL-HXYJ`: a merged deletion is read from what the base did since the fork.

    The base squash-merges the branch and later writes a new `old.txt`. Read
    from the base's tip, the deletion was outstanding again. The merged branch
    then read as unlanded, and `orphaned` reported the deletion as work left
    behind.
    """
    repo = _branch_that_adds_and_deletes(tmp_path)
    repo.git("merge", "-q", "--squash", "claude/work")
    repo.git("commit", "-qm", "PL-0001: the work (#1)")
    repo.commit("PL-0002: a new old.txt (#2)", old_txt="new\n")

    found = _Landings("main", repo.root, _run_git).landing("claude/work")
    report = orphaned(repo.root)

    assert found == _LandingSplit(landed=("a.txt",), dropped=("old.txt",))
    assert found.whole
    assert report.known, report.declined
    assert not report.branches


def test_a_branch_that_only_deletes_is_taken_once_the_base_deletes_the_path(tmp_path: Path) -> None:
    """A deletion the base took is the branch's change landed, with no content beside it.

    While only content counted, a merged branch that deleted a file and wrote
    nothing read as unlanded for as long as its ref lasted.
    """
    repo = _Repo(tmp_path / "repo")
    repo.commit("seed", old_txt="old\n", b_txt="b\n")
    repo.git("checkout", "-qb", "claude/work")
    repo.git("rm", "-q", "old.txt")
    repo.git("commit", "-qm", "PL-0001: retire old.txt")
    repo.git("checkout", "-q", "main")

    before = _unlanded_refs("main", repo.root, _run_git, include_remote=False)
    repo.git("merge", "-q", "--squash", "claude/work")
    repo.git("commit", "-qm", "PL-0001: retire old.txt (#1)")
    after = _unlanded_refs("main", repo.root, _run_git, include_remote=False)

    assert (before.unlanded, before.taken) == (["claude/work"], [])
    assert (after.unlanded, after.taken) == ([], ["claude/work"])
