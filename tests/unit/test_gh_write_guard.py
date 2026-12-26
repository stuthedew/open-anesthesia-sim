"""Tests for `.claude/hooks/gh_write_guard.py`, which keeps `gh` in Bash to screened calls.

The MCP email guard never saw a pull request body published through `gh` in
Bash (`PL-3986`). These tests check that the hook refuses the three `gh`
spellings that `PL-3986` names, but lets through the search for which the
harness gives a session `gh`. Since the GitHub MCP tools were retired, a `gh
api` write to this repository's pull requests goes through once every word
and file it sends has been screened for an email address (`PL-WBL6`), so the
tests check both sides of each condition the hook sets. They also check that
the hook is wired on Bash calls and that it refuses, and admits, from its own
script.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import gh_write_guard
import guard as entry_point
import pytest

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / ".claude" / "hooks" / "guard.sh"
#: The guard's own name, which selects it alone in `guard.sh`.
GUARD = "gh-write-guard"


def _payload(command: str) -> str:
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


def _verdict(command: str) -> str | None:
    return gh_write_guard.judge(_payload(command))


#: The repository the tests stand in for, so no test asks git which one this is.
SLUG = "owner/name"

#: A person's address, made here so this file's text holds none.
PERSON = "a.person" + "@" + "clinic.org"


@pytest.fixture(autouse=True)
def _repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gh_write_guard, "repository", lambda: SLUG)


#: Each `gh` call that changes GitHub, and each one this hook cannot show only
#: reads. The first three are `PL-3986`'s.
WRITES = (
    "gh pr merge 1991 --squash",
    "gh api -X PUT repos/stuthedew/open-anesthesia-sim/pulls/1991/merge",
    "gh pr create --title t --body 'Asked by someone.'",
    "gh pr edit 1991 --body b",
    "gh pr comment 1991 -b b",
    "gh pr review 1991 --approve",
    "gh issue create -t t -b b",
    "gh release create v1",
    "gh gist create notes.md",
    "gh api repos/o/r/issues -f title=t",
    "gh api repos/o/r/issues --input body.json",
    "gh api --method=PATCH repos/o/r/pulls/1",
    "gh api -XDELETE repos/o/r/git/refs/heads/x",
    "gh api graphql -f query='mutation { x }'",
    "gh api -X $METHOD repos/o/r",
    "gh $COMMAND list",
    "gh -R o/r pr list",
    "gh pr",
    "echo 1991 | xargs gh pr merge",
    "echo -X PUT | xargs gh api repos/o/r/pulls/1/merge",
    "timeout 60 gh pr merge 1991",
    "/usr/local/bin/gh pr merge 1991",
    "cd /tmp && gh pr merge 1991",
    "echo $(gh pr merge 1991)",
)


@pytest.mark.parametrize("command", WRITES)
def test_a_gh_call_that_could_write_is_refused(command: str) -> None:
    refusal = _verdict(command)

    assert refusal is not None, command
    decision = json.loads(refusal)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "PL-WBL6" in decision["permissionDecisionReason"]


#: Each `gh` call that only reads, the search the harness gives first.
READS = (
    "gh api -X GET search/code -f q='expiry' --paginate",
    "gh api -X GET search/issues -f q='repo:o/r is:pr'",
    "gh api --method GET search/commits -F q=x",
    "gh api repos/o/r/pulls",
    "gh api user -q .login",
    "gh api -i -H 'Accept: application/json' repos/o/r",
    "gh search code expiry",
    "gh pr view 1991 --json state",
    "gh pr list --state open",
    "gh pr checks 1991",
    "gh run list -L 5",
    "gh auth status",
    "gh --version",
    "gh pr merge --help",
    "gh",
    "git log --oneline | head",
    "echo gh pr merge",
    "cat <<'EOF'\ngh pr merge 1\nEOF",
)


@pytest.mark.parametrize("command", READS)
def test_a_read_or_a_call_that_runs_no_gh_is_let_through(command: str) -> None:
    assert _verdict(command) is None, command


def test_the_refusal_names_each_call_it_refused() -> None:
    reason = json.loads(_verdict("gh pr view 1 && gh pr merge 1") or "{}")["hookSpecificOutput"][
        "permissionDecisionReason"
    ]

    assert "`gh pr merge 1`" in reason
    assert "`gh pr view 1`" not in reason


@pytest.mark.parametrize(("command", "refused"), [("gh pr merge 1", True), ("git status", False)])
def test_a_call_the_hook_cannot_read_is_refused_only_where_it_names_gh(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: str, refused: bool
) -> None:
    """A guard that breaks must not let a `gh` write through unread, nor block every other call."""

    def broken(payload: str) -> str | None:
        raise RuntimeError("reader broke")

    monkeypatch.setattr(gh_write_guard, "judge", broken)
    monkeypatch.setattr(sys, "stdin", io.StringIO(_payload(command)))

    assert entry_point.main([GUARD]) == 0
    decided = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert ("permissionDecision" in decided) is refused
    said = decided.get("permissionDecisionReason") or decided["additionalContext"]
    assert "reader broke" in said


@pytest.mark.parametrize(
    ("command", "names"),
    [("gh pr merge 1", True), ("x=1; /usr/local/bin/gh api", True), ("git log ghost", False)],
)
def test_names_gh_reads_words_and_paths(command: str, names: bool) -> None:
    assert gh_write_guard.names_gh(command) is names


def test_the_hook_is_wired_on_bash_and_refuses_from_its_script() -> None:
    settings = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))
    wired = {
        hook["command"]: entry["matcher"]
        for entry in settings["hooks"]["PreToolUse"]
        for hook in entry["hooks"]
    }
    assert wired['bash "$CLAUDE_PROJECT_DIR/.claude/hooks/guard.sh" pre-bash'] == "Bash"
    assert GUARD in {guard.name for guard in entry_point.GROUPS["pre-bash"]}

    ran = subprocess.run(
        ["bash", str(HOOK), GUARD],
        input=_payload("gh pr merge 1991"),
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    assert json.loads(ran.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_the_script_lets_a_read_through() -> None:
    """Run as Claude Code runs it, with only its own directory on the path, a read passes.

    A reader that fails to load would refuse every `gh` call as unjudged, and
    the refusal test above would still pass.
    """
    ran = subprocess.run(
        ["bash", str(HOOK), GUARD],
        input=_payload("gh pr view 1991"),
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    assert ran.stdout == ""


#: Each `gh api` write to this repository's pull requests that the screen lets through.
ADMITTED = (
    "gh api -X PATCH repos/owner/name/pulls/7 -f title='PL-K7QX: plain title'",
    "gh api -X PUT repos/owner/name/pulls/7/merge -f merge_method=squash "
    "-f commit_message='Co-authored-by: Claude <noreply@anthropic.com>'",
    "gh api -X POST repos/Owner/Name/pulls/7/ccr/ready_for_review",
    "gh api -X PUT /repos/owner/name/pulls/7/update-branch -f expected_head_sha=abc",
    "gh api -X PUT repos/owner/name/pulls/7/ccr/auto_merge -f merge_method=squash",
    "gh api repos/owner/name/pulls -f title=t -f head=b -f base=main",
)


@pytest.mark.parametrize("command", ADMITTED)
def test_a_screened_write_to_this_repositorys_pull_requests_goes_through(command: str) -> None:
    assert _verdict(command) is None, command


#: Each `gh api` write the screen refuses, with words that its refusal must name.
REFUSED = (
    ("gh api -X PATCH repos/owner/name/issues/7 -f title=t", "not under"),
    ("gh api -X DELETE repos/owner/name/git/refs/heads/x", "not under"),
    ("gh api -X PUT repos/owner/other/pulls/7/merge", "not under"),
    ("gh api -X PUT repos/owner/name/pulls/../../issues/7", "not under"),
    ("gh api -X PUT repos/owner/name/pulls%2F..%2Fissues/7", "not under"),
    ("gh api -X PATCH repos/owner/name -f description=d", "not under"),
    (f"gh api -X PATCH repos/owner/name/pulls/7 -f body='from {PERSON}'", PERSON),
    ('gh api -X PATCH repos/owner/name/pulls/7 -f body="$(cat body.md)"', "expands"),
    ("gh api -X PATCH repos/owner/name/pulls/7 -F body=@body.md", "absolute"),
    ("gh api -X PATCH repos/owner/name/pulls/7 -F body=@-", "absolute"),
    ("gh api -X PATCH repos/owner/name/pulls/7 --input -", "absolute"),
    ("gh api -X PATCH repos/owner/name/pulls/7 -F body=@/no/such/file", "could not read"),
    ("echo 7 | xargs gh api -X PUT repos/owner/name/pulls/7/merge", "only a `gh api` write"),
)


@pytest.mark.parametrize(("command", "named"), REFUSED)
def test_an_unscreened_write_is_refused_with_its_reason(command: str, named: str) -> None:
    refusal = _verdict(command)

    assert refusal is not None, command
    assert named in json.loads(refusal)["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize(
    ("option", "text", "admitted"),
    [
        ("-F body=@{path}", "A plain body.", True),
        ("-F body=@{path}", f"Asked by {PERSON}.", False),
        ("--input {path}", '{"commit_message": "Plain."}', True),
        ("--input {path}", f'{{"commit_message": "From {PERSON}."}}', False),
    ],
)
def test_a_file_the_write_sends_is_screened(
    tmp_path: Path, option: str, text: str, admitted: bool
) -> None:
    sent = tmp_path / "body.md"
    sent.write_text(text, encoding="utf-8")
    command = f"gh api -X PATCH repos/owner/name/pulls/7 {option.format(path=sent)}"

    assert (_verdict(command) is None) is admitted


def test_a_write_is_refused_where_git_cannot_name_the_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gh_write_guard, "repository", lambda: None)

    refusal = _verdict("gh api -X POST repos/owner/name/pulls/7/ccr/ready_for_review")

    assert refusal is not None
    assert "could not name" in json.loads(refusal)["hookSpecificOutput"]["permissionDecisionReason"]


def test_the_script_lets_a_screened_write_through() -> None:
    """Run as Claude Code runs it, a screened write to this checkout's repository passes.

    The write path imports `open_pull_requests` and `email_screen`, which a
    read never loads. Where either fails to load, the guard refuses every
    `gh` call it could not judge, and only this test would show it. In a
    clone whose `origin` is not on GitHub, the script refuses the write and
    says that git could not name the repository, which also needs both
    imports.
    """
    import open_pull_requests

    slug = open_pull_requests.repo_slug()
    ran = subprocess.run(
        ["bash", str(HOOK), GUARD],
        input=_payload(f"gh api -X POST repos/{slug or SLUG}/pulls/1/ccr/ready_for_review"),
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    if slug is None:
        assert "could not name" in ran.stdout
    else:
        assert ran.stdout == ""


def _note(command: str) -> str | None:
    """Return the note that the hook adds beside `command`, or `None` where it adds none."""

    output = gh_write_guard.decide(_payload(command))
    if not output:
        return None
    fields = json.loads(output)["hookSpecificOutput"]
    assert "permissionDecision" not in fields, command
    note = fields["additionalContext"]
    assert isinstance(note, str)
    return note


@pytest.mark.parametrize(
    "command",
    [
        "gh api repos/owner/name/pulls -f title=t -f head=b -f base=main",
        "gh api -X PATCH repos/owner/name/pulls/7 -f title='PL-K7QX: plain title'",
        "git push -q origin b && gh api -X PATCH repos/owner/name/pulls/7 --raw-field=body=b",
    ],
    ids=["create", "edit the title", "edit the body after a push"],
)
def test_a_write_that_sends_a_title_or_a_body_is_told_to_read_it_back(command: str) -> None:
    assert _note(command) == gh_write_guard.GH_API_READ_BACK_NOTE


@pytest.mark.parametrize(
    ("write", "published"),
    [
        ("-X PATCH repos/owner/name/pulls/7", "repos/owner/name/pulls/7"),
        ("-X POST repos/owner/name/pulls", "repos/owner/name/pulls/<the new number>"),
    ],
    ids=["an edit", "a create"],
)
def test_a_body_sent_from_a_file_gets_the_command_that_compares_it(
    tmp_path: Path, write: str, published: str
) -> None:
    """The other field sent from a file is not the one the command compares (`PL-NRPG`)."""
    title, sent = tmp_path / "title.txt", tmp_path / "body.md"
    title.write_text("A title", encoding="utf-8")
    sent.write_text("A plain body.", encoding="utf-8")

    note = _note(f"gh api {write} -F title=@{title} -F body=@{sent}")

    assert note is not None
    assert note.startswith(gh_write_guard.GH_API_READ_BACK_NOTE)
    assert f"`gh api {published} --jq .body | diff {sent} -`" in note


@pytest.mark.parametrize(
    ("text", "noted"),
    [
        ('{"title": "t", "body": "b"}', True),
        ('{"commit_message": "Plain."}', False),
        ("not JSON", False),
    ],
)
def test_an_input_file_is_noted_by_the_fields_it_holds(
    tmp_path: Path, text: str, noted: bool
) -> None:
    sent = tmp_path / "request.json"
    sent.write_text(text, encoding="utf-8")

    assert (_note(f"gh api -X PATCH repos/owner/name/pulls/7 --input {sent}") is not None) is noted


@pytest.mark.parametrize(
    "command",
    [
        "gh api -X PUT repos/owner/name/pulls/7/ccr/auto_merge -f merge_method=squash",
        "gh api -X PUT repos/owner/name/pulls/7/merge -f commit_title=t -f commit_message=m",
        "gh api -X POST repos/owner/name/pulls/7/ccr/ready_for_review",
        "gh api repos/owner/name/pulls/7 --jq '.title, .body'",
        "gh api -X POST repos/owner/name/pulls/7/reviews -f body=b -f event=COMMENT",
        "gh api -X POST repos/owner/name/pulls/7/comments -f body=b -f path=p -F line=1",
        "echo title=t body=b",
    ],
    ids=["arm", "merge", "ready", "a read of the title", "a review", "a review comment", "no gh"],
)
def test_a_call_that_sends_neither_field_gets_no_note(command: str) -> None:
    assert _note(command) is None


def test_a_refused_write_gets_the_refusal_and_not_the_note() -> None:
    output = gh_write_guard.decide(_payload("gh api -X PATCH repos/owner/name/issues/7 -f title=t"))

    fields = json.loads(output)["hookSpecificOutput"]
    assert fields["permissionDecision"] == "deny"
    assert gh_write_guard.GH_API_READ_BACK_NOTE not in output


def test_the_script_adds_the_read_back_note() -> None:
    """Run as Claude Code runs it, a let-through write that sends a title carries the note.

    `guard.py` merges each guard's note into the hook's output, so this shows
    that the note survives that merge as well as `decide`. In a clone whose
    `origin` is not on GitHub, the script refuses the write instead, and says
    that git could not name the repository.
    """
    import open_pull_requests

    slug = open_pull_requests.repo_slug()
    ran = subprocess.run(
        ["bash", str(HOOK), GUARD],
        input=_payload(f"gh api -X PATCH repos/{slug or SLUG}/pulls/1 -f title=t"),
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    if slug is None:
        assert "could not name" in ran.stdout
    else:
        assert gh_write_guard.GH_API_READ_BACK_NOTE in ran.stdout
