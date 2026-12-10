---
id: PL-XFDQ
title: Record, from a Projects thread with the thread-probe plugin added in Project settings > Plugins, whether the plugin's hook refused echo thread-probe-sentinel, whether its SessionStart line printed, and whether the Skill tool lists thread-probe, so PL-SQV9's plugin route is proven or dropped
priority: P2
effort: S
status: done
classes: infra
feature: projects-trial
milestone: v0.7.0
touches: docs/items, .claude/thread-probe-plugin, .claude-plugin
added: 2026-10-31
closed: 2026-12-10
pr: 2422
payoff: the owner learns whether a plugin gives Projects threads the repository's hooks and skills, and so whether the setup-script stop-gap can go
verify: grep -qF 'chose not to test that route' docs/maintainer.md
not-delegable: only a Projects thread can run the probe, after the owner adds the thread-probe plugin in Project settings > Plugins; no other session runs in the environment the test measures
---

**Problem.** Record, from a Projects thread with the thread-probe plugin added in Project settings > Plugins, whether the plugin's hook refused echo thread-probe-sentinel, whether its SessionStart line printed, and whether the Skill tool lists thread-probe, so PL-SQV9's plugin route is proven or dropped

**How.** `PL-SQV9` put a test plugin, `thread-probe`, in this repository, which is also a plugin marketplace through `.claude-plugin/marketplace.json`. The owner adds it in the project's **Project settings > Plugins** and starts a new thread. The thread runs `echo thread-probe-sentinel` as its first command. The plugin's hook refuses that command if it runs, and gives the hook's environment as the reason. The thread then says whether the session start printed a `thread-probe:` line, and whether the Skill tool lists `thread-probe`.

**Done when.** A paragraph here, opening `**Run in a thread`, records the three results and the hook's reason text. If all three hold, file the item that builds the real plugin, whose hooks read `.claude/settings.json` when they run. If they do not, delete `.claude/thread-probe-plugin/` and `.claude-plugin/`, and `PL-X6VN`'s setup script in `docs/maintainer.md` remains the route.

**Why it matters.** Projects threads do not run the repository's hooks. Without
`PL-X6VN`'s setup script, a thread works without the guards those hooks
enforce, such as the refusal of a pipe that hides a gate's exit status. That
script relies on two behaviours the documentation does not promise
(`PL-SQV9`). Threads also lack the `docket`, `pull-request`, `run-the-app` and
`model-review` skills. A plugin added in Project settings is the documented
route for both. The test plugin and the marketplace file stay on `main` until
this result decides whether to build on them or delete them.

**Generator check.** One-off. It records a measurement the owner asked for
(`PL-SQV9`), and does not misread a fact that causes other items.

**Checked 2026-11-22** against `d4e8200`: still applies. `.claude/thread-probe-plugin/` and `.claude-plugin/marketplace.json` are still on `main`, `docs/maintainer.md` still points to this item, and no paragraph opens "Run in a thread". The probe still needs the owner to add the plugin in Project settings > Plugins and then start a new thread.

**Checked 2026-12-07: the owner's step is in a different place, and the plugin
is now the documented route.** Project settings have no Plugins section. The
Claude Code docs say "Plugins: enable them for your claude.ai account at
claude.ai/customize/plugins, and the cloud threads that Claude starts load
them" (https://code.claude.com/docs/en/claude-projects.md, read 2026-12-07).
The same page lists hooks in a repository's `.claude/settings.json` as "Not
run" in a thread, so the setup script stays the route until this probe passes.
A plugin from this repository's own marketplace is added on that page under
Add, then Add marketplace, with the repository's `owner/repo` name
(https://claude.com/docs/plugins/overview, read 2026-12-07 through a stored
copy). The docs do not say whether a plugin added that way loads in a thread,
which is what this probe records. So the owner's step is: open
claude.ai/customize/plugins, add the marketplace `stuthedew/open-anesthesia-sim`,
enable `thread-probe`, and ask the coordinator for a new thread.

**Closed 2026-12-10 without the probe** (project owner, 2026-12-10, "Drop
plugin if we don't need"). The setup script in `docs/maintainer.md` gives
threads the guard hooks, and each thread checks for them with its first
command, so a break shows the day it happens. The test plugin, its test and
the marketplace file are deleted, and `docs/maintainer.md` and the
coordinator mode no longer point here.

Checked the same day: threads still do not run a repository's hooks. The
Claude Code Projects page (https://code.claude.com/docs/en/claude-projects.md,
read 2026-12-10) still lists "Hooks in `.claude/settings.json`" as "Not run".
In the thread that closed this item, the hooks that fired were the copy that
the setup script writes into `~/.claude/settings.json`. A sentinel hook added
only to the repository's `.claude/settings.json` mid-session did not fire.
That second test cannot tell "never read" from "not reloaded mid-session", so
the documentation is the deciding source.
