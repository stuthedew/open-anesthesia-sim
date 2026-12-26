# Volatile-agent patient uptake and distribution model

This document describes the model that the simulator implements, for a
clinician or educator. It gives what the model represents, its units,
assumptions and equations, each stored value with its source, the controls
and their limits, how to read the display, how the model compares with
measurements in people, and the limitations that can change what a displayed
value means. Sources are cited by author and year, and § "References" at the
end gives each one in full.

Three documents for developers hold the rest of the specification.
`docs/INTERFACE.md` states what the interface must show and do.
`docs/VERIFICATION.md` states how the simulator is shown to solve these
equations correctly, and the tests it must pass. `docs/PARAMETERS.md` gives
each stored value's data file and key, how each source was read, and why each
value was chosen.

A statement here that gives a version has been true since that version. The
equations and compartment structure have not changed since v0.1.0, and every
supported agent shares them.

## What the simulator is for

The simulator models how a volatile anesthetic moves between the breathing
circuit, alveolar gas, blood and the tissues, under management that the user
chooses. It is general-purpose simulation software for anesthesia clinicians,
and teaching is one of its uses. It shows the compartments that no clinical monitor displays:
vessel-rich, muscle, fat and mixed venous.

It is not intended for clinical prediction, dosing, monitoring a patient, or
any other use as a medical device.

**The simulator is not intended for use with an identifiable patient's data.**
It is meant to be run on hypothetical or illustrative values. It is not
intended for entering, importing or reproducing an identifiable patient's
values, or for informing the management of a specific patient. Keeping the
simulator open on a computer during a case is ordinary teaching use. A run
built from a particular patient's weight, age and cardiac output is a
prediction about that patient, whatever the window is labeled.

A user can still set cardiac output or alveolar ventilation to a value
measured in a real patient, because changing them is a core teaching feature.
The run then shows the reference adult at that flow. It is not a prediction
for that patient, and only this statement of intended use guards against
reading it as one.

The project adopts software safety Class C for the whole application as an
engineering standard. It claims no conformance to IEC 62304 or to a quality
management system, and no regulatory status.

## What the model represents

```text
delivered agent
        ↓
breathing circuit
        ↓
alveolar gas ⇄ blood (perfusion-limited, no separate arterial compartment)
        ↓
vessel-rich group / muscle / fat
        ↓
venous blood
        ↓
alveolar gas
```

The model has six compartments:

1. one ideal, perfectly mixed breathing circuit;
2. one ideal, perfectly mixed alveolar gas compartment;
3. one venous blood pool;
4. one vessel-rich tissue group;
5. one muscle tissue group; and
6. one fat tissue group.

It represents:

- circuit wash-in and washout;
- ventilation between the breathing circuit and alveolar gas;
- uptake from alveolar gas into blood;
- delivery to the tissues in proportion to cardiac output;
- perfusion-limited distribution into the three tissue groups;
- mixed-venous return to the lungs; and
- changes during a run in fresh gas flow, delivered concentration, alveolar
  ventilation and cardiac output.

Sevoflurane, isoflurane and desflurane share one set of equations, one set of
compartments and one reference adult patient. An agent enters the equations
only through four partition coefficients: one blood:gas and three tissue:gas.
Because the equations are shared, lower solubility only makes an agent
equilibrate faster (blood:gas 0.42 for desflurane, 0.65 for sevoflurane, 1.3
for isoflurane). The equations and compartments have not changed since v0.1.0.
<!-- provenance: data/agents/desflurane.json blood_gas_partition_coefficient = 0.42 -->
<!-- provenance: data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65 -->
<!-- provenance: data/agents/isoflurane.json blood_gas_partition_coefficient = 1.3 -->

**Agent enters and leaves in one way each.** Agent and carrier gas enter only
with the fresh gas, and mixed circuit gas leaves only through the circuit
exhaust. Apart from that, the circuit and the patient form a closed path in
which gas recirculates. The model has no metabolism or other chemical
destruction of the agent.

**Exchange with blood is perfusion-limited.** Blood leaves the lung, or a
tissue, at equilibrium with it, so the barrier between them never limits how
fast agent moves. The rate is set by the blood flow, the blood:gas partition
coefficient and the difference in partial pressure. The model does not
represent diffusion-limited exchange, in which blood leaves before it has
equilibrated. Jones and Rowland-Yeo call the two "perfusion rate-limited" and
"permeability rate-limited", and give the first as typical of small lipophilic
molecules, which the volatile agents are (Jones and Rowland-Yeo 2013). Yasuda
et al. assumed perfusion-limited delivery to the tissues when they fitted
sevoflurane and isoflurane kinetics in volunteers (Yasuda et al. 1991a,
p. 319).

**Arterial blood is not a separate compartment.** The model has no shunt and
one alveolar compartment, so all arterial blood has equilibrated with alveolar
gas. Arterial partial pressure, as a fraction, is defined as the alveolar
fraction, $`F_a \equiv F_A`$, with no arterial volume or mixing delay. This is
a simplification of the model. In patients, arterial partial pressure runs
below end-tidal during administration, as Carpenter and Eger (1989) measured.

**Inspired gas is circuit gas.** The circuit is perfectly mixed, with no dead
space and no separate inspiratory and expiratory limbs. The gas the patient
inspires is therefore the circuit gas, with no transport delay. The model
tracks one concentration between the vaporizer and the alveoli, the inspired
fraction $`F_I`$. This is an assumption of this circuit model and does not
hold for breathing systems in general. It makes the displayed $`F_A/F_I`$
ratio the textbook curve of inhaled-anesthetic uptake.

**The structure follows Gas Man.** Most of the agent and patient values come
from the Gas Man simulator, and § "Parameters: values and sources" says which. In Gas Man, as here, each
tissue group exchanges agent only with blood, at a perfusion-limited rate, and
arterial partial pressure is displayed without being tracked as a compartment.
Hendrickx, Lemmens and Shafer (2006) describe Gas Man's patient as four
compartments, the lung and the vessel-rich, muscle and fat groups, with the
circuit as a fifth (also Philip, Gas Man Version 4.1). Gas Man's parameter
file also gives a venous volume (§ "The reference adult").

**The three tissue groups are Eger's five-compartment model without its lung
and intertissue-diffusion compartments.** Eger grouped the body's tissues by
capacity and blood flow into vessel-rich, muscle, fat and vessel-poor groups.
His later five-compartment model deletes the vessel-poor group "because its
contribution to uptake is considered insignificant" (Carpenter et al. 1986, as
Hendrickx and De Wolf report it on p. 163). Eger and Saidman describe that
group as "ligaments, tendons, cartilage, bone, and other avascular tissues",
which "does not contribute to uptake because of its minimal or absent
perfusion" (Eger and Saidman 2005, p. 1023). Gas Man also has exactly three
tissue groups (Philip, Workbook, Model Parameters table, p. 168). The
three groups here hold 6.0, 33.0 and 14.5 L, which is 53.5 L in a 70 kg
patient. That total is the sum of three compartments and is not a body
composition.
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.volume_l = 14.5 -->
<!-- provenance: data/patients/reference_adult.json weight_kg = 70 -->
<!-- derived: 53.5 L from data/patients/reference_adult.json tissue_groups.vessel_rich.volume_l = 6, tissue_groups.muscle.volume_l = 33, tissue_groups.fat.volume_l = 14.5 -->

## Units and symbols

**Time** is in seconds. A run moves forward in steps of one second, so
simulated time is always a whole number of seconds. The model keeps its own
simulation time and never takes it from the computer's clock.

**Concentration.** Every concentration that the model computes is a
dimensionless fraction, equivalent to a partial pressure divided by one
atmosphere. $`F = 0.02`$ is a 2% gas-phase concentration, and
$`\text{percent} = 100F`$. Ambient pressure is fixed at 760 mmHg, so a
fraction and a partial pressure differ only by that factor: $`F_A = 0.02`$ is
15.2 mmHg. The vaporizer dial and MAC are given in percent of one atmosphere.

**Agent amount.** Every compartment stores its agent as an equivalent gas
volume: liters of pure agent gas at 20 °C and 760 mmHg, dry. The ideal-gas
molar volume at that condition is 24.055 L/mol. The condition defines the unit
only, and does not mean that any of the agent is physically at 20 °C. The
agent in blood and fat is dissolved, so the volume expresses an amount of
agent and not gas present in the body. The condition matters only when an
amount is converted into moles, mass or milliliters of liquid. It changes no
concentration, because every equation works with fractions, physical volumes
and partition coefficients, which are ratios.
<!-- provenance: core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->
<!-- derived: 24.055 L/mol from core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->

The model physically has two conditions under that one label. The circuit
volume is at ambient temperature and the fresh gas flow is a flow at the
common gas outlet, so the circuit, delivered and exhausted amounts are at the
stated condition and are exact there. The alveolar gas volume is at body
temperature, and the partition coefficients behind the venous and tissue
amounts were measured at 37 °C, where the molar volume is 25.450 L/mol. Those
three stores hold 5.5% fewer moles than their 20 °C label implies, so
converting an alveolar, venous or tissue amount at 20 °C overstates it by
5.8% (a factor of 1.058). Every agent amount on screen names the 20 °C and
1 atm condition, and the accounting panel and the compartment schematic say
that the amounts held in the body read high under it. The circuit's amount
and the delivered and exhausted totals are exact, so the liquid volume and
cost of the agent delivered are exact too.
<!-- provenance: core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->
<!-- derived: 5.5% from core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->
<!-- derived: 5.8% from core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->
<!-- derived: 1.058 from core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->

| Symbol | Meaning | Unit |
| --- | --- | --- |
| $`t`$ | Elapsed simulation time | s |
| $`\Delta t`$ | An interval of simulated time. A run's step is one second | s |
| $`F_D`$ | Delivered fresh-gas agent fraction | dimensionless |
| $`F_I`$ | Inspired agent fraction, which is the fraction in the breathing circuit | dimensionless |
| $`F_A`$ | Alveolar agent fraction | dimensionless |
| $`F_a`$ | Arterial fraction, defined as $`F_a \equiv F_A`$ | dimensionless |
| $`F_v`$ | Venous blood fraction | dimensionless |
| $`F_i`$ | Fraction in tissue group $`i`$ | dimensionless |
| $`V_C`$ | Mixed breathing-circuit volume | L gas |
| $`V_A`$ | Alveolar gas volume | L gas |
| $`V_v`$ | Venous blood-pool volume | L blood |
| $`V_i`$ | Volume of tissue group $`i`$ | L tissue |
| $`\dot V_F`$ | Fresh gas flow at the common gas outlet | L gas/min |
| $`\dot V_A`$ | Alveolar ventilation | L gas/min |
| $`Q`$ | Cardiac output | L blood/min |
| $`Q_i`$ | Blood flow to tissue group $`i`$, equal to $`f_iQ`$ | L blood/min |
| $`f_i`$ | Fraction of cardiac output reaching tissue group $`i`$ | dimensionless |
| $`\mathrm{MAC}_\%`$ | The agent's alveolar concentration at 1 MAC for a 40-year-old, from Mapleson's 1996 meta-analysis. It sets the dial's starting position and divides the display in MAC multiples. No equation of the model reads it | percent |
| $`\lambda_{b:g}`$ | Blood:gas partition coefficient | dimensionless |
| $`\lambda_{i:g}`$ | Tissue:gas partition coefficient for group $`i`$ | dimensionless |
| $`\lambda_{i:b}`$ | Tissue:blood partition coefficient for group $`i`$, equal to $`\lambda_{i:g}/\lambda_{b:g}`$ | dimensionless |
| $`M_C`$, $`M_A`$, $`M_v`$, $`M_i`$ | Agent stored in the circuit, alveolar gas, venous blood and tissue group $`i`$ | L equivalent gas |

The symbols for the inspired fraction, $`F_I`$, and a tissue group's fraction,
$`F_i`$, differ only in case.

Symbols and the gas-phase cascade $`F_D \rightarrow F_I \rightarrow F_A`$
follow Hendrickx and De Wolf (2008, pp. 161-162). They attribute the
$`F_D - F_I`$ gradient to rebreathing (p. 169) and the $`F_I - F_A`$ gradient
to uptake (p. 171), and describe the teaching role of the $`F_A/F_I`$ curve (p.
167).

## Assumptions

Every value the model computes rests on these assumptions.

- Every compartment is perfectly mixed.
- Each tissue group exchanges agent only with the blood flowing through it.
  No agent passes directly from one tissue group to another.
- Partition coefficients, tissue volumes and flow fractions are constant.
- Blood leaving the lung has equilibrated with alveolar gas, and venous blood
  leaving a tissue group has equilibrated with that group.
- There is no metabolism, no chemical degradation, and no reaction of the
  agent with circuit materials.
- The reference patient does not change physiologically during a run.
- The alveolar gas volume is constant. Uptake draws agent out of the alveolar
  gas without reducing its volume, and no inspired flow replaces the gas that
  blood absorbs. This excludes nitrous oxide, simultaneous gases, and the
  concentration and second-gas effects (§ "Nitrous oxide and the fixed alveolar volume").
- Carrier gases do not affect agent kinetics.
- The breathing system is a semi-closed circle whose surplus gas valve is
  open. Exhaust outflow equals fresh-gas inflow at every instant, so one fresh
  gas flow, $`\dot V_F`$, is both the delivery rate and the removal rate.
- There is no vaporizer or machine delivery delay beyond the modeled circuit.
- Settings are constant within each calculation step of one second.
- Temperature is constant. Every stored gas volume is at 20 °C and 760 mmHg,
  dry, and no equation converts between ambient and body conditions.
- Inspired gas reaches the alveoli undiluted by water vapor, because the
  modeled alveoli hold no water (§ "Dry alveoli").
- Ambient pressure is 760 mmHg, so the model applies only at sea level. More
  than anything else in the model, the vaporizer control depends on this
  (§ "Altitude").
<!-- provenance: core/liquid_agent.py REFERENCE_TEMPERATURE_CELSIUS = 20 -->

## Equations

### Blood flow to the tissue groups

Each tissue group receives a fixed fraction of cardiac output:

$$
Q_i = f_iQ, \qquad f_i > 0, \qquad \sum_i f_i = 1
$$

so the three groups together receive the whole cardiac output. The fractions
must sum to 1 within one part in a million million. This is the model's whole
representation of perfusion, and it comes from one assumption in Appendix 1 of
Mapleson (1963): "it has been thought legitimate to assume that **the blood
flow to any region is a fixed fraction of the total cardiac output** from 20 to
70 years of age."

### How much agent each compartment holds

$$
M_C = V_C F_I, \qquad M_A = V_A F_A, \qquad M_v = V_v \lambda_{b:g} F_v, \qquad M_i = C_iF_i
$$

The capacity of tissue group $`i`$ is its volume times its tissue:gas
coefficient:

$$
C_i = V_i\lambda_{i:b}\lambda_{b:g} = V_i\lambda_{i:g}
$$

The simulated patient has one blood:gas partition coefficient. The lung's
uptake term and every tissue:blood coefficient use that one value.

### Breathing circuit

Fresh gas enters the circuit at flow $`\dot V_F`$ and concentration $`F_D`$.
An equal volume of mixed circuit gas leaves through the exhaust at $`F_I`$.
Ventilation exchanges gas between the circuit and the alveoli:

$$
\frac{dM_C}{dt} = \dot V_F(F_D-F_I) - \dot V_A(F_I-F_A)
$$

$$
\frac{dF_I}{dt} = \frac{\dot V_F}{V_C}(F_D-F_I) - \frac{\dot V_A}{V_C}(F_I-F_A)
$$

With constant fresh gas and no patient connected ($`\dot V_A = 0`$), the
circuit alone has the exact solution

$$
F_I(t+\Delta t) = F_D+\left[F_I(t)-F_D\right]\exp\left(-\frac{\dot V_F\Delta t}{V_C}\right)
$$

with time constant $`V_C/\dot V_F`$.

**The fresh gas flow is the flow at the common gas outlet, which is higher
than the flowmeter setting.** $`\dot V_F`$ is the whole gas stream delivered
to the circuit: the carrier gas plus the vapor that the vaporizer adds. With
carrier flow $`\dot V_c`$ (the flowmeter setting) and added vapor flow
$`\dot V_v`$, the delivered fraction is
$`F_D = \dot V_v/(\dot V_c + \dot V_v)`$, and

$$
\dot V_F = \dot V_c + \dot V_v = \frac{\dot V_c}{1-F_D}
$$

At 2% delivered, $`\dot V_F`$ is 2% above the flowmeter setting. At the top of
the desflurane dial, 18%, it is 22% above, so flowmeters set to 2 L/min
deliver about 2.44 L/min. A user who takes the simulator's fresh gas flow
control for a flowmeter setting misjudges the circuit time constant by the
same factor. So the control is labeled "Fresh gas flow" with "common gas
outlet" on the line below it, because "Fresh gas flow" alone is the name on a
real machine's flowmeter bank.
<!-- provenance: data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- derived: 22 percent from data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- derived: 2.44 L/min from data/agents/desflurane.json max_delivered_concentration_percent = 18 -->

**The circuit volume is that of the assembled breathing system.** The model
has one well-mixed gas compartment in front of the patient, so $`V_C`$ is the
sum of the apparatus volume (the workstation's internal volume, including its
absorber) and the patient circuit (the disposable limbs and Y-piece). It
leaves out the reservoir bag. § "The breathing circuit" gives its value.

### Alveolar gas

Pulmonary blood enters the lungs at the venous concentration $`F_v`$ and
leaves in equilibrium with alveolar gas, at $`F_A`$:

$$
\frac{dM_A}{dt} = \dot V_A(F_I-F_A) - Q\lambda_{b:g}(F_A-F_v)
$$

$$
\frac{dF_A}{dt} = \frac{\dot V_A(F_I-F_A) - Q\lambda_{b:g}(F_A-F_v)}{V_A}
$$

The pulmonary uptake rate is

$$
\dot M_{\mathrm{pulmonary}} = Q\lambda_{b:g}(F_A-F_v)
$$

A positive value is net uptake into blood. A negative value is net return from
blood to alveolar gas during washout.

### Tissue groups

Arterial blood enters tissue group $`i`$ at $`F_a`$, and venous blood leaves
in equilibrium with the tissue, at $`F_i`$:

$$
\frac{dM_i}{dt} = Q_i\lambda_{b:g}(F_a-F_i), \qquad
\frac{dF_i}{dt} = \frac{Q_i}{V_i\lambda_{i:b}}(F_a-F_i)
$$

so each tissue group's time constant is

$$
\tau_i = \frac{V_i\lambda_{i:b}}{Q_i}
$$

This is the group's isolated time constant: the one it would have if the
arterial concentration stayed fixed. In the whole model the arterial
concentration moves with what the groups take up and return, so every group
changes more slowly than this (§ "Time constants").

### Venous blood

Blood from the tissue groups enters the venous pool and leaves for the lungs
at $`F_v`$:

$$
\frac{dM_v}{dt} = \lambda_{b:g}\left(\sum_i Q_iF_i-QF_v\right), \qquad
\frac{dF_v}{dt} = \frac{\sum_i Q_iF_i-QF_v}{V_v}
$$

When $`Q>0`$, the flow-weighted concentration entering the pool is
$`F_{\mathrm{tissue\ return}} = \sum_i Q_iF_i / Q`$.

**The pool stands in for the time blood takes to return from the tissues to
the lungs.** Its time constant is the pool's volume divided by the cardiac
output: 14.7 s at 5.0 L/min (§ "The reference adult"), and 36.7 s at
2.0 L/min. Early in a wash-in, the mixed-venous value is low mainly because
the tissues are taking up agent, and the pool adds a lag on top of that. In a
run of the reference adult at a 1 MAC dial and 5.0 L/min, the mixed-venous
value is about 60% below the blood leaving the tissues at 30 s, 40% below at
1 minute, 20% below at 2 minutes and 5% below at 5 minutes, with each of the
three agents. At 2.0 L/min the lag lasts about two and a half times as long:
the mixed-venous value is still about 15% below at 5 minutes, and 5% below at
10 minutes. Against the alveolar value the lag is small at either output. Over
the first 5 minutes it makes up at most about 7% of the gap between the
alveolar and the mixed-venous values. So a low mixed-venous reading early in a
case shows tissue uptake, delayed slightly by the return time.
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->
<!-- not-restated: 5 % -->

The direction of the lag is physiological. While concentrations rise, the
venous blood arriving at the lungs is lower than the blood leaving the
tissues, because it left them earlier. Mapleson (1963, Appendix 2, p. 204)
puts the error from leaving that transit out at the first minute or two after
a change of inspired concentration. The pool's shape differs from a real
transit. Its value starts to rise in the first second, where in a real
circulation agent reaches the venous return only after a delay. So the first
minutes after a change of inspired concentration are the least exact part of
the mixed-venous trace, and more of them at a low cardiac output.

### Conservation of agent

$$
M_{\mathrm{delivered}}(t) = \int_0^t \dot V_FF_D\,dt, \qquad
M_{\mathrm{exhausted}}(t) = \int_0^t \dot V_FF_I\,dt, \qquad
M_{\mathrm{stored}} = M_C+M_A+M_v+\sum_i M_i
$$

$$
M_{\mathrm{initial}} + M_{\mathrm{delivered}} = M_{\mathrm{stored}} + M_{\mathrm{exhausted}} + \varepsilon_M
$$

where $`\varepsilon_M`$ is the numerical residual of the mass balance.

**The simulator checks this balance after each simulated second, and stops the
run if it does not close.** It allows a residual of one part in a billion of the agent
handled, which is the agent present at the start plus the agent delivered. The
arithmetic of each second rounds a little, and it rounds more where agent moves
between compartments fastest. The allowance therefore grows, in each second of
the run, by the extra rounding that fast movement of agent can add, so that a
correct run is not stopped for its own rounding. For the shipped agents, patient
and machine, the allowance after 24 hours is at most 2.4 parts in a billion.
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->
<!-- not-restated: 2.4 -->

### Time constants

**Alveolar gas has no single time constant.** Ventilation alone, at $`Q = 0`$,
would turn the alveolar volume over with $`\tau = V_A/\dot V_A`$, which is
37.5 s for the reference adult ($`V_A = 2.5`$ L, $`\dot V_A = 4`$ L/min). The
simulator does not display that figure, because it matches no rate in the
simulation. Blood uptake acts alongside ventilation. If $`F_I`$ and $`F_v`$
were held fixed, $`F_A`$ would change with the time constant
$`V_A/(\dot V_A + Q\lambda_{b:g})`$, which is 20.7 s for the reference adult
on sevoflurane. But $`F_I`$ and $`F_v`$ move together with $`F_A`$.
<!-- provenance: data/patients/reference_adult.json alveolar_gas_volume_l = 2.5 -->
<!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- derived: 37.5 s from data/patients/reference_adult.json alveolar_gas_volume_l = 2.5, default_alveolar_ventilation_l_min = 4 -->
<!-- derived: 20.7 s from data/patients/reference_adult.json alveolar_gas_volume_l = 2.5, default_alveolar_ventilation_l_min = 4, default_cardiac_output_l_min = 5 -->
<!-- derived: 20.7 s from data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65 -->

**Six time constants set the pace of every run.** Each compartment's
concentration is the level that the delivered fraction sets, plus six
exponential terms. The time constants depend on the three flows, the volumes
and the partition coefficients, and not on the delivered fraction. The table
gives them at the reference adult's default flows and at the maximum supported
flows, with the 6 L circuit.
<!-- provenance: data/machines/reference_circle_system.json circuit_volume_l = 6 -->

| Flows (L/min): fresh gas, $`\dot V_A`$, $`Q`$ | Agent | $`\tau_1`$ (s) | $`\tau_2`$ (s) | $`\tau_3`$ (s) | $`\tau_4`$ (s) | $`\tau_5`$ (s) | $`\tau_6`$ (s) | Oscillation period (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4, 4, 5 (defaults) | sevoflurane | 15.8 | 15.8 | 63.1 | 365 | 10 300 | 167 000 | 753 |
| | isoflurane | 13.7 | 13.7 | 54.5 | 426 | 11 500 | 187 000 | 466 |
| | desflurane | 16.6 | 16.6 | 66.1 | 264 | 6 020 | 95 500 | 1 540 |
| 10, 12, 10 (maximums) | sevoflurane | 6.89 | 6.89 | 27.2 | 161 | 4 890 | 81 300 | 398 |
| | isoflurane | 6.02 | 6.21 | 22.4 | 190 | 5 280 | 89 500 | none |
| | desflurane | 7.17 | 7.17 | 29.1 | 114 | 2 890 | 47 000 | 384 |
<!-- derived: 15.8 s from data/patients/reference_adult.json alveolar_gas_volume_l = 2.5, venous_pool_volume_l = 1.222, default_alveolar_ventilation_l_min = 4, default_cardiac_output_l_min = 5, tissue_groups.vessel_rich.volume_l = 6, tissue_groups.vessel_rich.perfusion_fraction = 0.76, tissue_groups.muscle.volume_l = 33, tissue_groups.muscle.perfusion_fraction = 0.18, tissue_groups.fat.volume_l = 14.5, tissue_groups.fat.perfusion_fraction = 0.06 -->
<!-- derived: 15.8 s from data/machines/reference_circle_system.json circuit_volume_l = 6, default_fresh_gas_flow_l_min = 4 -->
<!-- derived: 15.8 s from data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65, tissue_gas_partition_coefficients.vessel_rich = 1.1, tissue_gas_partition_coefficients.muscle = 2.4, tissue_gas_partition_coefficients.fat = 34 -->

- The fastest time constant is 13.7 to 16.6 s at the default flows and 6.02 to
  7.17 s at the maximum flows. The fastest at any supported setting is
  isoflurane's 5.83 s, at 10 L/min of fresh gas, 12 L/min of ventilation and
  about 9.3 L/min of cardiac output. Nothing in the model changes faster.
- The slowest is the fat group's, at 47 000 s (13 hours) to 187 000 s
  (52 hours).
- Every group changes more slowly than its isolated time constant
  (§ "Tissue groups"). For sevoflurane at the default flows, the two slowest
  terms are about 172 minutes and 46 hours, against isolated time constants of
  135 minutes for muscle and 42 hours for fat. The vessel-rich group's isolated
  time constant is about 2.7 minutes, and no term of the model runs at that
  pace: the nearest are about 1 minute and 6 minutes. The arterial blood
  that reaches a group is never free of agent. During washout the lungs do not
  exhale all of the agent that a group returns, the circuit sends part of what
  they exhale back to the lungs, and the rest goes round again. So a group
  empties more slowly than its own blood flow alone would empty it.
- In five of the six rows, the two fastest terms form one oscillation, because
  agent circulates from circuit to alveoli to tissues and back. It cannot be
  seen. Its period is 384 to 1 540 s, and over half a period it shrinks by a
  factor of at least $`e^{17}`$, about $`2.5\times10^{7}`$.
<!-- provenance: core/supported_ranges.py MAXIMUM_FRESH_GAS_FLOW_L_MIN = 10 -->
<!-- provenance: core/supported_ranges.py MAXIMUM_ALVEOLAR_VENTILATION_L_MIN = 12 -->
<!-- derived: 13.7 s from data/agents/isoflurane.json blood_gas_partition_coefficient = 1.3, tissue_gas_partition_coefficients.vessel_rich = 2.1, tissue_gas_partition_coefficients.muscle = 4.5, tissue_gas_partition_coefficients.fat = 70 -->
<!-- derived: 16.6 s from data/agents/desflurane.json blood_gas_partition_coefficient = 0.42, tissue_gas_partition_coefficients.vessel_rich = 0.54, tissue_gas_partition_coefficients.muscle = 0.97, tissue_gas_partition_coefficients.fat = 13 -->
<!-- derived: 2.7 minutes from data/patients/reference_adult.json tissue_groups.vessel_rich.volume_l = 6, tissue_groups.vessel_rich.perfusion_fraction = 0.76, default_cardiac_output_l_min = 5 -->
<!-- derived: 2.7 minutes from data/agents/sevoflurane.json tissue_gas_partition_coefficients.vessel_rich = 1.1, blood_gas_partition_coefficient = 0.65 -->
<!-- derived: 135 minutes from data/patients/reference_adult.json tissue_groups.muscle.volume_l = 33, tissue_groups.muscle.perfusion_fraction = 0.18, default_cardiac_output_l_min = 5 -->
<!-- derived: 135 minutes from data/agents/sevoflurane.json tissue_gas_partition_coefficients.muscle = 2.4, blood_gas_partition_coefficient = 0.65 -->
<!-- derived: 42 hours from data/patients/reference_adult.json tissue_groups.fat.volume_l = 14.5, tissue_groups.fat.perfusion_fraction = 0.06, default_cardiac_output_l_min = 5 -->
<!-- derived: 42 hours from data/agents/sevoflurane.json tissue_gas_partition_coefficients.fat = 34, blood_gas_partition_coefficient = 0.65 -->

### How the equations are solved

The model advances in steps of one second of simulated time and holds every
setting constant over each step. Within a step the six fractions follow fixed
linear equations, which have an exact solution, so each step solves the whole
model at once, exactly. The same step updates the running totals of agent
delivered and agent exhausted. Because each step is exact, the length of the
step costs no accuracy. Its cost is that a control change reaches the model up
to one second late (§ "When a control change takes effect").

**Two runs with the same inputs are exactly identical** in every stored value
at every step. The inputs are the starting state, the parameters, the setting
changes and the order of events. A slow computer reaches each step later in
real time but computes the same values. Playing a run faster takes more whole
steps per second of real time and never a larger step, so a case played at
real time and at three hundred times real time gives exactly the same results.
The run stores the state of every second it reaches, and each value the
display shows for a second is that stored state, so two views of one second
always agree.

## Parameters: values and sources

### How sources are ranked

A citation records where a number was found. It does not say whether anything
was measured there. The project ranks sources in three tiers:

1. **Primary measurement.** A study that measured the quantity in the species,
   population and conditions that the model claims to represent, and reports
   the value, its dispersion and its reference conditions. An example is Strum
   and Eger's sevoflurane blood:gas measurement (0.686 ± 0.047 at 37 °C,
   n=19).
2. **Secondary synthesis.** A review, textbook, monograph or consensus
   document that collects primary measurements without making one, such as the
   textbook blood:gas coefficient of 1.4 for isoflurane.
3. **Reference implementation.** Another simulator's parameter set. Gas Man is
   this project's. Its set is complete and internally consistent, but it was
   assembled to make a program behave, and nobody can recover from the program
   which measurement each number descends from. A peer-reviewed paper that
   prints such a set is still tier 3.

Only a tier-1 source is an authority on its own. A tier-2 or tier-3 value may
be adopted when no primary measurement of that quantity in that population
exists, or when the value belongs to a set whose internal consistency is part
of what is modeled. In both cases the data file records the primary
measurements and how far the stored value sits from them.

**Of the 49 stored values, 27 are tier 1, seven are tier 2, 13 are tier 3, and
two adopt no source.** The 13 tier-3 values all come from Gas Man: the three
blood:gas coefficients and ten of the eleven patient parameters. The three MAC
values are Mapleson's 1996 meta-analytic MACs at age 40, which are tier 2. The
two unsourced values are the circuit volume and the default fresh gas flow.

The two tier-3 citations are Gas Man simulation studies. Table 1 of De Wolf et
al. 2012 is the parameter set that the authors fed to Gas Man, and Weber et
al. 2021 describe the product's standard 70 kg patient. Every partition
coefficient the two print is the same.
<!-- not-restated: 70 kg -->

### The agents

| Value | Sevoflurane | Isoflurane | Desflurane | Source and tier |
| --- | ---: | ---: | ---: | --- |
| Blood:gas partition coefficient | 0.65 | 1.3 | 0.42 | Gas Man, as De Wolf et al. 2012 Table 1 prints it (tier 3) |
| Vessel-rich tissue:gas | 1.1 | 2.1 | 0.54 | Yasuda, Targ and Eger 1989 (tier 1), as Gas Man's figures |
| Muscle tissue:gas | 2.4 | 4.5 | 0.97 | as above |
| Fat tissue:gas | 34.0 | 70.0 | 13.0 | as above |
| Vessel-rich tissue:blood (derived) | 1.6923 | 1.6154 | 1.2857 | tissue:gas ÷ blood:gas |
| Muscle tissue:blood (derived) | 3.6923 | 3.4615 | 2.3095 | tissue:gas ÷ blood:gas |
| Fat tissue:blood (derived) | 52.3077 | 53.8462 | 30.9524 | tissue:gas ÷ blood:gas |
| 1 MAC at age 40 (percent) | 1.80 | 1.17 | 6.6 | Mapleson 1996 (tier 2) |
| MAC-awake (fraction of 1 MAC) | 0.34 ± 0.05 | 0.31 ± 0.05 | 0.36 ± 0.063 | Katoh et al. 1993 for sevoflurane and isoflurane; Chortkoff et al. 1995 for desflurane (tier 1) |
| Maximum delivered concentration (percent) | 8.0 | 5.0 | 18.0 | Dräger Vapor 2000 product information; Datex-Ohmeda Tec 5 manual; Johnston et al. 1994 on the Tec 6 (tier 1) |
| Molar mass (g/mol) | 200.05 | 184.49 | 168.04 | ChEMBL formula masses (tier 2, because a molar mass is computed from the formula) |
| Liquid density at 20 °C (g/mL, mean ± SD) | 1.5203 ± 0.0008 | 1.5019 ± 0.0006 | 1.4651 ± 0.0004 | Laster, Fang and Eger 1994 (tier 1) |
<!-- provenance: data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65 -->
<!-- provenance: data/agents/isoflurane.json blood_gas_partition_coefficient = 1.3 -->
<!-- provenance: data/agents/desflurane.json blood_gas_partition_coefficient = 0.42 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.vessel_rich = 1.1 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.vessel_rich = 2.1 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.vessel_rich = 0.54 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.muscle = 2.4 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.muscle = 4.5 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.muscle = 0.97 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.fat = 34 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.fat = 70 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.fat = 13 -->
<!-- provenance: data/agents/sevoflurane.json mac_at_age_40_percent = 1.8 -->
<!-- provenance: data/agents/isoflurane.json mac_at_age_40_percent = 1.17 -->
<!-- provenance: data/agents/desflurane.json mac_at_age_40_percent = 6.6 -->
<!-- provenance: data/agents/sevoflurane.json mac_awake.fraction_of_mac = 0.34 -->
<!-- provenance: data/agents/isoflurane.json mac_awake.fraction_of_mac = 0.31 -->
<!-- provenance: data/agents/desflurane.json mac_awake.fraction_of_mac = 0.36 -->
<!-- provenance: data/agents/sevoflurane.json mac_awake.standard_deviation_fraction_of_mac = 0.05 -->
<!-- provenance: data/agents/isoflurane.json mac_awake.standard_deviation_fraction_of_mac = 0.05 -->
<!-- provenance: data/agents/desflurane.json mac_awake.standard_deviation_fraction_of_mac = 0.063 -->
<!-- provenance: data/agents/sevoflurane.json max_delivered_concentration_percent = 8 -->
<!-- provenance: data/agents/isoflurane.json max_delivered_concentration_percent = 5 -->
<!-- provenance: data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- provenance: data/agents/sevoflurane.json molar_mass_g_mol = 200.05 -->
<!-- provenance: data/agents/isoflurane.json molar_mass_g_mol = 184.49 -->
<!-- provenance: data/agents/desflurane.json molar_mass_g_mol = 168.04 -->
<!-- provenance: data/agents/sevoflurane.json liquid_density.g_ml = 1.5203 -->
<!-- provenance: data/agents/isoflurane.json liquid_density.g_ml = 1.5019 -->
<!-- provenance: data/agents/desflurane.json liquid_density.g_ml = 1.4651 -->
<!-- provenance: data/agents/sevoflurane.json liquid_density.measured_at_celsius = 20 -->
<!-- provenance: data/agents/isoflurane.json liquid_density.measured_at_celsius = 20 -->
<!-- provenance: data/agents/desflurane.json liquid_density.measured_at_celsius = 20 -->

**Blood:gas.** Each agent's data file cites primary measurements beside the
stored tier-3 value and marks them as not adopted. Against the older
measurements (Strum and Eger 1987 for sevoflurane, Lerman et al. 1984 for
isoflurane, Eger 1987 for desflurane) the stored values are 5.2%, 11.0% and
0.9% low. Esper et al. 2015 measured all three in 120 surgical patients at 37
°C. Only its abstract was read. Against its means the stored values are 12.2%,
10.3% and 26.3% low. Desflurane's gap is the widest in the project, about 3.8
of Esper's standard deviations. Weber et al. note in their own Table 1 that Gas
Man's blood/gas coefficients "differ from them observed by Esper et al." The
Gas Man values were kept because all twelve partition coefficients then come
from one table, so the three agents can be compared directly.

**Tissue:gas.** All nine coefficients are Gas Man's figures for the human
measurements of Yasuda, Targ and Eger (1989). That
study measured all three agents in the same specimens, in one laboratory with
one technique, so a systematic error in the technique affects every agent
alike. The specimens were from 14 autopsies, 6 to 10 per tissue, with a mean
age of 65.8 ± 14.4 yr, equilibrated at 37 °C. Each cell below gives the stored
value, the paper's mean ± SD, and the difference in SDs.

| | Vessel-rich (Yasuda's brain) | Muscle | Fat |
| --- | ---: | ---: | ---: |
| Sevoflurane | 1.1 vs 1.15 ± 0.07 (−0.71 SD) | 2.4 vs 2.38 ± 1.03 (+0.02 SD) | 34.0 vs 34.0 ± 6.0 (exact) |
| Isoflurane | 2.1 vs 2.09 ± 0.10 (+0.10 SD) | 4.5 vs 4.40 ± 1.97 (+0.05 SD) | 70.0 vs 64.2 ± 12.3 (+0.47 SD) |
| Desflurane | 0.54 vs 0.54 ± 0.02 (exact) | 0.97 vs 0.94 ± 0.35 (+0.09 SD) | 13.0 vs 12.0 ± 2.0 (+0.50 SD) |
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.vessel_rich = 1.1 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.muscle = 2.4 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.fat = 34 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.vessel_rich = 2.1 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.muscle = 4.5 -->
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.fat = 70 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.vessel_rich = 0.54 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.muscle = 0.97 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.fat = 13 -->
<!-- not-restated: 0.05 -->

The vessel-rich coefficient is Yasuda's *brain* value (isoflurane's stored 2.1
against 2.09, desflurane's 0.54 against 0.54). A user reading the
vessel-rich trace is reading a brain trace. Yasuda's paper measured no
blood:gas coefficient. Its tissue:blood figures divide the tissue:gas values
by published blood:gas values adjusted for the cohort's age.
`docs/PARAMETERS.md` § "v0.2.0: isoflurane and desflurane" gives how far the
blood:gas values that each tissue's figures imply lie from the three stored
here.
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.vessel_rich = 2.1 -->
<!-- provenance: data/agents/desflurane.json tissue_gas_partition_coefficients.vessel_rich = 0.54 -->

**Maximum delivered concentration.** This is the calibrated dial maximum of
the vaporizers that each source names: the Dräger Vapor 2000 and the 8% model
of the Datex-Ohmeda Tec 5 Sevotec for sevoflurane, the Datex-Ohmeda Isotec 5
and Penlon Sigma Delta for isoflurane, and the Tec 6 for desflurane. It sets
the top of the delivered-concentration dial. It is a device limit. It is not a
physiologic or safety limit, and it says nothing about whether a concentration
is appropriate for a patient. Another desflurane vaporizer, or an injector that
delivers into the circle, is not bound by 18%. Nor is every isoflurane
vaporizer bound by 5%: a Dräger Vapor 2000 for isoflurane reaches 6%.
<!-- provenance: data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- provenance: data/agents/sevoflurane.json max_delivered_concentration_percent = 8 -->
<!-- provenance: data/agents/isoflurane.json max_delivered_concentration_percent = 5 -->

These vaporizers work in two different ways. The sevoflurane and isoflurane
vaporizers are variable-bypass vaporizers: the dial splits the fresh gas
between a bypass and a chamber in which the gas flows over the liquid agent
and leaves saturated with vapor. The Tec 6 is not a variable-bypass
vaporizer. Dosch and Tharp call it a gas–vapor blender, which heats
desflurane and adds pure vapor to the fresh gas. Johnston et al. (1994)
describe it as "an electrically heated, pressurized, electromechanically
coupled dual-circuit blender". The two designs behave differently away from
sea level (§ "Altitude"). The model fixes ambient pressure at 760 mmHg, so it does
not need to know which design each maximum comes from.

**MAC.** The stored MAC is Mapleson's 1996 meta-analytic MAC at age 40:
1.80% sevoflurane, 1.17% isoflurane and 6.6% desflurane. It is not adjusted for
age, because the reference adult has no age. No equation uses it. It sets the dial's starting position, so each
run opens at 1 MAC, and it is the divisor for every value shown in MAC
multiples. The simulator refuses any agent whose own vaporizer cannot deliver
its 1 MAC. § "MAC multiples" gives what a MAC at age 40 means for the display.
<!-- provenance: data/agents/sevoflurane.json mac_at_age_40_percent = 1.8 -->
<!-- provenance: data/agents/isoflurane.json mac_at_age_40_percent = 1.17 -->
<!-- provenance: data/agents/desflurane.json mac_at_age_40_percent = 6.6 -->

**MAC-awake.** Katoh et al. (1993) determined sevoflurane and isoflurane
MAC-awake by a slow, equilibrated washout and by a fast one. Slow washout gave
0.34 of MAC for sevoflurane and 0.31 for isoflurane, against 0.22 for both by
fast washout. Katoh attributes the disagreement to end-tidal-to-arterial and
arterial-to-cerebral differences, which this model represents as the gap
between the alveolar and vessel-rich traces. The stored values are the
slow-washout ones, and they belong against the vessel-rich trace. Katoh's brain
concentration at awakening during fast washout (0.30 and 0.26 of MAC with
arterial pressure set equal to end-tidal, 0.34 and 0.30 with a correction for
20% dead-space gas) was calculated from a one-compartment brain model and was
not measured. So the stored values, and the choice of the vessel-rich trace,
rest on a modeled estimate that agrees with an equilibrated measurement.
<!-- provenance: data/agents/sevoflurane.json mac_awake.fraction_of_mac = 0.34 -->
<!-- provenance: data/agents/isoflurane.json mac_awake.fraction_of_mac = 0.31 -->

The three agents' fractions were not determined by one method. Katoh's
slow-washout arm is descending. Chortkoff et al. and Song et al. (2005)
determined
desflurane MAC-awake by ascending stepwise equilibration. All are equilibrated
determinations, so all three belong against the vessel-rich trace, but each
agent keeps its own value.

MAC-awake is stored as a fraction of MAC and never as a percent, because a
published percent is tied to the MAC of its own population. Chortkoff's
desflurane MAC-awake of 2.60% is 36% of a MAC of about 7.25%, the figure of
Rampil et al. (1991) for ages 18-30. Dividing 2.60% by the stored 6.6% would
give 0.394, and the band would be drawn 9.4% too high. At 0.36 of 6.6% the
band's center is 2.38%. Song et al. measured 2.17 ± 0.25%, so the center lies
within one SD of their mean.
<!-- provenance: data/agents/desflurane.json mac_awake.fraction_of_mac = 0.36 -->
<!-- derived: 0.394 from data/agents/desflurane.json mac_at_age_40_percent = 6.6, mac_awake.fraction_of_mac = 0.36 -->
<!-- derived: 2.38 percent from data/agents/desflurane.json mac_awake.fraction_of_mac = 0.36, mac_at_age_40_percent = 6.6 -->

### The reference adult

| Parameter | Value | Unit |
| --- | ---: | --- |
| Reference patient weight | 70.0 | kg |
| Alveolar gas volume | 2.5 | L |
| Venous blood-pool volume | 1.222 | L |
| Vessel-rich tissue volume | 6.0 | L |
| Muscle tissue volume | 33.0 | L |
| Fat tissue volume | 14.5 | L |
| Vessel-rich flow fraction | 0.76 | dimensionless |
| Muscle flow fraction | 0.18 | dimensionless |
| Fat flow fraction | 0.06 | dimensionless |
| Default alveolar ventilation | 4.0 | L/min |
| Default cardiac output | 5.0 | L/min |
<!-- provenance: data/patients/reference_adult.json weight_kg = 70 -->
<!-- not-restated: 70.0 -->
<!-- provenance: data/patients/reference_adult.json alveolar_gas_volume_l = 2.5 -->
<!-- provenance: data/patients/reference_adult.json venous_pool_volume_l = 1.222 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.vessel_rich.volume_l = 6 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.muscle.volume_l = 33 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.volume_l = 14.5 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.vessel_rich.perfusion_fraction = 0.76 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.muscle.perfusion_fraction = 0.18 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.perfusion_fraction = 0.06 -->
<!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->

Ten of the eleven come from the Gas Man default patient (tier 3). The venous
pool is the eleventh.

**The reference patient adopts no primary source.** The longest chain behind it
runs Gas Man (tier 3) to Lowe and Ernst 1981 (tier 2) to ICRP Committee II 1960
(tier 2), and contains no measurement. The volumes and flows are the source's
absolute values for a 70 kg adult. They are not scaled from the weight, which
no equation uses, so changing the weight alone would change nothing.
<!-- provenance: data/patients/reference_adult.json weight_kg = 70 -->

**Five parameters have a measurement cited beside them and not adopted:**

- *Alveolar gas volume.* Hudgel and Devadatta (1984) measured FRC by helium
  dilution in ten healthy awake men. Read with Wahba's (1991) review of the
  roughly 20 percent reduction under general anesthesia, that brackets the
  stored volume.
- *Cardiac output.* Cattermole et al. (2017) measured a median of 5.51 L/min in
  686 subjects of 50 to 75 kg. The stored 5.0 L/min is 9.3 percent below it.
  Lowe and Ernst's relation, $`0.2M^{3/4}`$ for body mass $`M`$ in kg, gives
  4.84 L/min at 70 kg, and is derived and not measured.
- *Muscle volume.* Janssen et al.'s (2000) whole-body MRI gives a
  skeletal-muscle mass that appears to agree with the stored volume. The
  agreement is a coincidence, because those men averaged about 86 kg.
- *Fat flow fraction.* Heinonen et al.'s (2012) PET measurement of resting
  adipose perfusion is about half of what the stored fraction implies. This is
  the largest of the five gaps, and it changes the shape of a displayed curve
  (§ "The fat group's blood flow").
- *Muscle flow fraction.* Frayn and Karpe's (2014) review supplies the
  comparison. It shows that the fat gap concerns the absolute flow and not the
  muscle-to-fat ratio, which the stored fractions get right.
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->
<!-- provenance: data/patients/reference_adult.json weight_kg = 70 -->

**The other six have no comparison.** The weight is a label. The default
alveolar ventilation is Gas Man's program default. The vessel-rich volume and
flow fraction and the fat volume each combine several tissues, and no single
measurement exists of what the model means by them. The venous pool is a
well-mixed volume and is not the physiologic venous blood volume, which is
several times larger.

**Venous pool, 1.222 L.** Davis and Mapleson (1981) state on p. 400 that for
models of inhaled anesthetics the venous pools may be combined, "in which case
it would be marginally more accurate to make ... the combined venous pool 1222
ml (23.6%)" of the blood volume of a 70 kg standard man. They derive it from
the ICRP (1975) blood distribution, so it is tier 2. It replaced Gas Man's
program default of 1.0 L. At 5.0 L/min of cardiac output, the mixed-venous time
constant is 14.7 s, against 12.0 s at 1.0 L.
<!-- provenance: data/patients/reference_adult.json venous_pool_volume_l = 1.222 -->
<!-- not-restated: 70 kg -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->

### The breathing circuit

| Parameter | Value | Unit |
| --- | ---: | --- |
| Breathing-circuit volume | 6.0 | L |
| Default fresh gas flow | 4.0 | L/min |

**Neither value adopts a source of any tier.**

**Circuit volume.** Gas Man's Workbook (p. 168) and De Wolf et al. 2012 both
give 8.0 L. No record gives a reason for 6.0 L. At the default flow the
circuit time constant, $`V_C/\dot V_F`$, is 90 s here and 120 s at 8.0 L, so
the apparatus lag is 25% shorter. That lag is the part of the inspired curve
that a user is most likely to attribute to uptake. A run meant to reproduce
a published Gas Man trajectory has to set the volume to 8.0 L. The 6.0 L is an
assembled total, and no source divides it between apparatus and patient
circuit.
<!-- provenance: data/machines/reference_circle_system.json circuit_volume_l = 6 -->

Machines in current use hold less. Shin et al. (2017) print apparatus volumes
of 4.7 L for a Dräger Primus, 2.1 L for a Perseus A500 and 2.0 L for a Zeus IE.
With the 1.2 L patient circuit they used, the assembled totals are 5.9, 3.3 and
3.2 L, without the 3 L reservoir bag. At the default flow the circuit time
constant therefore runs from 89 s to about 50 s, a factor of about 1.8 across
machines that a user could meet in one department.

Volume is not the whole difference between machines. Fukuda et al. (2006)
moved the fresh gas inlet from beside the absorber to beside the patient.
During low-flow anesthesia on two decoupling-style machines, the
inspired-to-delivered ratio rose significantly for sevoflurane, and for
isoflurane on the one machine where it was compared. A third machine showed no
significant change. The abstract, which is all the project has read, does not
say whether moving the inlet changed the circuit's volume. That ratio,
$`F_I/F_D`$, is what the circuit equation computes, and the model does not
represent the layout of a machine's internal gas paths.

**Default fresh gas flow.** The 4.0 L/min is a teaching default. It is not a
clinical recommendation and makes no claim about clinical practice. No
published counterpart exists in any source the project has reached. De Wolf et
al. used 1 L/min, and Weber et al. used 10 L/min for washout. At 4.0 L/min the
circuit time constant is 90 s: long enough for the machine lag to show as a
distinct phase of the early rise, and short enough to resolve within the first
minutes of a run. A default of 0.5 L/min would have no source either, and
would put the apparatus lag at 12 minutes.
<!-- provenance: data/machines/reference_circle_system.json default_fresh_gas_flow_l_min = 4 -->
<!-- not-restated: 10 L/min -->

## Controls and their limits

### The four controls

Four settings are the model's only inputs. Each can be changed during a run
without resetting the model's state.

| Control | Supported range (both ends included) |
| --- | --- |
| Fresh gas flow | 0 to 10 L/min |
| Delivered concentration | 0 to the maximum of the agent's vaporizer |
| Alveolar ventilation | 0 to 12 L/min |
| Cardiac output | 0 to 10 L/min |
<!-- provenance: core/supported_ranges.py MAXIMUM_FRESH_GAS_FLOW_L_MIN = 10 -->
<!-- provenance: core/supported_ranges.py MAXIMUM_ALVEOLAR_VENTILATION_L_MIN = 12 -->
<!-- provenance: core/supported_ranges.py MAXIMUM_CARDIAC_OUTPUT_L_MIN = 10 -->

A change affects transfers from the next step on. Changing the delivered
concentration does not alter the concentration already in the circuit.
Changing ventilation does not alter what the circuit or the alveoli already
hold. Changing cardiac output does not alter what blood or tissues already
hold, but it recalculates the tissue flows, $`Q_i = f_iQ`$.

The maxima for the three flows come from no source. Each is the edge of the
settings that the interface offers and that the model's checks cover.

**The simulator refuses a setting outside these ranges.** The model's results
have been compared with an independent calculation and with measured human
data only across them. Solved for a cardiac output of 1000 L/min, the
equations would give a precise answer to a question that physiology does not
ask, and nothing on the display would invite doubt.

**Fresh gas flow has a second limit: what the attached anesthesia machine can
deliver.** A machine can narrow the flows a run accepts and can never widen
them. The machine that ships with the simulator declares no deliverable range,
because no operator's manual or manufacturer specification giving one could be
obtained for any of the eight machines surveyed. No declared range means no
claim. It does not mean a machine known to be unlimited.

**Zero is a supported setting on every control.** A zero flow removes a
transfer term and divides nothing by zero. At $`Q=0`$ the tissue and venous
compartments stop changing, and the alveolar equation loses its uptake term.
The low end of each flow is also where the teaching is. Reducing cardiac
output accelerates alveolar wash-in, because less agent is carried away from
the lungs. With sevoflurane at 1 MAC and the other defaults, $`F_A/F_I`$ at
five minutes is 0.60 at 10 L/min, 0.68 at 5 L/min, 0.75 at 2.5 L/min, 0.85 at
1 L/min and 0.96 at zero. Zero alveolar ventilation is apnea.
<!-- not-restated: 10 L/min, 5 L/min -->

A run at zero cardiac output shows where the agent goes when perfusion stops,
and nothing else. It does not model circulatory arrest, cardiopulmonary bypass
or ECMO, and nothing about a patient's condition follows from it.

The circuit volume and the alveolar gas volume are fixed parameters. Neither
is a control.

### When a control change takes effect

A control change takes effect at the next whole second, up to one second after
it is made, so its timing is accurate to one second and no better. A slider
move is resolved to one second, and a change made and reversed within one
second never reaches the model.

For an ordinary control action, the delay matters less than the uncertainty
in the blood:gas and muscle coefficients does, and more than the uncertainty
in the vessel-rich and fat coefficients. When a case opens with the dial moved
from off to 1 MAC, a change that takes effect one second late displaces a
displayed concentration by up to 0.073 percentage points, for desflurane. In
the first hour at 1 MAC, one standard deviation of the blood:gas coefficient
displaces a displayed compartment by up to 0.090 percentage points, and one of
the muscle coefficient by up to 0.99. One standard deviation of the
vessel-rich or fat coefficient displaces one by up to 0.054 or 0.040
percentage points (§ "Precision").

**An abrupt ventilation change is the exception.** A ventilator start that
takes effect one second late shifts the alveolar reading by up to 1.3
percentage points. That is more than one standard deviation of any single
coefficient moves a readout in the first hour. The shift fades as the two runs
converge: it is 1.0 percentage points three seconds after the change and 0.5
after eight seconds. The figure is desflurane's, with the dial at its 18%
maximum, the ventilator off for five minutes and ventilation then started at
12 L/min. It is about a fifth of desflurane's 1 MAC of 6.6%. The same
maneuver gives 0.59 percentage points for sevoflurane and 0.36 for
isoflurane.
<!-- not-restated: 1.3, 12 L/min, 0.36 -->
<!-- provenance: data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- provenance: data/agents/desflurane.json mac_at_age_40_percent = 6.6 -->

**Above 5× playback, a control change can wait longer than one second.** At
1× and 5×, a change waits only for the next whole second. At a faster rate the
program takes several steps at once, so a setting changed during playback
first acts up to 2 s later at 20×, 6 s at 60× and 30 s at 300×. The same
slider moves made at two playback rates are therefore different inputs and
produce different runs. An ordinary dial change costs far less than the worst
abrupt maneuver: about 19 times less at 1× and 5×, 17 times at 20×, 14 times
at 60× and about 6 times at 300×, where it reaches 1.7 percentage points.

- Each recorded control change carries the simulated second at which it
  acted, so the record is exact to the step at every rate.
- An exact route exists at every rate: pause, change, resume. A setting
  changed during a pause acts from the second on which the run resumes. Use
  this route to time a maneuver, and use faster playback to watch one.

### Run length

**A run is supported for 24 hours of elapsed simulated time.** Past that
point the equations still solve exactly. What stops is the claim that the
solution represents a patient. The 24 hours belong to the case: a branch
taken at 23 h has one hour left.
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->

Two omissions set the limit, and both are negligible over a case and not over
days:

- **Metabolism.** Sevoflurane constrains the limit, because 2% to 5% of the
  absorbed dose is metabolized, against far less for isoflurane and desflurane.
  Its metabolism begins immediately. Kharasch's review reports these figures
  and finds that metabolism "does not contribute to the termination of clinical
  drug effect" (Kharasch 1995). That holds while ventilation and perfusion
  dominate the trace, and becomes progressively false once only the slow tail
  is still moving.
- **The fat group's flow** (§ "The fat group's blood flow"), which acts directly on the slow tail of
  washout.
<!-- not-restated: 5 % -->

The 24 hours are not inside the exposure range over which sevoflurane's
metabolism was measured. The studies of plasma fluoride that Kharasch's review
summarizes gave doses from 0.35 to 9.5 MAC-hours. A run
whose alveolar fraction is held near 1 MAC gains about one MAC-hour per hour,
so it leaves the measured range at about 9.5 hours and reaches about 24
MAC-hours at the limit. Counted at the dial, a run held at sevoflurane's 8%
maximum reaches at most about 107 MAC-hours. Past the measured range, even the
size of the omission is unmeasured.
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->
<!-- provenance: data/agents/sevoflurane.json max_delivered_concentration_percent = 8 -->

Within the 24 hours, the washout tail already lacks its largest measured term
(§ "Intertissue diffusion: the missing fourth compartment").
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->

**Volatile sedation in intensive care is out of scope.** It runs for days
through an anesthetic-conserving device, which is the regime in which this
model is wrong. Supporting it needs metabolism first.

## Reading the display

### Reading a concentration

The alveolar readout is labeled "Alveolar", with "end-tidal-equivalent"
below. It shows the concentration in the model's one well-mixed alveolar
compartment, which is the value a monitor's end-tidal reading estimates in a
patient. The model has no dead space, airway sampling delay or shunt, so the
readout is not a simulated end-tidal measurement.

No arterial concentration is displayed, because $`F_a \equiv F_A`$ and a
separate readout would show the alveolar number twice.

The percent unit is `% of 1 atm` and not `vol %`. Only the circuit and
alveolar compartments have a gas-phase volume fraction. The mixed-venous,
vessel-rich, muscle and fat compartments hold a partial pressure, which
convention quotes as a percent of one atmosphere.

**A compartment's concentration is not its amount.** With sevoflurane at a
1 MAC dial, fat holds a fifth of all the agent in the run at 60 minutes, at a
partial pressure of 0.03% of an atmosphere. Across the three agents at a 1 MAC
dial, fat holds a fifth of the stored agent at one hour and a third at three
hours, which the fat trace cannot show.

### MAC multiples

$$
\text{MAC multiple} = \frac{100F}{\mathrm{MAC}_\%}
$$

The MAC multiple is a unit of the interface, not of the model. The display
shows it, and a MAC target is set in it. The model neither stores a
compartment's MAC multiple nor computes one. It also does not:

- compute MAC-hours or an age-adjusted MAC, or sum MAC fractions across
  agents;
- model an effect-site compartment or any depth-of-anesthesia endpoint; or
- imply that an alveolar concentration equal to the stored MAC corresponds to
  any clinical state in a particular patient.

The display therefore shows a ratio to 1 MAC, written `×MAC`, and never a
depth.

**What a MAC multiple means depends on the compartment.** MAC is defined for
the alveolar (end-tidal) concentration at one atmosphere in a nominal
40-year-old, as the population ED50 for immobility in response to a
standardized surgical stimulus.

- On the **alveolar** compartment, a MAC multiple has its conventional
  meaning, subject to the limits below.
- On the **circuit, mixed-venous, vessel-rich, muscle and fat** compartments,
  it means only that the compartment's partial pressure is N times the
  alveolar partial pressure that would be 1 MAC. It does not mean that the
  patient is at N MAC of anesthetic depth.

Three limits apply to every compartment:

1. MAC falls about 6% per decade of age (Mapleson 1996). The reference adult
   has no age, so every run divides by the MAC at age 40.
2. The MAC multiples of co-administered agents add, and the model runs one
   agent at a time.
3. Opioids, temperature and patient factors modify MAC, and the model
   represents none of them.

**The MAC that the MAC-multiple display divides by is a 40-year-old's.** Each
agent's stored MAC is Mapleson's meta-analytic MAC at age 40 (Br J Anaesth
1996;76:179-185), with 95% confidence limits of about ±7% (±10% for
desflurane). A patient older than 40 reaches 1 MAC at a lower concentration
than the display assumes, and a younger patient at a higher one. Two agents at
1 MAC each are equipotent only to within those limits. The choice of MAC
changes no curve's shape or timing. The interface prints the MAC and its age
beside the chart, so a user can compare it with the value they would use for
their own patient.

### The MAC-awake band and the 1 MAC line

The compartment chart carries two horizontal references for the agent in use.
A **band** marks MAC-awake, the concentration at which half of a population
responds to verbal command. A **line** marks the nominal 1 MAC. Neither is
modeled. Both are published constants drawn on the chart's percent axis.

The gap between them shows the decrement required for arousal. Chortkoff et
al. state that "along with pharmacokinetics, the ratio of the awakening
concentration to the anesthetizing concentration (MAC-awake/MAC) determines
time to awakening".

**The band spans one standard deviation either side of the published mean.**
It covers roughly the middle two thirds of a population. It is not a
prediction for the patient on the screen, and the interface shows no
time-to-wake-up figure of any kind.

**Read the band against the vessel-rich trace.** The model has no effect-site
compartment, so the alveolar trace is the fastest patient trace on the chart
and the furthest from where responsiveness returns. In one simulation, sevoflurane ran
for 3 hours at the opening dial of 1.80%, which is the stored 1 MAC, and
4 L/min of fresh gas. That brought the alveolar fraction only to 1.52%, or
0.84 MAC. The vaporizer was then
turned off and the fresh gas flow raised to 10 L/min. The alveolar trace
crossed the band's center at 2.86 min and the vessel-rich trace at 6.55 min,
2.29 times later.
<!-- provenance: data/agents/sevoflurane.json mac_at_age_40_percent = 1.8 -->
<!-- provenance: data/machines/reference_circle_system.json default_fresh_gas_flow_l_min = 4 -->
<!-- not-restated: 10 L/min -->

**At a 1 MAC dial, no patient trace reaches the 1 MAC line, however long the
case runs.** Muscle and fat keep taking up agent for many hours, so the blood
returning to the lungs stays below alveolar gas. That keeps the alveolar
fraction below the inspired fraction, and rebreathing keeps the inspired
fraction below the dial. This happens in real patients too.

**Three misreadings of the band all make emergence look faster than the model
says:**

1. reading the band against the alveolar trace;
2. using a slow-washout MAC-awake value against a fast-washout alveolar trace,
   where 0.22 would be the matching figure;
3. dividing a published MAC-awake percent by a MAC other than the one its
   population was measured against.

A user who takes away any of these carries into practice the belief that a
patient is more awake than they are.

**The stored MAC is a fourth source of error in the band's height.** The
band is drawn at a fraction of Mapleson's MAC at age 40, whose 95% confidence
limits are about ±7%, and ±10% for desflurane. The traces are absolute partial
pressures and do not depend on MAC, so an error in the stored MAC moves the
band against them by the same proportion. In the washout run above, the
vessel-rich trace crosses sevoflurane's drawn band center of 0.612% at
6.55 min. A patient older than 40 has a lower MAC, so the band drawn at the
MAC at age 40 sits above that patient's own and teaches an earlier wake-up.
Katoh's own age-adjusted MAC (2.56 − 0.0156 × age percent for sevoflurane,
1.43 − 0.0061 × age for isoflurane) gives 1.94% and 1.19% at age 40. The
stored MAC is 7.0% and 1.3% below those, so at age 40 the band sits slightly
low and teaches a slightly late wake-up. The drawn centers are 0.612% and
0.363%, against 0.658% and 0.368%. Both differences are much less than the
standard deviation of Katoh's fractions, 0.05 of MAC.
<!-- provenance: data/agents/sevoflurane.json mac_awake.standard_deviation_fraction_of_mac = 0.05 -->
<!-- derived: 7.0% from data/agents/sevoflurane.json mac_at_age_40_percent = 1.8 -->
<!-- derived: 1.3% from data/agents/isoflurane.json mac_at_age_40_percent = 1.17 -->
<!-- derived: 0.612 percent from data/agents/sevoflurane.json mac_awake.fraction_of_mac = 0.34, mac_at_age_40_percent = 1.8 -->
<!-- derived: 0.363 percent from data/agents/isoflurane.json mac_awake.fraction_of_mac = 0.31, mac_at_age_40_percent = 1.17 -->

### The $`F_A/F_I`$ plot

A second plot draws the modeled alveolar fraction divided by the modeled
inspired fraction, on a fixed axis from 0 to 1. It is a view of its own, with
its own time window. Of the workspaces supplied with the simulator, only
Induction shows it. The uptake literature is taught from this curve, so the
plot can be laid beside a published figure.

- **The ratio is a modeled value.** It has the alveolar compartment's limits:
  no airway sampling delay and no dead space. It is not a depth of anesthesia,
  a time to any endpoint, or a prediction for a patient.
- **The denominator is the modeled inspired concentration and not the
  vaporizer dial.** The circuit approaches the delivered concentration only
  over its own time constant, so early in a run the two differ substantially.
- **The curve is the textbook wash-in curve only while the inspired
  concentration is held constant.** If the vaporizer setting or the fresh gas
  flow changes mid-run, a rise across the change shows the setting moving and
  does not show uptake slowing. The plot carries marks where each setting
  changed.
- The ratio is shown to two decimals. Yasuda et al. (1991a, 1991b) report
  0.850, 0.733 and 0.90 with standard deviations of 0.018, 0.027 and 0.01, so a
  third decimal would be finer than that spread.

### Precision

| Quantity | Displayed to |
| --- | --- |
| Concentrations and the delivered dial | 0.01 percentage points |
| MAC multiple | 0.01 MAC (0.02 percentage points of sevoflurane, 0.012 of isoflurane, 0.06 of desflurane) |
| Simulated time | 1 s, one step |
| Fresh gas flow, alveolar ventilation, cardiac output | 0.1 L/min |
| A run's delivered, exhausted or stored total | 0.1 L of equivalent pure agent gas |
| One compartment's amount, in the schematic | Two significant figures of milliliters of vapor, and never finer than 0.01 mL |
| The delivered total, in the cost view | 1 mL of liquid |
<!-- not-restated: 0.06 -->
<!-- provenance: core/simulation_step.py SIMULATION_STEP_S = 1 -->

A positive concentration that would round to `0.00%` is displayed as
`<0.01%`, so `0.00%` means that no agent has arrived. Each slider moves in
steps of its display resolution, so the value applied to the model is exactly
the value printed beside the control. An amount of agent gas is labeled "L
vapor" or "mL vapor", and an amount of liquid "mL of liquid", because a bare
"L" or "mL" beside an anesthetic invites a user to take it as liquid.

**Each digit shown is accurate for this model with its parameters. No
displayed value can be trusted to its last digit as a prediction about a
patient.** Within a run the simulation resolves about nine decimal places more
than the readout shows. Between patients the spread is much coarser. When one
stored partition coefficient is changed by one published standard deviation
and the run is repeated at 1 MAC with the reference adult's flows, the largest
shift of any reading, in percentage points, is:

| Coefficient changed by one SD | In the first hour | Over 24 h |
| --- | --- | --- |
| Blood:gas | 0.020 to 0.090 | 0.024 to 0.13 |
| Vessel-rich tissue:gas | 0.010 to 0.054 | 0.010 to 0.054 |
| Muscle tissue:gas | 0.15 to 0.99 | 0.21 to 1.0 |
| Fat tissue:gas | 0.0034 to 0.040 | 0.074 to 0.44 |
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->

Each range covers the three agents, and desflurane always gives the largest
shift. In the first hour the muscle coefficient alone moves a reading by up to
99 counts of the last digit. The last digit separates two moments of one run,
not two patients. The readouts show two decimals because at one decimal the
muscle and fat readings stay at `0.0%` while those compartments fill.

A user can rely on which of two compartments the readouts show as higher,
except possibly while the two cross. A gap worked out from two readings can
differ from the true gap by up to one count of the last displayed digit.

### Comparing two runs

A comparison shows two managements of one case. The first run is the
**trunk**. A **branch** continues it in another way from an instant the trunk
passed through, the **fork**.

Before the fork, the two runs are exactly equal. After it, a difference
between them is caused by the settings that differ and by nothing else in the
model. Both runs share the patient, the agent, the equations and parameters,
the circuit volume, the step, every setting up to the fork, and the time
frame, which counts from induction. The difference does not come from
rounding, the playback rate or the computer.

**A comparison can teach only the mechanism:** which way a curve moves when
one thing changes, why, and roughly how fast. It does not say what the
difference means for a patient.

- **The model has one patient and no variability around it.** No equation
  takes weight, age, sex or body composition. The two runs are two
  trajectories of one modeled patient. They are not two patients, two samples
  from a population, or a range. The difference carries no interval, because
  the model contains nothing that could supply one.
- **A branch that differs in cardiac output is still not a second patient.** A
  patient who differs in cardiac output differs in compartment volumes too,
  and the model keeps those fixed. Changing cardiac output alone shifts every
  tissue time constant, $`V_i \lambda_{i:b} / Q_i`$, in a direction that flow
  and volume changing together need not take.
- **Do not read a comparison as "low flow woke this patient twelve minutes
  sooner."** There is no "this patient". The model has no measure of
  responsiveness in which two runs could differ, so nothing "woke". And the
  model does not claim to get a difference in emergence time right to the
  minute.

## How the model compares with measurements in people

The model's arithmetic is checked against exact and independent solutions of
its own equations. Those checks show that it solves the equations correctly.
They do not show that the equations describe a patient. The comparisons below
are the only ones against published human measurements.

**For most stored values, passing these comparisons rules out only large
errors.** A pass does rule out a model whose structure is wrong.

### Wash-in at 30 minutes: agrees

Yasuda et al. published $`F_A/F_I`$ at 30 minutes for all three agents in two
volunteer studies: Yasuda et al. 1991a, in *Anesth Analg*, and Yasuda et al.
1991b, in *Anesthesiology*. The sections below name each paper by its journal.
The figures are mean ± SD, read from the two abstracts.

| Agent | $`F_A/F_I`$ at 30 min | Cohort | Published $`F_I`$ | Source |
| --- | --- | --- | --- | --- |
| Sevoflurane | 0.850 ± 0.018 | n=7 | 1.0% | *Anesth Analg* 1991 |
| Isoflurane | 0.733 ± 0.027 | n=7 | 0.6% | *Anesth Analg* 1991 |
| Desflurane | 0.90 ± 0.01 | n=8 | 2.0% | *Anesthesiology* 1991 |
| Isoflurane | 0.73 ± 0.03 | n=8 | 0.4% | *Anesthesiology* 1991 |

The model lands inside the published standard deviation for every row, and
reproduces the ordering by solubility (desflurane above sevoflurane above
isoflurane). It does so at each of the six fresh gas flows it is run at, from 1 to
10 L/min.
<!-- not-restated: 10 L/min -->

- **The settings were not fitted.** Alveolar ventilation and cardiac output
  are the shipped defaults, 4.0 and 5.0 L/min, fixed before the comparison
  existed. The agreement is sensitive to both. A change of 1 L/min of alveolar
  ventilation either way puts all three agents outside their published spread,
  and 1 L/min of cardiac output moves every agent by more than one SD.
- **One standard deviation tests a plausible individual, not the cohort
  mean.** The standard error of the mean is 2.6 to 2.8 times narrower.
  Desflurane's wash-in sits at +0.79 SD, which is +2.2 SEM. A passing wash-in
  must not be restated as "reproduces the published mean".
<!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->

### The first 25 minutes of wash-in

Compared point by point with the published curves, with $`F_I`$ held fixed
from the first breath as the studies' non-rebreathing circuits held it (which
no setting of the simulator does), the model sits this far from each published
mean:

| Cohort | 1 to 3 min | 5 min | 7.5 to 25 min |
| --- | --- | --- | --- |
| Sevoflurane, n=7 | −0.54 to −0.69 SD | −0.22 SD | +0.48 to +0.77 SD |
| Isoflurane, n=7 | −0.69 to −0.83 SD | −0.18 SD | +0.34 to +0.76 SD |
| Isoflurane, n=8 | −0.59 to −0.67 SD | +0.08 SD | +0.32 to +1.06 SD |
| Desflurane, n=8 | +1.80 to +1.83 SD | +1.83 SD | +1.71 SD at 7.5 min, +2.10 SD at 10 min, then +0.95 to +0.28 SD |
<!-- not-restated: 0.54, 0.18, 0.34, 0.76, 2.10 -->

Sevoflurane and isoflurane follow the published curves within one SD. Their
only point beyond it is isoflurane at 12.5 minutes, +1.06 SD, which is within
a reading error of one SD.

**Desflurane rises faster than its cohort.** Its $`F_A/F_I`$ runs 0.032 to
0.042 above the published curve from 1 to 10 minutes and agrees from 12.5
minutes on. The cause is probably something only desflurane has, because the
same eight volunteers breathed isoflurane from the same cylinder and the model
follows their isoflurane curve. No single stored coefficient, varied within
its measured range, closes the gap. Blood:gas brings the early points within
one SD at about 0.55 or higher, where Eger's 0.424 ± 0.024 does not reach and
Esper et al.'s 0.57 ± 0.04 does. But the 30-minute ratio stays within one SD
at each flow tested only while blood:gas is about 0.46 or lower. At 0.57 it falls
outside at each of them, from −1.35 SD at 10 L/min to −2.61 SD at 1 L/min. The
vessel-rich and muscle coefficients cannot close the gap at any value within
Yasuda, Targ and Eger's measurements (brain 0.54 ± 0.02, muscle 0.94 ± 0.35).
<!-- not-restated: 10 L/min, 0.54 -->

### Elimination at five minutes: does not agree

The same volunteers gave $`F_A/F_{A0}`$ after five minutes of elimination,
where $`F_{A0}`$ is the last alveolar fraction of the 30-minute
administration. At the default settings and 10 L/min of fresh gas, the model
holds more alveolar agent at five minutes than every cohort did.
<!-- not-restated: 10 L/min -->

| Agent | Cohort | Published | Model as shipped | Model with rebreathing removed |
| --- | --- | --- | --- | --- |
| Sevoflurane | n=7 | 0.157 ± 0.020 | 0.2328, +3.79 SD | 0.1540, −0.15 SD |
| Isoflurane | n=7 | 0.223 ± 0.024 | 0.3227, +4.15 SD | 0.2387, +0.65 SD |
| Desflurane | n=8 | 0.14 ± 0.02 | 0.1626, +1.13 SD | 0.0934, −2.33 SD |
| Isoflurane | n=8 | 0.22 ± 0.02 | 0.3227, +5.13 SD | 0.2387, +0.93 SD |
<!-- not-restated: 0.65 -->

**Most of the gap is the breathing system.** $`F_A/F_I`$ has the inspired
fraction in its denominator, so whatever a breathing system does to $`F_I`$
divides out. $`F_A/F_{A0}`$ has no such term, so agent that returns to the
alveoli from the circuit counts as though it had come out of the patient. The
model always rebreathes. During elimination its $`F_I`$ settles near
$`\dot V_A/(\dot V_A + \dot V_F)`$ of $`F_A`$, which is 0.29 at the highest
supported flow (0.30 to 0.32 in the run). The studies did not rebreathe. Each
gave the agents through a non-rebreathing circuit and exchanged it for a fresh
one at exactly 30 minutes (*Anesth Analg* p. 317, *Anesthesiology* p. 490).
Neither paper states the inspired fraction during elimination, so a fraction
at or near zero is inferred.

**The last column exists only as a diagnostic. No fresh gas flow, dial
position or patient setting of the simulator produces it.** With the
rebreathing removed, three of the four cohorts land inside the published
spread, so the model's tissue return does reproduce a human elimination once
the breathing systems are matched. With the circuit in place, the elimination
moves by 11.5 to 21.6 SD between 1 and 10 L/min of fresh gas. Neither column
validates the elimination that a user watches, which is the rebreathing one.
<!-- not-restated: 10 L/min -->

**Desflurane then washes out 2.33 SD too fast.** This is the one comparison
against a human measurement that fails in the direction that overstates
recovery. A user who took desflurane's early washout as a physiologic
prediction would expect a faster fall than Yasuda's volunteers showed. No
parameter value that the human measurements support closes the gap. Raising
blood:gas to 0.57 moves it only from −2.33 SD to −1.97 SD. The cause is not
identified, and the disagreement is left uncorrected.

**On screen the circle system slows desflurane's washout, by an amount that
depends on the settings.** No setting of the simulator removes the circuit, so
a washout on screen cannot be compared with the volunteers' directly. After a
30-minute administration with every setting left unchanged, at the default
alveolar ventilation of 4 L/min and cardiac output of 5 L/min, desflurane's
five-minute ratio is 0.285 at the default fresh gas flow of 4 L/min and 0.163
at 10 L/min, against 0.0934 with the circuit removed. At a high fresh gas flow
with a raised ventilation, the ratio on screen can fall below the volunteers'
mean of 0.14: it is 0.105 at 10 L/min of fresh gas and 8 L/min of alveolar
ventilation. The model's error was found only at the settings of the
published protocol. If it is present at other settings too, a real patient
breathing through the same circuit at the same settings would wash desflurane
out more slowly than the screen shows. **Do not take early desflurane washout
on screen as a prediction of how fast a patient recovers.**
<!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->
<!-- provenance: data/machines/reference_circle_system.json default_fresh_gas_flow_l_min = 4 -->
<!-- not-restated: 10 L/min -->

### Four caveats that go with any statement of these results

1. **The volunteers were breathing nitrous oxide.** Both protocols ran 65 to
   70% N₂O with the potent agents, so the measured curves carry a second-gas
   effect that the model cannot reproduce. The volunteers had breathed 70%
   nitrous oxide for 30 minutes before the potent agents started, so their
   nitrous oxide uptake was already low and the effect was probably small. Its
   size was not measured.
2. **The parameters descend from the same lineage as the measurements.** These
   are Gas Man parameters, derived to reproduce Eger's data. A pass shows that
   the implementation reproduces the intent of its parameter set. It does not
   show that the set is independently right, which is weaker than "validated
   against a human measurement".
3. **The breathing systems differ**, by 3.5 to 4.2 published standard
   deviations per cohort at five minutes of elimination.
4. **The model has no metabolism and no fourth compartment.** Neither matters
   over five minutes. The papers report recovery of the agent taken up as
   101 ± 7% for sevoflurane and 101 ± 6% for isoflurane in the first study,
   and 105 ± 25% for desflurane and 102 ± 13% for isoflurane in the second.
   Halothane gave 64 ± 9%, so the method does detect a metabolized agent. At
   five minutes the fourth compartment's term is 4 to 5% of what remains.

<!-- not-restated: 5 % -->

### What these comparisons can and cannot detect

- For sevoflurane and isoflurane, they detect an error of 1% to 15% in either
  direction in blood:gas and in the vessel-rich group.
- They detect an alveolar gas volume that is too large. A volume a fifth to a
  third larger takes the first minute of wash-in outside one SD for every
  agent. Doubling it moves sevoflurane's 1-minute $`F_A/F_I`$ from 0.538 to
  0.429, which is −2.85 SD. They do not detect a smaller volume for
  sevoflurane.
- **They detect no change at all in fat for sevoflurane or isoflurane.** Fat
  solubility and fat volume set the hours-long tail of washout, from which a
  user judges emergence, and nothing checks them against a measurement.
- They constrain muscle only loosely.
- They do not detect a smaller circuit for sevoflurane or isoflurane, down to
  a tenth of the stored value.

### The first 24 hours of elimination
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->

This comparison shows an omission and claims no agreement. Against the
curves fitted to the volunteers' washout, the shipped model's alveolar tail:

- sits above the fitted curve at five minutes;
- falls below it from 6 to 13 minutes until 0.8 to 2.0 hours, by 15 to 44% at
  the widest, around 15 to 25 minutes;
- runs above it until 3.4 hours for desflurane and 6.9 to 8.4 hours for the
  others, by 12 to 52% at the widest;
- runs below it until 15.3 hours for desflurane and 20.7 to 21.8 hours for the
  others, by a third at the widest near 13 hours, and by a half for desflurane
  near 8 hours; and
- finishes above it, by 12 to 24% at 23.5 hours and by a factor of 2.1 for
  desflurane.
<!-- not-restated: 2.1 -->

In every fitted curve, a fourth compartment that the model lacks carries the
largest term over most of the middle stretch (§ "Intertissue diffusion: the missing fourth compartment"). Until the seventh hour
the rebreathing circuit and the muscle group's slow return hold the shipped
tail above the curve. With the rebreathing removed, the model's tissue return
alone falls, after the first hour, as low as a third to a half of the mean
curve, near hour 8 for desflurane and near hour 13 for the others.

Two limits apply to those figures:

1. **The fitted curve runs above the measured mean where the two can be
   compared.** At five minutes the fitted values are 0.194, 0.243, 0.147 and
   0.228, which are 1.84, 0.83, 0.33 and 0.39 published SD (3.5 to 24%) above
   the measured means. So every ratio above understates the model against the
   volunteers' mean. No measured mean was taken at the later times to correct
   against.
2. **The fourth compartment's term is as uncertain between subjects as it is
   large.** The SDs of its amplitude are 59 to 112% of the means. A tail a
   third to a half below the mean curve over those hours is inside the spread
   of the volunteers' own curves. The direction is settled, and the size is
   known to about a factor of two.

**What a user sees of this.** At a 1% dial, the alveolar readout changes
from a number to `<0.01%` at 4.9, 6.6 and 3.1 hours for sevoflurane,
isoflurane and desflurane, before the stretch over which the trace runs below
the measured mean. A higher dial keeps a number on the readout for longer. A
6% desflurane dial keeps one there until about 7.8 hours, which is inside
desflurane's stretch. So a user who runs a case long can reach the
shortfall.

### Gas Man in patients

The model's parameters and compartment structure descend from Gas Man. A
prospective study measured how closely Gas Man tracks end-expired sevoflurane
in patients (Candries, De Wolf and Hendrickx 2022; abstract read). Twenty-eight
ASA I-II adults having gynecologic or urologic surgery were maintained on
sevoflurane in O₂/air, fourteen on a Dräger Zeus and fourteen on a Getinge
FLOW-i. Fresh gas flow was re-randomized every fifteen minutes over 0.2 to 6
L/min. Each case was re-run in Gas Man with the patient's weight and the same
flows, vaporizer settings and minute ventilation, and with cardiac output at
the Gas Man default. Over the whole hour Gas Man tracked both workstations to
within 10% on both measures, with a drift of −0.96%/h [−1.14, −0.88] on the
FLOW-i and −0.57%/h [−0.85, −0.16] on the Zeus. By phase:

| Workstation | Phase | Median performance error | Median absolute performance error |
| --- | --- | --- | --- |
| FLOW-i (n = 14) | wash-in, 0-15 min | 18% [1, 51] | 21% [8, 51] |
| FLOW-i (n = 14) | maintenance, 15-60 min | 0% [−7, 5] | 6% [2, 10] |
| Zeus (n = 14) | wash-in, 0-15 min | 7% [−6, 28] | 13% [6, 32] |
| Zeus (n = 14) | maintenance, 15-60 min | −1% [−5, 5] | 5% [2, 9] |
<!-- not-restated: 15 min, 18 %, 5 % -->

The brackets are interquartile ranges. A quarter of FLOW-i patients were
tracked worse than 51% through the first fifteen minutes, against worse than
10% over the last forty-five. The authors conclude that Gas Man predicts
end-expired sevoflurane "with better relative performance for simulating
maintenance than wash-in".

The study measures Gas Man and not this implementation. It bounds what Gas
Man's lineage is worth in patients, and it is worth least in the phase the
simulator displays most: the first minutes of the $`F_A/F_I`$ rise. "Agrees with Gas
Man" may not be read as "agrees with a patient" anywhere in a case, and least
of all in the first fifteen minutes.

The gap is not necessarily the patient model's. The two workstations differ in
how they deliver agent into the circle, and their wash-in median absolute
errors differ by a factor of about 1.6, with overlapping interquartile ranges
in different patients. A percentage error is also most sensitive when its
denominator is small and rising, which is the condition of wash-in. The study
does not separate these.

The next section compares this simulator with Gas Man's own program. That
comparison is between two programs, so it says nothing about either one's
agreement with a patient, which this section is the bound on.

### This simulator against Gas Man's own program

This comparison is between two programs and not between a program and a
patient, so it belongs to neither kind of comparison above. It answers one
question: a user who runs the same case in both programs sees two different
curves, and this says how different and why.

Gas Man's own program was published in 2026 at
<https://github.com/rasman/gasmanonline>, so both programs can now be run on
the same case. Five cases were run on 2026-12-26: a wash-in of each agent at
Gas Man's own default settings, a wash-in at a fresh gas flow of 1 L/min, and a
wash-out after thirty minutes of sevoflurane. Both programs ran the same
patient, the same agent values and the same 6.0 L circuit. Each program's six
tensions were read at six times in each case.
<!-- provenance: data/machines/reference_circle_system.json circuit_volume_l = 6 -->

**What a user of both programs sees.** The two curves differ by up to a third
in the first minute, by up to 4.6% from five minutes, and by up to 3.3% from
ten minutes to the end of an hour. In the first minute the muscle, fat and
vessel-rich tensions differ most, by 32.1%, 32.0% and 30.6%, with the venous
tension next at 22.4%; all four are still close to zero then, so a difference
that is large as a percentage is small as a tension. The circuit is the
closest, and the two programs agree on it to within 2.9% at every time in every
case.

**Almost all of the first-minute difference is Gas Man's own time step.** Gas
Man advances each compartment one breath at a time, holding the others at the
values they had when the breath began. This simulator advances all of them
together, every second, and solves its equations exactly over each second. Gas
Man accepts a shorter step, and running the same five cases at a tenth of a
second changes Gas Man's own output by up to 24.7% in the first minute. So most
of what a user sees in the first minute is the length of Gas Man's breath, in
Gas Man, rather than a disagreement about the patient.

**What is left is the venous compartment, and it is a real difference between
the two models.** Gas Man has no venous blood compartment: it mixes the three
tissue tensions by blood flow and calls the result the venous tension, which
makes that tension respond instantly. This simulator fills a 1.222 L venous
pool, which lags the same mixture by 14.7 s at a cardiac output of 5 L/min. At
one minute into a wash-in the two venous tensions differ by about a fifth for
every agent. Replacing this simulator's pool with a volume small enough to
respond instantly brings the two programs to within 0.42% of each other at
every time in every case, and within 0.16% from five minutes. So the venous
pool accounts for the whole of the rest.
<!-- provenance: data/patients/reference_adult.json venous_pool_volume_l = 1.222 -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->

Two consequences for reading a trace. The first is a direction: the venous pool
holds agent back from the lungs, so during a wash-in this simulator's tensions
sit below Gas Man's, and during a wash-out they sit above, because the pool is
still returning agent. The pool's own effect reaches 7% at forty-five minutes
of a wash-out; against Gas Man as it ships the difference there is 3.3%,
because its breath step pushes its wash-out curve the other way and cancels
part of it.

The second is which compartment to distrust, and it depends on which question
is being asked. A user comparing the two screens sees the muscle, fat and
vessel-rich traces differ most in the first minute, as the figures above say.
But that part of the difference is Gas Man's breath step rather than a
disagreement about the patient: the venous tension is the only one of the six
whose difference survives running Gas Man finely, and so the only one where the
two programs genuinely model something different.

**One difference is Gas Man's arithmetic rather than either model.** Gas Man
keeps the numbers that set how fast each tissue fills to about seven digits,
and this simulator keeps them to about sixteen. For the muscle and fat
compartments, run at a tenth of a second, seven digits is not enough: Gas Man's
fat compartment then fills up to 2.4% too fast for isoflurane and 1.7% too fast
for desflurane. At the breath step Gas Man normally runs, the same calculation
is out by less than 0.1%, so this affects nothing a user of Gas Man would see.
It is recorded because it has to be allowed for before the two programs'
muscle and fat tensions can be compared at all.

**What this comparison cannot show.** It says nothing about either program's
agreement with a patient, which the sections above cover and bound. It does not
reach the MAC values, which the two programs do not share and which do not
enter any tension. It covers one patient, one circuit and five cases, at six
times each. And it cannot detect a change to this simulator's venous pool
volume, because that pool is the difference being measured: a comparison cannot
check the one thing it exists to describe.

`tests/reference/test_gasman_engine.py` holds Gas Man's output and the figures
above, and `docs/VERIFICATION.md` § "Required tests" states what it must hold.

## The patient model that is specified but not yet built

Everything above describes the simulator as it runs today: one 70 kg adult,
three tissue groups, and no patient to enter. This section is the written
specification for the next version, which asks the user for age, sex, height
and weight, builds the body from them, and adds a fifth tissue compartment for
the fat that fills by diffusion from neighbouring tissue. **None of it is
implemented.** No displayed value changes until it is, and the sections above
stay the description of what runs.
<!-- not-restated: 70 kg -->

### What changes and what stays

Four things change. The user enters a patient instead of accepting one adult.
Every compartment volume and blood flow is computed from that patient instead
of being read from a stored body. A fifth tissue compartment is added. The
lung's own tissue and the blood in the pulmonary circulation join the alveolar
gas as one store, which § "Lung tissue and pulmonary blood" records as missing
today.

Two of the equations of § "Equations" change, and the rest do not. The
alveolar equation gains the two extra stores of the central compartment, so the
agent it holds becomes

```math
M_A = \left(V_A + \lambda_{b:g} V_{pb} + \lambda_{lt:g} V_{lt}\right) F_A
```

for a pulmonary blood volume $`V_{pb}`$ and a lung tissue volume $`V_{lt}`$, and
the conservation check counts both. The tissue-group equation
gains the intertissue terms given below. Everything else holds: each tissue
group is still a well-mixed, perfusion-limited compartment, agent is still
conserved to the same tolerance, and cardiac output and alveolar ventilation are
still controls the user can move. What changes besides is where their starting
values come from.

### The five compartments

| Compartment | What it holds |
| --- | --- |
| Central | Alveolar gas, the lung's own tissue, and the blood in the pulmonary circulation |
| Vessel-rich group | Brain, heart, kidneys, liver, gut, spleen and pancreas |
| Muscle group | Skeletal muscle and skin |
| Intertissue group | The fat lying against well-perfused tissue, which fills mostly by diffusion from it |
| Fat group | The rest of the body's fat, which fills through its own blood supply |

Bone, bone marrow, gonads and thymus take blood but are not represented. Their
share of cardiac output returns to the mixed-venous pool unchanged, carrying
the agent it arrived with. Eger and Saidman treat the vessel-poor group the
same way: it "does not contribute to uptake because of its minimal or absent
perfusion" (p. 1023). Davis and Mapleson give the same device a name and a
size, a peripheral shunt of 979 mL/min, 15.1% of cardiac output in their
standard man (Table I, p. 401). **That 15.1% is their figure and not this
model's**, which is 7.86% at the reference patient and falls to 1.21% in the
leanest patient the range accepts; § "The body built from age, sex, height and
weight" gives what makes it up.

### The intertissue group

Human washout needs a fat-like compartment that fills far faster than bulk
fat. Both Yasuda papers found it in every volunteer they fitted and read it as
"a layer of fat that receives anesthetic from adjacent vessel-rich organs by
intertissue diffusion" (*Anesth Analg* p. 320). § "Intertissue diffusion: the
missing fourth compartment" gives what leaving it out costs.

**Its size is one sixth of the body's fat.** Eger and Saidman's Table 3
(p. 1024) gives it 2.9 L beside bulk fat's 14.5 L in a reference adult, so it
is 2.9 of 17.4 L of fat in all. They say it grows with the fat: "the larger
volume of fat presents a larger surface for anesthetic transfer by intertissue
diffusion" (p. 1029), and the morbidly obese patient with three times the fat
takes up "a roughly proportional increase in anesthetic acquired by intertissue
diffusion" (p. 1030).
<!-- not-restated: 14.5 L -->

**It holds agent at the solubility of fat.** Eger and Saidman's Table 3 gives
it the fat group's tissue:blood and tissue:gas coefficients, and calls it "a
subset of the FG".

**It is filled two ways.** It is perfused like the rest of the fat, at the
patient's own adipose blood flow per litre of tissue, and it also receives agent
by diffusion from the vessel-rich and muscle groups. Each route has its own
driving difference: the perfused part follows the arterial fraction, and each
diffusing part follows the fraction in the group that agent comes from. Writing
$`D_V`$ and $`D_M`$ for the two diffusion conductances in L/min,

```math
\frac{dM_{ITG}}{dt} = \lambda_{b:g}\left[\,Q_{ITG}(F_a - F_{ITG})
  + D_V(F_{VRG} - F_{ITG}) + D_M(F_{MG} - F_{ITG})\,\right]
```

and the two source groups lose exactly what it gains:

```math
\frac{dM_{VRG}}{dt} = \lambda_{b:g}\left[\,Q_{VRG}(F_a - F_{VRG})
  - D_V(F_{VRG} - F_{ITG})\,\right]
```

```math
\frac{dM_{MG}}{dt} = \lambda_{b:g}\left[\,Q_{MG}(F_a - F_{MG})
  - D_M(F_{MG} - F_{ITG})\,\right]
```

$`Q_{ITG}`$ is the group's share of the fat blood flow, and $`D_V`$ and $`D_M`$
divide the diffusion conductance between the two source groups in proportion to
their blood flows. **Writing the diffusing part against the arterial fraction
instead would be wrong.** Early in an elimination the vessel-rich group sits
above the intertissue group and the arterial blood sits below both, so an
arterial difference would empty the intertissue group at the moment the measured
compartment is still filling. Taking each difference from the group the agent
comes from also makes the transfer stop of itself as that group empties, and no
agent is delivered twice, so the blood flows still sum to cardiac output. This
is the mechanism both papers describe. **The split between the two source groups
is a construction and not a published figure**; see § "What no source read in
full covers".

**Its conductance is set so that it equilibrates as fast as it is measured
to.** Eger and Saidman's Table 3 gives the group 12.6 mL of delivery per 100 mL
of tissue per minute. The perfusion and the two diffusion conductances together
are whatever makes the total delivery reach that rate, and the diffusion
conductances are zero where the patient's own adipose blood flow already exceeds
it. At the reference patient below, that is 0.07 L/min of perfusion and 0.25
L/min of diffusion, and the diffusion is 5.4% of the blood flow to the
vessel-rich and muscle groups. The two extremes of the supported range stated
below bracket that share: in a short, lean young patient the adipose blood flow
already reaches 12.44 of the 12.6 mL and the diffusing part all but disappears,
and in a short, heavy old patient the diffusion reaches 46% of that blood flow.

**Setting the delivery per litre fixes the group's speed for every patient**,
because the time constant $`V\lambda_{t:b}/(0.126\,V)`$ cancels the volume.
Only the group's capacity changes with the patient. No source read in full gives
the delivery rate a dependence on body size, so the table below holds at every
patient by construction. It is not a check of the model against measurement at
more than one body size, and no such check is available.

The time constants this produces, beside the two measurements:

| Agent | Intertissue group | Eger and Saidman, Table 3 | Yasuda, measured | Bulk fat | Yasuda, measured |
| --- | ---: | ---: | ---: | ---: | ---: |
| Desflurane | 246 min | 230 min | — | 1,119 min | — |
| Sevoflurane | 415 min | 412 min | 377 ± 123 min | 1,890 min | 2,120 ± 690 min |
| Isoflurane | 427 min | 396 min | 383 ± 119 min | 1,946 min | 2,130 ± 680 min |

Both fat compartments land inside the measured spread of the two agents whose
fits were read for this specification. The table in § "Intertissue diffusion:
the missing fourth compartment" holds the desflurane fits.

### The body built from age, sex, height and weight

The chain runs in one direction: the four inputs give body composition, body
composition gives organ masses and blood flows, and those give the
compartments.

**Body surface area** comes from Ashby-Thompson et al. (2020), Table 1, with
weight in kg and height in cm:

```math
\mathrm{BSA} = 0.01624\,W^{0.4725}H^{0.5231}\ \text{for a man},\qquad
0.01522\,W^{0.4921}H^{0.5231}\ \text{for a woman}
```

They measured 268 adults aged 18 to 83 with a three-dimensional scanner, over
body mass indices from 17.8 to 77.8, and their equations "improve BSA
estimations for individuals with BMI ≥ 40 kg/m^2". The ventilation equations
below carry DuBois and DuBois's older surface area inside them instead,
because that is the one their author fitted. Each equation keeps the surface
area its own author used.

**Body composition** comes from Berton et al. (2022), Table 1. Fat-free mass
index, in kg/m², is $`30.86 - 3.09\,S - 0.13\,H + 0.14\,W`$ with $`S = 1`$ for
a woman and 0 for a man, height in cm and weight in kg. Fat mass index is body
mass index minus that. **Table 1 prints that subtraction the other way round**,
as fat-free mass index minus body mass index, which makes fat mass negative;
the paper's own text says the fat mass index "was calculated as the difference
between BMI and FFMI", and the two indices add to the body mass index by
definition, so the printed order is a slip. Fat mass is the fat mass index
times the square of the height in metres, and lean body weight is the rest.

**Organ masses** come from the same table: brain, heart, kidneys, liver,
spleen, pancreas, gut, muscle, skin, bone, blood, lungs, gonads and thymus,
each from age, sex, height, weight, lean body weight, body surface area or fat
mass. `docs/PARAMETERS.md` § "The body built from four patient characteristics"
lists each equation with its page and its tier.

**Compartment volumes** follow by dividing each mass by its density. Davis and
Mapleson's Table I (p. 401) gives mass and volume side by side for every
compartment of their standard man, and the densities are those ratios: 1.05
kg/L for lean soft tissue, 0.926 kg/L for fat and 1.060 kg/L for blood. Yasuda assumed 0.92
for fat (*Anesth Analg* p. 319).

**The central compartment** takes the lung's own tissue and the pulmonary blood
from Davis and Mapleson's Table I, 464 mL of lung parenchyma and 506 mL of
blood in the pulmonary circulation, both net of residual blood, scaled with
height by Berton's lung-mass equation. The alveolar gas is Lerou and Booij's
alveolar space, the functional residual capacity plus half a tidal volume
(equation 27, p. 24). **These three volumes are not added together.** Each is
multiplied by its own partition coefficient to give a capacity in gas-equivalent
litres, as the alveolar equation above states, and the pulmonary blood's
coefficient is the agent's blood:gas value. **No agent data file holds a lung
tissue:gas coefficient and no source read in full gives one for all three
agents**, so building this compartment needs that value first; § "What no source
read in full covers" states the gap.

**Cardiac output** combines two sources, because neither covers both of what
the simulator needs. Berton's equation gives it from heart rate, end-diastolic
volume and ejection fraction, which depend on the patient's size but not on
age. Schlender et al.'s Table 3 gives the cardiac index by age and sex, falling
for a man from 3.23 L/min/m² at 30 years to 2.36 at 80. The specified cardiac
output is Berton's value times Schlender's cardiac index at the patient's age
divided by Schlender's value at 40 years, so Berton's behaviour with size is
kept and Schlender's with age is added. **Neither source makes this
combination.** Berton's equation needs a heart rate, which the specification
sets at 80 beats per minute, the mean of the distribution her Table 1 gives.
Schlender's table is printed by decade, and the index is interpolated linearly
between the two decades either side of the patient's age, as Schlender's own
authors did between their bins. Below 30 years the age factor holds at its
30-year value, because Schlender's table starts there.

Across the supported range this gives cardiac outputs from 3.415 to 9.807 L/min,
the top at a man of 18 years, 2.00 m and 240 kg. The simulator refuses a cardiac
output above 10 L/min, so the range as scoped fits with 0.193 L/min to spare,
and widening the range would have to be checked against that limit. Alveolar
ventilation peaks at 7.094 L/min over the same range, against a limit of 12.
<!-- provenance: core/supported_ranges.py MAXIMUM_CARDIAC_OUTPUT_L_MIN = 10 -->

**Blood flows** are Berton's Table 1 percentages of cardiac output. Most of
those percentages are themselves functions of the patient, through body mass
index, fat mass or body surface area, so the shares and the remainder below
move with the patient and are not fixed numbers. The vessel-rich group takes
the brain, heart, kidney and liver percentages. **The gut, spleen and pancreas
are left out of that sum**, because their blood reaches the liver through the
portal vein and is already inside the liver's figure. Berton's table states this
nowhere, so it is the specification's reading of it, and the arithmetic supports
the reading: at the reference patient her listed percentages sum to 119.75 of
cardiac output, which no patient can supply, and leaving out those three brings
the sum to 98.69. The muscle group takes muscle and skin, and the fat
compartments take adipose.

What is left is the unassigned flow of § "The five compartments". At the
reference patient it is 7.86% of cardiac output: 6.55% to the bone, thymus and
gonads that Berton's table lists and no compartment represents, and 1.31% that
her percentages leave unnamed. Across the supported range it falls as low as
1.21% and is never negative, so the flow budget closes at every patient the
specification accepts.

**Alveolar ventilation** comes from Lerou and Booij's equations 22 to 26
(p. 24). Oxygen uptake is DuBois and DuBois's surface area times a basal
metabolic rate per square metre that falls with age, divided by the energy
equivalent of oxygen, and reduced by a fifth for "the depressant effects of
general anaesthesia and artificial ventilation". Alveolar ventilation follows
from carbon dioxide output at a set alveolar carbon dioxide tension, and
inspired ventilation from it by treating half of each breath as dead space.
Functional residual capacity is their equation 28, from height, age and sex,
multiplied by 0.65, a factor that "reflects the impact of the supine position
and the anaesthetized state".
<!-- not-restated: 0.65 -->

**Their ventilation is at body temperature and saturated with water vapour, and
the model's gas volumes are at 20 °C and dry** (§ "Units and symbols"). Lerou
and Booij's own conversion factor of 0.89273 puts their 3.601 L/min at 3.215
L/min in the model's condition, 10.7% lower. Today's 4.0 L/min sits in the same
slot with no condition recorded for it, so which condition that slot takes is
not settled by this specification and has to be settled before the value is
used; § "What no source read in full covers" states it.
<!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- not-restated: 20 °C -->

### The reference patient this produces

The specified reference patient is a man of 40 years, 1.80 m and 70 kg. That is
Lerou and Booij's own model patient (Table 2, p. 21), and it keeps the weight
and age of the reference adult above.
<!-- not-restated: 70 kg -->

| Parameter | Specified | Today's reference adult | Unit |
| --- | ---: | ---: | --- |
| Vessel-rich volume | 5.279 | 6.0 | L |
| Muscle volume | 29.805 | 33.0 | L |
| Fat volume, both compartments | 15.203 | 14.5 | L |
| Intertissue volume | 2.534 | — | L |
| Alveolar gas volume | 2.623 | 2.5 | L |
| Lung tissue | 0.464 | — | L |
| Pulmonary blood | 0.506 | — | L |
| Venous pool volume | 1.190 | 1.222 | L |
| Vessel-rich flow fraction | 0.6389 | 0.76 | dimensionless |
| Muscle flow fraction | 0.2060 | 0.18 | dimensionless |
| Fat flow fraction | 0.0766 | 0.06 | dimensionless |
| Unassigned flow fraction | 0.0786 | — | dimensionless |
| Cardiac output | 5.494 | 5.0 | L/min |
| Alveolar ventilation | 3.601 | 4.0 | L/min |
<!-- not-restated: 0.76, 0.18, 0.06 -->

Fat is 20.1% of this patient's body weight, which lands at the lower edge of
the 20% to 25% that Eger and Saidman give for a healthy adult (p. 1023). His
cardiac output of 5.494 L/min is close to the 5.51 L/min that Cattermole et al.
measured as the median in 686 subjects of 50 to 75 kg, which § "The reference
adult" cites as a measurement not adopted. The organ masses account for 67.89
of his 70 kg; the remaining 2.11 kg is tissue that none of Berton's equations
names.
<!-- not-restated: 70 kg -->

### What this does to the agreement with measured patients

§ "Wash-in at 30 minutes: agrees" is the model's only agreement with published
human measurements, and it is sensitive to both of the flows this section
changes. The comparison below was run on today's three-group model at the
specified reference patient's volumes, ventilation and flows, because the
intertissue group is not built yet. **The unassigned flow was taken out of
cardiac output rather than shared among the three groups**: the perfused cardiac
output was cut to 5.062 L/min, the assigned 92.15% of 5.494, so that each
group's blood flow in L/min is the one this section specifies. Sharing the
remainder among the three instead would have raised every tissue flow by 8.5%
and shortened every time constant by the same amount. On that basis the model
stays inside one standard deviation of all four cohorts and moves closer to
three of them:

| Cohort | Published | Today | Specified patient |
| --- | --- | ---: | ---: |
| Sevoflurane, *Anesth Analg* 1991 | 0.850 ± 0.018 | +0.16 SD | −0.70 SD |
| Isoflurane, *Anesth Analg* 1991 | 0.733 ± 0.027 | +0.31 SD | −0.56 SD |
| Desflurane, *Anesthesiology* 1991 | 0.900 ± 0.010 | +0.79 SD | −0.24 SD |
| Isoflurane, *Anesthesiology* 1991 | 0.730 ± 0.030 | +0.38 SD | −0.40 SD |
<!-- not-restated: 0.31 -->

Desflurane, whose early wash-in has always run ahead of its cohort, moves the
furthest. **This is not the finished comparison.** The intertissue group takes
up agent, which would lower every ratio further, and the unassigned flow
returns arterial blood to the venous pool, which would raise them. The built
model has to be compared again.

### The patient range, and what the model refuses

`ROADMAP.md` § "v0.8.0 — the patient, on the five-compartment model" sets the
range the specification is supported over: ages 18 to 80, heights 1.45 to 2.00 m,
weights 35 to 300 kg and body mass indices 18.5 to 60. Every figure in this
section was checked over a grid covering it.

**The body cannot always be built inside that range.** Berton's organ-mass
equations are fitted separately, so nothing holds their sum below the entered
weight, and at the tall, light corner the sum exceeds it: for a woman of 2.00 m
at a body mass index of 18.5, 74.0 kg entered, the organ masses come to 76.61
kg, 2.61 kg more than the patient. At the reference patient they come to 67.89
of 70 kg instead, leaving 2.11 kg unnamed. **A patient whose organ masses exceed
the entered weight is refused rather than built**, because a body heavier than
the patient would give compartment volumes and time constants that look ordinary
and are not the patient's. The refusal names the entered weight and the modelled
mass.
<!-- not-restated: 70 kg -->

### What no source read in full covers

- **Which gas condition the alveolar-ventilation input takes.** Lerou and
  Booij's figure is at body temperature and saturated; the model's gas volumes
  are at 20 °C and dry; and today's stored 4.0 L/min records no condition. The
  two differ by 10.7%, which is larger than the wash-in shifts in the table
  above, so this has to be settled before the specified value is stored.
  <!-- provenance: data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
  <!-- not-restated: 20 °C -->
- **A lung tissue:gas or tissue:blood coefficient.** The central compartment
  needs one for each agent to turn its 464 mL of lung tissue into a capacity.
  Lerou and Booij's Table 5 gives a lung tissue:blood value for desflurane and
  isoflurane but not for sevoflurane, and no agent data file holds one.
- **Berton's kidney-weight equation cannot be used for a woman as printed.**
  It is $`-0.11 - 0.48\,S + 0.003\,\mathrm{Age} + 0.18\,\mathrm{BSA}`$. For a
  woman at 40 years that is negative for any body surface area below 2.611 m²,
  which covers most of the supported range, and the largest mass it reaches
  anywhere in that range is 0.2996 kg, at an 80-year-old woman of 2.00 m and
  240 kg. Across a grid over the whole range it was zero or less for 60% of the
  women in it. The paper's own "Kidney Weight" section reports kidney weight rising
  with body mass index in both sexes, so the printed equation disagrees with the
  text beside it. No correction or erratum could be found. Until one is read,
  the kidney mass is taken without the sex term, so a woman's kidneys are
  modelled at a man's mass for her surface area. The kidneys are about 6% of the
  vessel-rich group's volume.
- **How the intertissue diffusion divides between the vessel-rich and muscle
  groups.** Both papers name the vessel-rich organs as the source, and Eger and
  Saidman separately say the muscle group loses agent to it (p. 1025). Neither
  gives a split. The specification divides it in proportion to the two groups'
  blood flows, which is a construction.
- **How large the diffusion may become.** In the heaviest, shortest patient the
  range allows, the diffusion conductance reaches 46% of the blood flow to the
  vessel-rich and muscle groups, so nearly half of what their blood delivers
  would pass on into fat. Eger and Saidman's statement that uptake by
  this route rises roughly in proportion to the fat supports the direction and
  puts no bound on it.
- **Body surface area above a body mass index of 40.** Ashby-Thompson's male
  subjects spanned only 166.6 to 177.5 cm of height, so the height exponent
  rests on a narrow range in men.
- **Whose bodies these are.** Berton's source studies were "predominantly
  White" adults aged 20 to 50, and Schlender's were European adults of 30 years
  and over. The simulator accepts ages from 18 to 80.
- **Whether a patient this far from the reference adult behaves as measured.**
  The age and obesity studies that would test it could not be read; § "Required
  scope" of `ROADMAP.md` names them.

## Known limitations

Each limitation in this section can change what a displayed value means.

### What the model does not represent

- a separate arterial blood-mixing compartment;
- the time blood takes to travel from the tissues to the lungs, which a
  well-mixed venous pool stands in for (§ "Venous blood");
- lung tissue and pulmonary blood (§ "Lung tissue and pulmonary blood");
- a vessel-poor tissue group (§ "What the model represents");
- halothane, enflurane, ether or xenon;
- nitrous oxide, simultaneous gases, and concentration or second-gas effects
  (§ "Nitrous oxide and the fixed alveolar volume");
- absorption of agent by the circuit's plastics and rubber (§ "Absorption by the circuit");
- vaporizer interlocks, switching between volatile agents, direct anesthetic
  injection, and automated end-tidal control;
- closed-circuit operation, or any machine mode that shuts the surplus gas
  valve (§ "Low flow and the closed circuit");
- dead space and airway sampling delay (§ "Dead space");
- multiple alveolar units, shunt and ventilation-perfusion mismatch;
- diffusion-limited exchange, in the lung or in a tissue group;
- intertissue diffusion, which is agent passing directly from a lean tissue
  into fat lying against it (§ "Intertissue diffusion: the missing fourth compartment");
- uncertainty in the tissue:gas partition coefficients (§ "The tissue:gas coefficients are carried as exact");
- metabolism, compound A and other degradation products;
- renal or hepatic dysfunction, cardiopulmonary bypass, ECMO and hypothermia;
- alveolar humidification (§ "Dry alveoli");
- the difference between ambient and body conditions (§ "Units and symbols");
- altitude, or any ambient pressure other than 760 mmHg (§ "Altitude");
- age-dependent MAC, and individual variation in awakening concentration;
- anesthetic potency, BIS or hypnosis, nociceptive response and hemodynamic
  response;
- IV anesthetics and effect-site models;
- clinical alarms, dosing recommendations and patient-specific predictions.

### Nitrous oxide and the fixed alveolar volume

The model keeps the volume of gas in the lungs fixed, and its lungs breathe out
the same volume that they breathe in. Early in an induction, the model's
alveolar concentration therefore reads lower than a patient's. The shortfall,
as a share of the patient's value, is as follows:

- Less than 3% for sevoflurane at 2%
- Less than 5% for desflurane at 6.6%, its MAC at age 40
- Less than 10% at the highest vaporizer settings
<!-- provenance: data/agents/desflurane.json mac_at_age_40_percent = 6.6 -->
<!-- derived: 10 percent from data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- not-restated: 5 % -->

For example, where a patient's alveolar sevoflurane is 2.00%, the model's is
above 1.94%. A gap of less than 3% is small enough to ignore. The gap is smaller
on a ventilator that delivers a set volume, and it shrinks as uptake slows, once
the venous blood returns agent to the lungs.

The fixed volume is also why the model leaves out nitrous oxide, simultaneous
gases, and the concentration and second-gas effects.

**Why the model reads low.** The blood takes gas out of the lungs in two ways.
It takes up agent, and it takes up more oxygen than it gives back as carbon
dioxide. A patient's lungs make up the lost volume in one of three ways:

- They draw in more inspired gas. A ventilator that delivers a set inspired
  volume prevents this.
- They breathe out less.
- They shrink a little.

The model's lungs do none of these, so a patient's lungs hold more agent than
the model's. Drawing in more gas adds the most agent: the lost volume times the
inspired concentration. Breathing out less, or shrinking, adds the lost volume
times the alveolar concentration, which is lower than the inspired concentration
while the blood takes up agent. A patient's alveolar concentration therefore
runs higher than the model's by up to about the share of alveolar ventilation
that the blood removes.

Gas Man models drawing in more gas. With that extra inspired gas switched off,
Gas Man behaves as this model does. It draws "a curve shape representative of
the response to trace or low anesthetic tension administration, no matter how
high the actual concentration" (Philip, Workbook, p. 92).

**How large the gap is.** The table gives the share of alveolar ventilation
that uptake removes for the reference adult early in an induction, when
$`F_v \approx 0`$.

| Gas | $`\lambda_{b:g}`$ | $`F_A - F_v`$ | $`\dot M_{\mathrm{pulmonary}}`$ | Of $`\dot V_A`$ |
| --- | --- | --- | --- | --- |
| Sevoflurane at 2% | 0.65 | 0.02 | 0.065 L/min | 1.6% |
| Desflurane at 6.6% | 0.42 | 0.066 | 0.139 L/min | 3.5% |
| Sevoflurane at 8%, its vaporizer maximum | 0.65 | 0.08 | 0.260 L/min | 6.5% |
| Isoflurane at 5%, its vaporizer maximum | 1.3 | 0.05 | 0.325 L/min | 8.1% |
| Desflurane at 18%, its vaporizer maximum | 0.42 | 0.18 | 0.378 L/min | 9.5% |
| Nitrous oxide at 70% | 0.47 | 0.50 | 1.18 L/min | 29% |
<!-- provenance: data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65 -->
<!-- provenance: data/agents/desflurane.json blood_gas_partition_coefficient = 0.42 -->
<!-- provenance: data/agents/isoflurane.json blood_gas_partition_coefficient = 1.3 -->
<!-- provenance: data/agents/desflurane.json mac_at_age_40_percent = 6.6 -->
<!-- derived: 3.5 percent from data/agents/desflurane.json blood_gas_partition_coefficient = 0.42 -->
<!-- derived: 1.6 percent from data/patients/reference_adult.json default_cardiac_output_l_min = 5, default_alveolar_ventilation_l_min = 4 -->
<!-- derived: 1.6 percent from data/agents/sevoflurane.json blood_gas_partition_coefficient = 0.65 -->
<!-- derived: 6.5 percent from data/agents/sevoflurane.json max_delivered_concentration_percent = 8 -->
<!-- derived: 8.1 percent from data/agents/isoflurane.json max_delivered_concentration_percent = 5 -->
<!-- derived: 9.5 percent from data/agents/desflurane.json max_delivered_concentration_percent = 18 -->
<!-- not-restated: 0.05 -->
<!-- not-restated: 0.18 -->

The rows at the vaporizer maxima assume that the alveolar concentration has
reached the dial while the venous blood holds no agent. The alveolar
concentration lags the dial, so these shares are upper bounds.

Gas exchange removes another 1.1% to 1.4% of alveolar ventilation. The
anesthetized 70 kg man aged 40 in Lerou and Booij's simulation model takes up
201 ml/min STPD of oxygen and gives off 165 ml/min STPD of carbon dioxide, a
respiratory exchange ratio of 0.82. The difference, 36 ml/min STPD, is 44 ml/min
BTPS, which is 1.1% of the reference adult's alveolar ventilation (Lerou and
Booij 2001, Tables 2 and 4). Two other figures for a 70 kg adult's oxygen uptake
are higher. Brody's relation, which § "Low flow and the closed circuit" uses,
gives about 240 ml/min. The Gas Man Workbook gives 250 ml/min for the patient
whose ventilation and cardiac output the reference adult uses (Philip, Workbook,
p. 127). At the same exchange ratio, these give 1.3% and 1.4%. Together with
uptake, gas exchange gives the figures at the top of this section. For
sevoflurane at 2%, for example, the two remove up to 3.0% of alveolar
ventilation. The patient's value is then up to 3.0% above the model's, so the
model's is up to 2.9% below the patient's.
<!-- derived: 1.1 percent from data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- derived: 1.3 percent from data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- derived: 1.4 percent from data/patients/reference_adult.json default_alveolar_ventilation_l_min = 4 -->
<!-- not-restated: 70 kg -->

**Nitrous oxide.** Uptake of nitrous oxide at 70% removes 29% of alveolar
ventilation. That removal causes the concentration effect: the gas left behind
is concentrated, and the lungs make up the volume in the ways above. Adding
nitrous oxide without lifting the fixed volume would give an $`F_A`$ curve that
looks plausible and is wrong by tens of percent through induction.

### Low flow and the closed circuit

**The model's exhaust vents whenever fresh gas flows, at exactly the fresh-gas
rate.** Both gas compartments have fixed volumes and the modeled patient takes
up no net volume, so every liter admitted has to leave.

**A real circle spills less than it is given**, by the volume the patient
removes: the oxygen consumed, the vapor taken up, and any nitrous oxide. The
gap is an absolute rate, so it is small where the flow is large and is the
whole of the model's spill where the flow is small. For the reference adult it
is on the order of 0.3 L/min early in a case. About 240 ml/min of that is
oxygen, from the $`10M^{3/4}`$ relation on page 17 of Lowe and Ernst (1981),
which is
Brody's interspecies metabolic relation and not a measurement in an
anesthetized adult. The rest is the 65 ml/min of sevoflurane vapor that the
model computes early in induction. At the opening fresh gas flow of 4.0 L/min,
the gap is 6 to 8% of the flow. At 0.5 L/min, which the simulator also allows,
it is half or more.
<!-- provenance: data/machines/reference_circle_system.json default_fresh_gas_flow_l_min = 4 -->
<!-- derived: 6 to 8 percent from data/machines/reference_circle_system.json default_fresh_gas_flow_l_min = 4.0 -->

**Closed-circuit technique is not modeled, nor is a machine mode that shuts
the surplus gas valve.** Meyer et al. describe one: "In the automatic
controlled mode of the Zeus anesthesia machine, the surplus gas valve can be
closed to prevent any loss of gas volume" (Meyer et al. 2008). With
the valve shut, two things change that the model cannot follow. The agent that
the model counts as exhausted is instead carried into the alveoli and kept.
And the fresh gas flow stops being a setting and becomes the patient's total
uptake, which the model cannot compute because it does not track oxygen.

### Absorption by the circuit

The modeled circuit's walls hold no agent. Targ, Yasuda and Eger (1989)
measured what a real circuit holds. Their
Table 1 gives plastic/gas and rubber/gas partition coefficients after 6 to 9
weeks' equilibration:

| Component | Desflurane | Sevoflurane | Isoflurane | Halothane |
| --- | ---: | ---: | ---: | ---: |
| Y-piece (polypropylene) | 6.67 | 7.68 | 10.6 | 19.1 |
| Circuit tube (polyethylene) | 16.2 | 31.2 | 57.9 | 128 |
| Reservoir bag (latex) | 19.3 | 29.1 | 48.9 | 190 |
| Bellows (black rubber) | 10.4 | 22.6 | 42.9 | 199 |
| Endotracheal tube (PVC) | 34.7 | 68.5 | 114 | 233 |
| Mask pad (PVC) | 51.7 | 104 | 170 | 323 |

The ranking held at every equilibration time from 7.5 min to 9 weeks, so the
inert circuit is most nearly true for desflurane. In a real circuit at 0.5 to
5 L/min, desflurane's wash-in and washout "closely approximated the maximal
possible theoretical rates", while the more soluble agents lagged. The authors
conclude that for desflurane this absorption "should not hinder induction of
or recovery from anesthesia". The coefficients overstate the effect during a
case, because equilibration is nowhere near complete in the hours an
anesthetic lasts. What the model cannot show is the early lag that a real
circuit adds for sevoflurane and isoflurane.
<!-- not-restated: 5 L/min -->

### Lung tissue and pulmonary blood

Together these are an omitted store about a fifth the size of the fast pool,
which is the alveolar gas, the venous blood and the vessel-rich group. The
sizes used here are round figures, not measurements from a source: 1 kg of
lung tissue with a tissue:blood ratio of 1.2, and 1.8 L of pulmonary and
arterial blood. On them the store is 20.1% of desflurane's fast pool, 19.7% of
sevoflurane's and 23.4% of isoflurane's. The store stays at the alveolar
partial pressure, so it takes up agent only while $`F_A`$ is rising. At the
default settings, adding it to the alveolar gas as extra capacity lowers
$`F_A/F_I`$ by 0.08 to 0.10 at one minute of wash-in, but by only 0.001 to 0.005
at 30 minutes. Other settings change these sizes. A low fresh gas flow keeps
$`F_A`$ rising for longer, so the late effect is larger: with 0.5 L/min of fresh
gas and the other settings at their defaults, the drop at 30 minutes is 0.005 to
0.010. It acts mainly early in an elimination. § "The patient model that is specified but not yet built"
specifies a central compartment that holds both, with measured sizes.

### Dead space

The model ventilates the alveolar compartment continuously, with no separate
breaths and no anatomic or apparatus dead space. A series dead space is
exactly equivalent to a reduction in alveolar ventilation: a dead space
$`V_D`$ at respiratory rate $`f`$ acts as an alveolar ventilation of
$`\dot V_A - V_D f`$. The alveolar ventilation control is therefore already
the dead-space control, provided the value entered is a true alveolar
ventilation. **A minute ventilation entered there overstates gas exchange by
the whole of the dead space.** What the model cannot represent is unequal
ventilation-perfusion ratios across alveolar units, which no single
ventilation figure reproduces.

### Cardiac output and flow distribution are fixed

Cardiac output is a control, and nothing else changes it. The three perfusion
fractions are constant for a whole run. A volatile anesthetic is itself a
cardiovascular depressant, so the model holds fixed the quantities its own
subject acts on. A flow that fell under anesthesia would lengthen every
tissue's time constant, $`\tau_i = V_i\lambda_{i:b}/Q_i`$. The user can
move cardiac output and watch: a higher output carries more agent away from
the lung, stores more of it and slows the rise of $`F_A`$. The automatic
coupling from the agent to the flow is absent, and the user has to supply
it. § "The patient model that is specified but not yet built" specifies where the starting
cardiac output and the three fractions come from once a patient is entered.
They would still hold still for a whole run.

### The fat group's blood flow

The stored fat flow fraction implies 2.07 mL of blood per 100 mL of fat per
minute: 0.06 of the 5.0 L/min default cardiac output, flowing into 14.5 L. Two
human sources disagree about which way that errs.
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.perfusion_fraction = 0.06 -->
<!-- provenance: data/patients/reference_adult.json default_cardiac_output_l_min = 5 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.volume_l = 14.5 -->
<!-- derived: 2.07 from data/patients/reference_adult.json tissue_groups.fat.perfusion_fraction = 0.06, default_cardiac_output_l_min = 5.0, tissue_groups.fat.volume_l = 14.5 -->

- Heinonen et al. (2012) measured resting subcutaneous adipose perfusion in
  the thigh of six healthy young women by PET. Their figure is close to half
  of what the stored fraction implies.
- The two Yasuda 1991 papers fitted five compartments to each volunteer's
  washout and read the slowest as fat. They estimate its flow as 2.4 ± 0.6 and
  2.2 ± 0.5 mL per 100 mL per minute for sevoflurane and isoflurane (*Anesth
  Analg* Table 5, p. 322), and 2.1 ± 0.4 and 2.2 ± 0.2 for desflurane and
  isoflurane (*Anesthesiology* Table 5, p. 496), at the fat:blood coefficients
  of Yasuda, Targ and Eger (1989). At this model's stored fat solubilities,
  their fitted time constants give 2.5, 2.5, 2.3 and 2.6.
<!-- not-restated: 2.4, 2.1 -->

Read as evidence about the fat group's flow, the PET measurement puts the
stored figure at about twice the truth, and the washout fits put it at or a
little below the truth. Neither settles it. The PET figure is one depot in one
small cohort, awake and at rest, set against a whole-body compartment whose
depots differ (Frayn and Karpe 2014). The fitted compartment is fat only by
the authors' assignment. Its volume is between a quarter and two fifths of
the fat this model stores, and the analysis "only accounts for about 25 L of the body
volume" (*Anesth Analg* p. 323). The PET measurement is not adopted.

The fat group's time constant is long compared with any simulated case
whichever is right, so no displayed curve reaches a wrong endpoint. What moves
with the flow is how much agent fat has taken up by the end of a case, which
sets the slow tail of washout, and it moves by up to about a factor of two. **A
user who reads the fat trace as a physiologic prediction should treat its
fat loading as uncertain by about that much, in an unsettled direction.**
§ "The patient model that is specified but not yet built" takes the fat blood flow from a
review of measured adipose perfusion instead, which for the specified reference
patient gives 2.77 mL per 100 mL per minute.

### Intertissue diffusion: the missing fourth compartment

Fat fills here only through its own blood supply. Human washout finds a
second, faster fat-like store. Gas Man omits it too: "Inter-tissue diffusion
may occur between fat and muscle; this effect has been ignored in the Gas Man
model" (Workbook, Appendix B, p. 170). Carpenter et al. needed a fifth
compartment to fit human washout in 27 of 36 data sets, with a time constant
that "lies between the time constants predicted for muscle and fat"
(Carpenter et al. 1986). Both Yasuda papers found five compartments
in every washout they fitted, and interpreted the fourth as "a layer of fat
that receives anesthetic from adjacent vessel-rich organs by intertissue
diffusion" (*Anesth Analg* p. 320, *Anesthesiology* p. 493). Their time
constants and estimated volumes (Tables 4 and 5 of each paper, mean ± SD),
beside this model's fat group at the default cardiac output:

| Cohort | Fourth compartment: time constant (min) | Fourth compartment: volume (L) | Fat group: time constant (min) | Fat group: volume (L) | This model's fat group: time constant (min) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sevoflurane, *Anesth Analg* 1991 | 377 ± 123 | 2.5 ± 0.6 | 2,120 ± 690 | 4.1 ± 3.0 | 2,528 |
| Isoflurane, *Anesth Analg* 1991 | 383 ± 119 | 3.0 ± 0.7 | 2,130 ± 680 | 5.1 ± 4.1 | 2,603 |
| Isoflurane, *Anesthesiology* 1991 | 435 ± 131 | 5 ± 2 | 2,090 ± 230 | 6 ± 3 | 2,603 |
| Desflurane, *Anesthesiology* 1991 | 273 ± 88 | 6 ± 3 | 1,340 ± 230 | 5 ± 3 | 1,496 |

The model's fat trace is the fitted fat group. Its time constant is within one
standard deviation of the fitted one in three cohorts and 2.2 standard
deviations above it in the fourth. It is 5.5 to 6.8 times the fourth
compartment's. The muscle group equilibrates in 85 to 135 minutes, so nothing
in the model has a time constant on the fourth compartment's scale. Leaving it
out biases four things:

- **Fat holds too little agent.** Suppose the fourth compartment is fat at the
  model's stored fat solubility, and that it and the fat group fill from a
  steady arterial partial pressure. Then over any case from half an hour to
  four hours it takes up 0.9 to 2.2 times as much agent as the model's whole fat
  group, or 2.6 to 5.6 times as much as the studies' fitted fat group. The
  missing store is about as large as the modeled fat group's uptake, or
  larger.
- **The fat trace shows only the slowly filling fat.** On the same
  assumptions, fat lying against well-perfused tissue runs at four to six and a half times the trace's
  partial pressure throughout such a case. After an hour it is at 13 to 20% of
  arterial, against the trace's 2.3 to 3.9%.
- **The late washout loses its largest measured term.** After a 30-minute
  administration, the fourth compartment's term becomes the largest in the
  measured washout at 1.8 to 3.1 hours. It stays the largest until 20.7
  hours for desflurane, and until 27.5 to 29.4 hours for the other three
  cohorts, past the end of the 24 hours that a run is supported for. § "The first 24 hours of elimination"
  gives how far the shipped tail departs from the measured
  curves, and when.
- **The muscle trace probably runs ahead of the tissue it represents.** Eger
  and Saidman's Table 3 (p. 1024) gives intertissue diffusion a group of its
  own, "a subset of the FG", of 2.9 L against the fat group's 14.5 L, with
  time constants of 230, 412 and 396 minutes for desflurane, sevoflurane and
  isoflurane against bulk fat's 1,226, 2,198 and 2,114. They write that 50
  minutes into desflurane, "[w]ere it not for losses by intertissue diffusion,
  the desflurane partial pressure in the MG [muscle group] would reach 74% of
  the partial pressure delivered to it from the lungs" (p. 1025). Yasuda et
  al. suggest that the route may also enlarge the apparent delivery to muscle
  (*Anesth Analg* p. 323), which acts the other way, and nothing says which
  effect wins.
<!-- provenance: core/supported_ranges.py MAXIMUM_ELAPSED_SIMULATION_TIME_S = 86400 -->
<!-- provenance: data/patients/reference_adult.json tissue_groups.fat.volume_l = 14.5 -->

The brain is spared. The review draws it apart from the rest of the
vessel-rich group "for reasons related to intertissue diffusion" (p. 1022),
and the model's vessel-rich group uses brain coefficients.

Eger and Saidman put the effect on late recovery: agent stored this way
"returns to the circulation to delay recovery in normal-weight and obese
patients, particularly with more soluble anesthetics. However, the increased
anesthetic in fat occurs at a lower partial pressure and thus might not
influence emergence materially" (p. 1032). What the model misses is the tail
and not the early fall.

The fat-flow uncertainty of § "The fat group's blood flow" may act against this omission or may not.
Nothing measures whether the two cancel, and neither may be read as correcting
the other.

§ "The patient model that is specified but not yet built" specifies the compartment that would
close this gap, and the time constants it would carry.

### The tissue:gas coefficients are carried as exact

The stored values differ from Yasuda, Targ and Eger's means in seven of nine
cells, by up to 9% (isoflurane fat, 70.0 against 64.2). Hendrickx and De Wolf
state the general case: "Tissue solubilities vary up to 150% between authors
(Yasuda et al. 1989), and the tissue homogenates used to determine these
coefficients may not represent in vivo conditions" (p. 165). Yasuda, Targ and
Eger compare their values with two other laboratories on p. 373.
Fiserova-Bergerova et al.'s values for sevoflurane, isoflurane and halothane
were similar for brain and for fat (except halothane's fat coefficient, 65%
greater), 115% to 150% greater for kidney, and 10% to 30% less for muscle.
Lowe's isoflurane values were 50% to 75% greater. The authors could not
explain the differences. They make no such comparison for desflurane.
<!-- provenance: data/agents/isoflurane.json tissue_gas_partition_coefficients.fat = 70 -->

The 150% is the kidney, which the model does not use on its own. **Muscle is
where the coefficient is least certain.** The other laboratories disagree with
it in both directions, and Yasuda's own muscle measurements spread the most:
the standard deviation is 43% of the mean for sevoflurane (2.38 ± 1.03), 45%
for isoflurane (4.40 ± 1.97) and 37% for desflurane (0.94 ± 0.35), against 17%
to 19% for fat. Eger and Saidman's best figure for sevoflurane muscle is 1.7,
with a range of 1.1 to 2.4 across the studies they cite (p. 1022), where the
model stores 2.4. At 1.7 the sevoflurane muscle time constant would be 29%
shorter. That is how much the choice of source can move the intermediate part
of every wash-in and washout curve. Within Yasuda's one laboratory, one SD of
the muscle coefficient moves a displayed reading by up to 0.90 percentage
points in the first hour at 1 MAC (§ "Precision").
<!-- not-restated: 1.1 -->
<!-- provenance: data/agents/sevoflurane.json tissue_gas_partition_coefficients.muscle = 2.4 -->
<!-- derived: 29% from data/agents/sevoflurane.json tissue_gas_partition_coefficients.muscle = 2.4 -->

### One 70 kg adult
<!-- provenance: data/patients/reference_adult.json weight_kg = 70 -->

No equation reads the patient's weight, age, sex or body composition, and
nothing scales a volume, a flow or a coefficient from one. A run is the
reference adult's run, whatever value the reference weight shows. The model is
not a pediatric, obese or otherwise weight-varying model. § "The patient model that is specified but not yet built"
is the written specification for the version that builds the body from the
patient, which is not yet implemented.

### Dry alveoli

Real alveolar gas is saturated with water vapor at 47 mmHg, which leaves
713 mmHg for everything else. A dry inspired fraction is therefore diluted by
47/760, or 6.2% of an atmosphere, on reaching the alveoli. Equivalently, the
undiluted figure is 6.6% above the humidified one (47/713). The model applies
no such dilution. This changes no displayed percent or MAC multiple.
The measurements the model is compared with are end-tidal, and MAC is defined
on the end-tidal concentration, so the comparison is like with like. But there
is no water anywhere in the model, so no question about airway humidification
has an answer in it, whether it concerns an HME or a heated humidifier.
<!-- not-restated: 6.6 % -->

### Altitude

Ambient pressure is fixed at 760 mmHg. At sea level, both classes of vaporizer
deliver the same partial pressure at a given dial position, so no displayed
number is wrong there. A user in Denver (about 635 mmHg; Banchero et al. 1976)
or Mexico City (about 585 mmHg; Hernández-Zenteno et al.
2002) who sets 6% desflurane in the simulator and 6% on the real device is
not delivering the same anesthetic, and nothing else in the simulator says so.

**Sevoflurane and isoflurane come from variable-bypass vaporizers** (Dräger
Vapor 2000, Sevotec 5, Isotec 5, Penlon Sigma Delta). The gas leaving the
vaporizing chamber is saturated at a vapor pressure that temperature sets and
ambient pressure does not. As ambient pressure falls, the output rises in
volumes percent while the delivered partial pressure is approximately
preserved. Boumphrey and Marshall give
$`\%_1 = \%_\mathrm{cal} \times P_\mathrm{cal} / P_1`$: isoflurane dialed to
2% at 101.3 kPa delivers 4.05% at 50 kPa, which is 2.026 kPa either way
(Boumphrey and Marshall 2011). That form holds only where the agent's vapor
pressure is small against ambient pressure. Isoflurane's is about 240 mmHg at
20 °C, and with it carried through, the delivered partial pressure overshoots
rather than holds steady, by about 16% at 585 mmHg.
<!-- not-restated: 20 °C -->

**Desflurane comes from a gas-vapor blender** (Tec 6, Tec 6 Plus). Desflurane
boils at 22.8 °C, so the sump is kept at about 39 °C and about 1460 mmHg, and
pure vapor is injected into the fresh gas in the ratio that the dial sets. "The
pressure in the vapor circuit is electronically regulated to equal the pressure
in the fresh gas circuit… vaporizer output is constant because the amount of
flow through each circuit is proportional" (Andrews and Johnston 1993). Output
is a constant volumes percent, so the delivered partial pressure falls with
ambient pressure. Datex-Ohmeda's specification sheet for the Tec 6 Plus states:
"Decreased atmospheric pressure, with altitude, does not significantly affect
the concentration of agent delivered (V/V), but decreases the partial pressure
of the agent in the ratio of the atmospheric pressure to the calibrated
pressure of 760 mm Hg. To compensate for the reduction of vapor pressure output
at altitude, the rotary valve must be advanced to maintain the required agent
partial pressure."

**Whether a variable-bypass dial needs correcting at altitude is less
settled.** Dosch and Tharp call the effect of altitude on vaporizer
performance "controversial": "Some sources state that variable bypass types
need not be adjusted for moderate changes in barometric pressure, but the Tec 6
must be dialed up beyond the desired dose at higher altitudes. Other sources
disagree."

**The MAC that the display divides by is a sea-level percent too.** 1 MAC is a
partial pressure quoted as a percentage of one atmosphere, so at reduced
ambient pressure the percentage needed to reach it rises while the partial
pressure does not. James and White proposed MAPP, minimum alveolar partial
pressure, on this ground (James and White 1984).

## References

Two entries carry a suffix that the text uses: Yasuda et al. 1991a and 1991b.
Four sources appear in the text only as another source cites them, and have no
entry: the ICRP (1975) blood distribution (in Davis and Mapleson 1981), Brody's
metabolic relation (in Lowe and Ernst 1981), and Fiserova-Bergerova et al.'s
and Lowe's tissue coefficients (in Yasuda, Targ and Eger 1989, p. 373).

- Andrews JJ, Johnston RV. The new Tec6 desflurane vaporizer. *Anesth Analg*
  1993;76:1338-1341.
- Banchero N, Gimenez M, Rostami A, Eby SH. Effects of simulated altitude on
  O2 transport in dogs. *Respir Physiol* 1976;27(3):305-21. PMID 973049,
  doi:10.1016/0034-5687(76)90060-8.
- Boumphrey S, Marshall N. Understanding vaporizers. *Contin Educ Anaesth Crit
  Care Pain* 2011;11:199-203.
- Candries E, De Wolf AM, Hendrickx JFA. Prospective validation of Gas Man
  simulations of sevoflurane in O2/air over a wide fresh gas flow range.
  *J Clin Monit Comput* 2022;36(6):1881-1890. PMID 35318567,
  doi:10.1007/s10877-022-00842-0.
- Carpenter RL, Eger EI 2nd. Alveolar-to-arterial-to-venous anesthetic partial
  pressure differences in humans. *Anesthesiology* 1989;70(4):630-5.
  PMID 2930000.
- Carpenter RL, Eger EI 2nd, Johnson BH, Unadkat JD, Sheiner LB.
  Pharmacokinetics of inhaled anesthetics in humans: measurements during and
  after the simultaneous administration of enflurane, halothane, isoflurane,
  methoxyflurane, and nitrous oxide. *Anesth Analg* 1986;65(6):575-82.
  PMID 3706798.
- Cattermole GN, Leung PYM, Ho GYL, Lau PWS, Chan CPY, Chan SSW, Smith BE,
  Graham CA, Rainer TH. The normal ranges of cardiovascular parameters
  measured using the ultrasonic cardiac output monitor. *Physiol Rep*
  2017;5(6):e13195. doi:10.14814/phy2.13195.
- ChEMBL database, release 34 (EMBL-EBI). Compounds CHEMBL1200694
  (sevoflurane, C4H3F7O), CHEMBL1256 (isoflurane, C3H2ClF5O) and CHEMBL1200733
  (desflurane, C3H2F6O).
- Chortkoff BS, Eger EI 2nd, Crankshaw DP, Gonsowski CT, Dutton RC, Ionescu P.
  Concentrations of desflurane and propofol that suppress response to command
  in humans. *Anesth Analg* 1995;81(4):737-743.
  doi:10.1097/00000539-199510000-00014.
- Datex-Ohmeda. *Tec 5 Continuous Flow Vaporizer: Operation and Maintenance
  Manual*, part number 1105-0100-000. August 1999, section 7.1.1, page 21.
- Datex-Ohmeda. *Tec 6 Plus Vaporizer* specification sheet AN3307-A/1100,
  © 2000 Datex-Ohmeda Division, Instrumentarium Corp.
- Davis NR, Mapleson WW. Structure and quantification of a physiological model
  of the distribution of injected agents and inhaled anaesthetics.
  *Br J Anaesth* 1981;53(4):399-405. doi:10.1093/bja/53.4.399.
- De Wolf AM, Van Zundert TC, De Cooman S, Hendrickx JF. Theoretical effect of
  hyperventilation on speed of recovery and risk of rehypnotization following
  recovery - a Gas Man simulation. *BMC Anesthesiol* 2012;12:22.
  doi:10.1186/1471-2253-12-22.
- Dosch MP, Tharp D. *The Anesthesia Gas Machine*, chapter 5, "Processing:
  Vaporizers". University of Detroit Mercy, revised February 2026.
  <https://healthprofessions.udmercy.edu/academics/na/agm/05>
- Drägerwerk AG & Co. KGaA. *Dräger Vapor 2000 and D-Vapor: Vaporisers for
  Anaesthetic Agents*. Product information 90 66 655, 2015, page 6.
- Eger EI 2nd. Partition coefficients of I-653 in human blood, saline, and
  olive oil. *Anesth Analg* 1987;66(10):971-973. PMID 3631593.
- Eger EI 2nd, Saidman LJ. Illustrations of inhaled anesthetic uptake,
  including intertissue diffusion to and from fat. *Anesth Analg*
  2005;100(4):1020-33. PMID 15781517,
  doi:10.1213/01.ANE.0000146961.70058.A1.
- Esper T, Wehner M, Meinecke C-D, Rueffert H. Blood/Gas partition
  coefficients for isoflurane, sevoflurane, and desflurane in a clinically
  relevant patient population. *Anesth Analg* 2015;120(1):45-50.
  doi:10.1213/ANE.0000000000000516.
- Frayn KN, Karpe F. Regulation of human subcutaneous adipose tissue blood
  flow. *Int J Obes* 2014;38(8):1019-1026. doi:10.1038/ijo.2013.200.
- Fukuda T, Fukunaga A, Toyooka H. Site of fresh gas inlet and ratios of the
  delivered fraction and inspired fraction of inhaled isoflurane and
  sevoflurane in low-flow anesthesia. *J Anesth* 2006;20(4):268-273.
  PMID 17072690, doi:10.1007/s00540-006-0417-6.
- Heinonen I, Bucci M, Kemppainen J, Knuuti J, Nuutila P, Boushel R,
  Kalliokoski KK. Regulation of subcutaneous adipose tissue blood flow during
  exercise in humans. *J Appl Physiol* 2012;112(6):1059-1063.
  doi:10.1152/japplphysiol.00732.2011.
- Hendrickx JFA, De Wolf A. Special aspects of pharmacokinetics of inhalation
  anesthesia. In: Schüttler J, Schwilden H, eds. *Modern Anesthetics.*
  Handbook of Experimental Pharmacology 182. Springer, 2008:159-186.
- Hendrickx JFA, Lemmens HJM, Shafer SL. Do distribution volumes and
  clearances relate to tissue volumes and blood flows? A computer simulation.
  *BMC Anesthesiol* 2006;6:7. PMID 16772041, doi:10.1186/1471-2253-6-7.
- Hernández-Zenteno RJ, Pérez-Padilla R, Vázquez JC. Normal breathing during
  sleep at an altitude of 2240 meters. *Arch Med Res* 2002;33(5):489-94.
  PMID 12459322, doi:10.1016/s0188-4409(02)00398-3.
- Hudgel DW, Devadatta P. Decrease in functional residual capacity during
  sleep in normal humans. *J Appl Physiol* 1984;57(5):1319-1322.
  doi:10.1152/jappl.1984.57.5.1319.
- International Commission on Radiological Protection. Report of Committee II
  on Permissible Dose for Internal Radiation (1959). Recommendations of the
  International Commission on Radiological Protection. Oxford: Pergamon Press;
  1960.
- James MF, White JF. Anesthetic considerations at moderate altitude.
  *Anesth Analg* 1984;63:1097-1105.
- Janssen I, Heymsfield SB, Wang ZM, Ross R. Skeletal muscle mass and
  distribution in 468 men and women aged 18-88 yr. *J Appl Physiol*
  2000;89(1):81-88. doi:10.1152/jappl.2000.89.1.81.
- Johnston RV, Andrews JJ, Deyo DJ, Trahan LA, Savrick MD, Grady JJ, Prough
  DS. The effects of carrier gas composition on the performance of the Tec 6
  desflurane vaporizer. *Anesth Analg* 1994;79(3):548-552. PMID 8067562.
- Jones HM, Rowland-Yeo K. Basic concepts in physiologically based
  pharmacokinetic modeling in drug discovery and development.
  *CPT Pharmacometrics Syst Pharmacol* 2013;2:e63. doi:10.1038/psp.2013.41.
- Katoh T, Suguro Y, Kimura T, Ikeda K. Cerebral awakening concentration of
  sevoflurane and isoflurane predicted during slow and fast alveolar washout.
  *Anesth Analg* 1993;77(5):1012-1017.
  doi:10.1213/00000539-199311000-00024.
- Kharasch ED. Biotransformation of sevoflurane. *Anesth Analg* 1995;81(6
  Suppl):S27-38. PMID 7486145, doi:10.1097/00000539-199512001-00005.
- Laster MJ, Fang Z, Eger EI 2nd. Specific gravities of desflurane, enflurane,
  halothane, isoflurane, and sevoflurane. *Anesth Analg* 1994;78(6):1152-3.
  PMID 8198275, doi:10.1213/00000539-199406000-00022.
- Lerman J, Gregory GA, Willis MM, Eger EI 2nd. Age and solubility of volatile
  anesthetics in blood. *Anesthesiology* 1984;61(2):139-143.
  doi:10.1097/00000542-198408000-00005.
- Lerou JG, Booij LH. Model-based administration of inhalation
  anaesthesia. 1. Developing a system model. *Br J Anaesth*
  2001;86(1):12-28. PMID 11575385, doi:10.1093/bja/86.1.12.
- Lowe HJ, Ernst EA. *The Quantitative Practice of Anesthesia: Use of Closed
  Circuit.* Baltimore: Williams & Wilkins; 1981. ISBN 0683052004.
- Mapleson WW. An electric analogue for uptake and exchange of inert gases and
  other agents. *J Appl Physiol* 1963;18(1):197-204.
  doi:10.1152/jappl.1963.18.1.197.
- Mapleson WW. Effect of age on MAC in humans: a meta-analysis.
  *Br J Anaesth* 1996;76(2):179-185. doi:10.1093/bja/76.2.179.
- Meyer J-U, Kullik G, Wruck N, Kück K, Manigel J. Advanced technologies and
  devices for inhalational anesthetic drug dosing. In: Schüttler J, Schwilden
  H, eds. *Modern Anesthetics.* Handbook of Experimental Pharmacology
  vol. 182. Berlin: Springer; 2008:451-470.
- Philip JH. Gas Man Version 4.1 Teaches Inhalation Kinetics. Society for
  Technology in Anesthesia.
  <https://www.stahq.org/files/7913/2743/1066/Abstract_57.pdf>
- Philip JH. *Workbook for Gas Man(R): a simulation and teaching tool.*
  Chestnut Hill, MA: Med Man Simulations, Inc.; document dated 2012-05-16,
  preface dated October 2010. <https://gasmanweb.com/Workbook.pdf>
- Rampil IJ, Lockhart SH, Zwass MS, Peterson N, Yasuda N, Eger EI 2nd,
  Weiskopf RB, Damask MC. Clinical characteristics of desflurane in surgical
  patients: minimum alveolar concentration. *Anesthesiology*
  1991;74(3):429-433. doi:10.1097/00000542-199103000-00007.
- Shin HW, Yu HN, Bae GE, Huh H, Park JY, Kim JY. The effect of fresh gas flow
  rate and type of anesthesia machine on time to reach target sevoflurane
  concentration. *BMC Anesthesiol* 2017;17(1):10. PMID 28103806,
  doi:10.1186/s12871-016-0294-y.
- Song J-G, Cao Y-F, Yang L-Q, Yu W-F, Li Q, Song J-C, Fu X-Y, Fu Q. Awakening
  concentration of desflurane is decreased in patients with obstructive
  jaundice. *Anesthesiology* 2005;102(3):562-565.
  doi:10.1097/00000542-200503000-00014.
- Strum DP, Eger EI 2nd. Partition coefficients for sevoflurane in human
  blood, saline, and olive oil. *Anesth Analg* 1987;66(7):654-656.
  PMID 3605675.
- Targ AG, Yasuda N, Eger EI 2nd. Solubility of I-653, sevoflurane,
  isoflurane, and halothane in plastics and rubber composing a conventional
  anesthetic circuit. *Anesth Analg* 1989;69(2):218-225. PMID 2764290.
- Wahba RW. Perioperative functional residual capacity. *Can J Anaesth*
  1991;38(3):384-400. doi:10.1007/BF03007630.
- Weber J, Schmidt J, Wirth S, Schumann S, Philip JH, Eberhart LHJ.
  Context-sensitive decrement times for inhaled anesthetics in obese patients
  explored with Gas Man. *J Clin Monit Comput* 2021;35(2):343-354.
  PMCID PMC7943506.
- Yasuda N, Lockhart SH, Eger EI 2nd, Weiskopf RB, Liu J, Laster M, Taheri S,
  Peterson NA. Comparison of kinetics of sevoflurane and isoflurane in humans.
  *Anesth Analg* 1991;72(3):316-24. PMID 1994760,
  doi:10.1213/00000539-199103000-00007. Cited as Yasuda et al. 1991a.
- Yasuda N, Lockhart SH, Eger EI 2nd, Weiskopf RB, Johnson BH, Freire BA,
  Fassoulaki A. Kinetics of desflurane, isoflurane, and halothane in humans.
  *Anesthesiology* 1991;74(3):489-98. PMID 2001028,
  doi:10.1097/00000542-199103000-00017. Cited as Yasuda et al. 1991b.
- Yasuda N, Targ AG, Eger EI 2nd. Solubility of I-653, sevoflurane,
  isoflurane, and halothane in human tissues. *Anesth Analg*
  1989;69(3):370-373. PMID 2774233.
