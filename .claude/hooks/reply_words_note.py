"""PostToolUse hook on a thread's messages: name each bare item id and UTC time it sent.

**What it does** (`PL-K3T5`). After a Projects thread sends the owner a message
or edits one, the hook reads the text and tells the session two things:

- each item id with no words beside it, with the item's title to take the
  words from. The owner reads replies out of order, so a bare id sends them to
  a file to find out what it is;
- each clock time in UTC, with the same time in US Central, where the owner is.

The session then corrects the message with `edit_message`. In the test that led
to this hook, agents who had been given the rule put words beside every id in 7
of 12 answers (`PL-19YP`).

**Why it does not refuse the message or correct it.** The owner accepted "the
cost of never refusing a message for its wording" (2026-11-03, ratified,
`PL-X4MD`), and the Projects harness refuses a call whose input a hook changed
(`PL-DTT9`). So the message goes out, and the note follows it.

**What counts as words beside an id.** `bare_ids` reads one paragraph, list
item or table row at a time, because that is what a reader meets on its own. An
id has words where it is followed by a phrase in parentheses, by a colon or a
dash, or by a comma and an article, or where it stands in parentheses after the
words it belongs to. Ids joined by commas or "and" share one set of words. One
mention with words is enough for its paragraph. The hook sees that words are
there. Whether they say what the item is stays with the session.

**What it does not read.** An ordinary session's reply, which no tool sends; a
decision card, which cannot be edited once it is posted; a code block, a block
quote, and a code span that holds more than an id, such as a command.

**A message sent with `last_message` ends the turn**, so the session may read
the note only when its next turn starts.

Standard library only, since a hook runs before any virtualenv is known.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_input
import shell_split  # noqa: F401 - puts docket's src on sys.path
from owner_ask_guard import PROJECTS_TOOL, TEXT_FIELD

# isort: split
# `shell_split` has put the `src` of docket on the path.
from docket import markdown
from docket.lines import split_lines
from docket.model import parse_item
from docket.release import replace_code_spans
from docket.store import CITED_ID_RE, ID_PATTERN

#: The tools whose message the owner reads and the session can still edit.
MESSAGE_TOOLS = frozenset({PROJECTS_TOOL + "post_message", PROJECTS_TOOL + "edit_message"})

#: The owner's time zone (project owner, 2026-09-27, `PL-R852`).
OWNER_ZONE = ZoneInfo("America/Chicago")

# regex: free prose, where no parser applies. A Markdown link is read as its
# words, so that an id in its address is not a mention.
MESSAGE_LINK = re.compile(r"\[([^\]]*)\]\([^)\s]*\)")
# regex: ids joined as a list in free prose, "PL-A, PL-B and PL-C". An id that
# follows a letter, "/" or "-" is part of a path or a branch name.
ID_LIST = re.compile(rf"(?<![\w/-]){ID_PATTERN}(?:(?:, and |, | and | or |/){ID_PATTERN})*")
# regex: a word in free prose: two letters or more, which leaves out "#12".
WORD = re.compile(r"[A-Za-z]{2,}")
# regex: what introduces the words after an id: a colon, or a dash with a space
# after it. A hyphen inside a word introduces nothing.
INTRODUCED = re.compile(r"\s*(?::|[-\u2013\u2014]+)\s")
# regex: a comma and an article open a phrase that says what the id is, as in
# "PL-A, the check on colours". "PL-A, then" does not.
RENAMED = re.compile(r",\s+(?:an?|the|which|whose|your|one)\s", re.IGNORECASE)
# regex: the end of a phrase, so that "the colour check, PL-A." reads as one.
PHRASE_END = re.compile(r"\s*(?:[,.;:!?)]|\Z)")
# regex: a clock time that says it is UTC, with the date before it where the
# text gives one, as "2026-12-26 04:33Z" does.
UTC_TIME = re.compile(
    r"(?:(?P<date>\d{4}-\d\d-\d\d)(?:T|,?\s+))?"
    r"(?P<time>(?:[01]?\d|2[0-3]):[0-5]\d)(?::[0-5]\d(?:\.\d+)?)?\s?(?:UTC|GMT|Z)\b"
)


def _unless_pull_request(word: re.Match[str]) -> str:
    """A word, or nothing where it is "PR", which can stand before an id in its parentheses."""
    return "" if word.group() == "PR" else word.group()


def _words(text: str) -> int:
    """How many words `text` holds, its item ids left out."""
    return len(WORD.findall(CITED_ID_RE.sub(" ", text)))


def _kept_code(span: re.Match[str]) -> str:
    """A code span's id where it holds nothing else, and otherwise a mark that is no word."""
    inside = span.group().strip("` ")
    return inside if CITED_ID_RE.fullmatch(inside) else "\u2026"


def passages(text: str) -> Iterator[str]:
    """Each paragraph, list item and table row of a message, on one line, without its markup."""
    lines = split_lines(text)
    shown = markdown.unmarked(lines)
    for start, end in markdown.statement_lines(lines, markdown.PROSE):
        if lines[start].lstrip().startswith(">"):
            continue
        passage = " ".join(line.strip() for line in shown[start:end])
        passage = MESSAGE_LINK.sub(r"\1", replace_code_spans(_kept_code, passage))
        yield passage.replace("*", "")


def _has_words(passage: str, start: int, end: int) -> bool:
    """Whether the ids at `start` to `end` of `passage` have words beside them."""
    before, after = passage[:start], passage[end:]
    if after.lstrip().startswith("("):
        return _words(after.lstrip()[1:].partition(")")[0]) >= 2
    introduced = INTRODUCED.match(after)
    if introduced is not None:
        return _words(after[introduced.end() :]) >= 2
    if RENAMED.match(after):
        return True
    named = before.rstrip()
    opened, bracket, inside = named.rpartition("(")
    if (
        bracket
        and ")" not in inside
        and not WORD.sub(_unless_pull_request, inside).strip(" #0123456789,")
    ):
        return _words(opened) >= 2
    # "the colour check, PL-A." names the item before its id.
    last_word = named.removesuffix(",").rpartition(" ")[2]
    return (
        named.endswith(",")
        and WORD.search(CITED_ID_RE.sub("", last_word)) is not None
        and PHRASE_END.match(after) is not None
        and _words(named) >= 2
    )


def bare_ids(text: str) -> list[str]:
    """Each item id that a paragraph, list item or table row of `text` names without words."""
    bare: dict[str, None] = {}
    for passage in passages(text):
        named: dict[str, None] = {}
        explained: set[str] = set()
        in_table = passage.startswith("|")
        for found in ID_LIST.finditer(passage):
            ids = CITED_ID_RE.findall(found.group())
            named.update(dict.fromkeys(ids))
            # A row's other cells say what its id is.
            if in_table or _has_words(passage, found.start(), found.end()):
                explained.update(ids)
        bare.update(dict.fromkeys(name for name in named if name not in explained))
    return list(bare)


def utc_times(text: str, now: datetime) -> list[tuple[str, str]]:
    """Each UTC clock time in `text` as written, and the same time in US Central.

    A time written without a date is read as one of `now`'s date.
    """
    found: dict[str, str] = {}
    for passage in passages(text):
        for match in UTC_TIME.finditer(passage):
            date = match["date"] or f"{now:%Y-%m-%d}"
            try:
                utc = datetime.strptime(f"{date} {match['time']}", "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            central = utc.replace(tzinfo=UTC).astimezone(OWNER_ZONE)
            found[match.group()] = f"{central:%Y-%m-%d %H:%M %Z}"
    return list(found.items())


def title_of(identifier: str, root: Path) -> str | None:
    """The title of the item `identifier` in this checkout, or None where it holds no such item."""
    for path in sorted((root / "docs" / "items").glob(f"{identifier}-*.md")):
        return parse_item(path.read_text(encoding="utf-8"), path.name).title
    return None


def note(text: str, root: Path, now: datetime) -> str:
    """What to tell the session about the message `text`, or "" where nothing needs correcting."""
    parts: list[str] = []
    ids = bare_ids(text)
    if ids:
        parts.append(
            "The message you just sent the owner names these items with no words beside the id, "
            "so the owner has to look each one up:"
        )
        for identifier in ids:
            title = title_of(identifier, root)
            about = (
                f"its title is: {title}" if title else "this checkout holds no item with that id"
            )
            parts.append(f"- {identifier}: {about}")
    times = utc_times(text, now)
    if times:
        parts.append("The message you just sent the owner gives these times in UTC:")
        parts.extend(f"- {written} is {central} for the owner" for written, central in times)
    if parts:
        parts.append(
            "Correct it now with `edit_message`: write a few plain words after each id, as in "
            "PL-K3T5 (the check for bare ids), and give each time in US Central. Where the "
            "message already says what an item is in another way, leave that id as it is."
        )
    return "\n".join(parts)


def decide(payload: str) -> str:
    """The note on a message a thread sent the owner, or "" for any other call."""
    try:
        call = json.loads(payload)
    except ValueError:
        return ""
    if not isinstance(call, dict) or call.get("tool_name") not in MESSAGE_TOOLS:
        return ""
    tool_input = call.get("tool_input")
    text = tool_input.get(TEXT_FIELD) if isinstance(tool_input, dict) else None
    if not isinstance(text, str):
        return ""
    said = note(text, hook_input.project_root(), datetime.now(UTC))
    return hook_input.output("PostToolUse", notes=[said]) if said else ""
