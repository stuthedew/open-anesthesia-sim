"""Tests for `tools/open_pull_requests.py`, the forge half of `docket flight`.

And, through `--newest`, of `docket branch` and `docket arm` (`PL-8BR0`): the
same request asking what became of one branch's newest pull request, under the
same contract - exit 1 with nothing printed where it could not ask, exit 0 with
nothing printed where the forge answered that none was ever opened.

One property carries this file, and it is the reason the script exists rather
than the request living inside `docket`: **"could not look" and "looked, and
nothing is open" must never arrive as the same answer.** `docket flight` says
"every item closed, and no pull request is open" on the second and "every item
closed" alone on the first, so a script that exited 0 with an empty stdout when
the token was missing would have `flight` announce that finished work has
stalled on every branch waiting on review. The exit status is the whole
contract, so most of what is below asserts it.

`urlopen` is substituted rather than a server run, one level below the JSON, so
that the URL the script builds is itself under test - `per_page`, the `head`
filter and the `state` are what decide whether the answer is about the right
branches.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request

import open_pull_requests
import pytest
import required_checks_check

TOKEN = "gh-token-for-the-test"


def _payload(*entries: dict) -> str:
    return json.dumps(list(entries))


def _entry(number: int, head: str, title: str = "PL-K7QX: a thing") -> dict:
    return {"number": number, "title": title, "head": {"ref": head}}


@pytest.fixture
def _served(monkeypatch: pytest.MonkeyPatch):
    """Serve one body, and collect the URLs the script asked for."""
    urls: list[str] = []

    def serve(body: str | Exception):
        class _Response:
            def __enter__(self) -> io.BytesIO:
                assert isinstance(body, str)
                return io.BytesIO(body.encode())

            def __exit__(self, *exc: object) -> None:
                return None

        def _open(request: urllib.request.Request, timeout: float = 0) -> _Response:
            urls.append(request.full_url)
            if isinstance(body, Exception):
                raise body
            return _Response()

        monkeypatch.setenv("GH_TOKEN", TOKEN)
        monkeypatch.setattr(open_pull_requests.urllib.request, "urlopen", _open)
        return urls

    return serve


def test_the_branches_of_the_open_pull_requests_are_returned(_served) -> None:
    _served(_payload(_entry(841, "claude/one"), _entry(842, "claude/two")))
    found = open_pull_requests.open_pull_requests("owner/repo")
    assert found is not None
    assert [entry.head for entry in found] == ["claude/one", "claude/two"]
    assert [entry.number for entry in found] == [841, 842]


def test_a_repository_with_nothing_open_answers_an_empty_listing(_served) -> None:
    """Empty is an answer here, and the caller acts on it; only None is a refusal."""
    _served(_payload())
    assert open_pull_requests.open_pull_requests("owner/repo") == ()


def test_the_listing_asks_for_open_pull_requests_a_page_at_a_time(_served) -> None:
    urls = _served(_payload())
    open_pull_requests.open_pull_requests("owner/repo")
    assert urls == [
        "https://api.github.com/repos/owner/repo/pulls"
        "?state=open&sort=created&direction=asc&per_page=100&page=1"
    ]


def test_a_head_narrows_the_listing_to_one_branch(_served) -> None:
    urls = _served(_payload(_entry(841, "claude/one")))
    open_pull_requests.open_pull_requests("owner/repo", head="claude/one")
    assert urls == [
        "https://api.github.com/repos/owner/repo/pulls"
        "?state=open&head=owner%3Aclaude%2Fone&sort=created&direction=asc&per_page=100&page=1"
    ]


def _pages(monkeypatch: pytest.MonkeyPatch, *answers: list[dict]) -> list[str]:
    """Serve one listing per request, in order, and collect the URLs asked for."""
    urls: list[str] = []
    served = iter(answers)

    def _open(request: urllib.request.Request, timeout: float = 0) -> io.BytesIO:
        urls.append(request.full_url)
        return io.BytesIO(json.dumps(next(served)).encode())

    monkeypatch.setenv("GH_TOKEN", TOKEN)
    monkeypatch.setattr(open_pull_requests.urllib.request, "urlopen", _open)
    return urls


def test_a_full_page_is_read_past_as_update_armed_reads_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """`PL-351H`: at 100 open this declined while `update_armed.py` read page 2.

    Both read through `every_page` now, which reads to a short page and then
    reads the first page again: one closed between the two reads would have
    shifted an entry past both, unseen.
    """
    first = [_entry(index, f"claude/{index}") for index in range(1, 101)]
    urls = _pages(monkeypatch, first, [_entry(101, "claude/101")], first)

    found = open_pull_requests.open_pull_requests("owner/repo")

    assert found is not None and [entry.number for entry in found] == list(range(1, 102))
    assert [url.rsplit("page=", 1)[1] for url in urls] == ["1", "2", "1"]


def test_a_listing_that_changed_between_its_pages_declines(monkeypatch: pytest.MonkeyPatch) -> None:
    """A pull request closed mid-read moves the 101st onto page 1, where it is never read."""
    first = [_entry(index, f"claude/{index}") for index in range(1, 101)]
    closed = first[1:] + [_entry(101, "claude/101")]
    _pages(monkeypatch, first, [_entry(102, "claude/102")], closed)

    assert open_pull_requests.open_pull_requests("owner/repo") is None


def test_no_token_is_a_refusal_rather_than_an_empty_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert open_pull_requests.open_pull_requests("owner/repo") is None


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("no network"),
        urllib.error.HTTPError("u", 403, "forbidden", {}, None),  # type: ignore[arg-type]
        OSError("a proxy hung up"),
    ],
)
def test_a_forge_that_did_not_answer_is_a_refusal(_served, failure: Exception) -> None:
    _served(failure)
    assert open_pull_requests.open_pull_requests("owner/repo") is None


@pytest.mark.parametrize(
    "body",
    [
        "{}",
        "not json at all",
        json.dumps([{"number": 841, "title": "t"}]),
        json.dumps([{"number": 841, "title": "t", "head": "claude/one"}]),
        json.dumps([{"number": "841", "title": "t", "head": {"ref": "claude/one"}}]),
    ],
)
def test_a_body_the_api_has_promised_nothing_about_is_a_refusal(_served, body: str) -> None:
    """A shape this cannot read is a shape it must not summarize."""
    _served(body)
    assert open_pull_requests.open_pull_requests("owner/repo") is None


def test_the_command_prints_each_branch_and_its_number_and_exits_zero(
    _served, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _served(_payload(_entry(841, "claude/one"), _entry(842, "claude/two")))
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.main() == 0
    assert capsys.readouterr().out == "claude/one 841\nclaude/two 842\n"


def test_the_command_exits_non_zero_and_prints_nothing_when_it_could_not_look(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The contract `docket flight` reads: silence on exit 1 means unasked."""
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    monkeypatch.setattr(open_pull_requests, "open_pull_requests", lambda *a, **k: None)
    assert open_pull_requests.main() == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("url", ["https://gitlab.com/o/r.git\n", "/srv/mirrors/bare.git\n", "\n"])
def test_a_remote_that_is_not_github_s_is_not_guessed_at(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    """Not an error: a checkout with another remote, or none, has nothing to look up."""
    monkeypatch.setattr(open_pull_requests, "_git", lambda args, root, url=url: url)
    assert open_pull_requests.repo_slug() is None


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/repo.git\n",
        "https://github.com/owner/repo\n",
        "git@github.com:owner/repo.git\n",
        "ssh://git@github.com/owner/repo.git\n",
    ],
)
def test_the_slug_is_read_from_every_spelling_of_the_remote(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    """All four reach this in practice: a `.gitconfig` rewriting ssh to https
    means which one arrives depends on when the remote is read."""
    monkeypatch.setattr(open_pull_requests, "_git", lambda args, root: url)
    assert open_pull_requests.repo_slug() == "owner/repo"


@pytest.mark.parametrize(
    "url",
    [
        "https://x-access-token:abc@github.com/owner/repo.git\n",
        "https://github.com/owner/repo.git/\n",
        "ssh://git@github.com:22/owner/repo.git\n",
    ],
)
def test_repo_slug_reads_a_token_bearing_url(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    """The three shapes the four parsers disagreed on read alike, through `vcs.github_slug`.

    The token-bearing URL was None here and `owner/repo` to the other three,
    which `left_behind_check` and `pr_title_check` inherit (`PL-2TV9`).
    """
    monkeypatch.setattr(open_pull_requests, "_git", lambda args, root: url)
    assert open_pull_requests.repo_slug() == "owner/repo"


# --- `--newest`: what became of a branch's newest pull request (PL-8BR0) -----

#: The head a merged pull request's listing names, as GitHub froze it.
HEAD_SHA = "46620e20" + "7" * 32


def _newest(number: int, state: str, merged_at: str | None, sha: str = HEAD_SHA) -> dict:
    return {
        "number": number,
        "state": state,
        "merged_at": merged_at,
        "head": {"ref": "claude/one", "sha": sha},
    }


def test_the_newest_asks_every_state_for_that_branch_into_that_base_newest_first(_served) -> None:
    """The listing `left_behind_check.github_lookup` reads through `newest`: the newest created."""
    urls = _served(_payload())
    open_pull_requests.newest_pull_request("owner/repo", "claude/one", "main")
    assert urls == [
        "https://api.github.com/repos/owner/repo/pulls?state=all&head=owner%3Aclaude%2Fone"
        "&base=main&sort=created&direction=desc&per_page=1"
    ]


@pytest.mark.parametrize(
    ("state", "merged_at", "said"),
    [
        ("closed", "2026-09-25T10:00:00Z", "merged"),
        ("closed", None, "closed"),
        ("open", None, "open"),
    ],
)
def test_the_newest_reads_a_merge_from_merged_at_and_otherwise_the_state(
    _served, state: str, merged_at: str | None, said: str
) -> None:
    """GitHub closes a merged pull request, so `state` alone cannot tell a merge from a refusal."""
    _served(_payload(_newest(841, state, merged_at)))
    assert open_pull_requests.newest_pull_request("owner/repo", "claude/one", "main") == (
        open_pull_requests.NewestPullRequest(number=841, state=said, head=HEAD_SHA),
    )


def test_the_newest_prints_its_number_state_and_head_and_exits_zero(
    _served, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _served(_payload(_newest(841, "closed", "2026-09-25T10:00:00Z")))
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.main(["--newest", "claude/one", "main"]) == 0
    assert capsys.readouterr().out == f"841 merged {HEAD_SHA}\n"


def test_a_branch_nothing_was_opened_from_answers_with_nothing_and_exits_zero(
    _served, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The forge answered, so this is a fact the caller acts on, not a refusal."""
    _served(_payload())
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.newest_pull_request("owner/repo", "claude/one", "main") == ()
    assert open_pull_requests.main(["--newest", "claude/one", "main"]) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("no network"),
        urllib.error.HTTPError("u", 403, "forbidden", {}, None),  # type: ignore[arg-type]
        "{}",
    ],
    ids=["no-network", "refused", "not-a-listing"],
)
def test_the_newest_exits_non_zero_and_prints_nothing_when_it_could_not_ask(
    _served,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    failure: str | Exception,
) -> None:
    """Printed nothing with exit 0 would read as "never opened", and `branch` would believe it."""
    _served(failure)
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.main(["--newest", "claude/one", "main"]) == 1
    assert capsys.readouterr().out == ""


def test_the_newest_without_a_token_exits_non_zero(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.main(["--newest", "claude/one", "main"]) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "entry",
    [
        "not an object",
        {**_newest(841, "open", None), "number": "841"},
        {**_newest(841, "open", None), "state": "merged"},
        {key: value for key, value in _newest(841, "closed", None).items() if key != "merged_at"},
        {**_newest(841, "closed", None), "merged_at": 1},
        {**_newest(841, "open", None), "head": "claude/one"},
        _newest(841, "open", None, sha=""),
        {**_newest(841, "open", None), "head": {"ref": "claude/one"}},
    ],
    ids=["entry", "number", "state", "no-merged-at", "merged-at", "head", "empty-sha", "no-sha"],
)
def test_a_newest_entry_the_api_has_promised_nothing_about_is_a_refusal(
    _served, entry: object
) -> None:
    """A missing `merged_at` most of all: read as "not merged", it is the answer being fixed."""
    _served(json.dumps([entry]))
    assert open_pull_requests.newest_pull_request("owner/repo", "claude/one", "main") is None


@pytest.mark.parametrize("number", [True, 0, -3], ids=["json-true", "zero", "negative"])
def test_a_newest_entry_whose_number_github_would_never_give_is_a_refusal(
    _served, number: object
) -> None:
    """The number is read through `pr_number`, the one builder of a pull request
    number, so a JSON `true`, which Python counts as an int, is refused (`PL-SC0N`)."""
    _served(json.dumps([{**_newest(841, "open", None), "number": number}]))
    assert open_pull_requests.newest_pull_request("owner/repo", "claude/one", "main") is None


def _switch(event: str, at: str) -> dict:
    return {"event": event, "created_at": at}


def test_auto_merge_reads_the_latest_switch_off_the_pull_requests_timeline(
    _served, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The last switch on the timeline decides, whichever merge method switched it on (`PL-8TPV`).

    `#1478`'s timeline on 2026-10-17 had this shape: armed, switched off,
    armed again and switched off again. Other events in between are not
    switches.
    """
    urls = _served(
        _payload(
            _switch("auto_squash_enabled", "2026-10-17T06:17:17Z"),
            _switch("auto_merge_disabled", "2026-10-17T06:31:05Z"),
            {"event": "committed", "sha": HEAD_SHA},
            _switch("auto_merge_enabled", "2026-10-17T06:32:27Z"),
            _switch("auto_merge_disabled", "2026-10-17T06:34:21Z"),
        )
    )
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")

    assert open_pull_requests.main(["--auto-merge", "1478"]) == 0
    assert capsys.readouterr().out == "off 2026-10-17T06:34:21Z\n"
    assert urls[0].startswith("https://api.github.com/repos/owner/repo/issues/1478/timeline?")


def test_auto_merge_answers_on_and_nothing_where_it_was_never_switched_on(_served) -> None:
    _served(_payload(_switch("auto_rebase_enabled", "2026-10-17T06:17:17Z")))
    assert open_pull_requests.auto_merge("owner/repo", 7) == ("on", "2026-10-17T06:17:17Z")

    _served(_payload({"event": "labeled"}))
    assert open_pull_requests.auto_merge("owner/repo", 7) is None


@pytest.mark.parametrize(
    "failure",
    [urllib.error.URLError("no network"), "{}", _payload({"event": "auto_merge_disabled"})],
    ids=["no-network", "not-a-listing", "a-switch-with-no-time"],
)
def test_auto_merge_exits_non_zero_and_prints_nothing_when_it_could_not_ask(
    _served,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    failure: str | Exception,
) -> None:
    """Printed nothing with exit 0 would read as "never armed", and `arm` would arm it."""
    _served(failure)
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    assert open_pull_requests.main(["--auto-merge", "7"]) == 1
    assert capsys.readouterr().out == ""


def _posted(monkeypatch: pytest.MonkeyPatch, answer: str | Exception) -> list:
    """Answer every request with `answer`, and collect the requests made."""
    asked: list = []

    class _Response:
        def __enter__(self) -> io.BytesIO:
            assert isinstance(answer, str)
            return io.BytesIO(answer.encode())

        def __exit__(self, *exc: object) -> None:
            return None

    def _open(request: urllib.request.Request, timeout: float = 0) -> _Response:
        asked.append(request)
        if isinstance(answer, Exception):
            raise answer
        return _Response()

    monkeypatch.setenv("GH_TOKEN", TOKEN)
    monkeypatch.setattr(open_pull_requests.urllib.request, "urlopen", _open)
    return asked


def test_open_draft_posts_a_draft_from_the_branch_into_the_base_and_returns_its_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PL-86DN: `docket claim` opens the pull request so its number exists before the close."""
    asked = _posted(monkeypatch, json.dumps({"number": 1832, "draft": True}))

    assert open_pull_requests.open_draft("owner/repo", "claude/x", "main", "PL-K7QX: a") == 1832

    (request,) = asked
    assert request.get_method() == "POST"
    assert request.full_url == "https://api.github.com/repos/owner/repo/pulls"
    # The harness proxy refuses a body with no declared type, with HTTP 415.
    assert request.get_header("Content-type") == "application/json"
    sent = json.loads(request.data)
    assert {key: sent[key] for key in ("head", "base", "title", "draft")} == {
        "head": "claude/x",
        "base": "main",
        "title": "PL-K7QX: a",
        "draft": True,
    }


@pytest.mark.parametrize(
    ("answer", "kind"),
    [
        (urllib.error.HTTPError("u", 403, "forbidden", {}, None), "no permission"),  # type: ignore[arg-type]
        (urllib.error.HTTPError("u", 422, "exists", {}, None), "unreadable"),  # type: ignore[arg-type]
        (urllib.error.URLError("no network"), "no network"),
        (json.dumps({"number": True}), "unreadable"),
        ("not json", "unreadable"),
    ],
)
def test_a_draft_that_could_not_be_opened_says_why(
    monkeypatch: pytest.MonkeyPatch, answer: str | Exception, kind: str
) -> None:
    _posted(monkeypatch, answer)
    with pytest.raises(open_pull_requests.ListingFailed) as failed:
        open_pull_requests.open_draft("owner/repo", "claude/x", "main", "t")
    assert failed.value.kind == kind


def test_the_open_draft_command_prints_the_number_or_exits_one_with_the_reason(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda: "owner/repo")
    _posted(monkeypatch, json.dumps({"number": 77}))
    assert open_pull_requests.main(["--open-draft", "claude/x", "main", "t"]) == 0
    assert capsys.readouterr().out == "77\n"

    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert open_pull_requests.main(["--open-draft", "claude/x", "main", "t"]) == 1
    said = capsys.readouterr()
    assert said.out == ""
    assert "no GH_TOKEN or GITHUB_TOKEN" in said.err


def _armed(number: int, head: str, sha: str, *, armed: bool = True) -> dict:
    return {
        "number": number,
        "title": "PL-K7QX: a thing",
        "head": {"ref": head, "sha": sha},
        "base": {"ref": "main"},
        "auto_merge": {"merge_method": "squash"} if armed else None,
    }


def _runs(*runs: tuple[str, str | None], total: int | None = None) -> dict:
    listed = [
        {"id": 100 + row, "name": name, "status": "completed", "conclusion": end}
        for row, (name, end) in enumerate(runs)
    ]
    return {"total_count": len(listed) if total is None else total, "check_runs": listed}


@pytest.fixture
def _routed(monkeypatch: pytest.MonkeyPatch):
    """Serve each URL holding a key its body, and read `required` as the base's checks."""

    def serve(routes: dict[str, object], required: set[str] | None = None) -> list[str]:
        urls: list[str] = []

        def _open(request: urllib.request.Request, timeout: float = 0) -> io.BytesIO:
            urls.append(request.full_url)
            for part, body in routes.items():
                if part in request.full_url:
                    return io.BytesIO(json.dumps(body).encode())
            raise AssertionError(f"asked for {request.full_url}")

        checks = {"checks", "pr-title"} if required is None else required
        monkeypatch.setenv("GH_TOKEN", TOKEN)
        monkeypatch.setattr(open_pull_requests.urllib.request, "urlopen", _open)
        monkeypatch.setattr(open_pull_requests, "repo_slug", lambda root=None: "owner/repo")
        monkeypatch.setattr(
            required_checks_check, "required_contexts", lambda *_: (set(checks), ["test"])
        )
        return urls

    return serve


def test_armed_failing_names_an_armed_pull_request_whose_required_check_failed(_routed) -> None:
    """`PL-0T8L`. An unrequired failure holds nothing back, and an unarmed one is not read."""
    urls = _routed(
        {
            "/pulls?": [
                _armed(1845, "claude/stuck", "aaa"),
                _armed(1846, "claude/typing", "bbb", armed=False),
                _armed(1847, "claude/fine", "ccc"),
            ],
            "/commits/aaa/check-runs": _runs(("checks", "failure"), ("lint", "failure")),
            "/commits/ccc/check-runs": _runs(("checks", "success"), ("lint", "failure")),
        }
    )

    found = open_pull_requests.armed_failing("owner/repo")

    assert found == (open_pull_requests.ArmedFailure(1845, "claude/stuck", ("checks",)),)
    assert not any("bbb" in url for url in urls)


def test_the_command_prints_branch_number_and_quoted_checks(
    _routed, capsys: pytest.CaptureFixture[str]
) -> None:
    _routed(
        {
            "/pulls?": [_armed(1845, "claude/stuck", "aaa")],
            "/commits/aaa/check-runs": _runs(("pr-title", "failure"), ("checks", "timed_out")),
        }
    )

    assert open_pull_requests.main(["--armed-failing"]) == 0
    assert capsys.readouterr().out == "claude/stuck 1845 'checks', 'pr-title'\n"


def test_the_command_names_a_cancelled_required_check_apart_from_a_failed_one(
    _routed, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-QLM3`: a canceled check blocks the merge, and nothing named the pull request.

    A check whose newest run is going or has passed is not named, whatever an
    older run of it says, and neither is a canceled check that is not required.
    """
    _routed(
        {
            "/pulls?": [
                _armed(1845, "claude/stuck", "aaa"),
                _armed(1846, "claude/rerun", "bbb"),
                _armed(1847, "claude/both", "ccc"),
            ],
            "/commits/aaa/check-runs": _runs(("checks", "cancelled"), ("pr-title", "success")),
            "/commits/bbb/check-runs": _runs(
                ("checks", "cancelled"), ("checks", None), ("lint", "cancelled")
            ),
            "/commits/ccc/check-runs": _runs(("checks", "cancelled"), ("pr-title", "failure")),
        }
    )

    assert open_pull_requests.main(["--armed-failing"]) == 0
    assert capsys.readouterr().out == (
        "claude/stuck 1845 'checks' (cancelled, so it needs another run)\n"
        "claude/both 1847 'pr-title', 'checks' (cancelled, so it needs another run)\n"
    )


def test_an_entry_without_auto_merge_is_refused_rather_than_read_as_unarmed(_routed) -> None:
    entry = _armed(1845, "claude/stuck", "aaa")
    del entry["auto_merge"]
    _routed({"/pulls?": [entry]})

    with pytest.raises(open_pull_requests.ListingFailed, match="auto_merge"):
        open_pull_requests.armed_failing("owner/repo")


def test_no_required_check_read_is_refused_rather_than_read_as_passing(_routed) -> None:
    """An empty set, as a token that cannot read protection gets, would pass every one."""
    _routed({"/pulls?": [_armed(1845, "claude/stuck", "aaa")]}, required=set())

    with pytest.raises(open_pull_requests.ListingFailed, match="no required check"):
        open_pull_requests.armed_failing("owner/repo")


def test_a_page_holding_fewer_check_runs_than_the_commit_has_is_refused() -> None:
    with pytest.raises(open_pull_requests.ListingFailed, match="more check runs"):
        open_pull_requests.failed_required(_runs(("checks", "success"), total=101), {"checks"})


def test_the_command_exits_1_and_prints_nothing_where_it_could_not_ask(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(open_pull_requests, "repo_slug", lambda root=None: "owner/repo")

    assert open_pull_requests.main(["--armed-failing"]) == 1
    assert capsys.readouterr().out == ""
