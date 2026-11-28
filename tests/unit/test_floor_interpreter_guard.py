"""Tests for the floor-interpreter guard, `.claude/hooks/floor_interpreter_guard.py`.

Two interpreters are in play in this repository and both halves are deliberate.
`src/` and `tests/` target the Python `pyproject.toml`'s `requires-python`
names; `tools/`, `.claude/hooks/`, `bin/docket` and
the `subprojects/docket/` tree it runs use whatever bare `python3` is on PATH,
which `tools/ruff.toml` pins at the 3.11 floor
`subprojects/docket/pyproject.toml` declares, so that a hook and a bare
checkout need no virtualenv.

`src/anesthesia_sim/app_metadata.py` uses PEP 758's unparenthesised `except`,
which 3.14 added and 3.11 cannot parse. So a floor parse of `src/` reports a
SyntaxError in code that is correct, and sessions and exploration subagents
kept reporting that as a defect on `main` and spending a round disproving it
(`PL-JQJQ`).

The refusal, rather than prose, is what reaches a subagent: hooks configured in
settings files fire inside subagents, and `permissionDecisionReason` is shown
to the model. So the tests that matter are about what it refuses and - more
delicately - what it lets through. A guard on a command string is one
over-broad pattern away from blocking `make check`'s own bare invocations, and
`uv run python`, an interpreter named by path, and a tool run at the floor on
purpose all have to survive it.

Nothing here runs an interpreter against the tree. The hook decides on the
command text alone.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import guard as entry_point
import pytest

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "guard.sh"
#: The guard these tests run alone, through the entry point every guard shares.
GUARD = "floor-interpreter-guard"
SETTINGS = REPO / ".claude" / "settings.json"
TRIGGER = REPO / "src" / "anesthesia_sim" / "app_metadata.py"


def _decision(command: str, *, tool: str = "Bash") -> dict[str, str] | None:
    """The hook's `hookSpecificOutput` for one tool call, or `None` if it stayed quiet."""
    payload = json.dumps({"tool_name": tool, "tool_input": {"command": command}})
    result = subprocess.run(
        ["bash", str(HOOK), GUARD], input=payload, capture_output=True, text=True, timeout=20
    )
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None
    return json.loads(result.stdout)["hookSpecificOutput"]


FLOOR_PARSE = (
    "python3 -m compileall src/",
    "python3 -m compileall -q src/",
    "python -m py_compile src/anesthesia_sim/app_metadata.py",
    "python3 src/anesthesia_sim/app_metadata.py",
    # The shape a sweep agent reaches for, and the reason the hook tokenises
    # with shlex rather than splitting on `;`: here the `;` is inside a quoted
    # argument and the path is only visible if the quoting is respected.
    "python3 -c \"import ast; ast.parse(open('src/app.py').read())\"",
    "python3 -m pytest tests/unit/test_app_metadata.py",
    "cd /home/user/open-anesthesia-sim && python3 -m compileall src/",
    "PYTHONPATH=. python3 -m compileall src/",
    # Reaches both trees without naming either.
    "python3 -m compileall .",
    # An explicit minor version is still a PATH lookup, so it is still the floor.
    "python3.11 -m compileall src/",
    # The docket subproject is excluded by its own path, not by any path with a
    # slash before `src/`: the product tree is still refused however it is
    # reached, and beside docket's.
    "python3 -m compileall ./src/",
    "python3 -m compileall /home/user/open-anesthesia-sim/src/",
    "python3 -m compileall subprojects/docket/src/ src/",
    # A line continued with a backslash is one command.
    "python3 -m compileall \\\n    src/",
)


@pytest.mark.parametrize("command", FLOOR_PARSE)
def test_a_floor_parse_of_the_3_14_trees_is_denied(command: str) -> None:
    """Every spelling that points the bare interpreter at product source is refused."""
    decision = _decision(command)
    assert decision is not None, f"{command!r} was allowed"
    assert decision["permissionDecision"] == "deny"
    assert decision["hookEventName"] == "PreToolUse"


ALLOWED = (
    # The correct invocation, which is what the refusal steers towards.
    "uv run python -m compileall src/",
    "uv run pytest tests/unit/test_app_metadata.py",
    ".venv/bin/python -m compileall src/",
    # The CI floor section runs these bare on purpose, and `make check` runs
    # `rules_paths_check.py` bare too; the floor promise is exactly that they keep
    # working this way. `doc_check` names what it cannot parse there and
    # declines, rather than failing.
    "python3 tools/doc_check.py check",
    "python3 tools/rules_paths_check.py",
    "python3 -m compileall tools/",
    # Named by path, which is how the floor failure is reproduced deliberately.
    "/usr/bin/python3.11 -m compileall src/",
    # A guarded path in a neighbouring command convicts nothing.
    "rg -l . src/ | head",
    "git status src/",
    "grep -rn src/ docs/",
    "uv run pytest -n $(python3 -c 'import os; print(os.cpu_count() * 2)')",
    "make check",
    "python3 -c 'print(1)'",
    # A path in a comment is nobody's argument.
    "python3 -c 'print(1)'  # src/ is the product tree",
    # A reserved word opens the correct invocation as it opens any other, and
    # one written as an argument is a word.
    "for f in src/a.py src/b.py; do uv run python -m py_compile $f; done",
    "time uv run python -m compileall src/",
    "echo then python3 src/a.py",
)


@pytest.mark.parametrize("command", ALLOWED)
def test_a_correct_invocation_is_left_alone(command: str) -> None:
    """The guard is narrow: nothing here is a floor parse of product source."""
    assert _decision(command) is None, f"{command!r} was denied"


DOCKET_FLOOR = (
    "python3 -m py_compile subprojects/docket/src/docket/verify.py",
    "python3 -m compileall -q subprojects/docket/src/ subprojects/docket/tests/",
    "python3 subprojects/docket/tests/test_store.py",
    "python3 -m py_compile /home/user/open-anesthesia-sim/subprojects/docket/src/docket/store.py",
)


@pytest.mark.parametrize("command", DOCKET_FLOOR)
def test_the_docket_subproject_is_floor_code_and_is_admitted(command: str) -> None:
    """`subprojects/docket/` is the tree the 3.11 floor exists for, not a product one.

    Its `pyproject.toml` is the file declaring the floor, and `bin/docket` runs
    it under the bare interpreter by design. Refusing it told a session the
    bare interpreter was wrong for code that must run under it (`PL-GVFC`).
    """
    assert _decision(command) is None, f"{command!r} was denied"


NEXT_COMMAND = (
    "python3 -c 'print(1)'; sed -n 1p subprojects/docket/src/docket/verify.py",
    "python3 -c 'print(1)'; sed -n 1p src/anesthesia_sim/app_metadata.py",
    "python3 -c 'print(1)';sed -n 1p src/anesthesia_sim/app_metadata.py",
    "python3 -c 'print(1)' && rg -n 'except OSError' src/",
    "python3 -c 'print(1)'\nsed -n 1p src/anesthesia_sim/app_metadata.py",
)


@pytest.mark.parametrize("command", NEXT_COMMAND)
def test_a_path_after_a_semicolon_is_another_commands_argument(command: str) -> None:
    """A separator ends the invocation even where it touches a quoted word.

    Plain `shlex.split` read `'print(1)';` as the one word `print(1);`, so the
    `sed` and its path joined the `python3` command and were refused as its
    argument (`PL-GVFC`). The first case is the triage reproduction.
    """
    assert _decision(command) is None, f"{command!r} was denied"


UNSPACED = (
    "cd /x&&python3 src/a.py",
    "true;python3 -m compileall src/",
    "true||python3 -m compileall src/",
    "cd /x\npython3 -m compileall src/",
    # A comment hides the rest of its line, not the lines after it.
    "cd /x  # a note\npython3 -m compileall src/",
)


@pytest.mark.parametrize("command", UNSPACED)
def test_an_unspaced_separator_still_ends_a_command(command: str) -> None:
    """`true;python3` is two commands, and the second is a floor parse (`PL-BBV7`).

    Plain `shlex.split` read it as one word, so the interpreter was never seen
    and the spaced form was refused while this one passed. A newline separates
    as `;` does.
    """
    decision = _decision(command)
    assert decision is not None, f"{command!r} was allowed"
    assert decision["permissionDecision"] == "deny"


GROUPED = (
    "(python3 src/a.py)",
    "( python3 src/a.py )",
    "{ python3 -m compileall src/; }",
    "cd /x && (python3 -m compileall src/)",
    "! python3 -m compileall src/",
)


@pytest.mark.parametrize("command", GROUPED)
def test_a_subshell_paren_does_not_hide_the_interpreter(command: str) -> None:
    """A subshell, brace group or negation still runs the bare interpreter (`PL-BBV7`)."""
    decision = _decision(command)
    assert decision is not None, f"{command!r} was allowed"
    assert decision["permissionDecision"] == "deny"


RESERVED = (
    # `PL-0X0G`'s reproductions, verbatim.
    "for f in a; do python3 -m compileall src/; done",
    "time python3 -m compileall src/",
    # Every other reserved word bash reads with a command after it, and the two
    # options `time` takes before its pipeline.
    "if python3 src/a.py; then :; fi",
    "if true; then python3 src/a.py; fi",
    "if false; then :; elif python3 src/a.py; then :; fi",
    "if false; then :; else python3 src/a.py; fi",
    "while python3 src/a.py; do :; done",
    "until python3 src/a.py; do :; done",
    "time -p -- python3 src/a.py",
    "! time python3 src/a.py",
)


@pytest.mark.parametrize("command", RESERVED)
def test_a_reserved_word_opens_the_command_after_it(command: str) -> None:
    """`do`, `then`, `time` and the rest are bash's words, not the command's name (`PL-0X0G`).

    `shell_split.command_words` dropped a leading `(`, `{`, `!` and assignments
    and nothing else, so each of these read as a command named `do` or `time`,
    and the interpreter after it was never checked.
    """
    decision = _decision(command)
    assert decision is not None, f"{command!r} was allowed"
    assert decision["permissionDecision"] == "deny"


WRAPPED = (
    # `PL-TRMN`'s reproduction, verbatim. Each wrapper finds `python3` on PATH,
    # which here is the 3.11 floor, exactly as the bare call does.
    ("timeout 60 python3 -m compileall -q src/anesthesia_sim/", True),
    ("env PYTHONPATH=. python3 -m compileall src/", True),
    ("/usr/bin/env python3 src/a.py", True),
    ("command -p python3 src/a.py", True),
    ("nice -5 nohup python3 -m compileall src/", True),
    ("exec python3 src/a.py", True),
    ("xargs -I {} python3 -m py_compile src/{}", True),
    # The correct invocation and the deliberate one stay admitted under one.
    ("timeout 60 uv run python -m compileall src/", False),
    ("timeout 60 /usr/bin/python3.11 -m compileall src/", False),
    ("command -v python3", False),
)


@pytest.mark.parametrize(("command", "refused"), WRAPPED)
def test_a_wrapper_runs_the_command_after_it(command: str, refused: bool) -> None:
    """A floor parse run through `timeout`, `env` or another wrapper is the floor parse (`PL-TRMN`).

    The guard read the wrapper as the command, so the interpreter after it was
    never checked, while an interpreter named by path is still the deliberate
    spelling whatever runs it.
    """
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


REDIRECTED = (
    # `PL-K9QL`'s reproductions, verbatim: ahead of the interpreter, and among
    # a wrapper's words.
    ("2>/dev/null python3 -m compileall -q src/", True),
    ("timeout 60 2>/dev/null python3 -m compileall -q src/", True),
    # A file or text on standard input is the script the interpreter parses.
    ("python3 < src/anesthesia_sim/app_metadata.py", True),
    ("python3 - <<< \"exec(open('src/a.py').read())\"", True),
    # A path it only writes to, or opens on another descriptor, it never parses.
    ("python3 tools/doc_check.py > src/out.txt", False),
    ("python3 x.py 3< src/a.py", False),
    ("2>/dev/null uv run python -m compileall src/", False),
)


@pytest.mark.parametrize(("command", "refused"), REDIRECTED)
def test_a_redirection_is_not_a_word_of_the_command(command: str, refused: bool) -> None:
    """Bash lifts a redirection out wherever it stands, so it hides no interpreter (`PL-K9QL`).

    The guard read `2>/dev/null` as the word `2` and took it for the command,
    and a wrapper stopped reading at the `>`. Lifted out, a redirection is no
    argument either, so only one onto standard input reaches the paths read.
    """
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


GLUED = (
    # `PL-63TT`'s reproduction, and the same `)` glued to a pipe.
    ("(true); python3 src/a.py", True),
    ("(true)|python3 src/a.py", True),
    ("(true) ; python3 src/a.py", True),
    # The other way round: a path after the `);` is another command's argument,
    # not this interpreter's, where the glued run joined the two commands.
    ("(python3 -c 'print(1)');sed -n 1p src/anesthesia_sim/app_metadata.py", False),
)


@pytest.mark.parametrize(("command", "refused"), GLUED)
def test_a_glued_punctuation_run_splits_into_bash_operators(command: str, refused: bool) -> None:
    """A `)` touching a `;` or `|` is two operators, so neither hides the separator (`PL-63TT`)."""
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


BARE_TREE = (
    # `PL-R5N0`'s reproductions, verbatim, and the tree ending an absolute path
    # or beside docket's own.
    ("python3 -m compileall src", True),
    ("python3 -m compileall ./src", True),
    ("python3 -m pytest tests", True),
    ("python3 -m compileall /home/user/open-anesthesia-sim/src", True),
    ("python3 -m compileall subprojects/docket/src src", True),
    # Docket's trees stay admitted with no slash, as they are with one.
    ("python3 -m compileall -q subprojects/docket/src subprojects/docket/tests", False),
    ("python3 -m compileall /home/user/open-anesthesia-sim/subprojects/docket/src", False),
    # The word in code, or a name that merely ends in it, is no path to a tree.
    ("python3 -c \"import json, sys; print(json.load(sys.stdin)['tests'])\"", False),
    ("python3 -c 'print(\"src\")'", False),
    ("python3 -m compileall mysrc", False),
)


@pytest.mark.parametrize(("command", "refused"), BARE_TREE)
def test_a_bare_tree_name_is_a_floor_parse(command: str, refused: bool) -> None:
    """`src` or `tests` named with no slash is the whole tree, as a whole argument (`PL-R5N0`).

    The guard wanted a slash after the tree name, so `python3 -m compileall
    src` and `python3 -m pytest tests` passed while `src/` was refused. With no
    slash, the word is read as a tree only where it is an argument of its own:
    inside a `-c` string it is as likely code as a path.
    """
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


IN_A_C_STRING = (
    # `PL-7LCY`'s two reproductions, with the rest of each script cut. Code that
    # opens a data file parses no product source.
    (
        'python3 -c "import json; '
        "d=json.load(open('src/anesthesia_sim/data/agents/sevoflurane.json')); print(d)\"",
        False,
    ),
    (
        'python3 -c "import json; '
        "d=json.load(open('src/anesthesia_sim/data/patients/reference_adult.json')); print(d)\"",
        False,
    ),
    (
        "python3 -c \"import glob; print(glob.glob('src/anesthesia_sim/data/agents/*.json'))\"",
        False,
    ),
    ("python3 -Bc \"import json; json.load(open('src/anesthesia_sim/data/x.json'))\"", False),
    # A directory, a Python file, or a name with no suffix may be source.
    ("python3 -c \"import compileall; compileall.compile_dir('src/', quiet=1)\"", True),
    ("python3 -c \"import os; print(os.listdir('src/anesthesia_sim/data'))\"", True),
    ("python3 -c \"import glob; print(glob.glob('tests/**/*.*'))\"", True),
    ("python3 -c\"import ast; ast.parse(open('src/a.py').read())\"", True),
    # One path that may be source is enough, whatever else the code opens.
    (
        "python3 -c \"import ast, json; json.load(open('src/x.json')); "
        "ast.parse(open('src/a.py').read())\"",
        True,
    ),
)


@pytest.mark.parametrize(("command", "refused"), IN_A_C_STRING)
def test_a_c_string_reading_a_data_file_under_a_tree_is_left_alone(
    command: str, refused: bool
) -> None:
    """Inside a `-c` string, only a path that may be Python source is a parse (`PL-7LCY`).

    The guard refused any tree path it found in the code, so reading a JSON
    parameter file under `src/anesthesia_sim/data/` was refused with the PEP 758
    explanation, though the code parses no Python. A directory, a `.py` file
    and a name with no suffix are still refused.
    """
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


AFTER_THE_OPERAND = (
    # `PL-CDZ8`'s reproduction: the tree is only text the script is handed.
    ('python3 /tmp/x/guard.py "see tests/unit/test_doc_check.py"', False),
    ("python3 -u /tmp/x/guard.py src/anesthesia_sim/app_metadata.py", False),
    ("python3 -- /tmp/x/guard.py tests", False),
    # The script itself, an option of the interpreter, a module's words and the
    # words after a `-c` string are still read.
    ("python3 src/anesthesia_sim/app_metadata.py /tmp/x", True),
    ("python3 -W ignore src/a.py", True),
    ("python3 -m compileall tests/unit/", True),
    ("python3 -m py_compile src/anesthesia_sim/app_metadata.py", True),
    ("python3 -c 'import sys' src/a.py", True),
    # A module glued to `-m` runs on the words after it, as a spaced one does.
    ("python3 -mcompileall .", True),
)


@pytest.mark.parametrize(("command", "refused"), AFTER_THE_OPERAND)
def test_a_scripts_own_argument_naming_a_tree_is_left_alone(command: str, refused: bool) -> None:
    """The words after a script are its `argv`, which the interpreter never parses (`PL-CDZ8`).

    The guard read every word after the interpreter, so a scratch script handed
    a tree path as text was refused as a floor parse. A tree handed to the
    interpreter itself, to a module run with `-m`, or after a `-c` string is
    still refused.
    """
    decision = _decision(command)
    assert (decision is not None) is refused, f"{command!r}: refused={decision is not None}"


# Why each spelling below is outside the promise the hook's header opens with,
# naming what found it.
THROUGH_CD = (
    "a tree reached through a `cd`, which no session has been seen writing: paths are "
    "read as written and no `cd` is followed, as `PL-GVFC` recorded"
)
BY_ANOTHER_PROGRAM = (
    "a tree handed to the interpreter by `find -exec` or as a list on standard input, "
    "which no session has been seen writing: put outside the promise by `PL-61FT`"
)
IN_CODE = (
    "a tree named with no slash inside a `-c` string, where the word is as likely code as a "
    "path: `PL-R5N0` reads it as a tree only where it is a whole argument"
)
IN_A_SUBSTITUTION = (
    "a floor check run inside a `$( )` is written nowhere in this tree, and no session is known "
    "to have written one. The guard reads no command a substitution runs: `shell_split.py` "
    "reads an unquoted `$(` as a `$` and a `(`, so the interpreter is never a command's first "
    "word, and keeps a quoted one inside its word. Found working `PL-97CF`, 2026-10-05"
)
IN_A_HEREDOC = (
    "a floor check written as the script a heredoc hands the interpreter, which no session is "
    "known to have written: the guard removes every heredoc body before it reads, so that prose "
    "about the rule written into a file is not matched, and this script is such a body. The same "
    "script as a `<<<` string is refused. Found probing, `PL-R417`'s closing sweep, 2026-10-06"
)
FLOOR_PARSE_ERROR = (
    "parses product source with the 3.11 floor, and reports a SyntaxError in correct code"
)

# Spellings outside the promise, each read wrongly today (`PL-61FT`): the
# command, whether it is refused today, what the bare `python3` does with it,
# and why it is outside. A session probing the guard records what it finds here
# rather than filing it, and a row becomes an item only once a session is seen
# writing it. Each was run with the 3.11.15 floor on 2026-09-26.
KNOWN_GAPS = (
    ("cd src && python3 -m compileall -q anesthesia_sim", False, FLOOR_PARSE_ERROR, THROUGH_CD),
    (
        "cd subprojects/docket && python3 -m compileall -q src/",
        True,
        "compiles the docket subproject's own tree, floor code, without an error",
        THROUGH_CD,
    ),
    (
        "find src -name '*.py' -exec python3 -m py_compile {} +",
        False,
        FLOOR_PARSE_ERROR,
        BY_ANOTHER_PROGRAM,
    ),
    (
        "git ls-files src | xargs python3 -m py_compile",
        False,
        FLOOR_PARSE_ERROR,
        BY_ANOTHER_PROGRAM,
    ),
    (
        "python3 -c \"import compileall; compileall.compile_dir('src', quiet=1)\"",
        False,
        FLOOR_PARSE_ERROR,
        IN_CODE,
    ),
    ("y=$(python3 -m compileall -q src/)", False, FLOOR_PARSE_ERROR, IN_A_SUBSTITUTION),
    ('echo "$(python3 -m compileall -q src/)"', False, FLOOR_PARSE_ERROR, IN_A_SUBSTITUTION),
    (
        "python3 - <<'PY'\nimport compileall\ncompileall.compile_dir('src/', quiet=1)\nPY",
        False,
        FLOOR_PARSE_ERROR,
        IN_A_HEREDOC,
    ),
)


@pytest.mark.parametrize(("command", "refused", "effect", "outside"), KNOWN_GAPS)
def test_a_known_gap_keeps_todays_verdict(
    command: str, refused: bool, effect: str, outside: str
) -> None:
    """A spelling outside the promise gets the verdict it was recorded with (`PL-61FT`).

    What is pinned is the record, not the behaviour - and not as `xfail`, which
    `bin/docket verify --self` counts as a suppressed test. A change that closes
    a gap, meant or not, fails here: the row then moves into the tables above,
    and the promise in the hook's header is widened to hold it.
    """
    assert "PL-" in outside, f"{command!r}: name the item or branch that found it"
    decision = _decision(command)
    assert (decision is not None) is refused, (
        f"{command!r} is a known gap recorded as {'refused' if refused else 'admitted'} "
        f"({outside}), and it no longer is. Run, it {effect}. Move the row into the tables "
        "above, and widen the promise in the hook's header to hold it."
    )


def test_json_tool_on_a_data_file_is_admitted() -> None:
    """A module parses a word it is handed only where it names Python source (`PL-SMM1`).

    Pretty-printing an agent's data file parses no product source, so it is no
    floor parse. A module handed a tree or a `.py` file still is.
    """
    data = "src/anesthesia_sim/data/agents/sevoflurane.json"
    assert _decision(f"python3 -m json.tool {data}") is None
    assert _decision(f"python3 -m json.tool {data} | head -20") is None
    assert _decision("python3 -m pytest tests/") is not None
    assert _decision("python3 -m pytest tests") is not None
    assert _decision("python3 -m json.tool src/anesthesia_sim/app_metadata.py") is not None
    assert _decision("python3 -m mypy src/anesthesia_sim/data") is not None


def test_prose_about_the_rule_in_a_heredoc_is_not_matched() -> None:
    """The repository documents this rule by writing the refused command down."""
    command = "cat > docs/note.md <<'EOF'\npython3 -m compileall src/\nEOF"
    assert _decision(command) is None


def test_only_a_heredoc_body_is_removed() -> None:
    """The lines after a heredoc's terminator are commands again (`PL-39LD`).

    The hook read only the text before the first `<<`, so a floor parse after
    a heredoc in the same call was never seen.
    """
    heredoc = "cat > docs/note.md <<'EOF'\npython3 -m compileall src/\nEOF\n"
    assert _decision(heredoc + "git status") is None
    assert _decision(heredoc + "python3 -m compileall src/") is not None
    assert _decision("python3 - <<'EOF'\nprint(1)\nEOF\npython3 src/a.py") is not None


# Each runs the floor parse in bash 5.2.21 and was read as hiding it
# (`PL-97CF`): a continuation inside `<<-` or `<<<`, a delimiter one joins, a
# `<<` inside a `${...}` carried across lines, a quote inside a `${...}` in
# double quotes, and a `$'...'` its `$` reaches past a continuation. Then a
# here-document beside a substitution carried across lines (`PL-QSN5`): a
# body pending at a newline inside a `$( )` or a `<( )`, one a double-quoted
# `$( )` opens and leaves pending, and one whose delimiter line goes on with
# the substitution's `)`.
RESHAPED = (
    "cat <<\\\n-EOF\n\thello\n\tEOF\nPARSE",
    "cat <<\\\n< word\nPARSE",
    "cat <<EOF\nabc\nEO\\\nF\nPARSE",
    "echo ${x:-<<EOF\n}\nPARSE\nEOF\n",
    'echo "${x:-"\'"}"; PARSE; echo \'#\'',
    "echo $\\\n'\\''; PARSE #'",
    "cat <<EOF; x=$(echo a\necho b); PARSE\nbody\nEOF\n",
    "cat <<EOF; x=<(echo a\necho b); PARSE\nbody\nEOF\n",
    'x="$(cat <<EOF)"; PARSE\nit\'s\nEOF\n',
    "git commit -m \"$(cat <<'EOF'\nPL-K7QX: a message\nEOF)\" && PARSE",
)


@pytest.mark.parametrize("shape", RESHAPED)
def test_a_continuation_or_an_expansion_hides_no_floor_parse(shape: str) -> None:
    """A floor parse after a shape a continuation or a `${...}` makes is refused (`PL-97CF`)."""
    command = shape.replace("PARSE", "python3 -m compileall src/")
    assert _decision(command) is not None, f"{command!r} was allowed"


def test_a_body_line_a_continuation_carries_onto_the_delimiter_ends_nothing() -> None:
    """Bash joins `abc\\` to the `EOF` under it, so the parse after is body (`PL-97CF`)."""
    assert _decision("cat <<EOF\nabc\\\nEOF\npython3 -m compileall src/\nEOF\n") is None
    assert _decision("cat <<'EOF'\nabc\\\nEOF\npython3 -m compileall src/\n") is not None


def test_a_non_bash_tool_is_ignored() -> None:
    """The hook is wired on Bash; anything else is not its business."""
    assert _decision("python3 -m compileall src/", tool="Read") is None


def test_the_refusal_answers_the_question_the_caller_had() -> None:
    """A denial that only says no leaves the session to investigate anyway."""
    reason = _decision("python3 -m compileall src/")["permissionDecisionReason"]
    assert "PEP 758" in reason
    assert "uv run python" in reason
    assert "PL-JQJQ" in reason
    # The refusal has to close the wrong fix as well as open the right one:
    # changing the interpreter on PATH would delete the floor guarantee.
    assert "Do not" in reason and "interpreter on PATH" in reason
    # And leave the deliberate reproduction available.
    assert "/usr/bin/python3.11" in reason


def test_the_file_the_refusal_names_still_carries_the_construct() -> None:
    """The message names a file and a construct, so both have to stay true.

    A guard whose explanation has gone stale is worse than none: it is read as
    authoritative at the moment a session has decided to trust it rather than
    look. If this assertion fails, the construct has moved or been
    parenthesized and the reason text in the hook needs rewriting - or, if
    nothing under `src/` uses 3.14-only syntax any more, the hook has stopped
    earning its place and should be retired rather than repaired.
    """
    assert "except OSError, subprocess.SubprocessError:" in TRIGGER.read_text()


def test_the_hook_is_wired_under_the_bash_matcher() -> None:
    """An unwired hook passes every test above and refuses nothing in practice."""
    hooks = json.loads(SETTINGS.read_text())["hooks"]["PreToolUse"]
    commands = [
        hook["command"]
        for entry in hooks
        if entry.get("matcher") == "Bash"
        for hook in entry["hooks"]
    ]
    assert 'bash "$CLAUDE_PROJECT_DIR/.claude/hooks/guard.sh" pre-bash' in commands
    assert GUARD in [guard.name for guard in entry_point.GROUPS["pre-bash"]]


def test_a_call_longer_than_an_environment_variable_holds_is_still_judged() -> None:
    """`PL-B5K1`: the payload once reached Python in an environment variable.

    Linux refuses one longer than 128 KiB (`MAX_ARG_STRLEN`), so a call that
    wrote a long file through a heredoc started no check at all, and the hook
    let it through. The payload now arrives on standard input.
    """
    heredoc = "cat > /tmp/long.txt <<'EOF'\n" + "x" * 140_000 + "\nEOF\n"
    command = heredoc + "python3 -m compileall src/"
    assert len(json.dumps({"tool_input": {"command": command}})) > 128 * 1024
    decision = _decision(command)
    assert decision is not None
    assert decision["permissionDecision"] == "deny"
