# docket: ideas

Read this when the project owner is describing something they want, raising
an idea mid-task, or when the queue has thinned and a planned milestone is
worth scoping.

## Mode: turn an idea into work

Triggered by the owner describing something they want — a feature, a problem,
a direction. **They describe the outcome; decomposing it is yours.**

**Design first, items second. The first reply proposes, and creates nothing.**
An idea changes shape most in the first exchange, and a reply that has already
created items reads as a decision taken, when the owner wanted to think it
through.

1. **Say what you understand the request to be**, in your own words. A misread
   surfaces here, cheaply, or it surfaces after the work is done.
2. **Ask what genuinely needs deciding** — the questions where different
   answers produce different software. Ask them together so they can be
   answered in one pass, and only the ones you cannot resolve from the code or
   from sensible defaults.
3. **Say how you would build it.** A few sentences of approach, and where it
   touches the existing design. This is the part the owner is here for.
4. **Propose the breakdown** — the items you would create, by title, with a
   size each, and which are decisions rather than code. Proposed, not created.

Then stop and let them react. Expect the shape to change; that is the point of
proposing it. Iterate in conversation, where revising costs a sentence.

**The exception is a session that is about to end with the thread open.** A
design still under discussion when the session stops is lost like anything
else, so capture what has been agreed as one untriaged item naming the open
questions, rather than letting a good conversation evaporate.

**Create the items once the design has settled**, in one call, and say that is
what you did:

```bash
docket new --feature run-scrubbing \
  "Draw the chart and readouts at a scrubbed instant from the run definition" \
  "Add a scrub control to the chart axis" \
  "Decide what the readouts show while scrubbed away from now"
```

Add a new feature's name to `docs/features.toml` first, with one sentence on
what belongs in it.

The decomposition is yours: what the idea breaks into, what the feature is
called, and what the briefs say. Propose an answer and invite correction.

**Where a thing lands depends on how ready it is, not on how big it is.**

| What the owner said | Where it goes |
| --- | --- |
| "Make this specific change" | A queue item, now. It is actionable already. |
| "I want this feature eventually" | One line of intent in `ROADMAP.md` § "Planned milestones". No items. |
| "Let's build this" | The design round above, then items once settled. |

The middle row is the one that goes wrong. A feature that nobody has scoped
cannot be worked as an item, so every session skips it. `ROADMAP.md` keeps such
a feature unspecified until someone is ready to scope it.

## Mode: an idea arrives mid-task

Triggered by the owner raising a new feature while something else is underway.

Ideas arrive faster than they can be built, and the owner has asked to be kept
on task rather than followed down each one. So keep the current work, and tell
them where the idea would go:

> "That fits — I'd put it in Phase 2, next to the settings panel, since it is
> the same consolidation problem. Parking it there unless you want it sooner;
> we are two items from finishing the halted-step decision."

Name where it would go and why, say what it would displace, and go back to
what you were doing. Place it on the roadmap once they agree. If they want to
switch, switch.

## Mode: bring the roadmap back into the queue

Triggered by the queue thinning out, by a release shipping with little left
behind it, or by the owner asking what is next when nothing pressing is open.

**Offer this; do not wait for it.** The digest's plan line says which step is
due. It does not say that a planned milestone is worth scoping now, so that
judgment is yours.

> "v0.2.4 is out and what is left is four small items. Want to scope the
> next milestone? I would start by grouping the ideas you have on the roadmap
> into candidate releases for you to choose from."

When the owner says yes, scope it by the `scope-milestone` skill
(`.claude/skills/scope-milestone/SKILL.md`), before implementation begins.
