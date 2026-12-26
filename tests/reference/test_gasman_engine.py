"""This simulator's six tensions against Gas Man's own engine, for `PL-64NJ`.

Gas Man is the reference implementation this project's parameters come from
(`docs/MODEL.md` § "How sources are ranked"). Its engine was published at
<https://github.com/rasman/gasmanonline> under GPL-3.0, so the two programs can
now be run on the same case and compared. The numbers below are Gas Man's own
output, produced on 2026-12-26 by a throwaway GitHub job on this branch, from
its repository at commit `d3a2dd3`, run 51906541205. None of its code is in this
repository: the job cloned, built and ran it in a temporary directory outside
the checkout. `tests/reference/gasman_engine_scenarios.py` holds the scenarios
both programs ran and how each of them was made the same.

**What this comparison shows.** The two programs solve the same equations, and
every parameter they share is the same value. So a difference between their
output is either a difference between the two models or an error in one of the
two implementations. This file accounts for every difference down to 0.42%.

**What it cannot show.** Gas Man is not a patient. Agreement with it says
nothing about whether either program predicts a measured tension, which
`docs/MODEL.md` § "How the model compares with measurements in people" covers
and bounds. It also cannot check the MAC values, the vapor calculations or
anything outside the six tensions, because the comparison never reads them.

**The three differences the comparison found, and what each is worth.**

1. *Gas Man's own time step.* It advances each compartment with the others
   held at the values they had when the step began, over a breath of 6 s. This
   simulator advances all of them together every second, by the matrix
   exponential, which solves its equations exactly over the step
   (`core/uptake_system.py`, `_step_propagator`). Running Gas Man at the 100 ms
   step that is the smallest it accepts changes its own output by up to 24.7%
   in the first minute, so most of the first-minute gap between the two
   programs is this.
2. *The venous compartment.* Gas Man has none: it mixes the three tissue
   tensions by blood flow and calls the result the venous tension. This
   simulator fills a 1.222 L pool, which lags that mixture by its own time
   constant of 14.7 s at a cardiac output of 5 L/min. This is a real difference
   between the models, and `test_a_shrunk_venous_pool_reproduces_gas_mans_mixing`
   measures what it is worth: with the pool shrunk to the smallest volume the
   simulator accepts, 0.01 L, the two programs agree to within 0.42%.
3. *Single precision in Gas Man's slow compartments.* Gas Man stores
   `exp(-k dt)` for each compartment as a `float`. For muscle and fat at a
   100 ms step that exponent is within 2e-5 of 1, where a `float`'s spacing is
   1.19e-7, so `1 - exp(-k dt)` keeps only two or three digits.
   `gas_man_single_precision_rate_error` computes what that costs for each
   agent, and it accounts for the whole muscle and fat residual: the largest,
   isoflurane's fat at 2.38%, is predicted to 0.08 percentage points. At the
   6 s breath Gas Man ships with, the same calculation gives at most 0.06%, so
   this affects only the refined runs here and not Gas Man as it is used.

**How large an error these tests would catch.** The four fast compartments and,
once Gas Man's rounding is allowed for, the two slow ones agree with it to
0.42% at the worst sample and 0.16% from five minutes on, against a limit of
0.5%. So any change that moved a tension by more than about half a percent
would fail, which covers a wrong partition coefficient, compartment volume,
blood-flow fraction or cardiac output of that size, and any dropped or
mis-signed term. It would not catch an error below 0.4% in the first minute of
a run. One test here, `test_the_difference_a_user_of_both_programs_would_see`,
compares the two programs as they ship and so cannot be that tight: its
first-minute limit is 34%, because Gas Man's 6 s step alone moves muscle by
32.1% there. Its five-minute and ten-minute limits, 5% and 3.5%, are close to
the 4.60% and 3.28% measured.
"""

from __future__ import annotations

import pytest
from gasman_engine_scenarios import (
    COMPARTMENTS,
    SCENARIOS,
    GasManScenario,
    gas_man_single_precision_rate_error,
    our_trajectory,
)

from anesthesia_sim.core.numerical_envelope import MINIMUM_VOLUME_L

#: Gas Man's six tensions, as percents of one atmosphere, at the breath step it
#: ships with, 6 s. The compartments are in `COMPARTMENTS` order and the keys
#: are seconds since the start of the case.
AT_ITS_OWN_BREATH_STEP: dict[str, dict[int, tuple[float, ...]]] = {
    "sevoflurane_wash_in": {
        60: (1.23517, 0.513168, 0.0669524, 0.001454, 7.80534e-05, 0.0511502),
        120: (1.53367, 0.851949, 0.264372, 0.00651285, 0.000350528, 0.202116),
        300: (1.71896, 1.20167, 0.817455, 0.0294767, 0.00160052, 0.626667),
        600: (1.80303, 1.42552, 1.27708, 0.0766162, 0.00422454, 0.984625),
        1200: (1.85042, 1.55445, 1.52917, 0.178472, 0.0101581, 1.19491),
        1800: (1.86214, 1.58769, 1.58008, 0.277808, 0.0163329, 1.25185),
    },
    "isoflurane_wash_in": {
        60: (0.731819, 0.238971, 0.0343884, 0.000766028, 3.74572e-05, 0.0262753),
        120: (0.885359, 0.371358, 0.124457, 0.00317575, 0.000155734, 0.0951683),
        300: (0.969831, 0.532683, 0.366888, 0.0138552, 0.00068588, 0.28137),
        600: (1.01778, 0.66374, 0.588553, 0.0367173, 0.00184702, 0.454021),
        1200: (1.05148, 0.757131, 0.739384, 0.0885459, 0.00460364, 0.578146),
        1800: (1.06201, 0.787205, 0.780684, 0.140496, 0.00755617, 0.619062),
    },
    "desflurane_wash_in": {
        60: (3.72717, 1.71257, 0.277892, 0.00753062, 0.00042737, 0.212579),
        120: (4.7018, 2.98899, 1.11005, 0.0352154, 0.00200658, 0.8501),
        300: (5.37956, 4.29048, 3.26901, 0.165038, 0.00953539, 2.51473),
        600: (5.62017, 4.89753, 4.63298, 0.422599, 0.0250283, 3.59864),
        1200: (5.71009, 5.13572, 5.10746, 0.938465, 0.0585067, 4.05411),
        1800: (5.73396, 5.2051, 5.19229, 1.41016, 0.0925658, 4.20552),
    },
    "sevoflurane_low_flow_wash_in": {
        60: (0.243246, 0.0908964, 0.0106838, 0.000230992, 1.2399e-05, 0.00816199),
        120: (0.399331, 0.199778, 0.0526348, 0.00127243, 6.84573e-05, 0.0402356),
        300: (0.665598, 0.428117, 0.246562, 0.0082533, 0.000447394, 0.188899),
        600: (0.886786, 0.659018, 0.532727, 0.027971, 0.00153657, 0.41),
        1200: (1.0983, 0.893471, 0.841243, 0.0824714, 0.00465906, 0.654469),
        1800: (1.18998, 0.997176, 0.973275, 0.144367, 0.00839772, 0.766179),
    },
    "sevoflurane_wash_out": {
        600: (1.80303, 1.42552, 1.27708, 0.0766162, 0.00422454, 0.984625),
        1800: (1.86214, 1.58769, 1.58008, 0.277808, 0.0163329, 1.25185),
        1860: (0.627719, 1.07668, 1.51583, 0.286001, 0.016877, 1.20453),
        2100: (0.146599, 0.396051, 0.774594, 0.296011, 0.0178489, 0.643044),
        2700: (0.0351698, 0.0995805, 0.154112, 0.289334, 0.0185836, 0.170321),
        3600: (0.0166873, 0.0496008, 0.0532312, 0.265753, 0.0188577, 0.0894227),
    },
}

#: The same scenarios at the 100 ms step, the smallest Gas Man accepts
#: (`GasDoc.cpp`, `applyManualDt`). Nothing else about the runs differs.
AT_ITS_SMALLEST_STEP: dict[str, dict[int, tuple[float, ...]]] = {
    "sevoflurane_wash_in": {
        60: (1.25375, 0.550321, 0.0854581, 0.00188298, 0.000100273, 0.0652931),
        120: (1.5498, 0.881322, 0.292547, 0.00731902, 0.000390783, 0.223676),
        300: (1.72668, 1.21941, 0.844592, 0.0309342, 0.00166643, 0.647558),
        600: (1.80691, 1.43499, 1.29305, 0.0786825, 0.00430471, 0.99714),
        1200: (1.85146, 1.5571, 1.53358, 0.181028, 0.0102253, 1.19872),
        1800: (1.86256, 1.58879, 1.58162, 0.280526, 0.0163693, 1.25351),
    },
    "isoflurane_wash_in": {
        60: (0.740353, 0.255455, 0.0434933, 0.000980644, 4.91464e-05, 0.0332343),
        120: (0.892307, 0.384549, 0.137416, 0.00355179, 0.000178519, 0.105086),
        300: (0.974008, 0.5427, 0.380217, 0.0145333, 0.000737408, 0.291625),
        600: (1.02041, 0.670366, 0.598082, 0.0377072, 0.00194421, 0.461447),
        1200: (1.05245, 0.759659, 0.743058, 0.0897473, 0.00478281, 0.581166),
        1800: (1.06244, 0.788357, 0.782218, 0.141678, 0.00781036, 0.620457),
    },
    "desflurane_wash_in": {
        60: (3.79019, 1.84387, 0.355576, 0.00977921, 0.000564908, 0.272032),
        120: (4.76138, 3.10017, 1.22884, 0.0395985, 0.0022968, 0.941181),
        300: (5.40608, 4.34933, 3.36883, 0.172783, 0.0101628, 2.59202),
        600: (5.62939, 4.91934, 4.67388, 0.432226, 0.0260621, 3.63152),
        1200: (5.71168, 5.13971, 5.11388, 0.947948, 0.0601723, 4.06079),
        1800: (5.73477, 5.20721, 5.19489, 1.41867, 0.0948142, 4.20917),
    },
    "sevoflurane_low_flow_wash_in": {
        60: (0.248297, 0.099485, 0.0140073, 0.000306856, 1.6339e-05, 0.0107017),
        120: (0.408613, 0.21121, 0.0597759, 0.00146412, 7.81402e-05, 0.0456979),
        300: (0.679567, 0.443494, 0.260875, 0.00884225, 0.000475507, 0.199885),
        600: (0.901185, 0.674891, 0.550267, 0.0292445, 0.0015939, 0.423562),
        1200: (1.10857, 0.904894, 0.854881, 0.0848381, 0.00475612, 0.665266),
        1800: (1.1964, 1.00439, 0.981935, 0.147386, 0.0085096, 0.773311),
    },
    "sevoflurane_wash_out": {
        600: (1.80691, 1.43499, 1.29305, 0.0786825, 0.00430471, 0.99714),
        1800: (1.86256, 1.58879, 1.58162, 0.280526, 0.0163693, 1.25351),
        1860: (0.609532, 1.04058, 1.49875, 0.2883, 0.0168878, 1.19196),
        2100: (0.139215, 0.379214, 0.748583, 0.297314, 0.0178031, 0.623508),
        2700: (0.0334864, 0.0954194, 0.146536, 0.28978, 0.0184952, 0.164638),
        3600: (0.0165348, 0.0492191, 0.0524999, 0.265922, 0.0187505, 0.0888909),
    },
}

#: The compartments whose Gas Man exponent is far enough from 1.0 that single
#: precision does not reach them. At a 100 ms step the vessel-rich exponent is
#: 6e-4, five thousand times a `float`'s spacing near 1.0.
COMPARTMENTS_SINGLE_PRECISION_DOES_NOT_REACH: tuple[str, ...] = ("CKT", "ALV", "VRG", "VEN")

#: The two compartments it does reach, which the corrections below allow for.
COMPARTMENTS_SINGLE_PRECISION_REACHES: tuple[str, ...] = ("MUS", "FAT")

#: The cardiac output every scenario runs at, and the one the corrections below
#: were computed for. The corrections are proportional to it, so a scenario
#: added at another cardiac output needs its own, which is what
#: `test_the_stored_rounding_corrections_still_match_the_parameters` refuses.
CORRECTED_CARDIAC_OUTPUT_L_MIN = 5.0

#: What Gas Man's single precision cost each slow compartment, by agent and by
#: the step the run took, as `gas_man_single_precision_rate_error` computed it
#: from the parameters the two programs ran with on 2026-12-26.
#:
#: These are held as literals rather than computed in the comparison, because
#: the rounding is a jagged function of the exponent: change a stored partition
#: coefficient or volume by 1% and the correction moves by about as much as the
#: tension does, which would hide the very error the comparison is for. Held
#: here, a change to one of those parameters fails the comparison, and
#: `test_the_stored_rounding_corrections_still_match_the_parameters` says why.
SINGLE_PRECISION_RATE_ERROR: dict[tuple[str, str, int], float] = {
    ("sevoflurane", "MUS", 100): 0.002244516075162546,
    ("sevoflurane", "MUS", 6000): 2.5326989042361808e-05,
    ("sevoflurane", "FAT", 100): -0.005427399482743905,
    ("sevoflurane", "FAT", 6000): 0.0006197722840121856,
    ("isoflurane", "MUS", 100): -0.0013863948564391505,
    ("isoflurane", "MUS", 6000): -1.564494568160876e-05,
    ("isoflurane", "FAT", 100): 0.023824726206301695,
    ("isoflurane", "FAT", 6000): 0.0005748846292580366,
    ("desflurane", "MUS", 100): -0.0005905713040531475,
    ("desflurane", "MUS", 6000): -1.0203981619227418e-05,
    ("desflurane", "FAT", 100): 0.016543591337175752,
    ("desflurane", "FAT", 6000): -0.0003659499138057204,
}

# A numerical limit, from two sources that the module docstring derives. The
# larger is the residual lag of a 0.01 L venous pool, which is the smallest the
# simulator accepts and still not the no-volume mixing Gas Man does: 0.41% at
# the sample where the venous tension climbs fastest. The smaller is Gas Man's
# own error at a 100 ms step, its first-order step error of 0.03% and its single
# precision accumulated over 18,000 steps, about 0.01%. The worst sample of the
# 180 compared is 0.42%.
AGREEMENT_WITHOUT_THE_VENOUS_POOL = 5e-3

# A clinical limit, in the sense that it is what a user of both programs sees
# rather than what either implementation can achieve. Each entry is the first
# sample it applies from, and the limit from there on. The worst samples
# measured are 32.1% at one minute, 4.60% from five minutes and 3.28% from ten,
# so each limit is the next round figure above its own measurement.
# `docs/MODEL.md` § "This simulator against Gas Man's own program" publishes
# those measurements, so a change that breaks one of these limits has to change
# that section too.
AS_BOTH_PROGRAMS_SHIP = {60: 0.34, 300: 0.05, 600: 0.035}


def _label(scenario: GasManScenario) -> str:
    return scenario.label


@pytest.mark.parametrize("scenario", SCENARIOS, ids=_label)
def test_a_shrunk_venous_pool_reproduces_gas_mans_mixing(scenario: GasManScenario) -> None:
    """The four fast compartments match Gas Man once its step error is out of the way.

    Gas Man ran at 100 ms, and this simulator runs with its venous pool shrunk
    to the smallest volume it accepts, which stands in for Gas Man's instant
    venous mixing. What is left is the two programs solving the same equations,
    and they agree to 0.41%.
    """

    gas_man = AT_ITS_SMALLEST_STEP[scenario.label]
    ours = our_trajectory(scenario, venous_pool_volume_l=MINIMUM_VOLUME_L)

    for second in scenario.sample_times_s:
        for index, compartment in enumerate(COMPARTMENTS):
            if compartment not in COMPARTMENTS_SINGLE_PRECISION_DOES_NOT_REACH:
                continue

            assert ours[second][index] == pytest.approx(
                gas_man[second][index], rel=AGREEMENT_WITHOUT_THE_VENOUS_POOL, abs=0.0
            ), f"{compartment} at {second} s"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=_label)
def test_muscle_and_fat_match_once_gas_mans_rounding_is_allowed_for(
    scenario: GasManScenario,
) -> None:
    """The two slow compartments match Gas Man to the size of its own rounding.

    At a 100 ms step Gas Man's muscle and fat rates are out by the rounding of
    `1 - exp(-k dt)` in single precision, by 0.06% to 2.38% depending on the
    agent. Correcting its output by that predicted amount brings it within
    0.42% of this simulator, which is the same agreement the four fast
    compartments reach. So the prediction accounts for the whole residual, and
    neither model's tissue rates differ from the other's.
    """

    gas_man = AT_ITS_SMALLEST_STEP[scenario.label]
    ours = our_trajectory(scenario, venous_pool_volume_l=MINIMUM_VOLUME_L)

    for second in scenario.sample_times_s:
        for index, compartment in enumerate(COMPARTMENTS):
            if compartment not in COMPARTMENTS_SINGLE_PRECISION_REACHES:
                continue

            rounding = SINGLE_PRECISION_RATE_ERROR[scenario.agent_id, compartment, 100]
            without_rounding = gas_man[second][index] * (1.0 - rounding)

            assert ours[second][index] == pytest.approx(
                without_rounding, rel=AGREEMENT_WITHOUT_THE_VENOUS_POOL, abs=0.0
            ), f"{compartment} at {second} s"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=_label)
def test_refining_gas_mans_step_moves_it_toward_this_simulator(scenario: GasManScenario) -> None:
    """Gas Man's 6 s gap is mostly its own step error, not a difference of models.

    Wherever its two runs differ by more than 1%, the finer one is closer to
    this simulator. That holds at all 114 such samples. Both runs are corrected
    for their own single-precision rounding first, because in the fat
    compartment at 20 and 30 minutes the coarse run's step error and the fine
    run's rounding happen to point in opposite directions, and without the
    correction the coarse run looks closer at four samples.
    """

    at_breath_step = AT_ITS_OWN_BREATH_STEP[scenario.label]
    at_smallest_step = AT_ITS_SMALLEST_STEP[scenario.label]
    ours = our_trajectory(scenario, venous_pool_volume_l=MINIMUM_VOLUME_L)

    for second in scenario.sample_times_s:
        for index, compartment in enumerate(COMPARTMENTS):
            coarse = at_breath_step[second][index]
            fine = at_smallest_step[second][index]

            if compartment in COMPARTMENTS_SINGLE_PRECISION_REACHES:
                coarse *= 1.0 - SINGLE_PRECISION_RATE_ERROR[scenario.agent_id, compartment, 6000]
                fine *= 1.0 - SINGLE_PRECISION_RATE_ERROR[scenario.agent_id, compartment, 100]

            if not fine or abs(coarse - fine) / fine <= 0.01:
                continue

            mine = ours[second][index]
            assert abs(mine - fine) < abs(mine - coarse), f"{compartment} at {second} s"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=_label)
def test_the_difference_a_user_of_both_programs_would_see(scenario: GasManScenario) -> None:
    """Both programs as they ship differ by a third in the first minute and 3.3% after ten.

    This is the comparison a user makes: this simulator with its 1.222 L venous
    pool, against Gas Man at its 6 s breath. The first-minute difference is
    mostly Gas Man's step error and the rest is the venous pool, but a user
    reading two screens sees only the total. `docs/MODEL.md` § "This simulator
    against Gas Man's own program" states these figures.
    """

    gas_man = AT_ITS_OWN_BREATH_STEP[scenario.label]
    ours = our_trajectory(scenario)

    for second in scenario.sample_times_s:
        # The tightest limit whose sample time this sample has reached. `max`
        # would return the first and loosest at every sample, which is a limit
        # that never tightens and a test that holds nothing after one minute.
        limit = min(
            allowed
            for from_second, allowed in AS_BOTH_PROGRAMS_SHIP.items()
            if second >= from_second
        )

        for index, compartment in enumerate(COMPARTMENTS):
            assert ours[second][index] == pytest.approx(
                gas_man[second][index], rel=limit, abs=0.0
            ), f"{compartment} at {second} s"


def test_the_venous_tension_differs_by_a_fifth_in_the_first_minute() -> None:
    """The venous pool's effect is the difference the model specification singles out.

    `docs/MODEL.md` § "This simulator against Gas Man's own program" tells a
    user that the venous compartment is the one difference between the two
    models, and that at one minute into a wash-in the two venous tensions differ
    by about a fifth. This holds that figure rather than only bounding it. If a
    later change makes the two agree, this test fails and that section has to be
    rewritten.
    """

    venous = COMPARTMENTS.index("VEN")
    at_one_minute = [
        abs(
            our_trajectory(scenario)[60][venous]
            - AT_ITS_OWN_BREATH_STEP[scenario.label][60][venous]
        )
        / AT_ITS_OWN_BREATH_STEP[scenario.label][60][venous]
        for scenario in SCENARIOS
        if 60 in scenario.sample_times_s
    ]

    assert at_one_minute, "no scenario samples the first minute"
    assert max(at_one_minute) > 0.2


def test_the_stored_rounding_corrections_still_match_the_parameters() -> None:
    """Each stored correction is still the one the current parameters produce.

    `SINGLE_PRECISION_RATE_ERROR` was computed from the partition coefficients,
    volumes, blood-flow fractions and cardiac output that both programs ran
    with, and every scenario has to still run at that cardiac output. If one of
    those changes, Gas Man's stored output is for a different patient or a
    different agent, and the whole comparison has to be run again.
    This test is what says so, rather than leaving the next reader to work out
    why the comparison started failing.
    """

    for scenario in SCENARIOS:
        assert scenario.cardiac_output_l_min == CORRECTED_CARDIAC_OUTPUT_L_MIN, (
            f"{scenario.label} runs at another cardiac output, so its muscle and fat "
            "corrections are not the ones stored here"
        )

    for (agent_id, compartment, step_ms), stored in SINGLE_PRECISION_RATE_ERROR.items():
        # A rounding limit: the two sides are the same arithmetic on the same
        # inputs, so they agree to the last place unless a parameter moved.
        assert gas_man_single_precision_rate_error(
            agent_id, compartment, step_ms, CORRECTED_CARDIAC_OUTPUT_L_MIN
        ) == pytest.approx(stored, rel=1e-12, abs=0.0), f"{agent_id} {compartment} at {step_ms} ms"
