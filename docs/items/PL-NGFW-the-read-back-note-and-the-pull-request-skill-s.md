---
id: PL-NGFW
title: The read-back note and the pull-request skill's pointer fire only on GitHub MCP calls, which are retired, so a pull request created or edited with gh api gets neither: tools/email_screen.py read_back reads MCP payloads alone, and .claude/skills/pull-request/SKILL.md says that hook points there after a pull request is created or updated (found building PL-WBL6)
status: untriaged
feature: guards-keyed-on-the-action
added: 2026-12-07
filed-pr: 2395
---

**Problem.** The read-back note and the pull-request skill's pointer fire only on GitHub MCP calls, which are retired, so a pull request created or edited with gh api gets neither: tools/email_screen.py read_back reads MCP payloads alone, and .claude/skills/pull-request/SKILL.md says that hook points there after a pull request is created or updated (found building PL-WBL6)
