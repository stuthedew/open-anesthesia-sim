"""Print the numbers of the monthly model review from its saved records (`PL-3H3M`).

Run `uv run python tools/model_review.py` once the records are refreshed, and
paste what it prints into the run's entry in `docs/model-review.md`. The skill
`.claude/skills/model-review/SKILL.md` says how to refresh the records and what
may be concluded from the numbers, which this script never does. `--as-of DATE`
counts only what was on record by the end of that day (UTC), so an earlier run
can be repeated. `--rows FILE` also writes one row per closed item, for a
screen of features this script does not name.

**The records it reads.** The item store, the default branch's log, the session
ledger, `docs/effort-trial-arms.tsv` and `docs/ci-runs.tsv` are files or git.
The branch of each pull request and the times it was open come from GitHub's
listing, because no file keeps them. Where a squash commit names no session,
the sessions are read from the pull request's own commits, which git fetches.
`docs/model-review.md` gives the dates of the trial's earlier looks, from the
headings of its runs.

**What each item is.** A closed item is one with `status: done` whose `pr:`
names a squash commit on the default branch. It is a design item when its
classes include `planning` or its brief records an owner decision, written
"(project owner, DATE". Every other item is an implementation item.

**What counts as a failure.** A fix did not hold when a later item's
`reenters:` names it, or when it has a `recurrences:` entry that was not
withdrawn. The failure is dated by the filing. A filing dated before the merge
is left out and counted. The window runs from the merge, not from the item's
`closed:` date, which can be a day or more earlier. The runs of 2026-10-25 and
2026-11-24 dated some of their items from `closed:`, so their counts differ
from this script's by a few items.

**The effort trial, which the owner ended on 2026-12-26 (`PL-8BP3`).** For a day
up to its end, the script prints what the trial's plan allowed: how many items
each arm has, the outcomes pooled across the arms, and whether any comparison
could cross its boundary yet. For a later day it prints the closing counts by
arm, for the items merged before the end. The items of the trial are left
out of the comparison of settings outside the trial, and `--rows` leaves their
effort level blank, for the same reason.

Every record that could not be read, and every item that could not be joined,
is counted in the output. It runs under `uv run python`, because the count of
blind review passes parses tests that use newer grammar than the bare
interpreter reads.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "subprojects" / "docket" / "src"))

from docket.config import load as load_config  # noqa: E402
from docket.model import Item, live_recurrences, pr_number  # noqa: E402
from docket.sessions import item_sessions, read_ledger, session_ids  # noqa: E402
from docket.store import cited_ids, read_items  # noqa: E402
from docket.trend import EFFORT_POINTS  # noqa: E402
from docket.vcs import (  # noqa: E402
    LONG_GIT_TIMEOUT,
    GitRunner,
    GitUnanswered,
    changed_path_args,
    default_base,
    github_token,
    is_shallow,
    item_additions,
    logged_fields,
    read_git,
    resolved,
    subject_pull_request,
    unresolved_base_cause,
)

import ci_runs  # noqa: E402
import dead_ends  # noqa: E402
import effort_trial  # noqa: E402
import trial_stats as stats  # noqa: E402
from blind_review_report import Declined, fetch_heads, network_git, pull_heads  # noqa: E402
from open_pull_requests import GITHUB_API, LOOKUP_TIMEOUT, PAGE, api_request, repo_slug  # noqa: E402

#: How long an implementation item is followed, and a design item, in days.
WINDOW = 30
DESIGN_WINDOW = 90
#: `reenters:` was first written on this day, so an item merged earlier is
#: under-counted and is left out of every comparison (`PL-J7YG`).
REENTRIES_START = date(2026, 10, 11)
#: The last merge day of the items whose failure rate the plan was made from:
#: those whose window had closed at the trial's first look.
PLANNED_FROM_UNTIL = date(2026, 10, 25)
#: When `PL-TN18` merged and the split of the trial became one session in two.
EVEN_SPLIT = datetime(2026, 10, 25, 0, 11, 51, tzinfo=UTC)
#: The last pull request merged before `bin/docket arm` asked for blind review.
BLIND_REVIEW_AFTER = 1767
#: The largest hazard ratio of `high` against `xhigh` the owner accepts (point 9).
MARGIN = 1.5
#: Steps that fail by design until a later hand step, so a run that failed
#: only these says nothing about the work.
HOLD_STEPS = frozenset(
    {
        "every closure records this pull request's number",
        "the pull request's body is recorded in the tree",
        "nothing `bin/docket arm` reads from the pull request's commits holds its merge",
    }
)
REGISTER = ROOT / "docs" / "model-review.md"
# regex: a decision's record in prose, whose date shows it is one rather than
# the words alone.
OWNER_DECISION_RE = re.compile(r"\(project owner,\s+\d{4}-\d{2}-\d{2}")
# regex: a heading of fixed wording that ends in, or goes on from, an ISO date.
RUN_HEADING_RE = re.compile(r"^### Run of (\d{4}-\d{2}-\d{2})", re.MULTILINE)
# regex: an ISO date inside a line of prose.
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class Merge:
    """One pull request's squash commit: when it merged, its message, and the lines it changed."""

    commit: str
    merged: datetime
    message: str
    #: Lines added and deleted, by path. A binary file counts as no lines.
    lines: Mapping[str, tuple[int, int]]


@dataclass(frozen=True)
class Opened:
    """One pull request as GitHub lists it: its branch, and when it was open."""

    branch: str
    opened: datetime
    closed: datetime


@dataclass(frozen=True)
class Session:
    """One session's ledger row and trial arm, as far as the review uses them."""

    identifier: str
    created: datetime
    thread: bool
    model: str
    level: str
    cost: float | None
    #: `high`, `xhigh`, `none` for neither arm, or "" where no row records one.
    arm: str = ""
    moved_to: str = ""

    @property
    def in_trial(self) -> bool:
        return self.arm in effort_trial.ARMS

    @property
    def ran_at(self) -> str:
        """The level it ran at: its cap, lowered to the level it was started at."""
        cap = self.moved_to or self.arm
        levels = effort_trial.LEVELS
        if self.level not in levels:
            return cap
        return min(cap, self.level, key=levels.index)

    @property
    def split(self) -> str:
        return "one in two" if self.created >= EVEN_SPLIT else "one in four"

    @property
    def origin(self) -> str:
        return "thread" if self.thread else "cloud"


@dataclass
class Work:
    """One closed item joined to its merge, its sessions and its outcomes."""

    item: Item
    pr: int
    merge: Merge
    design: bool
    lane: str
    sessions: tuple[str, ...]
    #: How many of them have no row in the ledger.
    unledgered: int = 0
    #: Each filing that says the fix did not hold: its day and its item.
    filings: list[tuple[date, str]] = field(default_factory=list)
    #: Red runs while its pull request was open, `None` where they are unknown.
    red_runs: int | None = None
    churn: float | None = None

    @property
    def day(self) -> date:
        return self.merge.merged.date()

    @property
    def window(self) -> int:
        return DESIGN_WINDOW if self.design else WINDOW

    @property
    def added(self) -> int:
        return sum(added for added, _ in self.merge.lines.values())

    def followed(
        self, as_of: date, but_for: Callable[[str], bool] = lambda by: False
    ) -> stats.Followed:
        """Its follow-up to the first failure, to `as_of` or to the end of its window.

        A filing by an item that `but_for` picks out does not count as a failure.
        """
        end = min((as_of - self.day).days, self.window)
        first = min(
            ((day - self.day).days for day, by in self.filings if not but_for(by)), default=None
        )
        if first is not None and first <= end:
            return stats.Followed(first, True)
        return stats.Followed(end, False)

    def closed_window(self, as_of: date) -> bool:
        return (as_of - self.day).days >= self.window

    def failed(self, as_of: date) -> bool:
        return self.followed(as_of).failed


@dataclass
class Records:
    """Everything the report counts, and every gap in it."""

    as_of: date
    works: list[Work]
    sessions: dict[str, Session]
    by_id: dict[str, Item]
    looks: list[date]
    #: The pull request whose merge added each item's file, by item id.
    filed_in: dict[str, int]
    reopened: dict[str, list[str]]
    gaps: list[str]

    def followed_after_merge(self, work: Work) -> stats.Followed:
        """Its follow-up, with no failure for a filing that its own pull request added."""
        return work.followed(self.as_of, lambda by: self.filed_in.get(by) == work.pr)


def read_merges(root: Path, base: str) -> dict[int, Merge]:
    """Every squash merge on `base`, by pull request number."""
    # The whole history with its line counts took 9.6 seconds on 2026-12-26, and
    # an ordinary git call is stopped at 10.
    listing = changed_path_args(
        "log", "--first-parent", "--numstat", "--format=%x1e%H%x01%cI%x01%B", base
    )
    try:
        log = read_git(listing, root, timeout=LONG_GIT_TIMEOUT)
    except GitUnanswered as error:
        raise Declined(f"the history of {base} could not be read: {error}") from error
    merges: dict[int, Merge] = {}
    for header, fields in logged_fields(log):
        commit, when, message = header.split("\x01", 2)
        named = subject_pull_request(message.split("\n", 1)[0])
        if named is None or not named.squash or named.number in merges:
            continue
        lines: dict[str, tuple[int, int]] = {}
        for entry in fields:
            added, deleted, path = entry.split("\t", 2)
            lines[path] = (0, 0) if added == "-" else (int(added), int(deleted))
        merges[named.number] = Merge(
            commit, datetime.fromisoformat(when).astimezone(UTC), message, lines
        )
    return merges


def message_runner(merges: Mapping[int, Merge], run: GitRunner) -> Callable[[list[str], Path], str]:
    """A git runner for `item_sessions` that finds a squash commit in `merges`.

    `docket.sessions` asks git for each item's squash commit in a log of its
    own, which over some thousands of items takes minutes. Every other question
    goes to `run`.
    """
    wanted = {f"--grep=(#{number})": merge for number, merge in merges.items()}

    def answer(args: list[str], root: Path) -> str:
        for arg in args:
            if args[0] == "log" and arg in wanted:
                return f"{wanted[arg].commit}\x01{wanted[arg].message}\0"
        return run(args, root)

    return answer


def sessions_on_branches(root: Path, merges: Mapping[int, Merge]) -> dict[int, tuple[str, ...]]:
    """The sessions each pull request's own commits name, for `merges` whose squash names none.

    GitHub writes the squash commit from the pull request's body, so a body
    that lost its session link leaves the squash commit with none. The
    branch's commits keep their `Claude-Session:` trailers, and GitHub keeps
    the branch's head after the branch is deleted.
    """
    git = network_git(root)
    heads = pull_heads(git)
    wanted = {number: heads[number] for number in merges if number in heads}
    try:
        gone = fetch_heads(root, git, wanted.values())
        return {
            number: session_ids(
                read_git(["log", "--format=%B", head, f"^{merges[number].commit}^"], root)
            )
            for number, head in wanted.items()
            if head not in gone
        }
    except GitUnanswered as error:
        raise Declined(f"the commits of a pull request could not be read: {error}") from error


def unledgered_sessions(root: Path) -> list[str]:
    """Every session a merged pull request names that has no row in the ledger, oldest first."""
    with GitRunner() as run:
        merges = read_merges(root, default_base(root, runner=run))
    ledger = read_ledger(root)
    if ledger.declined:
        raise Declined(ledger.declined)
    named = {number: session_ids(merge.message) for number, merge in merges.items()}
    lost = {number: merges[number] for number, found in named.items() if not found}
    named |= sessions_on_branches(root, lost)
    in_order = (one for number in sorted(named) for one in named[number])
    return [one for one in dict.fromkeys(in_order) if one not in ledger.rows]


def read_pull_requests(slug: str) -> dict[int, Opened]:
    """Every closed pull request GitHub lists for `slug`, by number."""
    token = github_token()
    found: dict[int, Opened] = {}
    page = 1
    while True:
        query = urllib.parse.urlencode({"state": "closed", "per_page": PAGE, "page": page})
        request = api_request(
            f"{GITHUB_API}/repos/{slug}/pulls?{query}", agent="model_review", token=token
        )
        try:
            with urllib.request.urlopen(request, timeout=LOOKUP_TIMEOUT * 3) as response:
                listed = json.loads(response.read())
            for pull in listed:
                found[pull["number"]] = Opened(
                    pull["head"]["ref"],
                    datetime.fromisoformat(pull["created_at"]),
                    datetime.fromisoformat(pull["closed_at"]),
                )
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise Declined(f"GitHub's pull request listing could not be read ({error})") from error
        if len(listed) < PAGE:
            return found
        page += 1


def read_sessions(as_of: date) -> dict[str, Session]:
    """Every ledger session created by `as_of`, with its arm from the arms record."""
    columns = ("session_id", "created_at", "origin", "last_served_model", "effort_level")
    arms = effort_trial.recorded(effort_trial.ARMS_PATH)
    found: dict[str, Session] = {}
    for row in effort_trial.read_table(effort_trial.LEDGER_PATH, (*columns, "cost_usd")):
        created = datetime.fromisoformat(row["created_at"])
        if created.date() > as_of:
            continue
        arm = arms.get(row["session_id"], {})
        try:
            cost = float(row["cost_usd"])
        except ValueError:
            cost = None
        found[row["session_id"]] = Session(
            row["session_id"],
            created,
            row["origin"] == effort_trial.THREAD_ORIGIN,
            row["last_served_model"],
            row["effort_level"],
            cost,
            arm.get("arm", ""),
            arm.get("moved_to", ""),
        )
    return found


def filings_of(items: Iterable[Item]) -> dict[str, dict[str, date]]:
    """For each item id, the filings that say its fix did not hold, each with its day."""
    found: dict[str, dict[str, date]] = defaultdict(dict)
    for item in items:
        if item.added is not None:
            for target in item.reenters:
                found[target][item.identifier] = item.added
        for entry in live_recurrences(item):
            if entry.when is not None:
                known = found[item.identifier].get(entry.identifier, entry.when)
                found[item.identifier][entry.identifier] = min(known, entry.when)
    return found


def count_red_runs(rows: Iterable[ci_runs.Row], pulls: Mapping[int, Opened]) -> dict[int, int]:
    """The red runs on each pull request's branch while it was open, for those with any run.

    A failed run counts unless every step it failed is one of `HOLD_STEPS`, or
    it failed no step of its own. A run whose steps GitHub no longer had is
    counted, because nothing says it was a hold.
    """
    by_branch: dict[str, list[ci_runs.Row]] = defaultdict(list)
    for row in rows:
        by_branch[row["head_branch"]].append(row)
    red: dict[int, int] = {}
    for number, pull in pulls.items():
        during = [
            row
            for row in by_branch.get(pull.branch, [])
            if pull.opened <= datetime.fromisoformat(row["created_at"]) <= pull.closed
        ]
        if during:
            red[number] = sum(is_red(row) for row in during)
    return red


def is_red(row: ci_runs.Row) -> bool:
    """Whether a run failed on something other than a step that fails by design."""
    if row["conclusion"] != "failure":
        return False
    if row["failed_steps"] in ("", ci_runs.STEPS_GONE):
        return True
    return not set(json.loads(row["failed_steps"])) <= HOLD_STEPS


def churn_of(work: Work, changes: Mapping[str, list[tuple[datetime, int]]], end: date) -> float:
    """The lines later commits changed in its files by `end`, per line its pull request added."""
    later = sum(
        lines
        for path in work.merge.lines
        for when, lines in changes.get(path, [])
        if when > work.merge.merged and when.date() <= end
    )
    return later / work.added


def reopenings(items: Iterable[Item], as_of: date) -> dict[str, list[str]]:
    """For each item id, the later items and dead ends that say its decision was reopened.

    This matches a paragraph that names the id and holds "reopen" or
    "refuted", so a reader has to confirm each one.
    """
    found: dict[str, list[str]] = defaultdict(list)
    sources = [(item.identifier, item.added, item.body) for item in items]
    for line in dead_ends.DEAD_ENDS.read_text(encoding="utf-8").split("\n"):
        dated = DATE_RE.search(line)
        if line.startswith("- ") and dated:
            sources.append(("docs/dead-ends.md", date.fromisoformat(dated[0]), line))
    for source, day, text in sources:
        if day is None or day > as_of:
            continue
        for paragraph in text.split("\n\n"):
            if "reopen" in paragraph or "refuted" in paragraph:
                for target in cited_ids(paragraph, source):
                    found[target].append(f"{source} ({day})")
    return {target: sorted(set(matches)) for target, matches in found.items()}


def gather(root: Path, as_of: date) -> Records:
    """Read every record and join it, or raise `Declined` where a whole record is missing."""
    gaps: list[str] = []
    with GitRunner() as run:
        shallow = is_shallow(root, runner=run)
        if shallow is not False:
            raise Declined("this clone is shallow or git cannot say, so merges would be missed")
        base = default_base(root, runner=run)
        if not resolved(base):
            raise Declined(unresolved_base_cause(base))
        merges = read_merges(root, base)
        config = load_config(root)
        items = read_items(root / config.items_dir)
        added = item_additions(root, base, config.items_dir, run)
        if added.declined:
            raise Declined(added.declined)
        filed_in: dict[str, int] = {
            identifier: named.number
            for commit in added.commits
            if (named := subject_pull_request(commit.subject)) is not None
            for identifier in commit.item_ids
        }
        # `filed-pr:` is that fact's own record, but only items that carry
        # `reenters:` were given one from before 2026-11-22 (`PL-C47M`), and
        # an item named only by a `recurrences:` entry may have none.
        filed_in |= {
            item.identifier: number for item in items if (number := pr_number(item.filed_pr))
        }
        ledger = read_ledger(root)
        if ledger.declined:
            raise Declined(ledger.declined)
        sessions = read_sessions(as_of)
        filings = filings_of(items)
        ask = message_runner(merges, run)
        works: list[Work] = []
        unmerged = undated = 0
        for item in items:
            if item.status != "done" or (number := pr_number(item.pr)) is None:
                continue
            merge = merges.get(number)
            if merge is None:
                unmerged += 1
                continue
            if merge.merged.date() > as_of:
                continue
            joined = item_sessions(item, root, ask, ledger=ledger).sessions
            work = Work(
                item,
                number,
                merge,
                "planning" in item.classes or bool(OWNER_DECISION_RE.search(item.body)),
                item.lane(config.workflow_paths),
                tuple(one.session_id for one in joined),
            )
            dated = sorted((day, by) for by, day in filings.get(item.identifier, {}).items())
            work.filings = [(day, by) for day, by in dated if work.day <= day <= as_of]
            undated += sum(day < work.day for day, _ in dated)
            works.append(work)
    lost = {work.pr: work.merge for work in works if not work.sessions}
    try:
        found = sessions_on_branches(root, lost)
    except Declined as error:
        gaps.append(f"no session was read from a branch's own commits: {error}")
        found = {}
    for work in works:
        work.sessions = work.sessions or found.get(work.pr, ())
        work.unledgered = sum(one not in sessions for one in work.sessions)
    if unmerged:
        gaps.append(f"{unmerged} closed items name a pull request with no squash commit")
    if undated:
        gaps.append(
            f"{undated} filings are dated before the merge of the fix they name, and are left out"
        )
    _score_changes(works, merges, as_of)
    _score_red_runs(root, works, gaps)
    looks = sorted(
        day
        for heading in RUN_HEADING_RE.findall(REGISTER.read_text(encoding="utf-8"))
        if effort_trial.THREADS_JOIN.date() <= (day := date.fromisoformat(heading)) < as_of
    )
    by_id = {item.identifier: item for item in items}
    return Records(as_of, works, sessions, by_id, looks, filed_in, reopenings(items, as_of), gaps)


def _score_changes(works: Iterable[Work], merges: Mapping[int, Merge], as_of: date) -> None:
    """Set each item's churn over its window, where its pull request added a line."""
    changes: dict[str, list[tuple[datetime, int]]] = defaultdict(list)
    for merge in merges.values():
        for path, (added, deleted) in merge.lines.items():
            changes[path].append((merge.merged, added + deleted))
    for work in works:
        if work.added:
            work.churn = churn_of(work, changes, min(work.day + timedelta(days=work.window), as_of))


def _score_red_runs(root: Path, works: Iterable[Work], gaps: list[str]) -> None:
    """Set each item's red runs, or record why they are unknown."""
    slug = repo_slug(root)
    try:
        if slug is None:
            raise Declined("the remote is not a GitHub repository")
        red = count_red_runs(ci_runs.read_rows(ci_runs.RUNS), read_pull_requests(slug))
    except (Declined, ci_runs.RefreshFailed) as error:
        gaps.append(f"no red run was counted: {error}")
        return
    missing = 0
    for work in works:
        work.red_runs = red.get(work.pr)
        missing += work.red_runs is None
    if missing:
        gaps.append(f"{missing} closed items have no recorded CI run on their branch")


@dataclass(frozen=True)
class Place:
    """Where an item stands in the trial: its arm and stratum, or why it is in neither arm."""

    arm: str = ""
    model: str = ""
    origin: str = ""
    split: str = ""
    left_out: str = ""


def place(work: Work, sessions: Mapping[str, Session]) -> Place:
    """The trial arm and stratum of an item merged since the trial began."""
    if not work.sessions:
        return Place(left_out="its pull request names no session")
    if work.unledgered:
        return Place(left_out="one of its sessions is not in the ledger")
    held = [sessions[identifier] for identifier in work.sessions]
    if len({one.thread for one in held}) > 1:
        return Place(left_out="worked by both a thread and a cloud session")
    if any(one.created < effort_trial.TRIAL_START for one in held):
        return Place(left_out="one of its sessions began before the trial")
    if held[0].thread and any(one.created < effort_trial.THREADS_JOIN for one in held):
        return Place(left_out="worked in a thread begun before threads joined")
    if any(not one.arm for one in held):
        return Place(left_out="no arm is recorded for one of its sessions")
    if not all(one.in_trial for one in held):
        return Place(left_out="one of its sessions drew no arm")
    if len({one.arm for one in held}) > 1:
        return Place(left_out="its sessions are in both arms")
    if len({one.model for one in held}) > 1:
        return Place(left_out="its sessions ran on two models")
    splits = " and ".join(sorted({one.split for one in held}))
    return Place(held[0].arm, held[0].model, held[0].origin, splits)


def percent(share: float) -> str:
    return f"{100 * share:.1f}%"


def table(header: Sequence[str], rows: Iterable[Sequence[object]]) -> list[str]:
    return [
        f"| {' | '.join(header)} |",
        f"| {' | '.join('---' for _ in header)} |",
        *(f"| {' | '.join(str(cell) for cell in row)} |" for row in rows),
    ]


def records_section(records: Records) -> list[str]:
    works = records.works
    joined = [work for work in works if work.sessions and not work.unledgered]
    closed = [work for work in works if work.closed_window(records.as_of)]
    lines = [
        "**What was read.**",
        "",
        f"- Closed items with a squash commit, merged by {records.as_of}: {len(works)}. "
        f"Joined to sessions that are all in the ledger: {len(joined)}.",
        f"- Sessions in the ledger, created by {records.as_of}: {len(records.sessions)}.",
        f"- Items whose window has closed: {sum(not work.design for work in closed)} "
        f"implementation items ({WINDOW} days) and {sum(work.design for work in closed)} design "
        f"items ({DESIGN_WINDOW} days).",
        f"- Verdicts still open: {sum(not w.design for w in works if w not in closed)} "
        f"implementation and {sum(w.design for w in works if w not in closed)} design items.",
    ]
    return lines + [f"- Gap: {gap}." for gap in records.gaps]


def outcomes_section(records: Records) -> list[str]:
    """Each outcome measure by lane and size, over the items that can be compared."""
    groups: dict[tuple[str, str], list[Work]] = defaultdict(list)
    for work in records.works:
        if not work.design and work.day >= REENTRIES_START and work.closed_window(records.as_of):
            groups[work.lane, work.item.effort].append(work)
    rows = []
    for (lane, size), group in sorted(groups.items()):
        failed = [work for work in group if work.failed(records.as_of)]
        lines = sum({work.pr: work.added for work in group}.values())
        read = [work for work in group if work.red_runs is not None]
        red = {work.pr: work.red_runs or 0 for work in read}
        churn = [work.churn for work in group if work.churn is not None]
        rows.append(
            (
                lane,
                size,
                len(group),
                f"{len(failed)} ({percent(len(failed) / len(group))})",
                f"{100 * len(failed) / lines:.3f}" if lines else "no lines",
                percent(sum(bool(w.red_runs) for w in read) / len(read)) if read else "unread",
                f"{100 * sum(red.values()) / lines:.3f}" if lines else "no lines",
                f"{median(churn):.2f}" if churn else "no lines",
            )
        )
    return [
        "**Outcomes of implementation items**, merged since "
        f"{REENTRIES_START} and followed for {WINDOW} days:",
        "",
        *table(
            (
                "Lane",
                "Size",
                "Items",
                "Did not hold",
                "Per 100 lines added",
                "With a red run",
                "Red runs per 100 lines added",
                "Median churn per line added",
            ),
            rows,
        ),
    ]


def trial_works(records: Records) -> tuple[dict[str, Place], list[Work]]:
    """Every item merged while the trial ran, and each one's place in it."""
    start, end = effort_trial.TRIAL_START, effort_trial.TRIAL_END
    since = [work for work in records.works if start <= work.merge.merged < end]
    return {work.item.identifier: place(work, records.sessions) for work in since}, since


def trial_section(records: Records) -> list[str]:
    """Who is in the trial, the pooled outcomes, and what a look at the arms could show.

    While the trial ran, a look said only whether a comparison could decide
    anything. Since it ended, the closing counts by arm take its place.
    """
    places, since = trial_works(records)
    drawn = [one for one in records.sessions.values() if one.in_trial]
    counts: dict[tuple[str, str, str, str], Counter[str]] = defaultdict(Counter)
    for one in drawn:
        counts[one.arm, one.model, one.origin, one.split]["sessions"] += 1
    counted: list[Work] = []
    for work in since:
        at = places[work.item.identifier]
        if at.left_out:
            continue
        safety = "safety" if work.item.safety_classes else ""
        kind = safety or ("design" if work.design else "implementation")
        counts[at.arm, at.model, at.origin, at.split][kind] += 1
        if kind == "implementation":
            counted.append(work)
    left = Counter(at.left_out for at in places.values() if at.left_out)
    lines = [
        f"**Who is in the effort trial.** {len(drawn)} sessions drew an arm. "
        f"{len(since)} closed items merged while it ran.",
        "",
        *table(
            (
                "Arm",
                "Model",
                "Origin",
                "Split",
                "Sessions",
                "Implementation items",
                "Design items",
                "Left out as safety or science",
            ),
            (
                (*key, row["sessions"], row["implementation"], row["design"], row["safety"])
                for key, row in sorted(counts.items())
            ),
        ),
        "",
        "Items in neither arm, by the first reason that applies:",
        "",
        *(f"- {reason}: {count}" for reason, count in left.most_common()),
        "",
        *_levels_run(drawn),
        "",
        *_pooled(records, counted),
        "",
        *(_closing if records.as_of > effort_trial.TRIAL_END.date() else _plan)(
            records, counted, places
        ),
    ]
    return lines


def _levels_run(drawn: Sequence[Session]) -> list[str]:
    ran = Counter((one.origin, one.arm, one.ran_at) for one in drawn)
    moved = [one.identifier for one in drawn if one.moved_to]
    lines = ["Sessions by the level they ran at, which is the lower of the cap and the start:", ""]
    lines += table(
        ("Origin", "Arm", "Ran at", "Sessions"), ((*k, n) for k, n in sorted(ran.items()))
    )
    lines += ["", f"Sessions moved to another level by hand: {', '.join(moved) or 'none'}."]
    return lines


def _pooled(records: Records, counted: Sequence[Work]) -> list[str]:
    """The trial's implementation items, pooled across the arms."""
    as_of = records.as_of
    curve = stats.survival([work.followed(as_of) for work in counted], WINDOW)
    after = stats.survival([records.followed_after_merge(work) for work in counted], WINDOW)
    if curve is None or after is None:
        return ["The trial has no implementation item yet."]
    closed = [work for work in counted if work.closed_window(as_of)]
    members = stats.clusters([work.sessions for work in counted])
    failing = [work for work in counted if work.failed(as_of)]
    read = [work for work in counted if work.red_runs is not None]
    sizes = Counter(members)
    return [
        "**The trial's outcomes, pooled across the arms.** "
        f"{len(counted)} implementation items, {len(closed)} with a closed {WINDOW}-day window. "
        f"{len(failing)} did not hold, {sum(w.failed(as_of) for w in closed)} of them among those "
        f"{len(closed)}. {sum(only_its_own(work, records) for work in failing)} of the "
        f"{len(failing)} count only through filings in the item's own pull request, which found "
        "the fault before the merge.",
        "",
        f"- Estimated share failed by day {WINDOW}: {percent(curve.failed_share)} (95% CI "
        f"{percent(curve.low)} to {percent(curve.high)}).",
        f"- The same, leaving out filings in the item's own pull request: "
        f"{percent(after.failed_share)} (95% CI {percent(after.low)} to {percent(after.high)}).",
        f"- Mean failure-free time over the first {WINDOW} days: {curve.mean_days:.1f} days.",
        f"- Items with a red CI run: {sum(bool(w.red_runs) for w in read)} of {len(read)} read.",
        f"- Clusters of items that share a session: {len(sizes)}, the largest of "
        f"{max(sizes.values())} items.",
        "",
        *_failures_listed(records, failing),
    ]


def only_its_own(work: Work, records: Records) -> bool:
    """Whether an item failed only by filings that its own pull request added."""
    return work.failed(records.as_of) and not records.followed_after_merge(work).failed


def _failures_listed(records: Records, failing: Sequence[Work]) -> list[str]:
    """Each fix that did not hold, with the size and the cost of what re-entered it."""
    rows = []
    for work in failing:
        by = [records.by_id[name] for _, name in work.filings if name in records.by_id]
        costs = [
            records.sessions[one].cost
            for one in {
                one
                for other in records.works
                if other.item in by
                for one in other.sessions
                if one in records.sessions
            }
        ]
        known = [cost for cost in costs if cost is not None]
        rows.append(
            (
                work.item.identifier,
                work.day,
                ", ".join(f"{name} ({day})" for day, name in work.filings),
                sum(EFFORT_POINTS.get(item.effort, 0) for item in by),
                f"${sum(known):.2f}" if known else "none joined",
            )
        )
    if not rows:
        return []
    return table(
        ("Fix", "Merged", "Re-entered by", "Their effort points", "Their sessions' whole cost"),
        rows,
    )


def planned_from(records: Records) -> tuple[list[Work], float | None]:
    """The implementation items the trial was planned from, and their sessions' design effect."""
    works = [
        work
        for work in records.works
        if not work.design and REENTRIES_START <= work.day <= PLANNED_FROM_UNTIL
    ]
    failed = [work.failed(records.as_of) for work in works]
    return works, stats.design_effect(failed, stats.clusters([work.sessions for work in works]))


def _plan(records: Records, counted: Sequence[Work], places: Mapping[str, Place]) -> list[str]:
    """The failures and items needed, and this look's boundary."""
    planned, measured = planned_from(records)
    failed = sum(work.failed(records.as_of) for work in planned)
    effect = max(1.0, measured or 1.0)
    rates = {"it was planned from": failed / len(planned) if planned else 0.0}
    curve = stats.survival([work.followed(records.as_of) for work in counted], WINDOW)
    if curve is not None:
        rates["in the trial"] = curve.failed_share
    needed = [
        (f"{MARGIN} is ruled out, if truly 1.0", stats.failures_needed(1.0, MARGIN)),
        (f"{MARGIN} is ruled out, if truly 1.3", stats.failures_needed(1.3, MARGIN)),
        *((f"{ratio} is detected", stats.failures_needed(ratio)) for ratio in (1.3, 1.5, 2.0, 3.0)),
    ]
    rows = [
        (
            f"A hazard ratio of {what}",
            _up(failures * effect),
            *(
                f"{_up(failures * effect / rate / 2):,}" if rate else "no rate"
                for rate in rates.values()
            ),
        )
        for what, failures in needed
    ]
    lines = [
        f"**The failures the trial needs.** Of the {len(planned)} implementation items merged "
        f"{REENTRIES_START} to {PLANNED_FROM_UNTIL}, which the trial was planned from, {failed} "
        f"did not hold ({percent(rates['it was planned from'])}), "
        f"{sum(only_its_own(work, records) for work in planned)} of them only by filings in "
        "their own pull request. The design effect of sharing a session was "
        + (f"{measured:.2f}" if measured is not None else "not measurable")
        + f", so {effect:.2f} is used.",
        "",
        *table(
            ("So that", "Failures", *(f"Items per arm at the rate {name}" for name in rates)), rows
        ),
        "",
    ]
    return lines + _look(records, counted, places, effect)


def _closing(records: Records, counted: Sequence[Work], places: Mapping[str, Place]) -> list[str]:
    """The ended trial's outcomes by arm, and the odds pooled within model, origin and split."""
    rows = []
    for arm in effort_trial.ARMS:
        works = [work for work in counted if places[work.item.identifier].arm == arm]
        curve = stats.survival([work.followed(records.as_of) for work in works], WINDOW)
        share = "no items"
        if curve is not None:
            share = f"{percent(curve.failed_share)} ({percent(curve.low)} to {percent(curve.high)})"
        rows.append(
            (
                arm,
                len(works),
                sum(work.closed_window(records.as_of) for work in works),
                sum(work.failed(records.as_of) for work in works),
                sum(only_its_own(work, records) for work in works),
                share,
            )
        )
    compared_rows: list[tuple[Hashable, bool, bool]] = []
    for work in counted:
        if work.closed_window(records.as_of):
            at = places[work.item.identifier]
            stratum = (at.model, at.origin, at.split)
            compared_rows.append((stratum, at.arm == "high", work.failed(records.as_of)))
    return [
        f"**The trial's closing counts.** The owner ended it on {effort_trial.TRIAL_END.date()} "
        "before it had the failures its plan needs, so these counts do not show that either "
        "level is better, or that the two are alike.",
        "",
        *table(
            (
                "Arm",
                "Implementation items",
                "With a closed window",
                "Did not hold",
                "Of those, found before the merge",
                f"Share failed by day {WINDOW} (95% CI)",
            ),
            rows,
        ),
        "",
        "Odds that a fix did not hold at `high` against `xhigh`, within model, origin and split: "
        f"{_odds_text(stats.pooled_odds(compared_rows))}. The interval does not allow for items "
        "that share a session.",
    ]


def _up(value: float) -> int:
    return -int(-value // 1)


def _look(
    records: Records, counted: Sequence[Work], places: Mapping[str, Place], effect: float
) -> list[str]:
    """This look's boundary, and whether any comparison of the arms could cross it."""
    full = stats.failures_needed(1.0, MARGIN) * effect
    gathered: list[tuple[date, int]] = []
    for day in (*records.looks, records.as_of):
        seen = sum(work.failed(day) for work in counted if work.day <= day)
        if seen > (gathered[-1][1] if gathered else 0):
            gathered.append((day, seen))
    month = records.as_of - timedelta(days=30)
    recent = sum(work.day > month for work in counted)
    lines = [
        f"**This look.** {recent} implementation items joined the trial in the 30 days to "
        f"{records.as_of}."
    ]
    if not gathered:
        return [*lines, "The trial has no failure yet, so no comparison between the arms was made."]
    bounds = stats.boundaries([seen / full for _, seen in gathered])
    lines += [
        "",
        *table(
            ("Look", "Failures", "Share of those needed", "Boundary for \\|z\\|"),
            (
                (day, seen, percent(seen / full), f"{bound:.2f}")
                for (day, seen), bound in zip(gathered, bounds, strict=True)
            ),
        ),
        "",
    ]
    failures, bound = gathered[-1][1], bounds[-1]
    curve = stats.survival([work.followed(records.as_of) for work in counted], WINDOW)
    if recent and curve is not None and curve.failed_share and failures < full:
        months = (full - failures) / (recent * curve.failed_share)
        lines += [
            f"If items keep joining at that rate and {percent(curve.failed_share)} of them fail, "
            f"the {_up(full)} failures the plan needs are about {months:.0f} months away.",
            "",
        ]
    high = sum(places[work.item.identifier].arm == "high" for work in counted) / len(counted)
    worse, within = stats.largest_statistics(failures, high, MARGIN)
    if max(worse, within) < bound:
        return [
            *lines,
            f"Not yet adequate. With {failures} failures the test that `high` fails more often "
            f"cannot exceed {worse:.2f}, and the test that `high` is within the margin cannot "
            f"exceed {within:.2f}. Neither can cross {bound:.2f}, so no comparison between the "
            "arms was made.",
        ]
    return [
        *lines,
        f"**A comparison is due.** With {failures} failures a test could reach "
        f"{max(worse, within):.2f} and cross {bound:.2f}. This script does not fit the plan's Cox "
        "model. Build that first, from points 2, 4, 7, 9, 11 and 12 of the plan.",
    ]


def outside_section(records: Records) -> list[str]:
    """Items outside the trial worked at one level, `high` against `xhigh` or `max`, by model."""
    places, _ = trial_works(records)
    groups: dict[str, list[tuple[Work, bool]]] = defaultdict(list)
    mixed = 0
    for work in records.works:
        at = places.get(work.item.identifier)
        if work.design or work.day < REENTRIES_START or (at is not None and at.arm):
            continue
        if not work.sessions or work.unledgered:
            continue
        held = [records.sessions[one] for one in work.sessions]
        if any(one.in_trial for one in held):
            continue
        levels = {"xhigh or max" if one.level in ("xhigh", "max") else one.level for one in held}
        models = {one.model for one in held}
        if len(levels) > 1 or len(models) > 1:
            mixed += 1
        elif (level := levels.pop()) in ("high", "xhigh or max"):
            groups[models.pop()].append((work, level == "high"))
    rows = []
    for model, group in sorted(groups.items()):
        for name, wanted in (("high", True), ("xhigh or max", False)):
            works = [work for work, high in group if high is wanted]
            closed = [work for work in works if work.closed_window(records.as_of)]
            read = [work for work in works if work.red_runs is not None]
            rows.append(
                (
                    model,
                    name,
                    len(closed),
                    sum(work.failed(records.as_of) for work in closed),
                    f"{sum(bool(work.red_runs) for work in read)} of {len(read)}",
                )
            )
    lines = [
        "**Outside the trial, by the level the session was started at.** Implementation items "
        f"merged since {REENTRIES_START}. {mixed} worked at two levels or on two models are left "
        "out. A difference here is an association, not proof of a cause.",
        "",
        *table(
            ("Model", "Level", "Items with a closed window", "Did not hold", "With a red run"), rows
        ),
        "",
        "Odds at `high` against `xhigh` or `max`, within week, origin, lane and size:",
        "",
    ]
    for model, group in sorted(groups.items()):
        for name in (DID_NOT_HOLD, RED):
            odds = stats.pooled_odds(compared(group, name, records, by_origin=True))
            lines.append(f"- {model}, {name}: {_odds_text(odds)}.")
    return lines


DID_NOT_HOLD = "did not hold"
RED = "had a red run"


def compared(
    works: Iterable[tuple[Work, bool]], outcome: str, records: Records, by_origin: bool
) -> list[tuple[Hashable, bool, bool]]:
    """The rows `stats.pooled_odds` compares: each unit's stratum, feature and outcome.

    A fix is scored as an item. A red run belongs to a pull request, and one
    pull request often closes several items, so each is counted once, with the
    feature when any of its items has it. The strata are the week it merged,
    and its origin, lane and size as well where `by_origin` is set.
    """
    if outcome == DID_NOT_HOLD:
        return [
            (_stratum(work, records, by_origin), has, work.failed(records.as_of))
            for work, has in works
            if work.closed_window(records.as_of)
        ]
    pulls: dict[int, tuple[Hashable, bool, bool]] = {}
    for work, has in works:
        if work.red_runs is None:
            continue
        stratum, before, red = pulls.get(
            work.pr, (_stratum(work, records, by_origin), False, bool(work.red_runs))
        )
        pulls[work.pr] = (stratum, before or has, red)
    return list(pulls.values())


def _stratum(work: Work, records: Records, by_origin: bool) -> Hashable:
    week = work.day.isocalendar()[:2]
    if not by_origin:
        return week
    origins = sorted(
        {records.sessions[one].origin for one in work.sessions if one in records.sessions}
    )
    return week, *origins, work.lane, work.item.effort


def _odds_text(odds: stats.Odds | None) -> str:
    if odds is None:
        return "cannot be worked out"
    return (
        f"odds ratio {odds.ratio:.2f} (95% CI {odds.low:.2f} to {odds.high:.2f}, p = {odds.p:.3f})"
    )


#: The fewest items that must have a feature, and that must lack it, for the
#: screen to compare them.
SCREEN_FLOOR = 20


def features_of(work: Work, records: Records, in_trial: bool) -> dict[str, bool]:
    """The recorded yes-or-no features of one item. Its effort level is left out in the trial."""
    item = work.item
    held = [records.sessions[one] for one in work.sessions if one in records.sessions]
    found = {f"class {name}": True for name in item.classes}
    found[f"lane {work.lane}"] = True
    found[f"priority {item.priority}" if item.priority else "no priority"] = True
    found["size M or L"] = item.effort in ("M", "L")
    found["worked in a thread"] = any(one.thread for one in held)
    found["worked by several sessions"] = len(work.sessions) > 1
    found["its pull request closed several items"] = False
    for one in held:
        found[f"model {one.model}"] = True
        if not in_trial and one.level:
            found[f"started at {one.level}"] = True
    return found


def screen_section(records: Records) -> list[str]:
    """Every recorded feature against each outcome, within the week an item merged."""
    places, _ = trial_works(records)
    works = [w for w in records.works if not w.design and w.day >= REENTRIES_START]
    shared = Counter(work.pr for work in records.works)
    lines_added = median([work.added for work in works]) if works else 0
    files = median([len(work.merge.lines) for work in works]) if works else 0
    brief = median([len(work.item.body) for work in works]) if works else 0
    in_trial = {name for name, at in places.items() if at.arm}
    outside = [work for work in works if work.item.identifier not in in_trial]
    features: dict[str, dict[str, bool]] = {}
    for work in works:
        found = features_of(work, records, work.item.identifier in in_trial)
        found["its pull request closed several items"] = shared[work.pr] > 1
        found["more lines added than the median"] = work.added > lines_added
        found["more files changed than the median"] = len(work.merge.lines) > files
        found["a longer brief than the median"] = len(work.item.body) > brief
        features[work.item.identifier] = found
    names = sorted({name for found in features.values() for name in found})
    results: list[tuple[str, str, int, int, stats.Odds]] = []
    unsettled = 0
    for name in names:
        # The level of an item in the trial is withheld, so it cannot count as lacking one.
        among = outside if name.startswith("started at ") else works
        having_it = [(w, features[w.item.identifier].get(name, False)) for w in among]
        for outcome in (DID_NOT_HOLD, RED):
            group = compared(having_it, outcome, records, by_origin=False)
            having = sum(has for _, has, _ in group)
            if min(having, len(group) - having) < SCREEN_FLOOR:
                continue
            odds = stats.pooled_odds(group)
            if odds is None:
                unsettled += 1
                continue
            results.append((name, outcome, having, len(group), odds))
    kept = stats.discoveries([odds.p for *_, odds in results])
    survivors = [result for result, keep in zip(results, kept, strict=True) if keep]
    return [
        "**Screen of the recorded features.** Implementation items merged since "
        f"{REENTRIES_START}, compared within the week they merged. A red run is counted once per "
        f"pull request. {len(results)} comparisons, "
        f"{unsettled} more with no odds ratio. {len(survivors)} survive Benjamini-Hochberg at "
        "q = 0.10. Each is a hypothesis to trial, not a conclusion.",
        "",
        *table(
            ("Feature", "Outcome", "With it", "Compared", "Odds ratio (95% CI)", "p"),
            (
                (
                    name,
                    outcome,
                    having,
                    total,
                    f"{odds.ratio:.2f} ({odds.low:.2f} to {odds.high:.2f})",
                    f"{odds.p:.2g}",
                )
                for name, outcome, having, total, odds in sorted(
                    survivors, key=lambda result: result[-1].p
                )
            ),
        ),
    ]


def design_section(records: Records) -> list[str]:
    """What happened after design items, and each text match a reader has to confirm."""
    works = [work for work in records.works if work.design]
    since = max(records.looks, default=date.min)
    listed = []
    for work in works:
        end = min(work.day + timedelta(days=DESIGN_WINDOW), records.as_of)
        start = max(work.day, since)
        matches = [
            match
            for match in records.reopened.get(work.item.identifier, [])
            if start < date.fromisoformat(match.rsplit("(", 1)[1].rstrip(")")) <= end
        ]
        if matches:
            listed.append(f"- {work.item.identifier}, merged {work.day}: {', '.join(matches)}")
    failing = sum(work.failed(records.as_of) for work in works)
    return [
        f"**Design items.** {len(works)} in all, {failing} re-entered or recurring within "
        f"{DESIGN_WINDOW} days so far. {len(listed)} are named, in an item or a dead end written "
        f"since the last run{f' on {since}' if records.looks else ''}, in a paragraph that holds "
        '"reopen" or "refuted". Confirm each one by reading it:',
        "",
        *(listed or ["None."]),
    ]


def blind_section(records: Records, owed: Callable[[Merge], int] | None) -> list[str]:
    """Re-entries of work merged since blind review began, less those filed on its own branch."""
    groups: dict[str, Counter[str]] = defaultdict(Counter)
    passes: dict[int, str] = {}
    for work in records.works:
        if work.pr <= BLIND_REVIEW_AFTER:
            continue
        if work.pr not in passes:
            passes[work.pr] = f"{owed(work.merge)} passes" if owed else "all"
        group = groups[passes[work.pr]]
        inside = [by for _, by in work.filings if records.filed_in.get(by) == work.pr]
        group["items"] += 1
        group["filings"] += len(work.filings)
        group["same"] += len(inside)
        group["reentered"] += len(work.filings) > len(inside)
    return [
        f"**Re-entries after blind review.** Items merged after #{BLIND_REVIEW_AFTER}. A filing "
        "that the item's own pull request added was found before the merge, so it is left out.",
        "",
        *table(
            (
                "Blind passes owed",
                "Items",
                "Filings that a fix did not hold",
                "Left out as filed in the same pull request",
                "Items re-entered by the rest",
            ),
            (
                (name, row["items"], row["filings"], row["same"], row["reentered"])
                for name, row in sorted(groups.items())
            ),
        ),
    ]


def write_rows(path: Path, records: Records) -> None:
    """One tab-separated row per closed item, with no arm and no level for a trial item."""
    places, _ = trial_works(records)
    header = (
        "id pr merged design lane effort priority classes lines_added files sessions thread models "
        "levels window_closed did_not_hold red_runs churn"
    ).split()
    lines = ["\t".join(header)]
    for work in records.works:
        at = places.get(work.item.identifier)
        held = [records.sessions[one] for one in work.sessions if one in records.sessions]
        trial = any(one.in_trial for one in held)
        cells = (
            work.item.identifier,
            work.pr,
            work.day,
            work.design,
            work.lane,
            work.item.effort,
            work.item.priority,
            ",".join(work.item.classes),
            work.added,
            len(work.merge.lines),
            len(work.sessions),
            any(one.thread for one in held),
            ",".join(sorted({one.model for one in held})),
            "" if trial or (at and at.arm) else ",".join(sorted({one.level for one in held})),
            work.closed_window(records.as_of),
            work.failed(records.as_of),
            "" if work.red_runs is None else work.red_runs,
            "" if work.churn is None else f"{work.churn:.3f}",
        )
        lines.append("\t".join(str(cell) for cell in cells))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=datetime.now(UTC).date(),
        help="count what was on record by the end of this day, UTC (default: today)",
    )
    parser.add_argument("--rows", type=Path, help="also write one row per closed item to this file")
    parser.add_argument(
        "--by-passes",
        action="store_true",
        help="split the re-entries by blind passes owed, which takes some minutes more",
    )
    parser.add_argument(
        "--missing-sessions",
        action="store_true",
        help="print only the sessions that merged pull requests name and the ledger lacks",
    )
    args = parser.parse_args(argv)
    try:
        if args.missing_sessions:
            print("\n".join(unledgered_sessions(ROOT)) or "The ledger has every session named.")
            return 0
        records = gather(ROOT, args.as_of)
    except (Declined, OSError, ValueError) as error:
        print(f"No review: {error}.", file=sys.stderr)
        return 1
    owed = None
    if args.by_passes:
        from blind_review import passes_between

        def owed(merge: Merge) -> int:
            return passes_between(ROOT, f"{merge.commit}^", merge.commit)

    sections = [
        records_section(records),
        outcomes_section(records),
        trial_section(records),
        outside_section(records),
        screen_section(records),
        design_section(records),
        blind_section(records, owed),
    ]
    print("\n\n".join("\n".join(section) for section in sections))
    if args.rows:
        write_rows(args.rows, records)
    return 0


if __name__ == "__main__":
    sys.exit(main())
