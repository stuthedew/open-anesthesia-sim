---
id: PL-SWLY
title: No agent data file holds a lung tissue:gas or tissue:blood coefficient, which the v0.8.0 central compartment needs
priority: P1
effort: S
status: untriaged
classes: science
deferred-from: v0.8.0 - not live: checked 2026-12-26 against the tree, no central compartment holds lung tissue today and docs/MODEL.md records its absence as a known limitation, so no displayed value depends on the missing coefficient until PL-PTYM builds it
added: 2026-12-26
filed-pr: 2501
payoff: the lung tissue in the central compartment has a sourced coefficient, so the early alveolar fraction counts it correctly instead of raw
---

**Problem.** No agent data file holds a lung tissue:gas or tissue:blood coefficient, which the v0.8.0 central compartment needs

**Problem.** The v0.8.0 central compartment holds the lung's own tissue beside
the alveolar gas and the pulmonary blood, so its capacity needs a lung
tissue:gas or tissue:blood partition coefficient for each agent. No file under
`src/anesthesia_sim/data/agents/` holds one: each agent gives
`blood_gas_partition_coefficient` and tissue:gas values for the vessel-rich,
muscle and fat groups only. Lerou and Booij 2001 Table 5 (p. 22) gives a lung
tissue:blood value for desflurane and isoflurane but not for sevoflurane.

**How it was found.** A blind generalist review pass on the v0.8.0
specification, 2026-12-26 (`PL-5PNY`).

**Why it matters.** Without the coefficient the compartment cannot be built,
and adding the volumes raw instead would misstate the store: the pulmonary
blood's gas-equivalent share differs from its volume by the agent's blood:gas
coefficient, which runs from 0.42 for desflurane to 1.3 for isoflurane.
`docs/MODEL.md` § "Lung tissue and pulmonary blood" puts the omitted store at
0.08 to 0.10 of the alveolar fraction at one minute of wash-in, so the value
changes an early displayed number.

**What was tried.** Reading Lerou and Booij 2001 in full, which covers two of
the three agents, and checking every agent data file for a lung entry.

**Done when** a source read in full gives a lung tissue:gas or tissue:blood
coefficient for all three agents and `docs/PARAMETERS.md` records it with its
page and tier, or the project owner confirms that the lung tissue is left out
of the central compartment and `docs/MODEL.md` records what that costs.

**Generator check.** One missing value for one new compartment. It is the only
tissue the five-compartment model adds that the agent files do not already
describe, so nothing keeps producing it.
