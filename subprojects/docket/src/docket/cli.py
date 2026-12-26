"""The command line.

Each command answers one question a session or a maintainer actually asks,
and answers it in as few lines as the answer allows. Nothing here reads the
whole store into a person's attention when a summary would do.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import replace as with_fields
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

from . import arming, claiming, done, instructions, notes, render, sessions
from .checks import (
    TIER_BANDS,
    Report,
    SettingsSource,
    analyze,
    brief_contradictions,
    stale_blocked_error,
    tier_entrances,
)
from .claims import (
    BY_STATUS,
    BY_YIELD,
    LAPSED,
    LIVE,
    RELEASING_STATUSES,
    Hold,
    Holdings,
    claimed_here,
    holdings,
    settled_branches,
    unclaimed,
)
from .concurrency import (
    ORDERING,
    SAME_AREA,
    SAME_FILE,
    Conflict,
    conflicts_for,
    observed_conflicts,
    parallel_batch,
    sequenceable,
    shared_by_path,
)
from .config import CONFIG_NAME, Config
from .config import load as load_config
from .digits import whole_number
from .duplicates import anchor, near_duplicates
from .feature_match import (
    lone_features,
    similar_features,
    suggest,
    unfeatured_matches,
    unfeatured_pairs,
)
from .feature_match import profiles as feature_profiles
from .hotspots import read as read_hotspots
from .inflow import INFLOW_FEATURE, LaneHistory, lane_history
from .inflow import analyze as analyze_inflow
from .inflow import missed as missed_inflow
from .lines import split_lines
from .model import (
    EFFORTS,
    LANE_CROSSING,
    LANE_PRODUCT,
    LANE_WORKFLOW,
    LIST_FIELDS,
    MIN_RECURRENCES,
    PRIORITIES,
    RELEASE_TRAIN,
    RESOURCES,
    SELECTABLE_LANES,
    STATUSES,
    WITHDRAWN_MARKER,
    Item,
    generator_defect_faults,
    generator_faults,
    generators_explaining,
    is_closed_status,
    is_under,
    misread_faults,
    parse_item,
    pr_number,
    recurrence_count,
    recurrences_of,
    render_item,
    split_list,
)
from .picks import picks
from .plan import (
    HELD,
    NOWHERE,
    OfferedReport,
    Standing,
    UnrankedGenerator,
    awaiting_decision,
    choose_model,
    clusters,
    features,
    gate,
    generator_defects,
    held_back_by_gate,
    is_new_work,
    longest_waiting,
    offerable,
    overlaps,
    placement_clause,
    placement_line,
    promotable,
    recommend,
    recurrence_chains,
    recurring,
    set_aside,
    step_scope,
    tier_standings,
    unranked_generators,
    unsound_generator_claims,
    waiting_since,
)
from .release import (
    NOTES_DIR,
    PATCH,
    PLANNED,
    RESERVED,
    SEMVER_GRAMMAR,
    SEMVER_RE,
    TAG_SCRIPT,
    TAG_WORKFLOW,
    Milestone,
    Readiness,
    already_released,
    below_current,
    due_milestone,
    interrupted_state,
    is_untagged,
    markdown_title,
    milestones,
    notes_by_version,
    notes_files,
    notes_name,
    notes_path,
    outstanding_roadmap_edits,
    prepare_bump,
    read_version,
    readiness,
    release_notes,
    release_offer,
    reservation,
    restate_references,
    stamp,
    tag_confirmation,
    tag_name,
    unrecorded_milestones,
    unreferenced_by_version,
)
from .roadmap import IN_SCOPE, MilestoneStates, Scope, Wave, latest_gate, milestone_states, wave
from .shell import argv
from .store import (
    as_identifier,
    find_item,
    insert_field,
    new_id,
    read_items,
    replace_field,
    rewrite_item,
    write_item,
)
from .trend import BY_DAY, BY_WEEK
from .trend import analyze as analyze_trend
from .vcs import (
    CURRENT,
    FETCHED,
    PULL_STATES,
    REMOTE,
    UNASKED,
    BaseCopies,
    BaseCopy,
    BaseRelease,
    BranchCut,
    ClosureReport,
    CutsInFlight,
    FailingPullRequests,
    FilingParents,
    FilingReport,
    FlightReport,
    GitRunner,
    NewestPullRequest,
    OrphanedReport,
    PullRequestLookup,
    RemoteHeads,
    Runner,
    SinceFiled,
    Snapshot,
    StrandedReport,
    _head_name,
    _remotes,
    base_copies,
    changed_items,
    churn,
    closed_by,
    closures_on_base,
    cut_window,
    cuts_in_flight,
    default_base,
    default_branch,
    failing_pull_requests,
    fetch_remote,
    file_revisions,
    filed_here,
    filed_with_work,
    files_in_flight,
    filing_parents,
    find_cut,
    find_root,
    gone_paths,
    head_branch,
    is_shallow,
    lost,
    merged_pull_requests,
    open_pull_requests,
    orphaned,
    records_on_base,
    ref_walk,
    released_on_base,
    remote_heads,
    resolved,
    since_filed,
    snapshot,
    stranded,
    tags,
    unresolved_base_cause,
    with_newest_pull_request,
    working_paths,
)
from .verify import GitUnanswered, Verification, changed_paths, closed_here, verify_batch

# The one thing that is true at capture, and nothing else. Empty headings for a
# session to write over were indistinguishable from headings a session had left
# empty, and a session holding the brief appended it below them rather than
# replacing them, which left a dead stub that `checks.py` then read in
# preference to the brief (queue item `PL-D188`). One line inverts that: a brief
# appended below it composes into a well-formed one, which is the operation
# sessions were performing anyway. The format itself is documented in the
# README, printed by `docket triage`, and required by `docket check` at `ready`
# - three statements of it, where the fourth was the one that misread.
CAPTURE_TEMPLATE = """**Problem.** {title}
"""


def _root(items: Path | None) -> Path:
    """The repository root the store belongs to, walked up from the store itself.

    Not the parent of the store `--items` named, which is the root only where
    the store sits one level below it. That is the layout every test in
    `test_cli.py` happened to use and not the one this project ships: `--items
    docs/items` resolved the root to `docs/`, and everything downstream took
    its answer from there. Two readings broke and neither said so (`PL-P757`).

    The queue prefix handed to the in-flight read became `items/` where `git
    log --name-only` prints `docs/items/...` from the repository root, so no
    path matched, `_annotates_only` read every commit as work and
    `_item_file_ids` read none as a file edit - the direction `PL-X3WZ`
    removed, with every item a branch had merely captured or triaged
    disappearing from `docket next`. And git was then *run* from `docs/`,
    where `ls-tree` prints paths relative to that directory while
    `<rev>:<path>` is always resolved from the repository root - so every
    `git show` this module makes found nothing, `stranded` printed each
    finding as `(title unreadable)`, and `vcs._standing`, handed empty texts,
    fell through to its report-it direction for every item on every branch.
    Exit zero throughout, which is what makes the derivation worth stating in
    one place rather than twenty.

    A store in no checkout at all keeps the old answer, its parent. There is
    no repository to walk up to, nothing git is asked can be answered, and the
    only reader left is `load_config`, whose file sits beside the store rather
    than inside it.
    """
    if items is None:
        return find_root()
    found = find_root(items)
    # `find_root` falls back to its own starting point, so a returned path with
    # no `.git` in it means the walk found no checkout rather than that the
    # store is one.
    return found if (found / ".git").exists() else items.resolve().parent


def _tracked(root: Path, directory: Path) -> str:
    """The queue directory beneath the repository root, as git spells it.

    Taken from the store the invocation resolved - `--items` wins over the
    setting, because a command pointed at one queue must not be answered about
    another. The in-flight read decides whether a commit was recording an
    item or working on it by whether its whole diff sits in this directory, so
    the wrong directory here reads every commit as work. That is not
    hypothetical: it is what `--items docs/items` did, from a root taken as the
    store's parent, until `PL-P757`.

    A store git cannot address comes back as the empty prefix, which no path
    git prints can match, so every commit keeps its claim. Two cases take that
    one value: a store outside the repository, and the repository root itself,
    which `relative_to` answers with `.` - a prefix no path begins with, and
    one a membership test reads as the opposite of the empty prefix
    (`PL-3T2Q`). Keeping a claim is the direction the flight reading prefers:
    an item wrongly left marked is picked around, an item wrongly unmarked is
    two sessions on one piece of work. The readers that cannot ask git about
    such a store at all - `_stranded` and `record` - test this value rather
    than deriving their own.
    """
    try:
        prefix = directory.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return ""
    return "" if prefix == "." else prefix


def _settings_source(root: Path) -> SettingsSource:
    """Which `docket.toml` governed this run, named the way its reader would type it.

    The `root` is the caller's, so this follows `_root` wherever it goes
    rather than deriving the answer a second time - which is the property that
    matters, since the bug worth catching here is root resolution moving
    (`PL-P757`). What it adds is the half `load_config` cannot report:
    it returns a `Config` and not where it came from, and a `Config` holding
    library defaults is indistinguishable from a project that wrote those
    values down. `checks._note_settings` and `render.format_settings` say
    what the answer is for.

    Made relative to the working directory where it can be, because the reader
    is being shown a path to go and look at and an absolute one from a
    temporary directory is noise. Absolute where the store is somewhere else
    entirely, which is the case that most needs saying.
    """
    path = root / CONFIG_NAME
    found = path.is_file()
    try:
        path = path.relative_to(Path.cwd())
    except ValueError:
        pass
    return SettingsSource(path=path, found=found)


#: What a branch-detection command prints under `--no-git`, and the whole of
#: its answer: nothing was asked, so there is nothing to report.
NO_GIT = "branch detection is off (`--no-git`), so nothing was read"


@dataclass(eq=False)
class Invocation:
    """What one command resolved once, and every read beneath it shares.

    Five facets of one question - which repository, which store, under which
    settings, as git spells the store, and through which runner if any - were
    each derived per call site until this existed, and each fix centralised
    one facet and left the next to drift: the root from the store's parent
    (`PL-P757`), the reads behind a count from the settings (`PL-T441`,
    `PL-WF3X`), a second runner losing the memo (`PL-M6FY`), `.` for the empty
    prefix (`PL-3T2Q`), and a `--no-git` that stopped some reads and not
    others (`PL-NGBM`). A call site takes the answer from here rather than
    deriving one, and `test_no_git_stops_every_git_read` and
    `test_every_git_read_in_the_cli_takes_the_invocations_runner` fail any
    that goes round it.

    **`--no-git` is `git` being `None`, and nothing else is.** A read site
    takes `git` and returns its declined or empty form where there is none, so
    the flag cannot hold at one site and lapse at the next. Every read in `vcs`
    takes a `runner` and builds a plain one where it is handed none, so the
    runner has to be threaded rather than trusted to arrive.

    Kept on the namespace, as `FlightReport` was before it (`PL-PMT7`):
    `argparse` builds a fresh one per parse, so the lifetime is the command's
    and nothing has to be remembered to reset. That lifetime is what makes the
    runner's memo safe - `cmd_branch` fetches in-process - and what lets
    `main` close its `cat-file` batch. `snapshot`, `holdings` and `flight` are
    three of the four fields written after construction, by `_snapshot`,
    `_holdings` and `_flight`, once each - and in that order, because a hold is
    read from refs the snapshot has already fetched and dated (`PL-XBV4`).
    `base_copies` is the fourth, by `_base_copies`, and it too is read against
    the snapshot's refs, for the commands that answer from an item's newer
    copy on the default branch (`PL-Y48N`). `read_store` is set by `_load`
    once the store has yielded an item, so that `main` can say what it was
    read under after the command has answered (`_say_settings`).

    The store itself is not held here: `_load` reads it on every call, because
    `set`, `new` and `withdraw` write between reads.
    """

    root: Path
    directory: Path
    config: Config
    tracked: str
    settings: SettingsSource
    git: GitRunner | None
    snapshot: Snapshot | None = None
    holdings: Holdings | None = None
    flight: FlightReport | None = None
    base_copies: BaseCopies | None = None
    read_store: bool = False


#: Where the command's invocation is kept, for the lifetime `Invocation` gives.
_INVOCATION_ATTR = "_resolved_invocation"


def _invocation(args: argparse.Namespace) -> Invocation:
    """The command's one invocation, resolved on first use and shared after it."""
    cached: Invocation | None = getattr(args, _INVOCATION_ATTR, None)
    if cached is not None:
        return cached
    root = _root(args.items)
    config = load_config(root)
    directory = args.items or (root / config.items_dir)
    made = Invocation(
        root=root,
        directory=directory,
        config=config,
        tracked=_tracked(root, directory),
        settings=_settings_source(root),
        git=None if args.no_git else GitRunner(),
    )
    setattr(args, _INVOCATION_ATTR, made)
    return made


def _load(args: argparse.Namespace) -> tuple[Path, list[Item], Config]:
    """Resolve the store and the settings that govern it.

    Settings come from the root of the repository holding the store, not from
    wherever the command was run. Pointing `--items` at another project's
    queue and silently applying this project's policy to it would be wrong in
    exactly the way that is hard to notice - the answers look right and are
    governed by the wrong rules.

    `_root` is what finds that root, and until `PL-P757` this said "beside the
    store" and meant it: the root was the store's parent, so `--items
    docs/items` looked for `docket.toml` in `docs/` and, finding none, ran
    this project's own queue on the package defaults - no `known_classes`, no
    `workflow_paths`, no `protected_paths`, `top_band_limit` at 5 rather than
    12. The rule was always "the project that owns the store decides", and
    one level down is the only depth at which the store's parent says that.

    The store is read fresh on every call and everything else is the
    invocation's, resolved once. An item read from it is also what makes the
    command one whose answer the settings governed, so that is recorded here,
    where every such command passes, rather than at each of them
    (`PL-N0MH`). A store that held none had nothing judged under any policy,
    and the digest of one stays silent, as a session start must.
    """
    inv = _invocation(args)
    items = read_items(inv.directory)
    if items:
        inv.read_store = True
    return inv.directory, items, inv.config


def _flight(args: argparse.Namespace) -> FlightReport:
    """What is in flight, and which refs this checkout could not read to find out.

    The whole report rather than its ids, because every command below ranks or
    marks against the ids and none of them can see the refs that went unread.
    Handing them a set would present a partial reading as a complete one - a
    session told an item is startable when one unread ref might be carrying it
    - which is the collapse `FlightReport` exists to prevent.

    **Answered by `claims.holdings`, not inferred** (`PL-N162`). An item is in
    flight where a branch holds a live claim on it, a live status disposition,
    or its name; `Holdings.flight` returns the `FlightReport` the inferred
    read did, so no reader below changed. What a commit subject says is
    attribution and holds nothing: `PL-CH3Z` deleted the old rule that read
    one on a commit made before the record.

    The root is resolved from the store, exactly as `_load` resolves it. Asking
    git about the repository this command happens to be *run* in, while
    answering about a queue somewhere else, is the same wrong-project error
    `_load` guards against and is harder to see: the branches come back looking
    perfectly plausible.

    **Computed once per invocation, and cached on it for that reason**
    (`PL-PMT7`). `cmd_next` and `cmd_digest` each asked twice - once through
    `_offered`, once directly - and every ask shells out to git per branch
    ref. Measured on a four-core container, `next` issued 26 git subprocesses
    where `flight` and `status` issued 13, and roughly 180 ms of its ~460 ms
    was the repeated work.

    Correctness is what keeps the cache on the invocation rather than in a
    module global or an `lru_cache`. One process must give one answer, and
    that answer must not outlive the command: a long-running caller ranking
    against a stale view of what is in flight would hand a session an item
    another session is holding, which is the collision this whole read exists
    to prevent. `FlightReport` is frozen, so a caller cannot edit what the
    next one reads.
    """
    inv = _invocation(args)
    if inv.flight is not None:
        return inv.flight
    report = FlightReport() if inv.git is None else _holdings(args).flight()
    inv.flight = report
    return report


def _holdings(args: argparse.Namespace) -> Holdings:
    """Who holds each item, as the claims on the unlanded refs record it (`PL-MB2W`).

    `_flight` is this in `FlightReport`'s shape; `show` and `flight` read it
    whole, for the kind and state of each hold that shape has no room for.
    Cached on the invocation for `_flight`'s reason, and judged at `_now`, so
    `--now` and `--today` date every lease in one run the way they date every
    age. Under `--no-git` nothing is asked and nothing is held.
    """
    inv = _invocation(args)
    if inv.holdings is not None:
        return inv.holdings
    # The refs are fetched and dated before a hold is read from them, so the
    # holds and the refs line beneath them describe one moment - and the
    # remote's branch list taken with that fetch keeps a tracking ref for a
    # branch it deleted from holding anything (`PL-MT3R`).
    heads = _snapshot(args).heads
    now = _now(args)
    found = (
        Holdings(now=now)
        if inv.git is None
        else holdings(inv.root, now=now, items_dir=inv.tracked, remote=heads, runner=inv.git)
    )
    inv.holdings = found
    return found


def _elsewhere(args: argparse.Namespace, flight: FlightReport) -> FlightReport:
    """`flight` with the reader's own branch left out of `editing` (`PL-1X2C`).

    `FlightReport.editing` measures every ref that wrote an item's file, the
    checked-out one included. A command answering the reader has no news in its
    own branch, and naming it reads as somebody else being there, so `show` and
    `triage` ask this instead. `Holdings.head` names that branch the way
    `QueueEdit.name` does, from the read `_flight` made; where `HEAD` is
    detached it is empty and nothing is left out.
    """
    head = _holdings(args).head
    return with_fields(flight, editing=tuple(e for e in flight.editing if e.name != head))


def _snapshot(args: argparse.Namespace, *, refresh: bool = True) -> Snapshot:
    """The moment this command answers from, fetched once and shared beneath it (`PL-XBV4`).

    Every read command assembled its own picture: `branch` and `stranded`
    fetched and the rest did not, a failed fetch was discarded, and none said
    which moment its refs were from. This is the one place a read command
    goes to the network, and it goes there once: the first reader - a hold, a
    branch position, a stranded item - fetches unless `--no-fetch` said not
    to, and every later reader in the same invocation gets the same answer.
    Cached on the invocation for `_flight`'s reason: one process, one moment.

    A fetch that answered is followed by one listing of the remote's branches
    (`PL-MT3R`), which no fetch here can give: it never prunes, so a branch
    the remote deleted keeps its tracking ref, and the listing is how a
    reader tells the two apart. No fetch, no listing - under `--no-fetch`, a
    fetch that failed, or `refresh=False`, the refs are read as they are.

    `refresh=False` is `check`'s: it validates the store, runs in CI and in
    every `make check`, and its one ref read is the in-flight exclusion behind
    an advisory, so it reads the refs as they are and is the one read command
    that does not say so - `NO_FETCH_COMMANDS` in the tests
    holds that exemption by name. It takes effect only where this is the first
    ask; a snapshot already made is what it is.

    Under `--no-git` nothing is asked, nothing is dated, and the refs line
    stays silent, as `NO_GIT` has already said.
    """
    inv = _invocation(args)
    if inv.snapshot is not None:
        return inv.snapshot
    if inv.git is None:
        made = Snapshot(fetch=UNASKED)
    else:
        fetch = None if args.no_fetch or not refresh else fetch_remote(inv.root, runner=inv.git)
        heads = (
            remote_heads(inv.root, runner=inv.git)
            if fetch is not None and fetch.outcome == FETCHED
            else None
        )
        made = snapshot(inv.root, now=_now(args), fetch=fetch, heads=heads, runner=inv.git)
    inv.snapshot = made
    return made


def _base_copies(args: argparse.Namespace) -> BaseCopies:
    """The default branch's copy of each item it changed after this checkout forked (`PL-Y48N`).

    Read against the snapshot's refs, so the copies are from the moment the
    holds are, and only where the snapshot places the working tree behind the
    base: a current one has nothing newer to read, and pays nothing. Cached on
    the invocation for `_snapshot`'s reason. Nothing is asked under `--no-git`,
    or where no comparison exists - a detached `HEAD`, no base to compare
    with - and the working tree answers as it always has. A position that
    exists and could not be read is carried as `declined`, since the working
    tree then answers without anybody knowing whether it is behind.
    """
    inv = _invocation(args)
    if inv.base_copies is not None:
        return inv.base_copies
    state = _snapshot(args).branch
    if inv.git is None or not inv.tracked:
        made = BaseCopies()
    elif state.declined:
        made = BaseCopies(base=state.base, declined="" if state.absent else state.declined)
    elif not state.behind:
        made = BaseCopies(base=state.base)
    else:
        made = base_copies(inv.root, state.base, items_dir=inv.tracked, runner=inv.git)
    inv.base_copies = made
    return made


def _from_base(
    args: argparse.Namespace, items: list[Item]
) -> tuple[list[Item], dict[str, tuple[Item, BaseCopy]]]:
    """`items` with the default branch's copy in place of each one it supersedes.

    Beside them, what each replaced, by id: the working tree's copy and the
    base's, which each read command names so that an answer taken from a copy
    the working tree does not hold says so (`PL-Y48N`). Read commands only,
    and only through `_load_to_read` - a command writing the store must never
    write the base's copy over the working tree's, which is a merge nobody
    asked for.
    """
    copies = _base_copies(args)
    # A partial read answers from the working tree alone, which is what
    # `_base_unread_line` then says: a copy half-read can take a branch's own
    # edit for the base's, and a line saying so could not say which.
    if not copies.copies or copies.declined:
        return items, {}
    answered: list[Item] = []
    replaced: dict[str, tuple[Item, BaseCopy]] = {}
    for item in items:
        copy = copies.of(item.identifier)
        if copy is None or not copy.supersedes(item.status):
            answered.append(item)
            continue
        answered.append(parse_item(copy.text, copy.path.rsplit("/", 1)[-1]))
        replaced[item.identifier] = (item, copy)
    return answered, replaced


def _load_to_read(
    args: argparse.Namespace,
) -> tuple[list[Item], Config, dict[str, tuple[Item, BaseCopy]]]:
    """The store as a read command answers from it, with what the base's copies replaced.

    This is `_load` followed by `_from_base`, so every read command answers from
    the same copy of each item (`PL-KS01`). Before this, `next`, `show` and
    `picks` read the default branch's newer copy, while the digest, `list`,
    `status` and `concurrent` read the working tree's. Behind `origin/main`,
    the digest's `Top:` line could then name an item that `next` no longer
    offered. A read command calls this rather than `_load`, and prints
    `_say_read_from_base` with its answer. A command that validates or writes
    the store calls `_load`, because it must see the working tree's files.

    An empty store asks git nothing, so the digest of a project with no queue
    stays silent and pays nothing, as it did before.
    """
    _, items, config = _load(args)
    if not items:
        return items, config, {}
    answered, replaced = _from_base(args, items)
    return answered, config, replaced


def _commits(count: int) -> str:
    """`count` commits, in the singular where there is one."""
    return f"{count} commit{'' if count == 1 else 's'}"


def _base_unread_line(args: argparse.Namespace) -> str:
    """Why the default branch's newer copies could not be read, or nothing where they were."""
    copies = _base_copies(args)
    if not copies.declined:
        return ""
    return (
        f"Whether {copies.base} holds a newer copy of these items could not be read"
        f" - {copies.declined} - so they were read from the working tree alone."
    )


def _say_read_from_base(
    args: argparse.Namespace, replaced: dict[str, tuple[Item, BaseCopy]]
) -> None:
    """Say that a read command answered from the default branch's copy, naming what closed there.

    Counted where the status moved, and named where it moved to closed: a
    closure is what the working tree's copy would have offered, and a triage
    pass on the base moves twenty statuses at once, which a line naming each
    one buries (measured 2026-09-26, one commit behind `origin/main`). A copy
    that moved only another field is simply the newer one. Silent where no
    status moved, so the line prints only when another session has moved an
    item this working tree has not caught up with.
    """
    if line := _base_unread_line(args):
        print(line)
    moved = [(item, copy) for item, copy in replaced.values() if copy.status != item.status]
    if not moved:
        return
    base = _base_copies(args).base
    behind = _snapshot(args).branch.behind
    closed = [
        f"{item.identifier} (`{copy.status}`)"
        for item, copy in moved
        if is_closed_status(copy.status)
    ]
    if len(moved) == 1:
        said = "1 item has changed status since; its copy was read from there"
        shut = f", and it is closed: {closed[0]}" if closed else ""
    else:
        said = f"{len(moved)} items have changed status since; their copies were read from there"
        verb = "is" if len(closed) == 1 else "are"
        shut = f", and {len(closed)} {verb} closed: {', '.join(closed)}" if closed else ""
    print(
        f"This working tree is {_commits(behind)} behind {base}, where {said}{shut}. "
        "`bin/docket branch` says how to bring it in."
    )


def _read_from_base_line(args: argparse.Namespace, item: Item, copy: BaseCopy) -> str:
    """`show`'s line for an item answered from the default branch's copy (`PL-Y48N`)."""
    base = _base_copies(args).base
    behind = _commits(_snapshot(args).branch.behind)
    if copy.changed_here:
        return (
            f"  read from {base}, which has closed it: this branch changed it too and has it"
            f" `{item.status}`, {behind} behind - a claim on it is released as soon as it is"
            f" written, and `bin/docket branch` says how to bring {base} in"
        )
    return (
        f"  read from {base}, whose copy is newer: this working tree has it `{item.status}`"
        f" and is {behind} behind - `bin/docket branch` says how to bring {base} in"
    )


def _refs_line(args: argparse.Namespace) -> str:
    """What this command's refs rest on, or nothing where they rest on its own fetch."""
    return render.format_snapshot(_snapshot(args), _now(args))


def _say_snapshot(args: argparse.Namespace) -> None:
    """Print the refs line, for every command that answered from the refs.

    Nothing where the command fetched and the remote answered: the fresh
    answer is the default and needs no caveat. Otherwise one line saying what
    the refs rest on - the last fetch and when, a fetch that failed, a clone
    nothing has fetched since, a branch list the remote would not give
    (`PL-MT3R`) - so a stale answer never reads as a fresh one.
    """
    if line := _refs_line(args):
        print(line)


def _say_settings(args: argparse.Namespace) -> None:
    """Say that library defaults governed the answer, for every command that read the store.

    Called once, from `main`, after the command has answered, rather than by
    each command: 23 of them read the store, several through more than one
    return, and a line each one had to remember is the per-call-site drift
    `Invocation` exists to end. At the foot, beside the refs line, since both
    say what bounds the answer rather than being any of it.

    `check` is left out because its report already names the settings, found
    or not, on its second line (`checks._note_settings`). So is a command that
    loaded no item - `branch`, `claim`, `yield` and `arm` never load the
    store, and an empty store holds none - since nothing in its answer was
    judged under the settings. `render.format_settings` says why the found
    case prints nothing here.
    """
    inv: Invocation | None = getattr(args, _INVOCATION_ATTR, None)
    if inv is None or not inv.read_store or args.func is cmd_check:
        return
    if line := render.format_settings(inv.settings):
        print(line)


def _say_unread(args: argparse.Namespace, flight: FlightReport) -> None:
    """Print the partial-answer lines, for the commands that render their own output.

    `list`, `status`, `delegable` and the digest get the unread line from the
    renderer that builds the rest of their answer; `next` and `concurrent`
    assemble theirs here, so they say it here. One sentence either way - it is
    `render` that owns the wording. The refs line follows it for the same
    reason: both say what bounds the answer, and neither is the answer.
    """
    if line := render.format_unread(flight):
        print(line)
    _say_snapshot(args)


def _stranded(items: Sequence[Item], args: argparse.Namespace) -> StrandedReport | None:
    """What exists only on a branch, or `None` when the question cannot be asked.

    The store is passed in rather than re-read: what this session can already
    see is exactly what must not be reported back to it, and the caller has it.

    A store git cannot address - outside the repository, or the root itself,
    both the empty prefix (`_tracked`) - is `None` rather than an answer. Git
    can only be asked about paths it tracks, and searching the wrong path would
    find no items and report every branch as stranding all of its own.

    Whether the refs the report is read against are this command's own fetch
    is the snapshot's answer, `Snapshot.fresh`, and nothing here restates it.
    Two callers used to say it for themselves and one of them said it wrong -
    the digest, run by a hook that had just fetched through `docket branch`,
    passed `False` and was right only by the hook's ordering (`PL-XBV4`) - and
    the report field they wrote it into outlived that fix unread (`PL-Z909`).
    The snapshot is still taken first, for its fetch: the report is read from
    the refs it refreshed, and the refs line printed beneath it is that
    moment's.
    """
    inv = _invocation(args)
    if inv.git is None or not inv.tracked:
        return None
    _snapshot(args)
    return stranded(
        inv.root, {item.identifier for item in items}, items_dir=inv.tracked, runner=inv.git
    )


def _carried(
    args: argparse.Namespace, inv: Invocation, refs: Collection[str]
) -> Mapping[str, int | None] | None:
    """Which of `refs` have a pull request open, or `None` where none was asked.

    Keyed by the ref as the reports spell it - `origin/claude/x` - since that
    is the spelling the rendered rows name, and valued by the pull request's
    number, `None` where the forge gave none. `None` for the whole answer is a
    forge not asked, which `render.format_stranded` and `format_orphaned` say
    rather than reading it as "none is open" (`PL-MTHC`, `PL-X3NY`). Nothing
    listed asks nothing.
    """
    lookup = _open_pull_requests(args, inv.root, inv.config)
    if lookup is None or inv.git is None or not refs:
        return None
    answer = lookup()
    if answer is None:
        return None
    remotes = _remotes(inv.root, inv.git)
    return {
        ref: answer[head] for ref in sorted(refs) if (head := _head_name(ref, remotes)) in answer
    }


def _orphaned(args: argparse.Namespace) -> OrphanedReport | None:
    """Work a branch carries that its own pull request left behind, or `None`.

    Unlike `_stranded` this needs no store *content*: the question is about
    the tree as a whole, which is the point of it. It does need to know where
    the queue sits, for the two readings that treat an item file differently
    from any other path - a landed commit that only annotates the queue is not
    evidence of a merge, and an item file whose copy here is behind the base's
    is not work left behind (`PL-MBTZ`). The invocation's `tracked` is what
    says where, so the two commands cannot disagree about it; a store git
    cannot address comes back as the empty prefix and leaves both readings at
    the default path, which is the answer for a queue git cannot be asked
    about at all. Only `--no-git` turns this off, for the same reason it turns
    the rest off - a caller that has said not to ask git must not be asked git.
    """
    inv = _invocation(args)
    if inv.git is None:
        return None
    if not inv.tracked:
        return orphaned(inv.root, runner=inv.git)
    return orphaned(inv.root, config=with_fields(inv.config, items_dir=inv.tracked), runner=inv.git)


def _complete_report(
    root: Path, items: list[Item], config: Config, args: argparse.Namespace
) -> Report:
    """The report behind a printed count, with every input asked for.

    Complete in what it *asks*, not in what comes back: a checkout that cannot
    answer still declines, and the decline travels in `report.declined` as it
    always did.

    **Why the gathering is one function and not three call sites.** `analyze`
    skips the check behind any input it was not handed, which is what lets
    `list` and `status` read the store without asking git anything. Three
    commands then print a *count* of what it found - `check`, `digest` and
    `next` - and a caller that asked less printed a smaller number with
    nothing on the line saying so. The digest asked least: it never supplied
    `closures`, so the `pr`-backfill advisories were structurally invisible to
    it and it reported 10 grooming advisories where `check` reported 19
    (`PL-VKGJ`; 3 against 5 re-measured on 2026-09-20). `next` omitted
    `milestones` as well, and under-counted the promotable-item advisory for a
    second reason.

    A count carries no qualification at the point it is read, so "the grooming
    debt is 10" and "the part of the grooming debt this caller asked about is
    10" are indistinguishable there - which is
    `.claude/rules/apparatus-standard.md`'s floor exactly: what the apparatus
    tells a session must be true, or must say what it could not read. Asking
    the same questions is the remedy rather than footnoting the answer,
    because the digest's number is what a session sizes its remaining debt
    against before it has read anything, and a footnote that fires on every
    session start is a line nobody reads.

    Gathering them here is what makes that structural rather than remembered.
    A new input added to `analyze` is added once, and every command that
    prints a count has it in the same commit; added at one call site, it
    silently reopens the gap.

    What the digest pays for it is one git read per input: measured over five
    runs of each on this repository, 2026-09-20, 279 ms added to a 947 ms
    command, of which `lost` is 119 ms, `closures_on_base` 74 ms and
    `merged_pull_requests` 45 ms, the rest under 10 ms apiece. `next` pays
    the same 274 ms on a 744 ms command. None of the reads touch the network,
    so a session start offline answers exactly as it did before, and the hook
    that prints the digest already spends 1.8 s on a fetch and a CI read.
    """
    # Where the store sits as git spells it, rather than what the settings call
    # it. Every read below resolves its paths from the repository root, and
    # `--items` may point at a store the loaded config does not name - the
    # config being read from beside the store, deliberately, so the project
    # that owns a queue is the one whose policy governs it. Handed
    # `config.items_dir`, each `git show` below then missed, no closure was
    # `landed`, no `pr` was owed, and the command reported a clean provenance
    # record for a store it never read: exit zero, a plausible count, and
    # nothing on the line saying the question went unasked (`PL-T441`). The
    # invocation answers it once for every reader, so asking it here is one
    # spelling of the question rather than a second.
    #
    # A store git cannot address comes back as the empty prefix, which git
    # rejects as a pathspec - so these reads decline and say so, which is the
    # honest answer for a queue git cannot be asked about at all.
    #
    # Under `--no-git` the git reads below are not asked at all, and
    # `analyze` reads `None` as a caller that did not ask. `check`, `digest`
    # and `next` all gather here, so all three skip the same inputs and their
    # counts still agree (`PL-NGBM`).
    inv = _invocation(args)
    git = inv.git
    tracked = inv.tracked
    unreferenced, unread_notes = unreferenced_by_version(root)
    # Only the closures in question are asked about, because each costs a
    # `git show`: a done item recording no `pr`, judged once its closure
    # stands on the default base, and a done item this checkout changed,
    # whose closure may be in flight carrying the number of a pull request
    # the base has not merged (`PL-HMZZ`).
    closures = None if git is None else _closures_in_question(root, items, tracked, git)
    return analyze(
        items,
        args.today or date.today(),
        config,
        # Asked of what has merged rather than of the store, so it needs a
        # history to read. `None` comes back from a checkout too shallow to be
        # trusted, and the provenance check is skipped rather than run against
        # a truncated one.
        history=None if git is None else merged_pull_requests(root, runner=git),
        offered=_offered(root, items, config, args),
        milestones=_milestones(root, config),
        closures=closures,
        # What each item this checkout closes records to show its work, read
        # once, here, and never after the closure has merged (`PL-FN11`).
        closing=(
            None
            if closures is None or not closures.known
            else done.read_closing(
                root,
                [i for i in items if i.status == "done" and i.identifier in closures.unlanded],
                runner=git,
            )
        ),
        # The same `git show`, asked of the other half of a closure: not "has
        # this landed" but "does it still record the command that proved it".
        # Every closed item is offered and the reader narrows to the ones this
        # checkout changed, which is usually none - a diff rather than a read
        # per item, so it costs what the line above already costs.
        records=(
            None
            if git is None
            else records_on_base(
                root,
                {i.identifier: i.path for i in items if i.status == "done" and i.path},
                items_dir=tracked,
                runner=git,
            )
        ),
        # Asked of the branch rather than of the default branch, and that is
        # the whole point: a squash merge makes the branch's commits ancestors
        # of nothing, so the objects proving what it carried stop being
        # reachable. Run here, on a pull request, the evidence is still intact.
        lost=None if git is None else lost(root, items_dir=tracked, runner=git),
        # Open items' declared paths only, since the advisory judges no other
        # (`PL-8JY7`). A stat per path, and a git read only where one is absent.
        gone=(
            None
            if git is None
            else gone_paths(
                root, (path for i in items if i.is_open for path in i.touches), runner=git
            )
        ),
        # Read rather than asked of git: a stamped `milestone:` is judged
        # against the version the project is actually on, and an absent
        # version file leaves the question unasked rather than answered.
        version=read_version(root / config.version_file),
        # The other half of the same record. A release writes its items'
        # stamps and its notes in one run, so the two agreeing is a fact about
        # that run having finished - and nothing compared them until an
        # interrupted one made them disagree silently (`PL-1MKQ`). One
        # directory read of about 36 small files.
        notes=notes_by_version(root),
        # The third thing those two files can disagree about, and the one that
        # nothing compared until it had been filed four separate times: a
        # bullet naming an item and no pull request, while the item records
        # one. The same directory read as above (`PL-W7WL`), and the bullets it
        # declined to read, which the report names (`PL-CL8R`).
        unreferenced=unreferenced,
        unread_notes=unread_notes,
        # The seam between those two halves. The notes are written at the cut
        # and the tag goes on the merge, so anything landing in between is
        # inside the tag's span and named in no notes - measured at 12 closing
        # pull requests across 11 of 47 tagged spans (`PL-028F`). Answerable
        # only while the cut is unmerged, which is where this runs: on the
        # release branch and on its pull request, where re-running the cut
        # still absorbs the newcomers.
        window=None if git is None else cut_window(root, items_dir=tracked, runner=git),
        # The running cross-session log, split at its `##` headings - a
        # different file from the release notes two lines up. One read of one
        # file, and only where the project names one: a project configuring no
        # `notes_file` hands `None`, which leaves the stale-thread advisory
        # unraised rather than computed against an empty parse.
        threads=notes.read(root / config.notes_file) if config.notes_file else None,
        # Whether this branch has changed that file, so the stale-thread
        # advisory meets the session writing it and no other (`PL-JYX9`).
        notes_changed=_notes_changed(root, config, git),
        # The dated lines of the instruction set, for the staleness advisory.
        # A read of about twenty small markdown files, and only where the
        # project names them: `instruction_paths` empty hands `None`, which
        # leaves the advisory unraised rather than saying nothing has aged.
        #
        # Here rather than in `make check`'s `doc_check.py`, and the placement
        # is the decision: `docket check` is what `make docket` runs, where a
        # reader is already doing hygiene and has the judgment in hand. On an
        # edit-triggered check the same line would fire at a session nowhere
        # near an instruction file, every run, until it stopped being read.
        assertions=(
            instructions.read(root, config.instruction_paths) if config.instruction_paths else None
        ),
        # The front matters that reading read no sentence of, named so the
        # report does not look complete without them (`PL-J8ML`).
        unread_instructions=instructions.unread_front_matter(root, config.instruction_paths),
        # Not read from the store at all, unlike everything above: it is which
        # policy the store was read *under*, which only the caller that
        # resolved it knows.
        settings_source=inv.settings,
    )


def cmd_check(args: argparse.Namespace) -> int:
    # The repository root, not the store beneath it: `_load` returns the item
    # directory, and the roadmap `_offered` reads sits a level above it.
    _, items, config = _load(args)
    inv = _invocation(args)
    # A validation reads the refs as they are: see `_snapshot`.
    _snapshot(args, refresh=False)
    root = inv.root
    report = _complete_report(root, items, config, args)
    print(render.format_check(report))
    return 1 if report.errors else 0


def _closures_in_question(
    root: Path, items: list[Item], tracked: str, git: GitRunner
) -> ClosureReport:
    """The closures `check` asks the base about, and what the base records for each.

    Two sets, one `git show` each, and neither is the whole store. A done item
    recording no `pr` is the one a landed closure's error is about. A done item
    this checkout changed, committed on the branch or not, is the one whose
    closure may still be in flight: `docket record N` writes the number of an
    open pull request onto it, and `_check_provenance` has to know it is
    unlanded before holding that number to what the base has merged
    (`PL-HMZZ`). Where git cannot say what changed, only the first set is
    asked, and the second is left to the provenance check's high-water mark,
    which is where it stood before.
    """
    changed = changed_items(root, default_base(root, runner=git), items_dir=tracked, runner=git)
    asked = {
        item.identifier: item.path
        for item in items
        if item.status == "done"
        and item.path
        and (not item.pr or item.identifier in changed.identifiers)
    }
    return closures_on_base(root, asked, items_dir=tracked, runner=git)


def _offered(
    root: Path, items: Sequence[Item], config: Config, args: argparse.Namespace
) -> OfferedReport:
    """The ids `next` would suggest, as the grooming advisories read them.

    Deliberately the default offering - the same limit for every caller,
    ignoring `--effort` and `--limit` - because an advisory that changed with
    the flags of the command that happened to print it would report a
    different count in `check` than in `next`, and the count is the thing a
    session is being asked to act on.

    The flight report comes back whole and its unread refs travel with the
    ids, because the ranking is only as complete as the refs behind it. `check`
    was the seventh reader of that answer and the one left out of `PL-S1P1`,
    so its advisories named an item chosen from a partial reading with nothing
    saying so. The sentence is `render`'s, the same one the other six print.
    """
    plan = _plan(root, items, config)
    flight = _flight(args)
    picks = recommend(
        list(items),
        flight.ids,
        scope=plan.scope if plan is not None else None,
        generator_paths=config.generator_paths,
        delegation=config.delegation(),
    )
    return OfferedReport(
        ids=frozenset(pick.item.identifier for pick in picks), declined=render.format_unread(flight)
    )


def cmd_list(args: argparse.Namespace) -> int:
    items, config, replaced = _load_to_read(args)
    root = _invocation(args).root
    report = analyze(
        items, args.today or date.today(), config, milestones=_milestones(root, config)
    )
    rendered = render.format_list(report, _flight(args), config.delegation())
    if rendered:
        print(rendered)
    _say_read_from_base(args, replaced)
    _say_snapshot(args)
    return 0


def _suggestion(ready: Readiness, plan: Wave | None) -> str:
    """The version `release --dry-run` suggests, with the plan folded in.

    It printed `ready.suggested_version`, the bump's arithmetic alone, as a
    "mechanical guess". A feature-classed item makes that the next minor
    number, which is nearly always the next milestone's, so the dry run
    suggested a version the cut then refuses, and sessions concluded no cut was
    due (`PL-49J8`). This reads the same `release_offer` the survey and the
    digest read, so the three cannot disagree.
    """
    offer = release_offer(ready, plan)
    if offer.kind == PATCH:
        return f"Suggested: {offer.version}. {render.patch_reason(offer)}"
    if offer.kind == RESERVED:
        return render.reserved_refusal(offer, "`docket wave` for what is due")
    if offer.kind == PLANNED:
        return (
            f"Suggested: {offer.version}, the version the roadmap names for this release. "
            f"{render.milestone_wait(offer)}"
        )
    return f"Suggested: {offer.version}."


def _plan(root: Path, items: Sequence[Item], config: Config) -> Wave | None:
    """Where the project stands on its own timeline, or `None` if that is unclear.

    The digest is emitted by a `SessionStart` hook, so this declines rather
    than raises: a project with no roadmap, or one whose roadmap has been
    edited into a shape the parser cannot read, still gets its queue. What it
    must not do is guess at a step, so an unreadable plan produces no plan
    line at all and `docket wave` is left to say what is wrong with it.
    """
    roadmap = root / config.roadmap_file
    if not roadmap.is_file():
        return None
    try:
        return wave(
            roadmap.read_text(encoding="utf-8"),
            read_version(root / config.version_file),
            frozenset(item.identifier for item in items if not item.is_open),
            frozenset(item.identifier for item in items),
            {item.identifier: item.blocked_by for item in items},
            _deferrals(items),
        )
    except (OSError, ValueError, KeyError):
        return None


def _deferrals(items: Sequence[Item]) -> dict[str, str]:
    """Each item's `deferred-from:`, by id, for the gate to read before its blockers."""
    return {item.identifier: item.deferred_from for item in items if item.deferred_from}


def _milestones(root: Path, config: Config) -> MilestoneStates | None:
    """What the roadmap says about the milestones an item may be blocked on.

    Declines exactly as `_plan` does, and for the same reason: a bare checkout
    or an unreadable roadmap must still get its queue validated. `analyze`
    turns `None` into a declined line naming the items it could not judge,
    rather than into either a pass or a failure.
    """
    roadmap = root / config.roadmap_file
    if not roadmap.is_file():
        return None
    try:
        return milestone_states(roadmap.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return None


def cmd_digest(args: argparse.Namespace) -> int:
    items, config, replaced = _load_to_read(args)
    if not items:
        return 0
    root = _invocation(args).root
    # Through `_complete_report` rather than a narrower `analyze` of its own,
    # because the two count lines below - errors, and the grooming total - are
    # read as the store's whole answer by a session that has run nothing yet.
    report = _complete_report(root, items, config, args)
    current = read_version(root / config.version_file)
    ready = readiness(items, current, config.minor_classes)
    flight = _flight(args)
    rendered = render.format_digest(
        report,
        flight,
        ready,
        _plan(root, items, config),
        _stranded(items, args),
        config.workflow_paths,
        _orphaned(args),
        _cuts(root, config, args) if ready.is_worth_cutting else None,
        generator_paths=config.generator_paths,
        delegation=config.delegation(),
        now=_now(args),
        read=_holdings(args),
        interrupted=_interrupted(root, items, current),
        focus=config.focus,
        failures=_failing_pull_requests(args, _invocation(args), flight),
    )
    if rendered:
        print(rendered)
    _say_read_from_base(args, replaced)
    _say_snapshot(args)
    if getattr(args, "profile", False):
        git = _invocation(args).git
        if git is None:
            print("git profile: nothing to profile - `--no-git` asked git nothing")
            return 0
        # The walk is asked with a plain runner, so the cost of measuring never
        # lands in what was measured; and it is asked after the digest, so the
        # digest's own output is identical whether or not `--profile` was given.
        with GitRunner(memoize=False, batch_blobs=False) as plain:
            walk = ref_walk(root, _invocation(args).tracked, runner=plain)
        print(render.format_git_profile(git.profile(walk)))
    return 0


def _interrupted(root: Path, items: list[Item], current: str) -> str:
    """The release whose cut stopped before its notes, as `cmd_release` would resume it.

    Read beside `readiness` rather than through it: `readiness` leaves the
    stamps out by contract, since a caller other than `cmd_release` is asking
    what is shippable now, so the digest and `status` read this separately
    and say why their count is short (`PL-1BS2`). The newest, as the resume
    takes it; `docket check` reports any other.
    """
    interrupted = unrecorded_milestones(items, notes_by_version(root), current)
    return interrupted[-1] if interrupted else ""


def _cuts(root: Path, config: Config, args: argparse.Namespace) -> CutsInFlight | None:
    """Which refs are mid-release, read only where the digest prints `Releasable:`.

    `status` asks it too, wherever its `Unreleased:` line would offer a version
    (`PL-53Y6`); the rest of this is the digest's own gate. Gated on
    `Readiness.is_worth_cutting` rather than run for every digest: it
    costs a walk of the unlanded refs (measured 103 ms on this repository), and
    a session shown no `Releasable:` line has nothing to be warned off. That
    gate means there is finished work to cut, whether or not a version is free
    to cut it at, so it is not the release offer: where the roadmap has
    reserved the number a bump would reach, the line offers the next patch or
    says `No release to offer`, and the walk runs either way (`PL-FT3M`,
    `PL-49J8`). It does not fetch - the digest's hook already did, and this
    must stay answerable in a checkout with no network. The remote's branch
    list it reads deleted branches out by is the snapshot's (`PL-MT3R`),
    which the command has taken before asking.

    A branch holding the release train with nothing cut yet is added beside the
    cuts (`_with_train`), so a session that has filed and claimed its release
    item stops the offer once its claim is pushed, not only once it cuts. Who
    holds it is read from `_holdings`, the walk the digest's in-flight read has
    already paid for (`PL-1WV7`); a store git addresses as the empty prefix is
    asked nothing and gets the cuts alone, since `_holdings` would pass that
    prefix straight through.
    """
    run = _invocation(args).git
    if run is None:
        return None
    base = released_on_base(root, version_file=config.version_file, notes_dir=NOTES_DIR, runner=run)
    cuts = cuts_in_flight(
        root, notes_dir=NOTES_DIR, on_base=base.notes, remote=_snapshot(args).heads, runner=run
    )
    if not _invocation(args).tracked:
        return cuts
    return _with_train(cuts, _release_train(_holdings(args), root, run))


def cmd_triage(args: argparse.Namespace) -> int:
    """Everything untriaged, with what is unset on it and what the rules require.

    Prints; decides nothing. The digest already tells every session that items
    are waiting - what it could not do is put the rules in front of the
    session at the moment it applies them.

    The flight report is read for the same reason `show` reads one, and the
    case is stronger here: `show` is what a session runs having *chosen* an
    item, while triage is the first command a session runs after a digest that
    reports the untriaged count and nothing about who is holding those items.
    Two sessions answered `PL-B0YN` and `PL-LXR3` the same afternoon and the
    merge discarded most of one answer (queue item PL-PRHN).

    It lists from the default branch's newer copy of each item, as every read
    command does, so an item another session has triaged on the base is not
    offered for a second answer (`PL-4T32`). `set` still writes the working
    tree's copy, and the line `_say_read_from_base` prints says to bring the
    base in first.
    """
    items, config, replaced = _load_to_read(args)
    report = analyze(items, args.today or date.today(), config)
    flight = _elsewhere(args, _flight(args))
    print(render.format_triage(report, config, flight, _filed(args, report.untriaged)))
    _say_read_from_base(args, replaced)
    _say_snapshot(args)
    return 0


def _filed(args: argparse.Namespace, untriaged: list[Item]) -> FilingReport:
    """Which of these items were filed by a commit that also changed code.

    Asked only here. The mark answers "was this worked when it was filed?",
    which is a question only a triage pass has, and the read is scoped to the
    items that pass is about to print rather than to the store (`PL-SWP3`).
    """
    inv = _invocation(args)
    if inv.git is None or not untriaged:
        return FilingReport()
    return filed_with_work(
        frozenset(item.identifier for item in untriaged),
        inv.root,
        prefix=inv.tracked,
        runner=inv.git,
    )


def cmd_new(args: argparse.Namespace) -> int:
    """Capture one or more ideas, with as little ceremony as it is possible to have.

    A title is the only required input. Everything else - the priority, the
    effort, the band it belongs in - is triage, and demanding it at the moment
    an idea occurs is how ideas stop being written down.

    Several titles are accepted in one call because that is how they arrive:
    an interruption rarely carries exactly one thought, and making each one a
    separate command turns a thirty-second capture into a conversation.

    `--resource` is the one exception to asking nothing first: an item holding
    a resource is filed only while nobody else holds it, and one title at a
    time, because the check is what the field exists for (`_train_refusal`).
    """
    directory, items, config = _load(args)
    # Refused with nothing written, as `set` refuses it, rather than captured
    # for `check` to refuse at the commit: the message names the line to add,
    # and the capture is one retry away (`PL-Q3BN`).
    merged = config.feature_redirect(args.feature) if args.feature else ""
    if merged:
        print(
            f"new: nothing was written; feature '{args.feature}' was merged into "
            f"'{merged}' in {config.features_file}. Run this again with --feature {merged}."
        )
        return 1
    if args.feature and config.features_file and not config.describe_feature(args.feature):
        print(
            f"new: nothing was written; feature '{args.feature}' is not in "
            f"{config.features_file}. Use a feature listed there, or add the line "
            f'{args.feature} = "<what belongs in it, in one sentence>" and run this again.'
        )
        return 1
    # The `--touches` order that used to fail loudly now parses, so the one way
    # left to lose a path is to space-separate it and have it land in the title.
    # Refused rather than written, because the alternative is a silently captured
    # item called `controller.py` (`PL-YNCW`).
    strays = [title for title in args.title if _reads_as_a_path(title)]
    if args.touches and strays:
        print(
            f"'{strays[0]}' reads as a path rather than a title, so nothing was "
            "written. `--touches` takes one comma-separated value "
            "(`--touches a.py,b.py`) and may be repeated; a space-separated second "
            "path lands in the title instead."
        )
        return 1
    if args.resource:
        refused = _train_refusal(args)
        if refused:
            return refused
    taken = {item.identifier for item in items}
    declared = _comma_separated(args.touches)
    # A fresh capture declares nothing, which is exactly when the search has
    # nothing to key on - and `PL-0KQP`, the fifth filing of the suppression
    # defect, is what fell through that hole. Read once for the whole call,
    # since every title in it was captured from the same working tree.
    inferred = () if declared else _inferred_paths(args)
    # An item this branch claims is never a candidate. The session filing the
    # capture is working that item, so it knows the item exists, and a filing
    # by a session that knew is not the defect firing again. Its paths are
    # also the ones the working tree is changing, which is why the search
    # found `PL-S86L` for `PL-F67Q` (`PL-PNSV`). An item this branch filed is
    # left out for the same reason: the session wrote it, so it knew it existed.
    # Several findings filed with one `--touches` value matched each other this
    # way, and that is how `PL-0889` came to look filed twice (`PL-8MRM`).
    held = _claimed_here(args) | _filed_here(args)
    # Offered only where a registry describes the features: without one there
    # is no description to judge a suggestion by (`PL-LRWK`).
    groups = feature_profiles(items, config) if config.features_file else {}
    filed_pr = _filing_pull_request(args)
    captures: list[Item] = []
    for title in args.title:
        captures.append(with_fields(_captured(new_id(taken), title, args), filed_pr=filed_pr))
        taken.add(captures[-1].identifier)
    # Every capture's file is read back before the first is written, so a value
    # the reader would not read as typed - a title holding a line break, most
    # likely - is refused with nothing on disk, rather than written for the next
    # `docket check` to refuse (`PL-0779`).
    for capture in captures:
        try:
            render_item(capture)
        except ValueError as refusal:
            print(f"new: nothing was written; {refusal}")
            return 1
    for capture in captures:
        # Searched before the write so that the capture cannot match itself, and
        # printed after it so that the id and path stay the first line: a session
        # that reads no further has still recorded its finding, which is the half
        # of this command that may not be made conditional on anything.
        found = near_duplicates(
            capture.title,
            declared or inferred,
            [item for item in items if item.identifier not in held],
            feature=capture.feature,
            items_dir=_invocation(args).tracked,
        )
        identifier = _capture(directory, capture)
        if found:
            print(render.format_near_duplicates(found, identifier, declared=bool(declared)))
            onto = anchor(found)
            if onto is not None:
                items = _record_recurrence(directory, items, onto.item, identifier, args)
        if groups and not capture.feature:
            print(render.format_feature_suggestions(identifier, suggest(capture.title, groups)))
    return 0


def _filing_pull_request(args: argparse.Namespace) -> str:
    """The pull request open on this branch, as `filed-pr:` records it, or `""`.

    Asked once per call, since every capture in it is filed from one branch.
    It is the moment the fact is known: the pull request that adds a capture
    is the one open on the branch that writes it, which `claim` opens as a
    draft before any work. Nothing else records it, and the squash commit's
    subject is no record (`PL-C47M`). A branch with no pull request open, or a
    forge that could not be asked, leaves the field empty, and `docket inflow`
    then counts the filing's re-entries as it always did and says how many it
    could not check.
    """
    inv = _invocation(args)
    opened = _open_pull_requests(args, inv.root, inv.config)
    if opened is None or inv.git is None:
        return ""
    branch = head_branch(inv.root, inv.git)
    if not branch:
        return ""
    answer = opened()
    number = answer.get(branch) if answer else None
    return str(number) if number is not None else ""


def _train_refusal(args: argparse.Namespace) -> int:
    """Why a release item may not be filed now, as an exit status, or 0 where it may.

    Refused rather than filed and flagged, because a second release item is
    `PL-MFM4`: two items filed for one release, each passing every guard, and
    one of them discarded at the merge. Refusing here leaves nothing to undo.
    Fetched first, as `claim` fetches, since the rival that matters is the one
    another session pushed a minute ago; `--no-fetch` is for the caller that
    already did.

    Exit 3 is `claiming.HELD_ELSEWHERE`, for either holder - another branch's,
    or this branch's own claim on an earlier release item, which is the item to
    cut under; one whose claim lapsed or was yielded is that item too, and a
    fresh claim revives it. A read that declined refuses with 1, since a
    missing hold then proves nothing, and `--no-git` or more than one title is
    a usage error. Refs the read could not believe, and trailers it could not
    parse, are said before the answer, as `claim` says them.
    """
    inv = _invocation(args)
    if inv.git is None:
        print(
            "new: `--no-git` asks git nothing, and `--resource` exists for the check that "
            "reads who holds it; nothing was written"
        )
        return claiming.USAGE
    if len(args.title) != 1:
        print(
            f"new: `--resource` files one item at a time, and was given {len(args.title)} "
            "titles; nothing was written"
        )
        return claiming.USAGE
    if not inv.tracked:
        print(
            "new: the store is not below the repository root, so no branch can hold its "
            "items; nothing was written"
        )
        return claiming.USAGE
    heads: RemoteHeads | None = None
    if not args.no_fetch:
        fetched = claiming._git(["fetch", "--quiet", REMOTE], inv.root)
        if fetched.code != 0:
            print(
                f"new: `git fetch {REMOTE}` failed, so a release another session "
                "has claimed cannot be ruled out; nothing was written"
            )
            for line in claiming._indented(fetched.err):
                print(line)
            print("  Refresh the refs yourself and pass `--no-fetch`, or try again.")
            return claiming.REFUSED
        # With the fetch, as a read command's snapshot takes it, so a train
        # claim on a branch the remote has deleted holds nothing (`PL-MT3R`).
        heads = remote_heads(inv.root, runner=inv.git)
    read = holdings(inv.root, now=_now(args), items_dir=inv.tracked, remote=heads, runner=inv.git)
    if not read.known:
        print(
            f"new: declined to read who holds the release train - {read.declined}; "
            "nothing was written"
        )
        return claiming.REFUSED
    for line in claiming._unread(read):
        print(line)
    train = _release_train(read, inv.root, inv.git)
    if train.rival is not None:
        print(
            f"new: another session is preparing a release - {train.rival.ref} holds the "
            f"release train through {train.rival.key}, claimed "
            f"{train.rival.since.date().isoformat()}; nothing was written"
        )
        print(
            "  Wait for that release to merge before filing another. If its branch is "
            "abandoned, recover what only it holds with `bin/docket stranded` before "
            "dropping the ref."
        )
        return claiming.HELD_ELSEWHERE
    if train.ours is not None:
        print(
            f"new: this branch already holds the release train through {train.ours.key}; "
            "cut under that item rather than filing a second - nothing was written"
        )
        return claiming.HELD_ELSEWHERE
    if train.idle is not None:
        print(
            f"new: this branch already has a release item, {train.idle.key}, whose claim on "
            f"the release train is {_idle_state(train.idle)}; claim it again rather than "
            "filing a second - nothing was written"
        )
        print(f"  {_reclaim(train.idle)}")
        return claiming.HELD_ELSEWHERE
    return 0


def _idle_state(hold: Hold) -> str:
    """How a train claim on an open release item stopped holding, in a clause."""
    if hold.state == LAPSED:
        return "lapsed"
    if hold.released_by == BY_STATUS:
        if hold.status == "blocked":
            return "released by its `blocked` status"
        return "ended by a commit that closed or blocked the item"
    return "yielded"


def _reclaim(hold: Hold) -> str:
    """The command that makes an idle train claim hold again."""
    claim = f"`bin/docket claim {hold.key}`"
    if hold.released_by == BY_STATUS and hold.status == "blocked":
        return f"Move {hold.key} out of `blocked`, commit that, then {claim}."
    return f"{claim} revives it."


def _inferred_paths(args: argparse.Namespace) -> tuple[str, ...]:
    """What the working tree says this session is changing, as a stand-in for `touches`.

    A capture is made *while* working on the thing that produced it, so what
    the checkout is changing is the best available guess at what the capture is
    about - and the only one, since `bin/docket new` writes no `touches` and the
    capture rule forbids asking for any. `PL-0KQP` is the miss this closes: the
    session that filed it was on a branch whose commits touch
    `subprojects/docket/src/docket/verify.py`, the exact path all four items it
    duplicated declare, and nothing read it.

    **It may not prompt, refuse, or cost the session anything it can notice.**
    Capture is the one path in this project meant to be frictionless, so a
    reading git declines is simply an empty answer: the search then keys on
    what the capture names - an item's id in its title, its feature - or, with
    neither, finds nothing, and the command behaves as it did before any of
    this existed. That is not a title-only fallback, and deliberately so - see
    `duplicates.near_duplicates`.
    """
    inv = _invocation(args)
    if inv.git is None:
        return ()
    return working_paths(inv.root, runner=inv.git).paths


def _claimed_here(args: argparse.Namespace) -> frozenset[str]:
    """The items this branch's own commits claim, or none under `--no-git`.

    Read once per invocation, as `_inferred_paths` is. A git that does not
    answer gives an empty set, and the search then runs as it did before.
    """
    inv = _invocation(args)
    if inv.git is None:
        return frozenset()
    return claimed_here(inv.root, runner=inv.git)


def _filed_here(args: argparse.Namespace) -> frozenset[str]:
    """The items whose files this branch added, committed or not, or none under `--no-git`.

    Read once per invocation, as `_claimed_here` is, so the captures this call
    writes are not in it. They are not in the store the search reads either.
    A store git cannot address (`_tracked`) has no files git can say were added.
    """
    inv = _invocation(args)
    if inv.git is None or not inv.tracked:
        return frozenset()
    return filed_here(inv.root, inv.tracked, runner=inv.git).ids


def _record_recurrence(
    directory: Path, items: list[Item], matched: Item, identifier: str, args: argparse.Namespace
) -> list[Item]:
    """Write this filing onto the open item it matched, and say the count.

    The whole of `PL-X5JR`: a re-filing is evidence the defect fired again, and
    until this wrote it down the evidence had to be *asserted* by a session that
    happened to notice the cluster. `PL-STC4` documents its own duplication
    three times in its own prose, and nothing was ranked until a session read
    the five captures by hand.

    **Onto the top candidate alone, not onto everything printed.** The ranking
    is a similarity over prose and the lower candidates are there so a reader
    can check them, not because the tool believes in them; recording against
    all three would inflate every count in a cluster by the size of the cluster.
    Both ids and the date go in, so a reader who thinks the match was wrong can
    see exactly which filing was attributed and to what.

    **A file the rewrite could not keep faithful is left alone**, as `set`
    leaves one: a file spelling a key twice, or carrying a field this format
    does not know, would come back collapsed or shorn. Saying so and carrying on
    is the only acceptable outcome here, because the capture has already been
    written and must not be undone over a second item's formatting.
    """
    unsafe = matched.duplicate_fields + matched.unknown_fields + matched.block_list_fields
    if unsafe:
        print(
            f"    Not recorded on {matched.identifier}: its file spells "
            f"{', '.join(unsafe)} in a way a "
            "rewrite would silently change. `docket check` names the repair."
        )
        return items

    today = args.today or date.today()
    entry = f"{today.isoformat()} {identifier}"
    updated = with_fields(matched, recurrences=(*matched.recurrences, entry))
    try:
        insert_field(directory, matched, "recurrences", entry, append=bool(matched.recurrences))
    except ValueError as refusal:
        print(f"    Not recorded on {matched.identifier}: {refusal}.")
        return items

    count = recurrence_count(updated)
    # The condition is carried rather than resolved: `new` reads no refs, and
    # buying an accurate sentence with a git call would put that cost on the
    # capture path, which `CLAUDE.md` keeps cheap because it runs when usage is
    # nearly spent. Stating the floor is a fact about the count and always
    # true; the bare "`next` now names it" was a prediction about another
    # command, and `PL-CJ5R` made it false for an item already on a branch.
    reached = (
        " - the generator floor; `bin/docket next` offers it as a promotion "
        "candidate unless it is already in flight"
        if count == MIN_RECURRENCES
        else ""
    )
    plural = "filing" if count == 1 else "filings"
    print(f"    Recorded on {matched.identifier}: {count} {plural} matched to it{reached}.")
    return [updated if item is matched else item for item in items]


def cmd_withdraw(args: argparse.Namespace) -> int:
    """Disown a `recurrences:` entry whose match was wrong, without erasing it.

    `bin/docket new` writes that field and, until this, nothing read the other
    direction: a match made on a title similarity a reader disagreed with was
    permanent. The field is deliberately kept out of `docket set` - "the
    field's whole worth is that each entry was written by the tool at the
    moment it matched a filing", so a hand-written one is a claim about a
    filing that may never have happened (`PL-X5JR`). That argument is about
    *writing* an entry, and it does not carry across to withdrawing one: the
    hazard of an unwritable field is a fabricated filing, and the hazard of an
    unwithdrawable one is a false filing nobody can correct, which is the state
    `PL-34BG` found the store in.

    **It annotates rather than deletes**, which is what makes the correction as
    auditable as the write it undoes. A deleted entry leaves a file that reads
    as though the match was never made - a quieter record than the one that was
    there before, and the one edit in this mechanism's life that would leave no
    trace. The entry stays where it was, saying it was matched here on that
    date and disowned on this one.

    **`--because` names an item, not a sentence.** Why a match was wrong is a
    judgment - exactly the half this mechanism refuses to make - and a judgment
    belongs in a brief, where it can run to the length it needs and be read
    beside the two items it is about. The field then carries the pointer, which
    is the same shape as the write: an id a reader can open.

    Refuses on a doubled `recurrences:` key, where no single line is the one to
    change, and on nothing else about the file's formatting. An unrelated
    unknown key is no reason to leave a false entry standing: the write here
    replaces the value's own lines, which are whatever `model._fold` folds into
    the field, and cannot disturb another field's.
    """
    directory, items, _ = _load(args)
    matched = find_item(items, args.item)
    if matched is None:
        print(f"No item matches {args.item}, so nothing was withdrawn.")
        return 1
    brief = find_item(items, args.because)
    if brief is None:
        print(
            f"No item matches {args.because}, so nothing was withdrawn. `--because` names the "
            "item whose brief says why the match was wrong, and that pointer is the whole of "
            "what makes a withdrawal auditable."
        )
        return 1

    capture = as_identifier(args.capture)
    entries = recurrences_of(matched)
    targets = [found for found in entries if found.identifier.upper() == capture]
    if not targets:
        recorded = ", ".join(found.identifier for found in entries if found.identifier)
        names = f"; it records {recorded}" if recorded else " - it records no filings at all"
        print(f"{matched.identifier} records no filing from {capture}{names}.")
        return 1

    standing = [found for found in targets if found.withdrawn is None]
    if not standing:
        already = targets[0]
        when = already.withdrawn.isoformat() if already.withdrawn else "an unreadable date"
        print(
            f"{capture} was already withdrawn from {matched.identifier} on {when}; "
            f"why, in {already.withdrawn_by}. Nothing changed."
        )
        return 0

    today = args.today or date.today()
    suffix = f" {WITHDRAWN_MARKER} {today.isoformat()} {brief.identifier}"
    value = ", ".join(
        found.raw + suffix
        if found.withdrawn is None and found.identifier.upper() == capture
        else found.raw
        for found in entries
    )
    try:
        replace_field(directory, matched, "recurrences", value)
    except ValueError as refusal:
        print(
            f"Nothing was withdrawn from {matched.identifier}: {refusal}. "
            "`docket check` names the repair."
        )
        return 1

    updated = with_fields(matched, recurrences=_comma_separated([value]))
    for found in standing:
        when = found.when.isoformat() if found.when else "an unreadable date"
        print(
            f"Withdrawn from {matched.identifier}: the {when} filing from {found.identifier}, "
            f"on {brief.identifier}'s reading. The entry stays, marked withdrawn."
        )
    count = recurrence_count(updated)
    print(f"    {matched.identifier} now counts {count} {'filing' if count == 1 else 'filings'}.")
    _say_undeclared_withdrawal(args, matched, brief)
    return 0


def _say_undeclared_withdrawal(args: argparse.Namespace, matched: Item, brief: Item) -> None:
    """Warn where the withdrawing item has not declared the file it just changed.

    A withdrawal is not exempt from the close-out audit, deliberately: unlike
    the append `docket new` makes, it is a deliberate act with something to
    gain, so it declares the file it touches like any other work. That is a
    `REJECT` at the end of a branch for a path the session could have declared
    in one command, and this is the only moment anything knows to say so.

    Silent where the path is already declared, which is the state it is asking
    for - an advisory that fires on every run is one nobody reads (`PL-ZBJ0`).
    """
    if not matched.path:
        return
    prefix = _invocation(args).tracked
    declared = f"{prefix}/{matched.path}" if prefix else matched.path
    if is_under(declared, brief.touches):
        return
    print(
        f"    {brief.identifier} does not declare {declared}, so `docket verify` reads this "
        f"edit as outside its commission - a withdrawal is not exempt the way the write is. "
        f"Add the path to {brief.identifier}'s `touches` before the close-out."
    )


def _comma_separated(values: list[str] | None) -> tuple[str, ...]:
    """A list flag as the item file spells it: comma-separated, in order, no blanks.

    One value per flag and the flag repeatable, for `new --touches` and for
    every list field `set` writes.
    """
    return tuple(entry for value in values or () for entry in split_list(value))


def _reads_as_a_path(title: str) -> bool:
    """Whether a title is really a `--touches` value that landed in the wrong place.

    Narrow deliberately: one token with no whitespace, and either a directory
    separator or a short lowercase extension. A title anybody meant to write has
    a space in it, so the rule cannot refuse one that was intended.
    """
    if not title or any(character.isspace() for character in title):
        return False
    if "/" in title:
        return True
    stem, dot, suffix = title.rpartition(".")
    return bool(stem and dot and suffix.isalpha() and suffix.islower() and len(suffix) <= 4)


def _captured(identifier: str, title: str, args: argparse.Namespace) -> Item:
    """The item `bin/docket new` files for one title, before anything is written.

    The space around a title is dropped here rather than refused by the read-back
    `new` runs before writing: the reader trims it anyway, so it was never part
    of what gets read, and a capture refused over a trailing space costs the one
    command meant to cost nothing. A line break inside the title is still refused.
    """
    title = title.strip()
    return Item(
        identifier=identifier,
        title=title,
        priority="",
        effort="",
        status="untriaged",
        classes=(),
        touches=_comma_separated(args.touches),
        resource=args.resource or "",
        blocked_by=(),
        feature=args.feature or "",
        milestone="",
        added=args.today or date.today(),
        closed=None,
        commit="",
        reason="",
        # The front matter keeps the title as typed, less the space around it;
        # the brief is markdown, so its copy is escaped where a placeholder
        # would render as a tag (`PL-PRSF`).
        body=CAPTURE_TEMPLATE.format(title=markdown_title(title)),
    )


def _capture(directory: Path, item: Item) -> str:
    path = write_item(directory, item)
    print(f"{item.identifier}  {path}")
    return item.identifier


#: The fields `set` writes, as the file spells them, paired with the `Item`
#: attribute each lands on - which is also the flag's `dest`, so one table
#: serves the parser, the conflict check and the write. Every field triage
#: answers is here and nothing else is: `id`, `title` and `added` are the
#: capture's, `pr` is `record`'s (and `--status done` writes it from the
#: branch's open pull request, `PL-86DN`), `milestone` is `release`'s, `recurrences` is
#: `new`'s, and `commit` is retired. A flag outside this table is an unknown
#: field, and argparse refuses it before the store is read.
#:
#: `recurrences` is left out for the reason `pr` is, and the reason is stronger:
#: the field's whole worth is that each entry was written by the tool at the
#: moment it matched a filing, so a hand-written one is a claim about a filing
#: that may never have happened. `docket check` holds the entries to naming real
#: items, which is as far as a check can go (`PL-X5JR`).
SET_FIELDS: tuple[tuple[str, str], ...] = (
    ("priority", "priority"),
    ("owner-priority", "owner_priority"),
    ("effort", "effort"),
    ("status", "status"),
    ("classes", "classes"),
    ("feature", "feature"),
    ("touches", "touches"),
    ("resource", "resource"),
    ("blocked-by", "blocked_by"),
    ("deferred-from", "deferred_from"),
    ("closed", "closed"),
    ("reason", "reason"),
    ("payoff", "payoff"),
    ("tests", "tests"),
    ("verify", "verify"),
    ("not-delegable", "not_delegable"),
    ("root-cause-of", "root_cause_of"),
    ("generator", "generator"),
    ("misread", "misread"),
    ("impairs-generators", "impairs_generators"),
    ("reenters", "reenters"),
    ("no-successor", "no_successor"),
    ("filed-pr", "filed_pr"),
    ("sweep", "sweep"),
)


def cmd_set(args: argparse.Namespace) -> int:
    """Write triage's answers onto one item, in the order the store spells them.

    The judgment stays with the session - what an item is worth, how big it
    is, what it belongs with. What moves into code is the decidable half:
    which fields exist, the order they go in, and every rule `docket check`
    would apply a moment later, applied at the moment of writing instead so
    the answer is refused now rather than found by the checker one step on.
    A triage pass that wrote a 25-line helper for this and threw it away is
    the measurement behind it (`PL-L4YG`).

    Three refusals, and none is a rule of its own:

    - a flag the parser does not know is an unknown field, refused by argparse
      before the store is read. A misspelled field is silently ignored by
      every reader of it, so it is never written.
    - a field the item already records with a *different* value is refused
      without `--overwrite`. Replacing a value nobody looked at is the
      duplicate-key hazard arriving through the front door (`PL-BR4G`).
      `status` is exempt, because moving it is what the command is for: a
      status is a position in a lifecycle rather than a recorded fact, and
      the checker holds each one to what it requires.
    - a write that would add an error to `docket check`'s answer is refused
      with that error, and nothing is written. Measured as the difference
      between the store's errors with and without the write, so an error the
      store already carries elsewhere blocks nothing and no rule is restated
      here - the vocabulary, the safety pin, what `ready` and `dropped` owe,
      all arrive from `checks.py` in its own words.
    - a `verify:` that is not one search for fixed text is refused, in
      `done.read_text_search`'s words, and so is what a closing item records
      where it does not show the work (`PL-N046`, `PL-FN11`). No command is
      run.

    A file the rewrite could not keep faithful is refused too: one spelling a
    key twice would be collapsed to the parser's pick, one carrying a field
    the format does not know would lose it, and one holding a line no field
    reads would lose that line - usually the tail of a wrapped value
    (`PL-JD4L`). All are what `check` already reports, and a writer repairing
    them on its way past would be choosing a value on nobody's behalf.

    A write that reopens a closed item also empties the fields that say how it
    closed, and says so (`_closing_record`). Apart from those, one field is
    written unasked, and only one. A write leaving an item on the
    generator tier below `P1` raises it to `P1` and says so, because `check`
    pins the band there and the owner asked for it to follow on its own
    (`PL-06JJ`). The value is the rule's rather than anybody's choice, so the
    raise takes no `--overwrite` - and so a write naming a `priority` is never
    raised: the pin refuses the band asked for, in its own words.

    The file keeps its name. A rename arriving as a side effect of a field
    write is `PL-LBR6`, and bringing a drifted name back is `PL-YTDN`'s pass.
    An empty value removes a field, since the renderer omits what is empty.
    """
    directory, items, config = _load(args)
    item = find_item(items, args.item)
    if item is None:
        print(f"no item matching '{args.item}'")
        return 1
    unsafe = (
        *item.duplicate_fields,
        *item.unknown_fields,
        *item.block_list_fields,
        *item.block_scalar_fields,
        *(repr(line) for line in item.unread_lines),
    )
    if unsafe:
        print(
            f"{item.identifier}: its file spells "
            f"{', '.join(unsafe)} in a way a "
            "rewrite would silently change, so nothing was written; `docket check` "
            "names the repair"
        )
        return 1

    requested = _requested(args)
    if not requested:
        print("set: nothing to write; name at least one field (`docket set --help` lists them)")
        return 2

    refused: list[str] = []
    changes: dict[str, Any] = {}
    for key, attribute, value in requested:
        current = _spelled(getattr(item, attribute))
        wanted = _spelled(value)
        if current == wanted:
            print(f"{item.identifier}: `{key}` already records `{current}`; nothing to write")
            continue
        if current and key != "status" and not args.overwrite:
            refused.append(
                f"{item.identifier}: `{key}` already records `{current}`; pass "
                f"--overwrite to replace it with `{wanted}`"
            )
        changes[attribute] = value
    if refused:
        print(*refused, sep="\n")
        print(f"{item.identifier}: nothing was written")
        return 1
    if not changes:
        return 0
    numbered = ""
    if changes.get("status") == "done":
        number, numbered = _closing_pull_request(args, item)
        if number is not None:
            changes["pr"] = number

    updated = with_fields(item, **changes)
    cleared = _closing_record(item, updated, changes)
    changes.update(cleared)
    updated = with_fields(item, **changes)
    # `check` pins an item on the generator tier at P0 or P1, so a write that
    # leaves one below raises it in the same write rather than being refused
    # for it (`PL-06JJ`). Not where the write names a priority: a band somebody
    # asked for is refused by the pin in its own words, never replaced.
    raised_from = ""
    if (
        "priority" not in {attribute for _, attribute, _ in requested}
        and updated.priority in PRIORITIES
        and updated.priority not in TIER_BANDS
        and tier_entrances(
            updated, {i.identifier for i in items if i.identifier}, config.generator_paths
        )
    ):
        raised_from = updated.priority
        changes["priority"] = TIER_BANDS[-1]
        updated = with_fields(item, **changes)
    raised = (
        f", with its priority raised from {raised_from} to {TIER_BANDS[-1]} as the "
        "generator tier pins it"
        if raised_from
        else ""
    )
    after = [updated if i is item else i for i in items]
    today = args.today or date.today()
    # The roadmap `check` reads, so the rules that need it - a debt item's gate
    # disposition among them - refuse the write too, rather than surfacing one
    # `check` later (`PL-BB5W`). Unreadable, it declines as it does for `check`.
    milestones = _milestones(_invocation(args).root, config)
    introduced = analyze(after, today, config, milestones=milestones).errors
    if introduced:
        # Only what this write adds counts against it. An error the store
        # already carries is somebody else's, and blocking every write until
        # the whole store is clean would refuse the command on exactly the
        # days it is needed.
        already = set(analyze(items, today, config, milestones=milestones).errors)
        # Nor does an item this closure released: refusing the closure for
        # it would leave the blocker open, and the released item could not
        # honestly leave `blocked` before it closed. `_say_unblocked` names
        # each one, and `check` holds the pull request until it has moved
        # (`PL-2349`). The item written is never exempt - a write that makes
        # its own status false is refused like any other.
        released = {
            stale_blocked_error(c) for c in promotable(after, milestones) if c is not updated
        }
        introduced = [e for e in introduced if e not in already and e not in released]
    if introduced:
        print(f"{item.identifier}: nothing was written; `docket check` would then report{raised}:")
        for error in introduced:
            print(f"  {error}")
        return 1
    # A command written here is one search for fixed text, whatever the item's
    # status, since that is the only form anything reads (`PL-N046`). A release
    # item and one that says why no search can show it keep what they have.
    if (
        changes.get("verify")
        and not done.keeps_its_command(updated)
        and isinstance(shape := done.read_text_search(updated.verify), str)
    ):
        print(f"{item.identifier}: nothing was written; its `verify:` {shape}")
        return 1
    # A search written onto an open item says what its work will change, so
    # one that is true before the work is refused here (`PL-CBDX`).
    if (
        changes.get("verify")
        and updated.is_open
        and not done.keeps_its_command(updated)
        and (
            early := done.true_before_the_work(
                updated.verify, _invocation(args).root, directory / item.path
            )
        )
    ):
        print(f"{item.identifier}: nothing was written; its `verify:` {early}")
        return 1
    # What the closing item records is read here as `check` will read it on the
    # branch, so a test the tree does not define, one the branch did not
    # change, or a search that does not hold is refused at the write that names
    # it (`PL-FN11`, `PL-N046`).
    if updated.status == "done" and changes.keys() & {"tests", "verify", "status"}:
        inv = _invocation(args)
        found = (
            done.read_closing(inv.root, [updated], runner=inv.git).faults.get(updated.identifier)
            if inv.git is not None
            else None
        )
        if found:
            print(f"{item.identifier}: nothing was written; `docket check` would then report:")
            for fault in found:
                print(f"  {item.identifier}: closes on this branch, and {fault}")
            return 1
    # Then the writer's own read-back, before the file is touched: `analyze`
    # reads the in-memory item, where a line break is one more character, and
    # never the lines the file would split into, so a value holding one passed
    # every rule above at exit 0 (`PL-0779`).
    # A rule that names the field's own fault has already spoken by here.
    try:
        render_item(updated)
    except ValueError as refusal:
        print(f"{item.identifier}: nothing was written; {refusal}")
        return 1

    path = rewrite_item(directory, updated)
    for key, attribute, value in requested:
        if attribute in changes:
            print(f"{item.identifier}: {key}: {_spelled(value) or '(removed)'}")
    for key in cleared:
        was = _spelled(getattr(item, key))
        print(f"{item.identifier}: {key}: (removed, was {was}), because the item is open again")
    if raised_from:
        print(
            f"{item.identifier}: priority: {TIER_BANDS[-1]}, raised from {raised_from} - an "
            "item on the generator tier is stored at P0 or P1, the rank `docket next` gives it"
        )
    if numbered:
        print(f"{item.identifier}: {numbered}")
    print(f"  {path}")
    _say_unblocked(item, updated, changes, items, after, milestones)
    _say_claim_ended(args, item, updated)
    _say_contradicted(changes, items, after, today)
    for line in render.generator_check_on_set(item, updated, config):
        print(line)
    return 0


def _closing_record(item: Item, updated: Item, changes: Mapping[str, Any]) -> dict[str, Any]:
    """The fields that say how `item` closed, emptied where this write reopens it (`PL-XHLZ`).

    `closed:` and `pr:` left on an open item made `docket trend` count it both
    as closed and as open, and a second close kept the first date. `tests:` is
    recorded only at the close, so `check` would refuse the write for keeping
    it. `verify:` stays, because an open item may carry one. A field that the
    command line names is left to what it asked for.
    """
    if item.is_open or not updated.is_open:
        return {}
    empty: dict[str, Any] = {"closed": None, "pr": "", "tests": ()}
    return {
        name: value
        for name, value in empty.items()
        if name not in changes and getattr(item, name) != value
    }


def _closing_pull_request(args: argparse.Namespace, item: Item) -> tuple[str | None, str]:
    """The `pr` a closure writes, from the pull request open on this branch, and what to say.

    `pr_record_check.py` fails a pull request until every item it closes
    records the pull request's number. Written here, in the write that closes
    the item, the number travels in the closing commit, and the first
    `pr-title` run after it passes (`PL-86DN`). Before this, the number was
    written by a separate `record N` that had to follow the pull request's
    opening, and 116 pull requests in a month took a red run and a second push
    for it. `claim` opens the pull request as a draft, so it is normally open
    by the time the item closes.

    The number is `None`, with the reason in the sentence, wherever it cannot
    be established: no forge command, `--no-git`, a detached `HEAD`, a forge
    that did not answer, or no pull request open on the branch. An item that
    already records a number keeps it, and a different open number is named
    with the `record` command that replaces it, since a value somebody wrote
    is not replaced unasked here. A project with no forge command is told
    nothing, because it has no pull request to hold.
    """
    inv = _invocation(args)
    opened = _open_pull_requests(args, inv.root, inv.config)
    if opened is None:
        return None, ""
    branch = head_branch(inv.root, inv.git) if inv.git is not None else ""
    if not branch:
        return None, "`pr:` not written: HEAD is on no branch, so no pull request is its own"
    answer = opened()
    if answer is None:
        return None, (
            f"`pr:` not written: whether a pull request is open on {branch} could not be read. "
            "Run `bin/docket record N` with its number before pushing the closure"
        )
    if branch not in answer or answer[branch] is None:
        return None, (
            f"`pr:` not written: no pull request is open on {branch}. Open one as a draft, then "
            "run `bin/docket record N` with its number before pushing the closure"
        )
    number = str(answer[branch])
    if item.pr and item.pr != number:
        return None, (
            f"`pr:` left at {item.pr}, though #{number} is open on {branch}; "
            f"`bin/docket record {number}` replaces it if #{number} is the closing pull request"
        )
    if item.pr:
        return None, ""
    return number, f"pr: {number}, the pull request open on {branch}"


def _say_claim_ended(args: argparse.Namespace, item: Item, updated: Item) -> None:
    """Say that reopening an item leaves this branch without the claim it had on it.

    A commit that closed or blocked the item ended the branch's claim, and
    setting the status back does not revive it (`PL-LQ6H`). A session that
    went on working would then hold nothing, and `docket next` would offer the
    item to another. Silent where the claim is still live, such as where the
    closing was never committed. Read from the refs this checkout has, without
    a fetch, since the claim asked about is this branch's own.
    """
    if item.status not in RELEASING_STATUSES or updated.status in RELEASING_STATUSES:
        return
    inv = _invocation(args)
    if inv.git is None or not inv.tracked or item.identifier not in _claimed_here(args):
        return
    read = holdings(inv.root, now=_now(args), items_dir=inv.tracked, runner=inv.git)
    if any(
        hold.key == item.identifier and hold.ref == read.head and hold.released_by == BY_STATUS
        for hold in read.holds
    ):
        print(
            f"{item.identifier}: this branch's claim ended when a commit set the item to "
            f"`{item.status}`. To go on working it here, commit this change, then run "
            f"`bin/docket claim {item.identifier}`"
        )


def _say_contradicted(
    changes: dict[str, Any], before: list[Item], after: list[Item], today: date
) -> None:
    """Name the passages this write left telling a reader the state it replaced.

    `docket set --status ready` is a one-line diff that never shows the
    paragraph 180 lines below it saying "Left at `needs-decision`", and closing
    an item never shows the briefs still saying they wait on it - which is how
    nine such passages stood unreported on 2026-09-22 (`PL-8YXJ`). `docket
    check` reports them to whoever runs it next; this reports them to the
    session holding the context, in the commit that made them.

    Only what this write created or changed, as `_say_unblocked` prints only
    what it released: `brief_contradictions` before and after, compared as
    messages, so a passage the store already contradicted stays `check`'s to
    report unless this write moved the status it contradicts.
    """
    if "status" not in changes and "blocked_by" not in changes:
        return
    already = set(brief_contradictions(before))
    added = [found for found in brief_contradictions(after) if found not in already]
    if not added:
        return
    print(
        f"{len(added)} passage(s) now say what this write changed; repair them in this "
        f"commit - reword each, or open its passage with `[superseded {today.isoformat()}]`:"
    )
    for found in added:
        print(f"  {found}")


def _say_unblocked(
    item: Item,
    updated: Item,
    changes: dict[str, Any],
    before: list[Item],
    after: list[Item],
    milestones: MilestoneStates | None,
) -> None:
    """Name the items this closure just took the last recorded blocker off.

    The reverse of `blocked-by` is derived rather than stored - a `blocking:`
    field was considered and refused, because it duplicates an edge the store
    already computes and adds a second place for it to be written wrong
    (project owner, 2026-09-20, ratified, over adding the field). What was
    missing was never the data. `plan.promotable` has derived this set all
    along and `docket check` has printed it all along, but nothing said it at
    the moment a blocker closes, so the reading reached only a session running
    a deliberate grooming pass - `PL-JFQ3` ran one over nine items, and
    `PL-8G48` and `PL-CHQY` ran two more over the same four four days later,
    two sessions filing for one batch on one day.

    **Newly promotable, never the whole set.** `cli._say_promotable` prints
    every stale-blocked item to a session choosing work, which is the standing
    backlog; this prints only what *this* write released, which is the half no
    other command can attribute to a cause. Printing the standing set here too
    would put the same ids in front of the one reader who did not cause them.

    Fires on a status moving into `CLOSED_STATUSES` and on nothing else.
    `dropped` closes an item as `done` does, and `promotable` resolves against
    both, so dropping a blocker releases what it held. A `blocked-by` write can
    also make an item promotable the instant it lands, which is a different
    event with a different reader and is deliberately left silent.

    Named, never promoted. Of 13 items reached this way across the two passes
    above, 6 were genuinely startable; the rest were already done inside
    another item, held by a condition nobody had declared, or carrying a
    user-facing question written in since triage. `PL-6T44` carries why a
    recomputed status must not override what an item declares - it would have
    put `PL-WZVZ`, unbuildable, into `P1` and onto the debt gate.

    **Named, and not optional.** `docket check` refuses each one until it has
    moved, so the print says the move belongs to this pull request: the
    closure is let through for them, and the advisory that preceded the error
    was named on every run and acted on by nobody (`PL-2349`).
    """
    if "status" not in changes or updated.is_open:
        return
    held = {candidate.identifier for candidate in promotable(before, milestones)}
    freed = [c for c in promotable(after, milestones) if c.identifier not in held]
    if not freed:
        return
    print(f"Closing {item.identifier} clears the last recorded blocker on {len(freed)} item(s):")
    for candidate in freed:
        print(f"  {candidate.identifier}  {candidate.title}")
    print(
        "  Move each in this pull request - `docket check` refuses a blocked item whose "
        "every blocker has closed. Not promoted for you: a closed blocker is not evidence "
        "that nothing else holds an item, and 7 of 13 measured this way were held by "
        "something the field could not see. Read each against the tree, then `docket set "
        "<id> --status ready` with its `--payoff`, or write what is really "
        "holding it into `blocked-by` - an item for the condition, as `PL-0H5D` settled."
    )


def _requested(args: argparse.Namespace) -> list[tuple[str, str, object]]:
    """The fields the command line named, as (file key, attribute, value).

    An absent flag is `None` and is no request; an empty value is one, and
    asks for the field to be removed.
    """
    requested: list[tuple[str, str, object]] = []
    for key, attribute in SET_FIELDS:
        given = getattr(args, attribute)
        if given is None:
            continue
        value: object = given
        if key in LIST_FIELDS:
            value = _comma_separated(given)
        elif key == "closed":
            value = given or None
        requested.append((key, attribute, value))
    return requested


def _spelled(value: object) -> str:
    """A field's value as the item file writes it, so two spellings compare as text."""
    if isinstance(value, tuple):
        return ", ".join(value)
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value)


def _closing_date(text: str) -> date | str:
    """`--closed` as a date. The empty value passes through: it asks for the field's removal."""
    return date.fromisoformat(text) if text else text


def cmd_show(args: argparse.Namespace) -> int:
    """One item in full, and whether anybody else is already doing it.

    The in-flight exclusion lives in `plan.recommend`, so until now it reached
    a session only through `next`. Naming an item - the documented way to start
    one, and the form the `docket` skill's fresh-session line recommends -
    skipped it, and so did `triage`, `check` and this command. The one guard
    against two sessions doing the same work was applied only on the path where
    a person had *not* chosen the work, which is backwards (queue item PL-5KR2).

    So the mark is here, where a session reading an item it was handed will
    meet it. `format_unread` comes with it rather than as a nicety: the answer
    is bounded by the refs this checkout could read, and every other command
    that marks against in-flight ids says so. A mark without that line presents
    a partial reading as a complete one, which is the collapse `FlightReport`
    exists to prevent.

    **A second and weaker mark prints where the first is silent.** A branch
    that has only edited the item's file - a capture, a triage pass, a note -
    is not working the item and must not be reported as if it were, but it is
    a merge conflict waiting in that one file, which is what a session about to
    edit it needs. The wording carries the difference, per `format_queue_edit`
    (`PL-N1JK`).

    **The mark then had to say *whose* branch it was.** "Do not start this
    again" is the right answer to another session's work and a false alarm
    about your own, and re-reading the item you are implementing is the
    commonest reason to run this twice. `Holdings.order` separates the two, and
    where more than one branch has claimed the item it also says which of them
    continues - the one question every other guard in this package leaves
    open (queue item PL-YHD3).

    **And what kind of hold it is** (`PL-N162`). The mark is read from
    `claims.holdings`, the same read `_flight` makes: the item's live claims in
    order, and where nothing claims it the status disposition or branch name
    holding it instead, each with its kind and state. A disposition is a branch
    that moved the item's status - a triage or grooming pass, or a close-out -
    and is worded as that rather than as work; before this it printed nothing, as the old
    precedence read had no carrier for it. A lapsed claim on an item the base
    holds open prints too where nothing claims it live, as the free claim it
    is.

    **A fourth thing a session cannot learn from the item's own file: that
    something above it explains it.** `root-cause-of:` is written on the head,
    so a member carries no trace of the generator that names it and this
    command printed none. It is the same failure as the marks above - the item
    read alone looks startable - and it prints in the same place, under the
    plan line rather than beside the branch marks, because it is a fact about
    where the item sits in the queue rather than about who is working it
    (`PL-C97K`).
    """
    # Before the item is found, so every line below - the band, the placement,
    # the generator a member names - reads the copy `next` ranked (`PL-Y48N`).
    items, config, replaced = _load_to_read(args)
    item = find_item(items, args.item)
    if item is None:
        print(f"no item matching '{args.item}'")
        _say_held_elsewhere(args, items)
        return 1
    flight = _flight(args)
    print(f"{item.identifier} {item.title}")
    print(f"  {item.priority or '-'} · {item.effort or '-'} · {item.status}")
    if (swapped := replaced.get(item.identifier)) is not None:
        print(_read_from_base_line(args, *swapped))
    # Directly under the band, above the mechanics. `show` is how an item
    # named by the project owner is read, and it is the one path that skips
    # `next` entirely - so without this the surface they reach most carries
    # the ranking facts and nothing saying what the work is for.
    if item.payoff:
        print(f"  payoff: {item.payoff}")
    if item.touches:
        print(f"  touches: {', '.join(item.touches)}")
    if item.milestone:
        print(f"  milestone: {item.milestone}")
    # The one date blocker a reader cannot see in the status line: when the
    # work may start, so the queue says when the item becomes due (`PL-XNF3`).
    if item.is_open and (due := item.waits_until) is not None:
        print(f"  waits until: {due.isoformat()}, from its `blocked-by`")
    # The fixed rule and the model review's measurement, side by side, as
    # `next` marks a pick (`PL-3R6L`). Silent where both are.
    model = []
    if item.model_guidance is not None:
        model.append(f"{item.model_guidance}, strongest model")
    chosen = choose_model(item, config.models, config.workflow_paths, config.delegation())
    if chosen is not None:
        model.append(chosen.describe())
    if (evidence := item.model_evidence(config.model_evidence, config.workflow_paths)) is not None:
        model.append(evidence.describe())
    if model:
        print(f"  model: {'; '.join(model)}")
    root = _invocation(args).root
    plan = _plan(root, items, config)
    # Where this item's rank stands on the generator tier - by its own claim at
    # either entrance, or by a rank a blocked tier item passes to it - so the
    # plan line does not tell a session it "ranks on its band alone" about an
    # item that ranked above every band, nor that it ranks above every band
    # while `next` is not offering it. `plan.tier_standings` is the one reading
    # of a status against the tier, and every tier line below reads it too:
    # each used to test status for itself, one status per fix - closed
    # (`PL-BBT8`), blocked (`PL-QFWF`, `PL-4RK2`) - and called four untriaged
    # tier items ranked (`PL-Q4DF`). The claim predicates it rests on are rank
    # predicates, so a spent head (`PL-T7QR`) and a closed item stand nowhere.
    known_ids = {i.identifier for i in items if i.identifier}
    standings = tier_standings(items, config.generator_paths)
    standing = standings.get(item.identifier)
    lifted = {i: s.lifted_by for i, s in standings.items() if s.lifted_by}
    unblocks = standing.lifted_by if standing is not None else ()
    closed = not item.is_open
    placement = placement_line(
        plan.scope if plan is not None else None,
        item.identifier,
        ranks_above_bands=standing is not None,
        closed=closed,
        blocked=standing is not None and standing.why == "blocked",
        untriaged=standing is not None and standing.why == "untriaged",
    )
    if placement:
        print(f"  plan: {placement}")
    if heads := generators_explaining(item.identifier, items):
        print(render.format_generators(heads))
    # The other half of the same edge. `show` on a *member* has named its head
    # since `PL-C97K`; `show` on the *head* printed nothing at all about the
    # cluster, so the surface a session reaches by naming a generator was the
    # one surface that could not say whether its repairs were owed. `done` on
    # the head means the cause was fixed, and on every head this project
    # carries it sits above members that are still open (`PL-XF5V`).
    if (cluster := clusters(items).get(item.identifier)) is not None:
        print(f"  root cause of {render.format_drain(cluster)}")
    # The recurrence verdict, directly under the cluster it qualifies. The
    # drain line above cannot carry it: a drained cluster and a spent mechanism
    # are different facts - one is how much of the damage is repaired, the
    # other is whether more is still arriving - and only the second decides
    # whether this outranks a `safety`-classed `P1`. Soundness is re-decided
    # here for the reason the `impairs-generators` block below re-decides its
    # own: an unsound claim ranks nothing, and a session believing otherwise is
    # what `docket check` exists to end.
    verdict_faults = generator_faults(item, known_ids)
    if item.generator:
        print(f"  generator: {item.generator}")
        if verdict_faults:
            print(f"    UNSOUND - {'; '.join(verdict_faults)}; ranks on its band until repaired")
        elif standing is not None and standing.generator:
            print(_tier_rank(item, standing, items, lifted, flight.ids, root, config))
        elif closed:
            # Before `spent`, which would say "ranked on its own band" of an
            # item nothing ranks. A `live` verdict on a closed head is the case
            # that matters: its mechanism is still producing and only an open
            # item's claim can rank it, so the line says where rank comes from.
            print(
                "    closed, so on no tier whatever the verdict says"
                " - only an open item's claim ranks there"
            )
        else:
            print("    spent: recorded for the audit, ranked on its own band")
    elif verdict_faults:
        print(f"  generator: {'; '.join(verdict_faults)}")
    # The fact the cluster's members misread, beside the verdict, and faulted
    # the same way. It ranks nothing; it is what a capture and every other head
    # are compared against, so a head that states none - closed or open - is
    # one nothing will ever be compared with, and this says so on the surface
    # the head is read from (`PL-5MYR`).
    stated_faults = misread_faults(item, known_ids)
    if item.misread:
        print(f"  misread: {item.misread}")
        if stated_faults:
            print(f"    UNSOUND - {'; '.join(stated_faults)}")
    elif stated_faults:
        print(f"  misread: {'; '.join(stated_faults)}")
    if item.recurrences:
        # Where a reader sent here by `next` or the digest actually lands. Naming
        # the count and not the filings would be the partial answer this package
        # refuses: the whole worth of the field is that both briefs can be opened
        # and compared, which needs the ids (`PL-X5JR`).
        print(render.format_recurrences(item))
    if item.impairs_generators:
        # The promotion is invisible from the item file alone - `impairs-generators`
        # lifts this above every band but `P0`, and a session reading `P2` at the
        # top has no other way to learn that the ranking meant it. Soundness is
        # re-decided here rather than assumed from the field, for the reason
        # `plan.recommend` re-decides it: an unsound claim ranks nothing, and a
        # session believing otherwise is the failure `docket check` exists to end.
        faults = generator_defect_faults(item, config.generator_paths)
        print(f"  impairs generators: {item.impairs_generators}")
        if faults:
            print(f"    UNSOUND - {'; '.join(faults)}; ranks on its band alone until repaired")
        elif closed:
            print("    closed, so on no tier - only an open item's claim ranks there")
        elif standing is not None:
            # A blocked machinery defect hands its rank down as a head does,
            # so this line names what carries it or says nothing can
            # (`PL-Q4DF`); until then it said "ranked nowhere" and nothing
            # else did.
            print(_tier_rank(item, standing, items, lifted, flight.ids, root, config))
    if unblocks:
        # The line naming the head, because the rank is the head's and nothing
        # on this item's own face carries it: `blocked-by` is written on the
        # head alone, as `root-cause-of:` is. It says where the rank comes
        # from rather than that the item is ranked now, which a blocker that
        # is blocked itself is not.
        head_ids = [h.identifier for h in unblocks if standings[h.identifier].generator]
        defect_ids = [h.identifier for h in unblocks if not standings[h.identifier].generator]
        if head_ids:
            print(
                f"  unblocks generator {', '.join(head_ids)}: blocked on this item, so the head's"
                " rank passes here - the generator tier, above every band but P0"
            )
        if defect_ids:
            # Its own line, so a machinery defect is never called a generator
            # (`PL-Q4DF`, which let a blocked defect's rank pass here at all).
            print(
                f"  unblocks machinery defect {', '.join(defect_ids)}: blocked on this item, so"
                " its rank passes here - the generator tier, above every band but P0"
            )
    # The read `_flight` already made, whole: the kind and state of each hold
    # are what `FlightReport` has no room for. Empty under `--no-git`.
    if held := render.format_holds(_holdings(args), item.identifier, _now(args)):
        print(held)
    edits = tuple(e for e in _elsewhere(args, flight).editing if e.item_id == item.identifier)
    if edits and item.identifier not in flight.ids:
        # The weaker mark, and only where no hold is live: a lapsed claim above
        # holds nothing, so it does not silence this. A session that names an
        # item reaches `show` and nothing else, so before this the one thing it
        # could not learn here was that another branch had already written to
        # the file it was about to write to (`PL-N1JK`). Startable by
        # `Item.is_startable`, which `plan._startable` reads, and not in
        # flight, which the condition above already holds - so a closed or
        # blocked item is not invited to start (`PL-9F8B`, `PL-RJLQ`).
        print(render.format_queue_edit(edits, _now(args), startable=item.is_startable))
    if threads := _notes_threads(root, config, item.identifier):
        print(render.format_notes_threads(threads, item.identifier, config.notes_file))
    # Last before the brief, because the line it ends on past the threshold
    # asks for the brief to be read against the tree (`PL-TQN2`).
    if not closed:
        print(_since_filed(args, item, root, config))
    print()
    print(item.body.strip())
    # The sessions that worked a closed item, joined from the session ledger
    # at read time, so the item reads whole without a second copy of each
    # session's facts on it (`PL-70M6`). Not for an open item, which no
    # session has finished.
    if closed:
        git = _invocation(args).git
        joined = sessions.item_sessions(item, root, git, ask_git=git is not None)
        print()
        print(sessions.format_item_sessions(joined))
    # An id on a gate entry the walker declined reads as placed by no section
    # in the plan line above, so that line is qualified here, beside the other
    # reads this answer went without (`PL-L4X3`).
    status = _say_plan_unread(plan, render.PLACEMENT_SHORT)
    if line := _base_unread_line(args):
        print(line)
    _say_unread(args, flight)
    return status


def _say_held_elsewhere(args: argparse.Namespace, items: list[Item]) -> None:
    """Which branch holds an id this store lacks, and how to read its file there.

    An item captured and claimed on another branch is absent from this store
    until that branch merges, while `next` and `flight` already name it as a
    live claim - so the bare not-found line was a dead end at the moment a
    session asked about work another session holds (`PL-140X`). The holds are
    the lines `show` prints for an item it has. The file is found by the read
    `stranded` makes, without its fetch, as the holds were read without one.

    **An id no hold names is looked for on the branches too** (`PL-PV6H`). A
    capture on a branch nobody claims - one the digest lists under "Only on a
    branch" - is where a session reaches for `show` next, and it met the same
    dead end. So the miss pays the stranded read, which triage measured at
    about 0.3 s on the error path, and a hit pays nothing. Found there, it
    prints the branches and the recover line `stranded` gives, under the refs
    line where the refs are not this command's own fetch, since the recovery
    writes a file and a stale base is how that went wrong before (`PL-KBFN`).
    Silent where no branch has the id either, which is the ordinary typo.
    """
    # The id as `find_item` read it, so `show k7qx` finds the holds and the
    # branch copy that `show PL-K7QX` finds (`PL-4DK2`).
    key = as_identifier(args.item)
    held = render.format_holds(_holdings(args), key, _now(args))
    report = _stranded(items, args)
    found = next(
        (entry for entry in (report.items if report else ()) if entry.identifier.upper() == key),
        None,
    )
    if not held:
        if found is not None:
            print("No branch holds it, but its file is only on a branch, not in this checkout:")
            print(f"  only on: {', '.join(found.branches)}")
            if refs := _refs_line(args):
                print(f"  {refs}")
            print(f"  recover: git checkout {found.branches[0]} -- {found.path}")
        return
    print("It is held on a branch, and this checkout's store has no copy of it:")
    print(held)
    if found is None:
        print("  Its file was not found on a ref this checkout holds; `bin/docket stranded`")
        print("  fetches and names every item that exists only on a branch.")
        return
    for branch in found.branches:
        print(f"  read it: git show {branch}:{found.path}")


def _since_filed(args: argparse.Namespace, item: Item, root: Path, config: Config) -> str:
    """How long an open item has waited and what changed under its `touches` meanwhile.

    Here rather than only in the start mode's prose because `show` is what a
    session runs on every item it is about to start, however the item reached
    it - `next`, `next --oldest`, or the project owner naming it - so every
    start sees the facts without anybody remembering to look (`PL-TQN2`).

    An item with no `added:` says its age is unknown rather than printing
    nothing: an absent re-confirm line reads as "this item is young", which
    nothing established.
    """
    if item.added is None:
        return (
            "  filed: no `added:` date, so its age is not known -"
            " re-confirm the brief below against the tree before starting"
        )
    git = _invocation(args).git
    report = (
        SinceFiled.unread(root, item.touches, item.added, "`--no-git` asks git nothing")
        if git is None
        else since_filed(root, item.touches, item.added, runner=git)
    )
    return render.format_since_filed(report, args.today or date.today(), config.recheck_after_days)


def _notes_changed(root: Path, config: Config, git: GitRunner | None) -> bool | None:
    """Whether this branch has changed the notes file, or `None` where git cannot say.

    One read of the paths the branch changed against its base, committed or
    not, so a session editing the file meets the stale-thread advisory at the
    `make check` before its commit. `None` under `--no-git`, where no notes
    file is configured, and where the base does not resolve: `analyze` then
    reads the file as it did before `PL-JYX9`, since nothing says it is
    unchanged.
    """
    if not config.notes_file or git is None:
        return None
    try:
        return config.notes_file in changed_paths(root, default_base(root, runner=git))
    except GitUnanswered:
        return None


def _notes_threads(root: Path, config: Config, identifier: str) -> tuple[notes.Thread, ...]:
    """The notes threads naming this id, or nothing where the project keeps none.

    Silent in three cases, all of which are "there is nothing to say": no
    `notes_file` configured, no such file in this checkout, no thread naming
    the id. A line reporting any of them would print on almost every `show`
    and change no decision, which `CLAUDE.md` calls a defect in the check
    rather than thoroughness (`PL-7QKY`).
    """

    if not config.notes_file:
        return ()
    return notes.concerning(notes.read(root / config.notes_file), identifier)


def _print_observed(args: argparse.Namespace, item: Item, flight: FlightReport) -> None:
    """What branches are already changing, as against what items declared.

    Printed under the declared answer rather than folded into it. The two are
    different kinds of evidence - a prediction written before the work, and a
    measurement taken during it - and a reader deciding whether to start needs
    to know which one fired, because only the second says the collision has
    already happened.
    """
    print()
    print("  Already changed on a branch in flight (observed, not declared):")
    inv = _invocation(args)
    if inv.git is None:
        # "Nothing has touched these files yet" would be a claim about a read
        # that was never made.
        print(f"    {NO_GIT}")
        return
    files = files_in_flight(inv.root, flight, runner=inv.git)
    observed = observed_conflicts(item, files)
    for entry in observed:
        print(f"    {entry.describe()} has changed:")
        for path in entry.paths:
            print(f"      {path}")
    if not observed:
        print("    nothing - which means no branch has touched these files *yet*,")
        print("    not that none will; and it says nothing about files this item")
        print("    touches without having declared them")
    if not files.known:
        print(f"    (this reading is partial: {files.declined})")
    if files.unreadable:
        print(f"    ({len(files.unreadable)} ref(s) unread: {', '.join(files.unreadable)})")


def _print_shared_files(conflicts: list[Conflict]) -> None:
    """The shared-file tier, one line per path rather than one per item.

    `shared_by_path` decides the grouping and the order; this only prints it.
    """
    groups = shared_by_path(conflicts)
    if not groups:
        print("    nothing")
        return
    for path, identifiers in groups:
        count = len(identifiers)
        print(f"    {path} - {count} item{'' if count == 1 else 's'}: {', '.join(identifiers)}")


def cmd_concurrent(args: argparse.Namespace) -> int:
    """What can be worked alongside what.

    Reports what is ruled out and why, never what is certified safe: the
    file lists are predictions made when each item was written, so an absence
    of declared overlap is an absence of evidence rather than evidence of
    absence.

    **The bare batch offers only what `next` ranks** (`plan.offerable`), and
    names the decisions and the work in flight beneath it on `next`'s own two
    lines (`PL-4ZK8`, project owner, 2026-09-27, ratified, over marking them in
    the batch the way `[IN FLIGHT]` marked one). The batch is what a fan-out
    pastes, so each row is a session started, and `PL-JW39`'s reason for
    keeping a decision out of `next`'s picks - a session handed one can only
    read it and stop - is paid there once per session. A blocked item gets no
    line, as under `next`: its own `blocked-by` names its next step. The `<id>`
    form keeps its `[IN FLIGHT]` flag, because there a free item somebody is
    already working is part of the answer rather than an offer.

    **`--in-scope` narrows that batch to the current step's scope** - what
    `Scope.placement` puts there, the gate's entries while a gate is being
    cleared - after `offerable`, so the startable rule is not rebuilt, and
    `--limit` fills out from the narrowed population. A session clearing the
    gate can then ask for N startable entries that do not collide, which took a
    throwaway script over every entry's front matter before (`PL-7B3G`). Where
    no step scope can be read it offers nothing rather than the whole queue,
    and a plan list not read whole is named as `picks` names it. It narrows the
    bare batch alone: an item's collisions include work outside the step, so
    the `<id>` form refuses the flag rather than hide them.
    """
    items, config, replaced = _load_to_read(args)
    today = args.today or date.today()
    report = analyze(items, today, config)
    flight = _flight(args)
    candidates = sorted(report.open_items, key=lambda i: i.sort_key())

    if args.item:
        if args.in_scope:
            print(
                "`--in-scope` narrows the bare batch only: an item's collisions include work "
                "outside the step's scope, so it is not applied to one. "
                f"`docket concurrent --in-scope` gives the batch, `docket concurrent {args.item}` "
                "the collisions."
            )
            return 1
        item = find_item(items, args.item)
        if item is None:
            print(f"no item matching '{args.item}'")
            return 1
        conflicts = conflicts_for(item, candidates)
        by_strength = {
            strength: [c for c in conflicts if c.strength == strength]
            for strength in (ORDERING, SAME_FILE, SAME_AREA)
        }
        blocked_ids = {c.other.identifier for c in conflicts}
        free = [
            c
            for c in candidates
            if c.identifier != item.identifier and c.identifier not in blocked_ids
        ]
        print(f"{item.identifier} {item.title}")
        if not item.touches:
            print("  declares no `touches`; nothing can be ruled out for it")
        print()
        print("  Cannot run alongside:")
        for conflict in by_strength[ORDERING] or []:
            print(f"    {conflict.describe()}")
        if not by_strength[ORDERING]:
            print("    nothing")
        print()
        print("  Shares a file - proceed, and land the smaller change first:")
        print("    (by path, rarest first: a path few items declare is the strong evidence)")
        _print_shared_files(by_strength[SAME_FILE])
        print()
        print("  Same area only - one declaration is coarser than the other:")
        for conflict in by_strength[SAME_AREA] or []:
            print(f"    {conflict.describe()}")
        if not by_strength[SAME_AREA]:
            print("    nothing")
        print()
        print("  No declared overlap (not a guarantee - verify before starting both):")
        for other in free:
            flag = " [IN FLIGHT]" if other.identifier in flight.ids else ""
            print(f"    {other.identifier} {other.title}{flag}")
        if not free:
            print("    nothing")
        _print_observed(args, item, flight)
        _say_read_from_base(args, replaced)
        _say_unread(args, flight)
        return 0

    # `--limit` fills out from the same population, so it cannot reach past it.
    startable = offerable(candidates, flight.ids)
    drawn = ""
    plan: Wave | None = None
    if args.in_scope:
        root = _invocation(args).root
        plan = _plan(root, items, config)
        refusal = _unscoped(root, config, plan)
        if refusal or plan is None:
            print(refusal)
            _say_read_from_base(args, replaced)
            _say_unread(args, flight)
            return 1
        startable = [i for i in startable if plan.scope.placement(i.identifier) == IN_SCOPE]
        drawn = f", drawn only from work {step_scope(plan.scope)}"
    batch = parallel_batch(startable, args.limit)
    print(f"A batch that can be worked at once ({len(batch)} items, best-first){drawn}:")
    ordered = False
    for position, item in enumerate(batch):
        print(f"  {item.priority} {item.identifier} {item.title}")
        shared: dict[str, list[str]] = {}
        for conflict in conflicts_for(item, batch[:position]):
            for path in conflict.paths:
                shared.setdefault(path, []).append(conflict.other.identifier)
        ordered = ordered or bool(shared)
        for path, others in shared.items():
            print(f"      shares {path} with {', '.join(others)}")
    print()
    if ordered:
        print("Indented lines mark a shared file: those two are still both startable,")
        print("but decide which merges first rather than finding out at the merge.")
        print("Everything else here has no declared overlap - which is not a guarantee:")
    else:
        print("No declared overlap between these. That is not a guarantee: `touches` is")
    print("a prediction made when each item was written, so verify before starting.")
    waiting = sequenceable(startable, batch)
    if waiting and args.limit is None:
        count = len(waiting)
        print()
        print(f"Outside the batch is not refused: {count} more items share a file with")
        print("something above, which orders the work rather than forbidding it.")
        scoped = " --in-scope" if args.in_scope else ""
        print(f"`docket concurrent{scoped} --limit N` fills the batch out with them.")
    pending = awaiting_decision(items, flight.ids)
    if pending or flight.ids:
        print()
    limit = NEXT_LIMIT if args.limit is None else args.limit
    _say_decisions(pending, today, limit, NAMED_NOT_OFFERED)
    if flight.ids:
        print(render.format_excluded(flight.ids, _holdings(args)))
    # A gate entry carried on past its line is read short, and the scope with
    # it, so a batch drawn from that scope may be missing work (`PL-GMR6`).
    _say_read_from_base(args, replaced)
    status = _say_plan_unread(plan)
    _say_unread(args, flight)
    return status


def _say_plan_unread(plan: Wave | None, short: str = render.COUNT_SHORT) -> int:
    """Name each plan list entry not read whole, as `wave` does; 1 where one was.

    `short` is what the list read short costs the answer above it. The exit
    status is the caller's, so an answer drawn from a partial plan is never
    handed over at 0 (`PL-GMR6`, `PL-L4X3`).
    """
    lines = render.plan_unread_lines(plan.unread, short) if plan is not None else []
    for line in lines:
        print(line)
    return 1 if lines else 0


def _unscoped(root: Path, config: Config, plan: Wave | None) -> str:
    """Why `concurrent --in-scope` has no step scope to draw from, or `""` where it has one.

    Each answer offers nothing rather than the whole queue: a batch drawn from
    everything under a flag that asked for the step's scope would hand a
    fan-out work the step does not include, with nothing saying so. A plan with
    no milestone for its beat - one waiting to be scoped - places nothing, which
    `Scope.placement` would read as an empty batch rather than a missing scope.
    """
    if not (root / config.roadmap_file).is_file():
        return f"no {config.roadmap_file} to read: there is no step for `--in-scope` to draw from"
    if plan is None:
        return (
            f"{config.roadmap_file} could not be read as a plan, so `--in-scope` offers "
            "nothing; `docket wave` says what is wrong"
        )
    if not plan.scope.anchor:
        return (
            "the plan names no milestone for the step the project is on, so `--in-scope` "
            "has no scope to draw from and offers nothing; `docket wave` says which beat is due"
        )
    return ""


def cmd_status(args: argparse.Namespace) -> int:
    """The project at feature altitude, plus whether a release is worth cutting.

    The flight report is read first because it is what fetches (`_snapshot`),
    and the cut read and the tag read after it both answer from those refs.
    The cut is read only where the survey would otherwise print an offer, as
    the digest reads it only beside its own (`_cuts`).
    """
    items, config, replaced = _load_to_read(args)
    report = analyze(items, args.today or date.today(), config)
    root = _invocation(args).root
    current = read_version(root / config.version_file)
    ready = readiness(items, current, config.minor_classes)
    flight = _flight(args)
    interrupted = _interrupted(root, items, current)
    plan = _plan(root, items, config)
    rendered = render.format_status(
        report,
        ready,
        flight,
        plan,
        interrupted=interrupted,
        cuts=_cuts(root, config, args) if ready.shippable and not interrupted else None,
        descriptions=dict(config.feature_descriptions),
    )
    print(rendered if rendered else "Nothing open.")
    _say_read_from_base(args, replaced)
    _say_snapshot(args)
    # `format_status` names a plan list read short beneath the survey, which
    # may then have left a mark off an id the roadmap places (`PL-L4X3`).
    return 1 if plan is not None and plan.unread else 0


def cmd_next(args: argparse.Namespace) -> int:
    """What to work on now, and why.

    Answers the question the queue exists to answer, so that "let\'s work on
    something" needs no reading. Preference goes to what the roadmap\'s current
    step includes, then to work that finishes a feature already underway,
    because a shipped feature is worth more than equal progress spread across
    several.

    The plan is read for the same reason `wave` reads it: without it, the
    command whose name promises the answer ranks strictly by band and leads
    with work the current step excludes. An unreadable or absent roadmap leaves
    `_plan` returning `None`, and the ranking falls back to what it was.

    An optional lane narrows the answer to one half of the project, so a
    session on the simulator and a session on the apparatus can both ask "what
    next" and never be handed the same item. With no lane named, the answer is
    the lane the project's `focus` declares, and the first line says so. `all`
    ranks the whole queue, which is also the answer where no focus is declared
    (`PL-2X23`).

    `--oldest` asks a different question of the same queue - owed work in the
    order it has waited - and `_next_oldest` answers it. It ranks the whole
    queue unless a lane is named, because the work a focus leaves out is part
    of what has been forgotten.

    Work waiting on a decision is named beneath the picks rather than ranked
    among them (`plan.awaits_decision`), oldest first and cut to `--limit`,
    the line `--oldest` already printed. It is printed when nothing else is
    ready too, since a queue whose startable work is all decisions would
    otherwise answer "nothing is ready" and say no more.
    """
    # Ranked from the default branch's copy of any item it moved since this
    # working tree forked, so an item another session closed and merged is not
    # offered from a copy that predates it (`PL-Y48N`).
    items, config, replaced = _load_to_read(args)
    focused = args.lane is None and bool(config.focus) and not args.oldest
    lane = config.focus if focused else None if args.lane == "all" else args.lane
    if lane is not None and not config.workflow_paths:
        print(
            f"Cannot answer for the '{lane}' lane: no `workflow_paths` are declared in "
            f"{CONFIG_NAME}, so no item can be placed on either side of the project."
        )
        print(
            "Declare the paths holding the development apparatus there, or ask "
            "`docket next all` for the whole queue."
        )
        return 1
    root = _invocation(args).root
    # The grooming count printed at the foot of a pick is the same claim the
    # digest's is, so it is built from the same inputs (`_complete_report`).
    report = _complete_report(root, items, config, args)
    plan = _plan(root, items, config)
    milestones = _milestones(root, config)
    flight = _flight(args)
    if args.oldest:
        return _next_oldest(items, flight, config, args, plan, lane, report, replaced)
    picks = recommend(
        items,
        flight.ids,
        effort=args.effort,
        limit=args.limit,
        scope=plan.scope if plan is not None else None,
        lane=lane,
        workflow_paths=config.workflow_paths,
        generator_paths=config.generator_paths,
        delegation=config.delegation(),
        model_evidence=config.model_evidence,
        models=config.models,
    )
    pending = awaiting_decision(
        items, flight.ids, effort=args.effort, lane=lane, workflow_paths=config.workflow_paths
    )
    held = held_back_by_gate(
        items,
        flight.ids,
        scope=plan.scope if plan is not None else None,
        effort=args.effort,
        lane=lane,
        workflow_paths=config.workflow_paths,
    )
    today = args.today or date.today()
    where = f" in the {lane} lane" if lane else ""
    if focused:
        where += f", the `focus` {CONFIG_NAME} declares (`docket next all` ranks the whole queue)"
    if not picks:
        print(f"Nothing is ready to start{where}.")
        _say_held_back(held, plan, args.limit)
        _say_decisions(pending, today, args.limit, NAMED_NOT_OFFERED)
        if report.untriaged:
            print(f"{len(report.untriaged)} untriaged item(s) are waiting: `docket list`.")
        _say_promotable(items, milestones)
        _say_unranked_generators(items, flight.ids, milestones, config.generator_paths)
        _say_recurring(items, flight.ids)
        _say_lane_holdouts(items, flight, config, args, lane)
        _say_read_from_base(args, replaced)
        status = _say_plan_unread(plan, render.PLACEMENT_SHORT)
        _say_unread(args, flight)
        return status
    print(f"{render.open_count(report)} open. Suggested next{where}:\n")
    for index, pick in enumerate(picks, start=1):
        print(f"  {index}. {pick.describe()}\n")
    _say_held_back(held, plan, args.limit)
    _say_decisions(pending, today, args.limit, NAMED_NOT_OFFERED)
    if flight.ids:
        print(render.format_excluded(flight.ids, _holdings(args)))
    _say_promotable(items, milestones)
    _say_unranked_generators(items, flight.ids, milestones, config.generator_paths)
    _say_recurring(items, flight.ids)
    _say_lane_holdouts(items, flight, config, args, lane)
    _say_answer_lane(items, flight, config, args, plan, lane, picks[0].item)
    if report.advisories:
        print(
            f"{len(report.advisories)} grooming advisory(ies) pending; `docket check` to see them."
        )
    _say_read_from_base(args, replaced)
    # The scope ranks every pick above, and an id on a gate entry the walker
    # declined drops out of it, so the order may be wrong too (`PL-L4X3`).
    status = _say_plan_unread(plan, render.PLACEMENT_SHORT)
    _say_unread(args, flight)
    return status


def _next_oldest(
    items: list[Item],
    flight: FlightReport,
    config: Config,
    args: argparse.Namespace,
    plan: Wave | None,
    lane: str | None,
    report: Report,
    replaced: dict[str, tuple[Item, BaseCopy]],
) -> int:
    """`docket next --oldest`: owed work in the order it has waited.

    A different question of the same queue, and `plan.longest_waiting` carries
    why it is asked. The ranking a bare `docket next` prints is untouched by
    the flag. The last line names that ranking's own pick, in the lane
    footer's shape, so a session handed off-gate work by age is never handed
    it silently.
    """
    today = args.today or date.today()
    scope = plan.scope if plan is not None else None
    waiting = longest_waiting(
        items,
        flight.ids,
        today=today,
        new_work_classes=config.new_work_classes,
        debt_classes=config.debt_classes,
        effort=args.effort,
        limit=args.limit,
        scope=scope,
        lane=lane,
        workflow_paths=config.workflow_paths,
        generator_paths=config.generator_paths,
        delegation=config.delegation(),
        model_evidence=config.model_evidence,
        models=config.models,
    )
    where = f" in the {lane} lane" if lane else ""
    if waiting.picks:
        print(f"{render.open_count(report)} open. Owed work{where}, longest-waiting first:\n")
        for index, pick in enumerate(waiting.picks, start=1):
            print(f"  {index}. {pick.describe()}\n")
    else:
        print(f"No owed work is ready to start{where}.")
    _say_decisions(waiting.decisions, today, args.limit, NAMED_NOT_AGED)
    if waiting.new_work:
        print(
            f"Left out as new work, classed {' or '.join(config.new_work_classes)}: "
            f"{waiting.new_work} item(s), which `docket next all` still ranks."
        )
    if flight.ids:
        print(render.format_excluded(flight.ids, _holdings(args)))
    _say_promotable(items, _milestones(_invocation(args).root, config))
    # The lane's set-aside count is taken over the owed work alone, so it
    # describes the answer above rather than a queue it was never drawn from.
    owed = [i for i in items if not is_new_work(i, config.new_work_classes, config.debt_classes)]
    _say_lane_holdouts(owed, flight, config, args, lane)
    _say_plan_pick(items, flight, config, args, scope, lane)
    _say_read_from_base(args, replaced)
    status = _say_plan_unread(plan, render.PLACEMENT_SHORT)
    _say_unread(args, flight)
    return status


#: Why `_say_decisions` names rather than ranks, under bare `next` and under
#: `--oldest`. The first clause is one rule (`plan.awaits_decision`); the
#: second is what ranking would do under each order, which differs.
NAMED_NOT_OFFERED = (
    "Not ranked above - each one's next step is the project owner's answer rather than "
    "a session's work, so a session handed one as a pick could only read it and stop."
)
NAMED_NOT_AGED = (
    "Not ranked above - each one's next step is the project owner's answer rather than "
    "a session's work, and ranked by age the oldest would hold the top for good."
)

#: `next`'s default `--limit`, and the cut on the decisions line a bare
#: `concurrent` prints, so the two name the same decisions.
NEXT_LIMIT = 3


def _say_held_back(held: list[Item], plan: Wave | None, limit: int) -> None:
    """Name the milestone work `next` did not offer because the gate is not yet clear.

    Named rather than hidden, for the reason `_say_decisions` names a decision:
    the work exists and is startable, and the roadmap is what holds it
    (`plan.held_back`, `PL-JF22`).
    """
    if not held or plan is None or plan.scope is None:
        return
    shown = ", ".join(item.identifier for item in held[:limit])
    rest = len(held) - limit
    more = f", and {rest} more" if rest > 0 else ""
    print(
        f"Held back until the gate clears ({len(held)}): {shown}{more}. Each is in "
        f'{plan.scope.anchor}\'s Required scope, and ROADMAP.md § "The cadence" clears the '
        "gate before the milestone is built; `docket picks` says what waits on each."
    )


def _say_decisions(decisions: list[Item], today: date, limit: int, because: str) -> None:
    """Name the work waiting on a decision, oldest first, beneath the picks.

    Named and never ranked, for the reason `plan.awaits_decision` gives, and
    printed under bare `next` and under `--oldest` alike. Cut to the picks' own
    limit with the rest counted, so a store holding forty open decisions prints
    one line rather than forty.
    """
    if not decisions:
        return
    shown = ", ".join(
        f"{item.identifier} ({waiting_since(item, today)})" for item in decisions[:limit]
    )
    rest = len(decisions) - limit
    more = f", and {rest} more (`--limit` shows them)" if rest > 0 else ""
    print(f"Waiting on a decision, oldest first ({len(decisions)}): {shown}{more}.")
    print(f"  {because}")


def _say_plan_pick(
    items: list[Item],
    flight: FlightReport,
    config: Config,
    args: argparse.Namespace,
    scope: Scope | None,
    lane: str | None,
) -> None:
    """Name the plan's own pick under `--oldest`'s, with the command that explains it.

    The lane footer's shape (`_say_answer_lane`), for the rule the `docket`
    skill's picking mode states: recommending off-gate work is allowed, and is
    never silent about being off-gate. Asked with the same lane and effort, so
    the two answers are one question put two ways.
    """
    found = recommend(
        items,
        flight.ids,
        effort=args.effort,
        limit=1,
        scope=scope,
        lane=lane,
        workflow_paths=config.workflow_paths,
        generator_paths=config.generator_paths,
        delegation=config.delegation(),
    )
    if not found:
        return
    top = found[0].item
    command = f"docket next {lane or 'all'}"
    if args.effort:
        command += f" --effort {args.effort}"
    where = f" in the {lane} lane" if lane else ""
    because = _band_and_place(scope, top)
    print(f"The plan's own pick{where} is {top.identifier} ({because}): `{command}`.")


def _say_promotable(items: list[Item], milestones: MilestoneStates | None) -> None:
    """Name the blocked items whose every recorded blocker has since closed.

    `recommend` cannot offer them - `plan._startable` filters on `status` - and
    `docket check` named them only in an advisory until `PL-2349` made it an
    error, which is a command a session picking work has no reason to run.
    `next` prints the *number* of advisories pending and not the ids, so on
    2026-09-17 the one item that
    would have unblocked three more of v0.5.0's own scope was reachable only by
    reading `blocked-by` on five items and resolving each root by hand
    (`PL-6T44`).

    Printed on the empty ranking too, and that is the case it exists for: a
    lane whose whole remainder is stale `blocked` says "nothing is ready to
    start" while naming nothing a session could do about it.

    Named, never ranked. `plan.promotable` carries the count that settled it -
    6 of 13 were genuinely startable, and ranking the other 7 would have put an
    unbuildable item into `P1` and onto the debt gate.

    Since the error, a non-empty line means a closure reached this checkout
    without its move: a branch mid-close-out, or two pull requests that each
    passed alone, one closing a blocker and one adding the edge. So it says
    whose move it is rather than offering it as a choice.
    """
    candidates = promotable(items, milestones)
    if not candidates:
        return
    print(
        f"Blocked on paper only, every recorded blocker closed: "
        f"{', '.join(item.identifier for item in candidates)}."
    )
    print(
        "  Not ranked above - a closed blocker is not evidence that nothing else holds an "
        "item, and 7 of 13 measured this way were held by something the field could not "
        "see. `docket check` refuses the state, so the pull request that closed the "
        "blocker moves each: `docket set <id> --status ready` with its `--payoff`, or "
        "what is really holding it recorded in `blocked-by`."
    )


def _say_recurring(items: list[Item], in_flight: Collection[str]) -> None:
    """Name the open items the store has now absorbed three or more filings of.

    The counter's only output, and the design's whole point of restraint
    (project owner, 2026-09-20, ratified, over raising the matched item's
    `priority:`). `CLAUDE.md` ranks a root cause above every band but `P0`
    because "every session it stands through pays it again", and three separate
    sessions filing the same defect is that sentence measured rather than
    asserted - but the count is built from a title-similarity match, and
    `README.md` refuses to let one of those write `root-cause-of:` at all. So
    the line names the cluster and stops. A reader opens the briefs and writes
    the claim, or does not.

    Printed beside `_say_promotable` and for the same reason: `docket check`
    can only ever report this in an advisory, and a session picking work has no
    reason to run the checker.

    Takes the flight ids the ranking above already excluded on, because the
    claim a reader would write only moves a queue position and an item on a
    branch has none left to move (`PL-CJ5R`). Required rather than defaulted:
    both call sites hold the report, and a caller that quietly passed nothing
    would print the offer this argument exists to withhold.
    """
    candidates = recurring(items, in_flight)
    if not candidates:
        return
    # The chain's count and filings, which `recurring` ranked on, so a
    # candidate is never printed with the count of one item alone (`PL-RX3H`).
    chains = recurrence_chains(items)
    print("Filed more than once, and never promoted for it:")
    for item in candidates:
        filed = chains[item.identifier]
        print(f"  {item.identifier} ({len(filed)} filings: {', '.join(filed)})")
    print(
        "  Not ranked above - the count comes from a title match, which may not buy a "
        "promotion. Read them against each other, and where they are one mechanism, "
        "record it: `docket set <id> --root-cause-of <ids> --generator <verdict> "
        "--misread <fact>`, the three fields `docket check` asks of a head."
    )


#: What a reader does about a blocked live head nothing ranks, shared by `next`
#: and `show` so the two surfaces cannot prescribe different remedies.
UNRANKED_REMEDY = (
    "a blocked head's rank passes one edge down, to the open items its own "
    "`blocked-by` names, and not along a chain nobody wrote for that. Where startable "
    "work sits behind it, write that work into the head's `blocked-by` and the rank "
    "passes there"
)


def _waiting_on(
    found: UnrankedGenerator, items: list[Item], milestones: MilestoneStates | None
) -> str:
    """What an unranked head waits on, each entry marked with why it carries nothing.

    A milestone is marked by what the roadmap says of it, and by what could not
    be read where it could not: `unranked_generators` has already dropped the
    ones that cleared, so what is left is unscoped, or ships with the head.
    """
    head = found.head
    if not found.waiting_on:
        if not [entry for entry in head.blocked_by if entry != head.identifier]:
            return "names no blocker in its `blocked-by` but itself, so nothing can carry its rank"
        cleared = "has closed or been scoped" if head.blocking_milestones else "has closed"
        return f"waits on nothing still open: every blocker its `blocked-by` names {cleared}"
    by_id = {item.identifier: item for item in items if item.identifier}
    parts = []
    for entry in found.waiting_on:
        if entry in head.blocking_dates:
            parts.append(f"{entry} (a date it cannot start before)")
        elif entry in head.blocking_milestones:
            if milestones is None:
                parts.append(f"{entry} (a milestone; the roadmap was not read to say if scoped)")
            elif milestones.is_cleared(entry):
                parts.append(f"{entry} (a milestone whose scope names it, so it waits to ship)")
            else:
                parts.append(f"{entry} (a milestone not yet scoped)")
        elif entry not in by_id:
            parts.append(f"{entry} (not in the store)")
        else:
            parts.append(f"{entry} ({by_id[entry].status})")
    said = f"waits on {', '.join(parts)}"
    if found.behind:
        said += f"; startable or in flight behind them: {', '.join(found.behind)}"
    return said


def _say_unranked_generators(
    items: list[Item],
    in_flight: Collection[str],
    milestones: MilestoneStates | None,
    generator_paths: tuple[str, ...] = (),
) -> None:
    """Name the blocked live generator heads whose rank reaches nothing offered.

    The generator tier's own silent failure, printed beside `_say_promotable`
    for its reason: `next` is where a session choosing work looks, and a
    generator ranked by nothing is absent from the list above without a word
    (`PL-4RK2`). Named, never ranked - `plan.unranked_generators` says why the
    chain is not followed.

    Takes the flight ids the ranking excluded on: a blocker being worked on a
    branch is paying the head's edge down, so the head is not named for it.
    """
    found = unranked_generators(
        items, in_flight, milestones=milestones, generator_paths=generator_paths
    )
    if not found:
        return
    # A machinery defect is named here as a head is (`PL-Q4DF`), and says which
    # it is: "root cause of 0 items" would describe no claim it makes.
    if all(entry.generator for entry in found):
        heads = "A live generator" if len(found) == 1 else "Live generators"
    else:
        heads = (
            "An item on the generator tier" if len(found) == 1 else "Items on the generator tier"
        )
    print(f"{heads} that nothing ranks - blocked, and no item it waits on can start:")
    for entry in found:
        if entry.generator:
            claim = f"root cause of {len(entry.head.root_cause_of)} items"
        else:
            claim = "a defect in the generator machinery"
        said = _waiting_on(entry, items, milestones)
        print(f"  {entry.head.identifier} ({claim}) {said}")
    print(f"  Not ranked above - {UNRANKED_REMEDY}.")


def _tier_rank(
    item: Item,
    standing: Standing,
    items: list[Item],
    lifted: dict[str, tuple[Item, ...]],
    in_flight: Collection[str],
    root: Path,
    config: Config,
) -> str:
    """Where an item's own tier rank stands, for the line under its claim.

    Read from `plan.tier_standings` rather than from the status, so the line
    under a `generator:` verdict and the one under an `impairs-generators:`
    claim cannot disagree with each other or with `next` (`PL-Q4DF`).
    """
    if standing.state == HELD:
        return "    ranked on the generator tier - above every band but P0"
    if standing.state == NOWHERE:
        return (
            "    untriaged, so ranked nowhere until triage seats it"
            " - then on the generator tier, above every band but P0"
        )
    return _blocked_head_rank(
        item, items, lifted, in_flight, _milestones(root, config), config.generator_paths
    )


def _blocked_head_rank(
    head: Item,
    items: list[Item],
    lifted: dict[str, tuple[Item, ...]],
    in_flight: Collection[str],
    milestones: MilestoneStates | None,
    generator_paths: tuple[str, ...] = (),
) -> str:
    """Where a blocked live head's rank is now, for the line under its verdict.

    `show` said "ranked on the generator tier" of the head itself, which a
    blocked item is not, and named none of the blockers carrying the rank
    instead (`PL-4RK2`). Three answers, and each says which it is: ranked by
    nothing, in the shapes `plan.unranked_generators` names; carried by the
    open items `generator_blockers` lifts, each marked where it cannot be
    offered yet; or in flight, where no open item in this checkout carries it.
    """
    unranked = next(
        (
            u
            for u in unranked_generators(
                items, in_flight, milestones=milestones, generator_paths=generator_paths
            )
            if u.head.identifier == head.identifier
        ),
        None,
    )
    if unranked is not None:
        return (
            f"    blocked, and ranked by nothing: it {_waiting_on(unranked, items, milestones)}."
            f"\n    {UNRANKED_REMEDY[:1].upper()}{UNRANKED_REMEDY[1:]}."
        )
    by_id = {item.identifier: item for item in items if item.identifier}
    carriers = []
    for blocker in dict.fromkeys(head.blocking_items):
        if not any(h.identifier == head.identifier for h in lifted.get(blocker, ())):
            continue
        state = by_id[blocker].status
        if blocker in in_flight:
            carriers.append(f"{blocker} (in flight)")
        elif state in ("blocked", "untriaged"):
            carriers.append(f"{blocker} ({state})")
        else:
            carriers.append(blocker)
    if not carriers:
        return (
            "    blocked, so not ranked itself - no open item in this checkout carries its"
            " rank, and the work is in flight"
        )
    return (
        "    blocked, so not ranked itself - its rank, above every band but P0, passes to"
        f" the open items it waits on: {', '.join(carriers)}"
    )


def _say_lane_holdouts(
    items: list[Item],
    flight: FlightReport,
    config: Config,
    args: argparse.Namespace,
    lane: str | None,
) -> None:
    """Name the startable work no lane could claim, whenever a lane was asked for.

    Printed rather than left implicit because a lane is a filter, and a filter
    that silently drops a fifth of the queue is how work goes missing. Both
    kinds are recoverable and the sentences say how: an item reaching both
    halves is waiting for a session that can hold the whole change, and an item
    declaring no `touches` is waiting for somebody to write one.
    """
    if lane is None:
        return
    held = set_aside(items, flight.ids, workflow_paths=config.workflow_paths, effort=args.effort)
    if held.crossing:
        print(
            f"Set aside, reaching both halves ({len(held.crossing)}): "
            f"{', '.join(sorted(i.identifier for i in held.crossing))}. "
            f"`docket next all` offers these."
        )
    if held.unplaced:
        print(
            f"Set aside, declaring no `touches` ({len(held.unplaced)}): "
            f"{', '.join(sorted(i.identifier for i in held.unplaced))}. "
            f"No lane can place these until they declare one."
        )


def _band_and_place(scope: Scope | None, item: Item) -> str:
    """The band and the gate relation - what "why this one" reduces to in a footer.

    Both are facts in the store rather than readings of it, which is what
    keeps this on the right side of scripting the judgment: the tool says
    where the item stands, and what the work buys stays prose somebody
    wrote. Before `PL-Z27P` the lane footer offered the other lane's pick as
    a bare id and title, so the one place the project owner meets the
    workflow lane carried no ranking information at all.
    """
    clause = placement_clause(scope, item.identifier)
    return f"{item.priority}, {clause}" if clause else item.priority


def _say_answer_lane(
    items: list[Item],
    flight: FlightReport,
    config: Config,
    args: argparse.Namespace,
    plan: Wave | None,
    lane: str | None,
    top: Item,
) -> None:
    """Name which lane the unfiltered answer sits in, and the other lane's pick.

    The mirror of `_say_lane_holdouts`, and it exists because that asymmetry
    is a defect: asking for a lane says what the lane hid, while asking for
    none said nothing about lanes at all - in the one call that hands over an
    answer, and the first command a session runs.

    That is where `PL-0D4X` went wrong. A session opened with the prompt "Next
    workflow item" ran the bare command, was handed the whole queue's top pick,
    and started it; the pick was product-lane work, correctly ranked, and
    nothing in front of the session said which half of the project it was in.
    The digest names both lanes at startup, but it is read once, it scrolls
    away, and it frames the split as advice "for a second session" rather than
    as an answer to a lane the prompt has already named.

    So this prints the fact the caller cannot get anywhere else - the lane of
    the answer they were just given - and the other lane's own pick beside it,
    which is what makes the mismatch visible without a second command. It says
    nothing when no boundary is declared, for the reason `Item.lane` fails
    closed: a project that has not drawn the line gets no lane rather than one
    drawn on its behalf.
    """
    if lane is not None or not config.workflow_paths:
        return

    def pick_for(wanted: str) -> Item | None:
        found = recommend(
            items,
            flight.ids,
            effort=args.effort,
            limit=1,
            scope=plan.scope if plan is not None else None,
            lane=wanted,
            workflow_paths=config.workflow_paths,
            generator_paths=config.generator_paths,
            delegation=config.delegation(),
        )
        return found[0].item if found else None

    scope = plan.scope if plan is not None else None

    def name(wanted: str) -> str:
        # The payoff on its own line rather than inside the parentheses beside
        # the band: it is a sentence, and the marks in there are tokens. A
        # pick carrying none prints as it always did, so this costs a line
        # only where there is something to read on it.
        found = pick_for(wanted)
        if found is None:
            return "nothing startable"
        named = f"{found.identifier} ({_band_and_place(scope, found)}): {found.title}"
        return f"{named}\n  - payoff: {found.payoff}" if found.payoff else named

    top_lane = top.lane(config.workflow_paths)
    if top_lane in SELECTABLE_LANES:
        other = next(one for one in SELECTABLE_LANES if one != top_lane)
        because = _band_and_place(scope, top)
        print(
            f"Lane of this answer: {top.identifier} is {top_lane} work ({because}).\n"
            f"The {other} lane's own pick is {name(other)}\n"
            f"  - `docket next {other}` for its reason."
        )
        return

    # Crossing and unplaced work is nobody's lane, so there is no "the other
    # lane" to name and both are printed. The sentence says which of the two
    # it is, because they are recovered differently: a crossing item wants a
    # session that can hold the whole change, an unplaced one wants a `touches`.
    unplaceable = "reaches both halves" if top_lane == LANE_CROSSING else "declares no `touches`"
    named = "\n  ".join(f"{one}: {name(one)}" for one in SELECTABLE_LANES)
    print(
        f"Lane of this answer: {top.identifier} {unplaceable}, so no lane places it. "
        f"By lane:\n  {named}"
    )


def cmd_gate(args: argparse.Namespace) -> int:
    """Every open debt item in the store, split by feature and by lane: what a freeze starts from.

    `ROADMAP.md` records the frozen list by hand, and doing that means reading
    every open item's classes and status and splitting the result by scope,
    then by the lane each item is worked in. That is decidable, so it is
    decided here; freezing the list stays the deliberate act it is meant to
    be, and this command writes nothing.

    The roadmap is read for one thing: the last frozen list, whose open
    entries that are not debt the freeze carries too (`PL-JV5Q`). A roadmap
    that cannot be read is said so, rather than read as one holding none.
    """
    items, config, replaced = _load_to_read(args)
    roadmap = _invocation(args).root / config.roadmap_file
    frozen_list = None
    unread = ""
    if roadmap.is_file():
        try:
            frozen_list = latest_gate(roadmap.read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError) as error:
            unread = f"{config.roadmap_file} could not be read ({error})"
    computed = gate(
        items,
        args.feature or "",
        config.debt_classes,
        workflow_paths=config.workflow_paths,
        frozen_list=frozen_list,
    )
    print(render.format_gate(computed, config.debt_classes))
    if unread:
        print(f"Not listed: the last frozen list's open entries that are not debt - {unread}.")
    _say_read_from_base(args, replaced)
    return 0


def cmd_feature(args: argparse.Namespace) -> int:
    """Progress by feature, so a half-finished one is visible as such.

    Each feature's line in the registry follows its heading, so the answer
    says what the group is for as well as how far it has got (`PL-Q3BN`).
    """
    items, config, replaced = _load_to_read(args)
    if args.similar:
        if args.name:
            print("`--similar` lists across every feature and takes no name.")
            return 1
        print(_similar_report(items, config, _invocation(args).tracked))
        _say_read_from_base(args, replaced)
        return 0
    groups = features(items)
    if not groups:
        print("no items are assigned to a feature")
        _say_read_from_base(args, replaced)
        return 0
    if args.name and args.name not in groups:
        print(f"no feature named '{args.name}'")
        return 1
    wanted = [groups[args.name]] if args.name else list(groups.values())
    for feature in sorted(wanted, key=lambda f: (-f.progress, f.name)):
        state = "complete" if feature.is_complete else f"{len(feature.open_items)} left"
        print(f"{feature.name}: {len(feature.done)}/{len(feature.items)} done ({state})")
        description = config.describe_feature(feature.name)
        if description:
            print(f"  {description}")
        for item in feature.items:
            print(f"  [{render.progress_mark(item)}] {item.identifier} {item.title}")
    _say_read_from_base(args, replaced)
    return 0


def _similar_report(items: list[Item], config: Config, items_dir: str) -> str:
    """The grooming pass's three lists for regrouping features (`PL-LRWK`).

    Each is a ranked suggestion and decides nothing: which pairs are one goal
    is the judgment half, and `feature_match`'s docstring gives the measured
    rate at which the ranking is right.
    """
    groups = feature_profiles(items, config)
    return render.format_similar_features(
        similar_features(groups),
        unfeatured_matches(items, groups),
        unfeatured_pairs(items, items_dir),
        lone_features(items, config),
    )


def cmd_generators(args: argparse.Namespace) -> int:
    """How much of each generator's cluster is still open.

    `bin/docket feature <name>` answers "is that dealt with?" for a feature and
    nothing answered it for a generator, though a generator is the grouping
    `CLAUDE.md` ranks above every band but `P0`. The gap was not cosmetic: all
    eleven recorded heads are closed and 58 of the 99 items they name are not,
    so every surface a session sees says the generator work is finished. What
    finished is the *cause*; the repairs underneath it are what each head's
    brief is explicit about owing (`PL-XF5V`).

    With no argument it summarizes every cluster, rather than listing every
    member as `feature` does. The question is a whole-store one and its answer
    has to fit on a screen - 99 members do not - so the member list is what the
    id argument buys.

    An id may be a head or a member. A session usually holds a member's id,
    since that is what `next` hands it, and asking "how is my cluster doing"
    should not require first finding out what sits above it.

    Every head is printed with the one fact its members misread, and the
    pairs of heads whose member lists overlap follow the list (`PL-5MYR`).
    `--misread` prints only those lines, sorted by the fact so that heads
    stating one sit together - the list triage and grooming compare a capture
    against. Whether two lines name one record is judgment; the command makes
    it one screen, and flags the overlap it can decide.

    It reads the default branch's newer copy of each item, as every read
    command does, so a head closed there is not reported open (`PL-4T32`).
    """
    items, config, replaced = _load_to_read(args)
    code = _answer_generators(args, items, config)
    _say_read_from_base(args, replaced)
    return code


def _answer_generators(args: argparse.Namespace, items: list[Item], config: Config) -> int:
    """Print what `cmd_generators` was asked for, and return its exit status."""
    if args.head and args.misread:
        # The pair is refused rather than half of it dropped: the id view was
        # printed as though the flag had been honoured (`PL-SL4L`), and it
        # already carries its head's `misread:` line.
        print(
            f"`--misread` lists every head and takes no id: run `bin/docket generators "
            f"--misread` for that list, or `bin/docket generators {args.head}` for one "
            f"cluster, whose view already prints its head's `misread:` line."
        )
        return 1
    groups = clusters(items)
    if not args.head:
        pairs = overlaps(groups)
        if args.misread:
            print(render.format_misread(groups, pairs, unsound_generator_claims(items)))
            return 0
        print(
            render.format_clusters(
                groups,
                unsound_generator_claims(items),
                generator_defects(items, config.generator_paths),
                pairs,
                standings=tier_standings(items, config.generator_paths),
            )
        )
        return 0

    item = find_item(items, args.head)
    if item is None:
        print(f"no item matching '{args.head}'")
        return 1
    if item.identifier in groups:
        print(render.format_cluster(groups[item.identifier]))
        return 0
    # A member resolves to the cluster above it. Where more than one generator
    # names it both are printed: `generators_explaining` already allows that,
    # and picking one of them here would be this package answering from a
    # partial read.
    heads = [groups[h.identifier] for h in generators_explaining(item.identifier, items)]
    if not heads:
        print(
            f"{item.identifier} carries no sound `root-cause-of:` and no generator names it, "
            f"so it is in no cluster"
        )
        return 1
    print("\n\n".join(render.format_cluster(cluster) for cluster in heads))
    return 0


@dataclass(frozen=True)
class _Train:
    """Who holds the release train, as `cmd_release`, the digest and `new` all read it.

    `rival` is `Holdings.holder` where that claim is on another branch: the
    first live claim in claim order, so a branch whose own claim orders first
    has no rival, and one that orders second is refused before it cuts - the
    window where both filed before either pushed a claim closes there. `ours`
    is the first live train claim on `HEAD`'s branch, and `closed` a train
    claim this branch released by closing its item, which a refusal names.
    `idle` is one on an item this branch's copy still holds open whose claim
    is not live - lapsed, yielded, or ended by a releasing status - which a
    fresh claim replaces, so it is the item to cut under rather than a reason to file
    a second.

    Mine by branch name, not by `Hold.mine`'s session token, as `arming` and
    `claiming` decide it: the claim binds to the branch the cut lands through,
    and a session handed the branch carries a new token.
    """

    rival: Hold | None
    ours: Hold | None
    closed: Hold | None
    idle: Hold | None
    #: The remotes the names were compared under, for `_with_train`.
    remotes: frozenset[str]


def _release_train(read: Holdings, root: Path, run: Runner) -> _Train:
    """The release train's holders in one `Holdings`, judged against `HEAD`'s branch."""
    remotes = _remotes(root, run)
    here = head_branch(root, run, remotes)
    trains = [hold for hold in read.holds if hold.resource == RELEASE_TRAIN]
    ours = [hold for hold in trains if here and _head_name(hold.ref, remotes) == here]
    holder = read.holder(RELEASE_TRAIN)
    return _Train(
        rival=holder if holder is not None and holder not in ours else None,
        ours=next((hold for hold in ours if hold.state == LIVE), None),
        closed=next((hold for hold in ours if is_closed_status(hold.status)), None),
        idle=next(
            (
                hold
                for hold in ours
                if hold.status
                and not is_closed_status(hold.status)
                and (hold.state == LAPSED or hold.released_by in {BY_YIELD, BY_STATUS})
            ),
            None,
        ),
        remotes=remotes,
    )


def _with_train(cuts: CutsInFlight, train: _Train) -> CutsInFlight:
    """`cuts` with the train's rival added as a holder that has cut nothing yet.

    One list, so the digest and the refusal name every other release the same
    way; a rival whose branch is already listed for its cut is not repeated.

    Listed means listed as another ref's: a cut `HEAD` contains is `mine` to
    `cuts_in_flight`, and every reader drops those. A rival whose branch this
    one merged is still a rival - the train is mine by branch name, as `new`
    decides it - so its contained cut is turned into the rival's entry rather
    than left to hide it, and is worded from the notes it wrote.
    """
    rival = train.rival
    if rival is None:
        return cuts
    name = _head_name(rival.ref, train.remotes)
    same = [branch for branch in cuts.branches if _head_name(branch.ref, train.remotes) == name]
    if any(not branch.mine for branch in same):
        return cuts
    if same:
        held = with_fields(same[0], mine=False, item=rival.key)
        rest = [branch for branch in cuts.branches if branch is not same[0]]
    else:
        held = BranchCut(ref=rival.ref, versions=(), cut=rival.since.date(), item=rival.key)
        rest = list(cuts.branches)
    return with_fields(cuts, branches=tuple(sorted((*rest, held), key=lambda branch: branch.ref)))


def _rival_cuts(
    args: argparse.Namespace, root: Path, git: Runner, base: BaseRelease
) -> tuple[list[BranchCut], str, _Train]:
    """Every other ref cutting or holding the train, why that could not be read, and the train.

    The reason is `""` where every read answered. The claims it could not
    believe are printed as it reads them. Shared by the cut's guard and by the
    unnamed-version answer, so the two cannot disagree about who else is
    cutting (`PL-53Y6`).

    **The guard refuses on a read it could not complete** (`PL-Q9Z1`), which
    is why the reason travels with the holders. Each question is looking for
    evidence that somebody else is already cutting, and an absence of evidence
    is what a git that did not answer produces - so proceeding on one is the
    v0.3.7 collision arriving through the guard built to stop it.
    """
    cuts = cuts_in_flight(
        root, notes_dir=NOTES_DIR, on_base=base.notes, remote=_snapshot(args).heads, runner=git
    )
    # The invocation's shared read, first asked here - after the caller's
    # fetch, so it is not a view older than the refs just fetched (`PL-1WV7`).
    # `_holdings` passes an empty prefix straight through, so the decline for a
    # store git cannot address stays this site's.
    read = (
        _holdings(args)
        if _invocation(args).tracked
        else Holdings(declined="the store is not below the repository root")
    )
    train = _release_train(read, root, git)
    cuts = _with_train(cuts, train)
    # A ref whose claims were not believed is named, never read as clean, as
    # `claim` names it; `cuts.unreadable` is left as it was.
    skipped = claiming._unread(read)
    if skipped:
        print(*skipped, sep="\n")
        print()
    holders = [branch for branch in cuts.branches if not branch.mine]
    unread = "" if base.known else _base_unread(base.base)
    return holders, unread or cuts.declined or read.declined, train


def cmd_release(args: argparse.Namespace) -> int:
    """Cut a release from whatever is finished and has not shipped yet.

    Takes no list of items, on purpose. Requiring one would mean the release
    is only as complete as somebody's memory of what to put in it, and the
    store already knows exactly which finished work has not gone out.
    """
    # A typo in the number is refused before anything is read, in a dry run
    # too. Nothing downstream asks the grammar: `prepare_bump` substitutes
    # whatever string it is handed, `below_current` compares only numbers that
    # parse, and `version_key` sorts an unparsable name below every release -
    # so 0.5.12x would reach the version field, the notes file's name and
    # every stamp (`PL-ZVG5`). `fullmatch`, because `$` also matches before a
    # trailing newline, which would be carried into the bump with the rest.
    if args.version is not None and SEMVER_RE.fullmatch(args.version) is None:
        print(_malformed_version_refusal(args.version))
        return 1

    directory, items, config = _load(args)
    root = _invocation(args).root
    git = _invocation(args).git
    current = read_version(root / config.version_file)
    # An interrupted cut is resumed, never cut around. The stamps go in one
    # file at a time and the notes are written after the whole loop, so a run
    # that dies inside it leaves work stamped with a release that has no
    # notes - and a plain re-run reads exactly those items as already shipped,
    # cuts the remainder under the same name and exits 0. Reclaiming them is
    # what makes the cut of a named version idempotent, which is the property
    # that holds however far the interrupted run got; `PL-1MKQ` carries the
    # observed case and why reordering the writes does not close it.
    #
    # The newest, in the store's pathological case of two. One run stamps one
    # name and the refusal below stops a second name being started while the
    # first is unfinished, so two can only arrive by hand - and the check
    # reports whichever this does not resume rather than leaving it silent.
    interrupted = unrecorded_milestones(items, notes_by_version(root), current)
    resuming = interrupted[-1] if interrupted else ""
    # The other state a re-run of the same number reclaims: a cut that wrote
    # its notes and has not merged, while the base took work `docket check`
    # then advises absorbing by naming the version again. Found by that
    # advisory's own `cut_window`, so the two agree about what an unmerged cut
    # is; read as a shipped release instead, the re-run was refused as
    # untagged (`PL-2TDX`). Only a run naming the version re-cuts: absorbing
    # work this session did not do is a judgment, and a bare run never makes it.
    unmerged = "" if resuming or git is None else _unmerged_cut(root, git, current)
    named = (args.version or "").lstrip("v")
    recutting = unmerged if unmerged and named == unmerged.lstrip("v") else ""
    reclaim = resuming or recutting
    ready = readiness(items, current, config.minor_classes, reclaim)

    # A milestone the plan is ready to release is cut with nothing new in it:
    # a patch cut first took every finished item, and refusing here would
    # leave the milestone uncuttable for good (`PL-FLXP`).
    empty_milestone = (
        None if ready.shippable or reclaim else due_milestone(_plan(root, items, config))
    )
    # Nor is an interrupted cut that stamped no item: its notes are still owed
    # (`PL-WWQR`).
    empty_named = empty_milestone is not None and named == empty_milestone[0]
    if not ready.shippable and not resuming and not empty_named:
        print(f"Nothing to release: no finished work since {current}.")
        if empty_milestone is not None:
            version_due, name_due = empty_milestone
            print(
                f'The roadmap is ready to release {version_due}, "{name_due}", which needs no '
                "finished item of its own: name it to cut it "
                f"(`make release VERSION={version_due}`)."
            )
        return 0

    if unmerged and not recutting:
        print(_unmerged_cut_refusal(unmerged))
        return 1

    # Cutting a release on top of an untagged one extends a gap that cannot be
    # closed afterwards, so the refusal belongs here rather than in a reminder.
    # A dry run is allowed through with a warning: it exists to review the
    # notes and the bump, and withholding those would not make the tag appear.
    #
    # Unless the interrupted cut is the current version, which happens when it
    # got as far as its bump: `current` is then the release being finished
    # rather than one that shipped and wants a tag, and refusing on it would
    # block the only run that can write its notes. A re-cut is the same case.
    #
    # A git that will not say refuses too, in its own words (`PL-ZPDM`). This
    # read answered a silence with an empty set until then, and `is_untagged`
    # holds a project with no tags to nothing - so the gate skipped itself
    # whenever git failed, silently, which is the permissive direction on the
    # one check whose gap cannot be repaired afterwards.
    if git is not None and reclaim.lstrip("v") != current.strip().lstrip("v"):
        existing = tags(root, runner=git)
        refusal = ""
        if not existing.known:
            refusal = _unreadable_tags_refusal(current, existing.declined)
        elif is_untagged(current, existing.names):
            refusal = _untagged_warning(current, root, git)
        if refusal:
            print(refusal)
            if not args.dry_run:
                return 1
            print()

    if resuming and args.version and args.version.strip().lstrip("v") != resuming.lstrip("v"):
        print(_unfinished_cut_refusal(resuming, ready, args.version.strip().lstrip("v")))
        return 1

    # A resumed cut needs no version named: the interrupted run named it, and
    # it is stamped on the items this one is picking back up.
    #
    # Naming one is what this advises, so another session's cut is asked about
    # first, and where one is found its warning takes the advice's place:
    # `release --dry-run` stopped here and never said another branch was
    # cutting, while the digest did (`PL-53Y6`). A read that could not answer
    # keeps the advice and says so, since naming a version asks again and
    # refuses there. What the default branch already holds, and whether this
    # branch holds the train, are asked of a named version, so they wait for
    # one below.
    if args.version is None and not resuming and config.version_policy == "manual":
        holders: list[BranchCut] = []
        unread = ""
        if git is not None:
            _say_snapshot(args)
            base = released_on_base(
                root, version_file=config.version_file, notes_dir=NOTES_DIR, runner=git
            )
            holders, unread, _ = _rival_cuts(args, root, git, base)
        print(f"{len(ready.shippable)} finished item(s) since {current}:")
        for item in ready.shippable:
            print(f"  {item.identifier} {item.title}")
        if ready.completed_features:
            print(f"Completes: {', '.join(ready.completed_features)}")
        print()
        if holders:
            print(_parallel_cut_warning(holders))
            return 1
        print(
            "This project chooses versions by the capability boundary a release "
            "crosses, not by incrementing. Name the version to cut it. "
            f"{_suggestion(ready, _plan(root, items, config))}"
        )
        if unread:
            print(
                f"Whether another session is already cutting could not be checked: {unread}. "
                "Naming the version asks again, and refuses to cut until it can."
            )
        return 1

    version = (args.version or resuming or ready.suggested_version).lstrip("v")
    name = tag_name(version)

    # A wrong number rather than a state a dry run exists to review, so it is
    # refused outright as the unfinished-cut refusal above is: the bump, the
    # notes and every stamp would carry it, and no re-run takes the stamps
    # back (`PL-3DN1`).
    backwards = below_current(version, current, config.version_file)
    if backwards:
        print(_backwards_refusal(name, current, backwards))
        return 1

    # The widest write in the repository, and one whose own commits carry no
    # item id: a cut stamps other items' `milestone:` (`PL-66FP`). The id the
    # guard reads is the release item's, whose claim holds the release train
    # (`PL-331V`). Questions in the order their answers are certain in: what
    # the default branch already holds is a merge that has happened; what the
    # roadmap has given the number to is a statement in this tree; what
    # another ref is cutting, or holds the train to cut, is a claim that may
    # yet be abandoned; and last, whether this branch holds the train itself,
    # so every earlier refusal still refuses for its own reason. A dry run is
    # allowed through each with the warning, on the same reasoning as the
    # untagged one above: it writes nothing, and withholding the notes would
    # not un-ship what already shipped. The reservation is the exception, and
    # says why where it is asked.
    #
    # **The fetch is the part without which none of these is worth asking.**
    # The session that lost the v0.3.7 race cut from a checkout that did not
    # yet hold an item merged eight minutes before the winning release landed,
    # so every ref it could read was older than the collision it was in. This
    # is the rarest command here and the most expensive to get wrong, which is
    # what makes one network read proportionate where the digest's would not be.
    landed: list[str] = []
    if git is not None:
        _say_snapshot(args)
        base = released_on_base(
            root, version_file=config.version_file, notes_dir=NOTES_DIR, runner=git
        )
        landed = (
            already_released(version, base.notes, base.version, config.version_file)
            if base.known
            else []
        )
        if landed:
            print(_duplicate_warning(name, base.base, landed))
            if not args.dry_run:
                return 1
            print()

    # The plan as it stands before the bump, which is the one reading that
    # knows whether a milestone number this cut reaches is this release or a
    # number a patch has taken: after the bump the version file already reads
    # the cut, and the table still lacks its row (`PL-YS9F`). A resumed cut
    # whose interrupted run got as far as its bump has no such plan left to
    # read, so its hand-off keeps both readings rather than deciding from one
    # computed after the fact. Nor has a re-cut, whose bump is long done.
    bumped = reclaim.lstrip("v") == current.strip().lstrip("v")
    plan = None if bumped else _plan(root, items, config)

    # The digest's refusal, asked on the path that writes (`PL-Z85N`): a number
    # the roadmap has given to a milestone it has not released would put that
    # milestone's name on whatever happens to have finished, and the tag makes
    # it permanent. Refused outright, a dry run too, as a backwards number is:
    # it is a wrong number rather than a state to review, and the train refusal
    # a dry run reaches next prints a command filing a release item under it.
    # No flag overrides it; changing the roadmap does. Not asked of a version
    # the base has already shipped, where the warning above is the true answer
    # and this branch's roadmap is only behind, nor of a resumed or re-cut
    # release, which finishes a cut already made rather than starting one.
    if not landed and not reclaim:
        held = reservation(version, plan)
        if held is not None:
            print(
                _reserved_cut_refusal(
                    name, held.name, len(ready.shippable), current, config.roadmap_file
                )
            )
            return 1
        # A reservation found in a partial read is decisive, and none found in
        # one proves nothing, so a plan not read whole refuses as the tag gate
        # does rather than taking silence for "free" (`PL-ZPDM`). A project with
        # no roadmap has nothing to read, and cuts.
        if plan is not None:
            unread_plan = "; ".join(plan.problems)
        elif (root / config.roadmap_file).is_file():
            unread_plan = "it could not be read as a plan (`docket wave` shows why)"
        else:
            unread_plan = ""
        if unread_plan:
            print(_unreadable_plan_refusal(name, config.roadmap_file, unread_plan))
            if not args.dry_run:
                return 1
            print()
        # Refused outright, a dry run too, for the reservation's reason: it is
        # a wrong number rather than a state to review (`PL-FLXP`).
        due = due_milestone(plan)
        if due is not None and due[0] != version:
            print(_milestone_due_refusal(name, due, len(ready.shippable), current))
            return 1

    if git is not None and not landed:
        holders, unread, train = _rival_cuts(args, root, git, base)
        refusal = ""
        if holders:
            refusal = _parallel_cut_warning(holders)
        elif unread:
            refusal = _unreadable_cut_warning(unread)
        elif train.ours is None:
            refusal = _no_train_refusal(
                name, len(ready.shippable), current, train, _invocation(args).tracked
            )
        if refusal:
            print(refusal)
            if not args.dry_run:
                return 1
            print()

    milestone = milestones(stamp(ready.shippable, name)).get(name, Milestone(name, []))
    notes = release_notes(milestone, args.today or date.today())

    already = sum(1 for item in ready.shippable if item.milestone)
    if resuming and not already:
        print(f"Resuming an interrupted cut of {resuming}: {interrupted_state(resuming, 0)}.\n")
    elif resuming:
        print(
            f"Resuming an interrupted cut of {resuming}: {already} of these "
            f"{len(ready.shippable)} item(s) were stamped by the run that stopped, and "
            f"{NOTES_DIR}/{notes_name(resuming)} was never written.\n"
        )
    elif recutting:
        print(
            f"Re-cutting {recutting}, which this branch cut and has not merged: {already} of "
            f"these {len(ready.shippable)} item(s) carry its stamp already, and "
            f"{NOTES_DIR}/{notes_name(recutting)} is rewritten to name them all.\n"
        )
    print(f"{len(ready.shippable)} finished item(s) since {current}.")
    if ready.completed_features:
        print(f"Completes: {', '.join(ready.completed_features)}")
    if ready.partial_features:
        print(f"Partially advances: {', '.join(ready.partial_features)}")
    print(f"{current} -> {version}\n")
    print(notes)
    missed = _missed_expectations(
        items, config, args.today or date.today(), _sweep_filing(args, items), _lane_history(args)
    )
    if missed:
        print(missed)
    hotspots = render.format_hotspots(
        read_hotspots(items, config, root, args.today or date.today())
    )
    if hotspots:
        print(hotspots)

    if args.dry_run:
        print("Dry run: nothing was changed.")
        return 0

    # Prove the bump before writing anything, so a version file the bump
    # rejects costs an exit code rather than a stamped store claiming a release
    # that never happened, with nothing recording which stamps to unpick.
    #
    # This settles the write that is *rejected*. The write that is
    # interrupted - a lost container part way through the loop below - is
    # settled by the resume above instead, because no ordering of these three
    # writes prevents it: the stamps go in a file at a time (`PL-1MKQ`).
    try:
        bump = prepare_bump(root / config.version_file, version)
    except (OSError, ValueError) as error:
        print(f"Cannot bump {config.version_file}, so nothing was stamped and nothing was written:")
        print(f"  {error}")
        return 1
    # And every stamp's file is read back before the first is written, for the
    # same reason: a refusal raised by the third write leaves two stamped.
    stamped = stamp(ready.shippable, name)
    for item in stamped:
        try:
            render_item(item)
        except ValueError as refusal:
            print(f"Cannot stamp {item.identifier}, so nothing was stamped or written:")
            print(f"  {refusal}")
            return 1

    for item in stamped:
        # `milestone:` is a field write, so it keeps the file it found, exactly
        # as `pr:` does. A cut stamps a whole batch at once, so one drifted name
        # among them would put a rename nobody asked for into the commit the
        # release tag points at (`PL-LBR6`).
        rewrite_item(directory, item)
    previous = bump.write()
    notes_path = root / NOTES_DIR / notes_name(version)
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    notes_path.write_text(notes, encoding="utf-8")
    print(f"Bumped {previous} -> {version} in {config.version_file}")
    print(f"Wrote {notes_path.relative_to(root)} and stamped {len(ready.shippable)} item(s)")
    print()
    print(_hand_off(root, config, name, plan))
    return 0


def _hand_off(root: Path, config: Config, name: str, plan: Wave | None = None) -> str:
    """Say where the mechanical half ends, what is stale, and what comes next.

    A release stops here on purpose. The roadmap's version row and baseline
    section say what the release was *for*, which is a judgment about the work
    rather than a fact about the store, so the sequence ends where the
    judgment starts. What it must not do is end silently: the alternative this
    replaces ran the project check straight into a failure caused by the edits
    nobody had been asked for yet, with the tree half updated - which teaches a
    maintainer to read a red check as the normal end of a release.

    `plan` is the one `cmd_release` read before its bump, handed on so the
    statement about a milestone number the cut reached says which edit is
    owed rather than naming both (`PL-YS9F`).
    """
    lines = ["Stopping here: the rest is prose, and the roadmap says what this release was for."]

    roadmap = root / config.roadmap_file
    if roadmap.is_file():
        stale = outstanding_roadmap_edits(roadmap.read_text(encoding="utf-8"), name, plan)
        if stale:
            lines.append("")
            lines.append(f"Stale in {config.roadmap_file}, and owed by hand:")
            lines.extend(f"  - {statement}" for statement in stale)
        else:
            lines.append("")
            lines.append(f"{config.roadmap_file} already reads as {name}; nothing is owed there.")

    lines.append("")
    lines.append("Then:")
    lines.append(f"  {config.check_command}")
    lines.append("  review the diff and commit")
    # Nothing to paste: the workflow tags the cut once it is on the default
    # branch (`PL-2FY6`), where four printed lines once did, so the release
    # item and its one pull request are the whole release.
    lines.append("")
    lines.append(f"Once it has merged, {TAG_WORKFLOW} tags the commit that cut it.")
    lines.append("To see that it landed:")
    lines.append(f"  {tag_confirmation(name)}")
    return "\n".join(lines)


def _unmerged_cut(root: Path, git: Runner, current: str) -> str:
    """The current version as `milestone:` stamps it, where it is this branch's unmerged cut.

    Asked of `cut_window`, the read `_check_cut_window` advises from, so the
    command re-cuts exactly where the advisory says re-cutting absorbs. Empty
    where the cut is anything else, or git would not show this branch adding
    the notes: that keeps the untagged guard, which refuses too.
    """
    declared = current.strip().lstrip("v")
    return (
        tag_name(declared) if declared and cut_window(root, runner=git).version == declared else ""
    )


def _unmerged_cut_refusal(cut: str) -> str:
    """Say that the current version is this branch's own cut, which has not shipped.

    Reached by any run but one naming the cut's version, which re-cuts it.
    Until `PL-2TDX` this state met the untagged guard, which called the
    version shipped and printed a tag line for a commit the base does not
    hold. Refused in a dry run too, as `_unfinished_cut_refusal` is: a second
    number here is a wrong number rather than a state to review.
    """
    return "\n".join(
        [
            f"{cut} is cut on this branch and has not merged, so it has not shipped and there is",
            "no tag to put on it yet. Nothing else can be cut on top of it: both cuts would",
            "reach the base in one merge, and their two tags could not tell them apart.",
            "",
            "To fold in what the base has taken since the cut, merge the base in and name",
            "the same version, which reclaims what the cut stamped and rewrites its notes:",
            "",
            f"  make release VERSION={cut.lstrip('v')}",
            "",
            "Otherwise merge this cut and tag it; the next release is cut after that.",
        ]
    )


def _unfinished_cut_refusal(resuming: str, ready: Readiness, requested: str) -> str:
    """Say which cut is unfinished, and that re-running it is the whole repair.

    Refused rather than warned, because cutting a second number over an
    unfinished first one is how one interrupted release becomes two: both
    stamp `milestone:` onto work the other claims, and the notes each writes
    are then permanently wrong about the same items. The version is the one
    thing this cannot infer past - the operator typed one and the store holds
    another - so it is also the only thing to ask.

    The command rather than the intent, for the reason `_untagged_warning`
    gives: a session told what to intend has to reconstruct how, at the moment
    it is trying to do something else.
    """
    already = sum(1 for item in ready.shippable if item.milestone)
    return "\n".join(
        [
            f"A cut of {resuming} was interrupted and has not been finished:",
            f"{interrupted_state(resuming, already)}.",
            *(
                [
                    f"Cutting v{requested} on top would stamp a second release onto work the "
                    "first one already claims,",
                    "and neither set of notes could then be right.",
                    "",
                    f"Finish {resuming} first - the re-run picks the stamped items back up, so "
                    f"it cuts all {len(ready.shippable)}:",
                ]
                if already
                else [
                    f"Cutting v{requested} on top would leave {resuming} with no notes.",
                    "",
                    f"Finish {resuming} first - the re-run writes its notes:",
                ]
            ),
            "",
            f"  make release VERSION={resuming.lstrip('v')}",
        ]
    )


def _backwards_refusal(name: str, current: str, reason: str) -> str:
    """Say the number is below the tree's, and that nothing was touched.

    Naming both versions is the whole of it: the likely cause is a typo, and
    the reader corrects it by seeing the two side by side.
    """
    return "\n".join(
        [
            f"Cannot cut {name}: {reason}. Nothing was stamped and nothing was written.",
            f"A release moves the version forward, so name a number above {current.strip()}.",
        ]
    )


def _reserved_cut_refusal(
    name: str, milestone: str, shippable: int, current: str, roadmap: str
) -> str:
    """Say the roadmap has given the number to a milestone, and what frees it.

    The clause the digest prints for the same verdict, so a session that read
    one recognises the other - but "not released" where the digest says
    "unfinished", because every version the roadmap names ahead is unreleased
    by construction and not every one is unfinished. Then the ways out, since
    a refusal no flag overrides has to say what does: `docket wave` is named
    because its beat turns to `release` when the milestone is due, which is
    the moment this number stops being refused.
    """
    version = name.lstrip("v")
    return "\n".join(
        [
            f'Cannot cut {name}: the roadmap gives {version} to "{milestone}", which it has not '
            "released. Nothing was stamped and nothing was written.",
            f"A cut under that number puts the milestone's name on the {shippable} item(s) "
            f"finished since {current.strip()}, and a tag makes that permanent. Name a number "
            "the roadmap leaves free, or cut this one when `docket wave` says it is due; if "
            f"the plan has changed, change {roadmap} first.",
        ]
    )


def _milestone_due_refusal(name: str, due: tuple[str, str], shippable: int, current: str) -> str:
    """Refuse a cut under any number but the milestone's while it is ready.

    The milestone may be waiting on its owner's word, as v0.7.0 waited on a
    test drive. What can ship then is the milestone's own content, so a cut
    under another number ships that content twice, and the milestone is left
    with nothing new (`PL-FLXP`, `due_milestone`).
    """
    version, milestone = due
    return "\n".join(
        [
            f'Cannot cut {name}: the roadmap is ready to release {version}, "{milestone}", so '
            "that is the next release. Nothing was stamped and nothing was written.",
            f"The {shippable} item(s) finished since {current.strip()} are that release's to "
            f"ship. Cut {version} when its owner gives the word; a fix found while it waits "
            "ships in it.",
        ]
    )


def _unreadable_plan_refusal(name: str, roadmap: str, reason: str) -> str:
    """Refuse the cut where the roadmap is there and was not read whole.

    A reservation is found by reading the plan, so a plan read in part answers
    "free" for any number its unread rows hold: the permissive direction, on
    the question whose wrong answer a tag makes permanent. So this refuses as
    `_unreadable_tags_refusal` does for the tag gate, and names what went
    unread.
    """
    return "\n".join(
        [
            f"Cannot tell whether the roadmap reserves {name}, so that check did not run:",
            f"{roadmap}: {reason}.",
            f"Repair {roadmap}, then re-run the cut.",
        ]
    )


def _malformed_version_refusal(requested: str) -> str:
    """Say the argument is not a release version, and what one looks like.

    Quoted, because the likely causes are a stray character or a space, and a
    reader has to be able to see which.
    """
    return "\n".join(
        [
            f"Cannot cut {requested!r}: it is not a release version. "
            "Nothing was stamped and nothing was written.",
            f"A release version is {SEMVER_GRAMMAR}.",
        ]
    )


def _duplicate_warning(name: str, base: str, evidence: list[str]) -> str:
    """Say which release is already out, on what evidence, and how to move onto it.

    The evidence rather than the verdict alone, because the reader's next
    question is "says who" and the answer is two files they can go and look
    at. And the commands rather than "rebase first", for the reason
    `_untagged_warning` gives: a session told what to intend has to
    reconstruct how, at the moment it is trying to do something else.

    `git merge` rather than a rebase: the branch is pushed by the time another
    session could have merged past it, and rewriting a pushed branch is what
    `CLAUDE.md` refuses.
    """
    return "\n".join(
        [
            f"{name} is already released on {base}, so cutting it here would write a",
            "second copy of a release that has shipped:",
            "",
            *(f"  {statement}" for statement in evidence),
            "",
            "Another session cut it. Take what shipped, then ask what is left:",
            "",
            "  git fetch origin",
            f"  git merge {base}   # take {base}'s side on the version, lock and roadmap files",
            "  bin/docket release --dry-run",
        ]
    )


def _base_unread(base: str) -> str:
    """Why the default branch could not be read, for the release guards to quote."""
    return f"git would not say what {base or 'the default branch'} has already released"


def _unreadable_cut_warning(reason: str) -> str:
    """Refuse a cut whose duplicate-release guards could not be run.

    The guards above look for *evidence* that another session is already
    cutting, so their clean answer and their unread answer are the same shape -
    nothing found - and only the read itself can tell them apart (`PL-Q9Z1`).
    Cutting anyway is how v0.3.7 was cut twice (`PL-66FP`): the second cut
    stamps `milestone:` onto items the first already shipped, and the resolution
    is discarding one of them.
    """
    return "\n".join(
        [
            f"Cannot check whether another session is already cutting: {reason}.",
            "",
            "The duplicate-release guards read git, and none can tell a clean answer from",
            "one it never got - so this refuses rather than cutting on silence.",
            "",
            "  git fetch origin",
            "",
            "then run this again. `--dry-run` prints the notes anyway, with this warning",
            "above them.",
        ]
    )


def _parallel_cut_warning(holders: list[BranchCut]) -> str:
    """Say which ref is cutting what, when it did, and both ways out of it.

    Every unmerged cut rather than only one of the version being cut. Two
    concurrent releases under *different* numbers is the worse case, not the
    safer one: both stamp `milestone:` onto an overlapping set of items, so
    whichever merges second claims work the first already shipped.

    The date because it is the only thing separating a live session from a
    branch nobody will merge, and this reports rather than decides, the way
    `flight` and `stranded` do. Both remedies for the same reason - waiting is
    right for the first case and useless for the second, and the reader is the
    one who can tell them apart.

    A holder with no versions holds the release train and has cut nothing yet
    (`_with_train`), dated by its claim rather than by a notes file.
    """
    lines = []
    for branch in holders:
        if not branch.versions:
            when = f" (claimed {branch.cut.isoformat()})" if branch.cut else ""
            lines.append(
                f"  {branch.ref} holds the release train for {branch.item}{when}, "
                "and has cut nothing yet"
            )
            continue
        versions = ", ".join(f"v{version}" for version in branch.versions)
        when = f", cut {branch.cut.isoformat()}" if branch.cut else ""
        lines.append(f"  {branch.ref} is cutting {versions}{when}")
    doing = "cut" if any(branch.versions for branch in holders) else "prepared"
    return "\n".join(
        [
            f"A release is already being {doing} on a branch nothing has merged:",
            "",
            *lines,
            "",
            "Two cuts cannot both land - the second is resolved by discarding it, which",
            "is what happened to v0.3.7. Wait for it to merge, then:",
            "",
            "  git fetch origin",
            "  git merge origin/main",
            "  bin/docket release --dry-run",
            "",
            "If that branch is abandoned, recover what only it holds before dropping it:",
            "",
            "  bin/docket stranded",
        ]
    )


def _no_train_refusal(name: str, count: int, current: str, train: _Train, store: str) -> str:
    """Refuse a cut from a branch holding no claim on the release train.

    The claim is what the other guards read to see this cut before it is made,
    so a cut without one is invisible to a second session until its notes are
    pushed - the v0.3.7 window, reopened (`PL-66FP`). Filing the release item
    with `new --resource` is also where a second release is refused outright.
    """
    closed, idle = train.closed, train.idle
    if idle is not None:
        return "\n".join(
            [
                f"Cannot cut {name} here: this branch holds no live claim on the release train.",
                "",
                f"{idle.key} is this branch's release item, and its claim is "
                f"{_idle_state(idle)}. Cut under it rather than filing another:",
                "",
                f"  {_reclaim(idle)}",
                "",
                "then run this again. `--dry-run` prints the notes anyway, with this warning",
                "above them.",
            ]
        )
    spent = (
        [
            f"{closed.key} is {closed.status} on this branch, which released its claim on the "
            "train; a closed release item holds nothing, so file a new one.",
            "",
        ]
        if closed is not None
        else []
    )
    since = current.strip().lstrip("v")
    filed = f"{store}/ID-*.md" if store else "ID-*.md"
    return "\n".join(
        [
            f"Cannot cut {name} here: this branch holds no claim on the release train.",
            "",
            *spent,
            "A release is cut under a claimed release item, so that a second session is",
            "refused when it files one rather than after it has cut. File and claim it:",
            "",
            f'  bin/docket new --resource {RELEASE_TRAIN} "Cut {name} from the {count} items '
            f'finished since v{since}"',
            f'  git add {filed} && git commit -m "ID: file the release"',
            "  bin/docket claim ID",
            "",
            "where ID is the id `new` printed. A release item that already exists is",
            "stamped instead, and the stamp committed, since a claim holds the train only",
            "from the committed copy; `claim` then pushes it:",
            "",
            f"  bin/docket set ID --resource {RELEASE_TRAIN}",
            f'  git add {filed} && git commit -m "ID: hold the release train"',
            "  bin/docket claim ID    # or `git push`, where ID is claimed already",
            "",
            "then run this again. `--dry-run` prints the notes anyway, with this warning",
            "above them.",
        ]
    )


def _untagged_warning(version: str, root: Path, git: Runner) -> str:
    """Say which tag is missing, and how to have the workflow put it on.

    `TAG_WORKFLOW` tags every cut on merge, so reaching here means its run
    failed or never ran, and the remedy is running it again rather than
    reconstructing the tag by hand. It has to be a new run on `main`, because a
    re-run of the red one runs the commit that it first ran on. The project
    owner starts it, because a session can neither start a workflow run nor
    push a tag. The line beneath says which commit it will tag from here, so what
    is about to be tagged can be seen before it is. It once printed a `--grep`
    for a subject no cut is written with and a `RELEASE_COMMIT` to fill from it
    (`PL-QHCW`), and until `PL-2FY6` the four lines the owner pasted after
    every cut.
    """
    name = tag_name(version)
    return "\n".join(
        [
            f"{name} shipped and carries no tag, so no commit in its span can be",
            "mapped to the release it went out in. That gap cannot be closed later",
            f"with any confidence. {TAG_WORKFLOW} tags a cut once it merges,",
            "so its run failed or never ran, and its log says which. A session cannot",
            "start a workflow run, and its tag push is dropped without an error (PL-N936).",
            "So once the cause is fixed, ask the project owner to start a new run on main",
            "from Actions > tag-release > Run workflow, not a re-run of the red one, or to",
            "run this from a clone on the Mac:",
            "",
            f"  python3 {TAG_SCRIPT} --apply",
            "",
            "Then the session reads the tag back:",
            "",
            f"  {tag_confirmation(name)}",
            "",
            _cut_seen_here(name, root, git),
        ]
    )


def _cut_seen_here(version: str, root: Path, git: Runner) -> str:
    """Which commit `TAG_SCRIPT` will tag, read from this checkout's base.

    A shallow clone is not asked, because its oldest commit reads as adding
    every file and would be named as the cut (`vcs.find_cut`).
    """
    base = default_base(root, runner=git)
    notes = notes_path(version)
    if is_shallow(root, runner=git) is not False:
        return "This clone is shallow, or git will not say, so the commit is not named here."
    cut = find_cut(version, base, root, runner=git)
    if not cut.known:
        return f"git did not answer for {base}, so the commit is not named here."
    if not cut.commits:
        return f"{base} has no commit adding {notes}, so a run will tag nothing as it stands."
    if not cut.commit:
        added = ", ".join(commit[:8] for commit in cut.commits)
        return (
            f"{base} added {notes} {len(cut.commits)} times ({added}), so a run will "
            "refuse: the cut is whichever of those the release shipped from."
        )
    named = git(["log", "-1", "--format=%h %s", cut.commit], root).strip()
    return f"From {base} here, that is {named or cut.commit[:8]}."


def _unreadable_tags_refusal(version: str, declined: str) -> str:
    """Refuse the cut where git would not say whether the last release is tagged.

    `_untagged_warning` is the wrong message here for the reason it is the
    right one there: it names a specific fact - this version carries no tag -
    and sends the operator to run the tag workflow, whose run is wasted where
    the tag already exists. What is true is weaker and worth saying
    in its own words: nothing was read, so the gate did not run.

    Refusing rather than warning through, because the two costs are not
    comparable. A false refusal costs one re-run and prints exactly which
    question went unanswered; proceeding extends a gap `git describe
    --contains` can never close afterwards, on a cut nobody would think to
    re-examine. `--no-git` is the escape hatch for a checkout that genuinely
    has no git to ask, and it is named here rather than left to be found - as
    a flag rather than a command line, because the version being cut is not
    resolved until further down and a printed command carrying the wrong one
    is worse than no command at all.
    """
    name = tag_name(version)
    return "\n".join(
        [
            f"Cannot tell whether {name} is tagged, so the tag gate did not run:",
            f"{declined}.",
            "",
            f"Cutting on top of an untagged {name} leaves a gap that cannot be closed",
            "later with any confidence, so this refuses rather than assuming the tag",
            "is there. Check what git says, then re-run the cut:",
            "",
            "  git tag --list",
            "",
            "Where this checkout has no git to ask at all, re-run the same cut with",
            "`--no-git`, which turns this gate off along with the other git reads.",
        ]
    )


def cmd_delegable(args: argparse.Namespace) -> int:
    """Everything a worker may take, with the command that proves each one."""
    items, config, replaced = _load_to_read(args)
    report = analyze(items, args.today or date.today(), config)
    flight = _flight(args)
    if args.ids:
        # Bare ids for a script, so nothing else may reach stdout. An in-flight
        # read that failed would hand over a partial list as a whole one, so
        # it refuses instead.
        unread = render.format_unread(flight)
        if unread:
            print(unread, file=sys.stderr)
            return 1
        candidates = render.delegable_items(report, flight, config.delegation())
        for item in candidates:
            print(item.identifier)
        # What the answer was read from still travels, on stderr.
        stdout, sys.stdout = sys.stdout, sys.stderr
        try:
            _say_read_from_base(args, replaced)
            _say_snapshot(args)
        finally:
            sys.stdout = stdout
        return 0
    print(render.format_delegable(report, flight, config.delegation()))
    _say_read_from_base(args, replaced)
    _say_snapshot(args)
    return 0


def _guessed_base_refusal(base: str) -> str:
    """Refuse the audit where no default branch was established.

    The commission audit is a claim about what a branch changed *against a
    base*, so a base nobody established makes every one of its findings
    unfounded - and not visibly so. Measured 2026-09-22 on a checkout with no
    default branch: the audit reported `fatal: ambiguous argument
    'main...HEAD'...` as a path outside the commission and missed both files
    the branch had actually changed, because `changed_paths` read git's error
    text as paths.

    `changed_paths` now declines a base git cannot resolve (`PL-9RFP`), so
    without this refusal the audit would say it could not read the diff. The
    refusal still covers what that decline cannot. The first case is a guess
    that *resolves*: the local `main`, reached because `origin/main` went
    unread. Git answers that without complaint, against the wrong base. The
    second is a guess that does not resolve, where this names the one flag
    that fixes it.

    Refusing rather than reporting, because the direction is the one that
    cannot be recovered from. A refusal costs one re-run and says which ref to
    supply; a report names paths that do not exist while passing over the ones
    that do, on the check whose whole job is to certify a branch's scope.
    """
    return "\n".join(
        [
            f"Cannot verify: {unresolved_base_cause(base)},",
            "so there is no base to audit the commission against.",
            "",
            "Every finding here is a claim about what this branch changed relative to",
            "a base, so a guessed one would report paths that do not exist and pass",
            "over the ones that do. Name the base explicitly and re-run:",
            "",
            "  bin/docket verify <ID> --base <ref>",
            "",
            "`git fetch origin` first where the remote-tracking ref is merely missing.",
        ]
    )


def cmd_verify(args: argparse.Namespace) -> int:
    """Prove each item's work stayed inside the commission it was given.

    Exits non-zero when any check fails, so it can gate a worker's push as
    well as inform a reviewer. The reviewer still reads the new code; what
    this removes is the need to read the *whole diff* to find out whether
    there is any new code they were not expecting.

    Several ids may be given, because that is how delegated work comes back:
    one branch, one commit per item. Each item's own command still runs, so
    four can be accepted and the fifth rejected, but the project's own check
    runs once for the batch - it proves a property of the tree, and proving it
    six times over is the difference between a command a reviewer runs and one
    they learn to skip.

    `--self` says the caller is auditing its own branch rather than reviewing a
    delegated one, which is a different question and was answered wrongly
    before: four of the guards fire by construction on the path the project's
    own close-out prescribes. `verify_item`'s docstring carries which four and
    why. The integrity checks are unaffected either way.

    With no id, the branch says what to audit (`PL-XNJ5`): every item it closes,
    as `--self` does, because a session at its own close-out is who asks it that
    way. A claim another session made on one of them refuses, since the branch
    is then somebody else's work.
    """
    _, items, config = _load(args)
    wanted = []
    for identifier in args.item:
        item = find_item(items, identifier)
        if item is None:
            print(f"no item matching '{identifier}'")
            return 1
        wanted.append(item)
    inv = _invocation(args)
    if inv.git is None:
        # A commission audit is a diff against a base, so with git asked
        # nothing there is no answer - and an audit must not pass unread.
        print("verify: `--no-git` asks git nothing, and the audit is a diff against a base")
        return 1
    root = inv.root
    base = args.base or default_base(root, runner=inv.git)
    if not resolved(base):
        print(_guessed_base_refusal(base))
        return 1
    self_audit = args.self_audit or not wanted
    if not wanted:
        wanted, refusal = _own_closures(args, items, base)
        if refusal:
            print(refusal)
            return 1
        print(f"Auditing what this branch closes: {', '.join(i.identifier for i in wanted)}.\n")
    reports = verify_batch(root, wanted, config, base, self_audit=self_audit)
    own = frozenset() if self_audit else _own_branch_refused(args, reports)
    print(
        "\n\n".join(
            (
                _ASKED_AS_REVIEW.format(id=report.item.identifier) + "\n"
                if report.item.identifier in own
                else ""
            )
            + report.describe()
            for report in reports
        )
    )
    if len(reports) > 1:
        print(f"\n{config.check_command} ran once for the batch; it proves the tree, not an item.")
    if self_audit:
        print(
            "\nSelf-audit: the four commission checks reported rather than refused. "
            "A delegated review runs without `--self` and refuses on any of them."
        )
    return 0 if all(report.passed for report in reports) else 1


#: Printed above an item's report when a bare run refused it on a commission
#: check while the claim on this branch is this session's own (`PL-PFK1`).
_ASKED_AS_REVIEW = (
    "This branch's claim on {id} is this session's own, so this is a self-audit run as a "
    "delegated review: `bin/docket verify --self {id}` reports the commission checks that "
    "refuse below instead of refusing on them."
)


def _claims_on_head(args: argparse.Namespace) -> tuple[Hold, ...]:
    """Each claim on the branch `HEAD` is on that names its session.

    Read from this checkout's own branches alone and never fetched: the claim
    in question is on the branch `HEAD` is on, and `verify` asks the remote
    nothing.
    """
    inv = _invocation(args)
    read = holdings(
        inv.root, now=_now(args), items_dir=inv.tracked, include_remote=False, runner=inv.git
    )
    return tuple(hold for hold in read.holds if hold.session and hold.ref == read.head)


def _own_closures(
    args: argparse.Namespace, items: Sequence[Item], base: str
) -> tuple[list[Item], str]:
    """The items this session's branch closes, or why a `verify` with no id cannot audit them."""
    inv = _invocation(args)
    try:
        closing = list(closed_here(inv.root, base, inv.tracked, items))
    except GitUnanswered as error:
        return [], f"verify: which items this branch closes could not be read: {error}"
    if not closing:
        return [], (
            f"verify: this branch closes no item that {base} holds open, so there is nothing "
            "to audit. Close the item first with `bin/docket set <id> --status done`, or name "
            "an id to review a delegated branch."
        )
    mine = {hold.key for hold in _claims_on_head(args) if hold.mine}
    others = {hold.key for hold in _claims_on_head(args)} - mine
    theirs = [item.identifier for item in closing if item.identifier in others]
    if theirs:
        named = " ".join(theirs)
        return [], (
            f"verify: another session claimed {', '.join(theirs)} on this branch. "
            f"`bin/docket verify {named}` reviews its work, and `bin/docket verify --self "
            f"{named}` audits it as your own, where you have taken the branch over."
        )
    return closing, ""


def _own_branch_refused(
    args: argparse.Namespace, reports: Sequence[Verification]
) -> frozenset[str]:
    """The items a bare run refused on a commission check, on a branch this session claimed them on.

    `PL-PFK1`: a session auditing its own branch without `--self` meets four
    guards that fire by construction on the close-out it was told to make, and
    nothing in the `REJECT` says the flag exists. Who made the claim is a
    record, the claim's session token, so the line rests on it rather than on
    which checks happened to fail: silent for a reviewer, whose token differs;
    silent where the claim carries no token or no session is running, since
    `Hold.mine` then falls back to whichever branch is checked out, which a
    reviewer reading the worker's branch is on too; and silent on a run no
    commission check refused, where the flag would change nothing.
    """
    refused = {
        report.item.identifier
        for report in reports
        if any(check.commission and not check.passed for check in report.checks)
    }
    if not refused:
        return frozenset()
    return frozenset(
        hold.key for hold in _claims_on_head(args) if hold.key in refused and hold.mine
    )


def cmd_wave(args: argparse.Namespace) -> int:
    """Which beat of the planning cadence is due, computed from the plan itself.

    The queue nags every session; the roadmap nags never, so "what next" gets
    answered from whatever ranks highest in the store - a question above that
    ranking's altitude. This answers the other one, and answers it the only way
    that survives a session with no memory: by reading the files.

    Exits non-zero when it cannot compute an answer - no roadmap, no timeline,
    a gate naming an item the store does not hold, a list entry it could not
    read whole, or a plan whose numbering the project has stepped past -
    because a beat the tool is unsure of is worth less than an obvious failure
    to produce one.
    """
    items, config, replaced = _load_to_read(args)
    root = _invocation(args).root
    roadmap = root / config.roadmap_file
    if not roadmap.is_file():
        print(f"no {config.roadmap_file} to read: there is no plan to report a position on")
        return 1

    plan = wave(
        roadmap.read_text(encoding="utf-8"),
        read_version(root / config.version_file),
        frozenset(item.identifier for item in items if not item.is_open),
        frozenset(item.identifier for item in items),
        {item.identifier: item.blocked_by for item in items},
        _deferrals(items),
    )
    print(render.format_wave(plan, {item.identifier: item for item in items}))
    _say_read_from_base(args, replaced)
    if (
        plan.step is None
        or plan.problems
        or plan.stale
        or plan.unread
        or (plan.gate is not None and plan.gate.unknown_ids)
    ):
        return 1
    return 0


def cmd_picks(args: argparse.Namespace) -> int:
    """The what's-left pick list: the gate's open work by feature, and the build that can start.

    One call for the list a "what's left" report gives, which a helper rebuilt
    by script from `wave`, the item files and the roadmap for every report
    (`PL-G2HP`). `picks.picks` decides the lines; this reads as `next` does -
    the default branch's copy of an item moved since the fork, the plan, the
    claims in flight - and says which refs went unread.

    Exits non-zero where there is no list to give, as `wave` does: no
    roadmap, a plan that cannot be read, no recorded gate, or a gate naming an
    id the store does not hold, whose state is then unknown rather than open.
    And where the list is given but a roadmap list entry was not read whole,
    which it names as `wave` does, since a count it printed may be short
    (`PL-GMR6`).
    """
    items, config, replaced = _load_to_read(args)
    root = _invocation(args).root
    flight = _flight(args)
    plan = _plan(root, items, config) if (root / config.roadmap_file).is_file() else None
    failure = ""
    if not (root / config.roadmap_file).is_file():
        failure = f"no {config.roadmap_file} to read: there is no gate to list the work of"
    elif plan is None:
        failure = f"{config.roadmap_file} could not be read; `docket wave` says what is wrong"
    elif plan.gate is None:
        failure = "the plan records no gate to list; `docket wave` says which beat is due"
    elif plan.gate.unknown_ids:
        failure = (
            "the gate names ids the store does not hold, so its open work cannot be counted: "
            + ", ".join(plan.gate.unknown_ids)
        )
    if failure or plan is None:
        print(failure)
        _say_unread(args, flight)
        return 1
    print(
        render.format_picks(
            picks(
                items,
                plan,
                flight.ids,
                workflow_paths=config.workflow_paths,
                generator_paths=config.generator_paths,
                delegation=config.delegation(),
            )
        )
    )
    _say_read_from_base(args, replaced)
    _say_unread(args, flight)
    return 1 if plan.unread else 0


def cmd_trend(args: argparse.Namespace) -> int:
    """How the balance between the two halves of the project has moved.

    It looks backwards at closures, as `inflow` does at filings; everything else
    describes the project as it stands, so "is the apparatus taking more of the
    work than it used to" had no answer short of a session reading the store and
    the history and classifying both by hand.

    Refuses without `workflow_paths`, exactly as the lane arguments to `next`
    do and for the same reason: with no boundary declared there are no halves,
    and answering anyway would mean drawing the line on the project's behalf
    and presenting the result as its own.

    It reads git without fetching. Every question here is about this
    repository's own history, which a fetch does not change - unlike `branch`
    and `stranded`, whose findings are claims about what the *base* does not
    hold.
    """
    _, items, config = _load(args)
    if not config.workflow_paths:
        print(
            f"Cannot answer: no `workflow_paths` are declared in {CONFIG_NAME}, so "
            "nothing separates the apparatus from the product. Declaring them is "
            "what makes this - and `docket next product` / `docket next workflow` - "
            "answerable."
        )
        return 1
    inv = _invocation(args)
    # `None` under `--no-git`, not a bare `Churn()`: whether git was asked is
    # this command's to say, and an empty reading cannot say it (`PL-PWH6`).
    history = None if inv.git is None else churn(inv.root, runner=inv.git)
    report = analyze_trend(items, history, config, by=args.by, today=args.today or date.today())
    if history is not None and history.declined:
        # A measurement with an unread stretch of history is not the measurement
        # it looks like, and the shape of a trend is exactly what a missing
        # stretch changes (`PL-Q9Z1`).
        print(f"Lines written: partial - {history.declined}.")
        print()
    print(render.format_trend(report))
    return 0


def cmd_inflow(args: argparse.Namespace) -> int:
    """What the apparatus is still being handed, period by period.

    `trend` reports what was closed; this reports what was filed, so "is the
    accumulation slowing?" has an answer other than a session scripting it over
    the whole store (`PL-WXKD`). It reads the store, and asks git which item's
    work filed each item only where some item records `sweep:` (`PL-CJGH`).
    Refuses without `workflow_paths`, as `trend` does and for the same reason:
    with no boundary declared, no filing is an apparatus filing.

    `--lane product` counts the product filings triage's generator check asks
    about instead, so a product head whose fix did not hold is listed as an
    apparatus one is (`PL-K5CX`).
    """
    _, items, config = _load(args)
    if not config.workflow_paths:
        print(
            f"Cannot answer: no `workflow_paths` are declared in {CONFIG_NAME}, so "
            "no filing can be told apart as apparatus work."
        )
        return 1
    report = analyze_inflow(
        items,
        config,
        by=args.by,
        today=args.today or date.today(),
        lane=args.lane,
        filing=_sweep_filing(args, items),
        lanes=_lane_history(args),
    )
    print(render.format_inflow(report))
    return 0


def _sweep_filing(args: argparse.Namespace, items: Sequence[Item]) -> FilingParents | None:
    """Which items' work filed each item, read only where some item records `sweep:`.

    `inflow` needs the answer only to count a sweep's filings apart, so a store
    with no sweep asks git nothing. The history is `HEAD`'s, the copy of the
    store that `_load` reads.
    """
    if not any(item.sweep for item in items):
        return None
    inv = _invocation(args)
    if inv.git is None:
        return FilingParents(
            declined="`--no-git` was given, so git was not asked which commit filed each item"
        )
    return filing_parents(inv.root, "HEAD", inv.tracked, runner=inv.git)


def _lane_history(args: argparse.Namespace) -> LaneHistory:
    """`workflow_paths` as each committed text of the config declared it, for `inflow`.

    A filing's lane is judged by its own day's list as well as today's, so
    taking a deleted file off the list does not move earlier filings out of
    the workflow lane (`PL-LJK4`). The history is `HEAD`'s, as `_sweep_filing`
    reads it.
    """
    inv = _invocation(args)
    if inv.git is None:
        return LaneHistory(
            declined=f"`--no-git` was given, so git was not asked for {CONFIG_NAME}'s history"
        )
    return lane_history(file_revisions(inv.root, "HEAD", CONFIG_NAME, runner=inv.git))


def _missed_expectations(
    items: Sequence[Item],
    config: Config,
    today: date,
    filing: FilingParents | None = None,
    lanes: LaneHistory | None = None,
) -> str:
    """What a cut says about apparatus inflow: the predictions it broke, or nothing.

    Silent when every prediction holds, which is the report the owner asked
    for - one that speaks when the trend is not the expected one (`PL-WXKD`).
    A project declaring no `workflow_paths` has no apparatus to report on.

    A miss ends by saying what to do about it. `PL-04KR` names a broken
    prediction as its trigger to investigate, but the report said only what
    broke. v0.6.11 to v0.6.14 each printed two misses for the week of
    2026-10-19, and no session filed an item until 2026-11-03 (`PL-P6KV`).
    """
    if not config.workflow_paths:
        return ""
    lines = missed_inflow(analyze_inflow(items, config, today=today, filing=filing, lanes=lanes))
    if not lines:
        return ""
    return "\n".join(
        [
            "\nApparatus inflow missed a prediction pre-registered in PL-04KR; "
            "`bin/docket inflow` has the table:",
            *(f"  {line}" for line in lines),
            "  A miss is PL-04KR's trigger to investigate. Unless `bin/docket feature "
            f"{INFLOW_FEATURE}` already lists an open item on this miss, file one with "
            f'`bin/docket new --feature {INFLOW_FEATURE} "..."` and say so in the reply.',
        ]
    )


def cmd_stranded(args: argparse.Namespace) -> int:
    """Work that exists on a branch and nowhere this checkout can otherwise see.

    Two reads, printed together because a reader asking "is anything only on a
    branch" means both and would not think to run two commands. `stranded`
    answers it for items - which ids no other tree holds, and which of the ids
    the base *does* hold have a copy on some ref that is ahead of it
    (`PL-KSCW`); `orphaned` answers it for everything else, by content across
    the base, which is the half that was missing while a dropped commit
    touching a skill or `src/` went unreported (`PL-3D2M`).

    Exits zero whether or not it finds any: an item on a branch that is still
    being worked is the normal case, and the command cannot tell that from an
    item on a branch nobody will merge. Reporting is the whole job; deciding
    which of the two a branch is remains the reader's.

    **This fetches, and the library functions it calls do not**, exactly as
    `cmd_branch` does and for a sharper reason than that one has. Every finding
    below is a claim about what the default branch does *not* hold, so a base
    nobody refreshed reports whatever merged since the last fetch as lost - and
    the recovery this command hands over is a `git checkout` that overwrites
    the newer copy with the older one. That is not the hazard in theory: it
    happened on 2026-09-05, eight minutes after `#325` merged (`PL-KBFN`,
    `PL-39B7`). `--no-fetch` is for the caller that already fetched and for a
    checkout with no network; the report says which of the two happened.

    A stale base is not the only way that recovery went wrong, and the other
    way is now closed rather than caveated: a `git checkout` is printed only
    for an item the base does not hold at all. An item it holds is handed a
    diff to read, and a branch holding a copy the base is ahead of is not
    listed at all (`PL-MBTZ`).

    **Nor for an item a pull request open on its branch carries** (`PL-MTHC`).
    That item is on its way to the base, and a copy recovered from the branch
    is a second add of the same file, which the merge bringing the first in
    conflicts on: `PL-8ZGY`'s agreed corrections were lost that way. So the
    forge is asked, once and only where something is listed, and the item is
    handed the pull request to wait for instead. The same answer splits an
    edit to an item the base holds and a branch `orphaned` names, since work
    an open pull request carries is in flight there too, and asking once keeps
    the three readings on one answer (`PL-X3NY`).
    """
    _, items, _ = _load(args)
    inv = _invocation(args)
    # Before the fetch, because the fetch is the network: `stranded --no-git`
    # went there before it looked at the flag.
    if inv.git is None:
        print(NO_GIT)
        return 0
    report = _stranded(items, args)
    if report is None:
        print(
            "the store is not below the repository root, so git cannot be asked "
            "which items exist only on a branch"
        )
        return 0
    left = _orphaned(args)
    refs = {ref for item in report.items for ref in item.branches}
    refs.update(ref for edit in report.edits for ref in edit.branches)
    if left is not None:
        refs.update(branch.ref for branch in left.branches)
    carried = _carried(args, inv, refs)
    print(render.format_stranded(report, rests_on=_refs_line(args), carried=carried))
    if left is not None:
        print()
        print(render.format_orphaned(left, carried=carried))
    return 0


def cmd_branch(args: argparse.Namespace) -> int:
    """Where this branch stands against the default branch, asked again.

    The session-start hook asked it once, at session start, on a condition that
    develops during a session: another session merges while this one is still
    discussing what to build, and the base goes stale under it. Nothing looked
    again, so it surfaced at push time as a merge conflict.

    **This fetches, and the library function it calls does not.** The decision
    has to stay answerable from a bare checkout with no network, so
    `branch_state` reads only what the checkout holds - but a command whose one
    question is "has the base moved" would answer "current" from a ref nobody
    refreshed, which is a confident wrong answer of exactly the kind the rest
    of this package refuses to give. So the command refreshes first and says
    which of the two happened. `--no-fetch` is for the caller that already
    fetched - the hook among them - and for a checkout with no network.

    **And it asks the forge, where the project names a way to, and the snapshot
    does not** (`PL-8BR0`). A squash lands none of a branch's commits by hash
    and a queue-only commit is no content evidence of a merge (`PL-JBRC`), so a
    branch whose captures-only pull request merged read as one to merge, and
    as current once it had merged the base in; the forge's word on the newest
    pull request is the evidence. `vcs.with_newest_pull_request` asks only
    where the answer could move the advice, and `--if-stale` reads the refined
    answer, so a branch whose pull request merged is said even at `behind 0`.
    """
    inv = _invocation(args)
    if inv.git is None:
        # `--brief` and `--if-stale` print into something a session reads
        # whether or not it asked, so they say nothing, as for an absent base.
        if not (args.brief or args.if_stale):
            print(NO_GIT)
        return 0
    state = _snapshot(args).branch
    if state.absent and (args.brief or args.if_stale):
        # Nothing to compare against, and both callers here are printing into
        # something a session reads whether or not it asked: a line explaining
        # why there is no position is worth having when a person asks, and is
        # noise when nobody did.
        return 0
    lookup = _newest_pull_request(inv.root, inv.config)
    if lookup is not None:
        state = with_newest_pull_request(state, lookup, inv.root, runner=inv.git)
    if args.if_stale and state.disposition == CURRENT:
        return 0
    # The full answer adds `stranded`'s one line, so a reply's closing block is
    # one command rather than three (`PL-CM40`); `--brief` and `--if-stale`
    # are the hook's, and leave it out.
    full = not (args.brief or args.if_stale)
    print(
        render.format_branch_state(
            state,
            None if args.brief else _flight(args),
            rests_on=_refs_line(args),
            stranded=_stranded(_load(args)[1], args) if full else None,
        )
    )
    return 0


#: How long `open_pull_requests_command` and `newest_pull_request_command` are
#: given. Short, because this sits in front of an answer the command already
#: has without it: the pull-request half sharpens the report and is never what
#: the report is for, so a slow forge costs a reader seconds and then gets the
#: unasked reading.
OPEN_LOOKUP_TIMEOUT = 8.0


def _open_pull_requests(
    args: argparse.Namespace, root: Path, config: Config
) -> Callable[[], Mapping[str, int | None] | None] | None:
    """A way to ask which branches have a pull request open, or None if there is none.

    A callable rather than an answer, so that a command with no branch to ask
    about reaches nothing at all.

    The answer maps each branch to its pull request's number, where the command
    printed one after the name - `claude/pl-k7qx-thing 920` - and to `None`
    where it printed the name alone, which is the whole of the contract a
    project's own command owes (`PL-7TVT`). A branch name cannot hold a space,
    so the first field is the name however the line continues.

    **Every way this can fail is a skip, never a failure**, which is the
    contract `tools/pr_title_check.py --discover` already holds to: no command
    configured, no token, no network, a forge that refused, a timeout, a
    command that is not there. `flight` has to answer from a bare or offline
    checkout, and a report that failed when it could not look would be worse
    than the gap it closes. What must never happen is a skip reading as
    "asked, and nothing is open" - it cannot here, because `None` reaches
    `SettledReport.asked` and the wording changes with it.
    """
    command = config.open_pull_requests_command
    if getattr(args, "no_remote", False) or not command:
        return None

    def ask() -> Mapping[str, int | None] | None:
        done = _run_forge_command(command, root)
        if isinstance(done, str) or done.returncode != 0:
            return None
        found: dict[str, int | None] = {}
        for line in split_lines(done.stdout):
            fields = line.split()
            if not fields:
                continue
            number = fields[1].lstrip("#") if len(fields) > 1 else ""
            found.setdefault(fields[0], pr_number(number))
        return found

    return ask


def _armed_failing(
    args: argparse.Namespace, root: Path, config: Config
) -> Callable[[], Mapping[str, tuple[int | None, str]] | None] | None:
    """A way to ask which armed pull requests have a failed required check, or None.

    `armed_failing_command` answers it (`PL-0T8L`). Each line is `BRANCH
    NUMBER CHECKS`: a branch name holds no space and a number none, so the rest
    of the line names the checks however it is spelt. The answer maps each
    branch to its number and that text. None for the whole is a command that
    failed, timed out or could not run, which is never "none failed", as
    `_open_pull_requests` says of its own.
    """
    command = config.armed_failing_command
    if getattr(args, "no_remote", False) or not command:
        return None

    def ask() -> Mapping[str, tuple[int | None, str]] | None:
        done = _run_forge_command(command, root)
        if isinstance(done, str) or done.returncode != 0:
            return None
        found: dict[str, tuple[int | None, str]] = {}
        for line in split_lines(done.stdout):
            fields = line.split(maxsplit=2)
            if not fields:
                continue
            number = pr_number(fields[1].lstrip("#")) if len(fields) > 1 else None
            found.setdefault(fields[0], (number, fields[2] if len(fields) > 2 else ""))
        return found

    return ask


def _failing_pull_requests(
    args: argparse.Namespace, inv: Invocation, report: FlightReport
) -> FailingPullRequests | None:
    """`_armed_failing`'s answer matched to the refs in `report`, or None where none was asked.

    None means no command, `--no-remote` or `--no-git`, and a report that says
    nothing about checks is then the honest answer.
    """
    ask = _armed_failing(args, inv.root, inv.config)
    if ask is None or inv.git is None:
        return None
    return failing_pull_requests(inv.root, report, failing=ask, runner=inv.git)


def _run_forge_command(
    command: str, root: Path, *extra: str, timeout: float = OPEN_LOOKUP_TIMEOUT
) -> subprocess.CompletedProcess[str] | str:
    """Run a command a project named for asking its forge: what it did, or why it did not run.

    Both forge commands run through here, from the repository root and under
    `OPEN_LOOKUP_TIMEOUT`, so a timeout, a command that is not there and one
    that is not a single simple command fail one way for both. Its words are
    the ones bash would hand the program, read by `docket.shell.argv`
    (`PL-RHPK`), and `extra` is appended to them. Every exception is a
    failure, never a raise: the commands asking are reports with an answer of
    their own to fall back on.
    """
    words = argv(command)
    if words is None:
        return "it could not be run (it is not one simple command of words)"
    try:
        return subprocess.run(
            [*words, *extra], cwd=root, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        return f"it gave no answer within {timeout:g} s"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return f"it could not be run ({error})"


def _newest_pull_request(
    root: Path, config: Config
) -> Callable[[str, str], PullRequestLookup] | None:
    """A way to ask what became of a branch's newest pull request, or None if there is none.

    `newest_pull_request_command` answers it, with the branch and the default
    branch's name appended (`PL-8BR0`), and `vcs.with_newest_pull_request` and
    `arming.arm` ask it only where the answer could move theirs. The contract
    is `Config`'s: exit 0 and `NUMBER STATE HEAD`, exit 0 and nothing where no
    pull request was ever opened from the branch, non-zero where it could not
    ask.

    **What could not be read is said, and never read as "none opened"**, the
    answer that would leave the content reading standing without a word: a
    command that failed, timed out, or printed a line of any other shape comes
    back `declined`, naming the command, and `branch` says so while `arm`
    answers `unknown` on it.
    """
    command = config.newest_pull_request_command
    if not command:
        return None

    def ask(branch: str, base: str) -> PullRequestLookup:
        done = _run_forge_command(command, root, branch, base)
        if isinstance(done, str):
            return PullRequestLookup(declined=f"`{command}` was not answered: {done}")
        if done.returncode != 0:
            return PullRequestLookup(declined=f"`{command}` exited {done.returncode}")
        said = [line.strip() for line in done.stdout.split("\n") if line.strip()]
        if not said:
            return PullRequestLookup()
        fields = said[0].split()
        if (
            len(fields) == 3
            and (number := pr_number(fields[0])) is not None
            and fields[1] in PULL_STATES
            and all(char in "0123456789abcdef" for char in fields[2].lower())
        ):
            return PullRequestLookup(NewestPullRequest(number, fields[1], fields[2]))
        return PullRequestLookup(
            declined=f"`{command}` answered {said[0]!r}, which is not `NUMBER STATE HEAD`"
        )

    return ask


def _auto_merge(root: Path, config: Config) -> Callable[[int], arming.AutoMerge] | None:
    """A way to ask when a pull request's auto-merge was last switched, or None if there is none.

    `auto_merge_command` answers it, with the pull request's number appended
    (`PL-8TPV`). As for `_newest_pull_request`, a command that failed, timed
    out or printed a line of any other shape comes back `declined`, naming the
    command, and `arm` answers `unknown` on it.
    """
    command = config.auto_merge_command
    if not command:
        return None

    def ask(number: int) -> arming.AutoMerge:
        done = _run_forge_command(command, root, str(number))
        if isinstance(done, str):
            return arming.AutoMerge(declined=f"`{command}` was not answered: {done}")
        if done.returncode != 0:
            return arming.AutoMerge(declined=f"`{command}` exited {done.returncode}")
        said = [line.strip() for line in done.stdout.split("\n") if line.strip()]
        if not said:
            return arming.AutoMerge()
        fields = said[0].split()
        if len(fields) == 2 and fields[0] in (arming.AUTO_MERGE_ON, arming.AUTO_MERGE_OFF):
            return arming.AutoMerge(state=fields[0], at=fields[1])
        return arming.AutoMerge(
            declined=f"`{command}` answered {said[0]!r}, which is not `STATE TIME`"
        )

    return ask


#: How long `blind_count_command` is given. Longer than the forge's limit,
#: because the count parses each test file the branch changes, and a count
#: that timed out holds the pull request rather than arming it.
COUNT_TIMEOUT = 60.0


def _command_count(command: str, root: Path, *extra: str) -> arming.CommandCount:
    """The whole number `command` prints, run with `extra` appended, or why it gave none.

    A command that failed, timed out or printed anything but one whole number
    comes back `declined`, naming the command, and `arm` holds on it.
    """
    done = _run_forge_command(command, root, *extra, timeout=COUNT_TIMEOUT)
    if isinstance(done, str):
        return arming.CommandCount(declined=f"`{command}` was not answered: {done}")
    if done.returncode != 0:
        err = " ".join(done.stderr.split())
        return arming.CommandCount(
            declined=f"`{command}` exited {done.returncode}" + (f": {err}" if err else "")
        )
    said = [line.strip() for line in done.stdout.split("\n") if line.strip()]
    if len(said) == 1 and (count := whole_number(said[0])) is not None:
        return arming.CommandCount(count=count)
    return arming.CommandCount(
        declined=f"`{command}` answered {done.stdout.strip()!r}, which is not a whole number"
    )


def _blind_count(root: Path, config: Config) -> Callable[[], arming.CommandCount] | None:
    """A way to count the blind review passes a branch owes, or None if there is none.

    `blind_count_command` answers it, with nothing appended (`PL-HDRN`).
    """
    command = config.blind_count_command
    if not command:
        return None
    return lambda: _command_count(command, root)


def cmd_flight(args: argparse.Namespace) -> int:
    """Which items are being worked on a branch, and how long since each moved.

    Exits zero whether or not it finds any, for the reason `stranded` does:
    an unmerged branch is a live session or abandoned work, the command cannot
    tell which, and reporting is the whole job.

    **Except for the branches that have answered it themselves** (`PL-Q664`).
    `claims.settled_branches` names the refs that hold nothing live but their
    own close-outs and which no pull request is open on, and those move out of
    the list the age is meant to separate. It reads the `Holdings` `_flight`
    already made (`PL-N162`), since a close-out releases the branch's claim and
    only the holds still say which ref closed what. It is asked here rather
    than inside `_flight` because it may ask the forge, and that is wanted by
    the command whose whole question it is.

    **And it prints what the claim record adds** (`PL-N162`, `PL-MB2W`'s
    spec): each row's kind and state, from the `Holdings` rather than the
    `FlightReport`, which has no field for them; lapsed claims on items the
    base holds open; and an `unclaimed:` row per work branch that claims
    nothing, asked of `claims.claims_nothing`. That last walks each branch again,
    so it is asked here and by no command that only ranks against the report.
    """
    inv = _invocation(args)
    if inv.git is None:
        print(NO_GIT)
        return 0
    report = _flight(args)
    # One question to the forge for both readings, asked wherever a row exists:
    # the settled rows and the pull-request clause on every live row ask it the
    # same thing (`PL-7TVT`), and a report with no row asks nothing.
    lookup = _open_pull_requests(args, inv.root, inv.config)
    answer = lookup() if lookup is not None and report.branches else None
    opened = None if lookup is None else (lambda: answer)
    settled = settled_branches(inv.root, _holdings(args), opened=opened, runner=inv.git)
    reviews = open_pull_requests(inv.root, report, opened=opened, runner=inv.git)
    # Asked on every run, rows or none: a stuck pull request on a branch that
    # carries no item is still worth naming (`PL-0T8L`).
    failures = _failing_pull_requests(args, inv, report)
    # Every open pull request, whether or not its branch carries an item, since
    # a thread can wait on the owner on any branch (`PL-52SV`). The forge is
    # asked once, above; an unanswered lookup asks nothing here.
    if lookup is None:
        opened_now = None
    elif report.branches:
        opened_now = answer
    else:
        opened_now = lookup()
    unasked = (
        arming.unasked_pull_requests(
            inv.root,
            opened_now,
            items_dir=inv.tracked,
            now=_now(args),
            record_dir=inv.config.record_dir,
            runner=inv.git,
        )
        if opened_now is not None and inv.tracked
        else None
    )
    read = _holdings(args)
    # The queue as `holdings` read it: the store this command was pointed at,
    # with the roadmap and the notes the project's settings name.
    queue = with_fields(inv.config, items_dir=inv.tracked)
    forgetful = unclaimed(inv.root, read, queue, runner=inv.git)
    # The ids this checkout's store holds, which `filed there` asks about beside
    # the base, so this branch's own capture is not called absent (`PL-LFNK`).
    here = frozenset(item.identifier for item in _load(args)[1])
    print(
        render.format_flight(
            report,
            _now(args),
            settled,
            reviews,
            read,
            forgetful,
            here,
            failures=failures,
            unasked=unasked,
        )
    )
    _say_snapshot(args)
    return 0


def _instant(text: str) -> datetime:
    """An ISO 8601 instant carrying its offset, for `--now`.

    A value without one is refused rather than read as UTC or as local time:
    an age is a subtraction, and a reference that means two different instants
    on two machines is the error `PL-3QM9` was.
    """
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise argparse.ArgumentTypeError(f"{text!r} carries no UTC offset, e.g. +00:00")
    return value


def _at_least_one(text: str) -> int:
    """A count of picks, for `next --limit` and `concurrent --limit`, refused below one.

    The ranking is sliced with the value as given, so zero printed "Nothing is
    ready to start" at exit 0 over a queue holding work, and a negative value
    sliced from the end - `--limit -2` printed all but the last two picks
    (`PL-RMN8`). "Nothing is ready" is the answer that ends a session's search
    for work, so a count that cannot be honoured is refused instead.
    `concurrent` answered the same values with a batch of one, which reads as
    a real answer to a question nobody can ask (`PL-HY56`).
    """
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more, got {value}")
    return value


def _now(args: argparse.Namespace) -> datetime:
    """The instant a branch's age is measured to.

    `--now` where given, and the clock where nothing is. `--today` alone names
    a day and no time, and is read as the last instant of it in UTC: a commit
    whose UTC date is earlier then ages by exactly the whole days between the
    two dates, which is what every age read under `--today` said before ages
    were measured in elapsed time (`PL-3QM9`), so a caller that states only a
    date is told nothing different about any earlier day.
    """
    now: datetime | None = getattr(args, "now", None)
    if now is not None:
        return now
    today: date | None = getattr(args, "today", None)
    if today is not None:
        return datetime.combine(today, time.max, tzinfo=UTC)
    return datetime.now(UTC)


def cmd_claim(args: argparse.Namespace) -> int:
    """Record that this branch holds the items named: `claiming.claim`, which says how.

    Exit 3 means another branch holds one of them first, or holds one that this
    branch's unpushed claim would have taken from it, now withdrawn; exit 4 that
    the claim was written and did not reach the remote - its push failed, or the
    branch's copy on the remote meant none was tried, the forge naming a pull
    request open on it or not answering - so only this checkout can
    see it until the `claim` the message names publishes it - or that the remote
    could not be asked whether it has the branch, so nothing was pushed. Neither
    is a failure of the command; each is a different next step.
    """
    inv = _invocation(args)
    if inv.git is None:
        print("claim: `--no-git` asks git nothing, and a claim is a commit")
        return claiming.USAGE
    if not inv.tracked:
        print("claim: the store is not below the repository root, so no branch can hold its items")
        return claiming.USAGE
    written = claiming.claim(
        inv.root,
        args.ids,
        items_dir=inv.tracked,
        now=_now(args),
        over=args.over or "",
        reason=args.reason or "",
        trailers=args.trailer,
        fetch=not args.no_fetch,
        push=args.push,
        opened=_open_pull_requests(args, inv.root, inv.config),
        runner=inv.git,
    )
    for line in written.lines:
        print(line)
    if written.code == claiming.CLAIMED:
        for line in _draft_at_claim(args, inv, args.ids):
            print(line)
        for line in _start_brief(args, inv, args.ids):
            print(line)
    return written.code


#: What an item's own status asks for before the work, printed at its claim.
FIRST_STEP = {
    "untriaged": "untriaged - triage it first, in this session",
    "needs-decision": "needs-decision - take the design round first, in item files only",
}


def _start_brief(args: argparse.Namespace, inv: Invocation, keys: Sequence[str]) -> list[str]:
    """What a session has to know before it starts the items it has just claimed (`PL-Z5WB`).

    Each fact is one another command already reads, and a session was asked to
    remember the command. Printed at the claim, it arrives when it is needed:
    the step the item's status asks for first, a status another branch moved,
    the `RE-CONFIRM` reading of an old item, and the declared files that a live
    branch has already changed. A line prints only where it applies, so a claim
    with nothing to say about it prints nothing. It refuses nothing, because the
    claim is already made.
    """
    _, items, config = _load(args)
    claimed = [item for key in keys if (item := find_item(items, key)) is not None]
    if not claimed or inv.git is None:
        return []
    today = args.today or date.today()
    flight = _flight(args)
    files = files_in_flight(inv.root, flight, runner=inv.git)
    lines: list[str] = []
    for item in claimed:
        said: list[str] = []
        if item.status in FIRST_STEP:
            said.append(f"  {FIRST_STEP[item.status]}")
        said.extend(render.format_status_elsewhere(_holdings(args), item.identifier, _now(args)))
        if item.added is None or (today - item.added).days > config.recheck_after_days:
            said.append(_since_filed(args, item, inv.root, config))
        for entry in observed_conflicts(item, files):
            said.append(f"  {entry.describe()} has changed files this item declares:")
            said.extend(f"    {path}" for path in entry.paths)
        if said:
            lines.extend([f"claim: before you start {item.identifier}:", *said])
    # `claiming.claim` has already named the branches it could not read. What
    # only this read asked for, their changed files, is said here.
    if not files.known:
        lines.append(
            f"claim: which files live branches have changed was not read: {files.declined}"
        )
    elif files.unreadable:
        lines.append(
            "claim: the changed files of these branches were not read: "
            f"{', '.join(files.unreadable)}"
        )
    return lines


#: The longest title a draft opened at the claim is given. The title is a
#: placeholder, rewritten when the work is finished, so it is cut rather than
#: risk GitHub refusing a long item title.
DRAFT_TITLE_LIMIT = 120


def _draft_at_claim(args: argparse.Namespace, inv: Invocation, keys: Sequence[str]) -> list[str]:
    """Open the branch's pull request as a draft once the claim is published, and say so.

    **Opened at the claim, the pull request has its number before the item
    closes** (`PL-86DN`). `set --status done` then writes `pr:` in the closing
    commit, and `pr_record_check.py` passes on the first run after it. Opened
    after the closing push, as 116 pull requests were between 2026-09-26 and
    2026-10-25, it failed that run and cost a second push. A draft, because a
    claim rides it and GitHub merges no draft (`PL-H14W`).

    Nothing is opened where the forge names a pull request open on the branch
    already. Where it cannot be opened - no command, `--no-remote`, a forge
    that did not answer or refused - the lines say why and name the step the
    session takes instead, so a claim never reads as having opened one it did
    not. A failure here never fails the claim, which is already published.
    """
    root, command = inv.root, inv.config.open_draft_command
    opened = _open_pull_requests(args, root, inv.config)
    instead = (
        "  Open it as a draft with your own GitHub tool now, before any work, so the "
        "closing commit can carry its number."
    )
    if not command or opened is None or inv.git is None:
        return []
    branch = head_branch(root, inv.git)
    if not branch:
        return ["claim: no draft pull request opened: HEAD is on no branch", instead]
    answer = opened()
    if answer is None:
        return [
            f"claim: no draft pull request opened: whether one is open on {branch} could not "
            "be read",
            instead,
        ]
    if branch in answer:
        number = answer[branch]
        return [f"claim: pull request {f'#{number} ' if number else ''}is open on {branch}"]
    _, items, _ = _load(args)
    first = find_item(items, keys[0]) if keys else None
    ids = ", ".join(as_identifier(key) for key in keys)
    title = f"{ids}: {first.title}" if first is not None else ids
    if len(title) > DRAFT_TITLE_LIMIT:
        title = title[: DRAFT_TITLE_LIMIT - 3].rsplit(" ", 1)[0] + "..."
    base = default_branch(root, runner=inv.git)
    done = _run_forge_command(command, root, branch, base, title)
    if isinstance(done, str):
        return [f"claim: no draft pull request opened: `{command}` {done}", instead]
    said = done.stdout.strip()
    number = pr_number(said)
    if done.returncode != 0 or number is None:
        why = " ".join(done.stderr.split()) or f"it exited {done.returncode}, printing {said!r}"
        return [f"claim: no draft pull request opened: {why}", instead]
    return [
        f"claim: opened draft pull request #{number} on {branch}; `set --status done` "
        "writes its number when the item closes"
    ]


def cmd_yield(args: argparse.Namespace) -> int:
    """End this branch's claim on the items named without closing them.

    Exit 4 as for `claim`: a yield that did not reach the remote is one every
    other session still reads past, so it is not reported as done.
    """
    inv = _invocation(args)
    if inv.git is None:
        print("yield: `--no-git` asks git nothing, and a yield is a commit")
        return claiming.USAGE
    if not inv.tracked:
        print("yield: the store is not below the repository root, so no branch can hold its items")
        return claiming.USAGE
    written = claiming.yield_claims(
        inv.root,
        args.ids,
        items_dir=inv.tracked,
        now=_now(args),
        trailers=args.trailer,
        runner=inv.git,
    )
    for line in written.lines:
        print(line)
    return written.code


def cmd_arm(args: argparse.Namespace) -> int:
    """Whether this branch's pull request may be armed: `arming.arm`, which says how.

    Exit 0 is `arm`, 1 is `hold`, `behind N` or `landed` - the line printed
    says which - and 2 is `unknown`: something the answer rests on could not be
    read. 3 is a `hold` for the owner's read that no `Owner-ask` record says
    what to ask about, so nothing may be sent to the owner (`PL-TLPH`).
    `newest_pull_request_command`, where the project names one, is how it
    learns that the pull request has already merged (`PL-8BR0`).

    With `--owner-ask` it answers one question for `.claude/hooks/owner_ask_guard.py`:
    what may be sent to the owner about this pull request. It prints the
    recorded ask, one line for each of its parts, and exits 0. Where the pull request waits on
    the owner's read and no `Owner-ask` record says what to ask, it prints why
    nothing may be sent, led by "send the owner nothing", and exits 3. Every
    other answer prints its first line and exits with its own status: 2 where
    it cannot answer, and 1 otherwise (`PL-R1HT`). That reading skips the
    checks that only decide between arming and the other holds, so it takes
    a fraction of the full answer's time (`PL-3D2F`).

    With `--merge-hold BRANCH` it answers for a required check on GitHub:
    whether anything `arm` reads from the commits of `BRANCH`'s copy on the
    remote holds its merge (`arming.merge_hold`, `PL-39Y1`). It neither
    fetches nor asks the forge, and exits 0 for a pass, 1 for a hold and 2
    where it cannot answer.
    """
    inv = _invocation(args)
    unknown = arming.EXIT[arming.UNKNOWN]
    if inv.git is None:
        print("unknown - `--no-git` asks git nothing, and the answer is read from git")
        return unknown
    if not inv.tracked:
        print(
            "unknown - the store is not below the repository root, so no path can be "
            "told apart from it"
        )
        return unknown
    if args.merge_hold:
        verdict = arming.merge_hold(
            inv.root,
            args.merge_hold,
            items_dir=inv.tracked,
            now=_now(args),
            record_dir=inv.config.record_dir,
            runner=inv.git,
        )
        if verdict.answer in (arming.ARM, arming.BEHIND):
            print(
                f"pass - nothing `bin/docket arm` reads from {args.merge_hold}'s commits holds "
                "its merge"
            )
            print(
                "  Not read here: whether its blind review passes ran. `bin/docket arm` counts "
                "them in the session."
            )
            return 0
        for said in verdict.lines:
            print(said)
        return verdict.code if verdict.answer == arming.UNKNOWN else 1
    if args.owner_ask:
        verdict = arming.arm(
            inv.root,
            items_dir=inv.tracked,
            now=_now(args),
            record_dir=inv.config.record_dir,
            fetch=not args.no_fetch,
            runner=inv.git,
            newest=_newest_pull_request(inv.root, inv.config),
            owner_ask=True,
        )
        line = verdict.sendable
        if line is not None:
            print(line)
            return 0
        lead = "send the owner nothing: " if verdict.unasked else ""
        print(f"{lead}{verdict.lines[0]}")
        return verdict.code
    verdict = arming.arm(
        inv.root,
        items_dir=inv.tracked,
        now=_now(args),
        record_dir=inv.config.record_dir,
        fetch=not args.no_fetch,
        runner=inv.git,
        newest=_newest_pull_request(inv.root, inv.config),
        auto_merge=_auto_merge(inv.root, inv.config),
        blind_count=_blind_count(inv.root, inv.config),
    )
    for line in verdict.lines:
        print(line)
    return verdict.code


#: `ci-scope`'s three answers, as the workflow's step output carries them.
SCOPE_ITEMS = "items"
SCOPE_APPARATUS = "apparatus"
SCOPE_FULL = "full"


def cmd_ci_scope(args: argparse.Namespace) -> int:
    """Whether this branch changed item files alone, or apparatus files alone, for CI.

    `quality.yml` asks this on a pull request and skips the steps that no item
    file can change when the answer is `items` (`PL-DXD4`). The answer is
    `items` only when every path the branch changed against `--base`,
    committed or not, lies under the store.

    The answer is `apparatus` when every changed path lies under
    `workflow_paths`, the settings' list of the apparatus's side, and at least
    one lies outside the store. Then `quality.yml` skips the tests that read a
    costly computation, which no apparatus file can change (`PL-STM6`).

    Every other reading answers `full`: a path on the product's side, a branch
    that changed nothing, a diff git could not produce, `--no-git`, and a store
    git cannot address. `full` runs every step, so a reading that cannot show
    the diff is item or apparatus files alone takes the answer that skips
    nothing.

    The changed paths are `verify.changed_paths`, the read `docket verify`
    takes its diff from. The store is the one `docket.toml` names.

    Prints the answer and the reason for it. With `--github-output`, it also
    appends `scope=<answer>` to that file, which is how a GitHub Actions step
    hands a value to the steps after it. Exits 0 for either answer, because the
    answer is the output: a failing step would fail the job that this command
    exists to shorten.
    """
    answer, why = _ci_scope(_invocation(args), args.base)
    print(f"{answer} - {why}")
    if args.github_output is not None:
        with args.github_output.open("a", encoding="utf-8") as output:
            output.write(f"scope={answer}\n")
    return 0


def _ci_scope(inv: Invocation, base: str) -> tuple[str, str]:
    """`ci-scope`'s answer and the reason for it, for `cmd_ci_scope` to print."""
    if inv.git is None:
        return SCOPE_FULL, "`--no-git` asks git nothing, and only git can say what a branch changed"
    if not inv.tracked:
        return SCOPE_FULL, (
            "the store is not below the repository root, so no path can be told apart from it"
        )
    try:
        paths = changed_paths(inv.root, base)
    except GitUnanswered as silence:
        return SCOPE_FULL, f"what this branch changed against {base} could not be read: {silence}"
    if not paths:
        return SCOPE_FULL, f"this branch changed nothing against {base}"
    outside = [path for path in paths if not is_under(path, (inv.tracked,))]
    product = [path for path in outside if not is_under(path, inv.config.workflow_paths)]
    if product:
        count = len(product)
        return SCOPE_FULL, (
            f"{count} changed path{'' if count == 1 else 's'} outside {inv.tracked} and "
            f"outside `workflow_paths`, the first {product[0]}"
        )
    if outside:
        count = len(outside)
        return SCOPE_APPARATUS, (
            f"all {len(paths)} changed paths against {base} are under `workflow_paths`, "
            f"and {count} of them outside {inv.tracked}, the first {outside[0]}"
        )
    count = len(paths)
    return SCOPE_ITEMS, (
        f"all {count} changed path{'' if count == 1 else 's'} against {base} are under "
        f"{inv.tracked}"
    )


def cmd_record(args: argparse.Namespace) -> int:
    """Write a pull request number onto the closures a branch, or a merge, introduced.

    Two forms, one for each moment the number can be written, and the first is
    the rule (`PL-HMZZ`).

    `record N` runs on the branch while its pull request is open. It writes
    `pr: N` onto every closure this checkout introduces - `done` here and not
    on the default base, committed or still in the working tree, which is the
    set `tools/pr_title_check.py` holds the title to - and the pull request's
    own required check, `tools/pr_record_check.py`, refuses a closure that
    does not carry it. So the number is a fact recorded before the merge by
    the one party that knows it, and nothing infers it from history
    afterwards. That inference read the merge subjects on the base and then
    each item file's own history, and ten items in three weeks were the shapes
    of history that misled it. A closure the base does not hold yet may have
    its number *replaced*, because a pull request closed unmerged and reopened
    is the one way a closure legitimately changes number; a landed closure is
    never written by this form at all.

    `record N --merge SHA` is the explicit form, for a closure that reached
    the base without its number - closed before the rule, or merged past the
    check. `closed_by` supplies what that merge closed, by comparing its tree
    against its parent's, and the number is taken rather than derived, so no
    subject can defeat it. It restates the released bullets of what it closed
    as well, since a closure that shipped without its number shipped a bullet
    without one too. An item already carrying a *different* number is refused
    rather than overwritten here: two numbers for one landed closure means one
    of them is wrong, and which is not something this can know.
    """
    directory, items, config = _load(args)
    inv = _invocation(args)
    root, tracked = inv.root, inv.tracked
    if inv.git is None:
        print(
            "record: `--no-git` asks git nothing, and only git can say what a branch or a "
            "merge closed"
        )
        return 2
    if not tracked:
        print("record: the store is not below the repository root, so git cannot say what closed")
        return 2
    if args.number < 1:
        print(f"record: #{args.number} is not a pull request number")
        return 2
    if args.merge is None:
        status = _record_on_branch(directory, items, root, tracked, inv.git, args)
        if status == 0 and not args.dry_run:
            _run_record_command(config.record_command, root)
        return status

    merge = args.merge
    report = closed_by(merge, root, items_dir=tracked, runner=inv.git)
    if not report.known:
        print(f"record: declined to read {report.declined}")
        return 2

    number = str(args.number)
    known = {item.identifier: item for item in items}
    written: list[str] = []
    unchanged: list[str] = []
    absent: list[str] = []
    conflicting: list[tuple[str, str]] = []
    for identifier, _path in report.closed:
        item = known.get(identifier)
        if item is None:
            absent.append(identifier)
        elif item.pr == number:
            unchanged.append(identifier)
        elif item.pr:
            conflicting.append((identifier, item.pr))
        else:
            _write_pr(directory, item, number, args.dry_run)
            written.append(identifier)

    verb = "would record" if args.dry_run else "recorded"
    for identifier in written:
        print(f"{identifier}: {verb} `pr: {number}`")
    for identifier in unchanged:
        print(f"{identifier}: already records `pr: {number}`; nothing to write")
    for identifier in absent:
        print(f"{identifier}: closed by `{merge}` but no longer in the store; nothing written")
    if not report.closed:
        print(f"`{merge}` closed no item, so #{number} is owed to nothing")
    for identifier, existing in conflicting:
        print(
            f"{identifier}: closed by `{merge}`, which is #{number}, but the item "
            f"records `pr: {existing}`. One of the two is wrong and this cannot tell "
            f"which, so neither was written."
        )
    # The other half of the same fact: a closure that reached the base without
    # its number and then shipped has a released bullet citing none.
    _restate_notes(
        root,
        {
            identifier: with_fields(known[identifier], pr=number)
            for identifier in written + unchanged
        },
        args.dry_run,
    )
    return 1 if conflicting else 0


#: How long `record_command` is given.
RECORD_COMMAND_TIMEOUT = 60.0


def _run_record_command(command: str, root: Path) -> None:
    """Run the project's `record_command` after the number is written, and print what it says.

    The number is already written, so a command that fails is reported and
    leaves it in place: the copy it makes is a record of its own, and losing
    it must not cost the pull request its number (`PL-SG93`).
    """
    if not command:
        return
    done = _run_forge_command(command, root, timeout=RECORD_COMMAND_TIMEOUT)
    if isinstance(done, str):
        print(f"record: `{command}` did not run: {done}")
        return
    for line in split_lines(done.stdout):
        if line.strip():
            print(line)
    if done.returncode != 0:
        err = " ".join(done.stderr.split())
        print(f"record: `{command}` exited {done.returncode}" + (f": {err}" if err else ""))


def _record_on_branch(
    directory: Path,
    items: Sequence[Item],
    root: Path,
    tracked: str,
    git: GitRunner,
    args: argparse.Namespace,
) -> int:
    """Write `pr: N` onto the closures this checkout introduces, and onto nothing else.

    The closures in question are the done items this checkout changed against
    the default base - committed on the branch or still in the working tree,
    the two moments `make check` runs at - narrowed to those the base does not
    hold as done. An item the base already holds done is a closure that
    landed, whatever this branch did to its file, and is never written here:
    the number a landed closure records is the one its own merge carried.
    Reading "changed" first keeps this at a handful of tree reads rather than
    one per closed item in the store.

    A checkout git cannot compare against the base declines and writes nothing
    - a diff with no merge base, a missing default branch - because the
    alternative is stamping one number across whatever the working tree calls
    done.
    """
    number = str(args.number)
    changed = changed_items(root, default_base(root, runner=git), items_dir=tracked, runner=git)
    if not changed.known:
        print(f"record: declined to read {changed.declined}")
        return 2
    known = {item.identifier: item for item in items}
    candidates = {
        item.identifier: item.path
        for item in items
        if item.status == "done" and item.path and item.identifier in changed.identifiers
    }
    report = closures_on_base(root, candidates, items_dir=tracked, runner=git)
    if not report.known:
        print(f"record: declined to read {report.declined}")
        return 2

    verb = "would record" if args.dry_run else "recorded"
    for identifier in sorted(report.unlanded):
        item = known[identifier]
        if item.pr == number:
            print(f"{identifier}: already records `pr: {number}`; nothing to write")
        elif item.pr:
            if not args.dry_run:
                replace_field(directory, item, "pr", number)
            print(
                f"{identifier}: {verb} `pr: {number}` in place of `pr: {item.pr}`, on a "
                f"closure `{report.base}` does not hold yet"
            )
        else:
            _write_pr(directory, item, number, args.dry_run)
            print(f"{identifier}: {verb} `pr: {number}`")
    if not report.unlanded:
        print(
            f"record: this checkout closes no item that `{report.base}` does not already "
            f"hold as done, so #{number} is owed to nothing"
        )
    return 0


def _restate_notes(root: Path, by_id: Mapping[str, Item], dry_run: bool) -> int:
    """Put the number on the released bullets that shipped before it existed.

    The other record owed the same fact. `pr` exists so a reader can get from
    a released item back to the change that made it, and a release's notes are
    where that reader is looking - so a number written onto the item and not
    onto the bullet has been recorded in the half nobody reads.

    It belongs to `record N --merge SHA` rather than to `release` because
    repair and prevention are different jobs. A closure carries its number
    before it merges, so the cut renders every bullet with one (`PL-HMZZ`);
    the bullet without one is the closure that reached the base past that
    rule and then shipped, and nothing in a cut can reach a bullet that
    shipped two releases ago, since re-cutting that version to regenerate it
    is refused, correctly (`PL-1MKQ`). This is the only supported route to
    those lines, and it runs with the write that supplies the number, so the
    two halves of the same fact are repaired in one pass.

    Not in the branch form, and the boundary is a fact rather than a
    convenience: that form writes the number of a pull request still open, and
    an item cannot appear in a release's notes before it has merged. There is
    no bullet for it to repair.

    Only an append is ever made, so a run that finds nothing to add writes
    nothing at all. `restate_references` carries why the title is left alone.
    A bullet it declined to read is named by file and line with the reason,
    so the report says what it left as well as what it wrote (`PL-K23D`).
    """
    verb = "would restate" if dry_run else "restated"
    total = 0
    for path in notes_files(root):
        text = path.read_text(encoding="utf-8")
        restated, repaired, declined = restate_references(text, by_id)
        for entry in declined:
            print(
                f"{NOTES_DIR}/{path.name} {entry}. Left as it was, so this bullet may "
                f"still have no route back to its change"
            )
        if not repaired:
            continue
        if not dry_run:
            path.write_text(restated, encoding="utf-8")
        total += len(repaired)
        print(
            f"{NOTES_DIR}/{path.name}: {verb} {len(repaired)} bullet(s) that shipped "
            f"with no route back to the change: {', '.join(repaired)}"
        )
    return total


def _write_pr(directory: Path, item: Item, number: str, dry_run: bool) -> None:
    """Set one item's `pr`, leaving every other byte of the file as it was.

    `insert_field` rather than either of the writers that render from the
    parsed item, and the two reasons are the two defects this line has had.
    `write_item` derives the filename from the title, so on a file whose slug
    has drifted it writes a second file under the same id rather than adding
    one line to the first. While it also removed the old name, that write was
    a delete-plus-add, which took a modify/delete conflict against whoever
    else held the file and left one id under two names once backed out
    (`PL-LBR6`, `PL-5QLP`). `rewrite_item` keeps
    the name and still re-renders the block, so on a file whose keys are in
    some other order, or whose value runs over continuation lines, it removes
    lines as well as adding one - and `verify.sanctioned_queue_edit` read a
    removal as an ordinary content edit, so the close-out that ran `record`
    exactly as instructed came back `REJECT` (`PL-7K8Y`). It reads the item
    now rather than the diff (`PL-24MT`), and a moved key is still an edit.

    Both callers establish that the item records no `pr` before reaching here,
    which is what makes an insert the right operation. The one replacement
    `record` ever makes - a new number on a closure the base does not hold yet
    - goes through `replace_field`, which keeps the same byte-for-byte promise.
    """
    if not dry_run:
        insert_field(directory, item, "pr", number)


def build_parser() -> argparse.ArgumentParser:
    # The shared options are attached to the top-level parser *and* to every
    # subcommand, so `docket --items X check` and `docket check --items X` both
    # work. Argparse's default insists on the first, which is the one nobody
    # remembers under a deadline.
    # The shared options are accepted on either side of the subcommand, and
    # making that true takes more than attaching them twice. Argparse parses a
    # subcommand into its own namespace and copies the result back, so a
    # subparser's copy of `--items` lands on top of a value the user gave
    # before the subcommand - silently, leaving the tool to answer confidently
    # about the wrong store. The subcommand copies therefore write to their own
    # dests, and `main` merges them, so neither position can erase the other.
    def _shared(parser: argparse.ArgumentParser, suffix: str = "") -> None:
        parser.add_argument(
            "--items",
            type=Path,
            default=None,
            dest="items" + suffix,
            help="path to the item directory",
        )
        parser.add_argument(
            "--today",
            type=date.fromisoformat,
            default=None,
            dest="today" + suffix,
            help="reference date",
        )
        parser.add_argument(
            "--now",
            type=_instant,
            default=None,
            dest="now" + suffix,
            help="reference instant for a branch's age, ISO 8601 with its UTC offset",
        )
        parser.add_argument(
            "--no-git",
            action="store_true",
            default=False,
            dest="no_git" + suffix,
            help="ask git nothing: no branch detection, and none of the history reads "
            "behind a count",
        )
        parser.add_argument(
            "--no-fetch",
            action="store_true",
            default=False,
            dest="no_fetch" + suffix,
            help="read the refs as they are, and say so: the caller refreshed them, or "
            "cannot. A write command's fetch after its push still runs",
        )

    common = argparse.ArgumentParser(add_help=False)
    _shared(common, "_sub")

    parser = argparse.ArgumentParser(prog="docket", description=__doc__.partition("\n")[0])
    _shared(parser)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(
        name: str, help_text: str, *, allow_abbrev: bool = True, epilog: str | None = None
    ) -> argparse.ArgumentParser:
        return sub.add_parser(
            name, help=help_text, parents=[common], allow_abbrev=allow_abbrev, epilog=epilog
        )

    check_cmd = add("check", "validate the store")
    check_cmd.set_defaults(func=cmd_check)
    add("list", "one line per open item").set_defaults(func=cmd_list)
    digest_cmd = add("digest", "the session-start summary")
    digest_cmd.add_argument(
        "--profile",
        action="store_true",
        default=False,
        help="also report the git calls this digest made and the ref set it walked",
    )
    digest_cmd.set_defaults(func=cmd_digest)
    flight_cmd = add("flight", "branches carrying item work")
    flight_cmd.add_argument(
        "--no-remote",
        action="store_true",
        default=False,
        help="do not ask the forge which branches have a pull request open; "
        "for an offline checkout, and for a caller wanting a reading of the tree alone",
    )
    flight_cmd.set_defaults(func=cmd_flight)
    branch_cmd = add("branch", "where this branch stands against the default branch")
    branch_cmd.add_argument(
        "--brief",
        action="store_true",
        default=False,
        help="position and recovery command only, for a caller printing the rest itself",
    )
    branch_cmd.add_argument(
        "--if-stale",
        action="store_true",
        default=False,
        help="say nothing unless the branch is behind, for a caller that speaks unasked",
    )
    branch_cmd.set_defaults(func=cmd_branch)
    stranded_cmd = add("stranded", "work that exists only on a branch")
    stranded_cmd.set_defaults(func=cmd_stranded)

    trailer_help = (
        "an attribution line the commit must end with, such as Co-Authored-By; repeatable, "
        "and written into the record's own paragraph, since git reads a trailer from the last "
        "paragraph alone"
    )
    claim_cmd = add("claim", "record that this branch holds an item, in an empty commit")
    claim_cmd.add_argument("ids", nargs="+", metavar="ID", help="the items to claim")
    claim_cmd.add_argument(
        "--over",
        default=None,
        metavar="BRANCH",
        help="take the items over from the branch holding them; only on the owner's word, or "
        "with get_session showing that session ARCHIVED or failed",
    )
    claim_cmd.add_argument(
        "--reason", default=None, help="with --over, why: written into the commit's body"
    )
    claim_cmd.add_argument(
        "--trailer", action="append", default=[], metavar="'KEY: VALUE'", help=trailer_help
    )
    claim_cmd.add_argument(
        "--push",
        action="store_true",
        default=False,
        help="push the claim even where the remote already has the branch, which is left "
        "unpushed otherwise; only once auto-merge is disarmed on its pull request",
    )
    claim_cmd.set_defaults(func=cmd_claim)
    yield_cmd = add("yield", "end this branch's claim on an item without closing it")
    yield_cmd.add_argument("ids", nargs="+", metavar="ID", help="the items to yield")
    yield_cmd.add_argument(
        "--trailer", action="append", default=[], metavar="'KEY: VALUE'", help=trailer_help
    )
    yield_cmd.set_defaults(func=cmd_yield)
    arm_cmd = add("arm", "whether this branch's pull request may be armed for auto-merge")
    arm_cmd.add_argument(
        "--owner-ask",
        action="store_true",
        help="print only the ask the owner may be sent about this pull request and exit 0; "
        "exit 3 where it waits on the owner's read with no Owner-ask recorded, 2 where it "
        "cannot answer, and 1 otherwise",
    )
    arm_cmd.add_argument(
        "--merge-hold",
        metavar="BRANCH",
        default="",
        help="answer for BRANCH's copy on the remote, whichever branch is checked out: exit 0 "
        "where nothing read from its commits holds its merge, 1 where something does, and 2 "
        "where that could not be read; it neither fetches nor asks the forge",
    )
    arm_cmd.set_defaults(func=cmd_arm)
    ci_scope_cmd = add(
        "ci-scope", "whether this branch changed item files alone, or apparatus files alone, for CI"
    )
    ci_scope_cmd.add_argument(
        "--base",
        required=True,
        metavar="REF",
        help="the ref the branch is compared with, such as `origin/main`",
    )
    ci_scope_cmd.add_argument(
        "--github-output",
        type=Path,
        default=None,
        metavar="PATH",
        help="also append `scope=items`, `scope=apparatus` or `scope=full` to this file, the "
        "step-output file "
        "GitHub Actions names in GITHUB_OUTPUT",
    )
    ci_scope_cmd.set_defaults(func=cmd_ci_scope)

    record = add(
        "record", "write a pull request number onto the closures a branch, or a merge, introduced"
    )
    record.add_argument(
        "number",
        type=int,
        help="this branch's own open pull request, whose number is written onto every "
        "closure the branch introduces; with --merge, the pull request that merge was",
    )
    record.add_argument(
        "--merge",
        default=None,
        help="the merge commit on the default base that closed the items, for a closure "
        "that reached the base without its number",
    )
    record.add_argument(
        "--dry-run", action="store_true", help="say what would be written, and write nothing"
    )
    record.set_defaults(func=cmd_record)
    add("triage", "what is untriaged, and the rules the answers must satisfy").set_defaults(
        func=cmd_triage
    )

    new = add("new", "capture one or more ideas")
    new.add_argument("title", nargs="+")
    # One comma-separated value, repeatable - never variadic. `nargs="*"` made
    # `--touches path "Some title"` consume the title and then report the title as
    # missing, which named the one thing that had been supplied. Comma-separated
    # is also how `touches` is spelled in the item file (`PL-YNCW`).
    new.add_argument(
        "--touches",
        action="append",
        metavar="A.PY,B.PY",
        help="comma-separated paths the work is expected to reach; may be repeated",
    )
    new.add_argument("--feature", default=None, help="group this with related work")
    new.add_argument(
        "--no-remote",
        action="store_true",
        default=False,
        help="do not ask the forge which pull request is open on this branch, so no "
        "filed-pr: is written; for an offline checkout",
    )
    new.add_argument(
        "--resource",
        choices=RESOURCES,
        default=None,
        help="the shared thing whoever claims this item also holds; refused, with nothing "
        "written, while another claim holds it",
    )
    new.set_defaults(func=cmd_new)

    # Beside `new`, because it is the only undo `new` has. No abbreviations, for
    # the reason `set` refuses them: every argument here is an id, and a
    # mistyped one writes a correction onto the wrong item.
    withdraw = add(
        "withdraw",
        "disown a recorded filing whose match was wrong",
        allow_abbrev=False,
        epilog="The entry stays in the file, marked withdrawn, and stops counting. "
        "`--because` names the item whose brief says why the match was wrong; a withdrawal "
        "is auditable only through that brief.",
    )
    withdraw.add_argument("item", help="the item carrying the entry")
    withdraw.add_argument("capture", help="the id of the filing to disown")
    withdraw.add_argument(
        "--because",
        required=True,
        metavar="PL-XXXX",
        help="the item whose brief says why this match was wrong",
    )
    withdraw.set_defaults(func=cmd_withdraw)

    # No abbreviations here, where argparse's default would turn `--pr 123` into
    # `--priority 123`: a field name on this command is exact, or it is unknown.
    setter = add(
        "set",
        "write triage's answers onto one item, in canonical field order",
        allow_abbrev=False,
        epilog="An empty value (--feature '') removes the field. `id`, `title` and `added` "
        "are the capture's, `pr` is written by `docket record` and `milestone` by "
        "`docket release`; none is set here.",
    )
    setter.add_argument("item")
    setter.add_argument("--priority", choices=PRIORITIES)
    setter.add_argument(
        "--owner-priority",
        metavar="P1, YYYY-MM-DD[, ratified]",
        help="record that the project owner set this priority, and when",
    )
    setter.add_argument("--effort", choices=EFFORTS)
    setter.add_argument("--status", choices=STATUSES)
    for flag, metavar in (
        ("--classes", "A,B"),
        ("--touches", "A.PY,B.PY"),
        ("--blocked-by", "PL-XXXX,vX.Y.Z,YYYY-MM-DD"),
        ("--root-cause-of", "PL-XXXX,PL-YYYY,PL-ZZZZ"),
        ("--reenters", "PL-XXXX"),
        ("--no-successor", "PL-XXXX"),
        ("--tests", "FILE.PY::TEST"),
    ):
        setter.add_argument(
            flag, action="append", metavar=metavar, help="comma-separated; may be repeated"
        )
    setter.add_argument("--feature")
    setter.add_argument("--resource", metavar="|".join(RESOURCES))
    setter.add_argument("--closed", type=_closing_date, metavar="YYYY-MM-DD")
    setter.add_argument("--reason")
    setter.add_argument("--payoff", metavar="LINE")
    setter.add_argument("--deferred-from", metavar="vX.Y.Z - WHY")
    setter.add_argument("--verify", metavar="grep -qF 'WORDS' FILE")
    setter.add_argument("--not-delegable", metavar="WHY")
    setter.add_argument("--generator", metavar="live|spent - WHY")
    setter.add_argument("--misread", metavar="FACT")
    setter.add_argument("--impairs-generators", metavar="WHY")
    setter.add_argument(
        "--sweep", metavar="WHAT", help="record that this item's work is a deliberate sweep"
    )
    setter.add_argument(
        "--filed-pr",
        metavar="N",
        help="the pull request that added this item, where `new` could not ask the forge",
    )
    setter.add_argument(
        "--overwrite", action="store_true", help="replace a value the item already records"
    )
    setter.set_defaults(func=cmd_set)

    nxt = add("next", "what to work on now, and why")
    nxt.add_argument(
        "lane",
        nargs="?",
        default=None,
        choices=("all", *SELECTABLE_LANES),
        help=f"one half of the project, or all of it; without one, the `focus` {CONFIG_NAME} "
        "declares, and the whole queue where it declares none",
    )
    nxt.add_argument(
        "--effort", choices=EFFORTS, default=None, help="only work that fits the time available"
    )
    nxt.add_argument("--limit", type=_at_least_one, default=NEXT_LIMIT)
    nxt.add_argument(
        "--oldest",
        action="store_true",
        default=False,
        help="owed work longest-waiting first, P0 on top, so what newer work keeps "
        "outranking surfaces",
    )
    nxt.set_defaults(func=cmd_next)

    gate_cmd = add("gate", "every open debt item in the store, a freeze's starting list")
    gate_cmd.add_argument(
        "--feature",
        default=None,
        help="split by this feature; Required scope, read by wave, is what a milestone clears",
    )
    gate_cmd.set_defaults(func=cmd_gate)

    feature = add("feature", "progress by feature")
    feature.add_argument("name", nargs="?")
    feature.add_argument(
        "--similar",
        action="store_true",
        help="list features that read alike, open items with no feature, and lone features",
    )
    feature.set_defaults(func=cmd_feature)

    generators = add("generators", "how much of each generator's cluster is still open")
    generators.add_argument(
        "head", nargs="?", help="one cluster's members; a member's id resolves to its head"
    )
    generators.add_argument(
        "--misread",
        action="store_true",
        help="print what each head's members misread, sorted by the fact, and the heads whose "
        "clusters overlap - the list triage and grooming compare a capture against",
    )
    generators.set_defaults(func=cmd_generators)

    show = add(
        "show",
        "print one item, and for a closed item the sessions that worked it: model, effort and cost",
        epilog=(
            f"A closed item ends with a section headed '{sessions.SECTION_HEADING}': one line per "
            "session joined through the item's pull request, giving the session id, the "
            f"model that last served it, its effort level and its cost in USD, from "
            f"{sessions.LEDGER_NAME}. This is where to find which model and effort worked "
            "an item."
        ),
    )
    show.add_argument("item")
    show.set_defaults(func=cmd_show)

    concurrent = add("concurrent", "what can be worked at once")
    concurrent.add_argument("item", nargs="?", help="check against this item")
    concurrent.add_argument("--limit", type=_at_least_one, default=None)
    concurrent.add_argument(
        "--in-scope",
        action="store_true",
        help=(
            "draw the batch only from the current step's scope: the gate's entries "
            "while a gate is being cleared"
        ),
    )
    concurrent.set_defaults(func=cmd_concurrent)

    release = add("release", "cut a release from everything finished and unshipped")
    release.add_argument("version", nargs="?", help="override the inferred version")
    release.add_argument("--dry-run", action="store_true")
    release.set_defaults(func=cmd_release)

    delegable = add("delegable", "what a cheaper model may work, and what proves it")
    delegable.add_argument(
        "--ids", action="store_true", help="print only the ids, one per line, best-first"
    )
    delegable.set_defaults(func=cmd_delegable)

    verify_cmd = add("verify", "prove an item's work stayed inside its commission")
    verify_cmd.add_argument(
        "item",
        nargs="*",
        help="one or more item ids, verified as a batch; with none, every item this branch "
        "closes, as `--self` does",
    )
    verify_cmd.add_argument(
        "--base",
        default=None,
        help="the ref the work branched from (default: origin/main where it resolves)",
    )
    verify_cmd.add_argument(
        "--self",
        dest="self_audit",
        action="store_true",
        help=(
            "this session is auditing its own branch, not reviewing a delegated one: "
            "report the four commission checks instead of refusing on them"
        ),
    )
    verify_cmd.set_defaults(func=cmd_verify)

    add("status", "the project at feature altitude").set_defaults(func=cmd_status)
    add("wave", "which beat of the planning cadence is due").set_defaults(func=cmd_wave)
    add(
        "picks", "what's left: the gate's open work by feature, and the build that can start"
    ).set_defaults(func=cmd_picks)
    trend_cmd = add("trend", "how the workflow-to-product balance has moved over time")
    trend_cmd.add_argument(
        "--by",
        choices=(BY_WEEK, BY_DAY),
        default=BY_WEEK,
        help="period length (default: %(default)s)",
    )
    trend_cmd.set_defaults(func=cmd_trend)
    inflow_cmd = add("inflow", "what the apparatus has been handed, filing by period")
    inflow_cmd.add_argument(
        "--by",
        choices=(BY_WEEK, BY_DAY),
        default=BY_WEEK,
        help="period length (default: %(default)s)",
    )
    inflow_cmd.add_argument(
        "--lane",
        choices=(LANE_WORKFLOW, LANE_PRODUCT),
        default=LANE_WORKFLOW,
        help="which half of the generator check's population to count (default: %(default)s)",
    )
    inflow_cmd.set_defaults(func=cmd_inflow)
    return parser


def merge_shared(args: argparse.Namespace) -> argparse.Namespace:
    """Fold the subcommand's copy of a shared option onto the top-level one.

    Whichever position supplied a value wins; supplying it in both is not an
    error, since they cannot disagree without the user having written the flag
    twice on purpose.
    """
    for name in ("items", "today", "now", "no_git", "no_fetch"):
        sub = getattr(args, name + "_sub", None)
        if sub:
            setattr(args, name, sub)
        delattr(args, name + "_sub")
    if args.now is not None and args.today is None:
        # One reference, not two: a caller placing "now" has placed "today",
        # and every command reading the date alone should agree with the one
        # reading the instant.
        args.today = args.now.date()
    return args


#: What a command exits with when its reader stopped reading before it finished:
#: 128 + SIGPIPE, which a shell reports for `yes | head -1` and git exits with
#: for the same event, so `set -o pipefail` reads docket the way it reads them.
#: Not 1, which `check` and `verify` return to mean the answer was no, and never
#: 0: the command did not finish, so it cannot report that it passed.
READER_CLOSED = 141


def main(argv: Sequence[str] | None = None) -> int:
    args = merge_shared(build_parser().parse_args(argv))
    try:
        status = int(args.func(args))
        _say_settings(args)
        # Here rather than at interpreter exit, where a reader that closed
        # before the last buffered chunk would be reported as an ignored
        # exception and the exit status changed to 120.
        sys.stdout.flush()
        return status
    except BrokenPipeError:
        return _reader_closed()
    finally:
        # The one thing a `cat-file --batch` must not do is outlive the command
        # that opened it, and a command that raised opened one just the same.
        invocation: Invocation | None = getattr(args, _INVOCATION_ATTR, None)
        if invocation is not None and invocation.git is not None:
            invocation.git.close()


def _reader_closed() -> int:
    """End the command quietly: whoever was reading its output has stopped.

    `bin/docket next | head -3` is the cheap way to read a pick, and `head`
    closes the pipe after three lines, so the next write fails. That is the
    reader's choice rather than a fault, and a traceback there reads as the
    queue tool crashing at the moment a session decides whether to trust it
    (`PL-VJPJ`). The recipe is Python's own, from "Note on SIGPIPE" in the
    `signal` documentation: catch the error at the entry point, then point
    stdout at the null device so the interpreter's flush at exit cannot fail a
    second time on the bytes still buffered.

    Every `BrokenPipeError` that reaches `main` is stdout's. The only other
    pipes docket writes to are its own to git, and `GitRunner` answers a dead
    `cat-file --batch` with `git show` instead of raising, which
    `test_a_batch_that_dies_mid_command_is_replaced_rather_than_raising` pins.

    Not by restoring SIGPIPE's default disposition, which that same note warns
    against, and which would cost something specific here: a batch process
    that died mid-command would then kill docket outright, where today it is
    replaced and the command still answers.
    """
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, sys.stdout.fileno())
    os.close(devnull)
    return READER_CLOSED


if __name__ == "__main__":  # pragma: no cover - exercised via __main__.py
    raise SystemExit(main())
