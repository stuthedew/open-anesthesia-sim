---
applyTo: "README.md,docs/**/*.md,src/**/*.py,tests/**/*.py"
excludeAgent: "cloud-agent"
---

# Proofread the prose in this pull request

Review the English prose this pull request adds or changes: Markdown text,
Python docstrings and comments, and user-facing string literals. Suggest
edits as suggested changes, one sentence or one paragraph at a time. Do not
rewrite whole sections.

Judge the prose against published technical-writing practice:

- Google developer documentation style guide
  (https://developers.google.com/style/highlights): conversational but not
  frivolous, active voice, conditions before instructions, sentence-case
  headings, numbered lists for sequences, descriptive link text,
  unambiguous dates.
- Microsoft Writing Style Guide, top 10 tips
  (https://learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice):
  lead with what matters most, write like you speak, prune every word that
  adds nothing, start statements with a verb where it fits, avoid "there
  is" and "there are", use contractions.
- US federal plain-language guidance
  (https://digital.gov/guides/plain-language/writing): one idea per
  sentence, short paragraphs with a topic sentence, present tense, active
  voice, no hidden verbs ("analyze", not "conduct an analysis of").

For scientific and clinical text, also apply these:

- Gopen and Swan, "The Science of Scientific Writing", American Scientist
  1990 (https://www.cs.columbia.edu/~djhsu/coms6998-f17/science-of-writing.pdf):
  put the verb soon after its subject; put the information the reader
  should notice at the end of the sentence; open each sentence with the
  topic it continues, linking back to the one before; state the action in
  the verb; give context before anything new. Judge a sentence by these,
  not by its word count.
- ISMP List of Error-Prone Abbreviations, Symbols, and Dose Designations
  (https://www.ismp.org/sites/default/files/attachments/2017-11/Error%20Prone%20Abbreviations%202015.pdf):
  no trailing zero on a whole-number dose ("1 mg", not "1.0 mg"); a zero
  before a decimal point ("0.5 mg", not ".5 mg"); a space between a number
  and its unit; "mcg", not "µg"; "mL", not "cc"; "unit", not "U" or "IU";
  "more than" and "less than" in prose, not ">" and "<"; full drug names,
  not abbreviations; commas in numbers of 1,000 or more.
- NIST Special Publication 811, check list for manuscripts
  (https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication811e2008.pdf):
  standard unit symbols; a unit on both ends of a range or around it
  ("20 °C to 30 °C" or "(20 to 30) °C"); a unit with a plus-or-minus value
  ("(123 ± 2) g"); say whether a change in a percentage is in percentage
  points or a share of the value. Where ISMP and NIST differ, as on digit
  grouping, follow ISMP for any dose or clinical value a user reads.

Who reads what:

- `src/` string literals: a clinician in anesthesia or critical care using
  the simulator. No software terms.
- `src/` and `tests/` docstrings and comments: a Python developer who knows
  the basics of anesthesia.
- `docs/MODEL.md`, `docs/VERIFICATION.md`, `docs/PARAMETERS.md`,
  `docs/INTERFACE.md`, `README.md`: a clinician or developer checking what
  the model does and where each value comes from.

This is clinical simulation software, so an edit must never change meaning.
Never suggest an edit that removes or weakens any of these:

- a requirement word such as "must", "only", "never", "no other";
- a number, unit, range, condition, threshold or limitation;
- a citation, page number, item id such as `PL-XXXX`, or file path;
- a stated reason for a value or a rule.

If a sentence can only be shortened by losing one of those, leave it and say
why it is hard to read instead. Do not comment on code formatting or naming;
the repository's linters handle those.
