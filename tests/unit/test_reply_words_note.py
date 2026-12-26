"""Tests for `.claude/hooks/reply_words_note.py`, which names a message's bare ids and UTC times.

The owner reads replies out of order, so an item id with no words beside it
sends them to a file to find out what it is (`PL-K3T5`). The calls in the first
group run through `.claude/hooks/guard.sh`, the entry point every guard shares,
so what is checked there is the output Claude Code receives.
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
import reply_words_note

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "guard.sh"
POST = "mcp__hearthbot__post_message"
#: The hour the tests treat as now, in the winter, when US Central is UTC-6.
NOW = datetime(2026, 12, 26, 6, 0, tzinfo=UTC)


def _note(tool: str, text: str, root: Path = REPO) -> str:
    """What the session is told after it calls `tool` with `text`, or ""."""
    call = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"text": text},
        "tool_response": "sent",
    }
    done = subprocess.run(
        ["bash", str(HOOK), "post-message"],
        input=json.dumps(call),
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)},
    )
    if not done.stdout:
        return ""
    output = json.loads(done.stdout)["hookSpecificOutput"]
    assert set(output) == {"hookEventName", "additionalContext"}
    assert output["hookEventName"] == "PostToolUse"
    return str(output["additionalContext"])


def test_only_the_id_with_no_words_beside_it_is_reported() -> None:
    """The bare id is named with its title, and the message is neither refused nor changed."""
    said = _note(POST, "PL-K7QX (the colour check) merged.\n\nPL-R852 is next.")

    assert "- PL-R852: its title is: Replies give clock times in UTC" in said
    assert "PL-K7QX" not in said
    assert "edit_message" in said


def test_a_time_in_utc_is_given_back_in_us_central() -> None:
    said = _note("mcp__hearthbot__edit_message", "The tests end at 2026-12-26 04:33Z.")

    assert "- 2026-12-26 04:33Z is 2026-12-25 22:33 CST for the owner" in said


@pytest.mark.parametrize(
    ("tool", "text"),
    [
        (POST, "The colour check (PL-K7QX) merged at 10:33 PM CST."),
        # Another session reads this one, not the owner.
        ("mcp__hearthbot__message_coordinator", "PL-K7QX is next, at 04:33 UTC."),
        # A card cannot be edited once it is posted.
        ("mcp__hearthbot__request_decision", "PL-K7QX is next, at 04:33 UTC."),
    ],
)
def test_nothing_is_said_where_nothing_can_be_corrected(tool: str, text: str) -> None:
    assert _note(tool, text) == ""


def test_an_id_this_checkout_does_not_hold_is_still_reported(tmp_path: Path) -> None:
    said = _note(POST, "PL-K7QX is next.", tmp_path)

    assert "- PL-K7QX: this checkout holds no item with that id" in said


@pytest.mark.parametrize("payload", ["", "[]", json.dumps({"tool_name": POST, "tool_input": 1})])
def test_a_call_that_cannot_be_read_says_nothing(payload: str) -> None:
    assert reply_words_note.decide(payload) == ""


@pytest.mark.parametrize(
    "text",
    [
        "PL-K7QX (the colour check) merged.",
        "**PL-K7QX** (the colour check) merged.",
        "PL-K7QX: refuse a colour with no contrast requirement",
        "PL-K7QX \u2014 refuse a colour with no contrast requirement",
        "It filed PL-K7QX, the check on colours.",
        "Next is the colour check, PL-K7QX.",
        "The colour check merged (PL-K7QX).",
        "The colour check merged (PR 2772, PL-K7QX).",
        "The two colour checks (PL-K7QX, PL-R4TN) merged.",
        "PL-K7QX and PL-R4TN (the two colour checks) merged.",
        # A second mention in one paragraph has the first mention's words.
        "PL-K7QX (the colour check) merged. PL-K7QX changed one file.",
        "| Item | What it does |\n| --- | --- |\n| PL-K7QX | the colour check |",
        "Run `bin/docket show PL-K7QX`.",
        "```\nPL-K7QX\n```",
        "> PL-K7QX merged",
        "It is in docs/items/PL-K7QX-a-title.md on [this page](https://example.org/PL-K7QX).",
    ],
)
def test_words_beside_an_id_are_found(text: str) -> None:
    assert reply_words_note.bare_ids(text) == []


@pytest.mark.parametrize(
    ("text", "bare"),
    [
        ("PL-K7QX is next.", ["PL-K7QX"]),
        ("PL-K7QX's build merged as #1165.", ["PL-K7QX"]),
        ("`PL-K7QX` merged.", ["PL-K7QX"]),
        ("PL-K7QX (done) merged.", ["PL-K7QX"]),
        ("PL-K7QX, then the rest.", ["PL-K7QX"]),
        ("Next, PL-K7QX starts.", ["PL-K7QX"]),
        ("The colour check is blocked (it waits on PL-K7QX).", ["PL-K7QX"]),
        ("Both PL-K7QX and PL-R4TN merged.", ["PL-K7QX", "PL-R4TN"]),
        # Each list item and paragraph is met on its own.
        ("- PL-K7QX (the colour check)\n- PL-K7QX merged", ["PL-K7QX"]),
        ("PL-K7QX (the colour check) merged.\n\nPL-K7QX changed one file.", ["PL-K7QX"]),
    ],
)
def test_an_id_with_no_words_is_found(text: str, bare: list[str]) -> None:
    assert reply_words_note.bare_ids(text) == bare


@pytest.mark.parametrize(
    ("text", "times"),
    [
        ("2026-12-26 04:33Z", [("2026-12-26 04:33Z", "2026-12-25 22:33 CST")]),
        # Daylight saving time moves the offset from six hours to five.
        ("2026-07-01T04:33:10Z", [("2026-07-01T04:33:10Z", "2026-06-30 23:33 CDT")]),
        # With no date, the time is one of today's.
        ("ends at 23:19 UTC", [("23:19 UTC", "2026-12-26 17:19 CST")]),
        ("ends at 5:19 PM CST", []),
        ("the log says `04:33 UTC`", []),
        ("2026-13-45 04:33Z", []),
    ],
)
def test_utc_times_are_converted_for_their_own_date(
    text: str, times: list[tuple[str, str]]
) -> None:
    assert reply_words_note.utc_times(text, NOW) == times
