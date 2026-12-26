"""Keep the record of which effort level each session drew in the owner's effort trial.

The trial compared Claude working at `high` with Claude working at `xhigh`. It
ran from 2026-10-24 04:00 UTC until the project owner ended it on 2026-12-26
without a result, because the failures it counted were too rare (`PL-8BP3`).
Until then a session-start hook drew each new session's level, called its arm,
and capped the session at it. The hook no longer does that, so a session runs
at the level it was started with.

**The arm was a hash of the hook's `session_id`, not a random draw.** The
session was in the `xhigh` arm when the SHA-256 digest of its `session_id`,
read as a whole number, was even. That is about one session in two. It was one
in four until `PL-TN18` merged on 2026-10-24. `PL-HYRM`, `PL-8MZ9`, `PL-WBW3`
and `PL-C38D` hold how the draw and the cap worked.

**What is left is the record.** `docs/effort-trial-arms.tsv` holds one row for
each session of the trial, and the model review reads it to print the trial's
closing counts once every item has been followed for 30 days. `python3
tools/effort_trial.py pending` prints the trial's sessions that still have no
row. `python3 tools/effort_trial.py record SESSION FILE...` reads a session's
arm from its saved events and appends the row. Projects threads joined the
trial on 2026-11-24, so a thread created earlier is in neither arm.

The hook printed a line that began "Effort trial:" and named the arm. A cloud
session's events hold that line. A Projects thread's do not, so `record
--derive` works the arm out instead: it reads the hook's session id from the
thread's saved `result` events and applies `arm_for`, the rule the hook
applied. The run of 2026-11-24 read 120 printed lines, and every one agreed
with that rule. The row then says which arm the thread drew. It does not say
that the hook ran there or that the thread kept to the level (`PL-3H3M`).
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / ".claude" / "hooks"))

from hook_input import write_atomically

TRIAL_START = datetime(2026, 10, 24, 4, 0, tzinfo=UTC)
#: The day Projects threads joined the trial (`PL-C38D`). A thread created
#: earlier is in neither arm, whatever its digest says, and is never read.
THREADS_JOIN = datetime(2026, 11, 24, 0, 0, tzinfo=UTC)
#: When the project owner ended the trial (`PL-8BP3`). A session created later,
#: or an item merged later, is not in it.
TRIAL_END = datetime(2026, 12, 26, 14, 4, 33, tzinfo=UTC)
ARMS = ("high", "xhigh")
#: The effort levels Claude Code accepts, lowest first.
LEVELS = ("low", "medium", "high", "xhigh", "max")
ROOT = Path(__file__).resolve().parent.parent
#: The session ledger, which names every session the review counts.
LEDGER_PATH = ROOT / "docs" / "session-ledger.tsv"
#: The record of each session's arm, written once by the model review.
ARMS_PATH = ROOT / "docs" / "effort-trial-arms.tsv"
ARMS_COLUMNS = ("session_id", "arm", "moved_to", "recorded_on")
#: The ledger's `origin` for a Projects thread.
THREAD_ORIGIN = "claude-in-hearth"


def arm_for(session_id: str) -> str:
    """Return `xhigh` when SHA-256 of `session_id` is even, and `high` otherwise."""
    digest = hashlib.sha256(session_id.encode("utf-8")).digest()
    return ARMS[1] if int.from_bytes(digest, "big") % 2 == 0 else ARMS[0]


#: How every line the session-start hook printed about a session's arm began.
LINE_START = "Effort trial: this session "


# regex: the fixed opening of the three lines the hook printed, for a session in
# an arm, in neither, or moved to another level by hand. The arm and level
# alternatives come from `ARMS` and `LEVELS`, so a line naming anything else is
# not read as an arm.
LINE_RE = re.compile(
    re.escape(LINE_START)
    + "(?:is in the (?P<arm>{arms}) arm\\.|drew the (?P<drawn>{arms}) arm and was then moved "
    "to (?P<level>{levels}) |(?P<neither>is in neither arm))".format(
        arms="|".join(ARMS), levels="|".join(LEVELS)
    )
)


@dataclass(frozen=True)
class ArmReading:
    """What a session's saved events say about its arm.

    `arm` is the arm the first arm-naming line gives, `"none"` where the only
    lines say the session is in neither arm, and `None` where there is no line
    at all. `moved_to` is the level the last move line names, or "". `differs`
    counts the later arm-naming lines that name another arm, which the review
    reports (`.claude/skills/model-review/SKILL.md`, effort monitoring step 6).
    """

    arm: str | None
    moved_to: str
    differs: int


def read_lines(text: str) -> ArmReading:
    """Read the arm from the "Effort trial:" lines in `text`, in the order they appear."""
    arms: list[str] = []
    moved_to = ""
    neither = False
    for match in LINE_RE.finditer(text):
        if match["neither"]:
            neither = True
        elif match["arm"]:
            arms.append(match["arm"])
        else:
            arms.append(match["drawn"])
            moved_to = match["level"]
    if arms:
        return ArmReading(arms[0], moved_to, sum(arm != arms[0] for arm in arms))
    return ArmReading("none" if neither else None, moved_to, 0)


# regex: one JSON key and its UUID value, found anywhere in a saved page of
# events. The page can be JSON inside a JSON string, whose quotes are escaped,
# so no single parse reads every page.
HOOK_ID_RE = re.compile(r'\\*"session_id\\*":\s*\\*"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})')


def derived_arm(text: str) -> str:
    """Return the arm that the one hook session id in `text` draws, or raise `ValueError`."""
    ids = sorted(set(HOOK_ID_RE.findall(text)))
    if len(ids) != 1:
        raise ValueError(
            f"the events name {len(ids)} hook session ids, and one is needed. Save only the "
            "session's `result` events, since some other kinds carry another id"
        )
    return arm_for(ids[0])


def read_table(path: Path, needed: tuple[str, ...]) -> list[dict[str, str]]:
    """Return the rows of the tab-separated file at `path`, or raise `ValueError` saying why not.

    The file is split on tabs and newlines alone, as `docket.sessions` reads the
    ledger, because titles hold double quotes that no writer escaped.
    """
    lines = path.read_text(encoding="utf-8").split("\n")
    header = lines[0].split("\t")
    missing = [name for name in needed if name not in header]
    if missing:
        raise ValueError(f"{path.name} has no {', '.join(missing)} column")
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:] if line.strip()]


def recorded(arms_path: Path) -> dict[str, dict[str, str]]:
    """Return the arms record by session id, or an empty one where there is no record yet."""
    if not arms_path.exists():
        return {}
    return {row["session_id"]: row for row in read_table(arms_path, ARMS_COLUMNS)}


def pending(ledger_path: Path, arms_path: Path) -> list[str]:
    """Return the ledger's trial sessions that have no row in the arms record, oldest first.

    A session created before the trial started or after it ended is not in it.
    Nor is a Projects thread created before `THREADS_JOIN`.
    """
    done = recorded(arms_path)
    rows = read_table(ledger_path, ("session_id", "created_at", "origin"))
    due: list[tuple[datetime, str]] = []
    for row in rows:
        created = datetime.fromisoformat(row["created_at"])
        if not TRIAL_START <= created < TRIAL_END or row["session_id"] in done:
            continue
        if row["origin"] == THREAD_ORIGIN and created < THREADS_JOIN:
            continue
        due.append((created, row["session_id"]))
    return [session_id for _, session_id in sorted(due)]


def record(
    session_id: str,
    texts: list[str],
    arms_path: Path,
    today: str,
    none: bool = False,
    derive: bool = False,
) -> tuple[int, str]:
    """Append `session_id`'s arm, read from `texts`, to the arms record.

    Return an exit status and the line to print. `none` records a session whose
    events hold no "Effort trial:" line as in neither arm, which the review does
    only once it has checked that every page of the events was saved. `derive`
    works the arm out from the hook's session id where there is no line, as the
    review does for a Projects thread. A session
    already recorded is refused, so a row once written is never changed.
    """
    if not session_id.startswith("session_"):
        return 1, f"effort_trial: {session_id!r} is not a ledger session id (session_...)"
    if session_id in recorded(arms_path):
        return 1, f"effort_trial: {session_id} already has a row in {arms_path.name}"
    reading = read_lines("\n".join(texts))
    arm = reading.arm
    if arm is None and derive:
        try:
            arm = derived_arm("\n".join(texts))
        except ValueError as error:
            return 1, f"effort_trial: no arm for {session_id}: {error}"
    if arm is None:
        if not none:
            return 1, (
                f'effort_trial: the events given for {session_id} hold no "Effort trial:" '
                "line. Check that every page was saved, then record it with --none."
            )
        arm = "none"
    if not arms_path.exists():
        arms_path.parent.mkdir(parents=True, exist_ok=True)
        arms_path.write_text("\t".join(ARMS_COLUMNS) + "\n", encoding="utf-8")
    text = arms_path.read_text(encoding="utf-8")
    row = "\t".join((session_id, arm, reading.moved_to, today))
    write_atomically(arms_path, text + row + "\n")
    said = f"{session_id}: {arm}" + (f", moved to {reading.moved_to}" if reading.moved_to else "")
    if reading.differs:
        said += f"; {reading.differs} later line(s) name another arm, so report it"
    return 0, said


def main(argv: list[str]) -> int:
    """Run `pending` or `record`, and return the exit status."""
    parser = argparse.ArgumentParser(prog="effort_trial.py", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("pending", help="print the trial's sessions that have no recorded arm")
    one = commands.add_parser("record", help="append one session's arm, read from its events")
    one.add_argument("session", help="the ledger's session id, session_...")
    one.add_argument("files", nargs="*", type=Path, help="the session's saved events")
    one.add_argument("--none", action="store_true", help="record no line as neither arm")
    one.add_argument(
        "--derive",
        action="store_true",
        help="where there is no line, work the arm out from the hook's session id",
    )
    args = parser.parse_args(argv)
    if args.command is None:
        # An old line in the cloud environment's setup script may still run this
        # file with no command, and a failure there could stop the container.
        parser.print_help()
        return 0
    try:
        if args.command == "pending":
            due = pending(LEDGER_PATH, ARMS_PATH)
            status = 0
            line = "\n".join(due) or "effort_trial: every trial session has a recorded arm"
        else:
            texts = [path.read_text(encoding="utf-8", errors="replace") for path in args.files]
            today = datetime.now(UTC).date().isoformat()
            status, line = record(args.session, texts, ARMS_PATH, today, args.none, args.derive)
    except (OSError, ValueError) as error:
        status, line = 1, f"effort_trial: could not read or write the trial's records ({error})"
    print(line, file=sys.stderr if status else sys.stdout)
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
