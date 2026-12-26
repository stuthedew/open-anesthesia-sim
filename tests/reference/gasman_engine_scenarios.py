"""The scenarios that both this simulator and Gas Man's own engine are run through.

`PL-64NJ` compares the two. Gas Man's engine is published at
<https://github.com/rasman/gasmanonline> under GPL-3.0, and this file never
reads or copies any of it: a throwaway GitHub job cloned that repository into a
temporary directory, built its command-line runner `gasman_run`, and ran the
scenarios this module writes. `test_gasman_engine.py` holds the numbers that
job produced and compares them with this simulator's own.

The job itself is not in this repository. It ran on 2026-12-26 and was removed
again, because it builds GPL-3.0 code and nothing in a normal check needs it.
`PL-64NJ` holds the whole of it, so that a later change to a shared parameter
can be answered by running it again.

The two programs solve the same equations. Each compartment's balance is the
same, with the same effective blood flow `cardiac output x blood:gas
coefficient` and the same tissue rate `blood flow / (volume x tissue:gas
coefficient)`. Four differences remain, and the comparison is designed so that
each one is either removed or named:

1. Gas Man has no venous compartment. It mixes the three tissue tensions by
   blood flow at each step and calls that the venous tension, where this
   simulator fills a 1.222 L pool, which lags the mixture it is filled from.
   This difference cannot be removed from either side.
2. Gas Man advances each compartment with the others held at the values they
   had when the step began, over one breath of 6 s, in single precision. This
   simulator advances all of them together, in double precision, every second.
   So each scenario runs through Gas Man twice: once at its own 6 s breath and
   once at the 100 ms step that is the smallest it accepts. The second run is
   close to the exact solution of Gas Man's own equations, so the difference
   between the two Gas Man runs is its step error, and what is left between the
   refined run and this simulator is difference 1 above.
3. Gas Man's uptake correction adds the volume taken up by the blood back into
   the circuit and alveolar balances. This simulator holds the alveolar volume
   fixed. The scenarios turn that correction off, because a scenario written in
   Gas Man's own JSON format can set its `uptake_enabled` flag.
4. Gas Man's stored breathing-circuit volume is 8 L and this simulator's is
   6 L. The job patches that one value in the copy of Gas Man's settings file
   it runs against, so both programs use this simulator's 6 L.

Every other value each program reads is already the same, and `check_ini`
proves it rather than assuming it: this simulator's stored partition
coefficients, compartment volumes and blood-flow fractions are Gas Man's own
figures, recorded in `src/anesthesia_sim/data/` with their sources.

Run as a module to write the scenarios, to check or patch the settings file, or
to print this simulator's own trajectories:

    python -m tests.reference.gasman_engine_scenarios write --to DIR [--step-ms MS]
    python -m tests.reference.gasman_engine_scenarios ini --from FILE --to FILE
    python -m tests.reference.gasman_engine_scenarios ours --to DIR
    python -m tests.reference.gasman_engine_scenarios compare \
        --shipped-step DIR --smallest-step DIR --to DIR
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from math import exp
from pathlib import Path
from typing import Final

from anesthesia_sim.core.blood import VenousBloodCompartment
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.numerical_envelope import CompartmentVolume
from anesthesia_sim.core.parameters import (
    load_agent_parameters,
    load_reference_adult_parameters,
    load_reference_circle_system_parameters,
)
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import AlveolarVentilation, CardiacOutput, FreshGasFlow
from anesthesia_sim.core.units import MILLISECONDS_PER_SECOND, SECONDS_PER_MINUTE
from anesthesia_sim.core.uptake_system import AgentUptakeSystem

#: The compartments both programs report, in the order Gas Man's output names
#: them. Gas Man writes an arterial column as well, which equals its alveolar
#: column because neither program models a shunt.
COMPARTMENTS: Final = ("CKT", "ALV", "VRG", "MUS", "FAT", "VEN")

#: What Gas Man calls the breathing circuit in its settings file.
INI_CIRCUIT_VOLUME_KEY: Final = "CKT"

#: The section of Gas Man's settings file that holds the compartment volumes.
INI_VOLUMES_SECTION: Final = "Volumes"

#: The time step Gas Man is asked to take, in milliseconds. It is its own
#: breath interval at 70 kg, so the scenarios ask for the step it is built
#: around rather than a finer one.
GASMAN_STEP_MS: Final = 6000

#: The smallest step Gas Man accepts (`GasDoc.cpp:287`). Running each scenario
#: at this step as well separates how much of the gap is Gas Man's own step
#: error from how much is a difference between the two models.
GASMAN_SMALLEST_STEP_MS: Final = 100

#: How often Gas Man writes a row, in seconds. Its engine never writes rows
#: faster than one step, and every sample time below is a multiple of this.
GASMAN_OUTPUT_INTERVAL_S: Final = 60


@dataclass(frozen=True)
class GasManScenario:
    """One case that both programs run.

    Attributes:
        label: The scenario's name, used as its file name and in the test.
        agent_id: Which agent file this simulator loads, and which agent name
            Gas Man is given.
        delivered_percent: The vaporizer dial, as a percent of one atmosphere.
        alveolar_ventilation_l_min: Alveolar ventilation.
        fresh_gas_flow_l_min: Fresh gas flow.
        cardiac_output_l_min: Cardiac output.
        stop_delivery_at_s: When the dial is turned to zero, or None where it
            stays where it started.
        sample_times_s: The times the comparison reads, in seconds.
    """

    label: str
    agent_id: str
    delivered_percent: float
    alveolar_ventilation_l_min: float
    fresh_gas_flow_l_min: float
    cardiac_output_l_min: float
    stop_delivery_at_s: int | None
    sample_times_s: tuple[int, ...]

    @property
    def duration_s(self) -> int:
        """Return how long the run lasts, which is its last sample time."""

        return self.sample_times_s[-1]

    def delivered_percent_at(self, second: int) -> float:
        """Return the dial at this second of the run."""

        if self.stop_delivery_at_s is not None and second >= self.stop_delivery_at_s:
            return 0.0

        return self.delivered_percent


def _minutes(*values: float) -> tuple[int, ...]:
    """Return these minute marks as seconds."""

    return tuple(int(value * SECONDS_PER_MINUTE) for value in values)


#: The five cases the comparison runs. The three wash-ins at Gas Man's own
#: default flows cover the three agents, whose solubilities set how fast each
#: compartment fills. The low-flow case is where the breathing circuit's own
#: time constant is longest, so it is where a difference in how the circuit is
#: solved would show. The wash-out case is where the venous pool differs most
#: from Gas Man's instant mixture, because the tissues are then the only source
#: of agent.
SCENARIOS: Final[tuple[GasManScenario, ...]] = (
    GasManScenario(
        label="sevoflurane_wash_in",
        agent_id="sevoflurane",
        delivered_percent=2.0,
        alveolar_ventilation_l_min=4.0,
        fresh_gas_flow_l_min=8.0,
        cardiac_output_l_min=5.0,
        stop_delivery_at_s=None,
        sample_times_s=_minutes(1, 2, 5, 10, 20, 30),
    ),
    GasManScenario(
        label="isoflurane_wash_in",
        agent_id="isoflurane",
        delivered_percent=1.2,
        alveolar_ventilation_l_min=4.0,
        fresh_gas_flow_l_min=8.0,
        cardiac_output_l_min=5.0,
        stop_delivery_at_s=None,
        sample_times_s=_minutes(1, 2, 5, 10, 20, 30),
    ),
    GasManScenario(
        label="desflurane_wash_in",
        agent_id="desflurane",
        delivered_percent=6.0,
        alveolar_ventilation_l_min=4.0,
        fresh_gas_flow_l_min=8.0,
        cardiac_output_l_min=5.0,
        stop_delivery_at_s=None,
        sample_times_s=_minutes(1, 2, 5, 10, 20, 30),
    ),
    GasManScenario(
        label="sevoflurane_low_flow_wash_in",
        agent_id="sevoflurane",
        delivered_percent=2.0,
        alveolar_ventilation_l_min=4.0,
        fresh_gas_flow_l_min=1.0,
        cardiac_output_l_min=5.0,
        stop_delivery_at_s=None,
        sample_times_s=_minutes(1, 2, 5, 10, 20, 30),
    ),
    GasManScenario(
        label="sevoflurane_wash_out",
        agent_id="sevoflurane",
        delivered_percent=2.0,
        alveolar_ventilation_l_min=4.0,
        fresh_gas_flow_l_min=8.0,
        cardiac_output_l_min=5.0,
        stop_delivery_at_s=int(30 * SECONDS_PER_MINUTE),
        sample_times_s=_minutes(10, 30, 31, 35, 45, 60),
    ),
)


def gasman_scenario(scenario: GasManScenario, step_ms: int = GASMAN_STEP_MS) -> dict[str, object]:
    """Return the scenario as Gas Man's own JSON, carrying this simulator's parameters.

    Gas Man's JSON format is the one that can turn its uptake correction off,
    which its sections-based CSV format cannot. Each value below is read from
    the file that owns it rather than written here, so that a change to a
    stored parameter reaches both programs.
    """

    agent = load_agent_parameters(scenario.agent_id)
    patient = load_reference_adult_parameters()

    settings: list[dict[str, object]] = [_gasman_setting(scenario, second=0)]

    if scenario.stop_delivery_at_s is not None:
        settings.append(_gasman_setting(scenario, second=scenario.stop_delivery_at_s))

    return {
        "description": f"PL-64NJ {scenario.label}",
        "params": {
            "patient": {
                "weight": {"unit": "kilograms", "value": float(patient.weight_kg)},
                "volumes": {
                    "vrg": float(patient.vessel_rich_volume_l),
                    "mus": float(patient.muscle_volume_l),
                    "fat": float(patient.fat_volume_l),
                    "alv": float(patient.alveolar_gas_volume_l),
                    "ven": float(patient.venous_pool_volume_l),
                },
                "flows": {
                    "vrg": float(patient.vessel_rich_perfusion_fraction),
                    "mus": float(patient.muscle_perfusion_fraction),
                    "fat": float(patient.fat_perfusion_fraction),
                },
            },
            "agents": [
                {
                    "name": agent.display_name,
                    "lambdaBlood": float(agent.blood_gas_partition_coefficient),
                    "lambdaVrg": float(agent.vessel_rich_tissue_gas_partition_coefficient),
                    "lambdaMus": float(agent.muscle_tissue_gas_partition_coefficient),
                    "lambdaFat": float(agent.fat_tissue_gas_partition_coefficient),
                }
            ],
            "dt_ms": step_ms,
        },
        "settings": settings,
    }


def _gasman_setting(scenario: GasManScenario, second: int) -> dict[str, object]:
    """Return one setting change, in Gas Man's JSON form.

    `uptake_enabled` is false because this simulator holds the alveolar volume
    fixed, and `vapor_enabled` is false because neither program adds the
    vaporized agent's own volume to the fresh gas flow. `return_enabled` stays
    true, because it is what makes Gas Man report a venous tension at all.
    """

    agent = load_agent_parameters(scenario.agent_id)

    return {
        "time": _clock(second),
        "va": scenario.alveolar_ventilation_l_min,
        "fgf": scenario.fresh_gas_flow_l_min,
        "co": scenario.cardiac_output_l_min,
        "circuit": "Semi",
        "flags": {"return_enabled": True, "uptake_enabled": False, "vapor_enabled": False},
        "agent_settings": [
            {"name": agent.display_name, "del": scenario.delivered_percent_at(second), "inject": 0}
        ],
    }


def _clock(second: int) -> str:
    """Return a time in the `H:MM:SS` form Gas Man's scenarios use."""

    return f"{second // 3600}:{second // 60 % 60:02d}:{second % 60:02d}"


def our_trajectory(
    scenario: GasManScenario, venous_pool_volume_l: float | None = None
) -> dict[int, tuple[float, ...]]:
    """Return this simulator's six tensions at each of the scenario's sample times.

    The tensions come back as percents of one atmosphere, in `COMPARTMENTS`
    order, which is how Gas Man writes them.

    `venous_pool_volume_l` replaces the reference adult's venous pool. The
    comparison passes the smallest volume the simulator accepts, to stand in for
    Gas Man's instant venous mixing, which has no volume at all. No patient has
    a 0.01 L venous pool, so this is a verification setting and not a patient.
    """

    system = AgentUptakeSystem.for_agent(scenario.agent_id)

    if venous_pool_volume_l is not None:
        system.patient.venous_blood = VenousBloodCompartment(
            volume_l=CompartmentVolume(venous_pool_volume_l, name="venous pool"),
            blood_gas_partition_coefficient=system.patient.blood_gas_partition_coefficient,
        )
    system.set_fresh_gas_flow(FreshGasFlow(scenario.fresh_gas_flow_l_min))
    system.set_alveolar_ventilation(AlveolarVentilation(scenario.alveolar_ventilation_l_min))
    system.set_cardiac_output(CardiacOutput(scenario.cardiac_output_l_min))
    system.set_delivered_concentration_percent(Percent(scenario.delivered_percent))

    sampled: dict[int, tuple[float, ...]] = {}
    wanted = set(scenario.sample_times_s)

    for second in range(SIMULATION_STEP_S, scenario.duration_s + 1, SIMULATION_STEP_S):
        if scenario.stop_delivery_at_s == second - SIMULATION_STEP_S:
            system.set_delivered_concentration_percent(Percent(0.0))

        system.advance()

        if second in wanted:
            sampled[second] = _tensions(system)

    return sampled


def gas_man_single_precision_rate_error(
    agent_id: str, compartment: str, step_ms: int, cardiac_output_l_min: float
) -> float:
    """Return how far Gas Man's tissue rate is out at `step_ms`, through single precision.

    Gas Man advances a tissue compartment by `target * (1 - f) + tension * f`,
    where `f` is `exp(-k dt)` held as a `float` (`GasDoc.cpp`, `ComputeTerms`
    and `Calc`). A `float` near 1.0 is spaced 1.19e-7 apart, so when `k dt` is
    smaller than that spacing the subtraction `1 - f` keeps only its first two
    or three digits, and the compartment fills at a rate that is out by the
    rounding rather than by the method. The muscle and fat compartments are
    where this bites: at a 100 ms step their exponents are 2e-5 and smaller.

    The result is signed: positive means Gas Man's rate is too fast, so its
    tension is above the exact solution while the compartment is still filling.

    The cardiac output is the scenario's own rather than the reference adult's,
    because the exponent is proportional to it: a scenario run at another
    cardiac output needs its own correction, and reading the stored default here
    would have corrected it by the wrong amount with nothing to refuse the
    mismatch.

    Raises:
        KeyError: `compartment` is not one of the three tissue groups. The
            circuit and alveolar exponents depend on flows that change during a
            run, and the venous tension is not computed this way at all.
    """

    agent = load_agent_parameters(agent_id)
    patient = load_reference_adult_parameters()
    volume, perfusion_fraction, tissue_gas = {
        "VRG": (
            patient.vessel_rich_volume_l,
            patient.vessel_rich_perfusion_fraction,
            agent.vessel_rich_tissue_gas_partition_coefficient,
        ),
        "MUS": (
            patient.muscle_volume_l,
            patient.muscle_perfusion_fraction,
            agent.muscle_tissue_gas_partition_coefficient,
        ),
        "FAT": (
            patient.fat_volume_l,
            patient.fat_perfusion_fraction,
            agent.fat_tissue_gas_partition_coefficient,
        ),
    }[compartment]

    effective_blood_flow_l_min = (
        cardiac_output_l_min
        * float(agent.blood_gas_partition_coefficient)
        * float(perfusion_fraction)
    )
    exponent = (
        effective_blood_flow_l_min
        * (step_ms / (MILLISECONDS_PER_SECOND * SECONDS_PER_MINUTE))
        / (float(volume) * float(tissue_gas))
    )
    exact = exp(-exponent)
    as_single_precision = float(struct.unpack("f", struct.pack("f", exact))[0])

    return ((1.0 - as_single_precision) - (1.0 - exact)) / (1.0 - exact)


def _tensions(system: AgentUptakeSystem) -> tuple[float, ...]:
    """Return the system's six tensions as percents, in `COMPARTMENTS` order."""

    vessel_rich, muscle, fat = system.patient.tissues

    return (
        float(system.circuit.inspired_partial_pressure_fraction) * 100.0,
        float(system.alveoli.partial_pressure_fraction) * 100.0,
        float(vessel_rich.partial_pressure_fraction) * 100.0,
        float(muscle.partial_pressure_fraction) * 100.0,
        float(fat.partial_pressure_fraction) * 100.0,
        float(system.patient.mixed_venous_partial_pressure_fraction) * 100.0,
    )


def ini_differences(text: str) -> Iterator[str]:
    """Yield a line for each value of Gas Man's settings file that this simulator stores otherwise.

    The comparison covers what both programs read: each agent's four partition
    coefficients, the four compartment volumes, and the three blood-flow
    fractions. Gas Man's breathing-circuit volume and its MAC values are left
    out, because those two differences are known and recorded in `PL-64NJ`.
    """

    stored = _ini_sections(text)
    patient = load_reference_adult_parameters()

    expected: dict[tuple[str, str], float] = {
        (INI_VOLUMES_SECTION, "ALV"): float(patient.alveolar_gas_volume_l),
        (INI_VOLUMES_SECTION, "VRG"): float(patient.vessel_rich_volume_l),
        (INI_VOLUMES_SECTION, "MUS"): float(patient.muscle_volume_l),
        (INI_VOLUMES_SECTION, "FAT"): float(patient.fat_volume_l),
        ("Ratio", "VRG"): float(patient.vessel_rich_perfusion_fraction) * 100.0,
        ("Ratio", "MUS"): float(patient.muscle_perfusion_fraction) * 100.0,
        ("Ratio", "FAT"): float(patient.fat_perfusion_fraction) * 100.0,
    }

    for scenario_agent in sorted({scenario.agent_id for scenario in SCENARIOS}):
        agent = load_agent_parameters(scenario_agent)
        section = agent.display_name
        expected[(section, "Lambda")] = float(agent.blood_gas_partition_coefficient)
        expected[(section, "VRG")] = float(agent.vessel_rich_tissue_gas_partition_coefficient)
        expected[(section, "MUS")] = float(agent.muscle_tissue_gas_partition_coefficient)
        expected[(section, "FAT")] = float(agent.fat_tissue_gas_partition_coefficient)

    for (section, key), ours in sorted(expected.items()):
        theirs = stored.get((section, key))

        if theirs is None:
            yield f"{section}/{key}: Gas Man's settings file has no such value, and we store {ours}"
        elif float(theirs) != ours:
            yield f"{section}/{key}: Gas Man stores {theirs} and we store {ours}"


def _ini_sections(text: str) -> dict[tuple[str, str], str]:
    """Return every `section/key` of a settings file, with the value as written."""

    values: dict[tuple[str, str], str] = {}
    section = ""

    for line in text.splitlines():
        stripped = line.strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
        elif "=" in stripped and not stripped.startswith(";"):
            key, _, value = stripped.partition("=")
            values[(section, key.strip())] = value.strip()

    return values


def patched_ini(text: str) -> str:
    """Return the settings file with this simulator's breathing-circuit volume in it.

    It is the one value a Gas Man scenario file cannot carry, so it has to be
    changed here for both programs to run the same circuit.

    Raises:
        ValueError: the file does not hold exactly one circuit-volume line to
            change. Returning it unchanged would leave Gas Man running its own
            8 L circuit while everything downstream reported that both programs
            ran this simulator's 6 L, and `ini_differences` cannot catch that,
            because the circuit volume is the one value it leaves out.
    """

    circuit = load_reference_circle_system_parameters()
    volume = float(circuit.circuit_volume_l)
    section = ""
    lines: list[str] = []
    replaced = 0

    for line in text.splitlines():
        stripped = line.strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]

        if section == INI_VOLUMES_SECTION and stripped.startswith(f"{INI_CIRCUIT_VOLUME_KEY}="):
            lines.append(f"{INI_CIRCUIT_VOLUME_KEY}={volume}")
            replaced += 1
        else:
            lines.append(line)

    if replaced != 1:
        raise ValueError(
            f"Gas Man's settings file holds {replaced} lines reading "
            f"`{INI_CIRCUIT_VOLUME_KEY}=` in its [{INI_VOLUMES_SECTION}] section, "
            "and this comparison needs exactly one to change to "
            f"{volume} L"
        )

    return "\n".join(lines) + "\n"


def _write_scenarios(directory: Path, step_ms: int) -> None:
    """Write every scenario as Gas Man's JSON, and print what each one runs."""

    directory.mkdir(parents=True, exist_ok=True)

    for scenario in SCENARIOS:
        path = directory / f"{scenario.label}.json"
        path.write_text(json.dumps(gasman_scenario(scenario, step_ms), indent=2) + "\n")
        print(
            f"{path}: {scenario.agent_id} at {scenario.delivered_percent}%, "
            f"fresh gas {scenario.fresh_gas_flow_l_min} L/min, "
            f"ventilation {scenario.alveolar_ventilation_l_min} L/min, "
            f"cardiac output {scenario.cardiac_output_l_min} L/min, "
            f"{scenario.duration_s} s at a {step_ms} ms step"
        )


def _write_our_trajectories(directory: Path) -> None:
    """Write this simulator's own trajectories as CSV, one file per scenario."""

    directory.mkdir(parents=True, exist_ok=True)

    for scenario in SCENARIOS:
        rows = our_trajectory(scenario)
        path = directory / f"{scenario.label}.csv"
        lines = ["Time," + ",".join(COMPARTMENTS)]
        lines += [
            _clock(second) + "," + ",".join(f"{value:.6g}" for value in rows[second])
            for second in scenario.sample_times_s
        ]
        path.write_text("\n".join(lines) + "\n")
        print(f"{path}")
        print("\n".join(lines))


def gasman_rows(text: str) -> dict[int, tuple[float, ...]]:
    """Return the tensions of each row of a Gas Man output file, by the second it stands at.

    Gas Man writes the arterial tension as a column of its own, which this
    drops: it equals the alveolar tension, because neither program models a
    shunt.
    """

    lines = [line for line in text.splitlines() if line.strip()]
    header = lines[0].split(",")
    columns = [header.index(compartment) for compartment in COMPARTMENTS]
    rows: dict[int, tuple[float, ...]] = {}

    for line in lines[1:]:
        cells = line.split(",")
        hours, minutes, seconds = (int(part) for part in cells[0].split(":"))
        rows[hours * 3600 + minutes * 60 + seconds] = tuple(
            float(cells[column]) for column in columns
        )

    return rows


def _compare(shipped: Path, refined: Path, ours: Path) -> None:
    """Print how far apart the two programs are, compartment by compartment.

    Gas Man ran each scenario twice: once at its own breath step and once at the
    smallest step it accepts. The refined run is close to the exact solution of
    Gas Man's own equations, so the gap between the two programs splits into
    Gas Man's step error, which the refined run removes, and the difference
    between the two models, which it does not.
    """

    for scenario in SCENARIOS:
        at_breath_step = gasman_rows((shipped / f"{scenario.label}.csv").read_text())
        at_small_step = gasman_rows((refined / f"{scenario.label}.csv").read_text())
        simulator = our_trajectory(scenario)
        print(f"\n=== {scenario.label}")
        print(
            f"{'time':>8}  {'compartment':<12}{'6 s step':>12}{'0.1 s step':>12}"
            f"{'ours':>12}{'ours - 0.1 s':>14}{'of 0.1 s':>10}{'step error':>12}"
        )

        for second in scenario.sample_times_s:
            for index, compartment in enumerate(COMPARTMENTS):
                mine = simulator[second][index]
                coarse = at_breath_step[second][index]
                fine = at_small_step[second][index]
                share = f"{abs(mine - fine) / fine:.3%}" if fine else "-"
                step_error = f"{abs(coarse - fine) / fine:.3%}" if fine else "-"
                print(
                    f"{_clock(second):>8}  {compartment:<12}{coarse:>12.6g}{fine:>12.6g}"
                    f"{mine:>12.6g}{mine - fine:>14.3g}{share:>10}{step_error:>12}"
                )

    _write_our_trajectories(ours)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the scenarios, check or patch the settings file, or print our trajectories."""

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    write = commands.add_parser("write", help="write every scenario as Gas Man's JSON")
    write.add_argument("--to", type=Path, required=True)
    write.add_argument("--step-ms", type=int, default=GASMAN_STEP_MS)

    settings = commands.add_parser("ini", help="check and patch Gas Man's settings file")
    settings.add_argument("--from", dest="source", type=Path, required=True)
    settings.add_argument("--to", dest="destination", type=Path, required=True)

    ours = commands.add_parser("ours", help="print this simulator's own trajectories")
    ours.add_argument("--to", type=Path, required=True)

    against = commands.add_parser("compare", help="print the two programs side by side")
    against.add_argument("--shipped-step", type=Path, required=True)
    against.add_argument("--smallest-step", type=Path, required=True)
    against.add_argument("--to", dest="ours", type=Path, required=True)

    arguments = parser.parse_args(argv)

    if arguments.command == "write":
        _write_scenarios(arguments.to, arguments.step_ms)
        return 0

    if arguments.command == "ours":
        _write_our_trajectories(arguments.to)
        return 0

    if arguments.command == "compare":
        _compare(arguments.shipped_step, arguments.smallest_step, arguments.ours)
        return 0

    text = arguments.source.read_text()
    differences = list(ini_differences(text))

    for difference in differences:
        print(difference)

    if differences:
        print(
            f"{len(differences)} stored values differ, so the comparison would not be like for like"
        )
        return 1

    arguments.destination.write_text(patched_ini(text))
    print(f"every shared value matches; wrote {arguments.destination} with our circuit volume")
    return 0


if __name__ == "__main__":
    sys.exit(main())
