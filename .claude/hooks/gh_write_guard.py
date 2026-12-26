"""PreToolUse hook on Bash: let a `gh` call change GitHub only where its text was screened.

**Why** (`PL-3986`, `PL-1ZZ0`). `gh` is installed in the cloud container with
`GH_TOKEN` set, so `gh pr create --body` and `gh api` can publish text that
the MCP email guard never screens. Teaching this hook every `gh` command would
add one more reader of a grammar GitHub owns and extends, which is how the
guards came to judge a request by its spelling. So this hook refuses each
`gh` call it cannot show to be a read, with one exception below.

**The one write it lets through** (`PL-WBL6`). The harness retired the GitHub
MCP tools for this organization and gave sessions `gh api` with REST as the
route to GitHub. Without a write route, no session could retitle, mark ready,
arm or merge a pull request. So a `gh api` write goes through when all of
these hold:

1. Its endpoint is this repository's pull requests, `repos/<owner>/<name>/pulls`,
   or a path under it. `open_pull_requests.repo_slug` names the repository.
   Anything else, such as an issue, a comment on one, a ref or a release, is
   still refused.
2. No word of the call is one the shell expands, so the words this hook reads
   are the words `gh` sends.
3. Each file it sends, by `-F key=@path` or `--input path`, is named by an
   absolute path that this hook can read. Standard input is refused.
4. `tools/email_screen.py`'s `addresses` finds no address in its words or in
   those files.

The call is refused where any of them fails, and the refusal says which.

**A write it lets through that sends a title or a body gets a note**
(`PL-NGFW`). GitHub can rewrite a pull request's title or body and still
return success, so the note tells the session to read both back and compare
them with what it sent. Where the body is sent from a file, the note gives the
command that compares the two, ready to run (`PL-NRPG`).
`.claude/skills/pull-request/SKILL.md` § "Read the published body back" has the
cases. A merge's `commit_title` and
`commit_message`, and a call that sends neither field, get no note.

**It warns early, and GitHub is what refuses a merge or a forced update**
(`PL-39Y1`). `main`'s branch protection and the repository's rulesets refuse
those where they land, whichever client sends them, and
`tools/github_refusals_check.py` fails CI where one of those rules is missing.

**What a read is.** `READS` names each `gh` command that only reads GitHub,
or only writes to this machine, as `gh pr checkout` does. `gh api` is a read
when its method is GET or HEAD and its endpoint is not `graphql`. As `gh`
2.89.0 decides, a call with no `--method` is a GET unless it sends a field or
an input file, which makes it a POST. Anything else is refused: another
command, an action the table does not name, an option ahead of the command,
and a method or command the shell builds from a variable. Under `xargs`,
which adds words this hook cannot see, a `gh api` call is refused too. A
`--help` or `-h` anywhere is a read, since `gh` then prints help and sends
nothing.

**Every `gh` the shell runs is read**, wherever `shell_split.commands` finds
one: after `&&`, in a pipe or a subshell, inside `$( )`, behind a wrapper such
as `timeout` or `env`, and named by its path.

**Fails closed on `gh`, unlike the Bash guards that read a command's words.**
Where `judge` cannot judge a call, because it raised an error or ran past its
deadline, `guard.py` asks `unjudged`, which refuses the call only if one of
its words is `gh` or ends in `/gh` (`PL-9KSJ`). A broken guard then costs a
`gh` call a retry, and lets nothing through to GitHub unread. Where this
module itself will not load, or `python3` will not start, the call goes
through with a note that nothing checked it, as it did before `guard.py`.

**What goes unread.** `gh` named through a variable, an alias or a function;
`gh` run by a script, by `bash -c` or by a wrapper `shell_split.py` does not
read; and any other client that carries the token, such as `curl` with
`$GH_TOKEN` or Python's `urllib`. Each is a known gap, recorded here rather
than read, because none is a spelling of `gh` a session writes by accident.
GitHub's rules refuse a merge past the checks, a forced update and a moved
release tag from any of them. Text published that way is screened by nothing,
since GitHub has no rule that reads a body.

Standard library only, beside the shell reader the Bash guards share.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path
from typing import NamedTuple

import hook_input

#: The guard's name in the refusal log.
GH_GUARD = "gh-write-guard"

#: Each `gh` command that only reads, with the actions of it that only read.
#: `None` means every action is a read. Read from `gh help` in gh 2.89.0 on
#: 2026-11-03: `pr checkout`, `repo clone` and each `download` write only to
#: this machine.
READS: dict[str, frozenset[str] | None] = {
    "search": None,
    "status": None,
    "browse": None,
    "version": None,
    "help": None,
    "auth": frozenset({"status"}),
    "pr": frozenset({"view", "list", "diff", "checks", "status", "checkout"}),
    "issue": frozenset({"view", "list", "status"}),
    "run": frozenset({"view", "list", "watch", "download"}),
    "repo": frozenset({"view", "list", "clone"}),
    "release": frozenset({"view", "list", "download"}),
    "workflow": frozenset({"view", "list"}),
    "label": frozenset({"list"}),
    "gist": frozenset({"view", "list"}),
    "cache": frozenset({"list"}),
    "ruleset": frozenset({"view", "list", "check"}),
    "secret": frozenset({"list"}),
    "variable": frozenset({"list", "get"}),
    "org": frozenset({"list"}),
    "alias": frozenset({"list"}),
    "config": frozenset({"get", "list"}),
    "extension": frozenset({"list"}),
}

#: The options of `gh api` that take the next word as their value.
API_VALUE_OPTIONS = frozenset(
    {
        "-X",
        "--method",
        "-H",
        "--header",
        "-f",
        "--raw-field",
        "-F",
        "--field",
        "--input",
        "-q",
        "--jq",
        "-t",
        "--template",
        "--hostname",
        "-p",
        "--preview",
        "--cache",
    }
)

#: The options of `gh api` that send a request body, which makes a call with no
#: `--method` a POST.
API_BODY_OPTIONS = frozenset({"-f", "--raw-field", "-F", "--field", "--input"})

#: The methods of `gh api` that read.
READ_METHODS = frozenset({"GET", "HEAD"})

#: The options of `gh api` that read a field's value from a file where it
#: starts with `FROM_FILE`. `-f` and `--raw-field` send the value as written.
FILE_FIELD_OPTIONS = frozenset({"-F", "--field"})

#: What starts a field's value that `gh` reads from a file (`gh help api`).
FROM_FILE = "@"

#: The collection under a repository that a `gh api` write may change (`PL-WBL6`).
PULLS = "pulls"

#: The fields of a pull request that GitHub can rewrite, which a session reads back.
READ_BACK_FIELDS = frozenset({"title", "body"})

#: The note added beside a let-through write that sends a title or a body (`PL-NGFW`).
GH_API_READ_BACK_NOTE = (
    "Read the published title and body back with a GET of the pull request, "
    "`gh api repos/<owner>/<name>/pulls/<number> --jq '.title, .body'`, and compare them "
    "with what was sent: GitHub can rewrite a body and still return success. "
    ".claude/skills/pull-request/SKILL.md, the pull-request skill, has the cases, and says "
    "when to ask `bin/docket arm` (`PL-S2NL`)."
)

#: The command added to that note where the body is sent from a file (`PL-NRPG`).
COMPARE_BODY = (
    " To compare the body, run `gh api {endpoint} --jq .body | diff {file} -`. Only added "
    "lines at the end, a blank line or two, `---` and the `Generated by` footer, are expected."
)

#: What stands for the number in that command where the call creates the pull request.
NEW_NUMBER = "<the new number>"

#: The characters that end a word in a command's text, for a call this hook
#: could not read: a separator, a pipe, a subshell, a substitution or a quote.
WORD_ENDS = str.maketrans({character: " " for character in ";|&()`$'\"<>"})

REMEDY = (
    "A session writes to GitHub only with `gh api`, and only to this repository's pull "
    "requests, so that every word it sends is first screened for an email address "
    "(`PL-3986`, `PL-WBL6`). Use the endpoint under `repos/<owner>/<name>/pulls` that does "
    "the same thing: `-X PATCH .../pulls/<n>` with `-f title=...` or "
    "`-F body=@/absolute/path` to rewrite a pull request, `-X PUT .../pulls/<n>/update-branch`, "
    "`-X PUT .../pulls/<n>/merge`, or the proxy's `-X POST .../pulls/<n>/ccr/ready_for_review` "
    "and `-X PUT .../pulls/<n>/ccr/auto_merge`. Write long text to a file and send it with "
    "`-F key=@/absolute/path`, because the shell's quoting and substitutions hide text from "
    "this hook. Reads stay open: `gh search`, `gh pr view`, `gh run list`, and `gh api` with "
    "GET, such as `gh api -X GET search/code -f q='<terms>'`."
)


class ApiCall(NamedTuple):
    """What one `gh api` call sends, as this hook reads its words."""

    #: The HTTP method, as written or as `gh` infers it.
    method: str
    #: The endpoint, as written, or `None` where the call names none.
    endpoint: str | None
    #: Each file whose text `gh` sends: a `-F key=@path` value, or `--input path`.
    files: tuple[str, ...]
    #: The name of each field it sends by `-f` or `-F`, such as `title`.
    fields: tuple[str, ...] = ()
    #: Each file it sends as the whole request body, by `--input`.
    inputs: tuple[str, ...] = ()
    #: The file it sends as the `body` field, by `-F body=@path`, or `None`.
    body_file: str | None = None


def api_call(arguments: list[str]) -> ApiCall:
    """Read the method, the endpoint and the files of a `gh api` call from its `arguments`.

    `arguments` are the words after `api`. A call with no `--method` is a GET
    unless it sends a field or an input file, which makes it a POST, as `gh`
    2.89.0 decides.
    """
    method: str | None = None
    sends_body = False
    endpoint: str | None = None
    files: list[str] = []
    fields: list[str] = []
    inputs: list[str] = []
    body_file: str | None = None
    at = 0
    while at < len(arguments):
        word = arguments[at]
        name, value = word, ""
        if word.startswith("--") and "=" in word:
            name, value = word.split("=", 1)
        elif word[:2] in ("-X", "-f", "-F") and len(word) > 2:
            name, value = word[:2], word[2:]
        elif word in API_VALUE_OPTIONS:
            value = arguments[at + 1] if at + 1 < len(arguments) else ""
            at += 1
        elif not word.startswith("-") and endpoint is None:
            endpoint = word
        if name in ("-X", "--method"):
            method = value
        if name in API_BODY_OPTIONS:
            sends_body = True
        key, _, given = value.partition("=")
        if name in API_BODY_OPTIONS and name != "--input":
            fields.append(key)
        if name in FILE_FIELD_OPTIONS and given.startswith(FROM_FILE):
            files.append(given.removeprefix(FROM_FILE))
            if key == "body":
                body_file = files[-1]
        if name == "--input":
            files.append(value)
            inputs.append(value)
        at += 1
    if method is None:
        method = "POST" if sends_body else "GET"
    return ApiCall(method, endpoint, tuple(files), tuple(fields), tuple(inputs), body_file)


def _api_reads(arguments: list[str], under_xargs: bool) -> bool:
    """Whether `gh api` with `arguments` only reads, as the module docstring says."""
    import shell_split

    if under_xargs:
        return False
    call = api_call(arguments)
    if call.endpoint is None or call.endpoint == "graphql" or shell_split.expands(call.method):
        return False
    return call.method.upper() in READ_METHODS


def repository() -> str | None:
    """`owner/name` of the checkout this hook guards, or `None` where git cannot name it."""
    import open_pull_requests

    return open_pull_requests.repo_slug(hook_input.project_root())


def pull_request_endpoint(endpoint: str, slug: str) -> bool:
    """Whether `endpoint` is `slug`'s pull requests, `repos/<slug>/pulls`, or a path under it.

    The owner and the name are compared without regard to case, as GitHub
    compares them. A path with an empty, `.` or `..` part, or a `%`, is not
    one, because a server may resolve it to a path outside the pull requests.
    """
    path = endpoint.removeprefix("/").partition("?")[0]
    parts = path.split("/")
    if "%" in path or any(part in ("", ".", "..") for part in parts):
        return False
    return [part.lower() for part in parts[:4]] == ["repos", *slug.lower().split("/"), PULLS]


def write_refusal(arguments: list[str]) -> str | None:
    """Why the `gh api` write `arguments` may not go, or `None` where it may (`PL-WBL6`).

    The module docstring lists the four conditions. The result names the
    condition the call failed.
    """
    import email_screen

    import shell_split

    expanded = [word for word in arguments if shell_split.expands(word)]
    if expanded:
        return (
            f"The shell expands `{expanded[0]}` before `gh` sees it, so this hook cannot read "
            "what GitHub would receive."
        )
    call = api_call(arguments)
    slug = repository()
    if slug is None:
        return "Git could not name the GitHub repository of this checkout."
    if call.endpoint is None or not pull_request_endpoint(call.endpoint, slug):
        return f"Its endpoint is not under `repos/{slug}/{PULLS}`."
    texts = list(arguments)
    for name in call.files:
        if not Path(name).is_absolute():
            return f"It sends the file `{name}`, which is not named by an absolute path."
        try:
            texts.append(Path(name).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as error:
            return (
                f"It sends the file `{name}`, which this hook could not read: {error}. "
                "The hook reads the file before the command runs, so write it in an earlier call."
            )
    found = email_screen.addresses("\n".join(texts))
    if found:
        return (
            "It holds the email address(es) "
            + ", ".join(f"`{address}`" for address in found)
            + ". "
            + email_screen.WHY_NO_ADDRESS
        )
    return None


def sends_read_back_field(arguments: list[str]) -> bool:
    """Whether the `gh api` call `arguments` sends a pull request's title or body.

    `arguments` are the words after `api`. Only a call to the pull request
    itself counts: `.../pulls`, which creates one, or `.../pulls/<number>`,
    which edits one. A review or a review comment also sends a `body`, but it
    is not the pull request's. A field sent by `-f` or `-F` counts
    by its name. A file sent by `--input` counts where it holds a JSON object
    with either key. A file that cannot be read or parsed does not count,
    because `write_refusal` has already refused a file it cannot read, and a
    missed note loses a reminder and refuses nothing.
    """
    call = api_call(arguments)
    if call.endpoint is None:
        return False
    parts = call.endpoint.removeprefix("/").partition("?")[0].split("/")
    if len(parts) not in (4, 5):
        return False
    if READ_BACK_FIELDS.intersection(call.fields):
        return True
    for name in call.inputs:
        try:
            sent = json.loads(Path(name).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if isinstance(sent, dict) and READ_BACK_FIELDS.intersection(sent):
            return True
    return False


def compare_body(arguments: list[str]) -> str:
    """The sentence that gives the command to compare a body sent from a file, else "".

    `arguments` are the words after `api` of a call for which
    `sends_read_back_field` holds. A body typed into the command, or held in
    an `--input` file with other fields, has no file to compare with.
    """
    call = api_call(arguments)
    if call.endpoint is None or call.body_file is None:
        return ""
    endpoint = call.endpoint.partition("?")[0]
    if endpoint.endswith(f"/{PULLS}"):
        endpoint = f"{endpoint}/{NEW_NUMBER}"
    return COMPARE_BODY.format(endpoint=endpoint, file=shlex.quote(call.body_file))


def read_back(payload: str) -> str | None:
    """The note for a Bash call whose let-through `gh api` write sends a title or a body.

    Call it only where `judge` refused nothing, since it does not check the
    screen's conditions itself. It returns `None` for any other call.
    """
    import shell_split

    # isort: split
    from docket.shell import basename  # on the path once `shell_split` has loaded

    call = hook_input.bash_call(payload)
    if call is None:
        return None
    for command in shell_split.commands(call.command):
        words = list(command)
        if (
            basename(words[0]) == "gh"
            and len(words) > 2
            and words[1] == "api"
            and not reads(words, "xargs" in command.wrappers)
            and sends_read_back_field(words[2:])
        ):
            text = GH_API_READ_BACK_NOTE + compare_body(words[2:])
            note = {"hookEventName": "PreToolUse", "additionalContext": text}
            return json.dumps({"hookSpecificOutput": note})
    return None


def reads(words: list[str], under_xargs: bool = False) -> bool:
    """Whether the `gh` call `words`, from the program's own name on, only reads GitHub."""
    arguments = words[1:]
    if not arguments or any(word in ("--help", "-h") for word in arguments):
        return True
    if arguments[0] == "--version":
        return len(arguments) == 1
    command = arguments[0]
    if command == "api":
        return _api_reads(arguments[1:], under_xargs)
    if command not in READS:
        return False
    actions = READS[command]
    if actions is None:
        return True
    return len(arguments) > 1 and arguments[1] in actions


def refusal(words: list[str], under_xargs: bool = False) -> str | None:
    """Why the `gh` call `words` may not run, or `None` where it may.

    A read may run, and so may a `gh api` write that `write_refusal` admits.
    `words` start from the program's own name.
    """
    if reads(words, under_xargs):
        return None
    if len(words) > 1 and words[1] == "api" and not under_xargs:
        return write_refusal(words[2:])
    return "It may change something on GitHub, and only a `gh api` write is screened."


def judge(payload: str) -> str | None:
    """The refusal for a Bash call that runs a `gh` command that `refusal` refuses, or `None`."""
    import shell_split  # here, so a reader that fails to load is caught as an error

    # isort: split
    from docket.shell import basename  # on the path once `shell_split` has loaded

    call = hook_input.bash_call(payload)
    if call is None:
        return None
    refused = [
        (command, why)
        for command in shell_split.commands(call.command)
        if basename(command[0]) == "gh"
        and (why := refusal(list(command), "xargs" in command.wrappers)) is not None
    ]
    if not refused:
        return None
    shown = "\n".join(f"- `{' '.join(command)}`: {why}" for command, why in refused)
    reason = f"Refused:\n{shown}\n\n{REMEDY}"
    return hook_input.deny(GH_GUARD, "gh-write", reason, payload)


def names_gh(command: str) -> bool:
    """Whether a word of `command`'s text is `gh`, or a path that ends in `/gh`."""
    return any(
        word == "gh" or word.endswith("/gh") for word in command.translate(WORD_ENDS).split()
    )


def decide(payload: str) -> str:
    """The hook output for a Bash call: `judge`'s refusal, else `read_back`'s note, else "".

    `.claude/hooks/guard.py` runs this as the `gh-write-guard` before every
    Bash call (`PL-9KSJ`).
    """
    return judge(payload) or read_back(payload) or ""


def unjudged(payload: str, why: str) -> str | None:
    """The reason to refuse a call `judge` could not judge, where its text names `gh`.

    `why` says what stopped `judge`. `guard.py` asks this and logs the
    refusal. A call that names no `gh` returns `None`, so it goes through
    with a note instead.
    """
    call = hook_input.bash_call(payload)
    if call is None or not names_gh(call.command):
        return None
    return (
        f"Refused: the gh-write-guard hook could not read the command ({why}), "
        f"and the command names `gh`, which may change something on GitHub.\n\n{REMEDY}"
    )
