"""Anesthesia-machine parameter JSON files.

`core.parameters.MACHINE_DATA_FILENAMES` maps each machine id to its file name,
and `core.parameters.load_machine_parameters()` loads a file by that id.
They hold the apparatus's own parameters, such as the breathing system's volume,
the default fresh gas flow and the range of fresh gas flow the machine can
deliver. Those parameters belong to neither the agent nor the patient. No
executable code or equations belong here, as CLAUDE.md's data-file discipline
requires.
"""
