# scope-milestone: writing the milestone

Read this once the owner has confirmed the answers record, in step 8 of
`.claude/skills/scope-milestone/SKILL.md`. Write everything below from the
confirmed record, and run the steps in this order.

When a step shows that the confirmed record conflicts with a current
requirement, such as one in `docs/INTERFACE.md` or `docs/MODEL.md` or the
safety-critical standard in `CLAUDE.md`, write only what does not depend on
it. Then ask the owner that one point, as rule 10 of
`.claude/rules/instruction-writing.md` describes, and record the answer.

1. **Name the feature.** A new feature needs its line in `docs/features.toml`
   before `bin/docket new` accepts it. Then give the scoping item its fields:
   `bin/docket set ID --classes planning --feature NAME --verify "grep -qF
   '## vX.Y.0 - NAME OF THE MILESTONE' ROADMAP.md"`.
2. **Write the milestone's section in `ROADMAP.md`.** Follow § "Writing a
   milestone entry" and beat 1 of § "The cadence". When the milestone already
   has a section, rewrite that section rather than adding a second one. Open
   the section with the choices from the record, each with its attribution.
   Then write these headings in this order:
   1. `### Goal`, from the record's goal entry, dated on the scoping day.
   2. `### Debt gate: the frozen list`. Leave a frozen list as it is. Before
      the freeze, the heading has no entries.
   3. `### Required scope`, naming each build item by its id.
   4. `### Definition of done`, from the record's entry.
   5. `### Explicitly out of scope for vX.Y.0`. Every exclusion goes here,
      because the documentation check refuses an id named under both this
      heading and `Required scope`.
3. **Update the plan around the section.** In § "The timeline", give the
   milestone's row its name, the catalogue items it takes, the scoping date
   and item, and its size by effort. In § "Planned milestones", say in each
   catalogue item the milestone takes what it takes and what is left.
4. **Make the build items match the read-back.** For each item the read-back
   marked:
   - keep: leave it as it is.
   - change: rewrite its title and brief to the confirmed scope.
   - drop: run `bin/docket set ID --status dropped --reason "WHY"`, with the
     owner's words as the reason.
   - add, or every item of a first scoping: file them in one call,
     `bin/docket new --feature NAME "TITLE" "TITLE"`.

   A ready item classed `safety` or `science` must be P1, and a P1 item may
   not wait on a P2 one. Then promote each open item whose `blocked-by` names
   this milestone, with `bin/docket set ID --status ready`, after reading it
   against the tree, as `.claude/skills/docket/modes/triage.md` says.
5. **Freeze the debt gate if the milestone before has shipped** and the gate
   is not frozen yet, by `.claude/skills/docket/modes/release.md` § "Mode:
   freeze a milestone's debt gate". If the milestone before has not shipped,
   the frozen-list heading stays empty until it does.
6. **Close the scoping item in the same pull request.** Once the section is
   written, the item's verify line passes, and CI fails while the item stays
   open. Run `bin/docket set ID --status done --closed YYYY-MM-DD`, run `make
   check`, and open the pull request by the `pull-request` skill. Then run
   `bin/docket record N` with its number and push.
7. **Report to the owner.** Give the pull request's link, what the milestone
   delivers in a sentence, the build items, and the consequences from step 7
   of the skill, glossed as rule 7 of `.claude/rules/instruction-writing.md`
   asks.
