---
id: PL-HWT1
title: Sessions' repository prose (docs, docstrings, on-screen strings) reads worse to the owner than Microsoft Copilot's, and no second reader checks it before merge; recommended route is GitHub Copilot code review as a suggest-only proofreader, awaiting the owner's yes
status: untriaged
feature: prose-quality
touches: .github/copilot-instructions.md, .claude/skills/pull-request/SKILL.md
added: 2026-12-07
---

**Problem.** Sessions' repository prose (docs, docstrings, on-screen strings) reads worse to the owner than Microsoft Copilot's, and no second reader checks it before merge; recommended route is GitHub Copilot code review as a suggest-only proofreader, awaiting the owner's yes

The owner asked, 2026-12-07 16:29Z: "Your human facing prose is consistently awful and microsoft copilot consistently does a much better job. Is there a way to have copilot act as a proofreader or writer or whatever the best practice way to get prose in here that can be implemented automatically?" At 16:31Z he narrowed it to prose going into the repository, not chat.

**Routes weighed (2026-12-07, sources read in full this session).**

1. **GitHub Copilot code review, started by a repository ruleset.** Recommended. It reviews every changed file in a pull request, Markdown included, and posts suggested changes that someone must accept; nothing changes on its own. Custom instructions steer it: `.github/copilot-instructions.md` and path-scoped `.github/instructions/*.instructions.md` with `applyTo` (docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions). A ruleset rule "Automatically request Copilot code review" reviews each pull request once, when it leaves draft (docs.github.com/en/copilot/how-tos/use-copilot-agents/request-a-code-review/configure-automatic-review). It does not review the pull request body. It needs no workflow file, no secret and no `pull_request_target`. Its Actions minutes run on standard runners, which are free in public repositories (docs.github.com/en/billing/concepts/product-billing/github-actions). The model is chosen by GitHub and not disclosed, so it is not certain to write like Microsoft Copilot (docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing, "Pricing and usage cost considerations for Copilot code review").
2. **GitHub Models called from Actions with `GITHUB_TOKEN`.** Not available: GitHub Models was fully retired on 2026-07-30, inference API included (docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models).
3. **Vale with the Microsoft style package.** Not recommended as the fix. Its rules are word and pattern checks (`existence`, `substitution`, one sentence-length rule); the package's README reports 57.8% of the guide's guidelines and 12.5% of its A-Z word list covered (raw.githubusercontent.com/errata-ai/Microsoft/master/README.md). That is the word-list class the owner refused in `PL-J1ZM`.
4. **A second model that sessions or a workflow call with an API key.** Possible, and it allows a chosen model, but it needs an account, a key stored as an Actions secret and a new workflow, and it repeats the shape of the removed copy editor (`PL-GL45`), which rewrote whole sections and lost about 120 requirement statements (`PL-F0Q2`).
5. **Improve the writing rules only.** `.claude/rules/plain-writing.md` has been revised repeatedly since 2026-11-02 and the owner still finds the prose poor. A reviewer that is a different model adds a reader that does not share the writer's habits: LLM judges rate their own outputs above other models' and humans' at equal human-rated quality (Panickssery, Bowman and Feng 2024, arXiv:2404.13076, full text read; tested on GPT-4, GPT-3.5 and Llama 2 summarising news, not on Claude).

**How route 1 avoids the copy editor's losses.** Copilot suggests sentence-level edits and never commits them. The session applies a suggestion only when `tools/new_prose.py --compare` lists no removed fact and the sentence keeps every "must", "only", unit, value, condition and citation; it records each rejected suggestion with its reason. The instructions file tells Copilot the same.

**Cost estimate.** 335 commits reached main from 2026-11-07 to 2026-12-07 (`git log --since`), 166 of them touching `src/` or the four reader documents. GitHub's average per review is $0.25 at Lite, $1.50 at Balanced (same billing page). At Lite, about $84 a month for every pull request. Copilot Pro+ ($39 a month) includes 7,000 AI credits, worth $70 (1 credit = $0.01; docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing); Copilot Pro ($10) includes 1,500. Reviews bill to the pull request's author, which is the owner for every session pull request.

**Workflow pause.** The prose reviewer is a new workflow mechanism. `CLAUDE.md` § "What this project is" lifts the pause when the owner asks, and the owner asked; the reply says so.

**Trial and stop rule.** Two weeks at Lite. Keep it only if at least a third of its prose suggestions are applied after the meaning check; otherwise remove the ruleset and record the count here.

**Owner, 2026-12-07 16:42Z:** "I want it follow best practice technical writing." The draft instructions file (`/mnt/project-files/v0.7.0/prose-proofreader/prose.instructions.md`) therefore judges prose against the Google developer documentation style guide (developers.google.com/style/highlights), the Microsoft Writing Style Guide's top 10 tips (learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice) and digital.gov's plain-language writing guidance (digital.gov/guides/plain-language/writing and its "Clear and short" page), all read 2026-12-07, with one project rule above them: no suggestion removes a requirement word, value, unit, condition, citation or stated reason.

At 16:43Z he asked why Vale was turned down. It was not: route 3 above was this session's judgment that Vale's Microsoft package is the word-list class refused in `PL-J1ZM`, and the reply said so. Vale stays open as a free first pass after the Copilot trial.

**Owner, 2026-12-07 16:44Z:** "Also, medical/scientific technical writing." The draft instructions now add three sources, read this session: Gopen and Swan 1990, "The Science of Scientific Writing" (full text, reprint at cs.columbia.edu/~djhsu/coms6998-f17/science-of-writing.pdf); the ISMP List of Error-Prone Abbreviations, Symbols, and Dose Designations (2015 PDF, read in full); and the check list for manuscripts in NIST Special Publication 811 (2008 edition, nvlpubs.nist.gov). ISMP wins over NIST for any dose or clinical value a user reads, because the two differ on digit grouping. The AMA Manual of Style was not read: it is sold, not published online.

**Owner, 2026-12-07 16:48Z (card):** chose "Yes, two-week trial" over improving the writing rules alone and over a model he picks by API key (project owner, 2026-12-07). The trial runs to 2026-12-21.

**Built here.** `.github/instructions/prose.instructions.md` is the draft above, scoped to `README.md`, `docs/**/*.md`, `src/**/*.py` and `tests/**/*.py`, with `excludeAgent: "cloud-agent"`. The pull-request skill gains a section that has a session apply Copilot's suggestions before arming, under the meaning check, and list the ones it did not apply. The owner's settings (a Copilot plan with code review, the ruleset, review effort Lite, a budget) are his; the thread gave him the steps.

**How the trial is judged on 2026-12-21.** For each pull request merged from 2026-12-07 to 2026-12-21 with a Copilot review, a session lists Copilot's suggested changes (`gh api .../pulls/N/comments`, user matching "copilot") and counts how many of them appear in the merged files. Keep the reviewer if at least one third of its prose suggestions were applied and the owner finds the prose better; otherwise remove the ruleset and the instructions file and record the counts here. The one-third bar is this session's proposal, set before the count.
