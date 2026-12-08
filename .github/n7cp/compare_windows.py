"""Hash drawn_window's seconds and states over two 24-hour runs, to compare two trees.

Run once with each tree's src first on sys.path. Prints a digest and timing.
"""

import hashlib
import json
import statistics
import sys
import time

from anesthesia_sim.app.controller import SimulationController
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.supported_ranges import AlveolarVentilation, FreshGasFlow

print("package:", __import__("anesthesia_sim").__file__, file=sys.stderr)


def build(kind):
    c = SimulationController(agent_id="desflurane")
    c.set_delivered_concentration_percent(Percent(12.0))
    c.start()
    for second in range(1, 86401):
        c.advance()
        if second == 629:
            c.set_delivered_concentration_percent(Percent(6.0))
        if kind == "apnoea" and second in (1800, 30000):
            c.set_alveolar_ventilation(AlveolarVentilation(0.0))
        if kind == "apnoea" and second in (1900, 30400):
            c.set_alveolar_ventilation(AlveolarVentilation(4.0))
        if second == 20000:
            c.set_delivered_concentration_percent(Percent(0.0))
        if second == 20600:
            c.set_fresh_gas_flow(FreshGasFlow(0.5))
        if second == 43200:
            c.set_delivered_concentration_percent(Percent(3.0))
    return c


digest = hashlib.sha256()
for kind in ("plain", "apnoea"):
    c = build(kind)
    for window in (
        (0.0, 86400.0),
        (43200.0, 86400.0),
        (1700.0, 2100.0),
        (82800.0, 86400.0),
        (19000.0, 31000.0),
    ):
        for columns in (2, 7, 150, 1001):
            w = c.drawn_window(*window, columns)
            digest.update(
                json.dumps(
                    [
                        kind,
                        window,
                        columns,
                        list(map(int, w.times_s)),
                        [list(s) for s in w.states],
                        list(map(float, w.alveolar_ventilations_l_min)),
                    ]
                ).encode()
            )
    samples = []
    for _ in range(15):
        t = time.perf_counter()
        c.drawn_window(0.0, 86400.0, 1001)
        samples.append((time.perf_counter() - t) * 1e3)
    print(f"{kind}: 24 h window at 1001 columns, median {statistics.median(samples):.1f} ms")
print("digest", digest.hexdigest())
