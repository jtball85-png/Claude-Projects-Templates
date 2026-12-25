# Claude Code instructions

@AGENTS.md

## Claude Code only

- Pair and High risk run through `/dev-team [direct|pair|high] <task>`. The architect runs on Opus. The coder, tester and manager run on Sonnet; their agent files set this.
- Session rituals: `/start-of-day`, `/checkpoint` before any `/clear`, `/end-of-day`. They are the only writers of the memory files.
- Skills in `.claude/skills/` and agents in `.claude/agents/` are generated from the templates repo's `library/`, and so are the scripts in `scripts/hooks/`. Update them with `/sync-tools`, which never overwrites local edits without asking.
