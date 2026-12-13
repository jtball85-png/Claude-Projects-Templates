# Project template overhaul plan

Dec 13, 2026 · @Captain Ballz

## Summary

Keep your memory system and dev-team, make the template work for both Claude and Codex, and wrap it in four nested loops. Nothing changes until you approve this plan. All work then happens on an `overhaul` git branch, so `main` stays safe.

The five biggest moves:

1. **One shared rulebook.** Move the rules out of `CLAUDE.md` into `AGENTS.md`, which both Claude Code and Codex read. `CLAUDE.md` becomes a one-line import plus Claude-only notes.
2. **Commands become skills, stored once.** Convert `/start-of-day`, `/end-of-day`, `/checkpoint` and the rest into skills in `.agents/skills/`. Codex reads that folder natively, and a copy goes to `.claude/skills/` for Claude.
3. **A router as the front door.** A new `/route` skill sizes each task and picks who does it: direct edit, dev-team, a parallel workflow, or Codex.
4. **Codex as the independent reviewer.** Install OpenAI's official Codex plugin for Claude Code. Codex checks Claude's work at the HARD gate, so two different models must agree before anything ships.
5. **Guardrails become hooks.** Rules like "never commit unverified work" are only requests today. Hooks enforce them every time.

## What you have today

The foundation is sound. Most problems are duplication and drift, not bad design.

**Keep (these are already good practice):**

- Memory files with 7-day archiving (`project-context.md`, `project-memory.md`). They work with any tool.
- Dev-team split, with a read-only tester and manager and a one-round fix-loop cap. This is a sequential agent and an evaluator, done right.
- Model split: Opus for the architect and manager, Sonnet for the coder and tester.
- `library/` → graduate → `project-template/` convention, plus the `audit-phase` skill.
- Git safety in start/end-of-day: no force-push, stop on conflicts.

**Problems found:**

| Problem | Evidence in the repo | Effect |
| --- | --- | --- |
| Copies have drifted | Root `.claude/commands/start-of-day.md` and `new-project.md` differ from the `project-template/` versions; root `checkpoint.md` is 2,181 bytes vs 3,167 in the template | You can't tell which version is current |
| Every component is stored twice | `library/agents/dev-team/` and `project-template/.claude/agents/` are hand-synced copies | Each fix must be made twice |
| Claude-only | No `AGENTS.md`, `.agents/skills/` or `.codex/` | Codex can't see any of your rules or skills |
| Rules are requests, not enforcement | "Never commit unverified work" lives only in `CLAUDE.md`; there are no hooks | Rules can be skipped under pressure |
| Routing is buried | Task sizing (easy/medium/hard) is step 0 inside `/dev-team` | It only runs if you already chose dev-team |
| Only sequential orchestration | No parallel fan-out, no saved workflows | Big audits or migrations run one step at a time |
| Stale docs | README and `Project-Instructions.txt` still mention Cowork and `project-context-updater.html` (now archived); the 20-entry archive rule conflicts with 7-day auto-archive | Confusing for future you |
| Template bloat | `reference/Skills/skills-main` (Matt Pocock's 15 skills) and `Alex/` ship in every new project | Clutter and context cost in every project |

## What changed in the tools

Since your September commits, both tools have converged on shared standards, and Claude Code gained scripted orchestration.

| Change | Tool | Why it matters to you | Source |
| --- | --- | --- | --- |
| Reads `AGENTS.md` natively (v2.1.277, Sept 2026), but skips it when a `CLAUDE.md` exists unless `CLAUDE.md` imports it with `@AGENTS.md` | Claude Code | One rulebook for both tools | [InfoWorld](https://infoworld.com/article/4224410/claude-code-now-also-accepts-instructions-in-openais-agents-md-format.html), [oxbit PR](https://github.com/yannelli/oxbit/pull/104) |
| Dynamic workflows: Claude writes a JavaScript script that runs many subagents with `agent()`, `parallel()`, `pipeline()`; saved to `.claude/workflows/` as `/commands`; resumable; on Pro, switched on in `/config` | Claude Code | Real parallel and orchestrator agents, saved and rerunnable | [Docs](https://code.claude.com/docs/en/workflows.md) |
| Plugins install from a git address; they bundle skills, agents, hooks, MCP and workflows | Claude Code | `library/` can become an installable plugin, replacing `/sync-tools` | [Docs](https://code.claude.com/docs/en/features-overview.md) |
| Hooks for guardrails; docs: "put guardrails in hooks" | Claude Code | Enforces your CLAUDE.md rules | [Docs](https://code.claude.com/docs/en/features-overview.md) |
| Agent teams (lead + peer sessions with a shared task list), still experimental and token-heavy | Claude Code | Skip for now | [Docs](https://code.claude.com/docs/en/agent-teams.md) |
| Skills live in `.agents/skills/` (project) and `~/.agents/skills/` (personal) | Codex | Same `SKILL.md` format as Claude | [Codex guide](https://blakecrosley.com/guides/codex) |
| Custom subagents as TOML files in `.codex/agents/`; spawned only when asked | Codex | Codex gets its own reviewer and worker roles | [OpenAI docs](https://developers.openai.com/codex/subagents) |
| Official `codex-plugin-cc`: `/codex:review`, `/codex:adversarial-review`, `/codex:rescue`, `/codex:transfer` from inside Claude Code | Both | The bridge between the two models | [vestra.ai](https://vestra.ai/blogs/how-to-use-claude-code-and-codex-together) |
| Since December, ChatGPT and Codex share one Plus allowance (5-hour plus weekly windows) | Codex | Your $20 of Codex is limited; spend it on reviews, not bulk work | [betterclaw](https://www.betterclaw.io/blog/chatgpt-codex-shared-usage-limit) |

## Your agent types, mapped to real features

Each of your seven types maps to something Claude Code or Codex already ships. You don't need to build agent machinery, only configure it.

| Agent type | Built with (Claude) | Built with (Codex) | In the template | Status today |
| --- | --- | --- | --- | --- |
| Tool agent | MCP servers + skills that wrap CLIs (`gh`, `markitdown`, `capture_pages.py`) | MCP in `.codex/config.toml` | `.mcp.json`, tool skills | Partial |
| Skills agent | Subagent with a `skills:` list preloaded | Agent TOML with `skills.config` | Each dev-team agent preloads its skills | New |
| Sequential agents | Dev-team: architect → coder → tester → manager | n/a | `/build` (renamed `/dev-team`) | Have it |
| Parallel agents | Workflow `parallel()` / `pipeline()`; several subagents at once | `max_threads` subagents; a separate git worktree | `.claude/workflows/fanout-review.js`, `sweep.js` | New |
| Router agent | `/route` skill: sizes the task, picks the path and the model | n/a (Claude routes) | `.agents/skills/route/` | Buried in `/dev-team` |
| Human-in-the-loop | Gates: approve the plan, approve shipping, permission prompts, the one-round fix cap | Approval mode | Gate checklist in `AGENTS.md`, hooks | Informal |
| Orchestrator | Main Claude session, or a saved workflow script | n/a | `/build hard`, `.claude/workflows/` | Partial |

**Add these four, which you didn't list:**

- **Evaluator / cross-model critic.** Codex reviews Claude's diff. Different models miss different things, and this is the main payoff of the $20 plan.
- **Scribe (memory agent).** Owns `project-context.md` and `project-memory.md`. A `PreCompact` hook triggers a checkpoint before context is lost.
- **Researcher.** Built-in `Explore` subagent and the bundled `/deep-research` workflow, so the architect stops doing its own web searches.
- **Guardrail layer (not an agent).** Hooks that block `.env` edits and force-pushes, and run tests before a commit. These are deterministic, so they never forget.

## The concentric loops

Your agents run inside four nested loops. The inner ones run on their own; you step in at the two gates in the task loop and at the weekly retro.

&#91;embedded content: concentric loops · 4 levels, 2 human gates\]

Each loop hands problems outward only after a bounded try: the build loop gets one fix round, the task loop escalates to you, and anything that went wrong twice becomes a rule in the system loop.

## Claude vs Codex: who does what

Claude stays the conductor and main builder. Codex is the second opinion and an occasional parallel worker. The $20 Plus allowance is shared with ChatGPT and capped per 5 hours and per week, so Codex gets the jobs where a *different* model adds the most value per message.

| Job | Claude | Codex | Why |
| --- | --- | --- | --- |
| Routing, planning, orchestration | Opus | — | Holds your memory files and workflows |
| Day-to-day implementation | Sonnet (Opus on HARD) | — | Uses your Claude plan, not the tight Codex budget |
| Independent review at the HARD gate | — | `/codex:review` or `/codex:adversarial-review` | The core "best of both" move: two models must agree |
| Stuck after one fix round | — | `/codex:rescue` | A fresh model on a stuck problem, before it comes back to you |
| Isolated side task in parallel | Keeps working on main | Works in its own git worktree | No file collisions; you merge the winner |
| Fast bulk scans | Haiku subagents | Luna model (cheapest per message) | Cheap models for cheap jobs |
| Memory rituals (start/end of day) | Yes | Reads the same files via `AGENTS.md` | Either tool can pick up where the other left off |

**Budget rules to write into `AGENTS.md`:**

- Codex reviews only at HARD tasks and before a merge to `main`, not every turn.
- Leave the plugin's automatic review gate **off**. Its README warns it can loop and drain usage.
- If Codex hits its limit, the gate falls back to the Claude `manager` and says so in the report. Work is never blocked.

## Right-size gate: David before Goliath

Every task starts at the router, which picks the lowest tier that can still verify its own work, states it in one line, and starts. Usage budget is the main design constraint.

| Tier | Name | What runs | Model | Codex | When |
| --- | --- | --- | --- | --- | --- |
| 0 | Answer | No agents: a reply or one-line fix | current | no | Questions, typos, tiny edits |
| 1 | David | One session: edit + a check | Sonnet | no | 1–2 files, clear ask |
| 2 | Pair | Coder + independent tester | Sonnet | no | 3+ files or new behavior |
| 3 | Team | Plan → build → test → review, plan approval | Opus plans, Sonnet builds | review | Data or schema changes, security, unclear requirements |
| 4 | Goliath | Parallel workflow, many agents | mixed | optional | Codebase-wide sweeps or migrations, only with an explicit yes |

- Escalate on evidence (a failed check, a scope surprise, more files than expected), never ahead of time.
- The router states its pick and the reason ("Tier 1: two files, spec exists"); override with `/route 3`.
- Cheap defaults live in settings: Sonnet default model, workflow size `small`, ultracode off, Codex only at Tier 3+.
- Before Tier 3 or 4, check remaining Claude and Codex usage; when low, offer a lower tier.

**Budget defaults for Claude Pro + ChatGPT Plus ($20 each):**

- Sonnet everywhere by default. Opus only for the architect at Tier 3; the manager and the HARD-tier coder and tester run on Sonnet. This replaces the old "coder and tester on Opus" rule.
- Tier 4 is off by default: Dynamic workflows stay enabled, but size `small` (under 5 agents) and only with an explicit yes. Ultracode and agent teams stay off.
- Codex reviews only at Tier 3 and before merging to `main`. Use the cheapest Codex model for scans.
- Two separate meters are an advantage: when Claude hits its 5-hour limit, Codex can continue from the same `AGENTS.md` and memory files, and vice versa.
- `/end-of-day` notes which tier each task used, so `/retro` can spot tasks that ran heavier than needed.

## Tool admission rules

The template holds a short roster of proven tools; new tools try out in a lab first. "Cutting edge" means the newest generally available features, adopted on purpose.

**To get in, a tool must:**

1. Fix a problem you have hit at least twice.
2. Be generally available. Experimental features stay in `library/lab/` and never ship in the template.
3. Replace something, or cost near-zero context (hooks).
4. Pass a two-week trial on one real project.
5. Have a one-paragraph README: what it replaces, and when to remove it.

**Caps:** `AGENTS.md` under 200 lines; about 10 skills, 5 agents, 4 hooks and 2 saved workflows in the template. Adding one at a cap means removing one.

**Staying current:** a monthly scheduled tooling watch reads the Claude Code and Codex changelogs and returns adopt / try in lab / ignore. `/retro` moves anything unused for 30 days back to the library.

## Work lanes beyond code

One template, five lanes. Each lane follows plan → make → check → you approve; only the checker changes. The David/Goliath tiers apply in every lane.

| Lane | Example work | Make | Check | Output |
| --- | --- | --- | --- | --- |
| Code | Apps, scripts, tools | Coder | Tests; Codex review at Tier 3 | Repo |
| Document | Proposals, SOPs, curriculum docs | Drafter | Rubric: audience, length, required parts, sourced facts | Doc or .docx |
| Research | Market checks, tool comparisons | `/deep-research` or researcher agent | Claims cross-checked, cited | Cited brief |
| Teaching | Lessons, activities, assessments | Lesson-builder | Objectives match activities and assessment; time adds up; reading level | Lesson pack |
| Decision | Business ideas, career moves | Analyst | Scored against your business criteria; ChatGPT red-team | One-page verdict |

`/new-project` asks for the main lane and writes that lane's definition of done into `AGENTS.md`. Each checker is a short rubric skill.

## Hooks on Windows

- Every hook is a Python script in one shared `scripts/hooks/` folder, called by both Claude's `settings.json` and Codex's config.
- Four hooks only: block edits to `.env` and secrets; block force-push; block a commit when tests fail; checkpoint memory before compaction.
- Hooks block with exit code 2 so the reason reaches Claude. A `SessionStart` self-check confirms Python and the hooks work and warns loudly if not.
- Use `pathlib`, no shell-specific logic, and a `.gitattributes` for line endings. Each hook has a `--selftest` flag.

## Target folder structure

Each component has one home. Shared material is tool-neutral, and Claude-only and Codex-only material sits in its own folder.

```
Claude-Projects-Templates/          (the repo)
  AGENTS.md                          rules for working on the template repo itself
  CLAUDE.md                          @AGENTS.md + Claude-only notes
  library/                           SINGLE source of truth
    skills/                          shared SKILL.md files (both tools)
    claude/                          packaged as a Claude plugin "josh-kit"
      .claude-plugin/plugin.json
      agents/   hooks/   workflows/
    codex/agents/*.toml              reviewer, worker
    tools/                           bitwarden-env-sync, account-switcher (unchanged)
    reference/                       skills-main, Alex (moved out of the template)
  project-template/
    AGENTS.md                        shared rules: build, test, gates, budget
    CLAUDE.md                        @AGENTS.md + Claude-only notes (~10 lines)
    .agents/skills/                  route, build, start-of-day, end-of-day,
                                     checkpoint, retro, audit-phase, markitdown,
                                     publish-to-github
    .claude/
      settings.json                  hooks, permissions, josh-kit + codex plugins
      skills/                        generated copy of .agents/skills (sync script)
    .codex/
      config.toml                    [agents] max_threads, skills path
      agents/reviewer.toml  worker.toml
    scripts/sync-skills.ps1          copies .agents/skills -> .claude/skills
    docs/HOW-IT-WORKS.md             replaces the 3 .txt docs
    project-context.md  project-memory.md  (+ archives)
```

Why a sync script instead of a symlink: symlinks on Windows need Developer Mode, and they break in some git checkouts. A `SessionStart` hook can run the script automatically, so you never think about it. If Phase 0 shows your Claude Code version already reads `.agents/skills/`, the copy and the script go away.

## Rollout: seven phases, each ending at your approval

Every phase ends with a **gate**: I show you the diff, and nothing merges to `main` until you say go. Phases 1–5 build the template. Phase 6 tests it on one real project before anything else changes.

**Phase 0: verify and prepare (about 30 min, read-only)**

- [ ] Tag the current state `v1` and create branch `overhaul` in Claude-Projects-Templates
- [ ] Check your Claude Code version and whether it reads `.agents/skills/` directly
- [x] ChatGPT Plus subscription active; Codex extension installed in VS Code
- [ ] Install the Codex CLI and confirm it signs in with the same account
- [ ] Turn on Dynamic workflows in `/config` if you're on Pro
- [ ] First Codex job: critique this plan from `docs/overhaul-plan.md`

* Gate: confirm the facts this plan depends on

**Phase 1: clean up and dedupe**

- [ ] Reconcile the drifted copies (root `.claude/commands/` vs `project-template/`); keep the newest behavior from each
- [ ] Move `reference/Skills/` out of the template into `library/reference/`
- [ ] Remove Cowork and `project-context-updater.html` references; settle on one archive rule (7-day)

* Gate: you review the diff

**Phase 2: shared foundation and the router**

- [ ] Write `AGENTS.md` from the current `CLAUDE.md` rules, plus the gates and Codex budget rules
- [ ] Cut `CLAUDE.md` to `@AGENTS.md` plus Claude-only notes
- [ ] Build `/route` first: the David/Goliath tiers and lane pick, with cheap defaults in `settings.json`
- [ ] Convert all six commands into skills in `.agents/skills/`; add `disable-model-invocation: true` to the ones with side effects
- [ ] Write `scripts/sync-skills.ps1` and a `SessionStart` hook that runs it

* Gate: test `/start-of-day` in both Claude and Codex

**Phase 3: build pipeline, lanes and workflows**

- [ ] Rename `/dev-team` to `/build`, mapped to tiers 1–3; preload skills into each agent; add a `scribe` agent
- [ ] Lane checkers: rubric skills for Document, Research, Teaching and Decision; `/new-project` asks for the lane
- [ ] Two saved workflows (Tier 4 only): `fanout-review` and `fix-until-green` (max 2 rounds with no progress)

* Gate: run each on a small sample task

**Phase 4: Codex integration**

- [ ] Install `codex-plugin-cc`; review gate left off
- [ ] `.codex/agents/reviewer.toml` (read-only) and `worker.toml`
- [ ] Wire `/build hard` to call `/codex:review` after the tester, with fallback to `manager` when Codex is out of quota

* Gate: one HARD task reviewed by both models

**Phase 5: guardrail hooks and the outer loop**

- [ ] Four Python hooks in `scripts/hooks/` with `--selftest`, shared by Claude and Codex, plus a `SessionStart` self-check
- [ ] `/retro` skill: proposes edits to `AGENTS.md` and skills, and prunes anything unused for 30 days
- [ ] Tool admission rules and caps in the library README; `library/lab/` for experimental tools
- [ ] Monthly scheduled tooling watch (Claude Code + Codex changelogs → adopt / lab / ignore)
- [ ] Package `library/claude/` as the `josh-kit` plugin; update `/sync-tools` for shared skills and Codex files

* Gate: you review everything as one PR

**Phase 6: pilot, then roll out**

- [ ] Pilot on a new sample project for a week: one Tier 1, one Tier 3 and one non-code task
- [ ] Fix what the pilot exposes; merge `overhaul` to `main`
- [ ] Existing projects stay untouched for now. Before merging to \`main\`, point their \`/sync-tools\` clone at \`--branch v1-legacy\` so they keep pulling the old library (backup: tag \`v1\`, branch \`v1-legacy\`, and \`Archive/Claude-Projects-Templates-v1-2026-12-13.zip\`)

## Decisions

| Question | Decision |
| --- | --- |
| Where the rebuild happens | VS Code with Claude Code (Plan mode per phase); chat holds the plan and big decisions |
| School computer, data ownership | Not a concern: repos and data are Josh's |
| Public repos | Make private as needed (quick fix, Phase 1) |
| Template philosophy | Focused, powerful, kept cutting edge, governed by the tool admission rules |
| Usage budget | Top concern: the right-size gate is the first step of every task |
| Experimental tools | Kept out of the template; trialled in `library/lab/` |
| Non-code work | Five lanes with their own checkers |
| Windows hooks | Python scripts, shared by Claude and Codex |
| Existing projects | Ignored for now; pilot on a new sample project |
| Teaching / student version | Ignored for now |
| OpenAI | Plus subscription live; Codex extension installed in VS Code. Claude plan: Pro ($20), so the budget defaults apply |

**Still open:**

1. Where the template repo lives: flatten the doubly nested `Claude-Projects-Templates` folder in Phase 1?
2. TikTok technique backlog: add an intake template that turns a video into a candidate skill for `library/lab/`?
3. Bitwarden secrets sync: the Oct 19 commit (`2150610`) ships it in every new project (`secrets/`, `Sync Bitwarden Secrets.bat`). Keep it in the template, or move it back to the library under the admission rules?

- [ ] Open questions answered; approve Phase 0

## Sources

- [Claude Code: Extend Claude Code (features overview)](https://code.claude.com/docs/en/features-overview.md)
- [Claude Code: Dynamic workflows](https://code.claude.com/docs/en/workflows.md)
- [Claude Code: Agent teams](https://code.claude.com/docs/en/agent-teams.md)
- [Claude Code changelog](https://code.claude.com/docs/en/changelog)
- [InfoWorld: Claude Code now accepts AGENTS.md](https://infoworld.com/article/4224410/claude-code-now-also-accepts-instructions-in-openais-agents-md-format.html)
- [oxbit PR #104: shared AGENTS.md, .agents/skills and MCP for Claude Code + Codex](https://github.com/yannelli/oxbit/pull/104)
- [OpenAI: Codex subagents](https://developers.openai.com/codex/subagents)
- [Codex CLI guide 2026 (skills paths)](https://blakecrosley.com/guides/codex)
- [Using Claude Code and Codex together (codex-plugin-cc)](https://vestra.ai/blogs/how-to-use-claude-code-and-codex-together)
- [Codex usage now shared with ChatGPT (Dec 2026)](https://www.betterclaw.io/blog/chatgpt-codex-shared-usage-limit)
- Your repo: `Claude-Projects-Templates` (local folder, read-only review, 13 Dec 2026). GitHub blocked automated reading, so the plan is based on the local copy.
