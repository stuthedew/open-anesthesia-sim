"""Tests for the push-check guard, `.claude/hooks/push_check_guard.py` (`PL-PLSJ`).

The hook runs `tools/doc_check.py` and `bin/docket check` (`PL-S1BG`)
in the working tree a `git push` runs from, and denies the push while either
fails. Since `PL-3JG7` it also runs four more of
`make check`'s checks under the tree's `.venv/bin/python`. Each test builds a
scratch repository whose scripts are stubs printing a known report, and points
`CLAUDE_PROJECT_DIR` at it, so what is pinned is the hook's own rule: which
commands are pushes, which tree is checked, what a refusal shows, and that
every error path lets the push through.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from docket.gitargv import TAKES_A_WORD, subcommand_of

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "guard.sh"
#: The guard these tests run alone, through the entry point every guard shares.
GUARD = "push-check-guard"

PASS = 'print("documentation: 0 errors, 0 advisories")'
DOC_ERROR = "docs/items/PL-K7QX-a.md: cites `start.md`, which does not exist"
DOC_FAILS = (
    "import sys\n"
    'print("documentation: 1 error, 1 advisory")\n'
    'print("resident instructions: a size summary nobody needs at push time")\n'
    'print("")\n'
    'print("Errors (the documentation is wrong; fix before committing):")\n'
    f'print("  {DOC_ERROR}")\n'
    'print("")\n'
    'print("Advisories (judgment needed):")\n'
    'print("  an advisory nobody needs at push time")\n'
    "sys.exit(1)"
)
# `bin/docket` is a bash wrapper, so its stubs are bash.
STORE_PASS = 'echo "docket: 1 open, 0 errors, 0 advisories"'
STORE_ERROR = "PL-K7QX: marked ready but has no `touches`"
STORE_FAILS = (
    "cat <<'EOF'\n"
    "docket: 1 open, 1 errors, 1 advisories\n"
    "  a summary line nobody needs at push time\n"
    "\n"
    "Errors (the store is wrong; fix before committing):\n"
    f"  {STORE_ERROR}\n"
    "\n"
    "Grooming advisories (judgment needed; nothing is failing):\n"
    "  a grooming advisory nobody needs at push time\n"
    "EOF\n"
    "exit 1"
)


def _git(where: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-C", str(where), *args],
        check=True,
        capture_output=True,
    )


def _stub(tree: Path, doc: str = PASS, store: str = STORE_PASS) -> None:
    (tree / "tools").mkdir(exist_ok=True)
    (tree / "tools" / "doc_check.py").write_text(doc + "\n")
    (tree / "bin").mkdir(exist_ok=True)
    (tree / "bin" / "docket").write_text(store + "\n")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    tree = tmp_path / "project"
    tree.mkdir()
    _git(tree, "init", "-q")
    _stub(tree)
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "init")
    # The default base `docket.vcs` names for the store check, as a clone has it.
    _git(tree, "update-ref", "refs/remotes/origin/main", "HEAD")
    return tree


def _output(command: str, *, cwd: Path, project: Path) -> dict[str, str] | None:
    """The hook's `hookSpecificOutput` for one Bash call, or `None` if it printed nothing."""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)})
    result = subprocess.run(
        ["bash", str(HOOK), GUARD],
        input=payload,
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None
    return json.loads(result.stdout)["hookSpecificOutput"]


def _decision(command: str, *, cwd: Path, project: Path) -> dict[str, str] | None:
    """The hook's refusal for one Bash call, or `None` if it let the call through."""
    output = _output(command, cwd=cwd, project=project)
    return output if output is not None and "permissionDecision" in output else None


def test_a_push_whose_doc_check_fails_is_refused(project: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    decision = _decision("git push -u origin claude/x", cwd=project, project=project)
    assert decision is not None
    assert decision["permissionDecision"] == "deny"
    reason = decision["permissionDecisionReason"]
    # The re-run names the check as the guard ran it, without the digest it only sizes.
    assert (
        "`doc_check` failed (`python3 tools/doc_check.py check --no-digest` re-runs it)" in reason
    )
    assert DOC_ERROR in reason
    # The bypass is offered for the one push CI never sees, and it leaves the
    # pre-push hook's screens to run (`PL-5R11`).
    assert "PUSH_CHECKS=skip git push -u origin <branch>" in reason
    assert "--no-verify" not in reason


def test_a_push_whose_store_check_fails_is_refused(project: Path) -> None:
    _stub(project, store=STORE_FAILS)
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    # The re-run is `make check`'s own store check, reading the base without a fetch.
    assert "`docket check` failed (`bin/docket check --no-fetch` re-runs it)" in reason
    assert STORE_ERROR in reason
    assert "a summary line nobody needs at push time" not in reason
    assert "a grooming advisory nobody needs at push time" not in reason
    assert "doc_check" not in reason


#: A push behind each option git reads as its own that takes the next word, the
#: value as a session might write it.
OWN_OPTIONS = (
    ("-C", "."),
    ("-c", "push.default=current"),
    ("--config-env", "core.editor=EDITOR"),
    ("--namespace", "ns"),
    ("--attr-source", "HEAD"),
)
#: The two that point git at a tree the guard does not follow, so a push behind
#: either goes out unchecked, as the hook's header says.
NOT_FOLLOWED = frozenset(("--git-dir", "--work-tree"))


def test_every_option_git_reads_with_a_word_has_a_case_here() -> None:
    assert {option for option, _ in OWN_OPTIONS} | NOT_FOLLOWED == TAKES_A_WORD


@pytest.mark.parametrize(("option", "value"), OWN_OPTIONS)
def test_git_own_options_read_as_vcs_reads_them(project: Path, option: str, value: str) -> None:
    """`PL-ZXCN`: the guard finds the command past the table `docket.vcs` reads, `docket.gitargv`.

    The guard held its own copy, of which `vcs.subcommand_of` read two entries,
    so `git --git-dir /x/.git log` was `log` here and `/x/.git` in docket.
    """
    args = [option, value, "push"]
    assert subcommand_of(args) == "push"
    _stub(project, doc=DOC_FAILS)
    decision = _decision(shlex.join(["git", *args]), cwd=project, project=project)
    assert decision is not None, args
    assert decision["permissionDecision"] == "deny"


def test_a_tree_whose_path_holds_a_carriage_return_is_checked(tmp_path: Path) -> None:
    """`PL-ZXCN`: what git prints is decoded as written, as `docket.vcs` decodes it.

    Read in text mode, `rev-parse --show-toplevel` turned the `\\r` into a
    line end, the tree it named held no checks, and the push went out unchecked.
    """
    tree = tmp_path / "pro\rject"
    tree.mkdir()
    _git(tree, "init", "-q")
    _stub(tree, doc=DOC_FAILS)
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "init")
    assert _decision("git push", cwd=tree, project=tree) is not None


def test_a_push_every_check_passes_goes_through(project: Path) -> None:
    assert _decision("git push -u origin claude/x", cwd=project, project=project) is None


def test_a_push_it_lets_through_names_the_pull_request_skill(project: Path) -> None:
    """`PL-S2NL`: the pull request procedure applies from a push, so its pointer arrives then.

    The note is context beside the push's result, never a decision, so the
    push goes ahead. A push that sends nothing gets no note.
    """
    output = _output("git push -u origin claude/x", cwd=project, project=project)
    assert output is not None
    assert "permissionDecision" not in output
    assert ".claude/skills/pull-request/SKILL.md" in output["additionalContext"]
    assert "`bin/docket arm`" in output["additionalContext"]
    assert _output("git push --dry-run", cwd=project, project=project) is None


def test_a_refusal_names_uncommitted_work_the_checks_read(project: Path) -> None:
    # The commit passes and an uncommitted edit fails, so the refusal says what
    # it read and how to settle which tree is meant (`PL-GR0L`).
    _stub(project, doc=DOC_FAILS)
    (project / "untracked.md").write_text("new\n")
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert "the tree it sends" not in reason
    assert (
        "`doc_check` read the working tree, and `git status --short` lists 2 paths "
        "there with uncommitted changes"
    ) in reason
    assert "git stash --include-untracked" in reason


def test_a_refusal_blames_no_uncommitted_work_in_a_clean_tree(project: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", "fails")
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    assert "uncommitted" not in decision["permissionDecisionReason"]


PUSHES = (
    "git push",
    "git push origin HEAD",
    "git push -uf origin claude/x",
    "timeout 60 git push -u origin claude/x",
    "git add -A && git commit -m x && git push",
    "(git push origin claude/x)",
    "git -c push.default=current push",
    # A value that looks like a refspec or a flag is still only a value.
    "git push -o :x origin claude/x",
    "git push --push-option -n origin claude/x",
    "git push --repo=origin",
)


@pytest.mark.parametrize("command", PUSHES)
def test_every_push_that_sends_is_checked(project: Path, command: str) -> None:
    _stub(project, doc=DOC_FAILS)
    decision = _decision(command, cwd=project, project=project)
    assert decision is not None, command
    assert decision["permissionDecision"] == "deny"


def test_a_push_after_a_here_document_its_substitution_closes_is_checked(project: Path) -> None:
    """A body ends at a line opening with its delimiter that the `$( )`'s `)` goes on (`PL-QSN5`).

    Bash 5.2.21 ends the body at `EOF)`, warns that the here-document was
    delimited by end-of-file, and commits and pushes; read to the end of the
    input, the body hid the push.
    """
    _stub(project, doc=DOC_FAILS)
    command = "git commit -m \"$(cat <<'EOF'\nPL-K7QX: a message\nEOF)\" && git push -u origin HEAD"
    decision = _decision(command, cwd=project, project=project)
    assert decision is not None
    assert decision["permissionDecision"] == "deny"


NOT_SENDING = (
    'git commit -m "note: git push later"',
    "echo git push",
    "cat <<'EOF'\ngit push origin claude/x\nEOF",
    "# git push\ngit status",
    "git stash push -m wip",
    "git log --grep push",
    "git push --delete origin claude/x",
    "git push origin --delete claude/x",
    "git push -d origin claude/x",
    "git push origin :claude/x",
    "git push origin -- :claude/x",
    "git push --dry-run origin claude/x",
    "git push -n origin claude/x",
    "PUSH_CHECKS=skip git push -u origin claude/x",
    "cd . && PUSH_CHECKS=skip git push -u origin claude/x",
)


@pytest.mark.parametrize("command", NOT_SENDING)
def test_a_call_that_sends_nothing_is_untouched(project: Path, command: str) -> None:
    _stub(project, doc=DOC_FAILS)
    assert _decision(command, cwd=project, project=project) is None, command


def test_the_refusal_shows_the_summary_and_the_errors_alone(project: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert "documentation: 1 error, 1 advisory" in reason
    assert DOC_ERROR in reason
    assert "a size summary nobody needs at push time" not in reason
    assert "an advisory nobody needs at push time" not in reason


def test_a_long_report_is_cut(project: Path) -> None:
    lines = "\n".join(f'print("  error {n}")' for n in range(100))
    _stub(project, doc=f"import sys\n{lines}\nsys.exit(1)")
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert "error 39" in reason
    assert "error 40" not in reason
    assert "60 more lines cut" in reason


@pytest.mark.parametrize(
    "doc",
    ['raise RuntimeError("the check itself broke")', "import sys\nsys.exit(2)"],
    ids=["traceback", "other-exit"],
)
def test_a_check_that_breaks_lets_the_push_through(project: Path, doc: str) -> None:
    _stub(project, doc=doc)
    assert _decision("git push", cwd=project, project=project) is None


def test_a_push_in_another_repository_is_not_checked(project: Path, tmp_path: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q")
    _stub(other, doc=DOC_FAILS)
    assert _decision("git push", cwd=other, project=project) is None
    assert _decision(f"git -C {other} push", cwd=project, project=project) is None
    assert _decision(f"cd {other} && git push", cwd=project, project=project) is None


def test_a_push_moved_into_the_project_is_checked(project: Path, tmp_path: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    assert _decision(f"cd {project} && git push", cwd=tmp_path, project=project) is not None
    assert _decision(f"git -C {project} push", cwd=tmp_path, project=project) is not None


def test_a_directory_the_shell_builds_is_not_followed(project: Path) -> None:
    _stub(project, doc=DOC_FAILS)
    assert _decision('cd "$WORKTREE" && git push', cwd=project, project=project) is None


def test_a_linked_worktree_is_checked_from_its_own_tree(project: Path, tmp_path: Path) -> None:
    worktree = tmp_path / "worktree"
    _git(project, "worktree", "add", "-q", "--detach", str(worktree))
    _stub(worktree, doc=DOC_FAILS)
    # The project's own tree passes; the worktree's fails, and is the one pushed.
    assert _decision("git push", cwd=project, project=project) is None
    assert _decision("git push", cwd=worktree, project=project) is not None


# --- the checks run under the project's interpreter (`PL-3JG7`) --------------

# Each check the hook runs under the tree's `.venv/bin/python`, the file it runs,
# and the command a refusal names to re-run it. `PL-2D1S` counted 22 red runs on
# session branches behind these four between 2026-09-21 and 2026-10-25.
PROJECT_CHECKS = (
    (
        "workflow_paths_check",
        "tools/workflow_paths_check.py",
        ".venv/bin/python tools/workflow_paths_check.py",
    ),
    ("fixture_id_check", "tools/fixture_id_check.py", ".venv/bin/python tools/fixture_id_check.py"),
    (
        "type_ignore_check",
        "tools/type_ignore_check.py",
        ".venv/bin/python tools/type_ignore_check.py",
    ),
    (
        "line-split tests",
        "tests/unit/test_line_splits.py",
        ".venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_line_splits.py",
    ),
)
PROJECT_ERROR = "tests/unit/test_new.py is in neither workflow_paths nor the product's tests"


def _interpreter(tree: Path) -> None:
    """Give `tree` a `.venv/bin/python` that runs this test's own interpreter.

    It is a wrapper rather than a symlink. Python looks for a virtual
    environment's `pyvenv.cfg` beside the path that started it, so a symlink
    would start without this environment's pytest.
    """
    python = tree / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n')
    python.chmod(0o755)


def _project_stub(tree: Path, failing: str | None = None) -> None:
    """Give `tree` each check run under the project interpreter, all passing except `failing`."""
    for name, script, _ in PROJECT_CHECKS:
        path = tree / script
        path.parent.mkdir(parents=True, exist_ok=True)
        fails = name == failing
        if script.startswith("tests/"):
            body = f"def test_the_rule():\n    assert {not fails}, {PROJECT_ERROR!r}\n"
        elif fails:
            body = f"import sys\nprint({PROJECT_ERROR!r})\nsys.exit(1)\n"
        else:
            body = 'print("the check passed")\n'
        path.write_text(body)


@pytest.mark.parametrize(
    ("name", "script", "rerun"), PROJECT_CHECKS, ids=[name for name, _, _ in PROJECT_CHECKS]
)
def test_a_push_whose_project_interpreter_check_fails_is_refused(
    project: Path, name: str, script: str, rerun: str
) -> None:
    _interpreter(project)
    _project_stub(project, failing=name)
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert f"`{name}` failed (`{rerun}` re-runs it)" in reason
    assert PROJECT_ERROR in reason
    assert "doc_check" not in reason


def test_a_push_every_project_interpreter_check_passes_goes_through(project: Path) -> None:
    _interpreter(project)
    _project_stub(project)
    assert _decision("git push", cwd=project, project=project) is None


def test_a_tree_without_the_project_interpreter_skips_only_those_checks(project: Path) -> None:
    """With no `.venv/bin/python`, the four are skipped and the other three still decide."""
    _project_stub(project, failing="type_ignore_check")
    assert _decision("git push", cwd=project, project=project) is None
    _stub(project, doc=DOC_FAILS)
    decision = _decision("git push", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert "`doc_check` failed" in reason
    assert "type_ignore_check" not in reason


def test_a_push_after_a_long_heredoc_is_still_judged(project: Path) -> None:
    """`PL-B5K1`: a payload past Linux's 128 KiB limit on one environment variable is judged.

    The payload once reached Python in an environment variable, which Linux
    refuses past that length, so the push ran with no check at all. It now
    arrives on standard input, and the push gets its refusal.
    """
    _stub(project, doc=DOC_FAILS)
    heredoc = "cat > /tmp/long.txt <<'EOF'\n" + "x" * 140_000 + "\nEOF\n"
    command = heredoc + "git push -u origin claude/x"
    assert len(json.dumps({"tool_input": {"command": command}})) > 128 * 1024
    decision = _decision(command, cwd=project, project=project)
    assert decision is not None
    assert decision["permissionDecision"] == "deny"
    assert DOC_ERROR in decision["permissionDecisionReason"]


def test_a_check_killed_at_the_deadline_is_named(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-DST3`: a check stopped at the limit neither passed nor failed, so the note says so.

    The push still goes, since the guard cannot tell what the check would have
    found. Before, it went with only the skill note, which read as a pass.
    """
    _stub(project, doc="import time\ntime.sleep(30)")
    monkeypatch.setenv("PUSH_CHECK_GUARD_DEADLINE", "2")
    output = _output("git push -u origin claude/x", cwd=project, project=project)
    assert output is not None
    assert "permissionDecision" not in output
    note = output["additionalContext"]
    assert "this push was not checked against them: `doc_check` (stopped at the 2-second" in note
    assert ".claude/skills/pull-request/SKILL.md" in note


def test_a_check_that_finished_behind_a_slow_one_keeps_its_answer(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-52VK`: one check stopped at the limit does not discard the answers of the others.

    The guard reads its checks in order, the slowest first. Before, every check
    after one that used up the limit was reported as stopped too, though it had
    finished long before, and a push that the store check refuses went out.
    """
    monkeypatch.setenv("PUSH_CHECK_GUARD_DEADLINE", "2")
    _stub(project, doc="import time\ntime.sleep(30)", store=STORE_FAILS)
    decision = _decision("git push -u origin claude/x", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert STORE_ERROR in reason
    assert "not checked against them: `doc_check` (stopped at the 2-second limit). Run" in reason

    _stub(project, doc="import time\ntime.sleep(30)", store=STORE_PASS)
    output = _output("git push -u origin claude/x", cwd=project, project=project)
    assert output is not None
    assert "permissionDecision" not in output
    note = output["additionalContext"]
    assert "not checked against them: `doc_check` (stopped at the 2-second limit). Run" in note


def test_a_check_with_a_long_report_finishes_behind_a_slow_one(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A report larger than a pipe holds does not stall its check until the guard reads it.

    A Linux pipe holds 65,536 bytes, and a program that writes more waits for a
    reader. The guard reads nothing from the second check while it waits for
    the first (`PL-52VK`).
    """
    monkeypatch.setenv("PUSH_CHECK_GUARD_DEADLINE", "2")
    long_report = "head -c 200000 /dev/zero | tr '\\0' 'x'\n" + STORE_FAILS
    _stub(project, doc="import time\ntime.sleep(30)", store=long_report)
    decision = _decision("git push -u origin claude/x", cwd=project, project=project)
    assert decision is not None
    assert STORE_ERROR in decision["permissionDecisionReason"]


def test_a_check_that_crashes_is_named(project: Path) -> None:
    """A check that dies with a traceback gave no answer either, and the note names its error."""
    _stub(project, doc="raise RuntimeError('boom')")
    output = _output("git push -u origin claude/x", cwd=project, project=project)
    assert output is not None
    assert "permissionDecision" not in output
    assert "`doc_check` (exited 1: RuntimeError: boom)" in output["additionalContext"]


def test_a_refusal_also_names_a_check_that_gave_no_answer(project: Path) -> None:
    _stub(project, doc="raise RuntimeError('boom')", store=STORE_FAILS)
    decision = _decision("git push -u origin claude/x", cwd=project, project=project)
    assert decision is not None
    reason = decision["permissionDecisionReason"]
    assert STORE_ERROR in reason
    assert "`doc_check` (exited 1: RuntimeError: boom)" in reason


@pytest.mark.parametrize(
    "command",
    (
        "git push --no-verify -u origin claude/x",
        "PUSH_CHECKS=skip git push --no-verify -u origin claude/x",
        "git push --verify --no-verify",
        "git status && git push --no-verify",
    ),
)
def test_a_push_that_skips_the_pre_push_hook_is_refused(project: Path, command: str) -> None:
    """`--no-verify` skips the hook's deletion refusal and email screen, so it is refused.

    `PL-5R11`.

    The checks pass here, so the refusal is for the flag alone.
    """
    _stub(project)
    decision = _decision(command, cwd=project, project=project)
    assert decision is not None, command
    assert decision["permissionDecision"] == "deny"
    reason = decision["permissionDecisionReason"]
    assert "`--no-verify` skips the `pre-push` git hook" in reason
    assert "PUSH_CHECKS=skip git push -u origin <branch>" in reason


@pytest.mark.parametrize(
    "command",
    (
        "git push --no-verify --verify -u origin claude/x",
        "git push origin -- --no-verify",
        "env PUSH_CHECKS=skip git push -u origin claude/x",
        "export PUSH_CHECKS=skip; git push -u origin claude/x",
    ),
)
def test_a_push_that_runs_the_hook_without_the_exemption_is_checked(
    project: Path, command: str
) -> None:
    """A push that runs the hook, or spells the exemption otherwise, is checked as any other."""
    _stub(project, doc=DOC_FAILS)
    decision = _decision(command, cwd=project, project=project)
    assert decision is not None, command
    assert "`doc_check` failed" in decision["permissionDecisionReason"]
