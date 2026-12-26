"""Tests for `tools/effort_trial.py`, which keeps each session's arm in the ended effort trial.

The model review prints the trial's closing counts from this record, so a
session must be in the arm its hook drew. The arm is a fixed function of the
hook's session id. The lines below are the hook's own words, copied from the
script as it was when the trial ended, because the hook no longer prints them.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "effort_trial.py"

sys.path.insert(0, str(TOOL.parent))

import effort_trial  # noqa: E402

# Two real transcript ids. Their SHA-256 digests, from `printf '%s' ID |
# sha256sum`, end in 0x4b (75, which is odd) and in 0xb0 (176, which is
# even), so they fall in the `high` and `xhigh` arms.
HIGH_ID = "0ab1bc6b-c99e-5501-9804-99cdd5de3c71"
XHIGH_ID = "c2bd5b4d-bd26-512d-9475-541af23fdd0e"

NEITHER_LINE = (
    "Effort trial: this session is in neither arm, because the session-start hook was given no "
    "session id to draw the arm from. The hook set no effort cap, so the session runs at the "
    "level it was started with, and the trial's review leaves it out."
)


def _arm_line(arm: str) -> str:
    return (
        f"Effort trial: this session is in the {arm} arm. The session-start hook capped its "
        f"effort at {arm}, so it runs at {arm} unless the app's effort picker is set lower."
    )


def _moved_line(drawn: str, level: str) -> str:
    return (
        f"Effort trial: this session drew the {drawn} arm and was then moved to {level} by hand, "
        f"because the owner moved it. Its effort is capped at {level} for the rest of the "
        f"session. The trial's review still counts it in the {drawn} arm and also reports it "
        "apart. Tell the owner this in your next reply."
    )


def test_the_arm_is_the_sha256_rule_on_the_session_id() -> None:
    assert effort_trial.arm_for(HIGH_ID) == "high"
    assert effort_trial.arm_for(XHIGH_ID) == "xhigh"


def test_a_run_with_no_command_succeeds() -> None:
    """An old line in the cloud environment's setup script may still run it that way."""
    result = subprocess.run(
        [sys.executable, str(TOOL)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0


def test_every_line_the_hook_printed_reads_back_as_its_arm() -> None:
    for arm in effort_trial.ARMS:
        assert effort_trial.read_lines(_arm_line(arm)) == effort_trial.ArmReading(arm, "", 0)
        moved = _moved_line(arm, "xhigh")
        assert effort_trial.read_lines(moved) == effort_trial.ArmReading(arm, "xhigh", 0)
    assert effort_trial.read_lines(NEITHER_LINE) == effort_trial.ArmReading("none", "", 0)
    assert effort_trial.read_lines("no line here") == effort_trial.ArmReading(None, "", 0)


def test_the_first_arm_counts_and_later_ones_that_differ_are_counted() -> None:
    """The model review's first-line rule, with the lines that differ reported."""
    text = "\n".join((_arm_line("high"), _arm_line("xhigh"), _moved_line("high", "max")))
    assert effort_trial.read_lines(text) == effort_trial.ArmReading("high", "max", 1)


def _ledger(tmp_path: Path, rows: list[tuple[str, str, str]]) -> Path:
    ledger = tmp_path / "session-ledger.tsv"
    body = "".join(f'{sid}\tTitle "quoted"\t{created}\t{origin}\n' for sid, created, origin in rows)
    ledger.write_text("session_id\ttitle\tcreated_at\torigin\n" + body)
    return ledger


def test_pending_lists_trial_sessions_with_no_recorded_arm(tmp_path: Path) -> None:
    """Sessions outside the trial, and threads from before threads joined, are never read."""
    ledger = _ledger(
        tmp_path,
        [
            ("session_late", "2026-11-25T10:00:00.5Z", "claude-in-hearth"),
            ("session_before_trial", "2026-10-01T00:00:00Z", "desktop_app"),
            ("session_cloud", "2026-11-01T00:00:00Z", "desktop_app"),
            ("session_old_thread", "2026-11-23T23:59:59Z", "claude-in-hearth"),
            ("session_done", "2026-11-02T00:00:00Z", "ios"),
            ("session_after_the_end", "2026-12-26T14:04:33Z", "claude-in-hearth"),
        ],
    )
    arms = tmp_path / "arms.tsv"
    done = effort_trial.record("session_done", [_arm_line("high")], arms, "2026-11-24")
    assert done == (0, "session_done: high")
    assert effort_trial.pending(ledger, arms) == ["session_cloud", "session_late"]


def test_record_writes_a_row_once_and_says_what_it_read(tmp_path: Path) -> None:
    arms = tmp_path / "arms.tsv"
    page = json.dumps([{"text": _moved_line("xhigh", "high")}])
    status, said = effort_trial.record("session_a", [page], arms, "2026-11-24")
    assert (status, said) == (0, "session_a: xhigh, moved to high")
    assert arms.read_text().splitlines() == [
        "session_id\tarm\tmoved_to\trecorded_on",
        "session_a\txhigh\thigh\t2026-11-24",
    ]
    again = effort_trial.record("session_a", [_arm_line("high")], arms, "2026-11-25")
    assert again[0] == 1
    assert "already has a row" in again[1]
    assert len(arms.read_text().splitlines()) == 2


def test_record_derives_a_threads_arm_from_the_one_hook_id_in_its_events(tmp_path: Path) -> None:
    """A thread's events hold no printed line, so its arm is the hash rule's (`PL-3H3M`)."""
    arms = tmp_path / "arms.tsv"
    page = json.dumps({"result": {"session_id": XHIGH_ID, "subtype": "success"}})
    escaped = json.dumps([{"type": "text", "text": page}])
    for name, text in (("session_a", page), ("session_b", escaped)):
        said = effort_trial.record(name, [text], arms, "2026-12-26", derive=True)
        assert said == (0, f"{name}: xhigh")
    # Two ids could be two arms, and none is no arm, so neither is guessed.
    for text in (page + json.dumps({"session_id": HIGH_ID}), "nothing"):
        status, said_no = effort_trial.record("session_c", [text], arms, "2026-12-26", derive=True)
        assert status == 1
        assert "hook session ids" in said_no
    # A printed line is still what counts where there is one.
    line = _arm_line("high") + page
    assert effort_trial.record("session_d", [line], arms, "2026-12-26", derive=True)[1] == (
        "session_d: high"
    )


def test_record_refuses_events_with_no_line_unless_told_none(tmp_path: Path) -> None:
    """A missing line may be a page the review did not save, so it is never guessed."""
    arms = tmp_path / "arms.tsv"
    status, said = effort_trial.record("session_b", ["nothing"], arms, "2026-11-24")
    assert status == 1
    assert "--none" in said
    assert not arms.exists()
    recorded = effort_trial.record("session_b", [], arms, "2026-11-24", none=True)
    assert recorded == (0, "session_b: none")
    assert effort_trial.record("cse_01abc", [], arms, "2026-11-24", none=True)[0] == 1


def test_a_ledger_missing_a_column_is_refused(tmp_path: Path) -> None:
    ledger = tmp_path / "session-ledger.tsv"
    ledger.write_text("session_id\tcreated_at\n")
    with pytest.raises(ValueError, match="origin"):
        effort_trial.pending(ledger, tmp_path / "arms.tsv")
