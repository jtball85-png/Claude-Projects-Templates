---
name: retro
description: Look back over recent sessions and propose a few edits or removals to this project's rules, skills and habits. Proposes only; nothing changes until Josh picks.
disable-model-invocation: true
---

<!-- Generated from library/skills/retro by scripts/build_template.py. Edit the library copy, then rerun the script. -->

# Retro: improve the setup, not the project

Looks at how the work went, not at what was built. Run it about once a month, or when the same annoyance shows up again.

Optional focus or start date: $ARGUMENTS

**Steps 1 to 3 are read-only.** Nothing is edited, deleted or committed until Josh picks proposals in step 4. Never remove something only because it's rarely used.

## 1. Gather the evidence

Cover the time since the last retro (search the memory files for "Retro"), or the last 30 days if there wasn't one. If `$ARGUMENTS` gives a date or a topic, use that instead.

- `project-memory.md` and `project-memory-archive.md`: sessions in that time, mainly "Problems solved" and "Left unresolved".
- `project-context.md`: "Known issues", and items that sat in "What's next" for several sessions.
- `codex-handoff.md`: anything under "Open".
- `git log --oneline --since=<start date>`: reverts, and several fixes in a row to the same thing.
- `AGENTS.md`, `CLAUDE.md`, and the names and descriptions in `.claude/skills/`, `.claude/agents/` and `scripts/hooks/`.

Then ask Josh one question: "What annoyed you, or did you have to say more than once?" If he can't answer now, go on without it and say so.

If there are fewer than three sessions to look at, say there isn't enough yet, and stop.

## 2. Look for these

| Sign | Usual proposal |
| --- | --- |
| The same mistake or correction **at least twice** | A one-line rule in `AGENTS.md`, with the reason |
| A rule that was ignored, or that nobody can follow | Reword it, or remove it |
| Two rules, or a rule and a skill, that disagree or repeat each other | Keep one |
| A rule about something that no longer exists | Remove it |
| A guardrail that blocked good work, or missed a real accident | A fix in the templates repo |
| A skill that caused trouble or needed the same correction twice | An edit to it |

Something that went wrong once is not a pattern. Mention it in one line, without a proposal.

## 3. Propose

At most five, the most useful first. Fewer is fine, and "nothing to change" is a good result.

| # | Proposal | Evidence | Where | What it replaces |
| --- | --- | --- | --- | --- |

- **Proposal:** the exact new wording, or the exact text or file to remove.
- **Evidence:** for something that keeps going wrong, the dates of the sessions or the commits, at least two. For a rule that is out of date or contradicts another, the fact that shows it is enough. Never invent evidence. If the only evidence is what Josh just said, write "Josh, today".
- **Where:** this project, or the templates repo. Skills, agents and hooks marked "Generated from library/" belong to the templates repo: editing them here makes them `customized`, and deleting them here only lasts until the next `/sync-tools`.
- **What it replaces:** the template's limits are `AGENTS.md` under 200 lines, about 10 skills, 5 agents and 4 hooks. At a limit, adding one means naming one to remove.

Then ask: "Which of these do you want? Give me the numbers, or say none."

## 4. Apply only what Josh picked

First run `git status --porcelain -- <files>` for the existing files the picked proposals touch. If it lists any, stop and ask Josh: the commit would include those changes too, and a file that was never committed can't be restored once it's removed.

- **This project:** make exactly the change shown. If it needs different wording, show it again first.
- **The templates repo:** change nothing here. Write out the proposal so Josh can paste it into a session in that repo. An idea that isn't proven yet goes to `library/lab/README.md` there.
- `git add` any new file, then commit only the files that changed: `git commit -m "Retro [YYYY-MM-DD]: [what changed]" -- <files>`.

Don't edit the memory files here. End with the line below, and ask Josh to run `/checkpoint` before leaving this session. It goes under "Decisions made" word for word, because the next retro looks for it:

"Retro [YYYY-MM-DD]: accepted [numbers and a few words each]; declined [the same]; for the templates repo [the same]."

A declined proposal isn't raised again unless there is new evidence.
