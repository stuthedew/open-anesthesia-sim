---
id: PL-R6NH
title: A Dräger Vapor 2000 for isoflurane reaches 6%, while the stored isoflurane dial maximum is the 5% of the Datex-Ohmeda and Penlon vaporizers
priority: P3
effort: S
status: blocked
classes: planning
feature: anesthesia-machine
touches: src/anesthesia_sim/data/agents/isoflurane.json, src/anesthesia_sim/data/machines
blocked-by: PL-TBMK
added: 2026-11-28
---

**Problem.** A Dräger Vapor 2000 for isoflurane reaches 6%, while the stored isoflurane dial maximum is the 5% of the Datex-Ohmeda and Penlon vaporizers

Found while closing `PL-L46W` (reading each vaporizer maximum at its source).

**Evidence.** Dräger's product information for the Vapor 2000 and D-Vapor
(order number 90 66 655, 15.07-6, 2015), page 6, Technical Data, gives the
Vapor 2000's dosage range as "0.2 to 6 vol% (Isoflurane)". Dräger's
instructions for use for the Vapor 2000 and Vapor 3000 (DB01273, edition 20,
2022-07), page 145, plot isoflurane output for set values up to 6.0 vol%. Both
were read at full text on 2026-11-28, and `isoflurane.json` now carries the
first as a source that is cited and not adopted. The stored 5% is the maximum
of the Datex-Ohmeda Isotec 5 (Tec 5 manual, part number 1105-0100-000, section
7.1.1, page 21) and the Penlon Sigma Delta (manual D0102UI, section 7.1.3, page
31), which are the two vaporizers Kelly and Kong 2011 studied.

**Why it matters.** The maximum is the top of the dial a user turns. A user
who knows a Dräger machine finds that the simulator refuses 6% isoflurane,
which their own vaporizer delivers. Nothing displayed is wrong: the stored 5%
is a real vaporizer's maximum, and `docs/PARAMETERS.md` § "The maximum
delivered concentration" names the vaporizers it belongs to. The stored
maxima also mix manufacturers. Sevoflurane's 8% is Dräger's, isoflurane's 5%
is Datex-Ohmeda's and Penlon's, and desflurane's 18% is the Tec 6's, so no one
real machine has all three.

**Recommendation.** Change nothing in the agent file now. `docs/machine-abstraction.md`
§ "The schema" already moves
the maximum onto the (machine, agent) pair, as `agent_limits`, in the machine
milestone. When that migration runs, a Dräger profile carries 6% for
isoflurane, and the reference machine keeps 5% with its sources. This item is
the record that the migration has a second agent whose maximum depends on the
machine, after desflurane. Close it with that migration, or fold it into the
item that carries the migration once one is filed.

**Done when.** The migration that moves each dial maximum onto the (machine,
agent) pair has run, a Dräger machine profile carries 6% for isoflurane with
the product information above as its source, and the reference machine keeps
5% with the Tec 5 and Sigma Delta manuals as its sources.

**Generator check.** A one-off. The fact behind it is that a dial maximum
belongs to a vaporizer rather than to an agent, and `docs/machine-abstraction.md`
§ "The schema" already records it as `agent_limits`. No head's `misread:`
names a vaporizer or a dial maximum (`bin/docket generators --misread`,
2026-11-28).
