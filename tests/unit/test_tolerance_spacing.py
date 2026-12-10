"""Tests for the checks in `tests/conftest.py` that refuse a tolerance that has no effect.

One check refuses a tolerance below the float spacing. The other refuses a
`rel` that pytest's default absolute limit, 1e-12, overrides.

The expected spacings are worked out from the IEEE 754 binary64 format rather
than taken from the module. A double has 52 fraction bits, so between 2**e and
2**(e + 1) the numbers are 2**(e - 52) apart. 100.0 lies between 2**6 and
2**7, so its neighbors are 2**-46, about 1.42e-14, away. 1.0 is a power of
two: the number above it is 2**-52 away and the number below it 2**-53.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

SPACING_AT_100 = 2.0**-46
SPACING_ABOVE_1 = 2.0**-52
SPACING_BELOW_1 = 2.0**-53


def test_a_tolerance_below_the_spacing_fails() -> None:
    with pytest.raises(
        pytest.fail.Exception,
        match=r"difference of 1e-15, .* the 1\.4210854715202004e-14 between 100\.0",
    ):
        assert 100.0 == pytest.approx(100.0, abs=1e-15)


def test_each_element_of_a_list_or_mapping_is_checked() -> None:
    with pytest.raises(pytest.fail.Exception, match="1.4210854715202004e-14"):
        assert [1.0, 100.0] == pytest.approx([1.0, 100.0], abs=1e-15)
    with pytest.raises(pytest.fail.Exception, match="1.4210854715202004e-14"):
        assert {"dial": 100.0} == pytest.approx({"dial": 100.0}, abs=1e-15)


def test_a_tolerance_equal_to_the_spacing_admits_the_neighbour() -> None:
    assert 100.0 + SPACING_AT_100 == pytest.approx(100.0, abs=SPACING_AT_100)
    assert -100.0 - SPACING_AT_100 == pytest.approx(-100.0, abs=SPACING_AT_100)
    with pytest.raises(pytest.fail.Exception, match="1.4210854715202004e-14"):
        assert 100.0 == pytest.approx(100.0, abs=math.nextafter(SPACING_AT_100, 0.0))


def test_the_smaller_gap_decides_at_a_power_of_two() -> None:
    between_the_gaps = 1.5 * SPACING_BELOW_1
    assert 1.0 + SPACING_ABOVE_1 == pytest.approx(1.0, abs=SPACING_ABOVE_1)
    assert 1.0 - SPACING_BELOW_1 == pytest.approx(1.0, abs=between_the_gaps)
    # The message names the gap below, 2**-53, about 1.11e-16.
    with pytest.raises(pytest.fail.Exception, match=r"1\.1102230246251565e-16"):
        assert 1.0 == pytest.approx(1.0, abs=0.5 * SPACING_BELOW_1)


def test_a_zero_tolerance_is_an_exact_check_written_on_purpose() -> None:
    assert 100.0 == pytest.approx(100.0, rel=0, abs=0)
    assert math.isclose(100.0, 100.0, rel_tol=0.0, abs_tol=0.0)


def test_the_default_tolerance_passes_at_every_scale() -> None:
    for expected in (1e-300, 1e-6, 1.0, 1e6, 1e300):
        assert expected == pytest.approx(expected)


def test_the_tolerance_is_pytests_own_combination_of_rel_and_abs() -> None:
    # Given both, pytest applies the larger, so rel=1e-17 on 100.0 with
    # abs=1e-12 allows 1e-12, which is above the spacing.
    assert 100.0 == pytest.approx(100.0, rel=1e-17, abs=1e-12)
    # At 1e6 the spacing is 2**-33, about 1.16e-10, above both 1e-11 and 1e-12.
    with pytest.raises(pytest.fail.Exception, match=r"1\.1641532182693481e-10"):
        assert 1e6 == pytest.approx(1e6, rel=1e-17)


def test_a_rel_limit_that_the_default_absolute_limit_overrides_fails() -> None:
    # rel=4.6e-15 at 1.3e-4 allows about 6e-19, but with no `abs` pytest
    # allows its default 1e-12 instead (PL-73TD).
    written = 4.6e-15 * 1.3e-4
    with pytest.raises(pytest.fail.Exception) as refusal:
        assert 1.3e-4 == pytest.approx(1.3e-4, rel=4.6e-15)
    assert str(refusal.value) == (
        "pytest.approx(0.00013, rel=4.6e-15) gives no `abs`, so pytest allows a difference "
        f"of 1e-12, its default absolute limit. That is larger than the {written!r} that "
        "`rel` allows at 0.00013, so the relative limit written here has no effect. Give "
        "`abs` as well: `abs=0` to keep only the relative limit, or a larger absolute limit "
        "with a comment that says where its number comes from (PL-73TD)."
    )


def test_each_element_is_checked_against_the_default_absolute_limit() -> None:
    # 1e6 * 1e-15 is 1e-9, above the default, but 1e-14 * 1e-15 is below it.
    with pytest.raises(pytest.fail.Exception, match=r"pytest\.approx\(1e-14, rel=1e-15\)"):
        assert [1e6, 1e-14] == pytest.approx([1e6, 1e-14], rel=1e-15)
    with pytest.raises(pytest.fail.Exception, match=r"pytest\.approx\(0\.0, rel=1e-09\)"):
        assert {"empty circuit": 0.0} == pytest.approx({"empty circuit": 0.0}, rel=1e-9)


def test_a_rel_limit_below_the_spacing_is_not_told_to_add_abs_zero() -> None:
    # 1e-3 lies between 2**-10 and 2**-9, so its neighbors are 2**-62 away.
    # rel=1e-17 allows 1e-20 there, and abs=0 would leave an exact check
    # (blind review of PL-73TD, F1).
    with pytest.raises(pytest.fail.Exception) as refusal:
        assert 1e-3 == pytest.approx(1e-3, rel=1e-17)
    message = str(refusal.value)
    assert f"also smaller than the {2.0**-62!r} between 0.001" in message
    assert f"give a limit of at least {2.0**-62!r}" in message
    assert "`abs=0` to keep only the relative limit" not in message


def test_giving_abs_lets_the_rel_limit_decide() -> None:
    expected = 1.3e-4
    outside_rel = expected + 1e-15
    assert outside_rel == pytest.approx(expected, rel=4.6e-15, abs=1e-12)
    assert outside_rel != pytest.approx(expected, rel=4.6e-15, abs=0)
    assert expected == pytest.approx(expected, rel=4.6e-15, abs=0)


def test_a_rel_limit_at_or_above_the_default_absolute_limit_is_left_alone() -> None:
    # At 1.0, rel=1e-12 gives exactly the default 1e-12, so the written limit decides.
    assert 1.0 + 0.5e-12 == pytest.approx(1.0, rel=1e-12)
    assert 1.0 + 2e-12 != pytest.approx(1.0, rel=1e-12)
    # At 2.0 the written limit, 2e-12, is the larger, and it is the one applied.
    assert 2.0 + 1.5e-12 == pytest.approx(2.0, rel=1e-12)


def test_isclose_called_from_a_test_is_checked() -> None:
    with pytest.raises(pytest.fail.Exception, match=r"math\.isclose.*1\.4210854715202004e-14"):
        math.isclose(100.0, 100.0, rel_tol=1e-18)
    with pytest.raises(pytest.fail.Exception, match="1.4210854715202004e-14"):
        math.isclose(1.0, 100.0, rel_tol=0.0, abs_tol=1e-15)


def test_isclose_called_from_outside_the_tests_is_left_alone() -> None:
    namespace: dict[str, object] = {"math": math}
    code = compile(
        "result = math.isclose(100.0, 100.0, rel_tol=1e-18)", "/elsewhere/module.py", "exec"
    )
    exec(code, namespace)
    assert namespace["result"] is True


def test_values_without_a_float_spacing_are_left_alone() -> None:
    assert Decimal("100") == pytest.approx(Decimal("100"), abs=Decimal("1e-30"))
    assert math.inf == pytest.approx(math.inf, abs=1e-300)


def test_an_invalid_tolerance_is_still_refused_by_pytest() -> None:
    with pytest.raises(ValueError, match="can't be negative"):
        assert 2.0 == pytest.approx(1.0, abs=-1.0)
    with pytest.raises(ValueError):
        math.isclose(1.0, 2.0, rel_tol=-1.0)


def test_the_printed_minimum_is_one_the_check_accepts() -> None:
    # A rounded minimum, such as 1.42e-14 for 1.4210854715202004e-14, would be
    # below the spacing and refused again (blind review of PL-NYFZ, F1).
    with pytest.raises(pytest.fail.Exception) as refusal:
        assert 100.0 == pytest.approx(100.0, abs=1e-15)
    printed = float(str(refusal.value).split("allow at least ")[1].split(",")[0])
    assert printed == SPACING_AT_100
    assert 100.0 == pytest.approx(100.0, abs=printed)


def test_two_ints_are_compared_exactly_and_left_alone() -> None:
    # pytest subtracts two ints exactly, so a limit of 1 admits 2**60 + 1, even
    # though the floats next to 2**60 are 256 and 128 away (blind review, F3).
    assert 2**60 + 1 == pytest.approx(2**60, abs=1)
    with pytest.raises(pytest.fail.Exception):
        assert 2.0**60 == pytest.approx(2**60, abs=1)
