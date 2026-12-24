"""Tests for per-project settings."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docket.config import Config, load


def test_defaults_apply_without_a_config_file(tmp_path: Path) -> None:
    """A project should not need a config file to use this."""
    assert load(tmp_path) == Config()


def test_settings_override_the_defaults(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text(
        '[docket]\nitems_dir = "backlog"\ntop_band_limit = 3\nsafety_classes = ["critical"]\n',
        encoding="utf-8",
    )
    config = load(tmp_path)

    assert config.items_dir == "backlog"
    assert config.top_band_limit == 3
    assert config.safety_classes == ("critical",)
    assert config.process_classes == Config().process_classes


def test_the_mutation_timeout_note_is_read_from_the_config_and_is_empty_by_default(
    tmp_path: Path,
) -> None:
    assert load(tmp_path).mutation_timeout_note == ""
    (tmp_path / "docket.toml").write_text(
        '[docket]\nmutation_timeout_note = "Run it again."\n', encoding="utf-8"
    )

    assert load(tmp_path).mutation_timeout_note == "Run it again."


def test_version_policy_defaults_to_inferring(tmp_path: Path) -> None:
    assert load(tmp_path).version_policy == "infer"


def test_a_project_can_require_the_version_to_be_named(tmp_path: Path) -> None:
    """Some projects version by capability crossed, which no class label carries."""
    (tmp_path / "docket.toml").write_text('[docket]\nversion_policy = "manual"\n', encoding="utf-8")

    assert load(tmp_path).version_policy == "manual"


def test_protected_paths_are_read_from_the_config(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text(
        '[docket]\nprotected_paths = ["src/core", "docs/MODEL.md"]\n', encoding="utf-8"
    )
    assert load(tmp_path).protected_paths == ("src/core", "docs/MODEL.md")


def test_retired_features_are_read_from_the_config(tmp_path: Path) -> None:
    """`PL-S0MB`: empty retires nothing, and a listed name reaches `check`."""
    assert load(tmp_path).retired_features == ()
    (tmp_path / "docket.toml").write_text(
        '[docket]\nretired_features = ["dev-tooling", "queue-hygiene"]\n', encoding="utf-8"
    )

    assert load(tmp_path).retired_features == ("dev-tooling", "queue-hygiene")


def test_the_feature_registry_is_read_from_the_file_the_config_names(tmp_path: Path) -> None:
    """`PL-Q3BN`: no setting keeps no registry, and a named one is read in its order."""
    assert load(tmp_path).feature_descriptions == ()
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "docs/features.toml"\n', encoding="utf-8"
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "features.toml").write_text(
        'chart-readout = "The chart."\n"v0.6.0-done-check" = "Gaps found at v0.6.0."\n',
        encoding="utf-8",
    )

    config = load(tmp_path)

    assert config.feature_descriptions == (
        ("chart-readout", "The chart."),
        ("v0.6.0-done-check", "Gaps found at v0.6.0."),
    )
    assert config.describe_feature("chart-readout") == "The chart."
    assert config.describe_feature("unlisted") == ""


def test_a_feature_registry_that_is_missing_or_undescribed_is_refused(tmp_path: Path) -> None:
    """Read as empty, either would pass every item while the setting looks applied."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "features.toml"\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="does not exist"):
        load(tmp_path)

    (tmp_path / "features.toml").write_text('chart-readout = ""\n', encoding="utf-8")
    with pytest.raises(ValueError, match="needs a one-line description"):
        load(tmp_path)


def test_a_folded_feature_redirects_only_to_a_described_one(tmp_path: Path) -> None:
    """`PL-LRWK`: a merged name points at the one to use, which must itself be listed."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "features.toml"\n', encoding="utf-8"
    )
    registry = tmp_path / "features.toml"
    registry.write_text(
        'chart-readout = "The chart."\nchart-axes = { use = "chart-readout" }\n', encoding="utf-8"
    )

    config = load(tmp_path)

    assert config.feature_aliases == (("chart-axes", "chart-readout"),)
    assert config.feature_redirect("chart-axes") == "chart-readout"
    assert config.describe_feature("chart-axes") == ""

    registry.write_text('chart-axes = { use = "chart" }\n', encoding="utf-8")
    with pytest.raises(ValueError, match="which it does not describe"):
        load(tmp_path)
    registry.write_text('chart-axes = { into = "chart" }\n', encoding="utf-8")
    with pytest.raises(ValueError, match="must be a description string or"):
        load(tmp_path)


def test_protected_paths_default_to_empty_which_disables_delegation(tmp_path: Path) -> None:
    """Fail closed: a project that never configured the partition gets no lane."""
    assert load(tmp_path).protected_paths == ()


def test_the_verify_cutover_reads_a_toml_date_literal(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text(
        "[docket]\nverify_required_at_close_from = 2026-08-30\n", encoding="utf-8"
    )
    assert load(tmp_path).verify_required_at_close_from == date(2026, 8, 30)


def test_the_verify_cutover_reads_a_quoted_date(tmp_path: Path) -> None:
    """Both spellings are natural to write and the difference is invisible."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\nverify_required_at_close_from = "2026-08-30"\n', encoding="utf-8"
    )
    assert load(tmp_path).verify_required_at_close_from == date(2026, 8, 30)


def test_a_malformed_verify_cutover_is_rejected_rather_than_ignored(tmp_path: Path) -> None:
    """A cutover silently dropped leaves the rule off in a project that turned it on."""
    (tmp_path / "docket.toml").write_text(
        "[docket]\nverify_required_at_close_from = 20260830\n", encoding="utf-8"
    )
    with pytest.raises(ValueError):
        load(tmp_path)


def test_the_verify_requirement_is_off_until_a_project_adopts_it(tmp_path: Path) -> None:
    assert load(tmp_path).verify_required_at_close_from is None


def test_workflow_paths_are_read_from_the_config(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text(
        '[docket]\nworkflow_paths = ["tools", ".claude"]\n', encoding="utf-8"
    )
    assert load(tmp_path).workflow_paths == ("tools", ".claude")


def test_workflow_paths_default_to_empty_which_disables_the_lanes(tmp_path: Path) -> None:
    """Fail closed: a lane that quietly answers from the whole queue is the bug."""
    assert load(tmp_path).workflow_paths == ()


def test_the_instruction_staleness_threshold_defaults_to_ninety(tmp_path: Path) -> None:
    """90 rather than 180, and the number is the decision (`PL-PHK4`).

    A threshold that first fires in about five months is a mechanism nobody
    can test until it matters; one that first fires in about ten weeks is
    validated by its own first firing, while the assertions it names are
    recent enough to be judged quickly. Pinned here so a later tidy-up back to
    a rounder number has to argue with this test.
    """
    assert load(tmp_path).instruction_stale_days == 90


def test_the_instruction_audit_is_off_until_a_project_names_its_files(tmp_path: Path) -> None:
    """Nothing in this package knows which files instruct a session."""
    assert load(tmp_path).instruction_paths == ()


def test_the_instruction_audit_settings_are_read_from_the_config(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text(
        "[docket]\n"
        "instruction_stale_days = 45\n"
        'instruction_paths = ["CLAUDE.md", ".claude/rules"]\n',
        encoding="utf-8",
    )
    config = load(tmp_path)

    assert config.instruction_stale_days == 45
    assert config.instruction_paths == ("CLAUDE.md", ".claude/rules")


@pytest.mark.parametrize(
    ("setting", "named"),
    [
        pytest.param('instruction_paths = "CLAUDE.md"', "instruction_paths", id="a string"),
        pytest.param('protected_paths = ["src/core", 1]', "protected_paths", id="a mixed list"),
        pytest.param('workflow_paths = "tools"', "workflow_paths", id="the lane setting"),
    ],
)
def test_a_list_setting_of_the_wrong_type_is_rejected_rather_than_defaulted(
    tmp_path: Path, setting: str, named: str
) -> None:
    """`PL-HTHC`. Each of these once read as the empty default, switching its guard off."""
    (tmp_path / "docket.toml").write_text(f"[docket]\n{setting}\n", encoding="utf-8")

    with pytest.raises(ValueError, match=f"^{named}: .* is not a list of strings$"):
        load(tmp_path)


@pytest.mark.parametrize(
    ("setting", "named"),
    [
        pytest.param(
            'check_command = ["make", "check"]', "check_command", id="a list for a string"
        ),
        pytest.param('top_band_limit = "12"', "top_band_limit", id="a string for a number"),
        pytest.param("top_band_limit = true", "top_band_limit", id="a bool for a number"),
    ],
)
def test_a_scalar_setting_of_the_wrong_type_is_rejected_rather_than_coerced(
    tmp_path: Path, setting: str, named: str
) -> None:
    """`PL-HTHC`. `str()` turned `["make", "check"]` into the command `['make', 'check']`."""
    (tmp_path / "docket.toml").write_text(f"[docket]\n{setting}\n", encoding="utf-8")

    with pytest.raises(ValueError, match=f"^{named}: "):
        load(tmp_path)


def test_an_unknown_key_in_the_docket_table_is_rejected(tmp_path: Path) -> None:
    """`PL-HTHC`. A misspelt `workflow_path` left the lanes off while the file named them."""
    (tmp_path / "docket.toml").write_text('[docket]\nworkflow_path = ["tools"]\n', encoding="utf-8")

    with pytest.raises(ValueError, match="no setting is named workflow_path$"):
        load(tmp_path)


def test_a_focus_that_names_no_lane_is_rejected(tmp_path: Path) -> None:
    """`PL-2CPD`. A misspelt focus would rank every lane while the file read as focused."""
    (tmp_path / "docket.toml").write_text('[docket]\nfocus = "products"\n', encoding="utf-8")

    with pytest.raises(ValueError, match="^focus: 'products' is not a lane"):
        load(tmp_path)


def test_a_focus_on_a_lane_loads(tmp_path: Path) -> None:
    (tmp_path / "docket.toml").write_text('[docket]\nfocus = "product"\n', encoding="utf-8")

    assert load(tmp_path).focus == "product"


def test_the_shipped_config_names_only_settings_load_reads() -> None:
    """The repository's own `docket.toml` loads under the stricter reading."""
    load(Path(__file__).resolve().parents[3])


@pytest.mark.parametrize("written", ["./docs/items", "docs/items/", ".//docs//items/"])
def test_a_dotted_store_path_loads_normalized(tmp_path: Path, written: str) -> None:
    """A leading `./` once hid every item file from the in-flight guard (`PL-F66M`)."""
    (tmp_path / "docket.toml").write_text(f'[docket]\nitems_dir = "{written}"\n', encoding="utf-8")

    assert load(tmp_path).items_dir == "docs/items"


@pytest.mark.parametrize(
    ("written", "read"), [("/srv/items/", "/srv/items"), ("../elsewhere//", "../elsewhere")]
)
def test_a_store_outside_the_checkout_keeps_its_meaning(
    tmp_path: Path, written: str, read: str
) -> None:
    """Only the spelling changes; `cli._tracked` gives such a store the empty prefix (`PL-3T2Q`)."""
    (tmp_path / "docket.toml").write_text(f'[docket]\nitems_dir = "{written}"\n', encoding="utf-8")

    assert load(tmp_path).items_dir == read


#: One row of `model-evidence.toml`, matching a perf-classed item of size S.
EVIDENCE_ROW = """
[[evidence]]
match = { class = "perf", effort = "S" }
model = "claude-sonnet-5-5"
effort = "high"
date = 2026-10-17
trial = "PL-T1T1"
n = 24
"""


def test_the_model_evidence_table_is_read_beside_docket_toml(tmp_path: Path) -> None:
    """`PL-3R6L`: the review writes the table, and `load` carries it to every reader."""
    (tmp_path / "model-evidence.toml").write_text(EVIDENCE_ROW, encoding="utf-8")

    (entry,) = load(tmp_path).model_evidence

    assert entry.match == (("class", "perf"), ("effort", "S"))
    assert (entry.model, entry.effort, entry.trial, entry.n) == (
        "claude-sonnet-5-5",
        "high",
        "PL-T1T1",
        24,
    )
    assert entry.evidence_date == date(2026, 10, 17)


def test_an_absent_or_empty_evidence_table_is_the_empty_table(tmp_path: Path) -> None:
    assert load(tmp_path).model_evidence == ()
    (tmp_path / "model-evidence.toml").write_text("# no trial has met its bar\n", encoding="utf-8")
    assert load(tmp_path).model_evidence == ()


def test_evidence_is_not_a_docket_toml_setting(tmp_path: Path) -> None:
    """The table has one home, so `docket.toml` cannot carry a second copy of it."""
    (tmp_path / "docket.toml").write_text("[docket]\nmodel_evidence = []\n", encoding="utf-8")

    with pytest.raises(ValueError, match="no setting is named model_evidence"):
        load(tmp_path)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (('trial = "PL-T1T1"\n', ""), "missing trial"),
        (("n = 24\n", 'n = 24\nnote = "x"\n'), "no key is named note"),
        (('class = "perf", effort = "S"', 'colour = "red"'), "not one of class"),
        (('effort = "S" }', 'effort = "XL" }'), "'XL', not one of S, M, L"),
        (("n = 24", "n = 0"), "at least 1"),
        (("date = 2026-10-17", 'date = "yesterday"'), "TOML date"),
        (('match = { class = "perf", effort = "S" }', "match = {}"), "at least one"),
    ],
)
def test_a_malformed_evidence_entry_is_refused_rather_than_skipped(
    tmp_path: Path, change: tuple[str, str], message: str
) -> None:
    """An entry that matches nothing while looking applied hides the recommendation it holds."""
    (tmp_path / "model-evidence.toml").write_text(EVIDENCE_ROW.replace(*change), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load(tmp_path)
