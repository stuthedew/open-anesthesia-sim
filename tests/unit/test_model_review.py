"""`tools/model_review.py` must join, date and count the review's records as the skill says.

The monthly review pastes this script's output into `docs/model-review.md`, and
the owner chooses models and effort levels from it (`PL-3H3M`). A wrong join or
a wrong date would change those numbers without anyone seeing it, so each rule
that decides whether an item counts is tested here. The first tests build the
records by hand. The last ones run the whole script over a small repository
whose bare `origin` keeps pull request heads as GitHub does.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import ci_runs
import dead_ends
import effort_trial
import model_review
from docket.model import parse_item
from model_review import Merge, Opened, Place, Records, Session, Work

AS_OF = date(2026, 12, 26)
JOINED = effort_trial.THREADS_JOIN + timedelta(days=1)
MERGED = JOINED + timedelta(hours=6)


def _item(identifier: str, body: str = "A brief.", **fields: str) -> model_review.Item:
    given = {"status": "done", "classes": "defect", "priority": "P2", "effort": "S"} | fields
    head = "".join(f"{name.replace('_', '-')}: {value}\n" for name, value in given.items())
    return parse_item(f"---\nid: {identifier}\ntitle: {identifier}\n{head}---\n\n{body}\n")


def _session(name: str, arm: str = "high", **changes: object) -> Session:
    given = {
        "identifier": name,
        "created": JOINED,
        "thread": True,
        "model": "claude-opus-5-5",
        "level": "xhigh",
        "cost": 2.5,
        "arm": arm,
    }
    return Session(**(given | changes))  # type: ignore[arg-type]


def _work(identifier: str = "PL-B1C2", pr: int = 2001, **changes: object) -> Work:
    given = {
        "item": _item(identifier),
        "pr": pr,
        "merge": Merge("c0ffee", MERGED, "", {"src/a.py": (10, 2)}),
        "design": False,
        "lane": "product",
        "sessions": ("session_a",),
        "red_runs": 0,
    }
    return Work(**(given | changes))


def _records(works: list[Work], sessions: list[Session], **changes: object) -> Records:
    given = {
        "as_of": AS_OF,
        "works": works,
        "sessions": {one.identifier: one for one in sessions},
        "by_id": {work.item.identifier: work.item for work in works},
        "looks": [],
        "filed_in": {},
        "reopened": {},
        "gaps": [],
    }
    return Records(**(given | changes))  # type: ignore[arg-type]


# Where an item stands in the trial.


def test_an_item_whose_sessions_agree_is_in_their_arm() -> None:
    sessions = {name: _session(name) for name in ("session_a", "session_b")}
    found = model_review.place(_work(sessions=("session_a", "session_b")), sessions)
    assert found == Place("high", "claude-opus-5-5", "thread", "one in two")


def test_a_moved_session_stays_in_the_arm_it_drew() -> None:
    moved = _session("session_a", "high", moved_to="xhigh")
    assert model_review.place(_work(), {"session_a": moved}).arm == "high"
    assert moved.ran_at == "xhigh"


@pytest.mark.parametrize(
    ("changes", "second", "reason"),
    [
        ({"sessions": ()}, {}, "its pull request names no session"),
        ({"unledgered": 1}, {}, "one of its sessions is not in the ledger"),
        ({}, {"thread": False}, "worked by both a thread and a cloud session"),
        (
            {},
            {"created": effort_trial.TRIAL_START - timedelta(seconds=1)},
            "one of its sessions began before the trial",
        ),
        (
            {},
            {"created": effort_trial.THREADS_JOIN - timedelta(seconds=1)},
            "worked in a thread begun before threads joined",
        ),
        ({}, {"arm": ""}, "no arm is recorded for one of its sessions"),
        ({}, {"arm": "none"}, "one of its sessions drew no arm"),
        ({}, {"arm": "xhigh"}, "its sessions are in both arms"),
        ({}, {"model": "claude-opus-5-6"}, "its sessions ran on two models"),
    ],
)
def test_an_item_is_left_out_with_the_reason(
    changes: dict[str, object], second: dict[str, object], reason: str
) -> None:
    sessions = {"session_a": _session("session_a"), "session_b": _session("session_b", **second)}
    work = _work(**({"sessions": ("session_a", "session_b")} | changes))
    assert model_review.place(work, sessions) == Place(left_out=reason)


def test_a_session_runs_at_the_lower_of_its_cap_and_its_start() -> None:
    assert _session("s", "xhigh", level="high").ran_at == "high"
    assert _session("s", "high", level="xhigh").ran_at == "high"
    assert _session("s", "high", level="").ran_at == "high"


def test_the_split_changed_when_the_rule_did() -> None:
    before = model_review.EVEN_SPLIT - timedelta(seconds=1)
    assert _session("s", created=before).split == "one in four"
    assert _session("s", created=model_review.EVEN_SPLIT).split == "one in two"


def test_the_ended_trial_reports_each_arm_and_leaves_out_later_items() -> None:
    """The closing counts are by arm, for the items merged before the owner ended the trial."""
    sessions = [_session("session_a", "high"), _session("session_b", "xhigh")]
    works = [
        _work("PL-B1C2", 2001),
        _work("PL-D3F4", 2002),
        _work("PL-G5H6", 2003, sessions=("session_b",)),
        _work("PL-J7K8", 2004, merge=Merge("c0ffee", effort_trial.TRIAL_END, "", {})),
    ]
    works[0].filings = [(MERGED.date() + timedelta(days=3), "PL-L9M1")]
    after = date(2027, 1, 26)
    said = "\n".join(model_review.trial_section(_records(works, sessions, as_of=after)))
    assert "3 closed items merged while it ran" in said
    assert "| high | 2 | 2 | 1 | 0 | 50.0% (" in said
    assert "| xhigh | 1 | 1 | 0 | 0 | 0.0% (" in said
    assert "Not yet adequate" not in said
    # On the day it ended the report is still the blinded one that was published.
    on_the_day = "\n".join(model_review.trial_section(_records(works, sessions)))
    assert "closing counts" not in on_the_day
    assert "so no comparison between the arms was made" in on_the_day


# What counts as a failure, and when.


def test_filings_are_read_from_both_items_and_dated_by_the_filing() -> None:
    items = [
        _item("PL-B1C2", recurrences="2026-12-03 PL-D3F4"),
        _item("PL-D3F4", reenters="PL-B1C2", added="2026-12-01"),
        _item("PL-G5H6", reenters="PL-B1C2", added="2026-12-05"),
    ]
    assert model_review.filings_of(items)["PL-B1C2"] == {
        "PL-D3F4": date(2026, 12, 1),
        "PL-G5H6": date(2026, 12, 5),
    }


@pytest.mark.parametrize(("days", "failed"), [(0, True), (30, True), (31, False)])
def test_a_filing_counts_only_inside_the_window(days: int, failed: bool) -> None:
    work = _work()
    work.filings = [(work.day + timedelta(days=days), "PL-D3F4")]
    assert work.failed(work.day + timedelta(days=60)) is failed


def test_a_design_item_is_followed_for_ninety_days() -> None:
    work = _work(design=True)
    assert not work.closed_window(work.day + timedelta(days=89))
    assert work.closed_window(work.day + timedelta(days=90))


def test_a_filing_in_the_same_pull_request_is_told_apart() -> None:
    work = _work()
    work.filings = [(work.day, "PL-D3F4")]
    records = _records([work], [], filed_in={"PL-D3F4": work.pr})
    assert model_review.only_its_own(work, records)
    work.filings.append((work.day + timedelta(days=2), "PL-G5H6"))
    assert not model_review.only_its_own(work, records)
    assert records.followed_after_merge(work).days == 2


# Red runs.


def _run(steps: str, conclusion: str = "failure", at: datetime = MERGED) -> ci_runs.Row:
    return {
        "head_branch": "a-branch",
        "conclusion": conclusion,
        "failed_steps": steps,
        "created_at": at.isoformat(),
    }


@pytest.mark.parametrize(
    ("row", "red"),
    [
        (_run('["Run the tests"]'), True),
        (_run(json.dumps(sorted(model_review.HOLD_STEPS))), False),
        (_run(json.dumps(["Run the tests", *model_review.HOLD_STEPS])), True),
        (_run("[]"), False),
        (_run(ci_runs.STEPS_GONE), True),
        (_run("", "success"), False),
        (_run('["Run the tests"]', "cancelled"), False),
    ],
)
def test_a_red_run_is_one_that_failed_on_the_work(row: ci_runs.Row, red: bool) -> None:
    assert model_review.is_red(row) is red


def test_red_runs_are_joined_by_the_branch_while_the_pull_request_was_open() -> None:
    hour = timedelta(hours=1)
    pulls = {
        2001: Opened("a-branch", MERGED - hour, MERGED + hour),
        2002: Opened("a-branch", MERGED + 2 * hour, MERGED + 3 * hour),
        2003: Opened("quiet", MERGED, MERGED + hour),
    }
    rows = [_run('["x"]'), _run('["x"]', at=MERGED + 2 * hour), _run('["x"]', at=MERGED + 9 * hour)]
    assert model_review.count_red_runs(rows, pulls) == {2001: 1, 2002: 1}


def test_a_red_run_is_compared_once_for_each_pull_request() -> None:
    works = [_work("PL-B1C2", red_runs=2), _work("PL-D3F4", red_runs=2), _work("PL-G5H6", 2002)]
    records = _records(works, [])
    pairs = [(works[0], False), (works[1], True), (works[2], False)]
    rows = model_review.compared(pairs, model_review.RED, records, by_origin=False)
    assert [row[1:] for row in rows] == [(True, True), (False, False)]
    assert (
        len(model_review.compared(pairs, model_review.DID_NOT_HOLD, records, by_origin=False)) == 3
    )


def test_churn_counts_later_changes_to_its_own_files() -> None:
    changes = {
        "src/a.py": [
            (MERGED, 12),
            (MERGED + timedelta(days=1), 5),
            (MERGED + timedelta(days=40), 99),
        ],
        "src/b.py": [(MERGED + timedelta(days=1), 7)],
    }
    end = MERGED.date() + timedelta(days=30)
    assert model_review.churn_of(_work(), changes, end) == pytest.approx(0.5)


# What the report says, and what it withholds.


def _trial_records() -> Records:
    """Four items in each arm, where only the `high` arm's items failed, each on a red run."""
    works, sessions = [], []
    names = ["PL-B1C2", "PL-B2C2", "PL-B3C2", "PL-B4C2", "PL-B5C2", "PL-B6C2", "PL-B7C2", "PL-B8C2"]
    for index, name in enumerate(names):
        arm = "high" if index < 4 else "xhigh"
        sessions.append(_session(f"session_{index}", arm))
        work = _work(name, 2001 + index, sessions=(f"session_{index}",))
        if arm == "high":
            work.filings = [(work.day + timedelta(days=3), "PL-D3F4")]
            work.red_runs = 3
        works.append(work)
    return _records(works, sessions)


def test_the_report_gives_the_trials_outcomes_pooled_and_never_by_arm() -> None:
    """Swapping which arm failed must change nothing that the script prints."""
    records = _trial_records()
    swapped = _trial_records()
    for one, other in zip(swapped.works, reversed(records.works), strict=True):
        one.filings, one.red_runs = other.filings, other.red_runs
    for section in (
        model_review.outcomes_section,
        model_review.trial_section,
        model_review.outside_section,
        model_review.screen_section,
    ):
        said, said_swapped = "\n".join(section(records)), "\n".join(section(swapped))
        names = sorted(work.item.identifier for work in records.works)
        for name in names:
            said, said_swapped = said.replace(name, "ID"), said_swapped.replace(name, "ID")
        assert said == said_swapped
    assert "8 implementation items" in "\n".join(model_review.trial_section(records))
    assert "4 did not hold" in "\n".join(model_review.trial_section(records))


def test_the_rows_leave_out_the_level_of_an_item_in_the_trial(tmp_path: Path) -> None:
    records = _trial_records()
    records.works.append(_work("PL-G5H6", 2050, sessions=("session_x",)))
    records.sessions["session_x"] = _session("session_x", "none")
    model_review.write_rows(tmp_path / "rows.tsv", records)
    rows = effort_trial.read_table(tmp_path / "rows.tsv", ("id", "levels"))
    assert {row["id"]: row["levels"] for row in rows}["PL-G5H6"] == "xhigh"
    assert [row["levels"] for row in rows if row["id"] != "PL-G5H6"] == [""] * 8


def test_a_safety_item_is_left_out_of_both_arms() -> None:
    records = _trial_records()
    records.works[0].item = _item("PL-B1C2", classes="defect, safety")
    assert "7 implementation items" in "\n".join(model_review.trial_section(records))


def test_a_look_that_cannot_decide_says_so() -> None:
    said = "\n".join(model_review.trial_section(_trial_records()))
    assert "Not yet adequate. With 4 failures" in said
    assert "no comparison between the arms was made" in said
    assert "A comparison is due" not in said


def test_a_look_that_could_decide_says_what_to_build(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(model_review.stats, "failures_needed", lambda *_: 5.0)
    said = "\n".join(model_review.trial_section(_trial_records()))
    assert "**A comparison is due.** With 4 failures" in said
    assert "Build that first" in said


def test_a_trial_with_no_failure_makes_no_comparison() -> None:
    records = _trial_records()
    for work in records.works:
        work.filings = []
    assert "The trial has no failure yet" in "\n".join(model_review.trial_section(records))


def test_a_trial_with_no_item_is_reported() -> None:
    assert "no implementation item yet" in "\n".join(model_review._pooled(_records([], []), []))


def test_a_design_items_reopening_is_listed_once_for_the_run_it_falls_in() -> None:
    work = _work(design=True)
    records = _records(
        [work],
        [],
        looks=[date(2026, 12, 1)],
        reopened={"PL-B1C2": ["PL-D3F4 (2026-11-30)", "PL-G5H6 (2026-12-02)"]},
    )
    said = "\n".join(model_review.design_section(records))
    assert "PL-G5H6 (2026-12-02)" in said
    assert "PL-D3F4" not in said


# The whole script, over a small repository.

THREAD_A, THREAD_B, THREAD_C = "session_01AAAA", "session_01BBBB", "session_01CCCC"


def _git(cwd: Path, *args: str, at: datetime | None = None) -> str:
    env = dict(os.environ)
    if at is not None:
        env |= {"GIT_COMMITTER_DATE": at.isoformat(), "GIT_AUTHOR_DATE": at.isoformat()}
    done = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env
    )
    return done.stdout.strip()


def _link(session: str) -> str:
    return f"Claude-Session: https://claude.ai/code/{session}"


class Repository:
    """A clone of a bare `origin`, whose pull requests are squash-merged at a chosen time."""

    def __init__(self, tmp_path: Path) -> None:
        remote, self.root = tmp_path / "origin.git", tmp_path / "work"
        _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
        _git(tmp_path, "clone", "-q", str(remote), str(self.root))
        for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
            _git(self.root, "config", key, value)
        _git(self.root, "checkout", "-qb", "main")
        self.write("docs/dead-ends.md", "- **Nothing** - refuted 2026-11-01: `PL-Z9Z9`\n")
        self.write("docs/model-review.md", "### Run of 2026-11-24 (first)\n")
        self.write("docs/ci-runs.tsv", "\t".join(ci_runs.COLUMNS) + "\n")
        self.merge(1, "seed", THREAD_A, at=JOINED - timedelta(days=60))

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def item(self, identifier: str, **fields: str) -> None:
        head = "".join(f"{name}: {value}\n" for name, value in fields.items())
        text = f"---\nid: {identifier}\ntitle: {identifier}\n{head}---\n\nA brief.\n"
        self.write(f"docs/items/{identifier}-an-item.md", text)

    def merge(self, number: int, subject: str, session: str, at: datetime, lost: str = "") -> None:
        """Commit the work tree as pull request `number`, whose branch commit may name `lost`."""
        _git(self.root, "add", "-A")
        tree = _git(self.root, "write-tree")
        parents = ["-p", "HEAD"] if number > 1 else []
        branch = [*parents, "-m", subject, *(["-m", _link(lost)] if lost else [])]
        head = _git(self.root, "commit-tree", tree, *branch, at=at)
        _git(self.root, "push", "-q", "origin", f"{head}:refs/pull/{number}/head")
        body = ["-m", _link(session)] if session else []
        _git(self.root, "commit", "-qm", f"{subject} (#{number})", *body, at=at)
        _git(self.root, "push", "-q", "origin", "main")


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repository:
    """Three pull requests merged in the trial, and two sessions in the ledger.

    #2001 closes PL-B1C2 and files PL-D3F4 against it. #2002 closes PL-G5H6,
    and only its branch's commit names a session. #2003 closes PL-J7K8, names a
    session that the ledger lacks, and files PL-L9M2 against PL-G5H6.
    """
    made = Repository(tmp_path)
    done = {"status": "done", "classes": "defect", "effort": "S", "priority": "P2"}
    todo = {"status": "ready", "classes": "defect", "effort": "M", "priority": "P2"}
    day = [(MERGED + timedelta(days=days)) for days in (0, 1, 5)]
    made.write("src/a.py", "a = 1\n")
    made.item("PL-B1C2", pr="2001", **done)
    made.item("PL-D3F4", reenters="PL-B1C2", added=str(day[0].date()), **todo)
    made.merge(2001, "PL-B1C2: one", THREAD_A, day[0])
    made.write("src/a.py", "a = 2\n")
    made.item("PL-G5H6", pr="2002", **done)
    made.merge(2002, "PL-G5H6: two", "", day[1], lost=THREAD_B)
    made.item("PL-J7K8", pr="2003", **done)
    made.item("PL-L9M2", reenters="PL-G5H6", added=str(day[2].date()), **todo)
    made.merge(2003, "PL-J7K8: three", THREAD_C, day[2])

    def row(session: str) -> str:
        known = {
            "session_id": session,
            "created_at": JOINED.isoformat(),
            "origin": effort_trial.THREAD_ORIGIN,
            "last_served_model": "claude-opus-5-5",
            "effort_level": "xhigh",
            "cost_usd": "1.50",
        }
        return "\t".join(known.get(name, "") for name in columns)

    columns = (
        (Path(model_review.ROOT) / "docs" / "session-ledger.tsv")
        .read_text(encoding="utf-8")
        .split("\n", 1)[0]
        .split("\t")
    )
    ledger = made.root / "docs" / "session-ledger.tsv"
    ledger.write_text("\n".join(["\t".join(columns), row(THREAD_A), row(THREAD_B)]) + "\n")
    arms = made.root / "docs" / "effort-trial-arms.tsv"
    monkeypatch.setattr(effort_trial, "LEDGER_PATH", ledger)
    monkeypatch.setattr(effort_trial, "ARMS_PATH", arms)
    for session, arm in ((THREAD_A, "high"), (THREAD_B, "xhigh")):
        line = f"Effort trial: this session is in the {arm} arm."
        assert effort_trial.record(session, [line], arms, "2026-12-26")[0] == 0
    monkeypatch.setattr(ci_runs, "RUNS", made.root / "docs" / "ci-runs.tsv")
    monkeypatch.setattr(model_review, "REGISTER", made.root / "docs" / "model-review.md")
    monkeypatch.setattr(dead_ends, "DEAD_ENDS", made.root / "docs" / "dead-ends.md")
    monkeypatch.setattr(model_review, "ROOT", made.root)
    monkeypatch.setattr(model_review, "repo_slug", lambda root: "owner/repository")
    monkeypatch.setattr(model_review, "read_pull_requests", lambda slug: {})
    return made


def test_the_records_are_joined(repository: Repository) -> None:
    records = model_review.gather(repository.root, AS_OF)
    works = {work.item.identifier: work for work in records.works}
    assert sorted(works) == ["PL-B1C2", "PL-G5H6", "PL-J7K8"]
    assert works["PL-B1C2"].sessions == (THREAD_A,)
    assert works["PL-G5H6"].sessions == (THREAD_B,)
    assert works["PL-J7K8"].unledgered == 1
    assert model_review.only_its_own(works["PL-B1C2"], records)
    assert works["PL-G5H6"].failed(AS_OF)
    assert not model_review.only_its_own(works["PL-G5H6"], records)
    assert records.looks == [date(2026, 11, 24)]
    assert records.gaps == ["3 closed items have no recorded CI run on their branch"]


def test_an_earlier_run_can_be_repeated(repository: Repository) -> None:
    """On the second day neither the third merge nor the filing it carries had happened."""
    records = model_review.gather(repository.root, MERGED.date() + timedelta(days=1))
    assert sorted(work.item.identifier for work in records.works) == ["PL-B1C2", "PL-G5H6"]
    assert not records.works[1].filings


def test_the_script_prints_every_section(
    repository: Repository, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    rows = tmp_path / "rows.tsv"
    assert model_review.main(["--as-of", str(AS_OF), "--rows", str(rows)]) == 0
    said = capsys.readouterr().out
    assert "2 did not hold" in said
    assert "1 of the 2 count only through filings in the item's own pull request" in said
    assert "- one of its sessions is not in the ledger: 1" in said
    assert "| all | 3 | 2 | 1 | 1 |" in said
    assert len(rows.read_text(encoding="utf-8").splitlines()) == 4


def test_the_sessions_the_ledger_lacks_are_listed(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    assert model_review.main(["--missing-sessions"]) == 0
    assert capsys.readouterr().out == f"{THREAD_C}\n"


def test_a_missing_ledger_stops_the_review(
    repository: Repository, capsys: pytest.CaptureFixture[str]
) -> None:
    (repository.root / "docs" / "session-ledger.tsv").unlink()
    assert model_review.main([]) == 1
    assert "No review:" in capsys.readouterr().err
