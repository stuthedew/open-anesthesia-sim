---
id: PL-VZHT
title: Scope v0.8.0 in ROADMAP.md and file its build items
priority: P2
effort: L
status: done
classes: planning
feature: patient-model
milestone: v0.7.3
touches: ROADMAP.md, docs/items, docs/features.toml
added: 2026-12-11
closed: 2026-12-24
pr: 2437
verify: grep -qF '**Scoped 2026-12-24** by `PL-VZHT`' ROADMAP.md
---

**Problem.** v0.8.0 has a section in ROADMAP.md (PR #2338, scoping item
PL-8NDZ, 2026-11-27), but the owner did not choose its direction, so it
is not scoped (project owner, 2026-12-10: "where did I help decide on scope
rather than just push back"). This item re-scopes v0.8.0 by the
`scope-milestone` skill. The current section, its items under the
`patient-model` feature and `/mnt/project-files/v0.8.0/scoping.md` are
candidate material only. Once the section is rewritten from the confirmed
record, remove v0.8.0 from `SCOPED_WITHOUT_A_RECORD` in `tools/doc_check.py`.

**Closed 2026-12-24.** The section was written from the confirmed record.
Files checked for statements the re-scope falsifies: `ROADMAP.md` (the
timeline's row 11, § "v0.8.0 - the patient, on the five-compartment model",
§ "Development pathway"'s organizing goal, and § "Planned milestones" item 30,
whose 2026-09-02 scaling decision this reverses), `docs/features.toml` (the
`patient-model` description), `tools/doc_check.py` (the exemption that let
v0.8.0 count as scoped without a record), and the fourteen build items. The
four documents a reader of the simulator uses - `docs/MODEL.md`,
`docs/PARAMETERS.md`, `docs/VERIFICATION.md` and `docs/INTERFACE.md` - state
the model that exists today and are rewritten by the build items, so nothing
in them was changed here.

**Generator check.** None: one milestone's scoping round. The four items it
filed come from the owner's confirmed scope, not from a finding.

## Scoping answers

- Milestone: v0.8.0

### 1. Direction

- Candidates shown: 2026-12-12 01:30Z, project thread "Re-scope v0.8.0 with Stuart", with the grouping in candidates.md in the project's shared folder for v0.8.0: 1. The patient, on a five-compartment body model; 2. Two gases at once; 3. Teaching switches and views on today's model; 4. Cases you can save, replay and script; 5. Ready to hand to other people; and something else
- Reply: "item 1."
- When and where: 2026-12-12 02:14Z, project thread "Re-scope v0.8.0 with Stuart", in reply to "pick one of 1, 3, 4 or 5 for v0.8.0", so it names candidate 1, the patient on a five-compartment body model
- Recorded as: (project owner, 2026-12-12)

### 2. Goal

- Recommended: the goal as asked, with the five-compartment model and the patient inputs kept in one release, because every source scales the whole body's totals and then shares them among the compartments, so one weight rule works on either model (Gas Man Workbook, ch. 13, p. 127; Davis and Mapleson 1981, p. 400). Sources read in full: Mapleson 1996 (p. 179); Katoh et al. 1993, Anesth Analg 76:348-52 (p. 348); Eger and Saidman 2005 (pp. 1020, 1025, 1028, 1029); Hendrickx and De Wolf 2008, ch. 8 (p. 164); Yasuda et al. 1991, Anesth Analg 72:316-24 (pp. 320, 323); Davis and Mapleson 1981; the Gas Man Workbook, ch. 13 and the appendices. The research is in goal.md in the project's shared folder for v0.8.0.
- Asked: "Is this v0.8.0's goal? A user can set an adult patient's age and weight. Every MAC figure on screen is the value for that age. Weight resizes the body, so uptake changes with size. The body model gains Eger's fifth compartment, the slow store at the edge of fat that shows in long cases. Every value comes from a source read in full."
- Reply: "Agree"
- When and where: 2026-12-12 03:37Z, project chat, in reply to "Is this v0.8.0's goal?" sent in the project thread "Re-scope v0.8.0 with Stuart"
- Recorded as: (project owner, 2026-12-12, ratified, over moving the five-compartment model to a later release)

### 3. In and out of scope

- Recommended: the patient inputs become age, sex, height and weight, and the model builds the body from them as drug-modelling software does: organ masses and blood flows from Berton et al. 2022 (Clin Pharmacokinet 61:1251-70, Table 1, PMC9439993), summed into the vessel-rich group, muscle, fat and lungs; cardiac output falling with age from Schlender et al. 2016 (Clin Pharmacokinet 55:1573, Table 3, PMC5107207); ventilation and lung volume from Lerou and Booij 2001 (equations 22 to 28, p. 24); the intertissue store growing with fat (Eger and Saidman 2005, p. 1029). Age 18 to 80; BMI 18.5 to 60, with a notice above 40, where Berton et al. call the model less robust; anything outside refused. Underweight below BMI 18.5 is out, because no source read gives body equations below it. Also read in full: the Open Systems Pharmacology documentation pages "Creating Individuals" and "Creating Populations". Strum et al. 1991, Eger, Bahlman and Munson 1971 and Lemmens et al. 2008, the measured data to check against, could not be read. The research is in scope.md in the project's shared folder for v0.8.0.
- Asked: "Your answer settles the main point: the most realistic way is how drug-modelling software builds a patient, from age, sex, height and weight. Is this the scope?", with the in-scope and out-of-scope lists as sent in the project thread "Re-scope v0.8.0 with Stuart" on 2026-12-12
- Reply: "agree"
- When and where: 2026-12-15 22:20Z, project thread "Re-scope v0.8.0 with Stuart"
- Recorded as: (project owner, 2026-12-15, ratified, over keeping age and weight as the only inputs and scaling the whole body in proportion)

### 4. Definition of done

- Recommended: the nine conditions in done.md in the project's shared folder for v0.8.0, drawn from regulator and device practice for physiologically based models. The new ones against the November list are a check that the equations hold together at every accepted patient (EMA/CHMP/458101/2016, p. 14: "The maintenance of mass-balance as well as blood flow balances within the model should be supported"), a recorded sensitivity analysis (FDA, Physiologically Based Pharmacokinetic Analyses - Format and Content, 2018, p. 6), and a stated applicability range with its limitations (FDA, Assessing the Credibility of Computational Modeling and Simulation in Medical Device Submissions, 2023, p. 35; EMA, p. 13). Sources read in full on 2026-12-15: those three guidances, Kuemmel et al. 2020 (PMC6966181) and Galappaththige et al. 2022 (PMC9550052). ASME V&V 40-2018 is paywalled and was not read.
- Asked: "Is this v0.8.0's definition of done?", with the nine conditions and the one judgment inside them, whether the release waits for the measured-patient papers, sent in the project thread "Re-scope v0.8.0 with Stuart" on 2026-12-15
- Reply: "Agree with recs"
- When and where: 2026-12-24 01:25Z, project chat, relayed to the project thread "Re-scope v0.8.0 with Stuart"
- Recorded as: (project owner, 2026-12-24, ratified, over waiting for the measured-patient papers before the release)

### Other replies

- The open question "What do you want v0.8.0 to achieve? Tell me in your own words. Once you've answered I'll lay out the candidates the roadmap holds, or I can lay them out now if you'd rather start from a list." was sent at 2026-12-11 23:36Z in the project thread "Re-scope v0.8.0 with Stuart", as step 3 of the skill then said.
- "This is awful. remember the whole idea was a send you ideas at all times, and then you help me me organize them into a schedule. See all the rolling wave discussion. Radar o'reilley analogies etc. Why did we do all that for you to just turn around and say what do we do?", 2026-12-12 01:15Z, project chat: the question was withdrawn. The captured ideas were grouped into candidate releases in /mnt/project-files/v0.8.0/candidates.md, and the skill now opens that way (PL-R9GW).
- "what would be best practice for a version 0.8.0 in terms of number of items I should pick? I like the way this was presented, but again, i want you to keep me on track for versioning (really, you handle all the versioning) so you tell me to pick however many of these categories for this version, and then we do it, and repeat", 2026-12-12 02:12Z, project chat: answered "pick one", with candidates 1, 3, 4 and 5 open now and candidate 2 open only if the owner judges the 2026-09-26 condition met. The skill now says the session sets the count (PL-R9GW).
- "I like the way everything is presented except for ungrouped. It's just a paragraph. can that be presented in an easier way to read that type of text (list of items) look up best practice for presenting that in a way how humans best understand that type of inforation", 2026-12-12 02:14Z, project chat: the ideas in no candidate were sent again as a bulleted list, and the skill now gives that format (PL-R9GW).
- Three messages in the project chat, 2026-12-12: "the ideas in no candidates, we are tabling anything not related to the pure inhalational anesthesia simulator until we have a mature program, gui etc. That should feel like a "shippable" standalone product professional product. Then we build additional features (IV drugs, ecmo etc. as major updates down the road) so can it seperate out anything that is related to the gas stuff, and punt other things down the road." (02:18Z); "so gui work, and all that stuff will still be on the table. Just the stuff that moves it into not just an inhalational anesthesia simulator anymore" (02:19Z); "but we should still understand those will come in one day" (02:20Z). This is a standing direction for the roadmap, recorded as (project owner, 2026-12-12). The ideas in no candidate were split into inhalational ideas that stay in the pool (items 31, 35, 39 and 45) and later major updates (items 13 to 19 and 37), in candidates.md in the project's shared folder for v0.8.0. The skill's grouping step now leaves out ideas beyond that direction (PL-R9GW). The read-back carries the direction as a change to ROADMAP.md § "Development pathway", to be written in step 9 with the rest.
- The first scope question, asked 2026-12-12 03:40Z in the project thread, was recorded as follows. Recommended: option 1, extra weight above 70 kg is fat, because most heavy adults are obese (median adult BMI about 28: Fryar et al. 2025, Vital Health Stat 3(50), Table 10), obesity adds fat and leaves the vessel-rich group and muscle unchanged (Eger and Saidman 2005, p. 1029), and the Gas Man authors model an obese patient this way (Weber et al. 2021, J Clin Monit Comput 35:343-54, Table 2, PMC7943506). Also read in full: Lee et al. 2017, Br J Nutr 118:858-66; the Gas Man Workbook, ch. 13 and appendix p. 169; Mapleson 1996, Table 1, Table 2 and Figure 1. Strum et al. 1991 and Eger, Bahlman and Munson 1971, on age and uptake, could not be reached: both publishers refuse this environment. The research is in scope.md in the project's shared folder for v0.8.0. Asked: "How should v0.8.0 treat a heavy patient? 1. Extra weight is fat: up to 70 kg the body shrinks in proportion, and above 70 kg the extra weight goes to fat, with cardiac output rising with fat blood flow, up to 150 kg. 2. The whole body grows in proportion, Gas Man's default, and weights above a normally proportioned adult's are refused. 3. Add height and sex, so the model works out lean and fat mass.", with age from 18 to 80, age moving the MAC figures but not the curves, and the November plan's other exclusions reported as settled Reply, 2026-12-12 04:29Z, project chat: "I want it to implement with the most realistic way we can across all body sizes. Research best practice". It chose none of the three options, so the question was researched again and asked again (§ 3).
- "That is what we are going for in general with this project.", 2026-12-12 04:32Z, project chat, following the reply above: the most realistic model that researched best practice supports is the project's standing goal, recorded as (project owner, 2026-12-12). The read-back carries it as a change to ROADMAP.md, to be written in step 9.
- "out of scope stuff isn't getting dropped right? Just moved till later?" and "If they need a different model for them, will the code handle that gracefully based on user inputs?", 2026-12-15 22:11-22:12Z, project thread. Answered: an exclusion names where it goes, and § "Planned milestones" keeps every idea; the two new exclusions, underweight below BMI 18.5 and obesity's extra loss of lung volume under anaesthesia, get their roadmap lines when the section is written in step 9. On the second question, the recommended scope now carries one more requirement, because a second body model is already foreseen: each body model states the patient range it is supported over, in its own record beside its volumes and flows, and the patient inputs are checked against the chosen model's range rather than against numbers held in the input controls. `src/anesthesia_sim/data/patients/reference_adult.json` already carries a schema version, an id and a display name, so a later child model is another record with its own range, and the code then chooses the model whose range covers the patient or refuses and names the ranges. `CLAUDE.md` makes model selection and model-compatibility logic safety-critical, so once a second model exists the screen says which model produced the values. This is machinery inside the agreed goal, so it was decided rather than asked.

### Read-back

- Shown: 2026-12-24, project thread "Re-scope v0.8.0 with Stuart", as read-back.md in the project's shared folder for v0.8.0, with the four decisions, the build items marked keep, change, add and drop, the roadmap lines for the exclusions, and the consequences the rules decide
- Reply: "Confirmed"
- When and where: 2026-12-24 01:30Z, project chat, relayed to the project thread "Re-scope v0.8.0 with Stuart"
