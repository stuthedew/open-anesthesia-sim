"""`tools/fact_home_check.py` must refuse a second reader of a fact and say where its home is.

The direction that matters most is the false green: a reader the walk misses,
a home that covers more of a file than it names, or a baseline that grows
without failing, leaves the principle asserted and not held. The other
direction costs a session: a listing of one directory, a `shlex.quote`, a
docstring that names the API's host or an alias of another module's constant
is not a second reader, and a check that said it was would be routed around.
"""

from __future__ import annotations

from pathlib import Path

from fact_home_check import analyze, format_report, main

REPO_ROOT = Path(__file__).resolve().parents[2]

TREES = {"tools": "tools", "docket": "subprojects/docket/src/docket", "hooks": ".claude/hooks"}

GIT_RUNNER = 'import subprocess\n\ndef _git(args):\n    return subprocess.run(["git", *args])\n'


def _tree(root: Path, **modules: str) -> None:
    """Write a synthetic apparatus; a keyword is `tree__name` with `tree` one of `TREES`."""
    for key, source in modules.items():
        tree, _, name = key.partition("__")
        path = root / TREES[tree] / f"{name}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")


#: A `DISTINCT_WORDS` of one entry, for the tests that build their own tree.
_ONLY_CLOSED = {"closed": (frozenset({"BY_CLOSED", "PULL_CLOSED"}), "two facts")}


def _report(root: Path, baseline: dict[str, dict[tuple[str, str], int]] | None = None) -> str:
    return format_report(analyze(root, distinct={}, baseline=baseline or {}))


def test_a_git_call_outside_vcs_fails_naming_file_line_scope_and_home(tmp_path: Path) -> None:
    _tree(tmp_path, tools__branch=GIT_RUNNER)

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    assert 'tools/branch.py:4: subprocess.run(["git", ...]) in _git' in printed
    assert (
        "Home: subprojects/docket/src/docket/vcs.py, `_git` in .claude/hooks/stop_hook_patch.py"
        in printed
    )


def test_the_git_homes_pass_and_so_does_a_command_that_is_not_git(tmp_path: Path) -> None:
    _tree(
        tmp_path,
        docket__vcs=GIT_RUNNER,
        hooks__stop_hook_patch=GIT_RUNNER,
        tools__gate='import subprocess\n\ndef tests():\n    return subprocess.run(["uv", "run"])\n',
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def test_a_home_named_by_scope_covers_that_function_and_not_the_rest_of_its_file(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        hooks__stop_hook_patch=GIT_RUNNER
        + '\ndef _branch():\n    return subprocess.run(["git", "branch"])\n',
    )

    printed = _report(tmp_path)

    assert ".claude/hooks/stop_hook_patch.py:4:" not in printed
    assert '.claude/hooks/stop_hook_patch.py:7: subprocess.run(["git", ...]) in _branch' in printed


def test_a_git_argv_as_a_string_or_through_an_imported_run_is_still_git(tmp_path: Path) -> None:
    _tree(
        tmp_path,
        tools__shelled=(
            "import subprocess\n\ndef status():\n"
            '    return subprocess.check_output("git status --short", shell=True)\n'
        ),
        tools__imported=(
            'from subprocess import run\n\ndef log():\n    return run(args=["git", "log"])\n'
        ),
    )

    printed = _report(tmp_path)

    assert 'tools/shelled.py:4: subprocess.check_output(["git", ...]) in status' in printed
    assert 'tools/imported.py:4: subprocess.run(["git", ...]) in log' in printed


def test_a_recursive_walk_outside_tracked_files_fails_and_a_directory_listing_passes(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        tools__walker=(
            "import glob\nimport os\n\n"
            "def every(root):\n"
            "    deep = sorted(root.rglob('*.py'))\n"
            "    flat = sorted(root.glob('*.md'))\n"
            "    starred = sorted(root.glob('**/*.md'))\n"
            "    listed = list(root.iterdir())\n"
            "    for _ in os.walk(root):\n"
            "        pass\n"
            "    return deep, flat, starred, listed, "
            "glob.glob('x/**', recursive=True), glob.glob('x/*')\n"
        ),
        docket__vcs=(
            "def tracked_files(root):\n    return sorted(root.rglob('*'))\n\n"
            "def ruff_configs(root):\n    return sorted(root.rglob('ruff.toml'))\n"
        ),
    )

    printed = _report(tmp_path)

    assert "tools/walker.py:5: rglob in every" in printed
    assert "tools/walker.py:6:" not in printed
    assert 'tools/walker.py:7: glob("**") in every' in printed
    assert "tools/walker.py:8:" not in printed
    assert "tools/walker.py:9: os.walk in every" in printed
    assert printed.count("tools/walker.py:11:") == 1
    assert "tools/walker.py:11: glob.glob in every" in printed
    assert "subprojects/docket/src/docket/vcs.py:2:" not in printed
    assert "subprojects/docket/src/docket/vcs.py:5: rglob in ruff_configs" in printed
    assert "Home: `tracked_files` in subprojects/docket/src/docket/vcs.py" in printed


def test_the_github_host_outside_the_client_fails_and_a_docstring_mention_does_not(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        tools__open_pull_requests='GITHUB_API = "https://api.github.com"\n',
        tools__armed='"""Reads https://api.github.com/repos for the arm."""\n\nAPI = "https://api.github.com/graphql"\n',
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    assert 'tools/armed.py:3: "api.github.com" in <module>' in printed
    assert "Home: tools/open_pull_requests.py" in printed


def test_a_default_branch_literal_outside_vcs_fails_and_a_module_guard_does_not(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        docket__vcs='GUESSED_BASE = "origin/main"\n',
        tools__behind=(
            "def behind(run):\n"
            '    return run(["rev-list", "origin/main"])\n\n'
            'if __name__ == "__main__":\n'
            "    behind(print)\n"
        ),
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    assert 'tools/behind.py:2: "origin/main" in behind' in printed


def test_shlex_split_outside_the_lexers_fails_and_shlex_quote_does_not(tmp_path: Path) -> None:
    _tree(
        tmp_path,
        hooks__shell_split=(
            "import shlex\n\ndef words(command):\n"
            "    return list(shlex.shlex(command, punctuation_chars=True))\n"
        ),
        tools__runner=(
            "import shlex\n\ndef argv(command):\n    return shlex.split(command)\n\n"
            "def shown(value):\n    return shlex.quote(value)\n"
        ),
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    assert "tools/runner.py:4: shlex.split in argv" in printed
    assert "Home: subprojects/docket/src/docket/shell.py, .claude/hooks/shell_split.py" in printed


def test_a_name_defined_in_two_modules_fails_and_an_import_or_alias_does_not(
    tmp_path: Path,
) -> None:
    _tree(
        tmp_path,
        docket__store='import re\n\nID_RE = re.compile("PL-")\nROOT = 1\n',
        tools__generator='import re\n\n_ID_RE = re.compile("PL-")\nROOT = 2\nlower = 3\n',
        tools__reads="from store import ID_RE\n\nALIAS_RE = ID_RE\n",
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 2
    assert (
        "ID_RE: subprojects/docket/src/docket/store.py:3 ID_RE, tools/generator.py:3 _ID_RE"
        in printed
    )
    assert "ROOT" not in printed
    assert "ALIAS_RE" not in printed

    drained = {
        "subprojects/docket/src/docket/store.py": {("definition", "ID_RE"): 1},
        "tools/generator.py": {("definition", "ID_RE"): 1},
    }
    assert analyze(tmp_path, distinct={}, baseline=drained).errors == 0


def test_a_fact_copied_under_another_name_is_reported(tmp_path: Path) -> None:
    """`roadmap.SECTION_ID_RE` and `store.CITED_ID_RE` were one compiled pattern
    under two names, which the name match passed (`PL-MM3Q`)."""
    _tree(
        tmp_path,
        docket__store='import re\n\nID_PATTERN = "PL-"\nCITED_ID_RE = re.compile(ID_PATTERN)\n',
        docket__roadmap=(
            "import re\n\nfrom .store import ID_PATTERN\n\nSECTION_ID_RE = re.compile(ID_PATTERN)\n"
        ),
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 2
    assert "One call bound under different names in more than one module:" in printed
    assert (
        "CITED_ID_RE = SECTION_ID_RE: subprojects/docket/src/docket/roadmap.py:5 "
        "SECTION_ID_RE, subprojects/docket/src/docket/store.py:4 CITED_ID_RE"
    ) in printed

    drained = {
        "subprojects/docket/src/docket/store.py": {("same call", "CITED_ID_RE = SECTION_ID_RE"): 1},
        "subprojects/docket/src/docket/roadmap.py": {
            ("same call", "CITED_ID_RE = SECTION_ID_RE"): 1
        },
    }
    assert analyze(tmp_path, distinct={}, baseline=drained).errors == 0


def test_two_facts_that_share_a_value_or_a_sentinel_call_are_not_reported(tmp_path: Path) -> None:
    """A plain constant can mean two things, as `trend.UNPLACED_PATH` and
    `roadmap.UNPLACED` both hold `"unplaced"`, and each `object()` is a new
    sentinel, so neither is read as one fact copied (`PL-MM3Q`). Since
    `PL-3PKN` the two strings pass because `DISTINCT_WORDS` lists both names."""
    _tree(
        tmp_path,
        docket__trend='UNPLACED_PATH = "unplaced"\nUNREAD = object()\n',
        docket__roadmap='UNPLACED = "unplaced"\nABSENT = object()\n',
        tools__other='import re\n\nONE_RE = re.compile("a")\nTWO_RE = re.compile("b")\n',
    )
    distinct = {"unplaced": (frozenset({"UNPLACED_PATH", "UNPLACED"}), "two facts")}

    assert analyze(tmp_path, distinct=distinct, baseline={}).errors == 0


def test_one_repository_path_under_two_names_is_reported(tmp_path: Path) -> None:
    """`doc_check.MODEL = Path("docs/MODEL.md")` sat beside `product_paths.MODEL_DOC`,
    and `"tests/"` and `Path("tests")` spelled one tree twice, which neither the
    name match nor the call match saw (`PL-S08Z`)."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "MODEL.md").write_text("# Model\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("", encoding="utf-8")
    _tree(
        tmp_path,
        tools__paths='MODEL_DOC = "docs/MODEL.md"\n',
        tools__doc='from pathlib import Path\n\nMODEL = Path("docs/MODEL.md")\nSUITE = "tests"\n',
        docket__arming='TESTS = "tests/"\n',
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 4
    assert "One repository path bound under different names in more than one module:" in printed
    assert "MODEL = MODEL_DOC: tools/doc.py:3 MODEL, tools/paths.py:1 MODEL_DOC" in printed
    assert (
        "SUITE = TESTS: subprojects/docket/src/docket/arming.py:1 TESTS, tools/doc.py:4 SUITE"
    ) in printed


def test_a_method_argument_names_no_path(tmp_path: Path) -> None:
    """The `"/"` in `SOURCE.rstrip("/")` is a method's argument rather than a
    path, so it is not read as one path spelled twice (`PL-S08Z`)."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text("", encoding="utf-8")
    _tree(
        tmp_path,
        docket__claims='SOURCE = "src/"\n',
        tools__paths='from docket.claims import SOURCE\n\nSOURCE_DIR = SOURCE.rstrip("/")\n',
        tools__other='TESTS_DIR = TESTS.rstrip("/")\n',
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def _product_tree(root: Path) -> None:
    """The simulator's package, its tests and one document, each in its real place."""
    for name in ("src/anesthesia_sim/core/m.py", "tests/test_x.py", "docs/MODEL.md"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")


def test_a_product_path_typed_inside_a_table_is_refused(tmp_path: Path) -> None:
    """`us_spelling_check.PROSE_TREES` was `("src/anesthesia_sim", "tests")`, two
    paths that `product_paths` names, and the check passed it because it did not
    look inside a tuple (`PL-CYN9`)."""
    _product_tree(tmp_path)
    _tree(
        tmp_path,
        tools__a='TREES = (\n    "src/anesthesia_sim",\n    "tests/",\n    "tools",\n)\n',
        tools__b='from pathlib import Path\n\nROOTS = frozenset({Path("src")})\n',
        tools__c='SEEN = {"docs/MODEL.md": ("tests are prose here",)}\n',
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 3, "one for each table"
    assert "A path that `tools/product_paths.py` names, typed again inside a table:" in printed
    for line in (
        'tools/a.py:2: "src/anesthesia_sim", which is `product_paths.PACKAGE_DIR`, in TREES',
        'tools/a.py:3: "tests", which is `product_paths.TESTS`, in TREES',
        'tools/b.py:3: "src", which is `product_paths.SOURCE_DIR`, in ROOTS',
        'tools/c.py:1: "docs/MODEL.md", which is `product_paths.MODEL_DOC`, in SEEN',
    ):
        assert line in printed


def test_a_path_table_with_no_second_copy_is_accepted(tmp_path: Path) -> None:
    """Four tables that are not copies: one built from `product_paths`, one of paths it
    does not name, one inside a function, and one in docket, which cannot import `tools/`."""
    _product_tree(tmp_path)
    _tree(
        tmp_path,
        tools__a='from product_paths import TESTS\n\nTREES = (TESTS, "tools")\n',
        tools__b='BELOW = ("tests/unit", "src/anesthesia_sim/core/m.py", "anesthesia_sim")\n',
        tools__c='def f():\n    return ("tests", "src")\n',
        docket__arming='READ = ("src/", "tests/", "docs/MODEL.md")\n',
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def test_a_string_bound_under_two_names_in_two_modules_is_refused(tmp_path: Path) -> None:
    """`PL-3PKN`: the worker-run tool, since removed, spelled `"claude/"` as `BRANCH_PREFIX`
    beside `docket.claims.AGENT_BRANCH_PREFIX`. The prefix names no path in the
    tree, so the path comparison passed it, and no rule compared plain strings."""
    _tree(
        tmp_path,
        docket__claims='AGENT_BRANCH_PREFIX = "claude/"\n',
        tools__worker='BRANCH_PREFIX = "claude/"\n',
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 2
    assert "One string bound under different names in more than one module:" in printed
    assert (
        "AGENT_BRANCH_PREFIX = BRANCH_PREFIX: subprojects/docket/src/docket/claims.py:1 "
        "AGENT_BRANCH_PREFIX, tools/worker.py:1 BRANCH_PREFIX"
    ) in printed


def test_a_string_read_from_its_home_or_bound_once_is_not_refused(tmp_path: Path) -> None:
    """An import of the home's name, and a string only one module binds, are one binding."""
    _tree(
        tmp_path,
        docket__claims='AGENT_BRANCH_PREFIX = "claude/"\nLIVE = "live"\n',
        tools__worker=(
            "from docket.claims import AGENT_BRANCH_PREFIX\n\nPREFIX = AGENT_BRANCH_PREFIX\n"
        ),
        tools__other='NAMES = ("live", "claude/")\nGREETING = f"claude/{1}"\n',
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def test_a_word_two_facts_share_passes_only_while_the_table_lists_every_name(
    tmp_path: Path,
) -> None:
    """`DISTINCT_WORDS` excuses `"closed"` under the two names it lists, and no more.

    A third name binding the word is a finding, and so is a listed name the tree
    no longer binds, so the table cannot drift away from the tree.
    """
    listed = {"docket__claims": 'BY_CLOSED = "closed"\n', "docket__vcs": 'PULL_CLOSED = "closed"\n'}
    _tree(tmp_path, **listed)
    assert analyze(tmp_path, baseline={}, distinct=_ONLY_CLOSED).errors == 0

    _tree(tmp_path, tools__queue='SHUT = "closed"\n')
    third = analyze(tmp_path, baseline={}, distinct=_ONLY_CLOSED)
    assert third.errors == 3
    assert "BY_CLOSED = PULL_CLOSED = SHUT: " in format_report(third)

    (tmp_path / "tools" / "queue.py").unlink()
    (tmp_path / "subprojects" / "docket" / "src" / "docket" / "vcs.py").unlink()
    gone = analyze(tmp_path, baseline={}, distinct=_ONLY_CLOSED)
    printed = format_report(gone)
    assert gone.errors == 1
    assert "A `DISTINCT_WORDS` entry the tree no longer matches:" in printed
    assert (
        "'closed': listed under BY_CLOSED, PULL_CLOSED; the tree binds it as BY_CLOSED" in printed
    )


def test_every_distinct_word_is_a_string_the_tree_binds_under_exactly_its_names() -> None:
    """The real table matches the real tree, which `analyze` reports as stale otherwise."""
    report = analyze(Path(__file__).resolve().parents[2])

    assert report.stale_words == ()
    assert report.same_string == {}


def test_a_status_set_tested_by_hand_outside_model_is_refused(tmp_path: Path) -> None:
    """`PL-TSXD`: about 48 sites asked whether an item is open by hand, two ways.

    `in OPEN_STATUSES` and `not in CLOSED_STATUSES` disagree about a status in
    neither set. The forms below are the ones the sweep removed: a bare name,
    a set display that unpacks one, and a module attribute.
    """
    _tree(
        tmp_path,
        tools__queue=(
            "from docket.model import OPEN_STATUSES\n\n"
            "def pick(item):\n    return item.status in OPEN_STATUSES\n"
        ),
        docket__cli=(
            "from .model import CLOSED_STATUSES\n\n"
            "def idle(hold):\n"
            '    return hold.status not in {"", *CLOSED_STATUSES}\n'
        ),
        docket__plan="from . import model\n\nresolved = [s in model.CLOSED_STATUSES for s in ()]\n",
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 3
    assert "tools/queue.py:4: in OPEN_STATUSES in pick" in printed
    assert "subprojects/docket/src/docket/cli.py:4: not in CLOSED_STATUSES in idle" in printed
    assert "subprojects/docket/src/docket/plan.py:3: in CLOSED_STATUSES in <module>" in printed
    assert "Home: subprojects/docket/src/docket/model.py, because `Item.is_open`" in printed
    assert "So read `Item.is_open`, or `model.is_closed_status`" in printed


def test_item_is_open_and_the_sets_own_module_are_accepted(tmp_path: Path) -> None:
    """The readers the rule sends a session to, and the tests it does not own, all pass.

    `model.py` holds both sets and may test them. A test against `STATUSES`
    asks whether a status is valid, which is another question, and a set
    built from a status set is a definition rather than a test of one.
    """
    _tree(
        tmp_path,
        docket__model=(
            'OPEN_STATUSES = ("ready",)\nCLOSED_STATUSES = ("done",)\n'
            "STATUSES = OPEN_STATUSES + CLOSED_STATUSES\n\n"
            "def is_closed_status(status):\n    return status in CLOSED_STATUSES\n"
        ),
        docket__claims=(
            "from .model import CLOSED_STATUSES, STATUSES, is_closed_status\n\n"
            'RELEASING_STATUSES = CLOSED_STATUSES + ("blocked",)\n\n'
            "def held(item, hold):\n"
            "    return item.is_open and not is_closed_status(hold.status)"
            " and hold.status in STATUSES\n"
        ),
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def test_a_pr_field_read_by_hand_is_refused(tmp_path: Path) -> None:
    """`PL-4DK2` and `PL-JT7Y`: a `pr:` value read by `isdigit`, `int` or a pattern.

    Each accepts `07`, and `isdigit` accepts `²`, which `model.pr_number`
    refuses, so the reader and `docket check` disagree about one item.
    """
    _tree(
        tmp_path,
        tools__body=(
            "import re\n\n"
            "def number(item, fields):\n"
            "    if item.pr.strip().isdigit():\n"
            '        return int(fields["pr"])\n'
            '    return re.fullmatch("[0-9]+", fields.get("pr", ""))\n'
        ),
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    assert "tools/body.py:4: the `pr` field's isdigit() in number" in printed
    assert "tools/body.py:5: int() of the `pr` field in number" in printed
    assert "tools/body.py:6: a pattern's fullmatch() of the `pr` field in number" in printed
    assert "So read the number with `model.pr_number`" in printed


def test_pr_number_of_the_pr_field_and_whole_number_elsewhere_are_accepted(tmp_path: Path) -> None:
    """The one reader passes, and so do a presence test and digits that are not a `pr:` value."""
    _tree(
        tmp_path,
        tools__body=(
            "from docket.digits import whole_number\n"
            "from docket.model import pr_number\n\n"
            "def number(item, count, number):\n"
            "    if item.pr and pr_number(item.pr.strip()) is not None and whole_number(count):\n"
            "        return item.pr == number, int(item.priority[1:])\n"
        ),
    )

    assert analyze(tmp_path, distinct={}, baseline={}).errors == 0


def test_a_digit_test_outside_the_whole_number_reader_is_refused(tmp_path: Path) -> None:
    """`PL-PNGQ`: `isdigit` and its kin are true for a superscript digit that `int` refuses."""
    _tree(
        tmp_path,
        tools__count=(
            "def count(said, word):\n"
            "    if said.isdigit() or word.isdecimal() or word.isnumeric():\n"
            "        return int(said)\n"
        ),
        docket__digits=(
            "def whole_number(text):\n    return int(text) if text.isdigit() else None\n"
        ),
    )

    report = analyze(tmp_path, distinct={}, baseline={})
    printed = format_report(report)

    assert report.errors == 1
    for test in ("isdigit", "isdecimal", "isnumeric"):
        assert f"tools/count.py:2: {test}() in count" in printed
    assert "digits.py:" not in printed
    assert "So read the number with `digits.whole_number`" in printed


def test_the_baseline_covers_what_it_names_and_refuses_one_more(tmp_path: Path) -> None:
    path = "tools/branch.py"
    baseline = {path: {("git", "_git"): 1}}
    _tree(tmp_path, tools__branch=GIT_RUNNER)
    assert analyze(tmp_path, distinct={}, baseline=baseline).errors == 0

    (tmp_path / path).write_text(
        'import subprocess\n\ndef _git(args):\n    subprocess.run(["git", "fetch"])\n'
        '    return subprocess.run(["git", *args])\n'
    )
    printed = _report(tmp_path, baseline)

    assert f'{path}:4: subprocess.run(["git", ...]) in _git' in printed
    assert f'{path}:5: subprocess.run(["git", ...]) in _git' in printed
    assert "the baseline allows 1 of these in _git, and 2 are there" in printed


def test_an_entry_the_tree_no_longer_fills_is_stale(tmp_path: Path) -> None:
    path = "tools/branch.py"
    _tree(tmp_path, tools__branch=GIT_RUNNER)
    baseline = {
        path: {("git", "_git"): 2, ("walk", "_git"): 1},
        "tools/gone.py": {("git", "main"): 1},
    }

    report = analyze(tmp_path, distinct={}, baseline=baseline)
    printed = format_report(report)

    assert report.errors == 3
    assert f"{path}, git in _git: baseline 2, found 1 - set it to 1" in printed
    assert f"{path}, walk in _git: baseline 1, found 0 - delete it" in printed
    assert "the file no longer exists; delete its entries" in printed


def test_a_tree_with_no_python_files_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "README.md").write_text("tools\n", encoding="utf-8")

    report = analyze(tmp_path, distinct={}, baseline={})

    assert report.errors == 1
    assert "the check read nothing" in format_report(report)


def test_a_file_that_does_not_parse_fails_and_its_entries_are_not_called_stale(
    tmp_path: Path,
) -> None:
    path = "tools/broken.py"
    _tree(tmp_path, tools__broken="def build(:\n")

    report = analyze(tmp_path, distinct={}, baseline={path: {("git", "build"): 1}})
    printed = format_report(report)

    assert report.errors == 1
    assert "Not checked - these files do not parse" in printed
    assert "delete it" not in printed


def test_the_real_tree_passes() -> None:
    assert main(["--root", str(REPO_ROOT)]) == 0
