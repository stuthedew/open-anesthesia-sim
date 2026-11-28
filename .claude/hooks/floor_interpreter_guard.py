"""Refuse a bare `python3` aimed at the product trees, as a `PreToolUse` hook on Bash.

**What it promises** (`PL-61FT`). It refuses a bare interpreter, on its own
or behind a wrapper `shell_split.WRAPPERS` names, that is handed `src` or
`tests` in any path form: `src`, `src/`, `./src`, an absolute path, or a file
below it. It reads a tree there as parsed when it is the script the
interpreter runs, one of the interpreter's own options, a word after a module
run with `-m` that names a directory or Python source, or after a `-c`
string, or a file redirected onto the interpreter's input. It also refuses
`compileall` or `py_compile` run with `-m` on `.`. Inside a `-c` string it
reads only a tree written with its slash, and only a path that names a
directory or Python source: a last part with no suffix, or one ending in
`.py`, `.pyi` or `.pyw`. Code that opens
`src/anesthesia_sim/data/agents/sevoflurane.json` parses no product source
(`PL-7LCY`). The words after a script are that script's own `argv`, which the
interpreter never parses, so it does not read them (`PL-CDZ8`).
Outside the promise: an interpreter named by path, which is the deliberate
spelling, and a tree reached through a `cd`, by `find -exec` or as a list on
standard input, or named with no slash inside a `-c` string, where the word is
as likely code as a path (`PL-R5N0`). So is an interpreter run inside a `$( )`
substitution, and code a heredoc hands to `python3 -`, which this hook reads
as document text (`PL-SMM1`). Each is a known gap and not a defect: a
row of `KNOWN_GAPS` in `tests/unit/test_floor_interpreter_guard.py`, held to
the verdict it gets today, and filed as an item only once a session is seen
writing it. A false refusal is worked when a session meets one, and never
probed for.

Two interpreters are in play here and both halves are deliberate. `src/` and
`tests/` target the Python that `pyproject.toml`'s `requires-python` names,
and `.python-version` pins the patch release. Everything under `tools/`
and `.claude/hooks/`, plus `bin/docket` and the `subprojects/docket/` tree it
runs, runs under whatever bare `python3` is on PATH, with no virtualenv and
no install step, which is what lets a hook and a bare checkout work at all;
`tools/ruff.toml` pins that floor at the 3.11
`subprojects/docket/pyproject.toml` declares. `make check` and the floor
section of `.github/workflows/quality.yml` both *perform* the bare run on
purpose, so the 3.11 on PATH is a tested guarantee rather than a stale
default.

The collision is not one file, and the list of files grows. Several modules
under `src/` and `tests/` use syntax the floor cannot parse: the
unparenthesised `except A, B:` that PEP 758 added in 3.14, as in
`src/anesthesia_sim/app_metadata.py` and `src/anesthesia_sim/layout/store.py`,
and the type parameters PEP 695 added in 3.12, as in
`src/anesthesia_sim/app/bookmarks.py` and `tests/conftest.py`. So
`python3.11 -m compileall src/` reports a SyntaxError in each, in files that
are correct. This names examples rather than the whole list, because the
list changes whenever a module adopts newer syntax, and a list here would go
stale. Sessions and exploration subagents have repeatedly reported such a
SyntaxError as a defect on `main` and spent a round proving it is not.
`PL-JQJQ` carries the count and the reasoning.

**It refuses the invocation rather than explaining the traceback, because
only the refusal reaches a subagent.** Hooks configured in settings files run
inside subagents, where tool events fire the same hooks as in the main
conversation, and `permissionDecisionReason` is shown to the model
(https://code.claude.com/docs/en/hooks, read 2026-09-16). So the sweep agent
that would have filed the alarm reads the answer at the moment it would have
formed the wrong conclusion - which no amount of resident prose achieves,
since the agent reporting it is not the session carrying the prose.

**An interpreter named by path is deliberately not matched.**
`/usr/bin/python3.11 -m compileall src/` is how you reproduce the floor
failure on purpose, and spelling the interpreter out is what separates the
deliberate act from the accidental one. `.venv/bin/python` and `uv run
python` pass for the same reason: they are the correct invocation. A wrapper
ahead of either changes neither half (`PL-TRMN`): `timeout 60 python3` finds
the floor on PATH as `python3` does, and `timeout 60 /usr/bin/python3.11` is
still the deliberate spelling.

**Narrow on purpose: a guarded path in the command, nothing inferred.** A
tool under `tools/` that *parses* product source has the same exposure without
naming a tree here - which is why `make check` runs every such tool under `uv
run python`, and the `Makefile` is the list - but deciding which tool reads
which tree is a list that would drift, and `CLAUDE.md` is explicit that a tool
guessing at the judgment half is worse than no tool. The deny message carries
that half as prose instead of the pattern carrying it. Two of those tools,
`doc_check.py` and `possessive_section_check.py`, also run bare in the floor
section of `.github/workflows/quality.yml`: there they name each file they
cannot parse and decline to judge it, rather than fail.

Fails open in every error path - no python3, an unreadable payload, a command
bash itself would refuse, `shell_split.py` missing from beside it - like
the gate-status guard beside it. A guard that breaks the session costs more
than the round it saves.
"""

from __future__ import annotations

import re

import hook_input
import shell_split

# Bare, and bare is the whole point: a name with no slash in it is the one
# resolved through PATH, where this container answers 3.11. `is_python` in
# `docket.shell` is the one spelling of the name, which the gate guard and
# `verify` read too (`PL-Y3TZ`, `PL-RHPK`), and it also takes a path.
# `src/anesthesia_sim/app/` sits under `src/`, so naming it again would only
# widen the pattern. The first lookbehind lets a leading `./` or an absolute
# path through while keeping `mysrc/` out. The second keeps out
# `subprojects/docket/src/` and `subprojects/docket/tests/`, which are floor
# code rather than the product trees - `subprojects/docket/pyproject.toml` is the
# file declaring 3.11 - and so the right trees to aim a bare interpreter at. A
# relative `src/` after a `cd` into that subproject is still read as the
# product tree: paths are read as written, and no `cd` is followed.
# regex: a tree path can start anywhere inside a word, and the two lookbehinds
# keep out `mysrc/` and docket's trees; a string search would need a loop over
# every place `src/` or `tests/` occurs, testing what comes before each.
GUARDED = re.compile(r"(?<![\w-])(?<!subprojects/docket/)(?:src|tests)/")
# The tree named with no slash after it - `python3 -m compileall src`,
# `python3 -m pytest tests` - is read only where it is the whole argument:
# bare, after `./`, or ending an absolute path (`PL-R5N0`). Inside a `-c`
# string the word is as likely code as a path, `print("src")` as much as
# `compile_dir("src")`, so there only the slash marks the tree. The lookbehind
# keeps the docket subproject out, as above.
# regex: one pattern names the tree as the whole word, after any path, with the
# same lookbehind as `GUARDED`, so the two cannot disagree about docket's trees.
TREE = re.compile(r"(?:.*/)?(?<!subprojects/docket/)(?:src|tests)")
# A whole-tree parse reaches both without naming either.
WHOLE_TREE = ("compileall", "py_compile")
# A tree path inside a `-c` string, read to where the path ends: at a blank, a
# quote, or the punctuation that code puts around a string (`PL-7LCY`).
# regex: it finds each tree path among code that nothing here parses, and it
# extends `GUARDED`, so a path is found by the same rule in both places.
CODE_PATH = re.compile(GUARDED.pattern + r"[^\s\x27\x22`,;()\[\]]*")
# A file that is not Python source: a last part with a suffix of letters or
# digits other than `py`, `pyi` or `pyw`. A directory, a name with no suffix and
# a glob such as `*.*` may be source, so they are read as a parse.
# regex: it reads the last suffix only where a name stands before its dot, in
# the notation of the path patterns above, which it is applied beside.
NOT_SOURCE = re.compile(r"[^/]\.(?!pyw?$|pyi$)[A-Za-z0-9]+$")

# What a redirection onto standard input hands the interpreter: a file it reads,
# or with `<<<` the text itself.
STDIN_READS = ("<", "<>", "<<<")


def bare_call_at_a_tree(command: str) -> str | None:
    """The interpreter call in `command` that aims a bare `python3` at a product tree, or None."""
    # Split the way bash splits it, by `shell_split.py` beside this file, which the
    # four Bash guards share (`PL-PVW2`). A regex would not do, because the failing
    # shape puts the path inside a quoted argument: `python3 -c "import ast;
    # ast.parse(open(\"src/a.py\").read())"` is one command with one `;` that is
    # not a separator. The splitter keeps that string whole, so the path is visible
    # and the `;` does not end the invocation. It ends a command at an unquoted
    # separator however it is spaced - `true;python3` hid the interpreter and
    # `print(1);` joined the next command to this one (`PL-GVFC`, `PL-BBV7`), and a
    # `)` glued to the `;` hid it again (`PL-63TT`). A comment and a heredoc body
    # are removed, the body being document content this repository writes about the
    # floor routinely, and the lines after its terminator are read (`PL-39LD`); a
    # `$( )` or a backquote in the body of an unquoted delimiter runs, and is read
    # (`PL-P95F`).
    cut = shell_split.segments(command)
    if cut is None:
        return None

    for segment, _ in cut:
        # A subshell, a brace group, a negation, a reserved word such as `do` or
        # `time`, an assignment or a redirection opens the command (`PL-0X0G`,
        # `PL-K9QL`), and a wrapper such as `timeout` or `env` finds the
        # interpreter it names on PATH, as the bare call does (`PL-TRMN`).
        rest = shell_split.program_words(segment)
        if not rest or "/" in rest[0] or not shell_split.is_python(rest[0]):
            continue
        arguments = rest[1:]
        kind, operand, after = shell_split.python_operand(arguments)
        # The words the interpreter parses, or hands a module or a `-c` string that
        # may. The words after a script are its `argv`, which the interpreter never
        # parses, so they are left out (`PL-CDZ8`). A `-c` string is the last word
        # before its `argv`, and the paths in it are read below.
        if kind == "file":
            read = arguments[:after]
        elif kind == "-c":
            read = arguments[: after - 1] + arguments[after:]
        elif kind == "-m":
            # A module is handed its words, and parses one only where it names a
            # directory or Python source, as a `-c` string is read below: `python3
            # -m json.tool` on an agent data file parses no product source (`PL-SMM1`).
            sources = [word for word in arguments[after:] if not NOT_SOURCE.search(word)]
            read = arguments[:after] + sources
        else:
            read = arguments
        # A redirection is no argument, since bash lifts it out wherever it
        # stands, so a guarded path the interpreter only writes to is not read. A
        # file redirected onto its standard input is the script it parses, so that
        # is read beside the arguments (`PL-K9QL`).
        read += [
            word
            for descriptor, operator, word in shell_split.redirections(segment)
            if descriptor in ("", "0") and operator in STDIN_READS
        ]
        if any(GUARDED.search(word) or TREE.fullmatch(word) for word in read):
            return " ".join(rest)
        if kind == "-c" and any(not NOT_SOURCE.search(path) for path in CODE_PATH.findall(operand)):
            return " ".join(rest)
        if kind == "-m" and operand in WHOLE_TREE and "." in arguments[after:]:
            return " ".join(rest)

    return None


REASON = (
    "A bare `python3` on PATH here is the tools interpreter, held to a 3.11 "
    "floor, and `src/` and `tests/` target the newer Python that `pyproject.toml`'s "
    "`requires-python` names. Parsing them with it reports a "
    "SyntaxError in code that is correct, in more than one module. For "
    "example:\n\n"
    "    src/anesthesia_sim/app_metadata.py\n"
    "        except OSError, subprocess.SubprocessError:\n"
    "    SyntaxError: multiple exception types must be parenthesized\n\n"
    "That is PEP 758, which 3.14 added. The type parameters PEP 695 added in "
    "3.12 fail the same way under 3.11, as in "
    "`src/anesthesia_sim/app/bookmarks.py`. Each is expected, none is a defect "
    "on `main`, and none needs investigating - `PL-JQJQ` exists because this "
    "has been re-derived from scratch more than once.\n\n"
    "Use the project interpreter instead:\n\n"
    "    uv run python -m compileall src/\n"
    "    uv run pytest tests/unit/...\n\n"
    "The same applies to a tool that reads product source without naming a tree "
    "on the command line: `make check` runs every such tool under `uv run "
    "python` for exactly that reason, and the `Makefile` is the list. "
    "`doc_check.py` and `possessive_section_check.py` also run bare in the CI "
    "floor section, where they name each file they cannot parse and decline "
    "to judge it rather than fail.\n\n"
    'Do not "fix" this by changing the interpreter on PATH. The 3.11 is a '
    "tested guarantee: `tools/`, `.claude/hooks/` and `bin/docket` must run "
    "with no virtualenv, and the bare invocation in `make check` is what "
    "caught `ruff format` rewriting `tools/doc_check.py` into 3.14-only "
    "syntax on 2026-08-31.\n\n"
    "To reproduce the floor failure on purpose, name the interpreter by path: "
    "`/usr/bin/python3.11 -m compileall src/`."
)


def decide(payload: str) -> str:
    """The refusal of a call in `payload` that parses a product tree under the floor, or ""."""
    call = hook_input.bash_call(payload)
    if call is None or bare_call_at_a_tree(call.command) is None:
        return ""
    return hook_input.deny("floor-interpreter-guard", "floor-interpreter", REASON, payload)
