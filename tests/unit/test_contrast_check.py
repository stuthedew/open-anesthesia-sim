"""Tests for `tools/contrast_check.py`, the color-contrast checker.

Two jobs, tested separately.

The **arithmetic** is a published formula, so it is validated against published
values rather than against itself: black on white is exactly 21:1 by
construction, and `#767676` and `#949494` on white are the grays the WCAG
literature names as sitting on the 4.5:1 and 3:1 thresholds. A contrast
implementation that agrees only with its own author is the failure mode here -
every number this tool prints about the interface is downstream of these three.

The **checking** exists to catch drift nobody remembered to look for, so each
check has a test that breaks the palette and asserts the tool notices, and a
matching test that asserts the correct form stays quiet. A checker that fires
on correct work gets disabled, which is the same as not having it.

Fixtures build a miniature `src/anesthesia_sim/app/` holding the theme, the
view and - where a test is about a module the tool used not to read - a third
module, and the requirement table is substituted per test so a fixture names
only what it is about. The real palette is checked once, at the end, by the
same entry point `make check` runs. A test about `--base` commits that tree on
`main` in a real repository and then changes it on disk, which is the change
the comparison reads.
"""

from __future__ import annotations

import subprocess
from itertools import combinations
from pathlib import Path

import contrast_check
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

THEME_SOURCE = '''"""Miniature theme."""

PANEL = "#FFFFFF"
INK = "#243B53"
FAINT = "#AAAAAA"
TRACE_ONE = INK
TRACE_TWO = "#DC2626"

AGENT_COLOR_SCHEMES = {
    "demoflurane": AgentColorScheme(
        fill="#00629B",
        foreground="#FFFFFF",
        standard_color_name="Blue",
    ),
}
'''

VIEW_SOURCE = '''"""Miniature view."""

import flet as ft

from anesthesia_sim.app.theme import INK, PANEL

NOT_A_COLOUR = "solid"
'''


VIEW_WITH_SYMBOLS = '''"""Miniature view holding each kind of name a description can cite."""

import flet as ft

from anesthesia_sim.app.theme import INK, PANEL

TRACE_ONE = INK


class SimulationView:
    def __init__(self) -> None:
        self._status_text = ft.Text("Paused", color=INK)

    def mount(self) -> None:
        pass

    async def _run_render_timer(self) -> None:
        pass
'''


CONTROLS_SOURCE = '''"""Miniature stand-in for the built-dashboard coverage test."""

FOREGROUND_NOT_DECLARED: dict[str, str] = {
    "QScrollBar": "chrome, and it draws no text",
    "QSlider": "a track and a thumb, and no label of its own",
}
'''


def _repo(
    tmp_path: Path,
    *,
    theme: str = THEME_SOURCE,
    view: str = VIEW_SOURCE,
    controls: str | None = CONTROLS_SOURCE,
    **modules: str,
) -> Path:
    """Build a miniature repository: the theme, the view, and any further `app/` module.

    Keyword arguments beyond the named ones are written as `app/<name>.py`,
    which is how a test stands in for the module the decomposed Qt view will
    add.

    `controls` is the one input from outside `app/`: the test module naming
    every control kind that declares no foreground, which the tool counts into
    its report line (PL-4L49). It is written by default because a tree without
    it is an error rather than a count of zero, and `None` is how the test for
    that says so.
    """
    app = tmp_path / "src" / "anesthesia_sim" / "app"
    app.mkdir(parents=True)
    (app / "theme.py").write_text(theme, encoding="utf-8")
    (app / "simulation_view.py").write_text(view, encoding="utf-8")
    for name, source in modules.items():
        (app / f"{name}.py").write_text(source, encoding="utf-8")
    if controls is not None:
        coverage = tmp_path / contrast_check.CONTROL_COVERAGE_TEST
        coverage.parent.mkdir(parents=True, exist_ok=True)
        coverage.write_text(controls, encoding="utf-8")
    return tmp_path


def _requirement(
    foreground: str, background: str, minimum: float, why: str = "a fixture"
) -> contrast_check.Requirement:
    return contrast_check.Requirement(
        foreground=foreground, background=background, minimum=minimum, criterion="1.4.3", why=why
    )


def _either(
    foregrounds: tuple[str, ...], background: str, minimum: float, why: str = "a fixture"
) -> contrast_check.EitherRequirement:
    return contrast_check.EitherRequirement(
        foregrounds=foregrounds, background=background, minimum=minimum, criterion="1.4.11", why=why
    )


def _listed(ratio: float) -> contrast_check.Shortfall:
    """A `KNOWN_SHORTFALLS` entry for the fixture item, excusing `ratio`."""
    return contrast_check.Shortfall("PL-DDDD", ratio)


def _exemption(background: str, why: str = "a fixture") -> contrast_check.Exemption:
    return contrast_check.Exemption(
        background=background, drawn_as="a fixture's ruling", ground="a fixture's ground", why=why
    )


@pytest.fixture
def declare(monkeypatch: pytest.MonkeyPatch):
    """Substitute the requirement table, the shortfall list and the exemptions for one test.

    Most tests here declare only the pair they are about, and the miniature
    theme holds more colors than that. So the check that every color is named
    is left out unless a test asks for it with `every_colour`.
    """

    def _declare(
        requirements: tuple[contrast_check.AnyRequirement, ...],
        shortfalls: dict[tuple[str, str], contrast_check.Shortfall] | None = None,
        exempt: dict[str, tuple[contrast_check.Exemption, ...]] | None = None,
        *,
        every_colour: bool = False,
    ) -> None:
        monkeypatch.setattr(contrast_check, "REQUIREMENTS", requirements)
        monkeypatch.setattr(contrast_check, "KNOWN_SHORTFALLS", shortfalls or {})
        monkeypatch.setattr(contrast_check, "EXEMPT", exempt or {})
        if not every_colour:
            monkeypatch.setattr(contrast_check, "check_every_colour_is_named", lambda root: ())

    return _declare


# --- the arithmetic, against published values -------------------------------


def test_black_on_white_is_exactly_twenty_one_to_one() -> None:
    """The definition's upper bound, which falls out of the formula exactly."""
    assert contrast_check.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)


def test_a_color_against_itself_is_one_to_one() -> None:
    assert contrast_check.contrast_ratio("#18A999", "#18A999") == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("color", "expected"),
    [("#767676", 4.54), ("#949494", 3.03), ("#FFFFFF", 1.0), ("#000000", 21.0)],
)
def test_published_reference_greys_on_white(color: str, expected: float) -> None:
    """`#767676` and `#949494` are the documented AA text and non-text thresholds."""
    assert contrast_check.contrast_ratio(color, "#FFFFFF") == pytest.approx(expected, abs=0.01)


def test_the_ratio_does_not_depend_on_argument_order() -> None:
    forward = contrast_check.contrast_ratio("#176B87", "#FFFFFF")
    backward = contrast_check.contrast_ratio("#FFFFFF", "#176B87")
    assert forward == pytest.approx(backward)


def test_relative_luminance_spans_the_unit_interval() -> None:
    assert contrast_check.relative_luminance("#000000") == pytest.approx(0.0)
    assert contrast_check.relative_luminance("#FFFFFF") == pytest.approx(1.0)


@pytest.mark.parametrize("bad", ["#FFF", "", "not-a-color", "#1234567"])
def test_a_malformed_color_is_refused_rather_than_guessed(bad: str) -> None:
    """Prefer an obvious failure to a plausible number from a misread constant."""
    with pytest.raises(ValueError):
        contrast_check.relative_luminance(bad)


def test_the_separation_ceiling_is_the_root_of_the_luminance_span() -> None:
    """Two traces can span the whole range; six cannot each clear a third of it."""
    assert contrast_check.separation_ceiling(2) == pytest.approx(21.0)
    assert contrast_check.separation_ceiling(6) == pytest.approx(1.8384, abs=0.001)
    assert contrast_check.separation_ceiling(6) < contrast_check.AA_NON_TEXT


def test_a_separation_ceiling_needs_two_traces() -> None:
    with pytest.raises(ValueError):
        contrast_check.separation_ceiling(1)


# --- reading the palette ----------------------------------------------------


def test_the_palette_resolves_names_as_well_as_literals(tmp_path: Path) -> None:
    """`CIRCUIT_COLOR = PRIMARY` is how half the real trace colors are defined.

    Same-module since PL-2CS8 moved them into the theme; the resolution being
    tested is the same one, and it is what keeps an aliased trace in the
    palette rather than silently absent.
    """
    palette = contrast_check.read_palette(_repo(tmp_path))

    assert palette["INK"] == "#243B53"
    assert palette["TRACE_ONE"] == "#243B53", "a name reference was not resolved"
    assert palette["TRACE_TWO"] == "#DC2626"


def test_the_palette_reads_the_agent_schemes(tmp_path: Path) -> None:
    palette = contrast_check.read_palette(_repo(tmp_path))

    assert palette["demoflurane.fill"] == "#00629B"
    assert palette["demoflurane.foreground"] == "#FFFFFF"


def test_the_palette_ignores_strings_that_are_not_colors(tmp_path: Path) -> None:
    """`NOT_A_COLOUR = "solid"` is a line-style name, not something to measure."""
    assert "NOT_A_COLOUR" not in contrast_check.read_palette(_repo(tmp_path))


# --- the checks -------------------------------------------------------------


def test_a_pair_that_meets_its_minimum_is_quiet(tmp_path: Path, declare) -> None:
    declare((_requirement("INK", "PANEL", contrast_check.AA_TEXT),))

    report = contrast_check.analyze(_repo(tmp_path))

    assert not report.errors
    assert report.results[0].meets


def test_a_pair_below_its_minimum_is_an_error(tmp_path: Path, declare) -> None:
    """`#AAAAAA` on white is 2.32:1 - the regression this tool exists to catch."""
    declare((_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),))

    report = contrast_check.analyze(_repo(tmp_path))

    assert report.errors
    assert [result.requirement.foreground for result in report.unexpected] == ["FAINT"]
    assert "Below the required ratio" in contrast_check.format_report(report, matrix=False)


def test_a_declared_shortfall_does_not_fail_the_build(tmp_path: Path, declare) -> None:
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(2.32)},
    )

    report = contrast_check.analyze(_repo(tmp_path))

    assert not report.errors
    assert "PL-DDDD" in contrast_check.format_report(report, matrix=False)
    assert "1 known shortfalls" in contrast_check.format_report(report, matrix=False)


def test_a_shortfall_that_starts_passing_is_an_error(tmp_path: Path, declare) -> None:
    """The list cannot rot: fixing a shortfall forces its entry out."""
    declare(
        (_requirement("INK", "PANEL", contrast_check.AA_TEXT),), {("INK", "PANEL"): _listed(11.5)}
    )

    report = contrast_check.analyze(_repo(tmp_path))

    assert report.errors
    assert report.repaired
    assert "remove the entry" in contrast_check.format_report(report, matrix=False)
    assert "0 known shortfalls" in contrast_check.format_report(report, matrix=False), (
        "a pair that passes is not a gap"
    )


def test_a_shortfall_naming_no_declared_requirement_is_an_error(tmp_path: Path, declare) -> None:
    """PL-KNHX. An entry that outlives its requirement is stale, not a pair that passes.

    The fixture is PL-GNN1's near miss: a single pair retyped as a disjunction
    takes a new key, and the entry under the old one names nothing. Every other
    reading of the list starts from a requirement, so this run used to pass and
    its verdict line counted a shortfall nothing fell short of.
    """
    declare(
        (
            _either(
                ("demoflurane.fill", "demoflurane.foreground"), "PANEL", contrast_check.AA_NON_TEXT
            ),
        ),
        {("demoflurane.fill", "PANEL"): _listed(1.0)},
    )

    report = contrast_check.analyze(_repo(tmp_path))
    output = contrast_check.format_report(report, matrix=False)

    assert report.errors
    assert report.stale_shortfalls == (("demoflurane.fill", "PANEL"),)
    assert "the entry is stale" in output
    assert "demoflurane.fill on PANEL, tracked by PL-DDDD" in output
    assert "now passing" not in output, "a stale entry says nothing about the pair"
    assert "0 known shortfalls" in output, "a stale entry is not a gap"


# --- an entry cannot arrive with the color it excuses (PL-VJFQ) ------------


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=T"]
        + ["-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def _based(
    tmp_path: Path, *, theme: str = THEME_SOURCE, shortfalls: str = "{}", **modules: str
) -> Path:
    """The miniature tree committed on `main`, with this file's ledger as the base held it."""
    root = _repo(tmp_path, theme=theme, **modules)
    ledger = root / contrast_check.SHORTFALLS_SOURCE
    ledger.parent.mkdir(parents=True)
    ledger.write_text(
        f"KNOWN_SHORTFALLS: dict[tuple[str, str], Shortfall] = {shortfalls}\n", encoding="utf-8"
    )
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "the base")
    return root


@pytest.mark.parametrize(
    ("base_theme", "theme", "foreground", "expected", "ratio"),
    [
        pytest.param(
            THEME_SOURCE,
            THEME_SOURCE + 'NEW_BADGE = "#AAAAAA"\n',
            "NEW_BADGE",
            "NEW_BADGE is new since the base",
            2.32,
            id="new colour",
        ),
        pytest.param(
            THEME_SOURCE.replace('"#AAAAAA"', '"#767676"'),
            THEME_SOURCE,
            "FAINT",
            "FAINT is altered since the base, from #767676 to #AAAAAA",
            2.32,
            id="altered colour",
        ),
        pytest.param(
            THEME_SOURCE,
            THEME_SOURCE.replace('PANEL = "#FFFFFF"', 'PANEL = "#F4F4F4"'),
            "FAINT",
            "PANEL is altered since the base, from #FFFFFF to #F4F4F4",
            2.11,
            id="altered background",
        ),
    ],
)
def test_an_entry_added_with_the_colour_it_excuses_fails(
    tmp_path: Path,
    declare,
    base_theme: str,
    theme: str,
    foreground: str,
    expected: str,
    ratio: float,
) -> None:
    """The use `.claude/rules/ui-color.md` forbids: a change makes a pair fail and lists it.

    Either color of the pair counts, the surface as much as the foreground,
    and the entry is the run's only error - the pair itself is excused, which
    is exactly what the entry was added to do.
    """
    root = _based(tmp_path, theme=base_theme)
    (root / contrast_check.THEME).write_text(theme, encoding="utf-8")
    declare(
        (_requirement(foreground, "PANEL", contrast_check.AA_TEXT),),
        {(foreground, "PANEL"): _listed(ratio)},
    )

    report = contrast_check.analyze(root, base="main")
    output = contrast_check.format_report(report, matrix=False)

    assert report.error_count == len(report.added_with_colour) == 1
    assert (
        "Added to KNOWN_SHORTFALLS in the change that introduces or alters its colour (base main):"
    ) in output
    assert f"  {foreground} on PANEL, tracked by PL-DDDD: {expected}" in output
    assert "Re-pick it, or fix what is drawn around it" in output


def test_an_entry_for_a_colour_the_change_leaves_alone_passes(tmp_path: Path, declare) -> None:
    """`#187`'s shape, and the one time the list has grown.

    That change declared `ACCENT` as text for the first time, found it failing
    and listed it against the item that fixed it, touching neither color.
    Refusing it would refuse the ledger's own purpose, so it passes - and stays
    visible, as every excused gap does.
    """
    root = _based(tmp_path)
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(2.32)},
    )

    report = contrast_check.analyze(root, base="main")

    assert not report.errors
    assert "Known shortfalls (tracked, not failing):" in contrast_check.format_report(
        report, matrix=False
    )


def test_a_change_adding_no_entry_prints_nothing_about_the_base(tmp_path: Path, declare) -> None:
    """A new color that meets its minimum needs no entry, and the comparison stays silent."""
    root = _based(tmp_path)
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE + 'NEW_BADGE = "#243B53"\n', encoding="utf-8"
    )
    declare((_requirement("NEW_BADGE", "PANEL", contrast_check.AA_TEXT),))

    compared = contrast_check.format_report(contrast_check.analyze(root, base="main"), matrix=False)

    assert compared == contrast_check.format_report(contrast_check.analyze(root), matrix=False)
    assert compared.splitlines()[0].endswith(", 0 errors")


def test_an_entry_the_base_already_has_is_not_added_by_a_partial_fix(
    tmp_path: Path, declare
) -> None:
    """A tracked shortfall whose color improves without clearing keeps its entry.

    The entry is the base's, so the change did not add it. This is also what
    shows the base's keys were read at all: read as empty, every entry is new.
    """
    root = _based(
        tmp_path,
        theme=THEME_SOURCE.replace('"#AAAAAA"', '"#BBBBBB"'),
        shortfalls='{("FAINT", "PANEL"): Shortfall("PL-DDDD", 1.92)}',
    )
    # 1.92:1 at the base, 2.32:1 now: better, and still under 4.5.
    (root / contrast_check.THEME).write_text(THEME_SOURCE, encoding="utf-8")
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(2.32)},
    )

    assert not contrast_check.analyze(root, base="main").errors


def test_a_colour_the_base_changed_after_the_branch_left_is_not_this_change(
    tmp_path: Path, declare
) -> None:
    """Compared at the merge base, so `main` moving on is not read as this change's edit."""
    root = _based(tmp_path)
    _git(root, "checkout", "-q", "-b", "work")
    _git(root, "checkout", "-q", "main")
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE.replace('"#AAAAAA"', '"#999999"'), encoding="utf-8"
    )
    _git(root, "commit", "-q", "-am", "main moves on")
    _git(root, "checkout", "-q", "work")
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(2.32)},
    )

    assert contrast_check.analyze(root, base="main").added_with_colour == ()


def test_a_listed_pair_made_worse_is_refused(tmp_path: Path, declare) -> None:
    """PL-L1NX. An entry the base holds excuses its pair only as bad as it was.

    The base lists FAINT at 2.32:1. This change lightens FAINT to 1.92:1 and
    lowers the entry to match, which is the edit that used to stay green
    because the entry was already on the base.
    """
    root = _based(tmp_path, shortfalls='{("FAINT", "PANEL"): Shortfall("PL-DDDD", 2.32)}')
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE.replace('"#AAAAAA"', '"#BBBBBB"'), encoding="utf-8"
    )
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(1.92)},
    )

    report = contrast_check.analyze(root, base="main")
    output = contrast_check.format_report(report, matrix=False)

    assert report.error_count == len(report.made_worse) == 1
    assert "made worse than its entry excused (base main):" in output
    assert "  FAINT on PANEL: 1.92, below the 2.32 the base's entry excused" in output
    assert contrast_check.analyze(root).made_worse == (), "only a base says what was excused"


def test_a_listed_ratio_the_pair_does_not_measure_is_an_error(tmp_path: Path, declare) -> None:
    """PL-L1NX. The entry records the gap it excuses, so a stale ratio is refused without a base."""
    declare(
        (_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),),
        {("FAINT", "PANEL"): _listed(1.5)},
    )

    report = contrast_check.analyze(_repo(tmp_path))
    output = contrast_check.format_report(report, matrix=False)

    assert report.error_count == len(report.misrecorded) == 1
    assert "  FAINT on PANEL: measures 2.32, listed at 1.50, tracked by PL-DDDD" in output


def test_renaming_a_listed_colour_passes_the_base_check(tmp_path: Path, declare) -> None:
    """PL-NDGS. A rename that keeps the value moves the base's entry rather than adding one."""
    root = _based(tmp_path, shortfalls='{("FAINT", "PANEL"): Shortfall("PL-DDDD", 2.32)}')
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE.replace("FAINT =", "HINT_TEXT ="), encoding="utf-8"
    )
    declare(
        (_requirement("HINT_TEXT", "PANEL", contrast_check.AA_TEXT),),
        {("HINT_TEXT", "PANEL"): _listed(2.32)},
    )

    assert not contrast_check.analyze(root, base="main").errors


def test_a_renamed_listed_colour_made_worse_is_still_refused(tmp_path: Path, declare) -> None:
    """A rename carries the base's ratio with it, so it is no way round PL-L1NX's refusal."""
    root = _based(tmp_path, shortfalls='{("FAINT", "PANEL"): Shortfall("PL-DDDD", 2.32)}')
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE.replace("FAINT =", "HINT_TEXT =").replace(
            'PANEL = "#FFFFFF"', 'PANEL = "#F4F4F4"'
        ),
        encoding="utf-8",
    )
    declare(
        (_requirement("HINT_TEXT", "PANEL", contrast_check.AA_TEXT),),
        {("HINT_TEXT", "PANEL"): _listed(2.11)},
    )

    report = contrast_check.analyze(root, base="main")

    assert [worse.excused for worse in report.made_worse] == [2.32]


def test_a_new_constant_reusing_a_listed_value_is_still_a_new_colour(
    tmp_path: Path, declare
) -> None:
    """PL-NDGS's limit. The old name is still defined, so nothing was renamed."""
    root = _based(tmp_path, shortfalls='{("FAINT", "PANEL"): Shortfall("PL-DDDD", 2.32)}')
    (root / contrast_check.THEME).write_text(
        THEME_SOURCE + 'HINT_TEXT = "#AAAAAA"\n', encoding="utf-8"
    )
    declare(
        (
            _requirement("FAINT", "PANEL", contrast_check.AA_TEXT),
            _requirement("HINT_TEXT", "PANEL", contrast_check.AA_TEXT),
        ),
        {("FAINT", "PANEL"): _listed(2.32), ("HINT_TEXT", "PANEL"): _listed(2.32)},
    )

    report = contrast_check.analyze(root, base="main")

    assert [added.colour for added in report.added_with_colour] == ["HINT_TEXT"]
    assert report.added_with_colour[0].was is None


def test_a_base_that_cannot_be_read_fails_and_says_what(
    tmp_path: Path, declare, capsys: pytest.CaptureFixture[str]
) -> None:
    """Passing unread would void the one gate this rule has, so it is an error."""
    root = _based(tmp_path)
    declare(())

    assert contrast_check.main(["--root", str(root), "--base", "no-such-ref"]) == 1
    output = capsys.readouterr().out
    assert "KNOWN_SHORTFALLS was not compared with no-such-ref, which could not be read:" in output
    assert "git merge-base HEAD no-such-ref" in output


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("NOTHING = {}\n", id="no such name"),
        pytest.param("KNOWN_SHORTFALLS = dict()\n", id="not a literal mapping"),
        pytest.param("KNOWN_SHORTFALLS = {PAIR: 'PL-DDDD'}\n", id="key is a name"),
        pytest.param("KNOWN_SHORTFALLS = {('A', 'B'): 'PL-DDDD'}\n", id="value is an id alone"),
        pytest.param(
            "KNOWN_SHORTFALLS = {('A', 'B'): Shortfall('PL-DDDD')}\n", id="value has no ratio"
        ),
        pytest.param(
            "KNOWN_SHORTFALLS = {('A', 'B'): Shortfall('PL-DDDD', RATIO)}\n", id="ratio is a name"
        ),
    ],
)
def test_a_base_ledger_that_cannot_be_read_is_refused(source: str) -> None:
    """Which entries the base holds is the whole comparison, so every way of losing it is loud."""
    with pytest.raises(contrast_check.BaseUnreadable):
        contrast_check.shortfall_entries(source)


# --- exemptions: a use the criterion does not bind (PL-HKTB) -----------------


def test_an_exempt_use_is_counted_and_quiet(tmp_path: Path, declare) -> None:
    """`#AAAAAA` on white is 2.32:1; recorded exempt, it counts on the verdict line as no gap."""
    declare((), exempt={"FAINT": (_exemption("PANEL"),)})

    report = contrast_check.analyze(_repo(tmp_path))
    output = contrast_check.format_report(report, matrix=False)

    assert not report.errors
    assert [(name, use.background) for name, use in report.exempt] == [("FAINT", "PANEL")]
    assert "1 use of 1 colour exempt from SC 1.4.11 (EXEMPT names each)" in output
    assert "Below the required ratio" not in output, "an exemption is not a shortfall"


def test_an_exempt_name_the_palette_does_not_hold_is_an_error(tmp_path: Path, declare) -> None:
    """The table cannot rot: a renamed constant, or a surface that is not one, is loud.

    Both names of a use are checked, because an exemption on a surface nothing
    draws describes nothing on screen exactly as one for a color nothing
    declares does. Neither is counted as exempt: the verdict line counts what
    the palette resolves, as it counts shortfalls from what was measured.
    """
    declare((), exempt={"GONE": (_exemption("PANEL"),), "FAINT": (_exemption("NOWHERE"),)})

    report = contrast_check.analyze(_repo(tmp_path))
    output = contrast_check.format_report(report, matrix=False)

    assert report.errors
    assert report.exempt_missing == ("GONE", "NOWHERE")
    assert report.exempt == ()
    assert "Names in EXEMPT that the palette does not hold" in output
    assert "0 uses of 0 colours exempt" in output, "an unresolved entry is not an exemption"


def test_a_colour_required_and_exempt_on_one_surface_is_an_error(tmp_path: Path, declare) -> None:
    """The two tables answer one question about one pair, and may not disagree."""
    declare(
        (_requirement("INK", "PANEL", contrast_check.AA_TEXT),),
        exempt={"INK": (_exemption("PANEL"),)},
    )

    report = contrast_check.analyze(_repo(tmp_path))
    output = contrast_check.format_report(report, matrix=False)

    assert report.errors
    assert report.exempt_and_required == (("INK", "PANEL"),)
    assert "Required and exempt at once, on one surface:" in output
    assert "  INK on PANEL" in output


def test_every_channel_of_a_disjunction_counts_as_required(tmp_path: Path, declare) -> None:
    """An element is located by whichever channel a reader perceives, so each one is required."""
    declare(
        (
            _either(
                ("demoflurane.fill", "demoflurane.foreground"), "PANEL", contrast_check.AA_NON_TEXT
            ),
        ),
        exempt={"demoflurane.foreground": (_exemption("PANEL"),)},
    )

    report = contrast_check.analyze(_repo(tmp_path))

    assert report.exempt_and_required == (("demoflurane.foreground", "PANEL"),)


def test_an_exemption_on_another_surface_is_not_a_collision(tmp_path: Path, declare) -> None:
    """A pair is a color and a surface: INK required on the panel says nothing of INK elsewhere."""
    declare(
        (_requirement("INK", "PANEL", contrast_check.AA_TEXT),),
        exempt={"INK": (_exemption("FAINT"),)},
    )

    report = contrast_check.analyze(_repo(tmp_path))

    assert not report.errors
    assert report.exempt_and_required == ()


@pytest.mark.parametrize(
    ("cited", "message"),
    [
        pytest.param("`_nothing`", "which no module under", id="unknown symbol"),
        pytest.param("simulation_view.py:12", "a line number", id="line number"),
    ],
)
def test_an_exemption_cites_code_the_way_a_requirement_does(
    tmp_path: Path, declare, cited: str, message: str
) -> None:
    """An exemption's `why` rots exactly as a requirement's does, so it is resolved the same way."""
    declare((), exempt={"FAINT": (_exemption("PANEL", why=f"drawn by {cited}"),)})

    errors = contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS))

    assert len(errors) == 1
    assert "FAINT on PANEL (exempt, a fixture's ruling)" in errors[0]
    assert message in errors[0]


def test_an_exemption_citing_a_symbol_that_exists_is_quiet(tmp_path: Path, declare) -> None:
    declare((), exempt={"FAINT": (_exemption("PANEL", why="drawn by `mount`"),)})

    assert contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS)) == ()


def test_a_requirement_met_by_either_channel(tmp_path: Path, declare) -> None:
    """PL-GNN1. The badge case: an edge carried by the fill *or* by the border.

    Both halves matter. Passing on a candidate that is not the first is what a
    single-pair requirement could not express - it reported the sevoflurane
    badge as a shortfall while that badge's border stood at 10.70:1 against
    the page. Failing when every channel is weak is what stops the new kind
    becoming an excuse: an element nobody can perceive by any of its channels
    is a shortfall however many channels it declares.

    The fixture reproduces the shipped shape rather than inventing one.
    `demoflurane.foreground` is white on a white surface - 1.00:1, the
    near-invisible border isoflurane and desflurane really have - while the
    fill behind it stands at 6.52:1.
    """
    repo = _repo(tmp_path)
    declare(
        (
            _either(
                ("demoflurane.foreground", "demoflurane.fill"), "PANEL", contrast_check.AA_NON_TEXT
            ),
        )
    )

    carried = contrast_check.analyze(repo)

    assert not carried.errors
    assert carried.results[0].meets
    assert carried.results[0].rounded == 6.52, "the best channel decides it, not the first"

    declare((_either(("demoflurane.foreground", "FAINT"), "PANEL", contrast_check.AA_NON_TEXT),))

    weak = contrast_check.analyze(repo)

    assert weak.errors
    assert weak.results[0].rounded == 2.32, "the best of two weak channels is still the best"
    assert "demoflurane.foreground or FAINT on PANEL" in contrast_check.format_report(
        weak, matrix=False
    )


def test_a_two_channel_shortfall_is_excused_under_both_names(tmp_path: Path, declare) -> None:
    """A disjunction is keyed by what the report prints, so its entry is findable."""
    declare(
        (_either(("demoflurane.foreground", "FAINT"), "PANEL", contrast_check.AA_NON_TEXT),),
        {("demoflurane.foreground or FAINT", "PANEL"): _listed(2.32)},
    )

    report = contrast_check.analyze(_repo(tmp_path))

    assert not report.errors
    assert "PL-DDDD" in contrast_check.format_report(report, matrix=False)


def test_a_renamed_constant_is_an_error_rather_than_a_skipped_check(
    tmp_path: Path, declare
) -> None:
    """A requirement naming a color nobody defines would otherwise pass unread."""
    declare((_requirement("DELETED_COLOR", "PANEL", contrast_check.AA_TEXT),))

    report = contrast_check.analyze(_repo(tmp_path))

    assert report.errors
    assert report.missing == ("DELETED_COLOR",)
    assert "absent from the palette" in contrast_check.format_report(report, matrix=False)


def test_the_verdict_is_judged_at_the_precision_it_is_printed_at(tmp_path: Path, declare) -> None:
    """`#767676` on white is 4.5422 - it must not read as 4.54 and fail 4.5."""
    theme = THEME_SOURCE.replace('FAINT = "#AAAAAA"', 'FAINT = "#767676"')
    declare((_requirement("FAINT", "PANEL", contrast_check.AA_TEXT),))

    report = contrast_check.analyze(_repo(tmp_path, theme=theme))

    assert not report.errors


# --- citations into the code ------------------------------------------------


def test_the_symbol_reader_finds_every_kind_of_name_a_description_can_cite(tmp_path: Path) -> None:
    """Constants, classes, methods - sync and async - and `self.X` attributes."""
    symbols = contrast_check.read_symbols(_repo(tmp_path, view=VIEW_WITH_SYMBOLS))

    assert {"PANEL", "TRACE_ONE", "SimulationView", "mount", "_run_render_timer"} <= symbols
    assert "_status_text" in symbols, "an attribute a control is built into is citable"
    assert "_no_such_symbol" not in symbols


def test_a_citation_that_resolves_is_quiet(tmp_path: Path, declare) -> None:
    """A checker that fires on correct work gets disabled, which is worse than none."""
    declare((_requirement("INK", "PANEL", 4.5, why="the run-status word (`_status_text`)"),))

    assert contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS)) == ()


def test_a_cited_symbol_that_does_not_exist_is_an_error(tmp_path: Path, declare) -> None:
    """The regression guard for PL-GJDW: a renamed symbol must not fail silently."""
    declare((_requirement("INK", "PANEL", 4.5, why="drawn by `_renamed_away`"),))

    errors = contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS))

    assert len(errors) == 1
    assert "_renamed_away" in errors[0]


@pytest.mark.parametrize("cited", ["simulation_view.py:320", "simulation_view.py:248-257"])
def test_a_line_number_citation_is_refused(tmp_path: Path, declare, cited: str) -> None:
    """Both forms the table used to carry. PL-GJDW: every one of them had rotted."""
    declare((_requirement("INK", "PANEL", 4.5, why=f"the slider track ({cited})"),))

    errors = contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS))

    assert len(errors) == 1
    assert cited in errors[0]


def test_an_unresolved_citation_fails_the_run(tmp_path: Path, declare) -> None:
    """It is an error, not an advisory: `make check` has to stop on it."""
    declare((_requirement("INK", "PANEL", 4.5, why="drawn by `_renamed_away`"),))

    assert contrast_check.analyze(_repo(tmp_path, view=VIEW_WITH_SYMBOLS)).errors


@pytest.mark.parametrize("span", ["`docs/MODEL.md`", "`.claude/rules/ui-color.md`"])
def test_a_backticked_path_is_not_read_as_a_symbol(tmp_path: Path, declare, span: str) -> None:
    """Descriptions cite documents as well as code; only bare names are symbols."""
    declare((_requirement("INK", "PANEL", 4.5, why=f"required by {span}"),))

    assert contrast_check.check_citations(_repo(tmp_path, view=VIEW_WITH_SYMBOLS)) == ()


# --- what nothing measures --------------------------------------------------


def test_the_exempted_control_kinds_are_read_from_the_coverage_test(tmp_path: Path) -> None:
    """`PL-4L49`: the count comes from where the judgment is, sorted for a stable line."""
    names, errors = contrast_check.read_undeclared_controls(_repo(tmp_path))

    assert names == ("QScrollBar", "QSlider")
    assert errors == ()


def test_a_missing_coverage_test_is_an_error_rather_than_a_count_of_zero(tmp_path: Path) -> None:
    """A silent zero would restate the defect the count exists to report.

    "Nothing is unmeasured" and "I could not find out" are the two readings a
    bare `0` has, and they are opposite. So the tool says which.
    """
    root = _repo(tmp_path, controls=None)
    names, errors = contrast_check.read_undeclared_controls(root)

    assert names == ()
    assert any(contrast_check.CONTROL_EXEMPTION_NAME in message for message in errors)
    assert contrast_check.analyze(root).errors


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('NOTHING = {"QScrollBar": "chrome"}\n', id="no such name"),
        pytest.param("FOREGROUND_NOT_DECLARED = ()\n", id="not a mapping"),
        pytest.param("FOREGROUND_NOT_DECLARED = {QScrollBar: 'chrome'}\n", id="key is a name"),
    ],
)
def test_a_coverage_test_that_cannot_be_counted_is_an_error(tmp_path: Path, source: str) -> None:
    """Every way of losing the mapping is loud, because the tool cannot see the tree."""
    names, errors = contrast_check.read_undeclared_controls(_repo(tmp_path, controls=source))

    assert names == ()
    assert errors != ()


def test_the_report_line_says_how_many_controls_nothing_measures(
    tmp_path: Path, declare, capsys: pytest.CaptureFixture[str]
) -> None:
    """The headline carries the number, which is the whole of `PL-4L49`'s report half."""
    declare((_requirement("INK", "PANEL", 4.5),))

    assert contrast_check.main(["--root", str(_repo(tmp_path))]) == 0
    assert "2 control kinds declare no foreground" in capsys.readouterr().out


# --- the real palette -------------------------------------------------------


def test_the_shipped_palette_holds(capsys: pytest.CaptureFixture[str]) -> None:
    """The check `make check` runs, run here so a red palette fails the suite too."""
    assert contrast_check.main(["--root", str(REPO_ROOT)]) == 0
    assert "0 errors" in capsys.readouterr().out


def test_the_shipped_tree_states_what_nothing_measures() -> None:
    """The coupling holds against the real tree, not only against a fixture.

    `PL-4L49`: the kinds are named in an integration module this suite does not
    import - it would pull in the toolkit - so the count is read the way the
    tool reads it, and checked for a kind that is certainly there.
    """
    names, errors = contrast_check.read_undeclared_controls(REPO_ROOT)

    assert errors == ()
    assert "QScrollBar" in names


def test_the_run_status_text_is_checked_against_the_page_background() -> None:
    """The regression guard for PL-X0RG: this table once assumed the wrong surface.

    `mount()` puts the run-status word in a top-level `Column` with no
    background of its own, so it is drawn on `BACKGROUND`, not `PANEL`. The
    first version of this table asserted it against `PANEL` - the lighter of
    the two - which measured a pair that does not exist and let the real one
    pass unread. `BACKGROUND` is darker, so it is the binding surface wherever
    a color appears on both, and `MUTED` failed there by more than the panel
    measurement showed.
    """
    declared = {requirement.key for requirement in contrast_check.REQUIREMENTS}

    for foreground in ("MUTED", "ACCENT_TEXT", "WARNING"):
        assert (foreground, "BACKGROUND") in declared, (
            f"{foreground} is a run-status color drawn on the page background; "
            "a requirement naming only PANEL checks a pair that is not on screen"
        )


def test_muted_clears_the_text_minimum_on_both_surfaces() -> None:
    """PL-X0RG. It was 4.28 on the panel and 3.98 on the page background."""
    palette = contrast_check.read_palette(REPO_ROOT)

    for surface in ("PANEL", "BACKGROUND"):
        ratio = contrast_check.contrast_ratio(palette["MUTED"], palette[surface])
        assert round(ratio, 2) >= contrast_check.AA_TEXT, f"MUTED on {surface} is {ratio:.2f}"


def test_every_agent_badge_is_checked_as_fill_or_border() -> None:
    """PL-GNN1. Each badge is legible by a different one of its two channels.

    Sevoflurane by its border, isoflurane and desflurane by their fills. Three
    different accidents, which is the reason to declare both channels rather
    than pick whichever one happens to work today.

    The agents are read from the palette, not listed here, because the accident
    is the point: an agent added later whose fill is mid-tone and whose
    foreground is white is invisible by either channel, and nothing else in
    this file would notice that its badge had never been declared at all.
    """
    palette = contrast_check.read_palette(REPO_ROOT)
    declared = {
        requirement.key: requirement
        for requirement in contrast_check.REQUIREMENTS
        if isinstance(requirement, contrast_check.EitherRequirement)
    }
    # Read from the palette rather than named here, so that adding a fourth
    # agent to `theme.py` and declaring nothing for its badge fails this test
    # instead of passing unread.
    agents = sorted(name.removesuffix(".fill") for name in palette if name.endswith(".fill"))

    assert agents, "no agent schemes were read; this test would assert nothing"
    for agent in agents:
        key = (f"{agent}.fill or {agent}.foreground", "BACKGROUND")
        assert key in declared, f"{agent}'s badge is not declared as fill or border"
        best = max(
            contrast_check.contrast_ratio(palette[name], palette["BACKGROUND"])
            for name in declared[key].candidates
        )
        assert round(best, 2) >= contrast_check.AA_NON_TEXT, (
            f"{agent}'s badge is {best:.2f} by its best channel"
        )


def test_every_requirement_names_a_symbol_that_exists() -> None:
    """PL-GJDW. Fourteen line numbers were cited here and not one still landed.

    `test_the_shipped_palette_holds` covers this through `main`; it is asserted
    separately because the defect was in the descriptions rather than in the
    arithmetic, and a failure should say so.
    """
    assert contrast_check.check_citations(REPO_ROOT) == ()


@pytest.mark.reads_item_store
def test_every_known_shortfall_names_an_item_that_exists() -> None:
    """A shortfall excused by an id nobody filed is an excuse, not a plan."""
    filed = {
        path.name.split("-")[0] + "-" + path.name.split("-")[1]
        for path in (REPO_ROOT / "docs" / "items").glob("PL-*.md")
    }

    for pair, (item, _ratio) in contrast_check.KNOWN_SHORTFALLS.items():
        assert item in filed, f"{pair[0]} on {pair[1]} is excused by {item}, which is not filed"


def test_the_shipped_gridline_is_exempt_in_each_of_its_four_uses() -> None:
    """The gridline gray is the one exempt color, in each of its four uses (`PL-HKTB`).

    The exemption records a color that the criterion would otherwise fail: it is less than 3:1
    on the panel it is drawn on. Each of the four uses is named once, so nothing the constant
    draws is left where it was. The rule under each Area's header became a use with `PL-50PZ`.
    The rule between the sections of the page stopped being one with `PL-9YPR`, which removed
    the section it divided.
    """
    palette = contrast_check.read_palette(REPO_ROOT)
    uses = contrast_check.EXEMPT["GRIDLINE"]

    assert set(contrast_check.EXEMPT) == {"GRIDLINE"}
    assert len(uses) == 4
    assert {use.background for use in uses} == {"PANEL"}
    assert len({use.drawn_as for use in uses}) == 4, "each use is named once"
    assert all(use.ground and use.why for use in uses)
    assert (
        contrast_check.contrast_ratio(palette["GRIDLINE"], palette["PANEL"])
        < contrast_check.AA_NON_TEXT
    ), "an exemption for a colour that clears 3:1 anyway would be excusing nothing"
    assert "4 uses of 1 colour exempt from SC 1.4.11" in contrast_check.format_report(
        contrast_check.analyze(REPO_ROOT), matrix=False
    )


# --- dichromacy simulation, and the trace separation it is there for ---------


def test_the_neutral_axis_survives_every_dichromacy_simulation() -> None:
    """Brettel's reduced surface contains the neutral axis, so grays are fixed.

    The one property of the projection that is exact rather than approximate,
    which makes it the right thing to hold the transcribed coefficients to: a
    mistyped digit anywhere in the nine of a matrix, or a swapped row, moves a
    gray off itself. Asserted across the range rather than at one value
    because the two half-planes meet at this axis, so a gray also exercises
    the plane-selection branch on its boundary.
    """
    for level in range(0, 256, 5):
        grey = f"#{level:02X}{level:02X}{level:02X}"
        for model in contrast_check.DICHROMACY_TRANSFORMS:
            assert contrast_check.simulate_dichromacy(grey, model) == grey, (
                f"{model} moved the neutral grey {grey}"
            )


@pytest.mark.parametrize("model", ["protanopia", "deuteranopia"])
@pytest.mark.parametrize("primary", ["#FF0000", "#00FF00"])
def test_the_red_green_axis_collapses_for_a_protanope_and_a_deuteranope(
    model: str, primary: str
) -> None:
    """Both primaries land in the yellow region, which is the deficiency itself.

    A protanope and a deuteranope are missing one of the two long-wavelength
    pigments, so the red-green opponent signal is gone and both primaries
    project onto the yellow-blue axis the remaining pigments still carry. In
    sRGB that reads as a near-equal red and green channel over a much smaller
    blue one. This is the behavior the simulation exists to model, so a
    transform that left red red would be wrong in the way that matters here
    even if it were arithmetically self-consistent.
    """
    simulated = contrast_check.simulate_dichromacy(primary, model)
    red, green, blue = (int(simulated[index : index + 2], 16) for index in (1, 3, 5))

    assert abs(red - green) < 0.25 * max(red, green), f"{primary} kept a red-green difference"
    assert blue < 0.25 * max(red, green), f"{primary} did not lose its blue channel"


@pytest.mark.parametrize("bad", ["", "#12345", "not a color", "#GGGGGG"])
def test_a_malformed_color_is_refused_by_the_simulation_too(bad: str) -> None:
    """Same contract as `relative_luminance`: refuse rather than guess."""
    with pytest.raises(ValueError):
        contrast_check.simulate_dichromacy(bad, "protanopia")


def test_an_unknown_vision_model_is_refused() -> None:
    """A typo would otherwise silently pick one deficiency and report another."""
    with pytest.raises(ValueError, match="protanopia"):
        contrast_check.simulate_dichromacy("#DC2626", "protanomaly")


def test_as_seen_leaves_a_color_alone_under_normal_vision() -> None:
    """The uniform path over `VISION_MODELS` needs the identity to be one of them."""
    assert contrast_check.as_seen("#DC2626", "normal") == "#DC2626"
    assert contrast_check.VISION_MODELS[0] == "normal"


def test_every_trace_contrast_clears_the_floor_in_all_four_vision_models() -> None:
    """PL-GVXP. The floor a normal-vision check cannot see all of.

    `ALVEOLAR_COLOR` failed as displayed, at 2.93:1. `MUSCLE_COLOR` passed as
    displayed, at 3.19:1, and failed at 2.98:1 simulated for deuteranopia -
    which is the case that argues for measuring four models rather than one,
    because nothing about the shipped color said it was close.
    """
    palette = contrast_check.read_palette(REPO_ROOT)

    for name in contrast_check.TRACES:
        for model in contrast_check.VISION_MODELS:
            ratio = contrast_check.contrast_ratio(
                contrast_check.as_seen(palette[name], model), palette["PANEL"]
            )
            assert round(ratio, contrast_check.DISPLAY_DECIMALS) >= contrast_check.TRACE_FLOOR, (
                f"{name} is {ratio:.2f} against the panel under {model}"
            )


def test_a_trace_below_the_floor_in_one_model_alone_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, declare
) -> None:
    """The regression guard for the case that motivated the check.

    A trace that clears the floor as displayed and misses it under one
    simulated dichromacy has to fail, or the extra three models are decoration.
    `#D97706` is the muscle color this item replaced, at 3.19:1 as displayed
    and 2.98:1 for a deuteranope.
    """
    declare(())
    root = _repo(tmp_path, view=VIEW_SOURCE + '\nMUSCLE_COLOR = "#D97706"\n')
    monkeypatch.setattr(contrast_check, "TRACES", ("MUSCLE_COLOR",))

    report = contrast_check.analyze(root)

    assert report.errors
    assert [(name, model) for name, model, _ in report.below_trace_floor] == [
        ("MUSCLE_COLOR", "deuteranopia")
    ]


def test_a_trace_clearing_the_floor_everywhere_is_quiet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, declare
) -> None:
    """The shipped replacement, so the guard above is not passing by accident."""
    declare(())
    root = _repo(tmp_path, view=VIEW_SOURCE + '\nMUSCLE_COLOR = "#D17206"\n')
    monkeypatch.setattr(contrast_check, "TRACES", ("MUSCLE_COLOR",))

    assert contrast_check.analyze(root).below_trace_floor == ()


def test_a_run_failing_on_a_trace_alone_says_so_in_its_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, declare
) -> None:
    """PL-TP75. The verdict line counts from the list that decides the exit code.

    `below_trace_floor` was added to `Report.errors` and not to the count the
    header printed, so this run exited 1 under a line reading `0 errors`. The
    color is in the theme rather than the view, so the trace is the run's only
    error and a header counting anything else would read 0.
    """
    declare(())
    root = _repo(tmp_path, theme=THEME_SOURCE + 'MUSCLE_COLOR = "#D97706"\n')
    monkeypatch.setattr(contrast_check, "TRACES", ("MUSCLE_COLOR",))

    report = contrast_check.analyze(root)
    header = contrast_check.format_report(report, matrix=False).splitlines()[0]

    assert len(report.below_trace_floor) == report.error_count == 1
    assert header.endswith(", 1 errors"), header


def test_no_two_trace_contrasts_reach_the_non_text_minimum() -> None:
    """The finding the line styles exist for, pinned so it cannot quietly change.

    Not an aspiration that failed: it is unreachable. The 3:1 floor above caps
    every trace's luminance, and six traces cannot then be more than
    `separation_ceiling_above_floor` apart pairwise. A future palette that
    appeared to clear 3:1 here would mean the arithmetic had been broken rather
    than the problem solved, so this asserts the ceiling holds as well as the
    measured worst pair.
    """
    palette = contrast_check.read_palette(REPO_ROOT)
    ceiling = contrast_check.separation_ceiling_above_floor(
        len(contrast_check.TRACES), contrast_check.TRACE_FLOOR
    )

    assert ceiling < contrast_check.AA_NON_TEXT
    for first, second in combinations(contrast_check.TRACES, 2):
        for model in contrast_check.VISION_MODELS:
            ratio = contrast_check.contrast_ratio(
                contrast_check.as_seen(palette[first], model),
                contrast_check.as_seen(palette[second], model),
            )
            assert ratio < contrast_check.AA_NON_TEXT, (
                f"{first}/{second} reads {ratio:.2f} under {model}, which the bounded "
                "luminance axis does not admit"
            )


def test_the_worst_trace_contrast_pair_is_the_one_docs_model_records() -> None:
    """`docs/INTERFACE.md` prints this matrix, and a stale table there misleads.

    The whole of `docs/INTERFACE.md` § "The six compartment traces: what separates them"
    argues from the closest pair. Pinning it here means a
    color edit that changes which pair is closest fails the suite instead of
    leaving the document asserting a pair that is no longer the worst.
    """
    palette = contrast_check.read_palette(REPO_ROOT)
    worst = min(
        (
            contrast_check.contrast_ratio(
                contrast_check.as_seen(palette[first], model),
                contrast_check.as_seen(palette[second], model),
            ),
            first,
            second,
        )
        for first, second in combinations(contrast_check.TRACES, 2)
        for model in contrast_check.VISION_MODELS
    )

    assert round(worst[0], 2) == 1.05
    assert (worst[1], worst[2]) == ("VESSEL_RICH_COLOR", "FAT_COLOR")


# --- the MAC-awake band composite and the 1 MAC line (PL-GT8W, PL-6W49) -----


def test_a_fill_over_the_panel_blends_the_stored_values() -> None:
    """`INK` at 14% over white is `#E0E4E7`, the composite `PL-GT8W` measured the band at.

    Each channel is 255 * 0.86 + the ink's channel * 0.14, rounded: red
    255 * 0.86 + 36 * 0.14 = 224.34, green 255 * 0.86 + 59 * 0.14 = 227.56 and
    blue 255 * 0.86 + 83 * 0.14 = 230.92.
    """
    assert contrast_check.composite_over("#243B53", 0.14, "#FFFFFF") == "#E0E4E7"
    assert contrast_check.composite_over("#243B53", 0.0, "#FFFFFF") == "#FFFFFF"
    assert contrast_check.composite_over("#243B53", 1.0, "#FFFFFF") == "#243B53"


@pytest.mark.parametrize("opacity", [-0.01, 1.01])
def test_an_opacity_outside_zero_to_one_is_refused(opacity: float) -> None:
    with pytest.raises(ValueError, match="opacity"):
        contrast_check.composite_over("#243B53", opacity, "#FFFFFF")


def test_the_palette_derives_the_band_composite_from_the_theme(tmp_path: Path) -> None:
    """The composite comes from the band color, its opacity and the panel, so none is copied."""
    root = _repo(
        tmp_path,
        theme=THEME_SOURCE + "\nMAC_AWAKE_BAND_COLOR = INK\nMAC_AWAKE_BAND_FILL_OPACITY = 0.14\n",
    )

    palette = contrast_check.read_palette(root)

    assert palette[contrast_check.BAND_COMPOSITE] == "#E0E4E7"


def test_a_band_fill_that_drops_a_trace_below_the_floor_is_an_error(
    tmp_path: Path, declare
) -> None:
    """The band's old fill, which dropped the muscle trace to 2.68:1 inside the band (`PL-GT8W`).

    The requirement is the shipped one, so this also shows that the table
    measures the trace against the composite in every vision model.
    """
    (requirement,) = (
        each
        for each in contrast_check.REQUIREMENTS
        if isinstance(each, contrast_check.Requirement)
        and (each.foreground, each.background) == ("MUSCLE_COLOR", contrast_check.BAND_COMPOSITE)
    )
    declare((requirement,))
    theme = (
        THEME_SOURCE
        + "\nMAC_AWAKE_BAND_COLOR = INK\nMAC_AWAKE_BAND_FILL_OPACITY = 0.14\n"
        + 'MUSCLE_COLOR = "#D17206"\n'
    )
    root = _repo(tmp_path, theme=theme)

    report = contrast_check.analyze(root)

    (result,) = report.unexpected
    assert result.requirement == requirement
    # Muscle measures 2.68:1 as displayed and less under deuteranopia, where
    # the muscle trace is lightest against the panel (3.22:1 on white).
    assert result.model == "deuteranopia"
    assert result.rounded < 2.68
    assert "under deuteranopia" in contrast_check.format_report(report, matrix=False)


def test_a_requirement_held_in_every_model_fails_on_a_dichromacy_alone(
    tmp_path: Path, declare
) -> None:
    """A pair that passes as displayed and fails under one dichromacy is an error.

    `#DC2626` on white is 4.83:1 as displayed and 4.14:1 as a deuteranope sees
    it (`docs/INTERFACE.md`'s trace table), so a 4.5:1 minimum held in every
    model fails, and the same minimum held as displayed passes.
    """
    held = contrast_check.Requirement(
        "TRACE_TWO", "PANEL", 4.5, contrast_check.PROJECT_BAR, "a test pair", every_model=True
    )
    displayed = contrast_check.Requirement(
        "TRACE_TWO", "PANEL", 4.5, contrast_check.PROJECT_BAR, "a test pair"
    )
    root = _repo(tmp_path)

    declare((held,))
    (failed,) = contrast_check.analyze(root).unexpected
    declare((displayed,))
    passed = contrast_check.analyze(root).unexpected

    assert failed.model == "deuteranopia"
    assert failed.rounded == 4.14
    assert passed == ()


def test_the_palette_derives_the_preview_composites_from_the_theme(tmp_path: Path) -> None:
    """The preview fill over the panel, and the darker of its two stackings with the band.

    Each channel is the lower color's * (1 - opacity) + the fill's * opacity,
    rounded. `#59728A` at 10% over white is `#EEF1F3`. Over the band
    composite `#E0E4E7` it is 224 * 0.9 + 89 * 0.1 = 210.5, which Python
    rounds to the even 210, then 216.6 and 221.7: `#D2D9DE`. `INK` at 14% over
    the preview composite is 238 * 0.86 + 36 * 0.14 = 209.72, then 215.52 and
    220.6: `#D2D8DD`, which is the darker of the two.
    """
    root = _repo(
        tmp_path,
        theme=THEME_SOURCE
        + "\nMAC_AWAKE_BAND_COLOR = INK\nMAC_AWAKE_BAND_FILL_OPACITY = 0.14\n"
        + 'PREVIEW_REGION_COLOR = "#59728A"\nPREVIEW_REGION_FILL_OPACITY = 0.10\n',
    )

    palette = contrast_check.read_palette(root)

    assert palette[contrast_check.PREVIEW_COMPOSITE] == "#EEF1F3"
    assert palette[contrast_check.BAND_AND_PREVIEW_COMPOSITE] == "#D2D8DD"


def test_every_trace_clears_the_floor_inside_the_shipped_band() -> None:
    """Each trace reaches 3:1 against the band's fill, in all four vision models."""
    report = contrast_check.analyze(REPO_ROOT)
    for fill in (
        contrast_check.BAND_COMPOSITE,
        contrast_check.PREVIEW_COMPOSITE,
        contrast_check.BAND_AND_PREVIEW_COMPOSITE,
    ):
        declared = {
            requirement.foreground
            for requirement in contrast_check.REQUIREMENTS
            if isinstance(requirement, contrast_check.Requirement)
            and requirement.background == fill
            and requirement.every_model
        }
        assert declared == set(contrast_check.TRACES), fill
    assert [
        result.requirement.key
        for result in report.unexpected
        if result.requirement.background.endswith("_COMPOSITE")
    ] == []


@pytest.mark.parametrize("reference", ["ONE_MAC_LINE_COLOR", "MAC_AWAKE_BAND_COLOR"])
def test_each_chart_reference_is_held_apart_from_the_fat_trace(reference: str) -> None:
    """`PL-6W49`: each pair is declared in every model, and fat colors that fail it are refused.

    The old gray fat trace failed against the 1 MAC line, and the first ochre
    chosen for it, `#5D4710`, failed against the band's `INK` edges.
    """
    (requirement,) = (
        each
        for each in contrast_check.REQUIREMENTS
        if isinstance(each, contrast_check.Requirement)
        and (each.foreground, each.background) == ("FAT_COLOR", reference)
    )
    palette = contrast_check.read_palette(REPO_ROOT)

    def worst(fat: str) -> float:
        return min(
            contrast_check.contrast_ratio(
                contrast_check.as_seen(fat, model),
                contrast_check.as_seen(palette[reference], model),
            )
            for model in contrast_check.VISION_MODELS
        )

    assert requirement.every_model
    assert worst(palette["FAT_COLOR"]) >= requirement.minimum
    assert min(worst("#64748B"), worst("#5D4710")) < requirement.minimum


def test_the_separation_ceiling_falls_once_every_trace_must_clear_the_panel() -> None:
    """The bound that `docs/INTERFACE.md` and `.claude/rules/ui-color.md` both quote.

    `docs/INTERFACE.md` quotes it in § "The six compartment traces: what separates them".

    Holding a trace to 3:1 against a white panel caps its luminance at 0.30,
    which shortens the axis six traces spread along: 1.84 unconstrained, 1.48
    with the floor. The direction is the point - the floor makes color a
    *weaker* channel, not a stronger one.
    """
    unconstrained = contrast_check.separation_ceiling(6)
    constrained = contrast_check.separation_ceiling_above_floor(6, contrast_check.AA_NON_TEXT)

    assert round(unconstrained, 2) == 1.84
    assert round(constrained, 2) == 1.48
    assert constrained < unconstrained
    # A floor of 1:1 admits every color, so the two definitions must agree.
    assert contrast_check.separation_ceiling_above_floor(6, 1.0) == pytest.approx(unconstrained)


@pytest.mark.parametrize("count, floor", [(1, 3.0), (6, 0.5)])
def test_a_constrained_ceiling_refuses_arguments_it_cannot_answer(count: int, floor: float) -> None:
    """One trace has no pair, and a contrast ratio has no value below 1:1."""
    with pytest.raises(ValueError):
        contrast_check.separation_ceiling_above_floor(count, floor)


def test_the_two_agent_fills_iso_5360_makes_inseparable_stay_measured() -> None:
    """These four numbers are printed in the interface document, and were once printed wrongly.

    `docs/INTERFACE.md` § "Color as a cue: agent colors and the alert color" prints them.
    ISO 5360 fixes isoflurane's purple and desflurane's blue, so the pair is
    not this project's to re-pick and the mitigation is that the agent name is
    always drawn alongside. What is this project's to keep honest is the claim
    about how bad the pair is: the document said the simulated ratios fell to
    1.1-1.4, and measured they run 1.06 to 1.48 - wrong at both ends, and wrong
    in direction for protanopia, where the pair separates rather than
    collapsing. The conclusion did not change, which is exactly why nobody
    re-measured it for a year.
    """
    palette = contrast_check.read_palette(REPO_ROOT)
    measured = {
        model: round(
            contrast_check.contrast_ratio(
                contrast_check.as_seen(palette["isoflurane.fill"], model),
                contrast_check.as_seen(palette["desflurane.fill"], model),
            ),
            2,
        )
        for model in contrast_check.VISION_MODELS
    }

    assert measured == {
        "normal": 1.09,
        "protanopia": 1.48,
        "deuteranopia": 1.06,
        "tritanopia": 1.11,
    }


# --- colors live in the theme (PL-2CS8) -------------------------------------


def test_a_color_declared_in_the_view_is_refused(tmp_path: Path) -> None:
    """The convention PL-2CS8 established, held by the tool rather than by habit.

    A `#RGB` is a color too, though not one this tool can measure, so it is
    refused here rather than going unread (PL-PXT7).
    """
    root = _repo(tmp_path, view=VIEW_SOURCE + '\nSTRAY = "#123456"\nSHORT = "#0AF"\n')

    misplaced = contrast_check.check_colors_live_in_the_theme(root)

    assert any("STRAY" in message for message in misplaced)
    assert any("SHORT" in message for message in misplaced)
    assert any("theme.py" in message for message in misplaced)


def test_a_view_color_aliasing_a_theme_name_is_refused_too(tmp_path: Path) -> None:
    """Resolution runs against the theme first, so an alias cannot slip through.

    `STRAY = INK` carries no `#` of its own; only resolving it against the
    theme's palette shows it is a color at all.
    """
    root = _repo(tmp_path, view=VIEW_SOURCE + "\nSTRAY = INK\n")

    assert any(
        "STRAY" in message for message in contrast_check.check_colors_live_in_the_theme(root)
    )


def test_a_non_color_string_in_the_view_is_left_alone(tmp_path: Path) -> None:
    """`NOT_A_COLOUR = "solid"` is a dash style, and the rule is about colors."""
    assert contrast_check.check_colors_live_in_the_theme(_repo(tmp_path)) == ()


def test_a_misplaced_color_fails_the_build(tmp_path: Path, declare) -> None:
    """An advisory would not hold a convention; this has to be an error."""
    declare(())
    root = _repo(tmp_path, view=VIEW_SOURCE + '\nSTRAY = "#123456"\n')

    report = contrast_check.analyze(root)

    assert report.errors
    assert "Colors declared outside the theme" in contrast_check.format_report(report, matrix=False)


def test_the_shipped_view_declares_no_color() -> None:
    """The real tree, which is what PL-2CS8 actually changed."""
    assert contrast_check.check_colors_live_in_the_theme(REPO_ROOT) == ()


# --- every color the theme declares is named (PL-JXH1) ----------------------

NAMING_THEME = '''"""Miniature theme whose every color one of the two tables can name."""

PANEL = "#FFFFFF"
INK = "#243B53"
RULING = "#D9E2EC"
FIRST_ALIAS = INK
SECOND_ALIAS = FIRST_ALIAS
'''


def test_a_theme_whose_every_colour_is_named_is_quiet(tmp_path: Path, declare) -> None:
    """A foreground, a surface, an exempt color, and an alias of an alias."""
    declare(
        (_requirement("INK", "PANEL", 4.5),),
        exempt={"RULING": (_exemption("PANEL"),)},
        every_colour=True,
    )

    report = contrast_check.analyze(_repo(tmp_path, theme=NAMING_THEME, view=""))

    assert report.unnamed_colours == ()
    assert not report.errors


@pytest.mark.parametrize(
    ("added", "refused"),
    [
        # The probe that passed with 0 errors before this check.
        ('PROBE_COLOR = "#FEFEFE"', "PROBE_COLOR = #FEFEFE"),
        # Writing a measured value out again is a new color. Only an alias is not.
        ('PROBE_COLOR = "#243B53"', "PROBE_COLOR = #243B53"),
        ('PROBE_COLOR: str = "#FEFEFE"', "PROBE_COLOR = #FEFEFE"),
        (
            'AGENT_COLOR_SCHEMES = {"demo": AgentColorScheme(fill="#00629B", foreground=INK)}',
            "demo.fill = #00629B",
        ),
    ],
)
def test_a_colour_no_table_names_fails_the_build(
    tmp_path: Path, declare, added: str, refused: str
) -> None:
    declare(
        (_requirement("INK", "PANEL", 4.5),),
        exempt={"RULING": (_exemption("PANEL"),)},
        every_colour=True,
    )

    report = contrast_check.analyze(_repo(tmp_path, theme=f"{NAMING_THEME}{added}\n", view=""))

    assert f"  {refused}" in report.unnamed_colours
    assert report.errors
    assert refused in contrast_check.format_report(report, matrix=False)


def test_an_alias_of_an_unnamed_colour_is_refused_with_it(tmp_path: Path, declare) -> None:
    declare((), exempt={"RULING": (_exemption("PANEL"),)}, every_colour=True)

    unnamed = contrast_check.check_every_colour_is_named(
        _repo(tmp_path, theme=NAMING_THEME, view="")
    )

    assert unnamed == ("  INK = #243B53", "  FIRST_ALIAS = #243B53", "  SECOND_ALIAS = #243B53")


# --- every module under app/ is read (PL-BXB2) -------------------------------


def test_a_color_declared_in_any_other_app_module_is_measured(tmp_path: Path, declare) -> None:
    """`PL-JRS3`'s probe D1, which passed with `0 errors` when only two paths were read.

    A new chart-panel module declaring a selection color at about 1.1:1 on
    the panel. It has to be *measured* - the requirement naming it is
    evaluated and found short - and refused for being outside the theme,
    which is the same color reported twice for two different reasons.
    """
    declare((_requirement("SELECTION", "PANEL", 3.0),))
    root = _repo(tmp_path, chart_panel='SELECTION = "#F4F4F4"\n')

    report = contrast_check.analyze(root)

    assert "SELECTION" not in report.missing
    assert [result.requirement.label for result in report.unexpected] == ["SELECTION"]
    assert any("chart_panel.py" in message for message in report.misplaced_colors)
    assert report.errors


def test_a_symbol_defined_in_any_other_app_module_resolves(tmp_path: Path, declare) -> None:
    """`PL-JRS3`'s probe C: a class moving to its own module is not a broken citation.

    The 68 unresolved citations that probe produced were the tool reading the
    wrong module, not requirements pointing at nothing. `PL-B9PY` records the
    Qt view being built decomposed from the start, so this is the shape the
    port will leave.
    """
    declare((_requirement("INK", "PANEL", 4.5, why="drawn in `RunView`'s `mount`"),))
    root = _repo(tmp_path, run_view="class RunView:\n    def mount(self) -> None:\n        pass\n")

    assert contrast_check.check_citations(root) == ()


def test_the_theme_is_read_first_whatever_its_name_sorts_as(tmp_path: Path) -> None:
    """An alias of a theme name in a module that sorts before `theme.py` is still a color.

    `STRAY = INK` resolves only against a palette that already holds `INK`, so
    reading modules in bare path order would let a module named `aaa.py`
    alias a theme color unseen. The theme goes first, deliberately.
    """
    root = _repo(tmp_path, aaa="from anesthesia_sim.app.theme import INK\nSTRAY = INK\n")

    assert any(
        "STRAY" in message for message in contrast_check.check_colors_live_in_the_theme(root)
    )


def test_a_hex_literal_written_inline_outside_the_theme_is_refused(tmp_path: Path) -> None:
    """A literal in a call has no name a requirement could cite, so it can never be measured.

    Refused rather than measured, because measuring needs a name and the only
    way it gains one is by moving to the theme. The line is named so the
    reader does not have to search for a string of six hex digits.
    """
    view = VIEW_SOURCE + '\nCONTROLS = ft.Text("Paused", color="#123456")\n'

    misplaced = contrast_check.check_colors_live_in_the_theme(_repo(tmp_path, view=view))

    assert len(misplaced) == 1
    assert "#123456" in misplaced[0]
    assert "simulation_view.py:9" in misplaced[0]


def test_a_named_constant_is_reported_once_not_also_as_a_literal(tmp_path: Path) -> None:
    """`STRAY = "#123456"` is one offence, not a constant and a literal on the same line."""
    root = _repo(tmp_path, view=VIEW_SOURCE + '\nSTRAY = "#123456"\n')

    assert len(contrast_check.check_colors_live_in_the_theme(root)) == 1


def test_a_missing_theme_is_an_error_rather_than_an_empty_palette(tmp_path: Path) -> None:
    """A moved theme must not read as a tree with nothing to measure."""
    app = tmp_path / "src" / "anesthesia_sim" / "app"
    app.mkdir(parents=True)
    (app / "simulation_view.py").write_text(VIEW_SOURCE, encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="theme.py"):
        contrast_check.app_modules(tmp_path)


def test_the_report_says_how_many_modules_it_read(tmp_path: Path, declare) -> None:
    """What was read is stated, so a decomposed view being measured is visible."""
    declare(())
    report = contrast_check.analyze(_repo(tmp_path, chart_panel="WIDTH = 3\n"))

    assert report.modules_read == 3
    assert "3 modules read under src/anesthesia_sim/app/" in contrast_check.format_report(
        report, matrix=False
    )


def test_a_disabled_rule_no_requirement_cites_is_an_error(tmp_path: Path) -> None:
    """`PL-NGF7`: an authored disabled color that nothing measures is still refused.

    The scope decision says every disabled color is the platform style's
    *unless* this project declares one, in which case it owes a constant and a
    requirement. `SHEET` is cited by no requirement, so the color it writes is
    measured by nothing and the guard names what is owed.
    """
    root = _repo(tmp_path, qt_widgets='SHEET = "QPushButton:disabled { color: #BEBEBE; }"\n')

    report = contrast_check.analyze(root)

    assert any("qt_widgets.py" in message for message in report.author_styled_disabled)
    assert any("PL-NGF7" in message for message in report.author_styled_disabled)
    assert report.errors


def test_a_disabled_rule_a_requirement_cites_is_admitted(tmp_path: Path) -> None:
    """`PL-DHBX`: the remedy the scope decision named is what the guard now enforces.

    `transport_button_stylesheet` is cited by the MUTED-on-PANEL requirement, so
    the disabled label it writes is measured above and the rule is admitted. The
    test above and this one differ only in whether a requirement names the
    enclosing function, which is the whole of the check's rule.
    """
    root = _repo(
        tmp_path,
        qt_widgets=(
            "def transport_button_stylesheet():\n"
            '    return "QPushButton:disabled { color: #59728A; }"\n'
        ),
    )

    assert contrast_check.analyze(root).author_styled_disabled == ()


def test_set_palette_is_an_error(tmp_path: Path) -> None:
    """`PL-NGF7`: the other way to take the disabled colors back from the style."""
    root = _repo(
        tmp_path, qt_widgets="def build(widget, palette):\n    widget.setPalette(palette)\n"
    )

    report = contrast_check.analyze(root)

    assert any("setPalette" in message for message in report.author_styled_disabled)
    assert report.errors


def test_an_ordinary_enabled_stylesheet_is_not_a_disabled_rule(tmp_path: Path) -> None:
    """The guard is quiet where no disabled color is authored at all.

    Without this the tests above would pass against a check that fired on
    everything, and `make check` would be red for the wrong reason.
    """
    root = _repo(tmp_path, qt_widgets='SHEET = "QPushButton { color: #243B53; }"\n')

    assert contrast_check.analyze(root).author_styled_disabled == ()


def test_a_disabled_rule_joined_with_a_plus_is_read(tmp_path: Path) -> None:
    """`PL-QY94`: a rule split across two literals by a `+` is the one string Qt is handed.

    Adjacent literals and an f-string's pieces reach `ast` joined already, and
    Qt refuses a pseudo-state split by a line break or a comment, so a `+` is
    the one way to write a rule no literal holds whole. Each half alone holds
    no `:disabled`, and the uncited rule passed.
    """
    root = _repo(
        tmp_path,
        qt_widgets=(
            'def stray_stylesheet():\n    return "QPushButton:" + "disabled { color: #777; }"\n'
        ),
    )

    flagged = contrast_check.analyze(root).author_styled_disabled

    assert len(flagged) == 1
    assert "qt_widgets.py:2: a ':disabled' rule at `stray_stylesheet`" in flagged[0]


def test_a_docstring_naming_disabled_is_not_a_rule(tmp_path: Path) -> None:
    """`PL-QY94`: prose about the pseudo-state is no stylesheet, and draws no refusal.

    A docstring is a string standing as a statement, thrown away where it
    stands, as is one written as a comment, so nothing Qt is handed can be in
    either. A function whose docstring named `:disabled` was refused as though
    it wrote the rule; the rule it returns is still read.
    """
    root = _repo(
        tmp_path,
        qt_widgets=(
            '"""Qt paints a :disabled button from the palette; :!enabled is the same state."""\n'
            "\n"
            "def describe():\n"
            '    """Name the :disabled state, and write no rule for it."""\n'
            '    "a :disabled note, standing as a statement"\n'
            "    return None\n"
            "\n"
            "def uncited():\n"
            '    """Write the rule nothing cites."""\n'
            '    return "QPushButton:disabled { color: #777; }"\n'
        ),
    )

    flagged = contrast_check.analyze(root).author_styled_disabled

    assert len(flagged) == 1
    assert "qt_widgets.py:10: a ':disabled' rule at `uncited`" in flagged[0]


def test_a_not_enabled_rule_no_requirement_cites_is_an_error(tmp_path: Path) -> None:
    """`PL-PXT7`: `:!enabled` is the disabled state negated, so it owes what `:disabled` owes.

    Measured on Qt 6.11.2: `:!enabled`, `:DISABLED` and `:!ENABLED` each
    restyled a disabled `QPushButton`, since Qt reads a pseudo-state's name in
    any case, while `:!disabled` restyled it only enabled and `:! enabled`
    dropped the rule. Only the `:disabled` literal was read.
    """
    root = _repo(
        tmp_path,
        qt_widgets=(
            'NEGATED = "QPushButton:!enabled { color: #777; }"\n'
            'SHOUTED = "QPushButton:DISABLED { color: #777; }"\n'
            'ENABLED_ONLY = "QPushButton:!disabled { color: #777; }"\n'
            'SPACED = "QPushButton:! enabled { color: #777; }"\n'
        ),
    )

    flagged = contrast_check.analyze(root).author_styled_disabled

    assert len(flagged) == 2
    assert "qt_widgets.py:1: a ':!enabled' rule at `NEGATED`" in flagged[0]
    assert "qt_widgets.py:2: a ':DISABLED' rule at `SHOUTED`" in flagged[1]


def test_a_hex_colour_built_from_parts_or_inside_a_stylesheet_is_refused(tmp_path: Path) -> None:
    """`PL-PXT7`: a color outside the theme is refused wherever a string holds it.

    Only a literal that was exactly `#RRGGBB` was read, so a stylesheet's
    `color: #D9E2EC;` and a constant built as `"#D9E2" + "EC"` were neither
    measured nor refused. The constant is now read whole, so it is measured as
    well as placed; a color inside a longer string has no name to measure it
    by, so it is refused at the string's first line.
    """
    view = VIEW_SOURCE + (
        "\n"
        'LOOSE = "#D9E2EC"\n'
        'STRAY = "#D9E2" + "EC"\n'
        "def paint(w):\n"
        '    w.setStyleSheet("QLabel { color: #D9E2EC; }")\n'
        '    w.setStyleSheet("QLabel { background: #1D" + "2A3B; }")\n'
    )
    root = _repo(tmp_path, view=view)

    misplaced = contrast_check.check_colors_live_in_the_theme(root)

    assert len(misplaced) == 4
    assert "LOOSE is declared in" in misplaced[0]
    assert "STRAY is declared in" in misplaced[1]
    assert (
        "#D9E2EC is written inline at src/anesthesia_sim/app/simulation_view.py:12"
        in (misplaced[2])
    )
    assert (
        "#1D2A3B is written inline at src/anesthesia_sim/app/simulation_view.py:13"
        in (misplaced[3])
    )
    assert contrast_check.read_palette(root)["STRAY"] == "#D9E2EC"


def test_a_string_holding_no_six_digit_colour_is_left_alone(tmp_path: Path) -> None:
    """The quiet half: a theme name, a character reference, a longer run and prose are no color.

    `&#128512;` is a rich-text label's character reference rather than a
    color, a nine-character run is no six-digit color, and a docstring is
    prose; a stylesheet interpolating a theme constant is the form PL-2CS8
    asks for, and one joined to it with `+` that opens with an id selector
    is a stylesheet rather than a color declared outside the theme.
    """
    view = VIEW_SOURCE + (
        "\n"
        'TRANSPORT_STYLE = "#transport { color: " + INK + "; }"\n'
        "\n"
        "def paint(w):\n"
        '    """Draw the label in #D9E2EC, which the theme declares."""\n'
        '    w.setStyleSheet(f"QLabel {{ color: {INK}; }}")\n'
        '    w.setText("Smile &#128512;")\n'
        '    w.setObjectName("run#D9E2EC1")\n'
    )
    root = _repo(tmp_path, view=view)

    assert contrast_check.check_colors_live_in_the_theme(root) == ()
    assert "TRANSPORT_STYLE" not in contrast_check.read_palette(root)


def test_a_base_module_whose_path_git_would_quote_is_read(tmp_path: Path) -> None:
    """`PL-PXT7`: the base lists its modules with `-z`, so a name git would quote is read.

    Without it `git ls-tree` prints `"src/anesthesia_sim/app/vu\\303\\251.py"`,
    quotes and octal escapes included, which names no module, and the base's
    palette was read without `EXTRA` while the tree on disk held it.
    """
    root = _based(tmp_path, **{"vué": 'EXTRA = "#123456"\n'})

    assert contrast_check.read_base(root, "main").palette["EXTRA"] == "#123456"
    assert contrast_check.read_palette(root)["EXTRA"] == "#123456"
