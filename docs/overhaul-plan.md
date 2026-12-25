# Project template overhaul plan

**Finished 24 Dec 2026.** All phases are on `main`. Kept as the record of what was decided and the known limits of the guardrails.

Revised 13 Dec 2026, after Phase 0. Replaces the first draft (in git history on `overhaul`, commit `a4722a1`). Built from [Codex's critique](overhaul-critique-codex.md), the [Phase 0 findings](phase-0-findings.md), and the 12 decisions Josh approved on 13 Dec.

## Summary

Make the template small, portable and usable from both Claude Code and Codex. Prove the foundation on a real pilot before building anything more. All work happens on the `overhaul` branch. `main` changes only when a phase gate is approved.

The five moves:

1. **Fix what's broken first.** The memory commit sweeps in unrelated staged changes; root and template commands have drifted apart; stale docs still describe Cowork.
2. **One shared rulebook.** `AGENTS.md` holds the rules. `CLAUDE.md` is `@AGENTS.md` plus a few Claude-only notes. Codex reads `AGENTS.md` directly.
3. **Skills stored once, generated twice.** Each skill lives in `library/skills/`. A Python script copies it into `.agents/skills/` (for Codex) and `.claude/skills/` (for Claude), and reports drift. Claude Code does not read `.agents/skills/`, as Phase 0 tested.
4. **A 3-level router.** Direct, Pair, High risk. Risk sets the level, not file count. When usage runs low, cut scope, never verification.
5. **Pilot early, harden after.** A two-week pilot comes right after the foundation. Hooks, Codex review and everything else are added only once they're tested or the pilot shows a need.

## What stays

- Memory files with 7-day archiving: `project-context.md`, `project-memory.md` and their archives.
- The dev-team pipeline: architect → coder → tester → manager, with a read-only tester and manager and one fix round.
- The `library/` → graduate → `project-template/` convention, and the `audit-phase` skill.
- Git safety in the rituals: no force-push, stop on conflicts, stop before pulling over uncommitted work.
- The old `library/agents/`, `library/commands/` and `library/skills/` folders on `main`. 15 existing projects pull from them through `/sync-tools`.

## Facts this plan relies on (verified in Phase 0)

| Fact | Consequence |
| --- | --- |
| Claude Code (2.1.346) reads `AGENTS.md` only when there's no `CLAUDE.md` | The template's `CLAUDE.md` must contain `@AGENTS.md` |
| Claude Code doesn't read `.agents/skills/`; Codex does | Generate both skill folders from `library/skills/` |
| Claude: `disable-model-invocation: true`. Codex: `agents/openai.yaml` with `allow_implicit_invocation: false`. Both tested and working. | Every side-effecting skill carries both |
| Claude hooks block with exit code 2. Codex hooks are stable, but on Windows exit 2 may not block, and a JSON deny may not stop `apply_patch` edits. | Test each guardrail in each tool before calling it enforced. Never claim a Codex hook blocks file edits. |
| PowerShell's default policy blocks npm `.ps1` launchers | Hooks call `python` directly. Docs say `claude.cmd` and `codex.cmd` for PowerShell. |
| `openai/codex-plugin-cc` exists (`/codex:review`, `adversarial-review`, `rescue`, `transfer`) and needs `codex` on the PATH | Phase 4 can use it. The Codex CLI is installed (0.177.4). |
| Dynamic workflows are off by default on Pro | They stay off; that's a lab item |
| The Codex allowance is tight (5-hour and weekly windows). The claim that it's "shared with ChatGPT" is unverified. | Codex only reviews High-risk work |

## Decisions (approved 13 Dec)

| # | Topic | Decision |
| --- | --- | --- |
| 1 | Codex review | It blocks shipping only for High-risk work, and only when Codex is available. Otherwise the Claude `manager` reviews and the report says "Codex unavailable, Claude-only review." |
| 2 | Models | Sonnet for the coder, tester and manager at every level. Opus only for the architect. |
| 3 | Fix rounds | One. There's no `fix-until-green`. After one failed fix, the task escalates to Josh, or to `/codex:rescue` once Phase 4 adds it. |
| 4 | Router | 3 levels (below). Risk overrides file count. Questions skip routing. |
| 5 | Memory | The main session is the only writer of the memory files. Subagents and Codex return summaries. Checkpoints are safe to re-run, and merges keep both sides' entries. |
| 6 | Shared skills | One copy in `library/skills/`. `scripts/build_template.py` generates both folders and marks the copies as generated. `--check` reports drift. Nothing re-copies at session start. |
| 7 | Hooks | Each guardrail is tested in both tools on Windows before the docs call it enforced. Start with the commit-scope fix and the `.env` block. |
| 8 | Existing projects | The old `library/` folders stay on `main`. No edits to the 15 projects. Migration is opt-in, later. |
| 9 | Pilot | Phase 3, two weeks, code and non-code tasks |
| 10 | Bitwarden sync | Out of the template, kept as opt-in in `library/tools/bitwarden-env-sync/` |
| 11 | Deferred | TikTok intake, scribe agent, work lanes, custom plugin, monthly tooling watch, auto-pruning. Listed in `library/lab/README.md`. |
| 12 | `start-of-day` | Keeps the stricter rule: stop before pulling if anything is uncommitted |

Earlier open questions are settled:
- **Flattening the nested folder:** safe, since no shortcuts or scripts use the path. It's a separate task, done any time outside the phases.
- **TikTok intake:** deferred (decision 11).
- **Bitwarden:** opt-in (decision 10).

Open questions:
- **OpenAI API key (raised in the Phase 3 pilot, 13 Dec):** Josh doesn't yet know whether he uses an OpenAI API key (pay-per-use) as well as Codex through ChatGPT. Should `/new-project` ask this? If a project does use one, how does the template handle an organization Admin key? OpenAI's Usage and Costs API needs one, and it should live only in `.env`. Until this is decided, the pilot dashboard shows API spend as marked sample data.

## The router: 3 levels

`AGENTS.md` holds this table. Every task states its level and why in one line ("Pair: new behavior in two files"). Override by naming a level.

| Level | What runs | Models | Codex | Use when |
| --- | --- | --- | --- | --- |
| Direct | One session: edit, then check | Current session | No | Small, understood, reversible work |
| Pair | Coder, then an independent tester | Sonnet | No | New behavior, or a meaningful change |
| High risk | Approved plan → architect → coder → tester → review | Opus architect, Sonnet for the rest | Reviews, if available | Data or schema changes, secrets or security, migrations, irreversible actions, unclear requirements |

- Risk decides the level. A one-line change to auth is High risk; 50 doc edits can be Direct.
- Escalate on evidence: a failed check or a scope surprise.
- When Claude or Codex usage is low: reduce scope or postpone. Never drop to a lower level's verification.
- Parallel subagents are an optional way to run any level, not a level of their own.

## How the loops fit

The concentric-loops diagram was missing from the first draft. This is it in words:

- **Build loop (inner, automatic):** coder → tester, with one fix round. Each level runs its own checks.
- **Task loop:** route → plan → build → review. Josh approves at two points: the plan (High risk only) and shipping.
- **Session loop:** `/start-of-day` → work → `/checkpoint` → `/end-of-day`. The main session writes memory.
- **System loop (outer):** the pilot log and a periodic `/retro`. Anything that goes wrong twice becomes a rule in `AGENTS.md`, or a lab candidate.

## Claude and Codex

| Job | Who |
| --- | --- |
| Routing, planning, building, memory rituals | Claude (Sonnet, with Opus only as architect) |
| Independent review of High-risk work | Codex (`/codex:review` from Phase 4; manual `codex.cmd review` during the pilot) |
| Stuck after one fix round | Josh, or `/codex:rescue` from Phase 4 |
| Continuing when Claude's limit hits | Codex, reading the same `AGENTS.md` and memory files. It doesn't write memory; it leaves a summary for the next Claude session. |

The plugin's automatic review gate stays **off**, because it can loop and use up the allowance.

## Target structure

```
Claude-Projects-Templates/
  AGENTS.md  CLAUDE.md               rules for working on this repo
  scripts/build_template.py          generates template skill folders; --check for drift
  library/
    agents/  commands/  skills/      kept for legacy /sync-tools (do not remove)
    skills/<name>/SKILL.md           canonical skills (+ agents/openai.yaml where needed)
    tools/                           bitwarden-env-sync, claude-account-switcher (opt-in)
    reference/                       skills-main, Alex (moved out of the template)
    lab/README.md                    deferred candidates
  project-template/
    AGENTS.md                        shared rules: router, gates, testing, memory, budget
    CLAUDE.md                        @AGENTS.md + Claude-only notes
    .agents/skills/                  GENERATED (Codex)
    .claude/skills/                  GENERATED (Claude)
    .claude/agents/                  architect, coder, tester, manager
    .claude/settings.json            hooks (Phase 4)
    .codex/config.toml               hooks (Phase 4)
    scripts/hooks/*.py               guardrails (Phase 4)
    Tools/                           capture_pages (unchanged)
    docs/HOW-IT-WORKS.md             replaces the 3 .txt docs
    project-context.md  project-memory.md  (+ archives)
```

The skills `start-of-day`, `end-of-day`, `checkpoint`, `new-project`, `dev-team`, `sync-tools` and `retro` replace the template's `.claude/commands/`. The old command files stay in `library/commands/` for existing projects.

## Rollout

Every phase ends at a gate: Josh reviews the diff and the gate's checks, and nothing merges to `main` without a yes.

### Phase 0: Verify (done)

See [phase-0-findings.md](phase-0-findings.md):
- backups verified
- both tools tested
- docs claims checked
- CLIs updated and signed in
- `overhaul` branch created

### Phase 1: Clean

- [x] **Commit-scope fix.** Change `git commit -m ...` to `git commit -m ... -- <files>` wherever the memory rituals commit: the `end-of-day`, `checkpoint` and `new-project` copies in root `.claude/commands/`, `project-template/.claude/commands/` and `library/commands/`.
- [x] **Reconcile drift.**
  - Root `.claude/commands/` gets the template versions.
  - The stricter uncommitted-work check moves from root `start-of-day` into the template version.
  - Root and template copies end up identical.
- [x] **Remove stale material.**
  - Cowork and `project-context-updater.html` references in `new-project.md` and `docs/Daily-Workflow.txt`.
  - Any 20-entry archive rule. 7-day archiving is the only rule.
- [x] **Slim the template.**
  - Move `project-template/reference/` to `library/reference/`.
  - Remove `project-template/secrets/` and `Sync Bitwarden Secrets.bat`. They already live in `library/tools/bitwarden-env-sync/`.
- [x] **Docs.** Merge the 3 `.txt` docs into `project-template/docs/HOW-IT-WORKS.md`. Update the README.
- [ ] **Stale clone.** Ask before deleting or pulling `Documents/GitHub/Claude-Projects-Templates`, which is 6 commits behind.

**Gate checks** (all passed 13 Dec; `library/lab/README.md` also added):
- No `git commit -m` without `--` remains in the rituals (grep).
- In a test repo with an unrelated staged file, `/checkpoint` commits only the memory files.
- `diff -r` shows root and template commands identical.
- The `library/agents|commands|skills` folders are untouched apart from the commit-scope fix.

### Phase 2: Foundation

- [x] **Shared rules.**
  - Write `project-template/AGENTS.md` (under 200 lines) from the current `CLAUDE.md` rules, plus the router, gates, testing conventions, memory single-writer rule, Codex budget rules, and a project privacy line (whether external research and cross-provider review are allowed).
  - Cut `CLAUDE.md` to `@AGENTS.md` plus Claude-only notes.
  - Do the same at the repo root.
- [x] **Canonical skills.** Convert the commands into skills in `library/skills/`.
  - The side-effecting skills (`end-of-day`, `checkpoint`, `new-project`, `sync-tools`, `dev-team`) get `disable-model-invocation: true` and `agents/openai.yaml` with `allow_implicit_invocation: false`.
- [x] **Dev-team updates.**
  - Sonnet for coder, tester and manager. Remove the "Opus on HARD" rule.
  - Rename the sizes to Direct, Pair and High risk.
  - One fix round.
- [x] **Generator.** Write `scripts/build_template.py` (Python, pathlib, LF endings).
  - It reads a manifest listing which library skills ship.
  - It writes both skill folders, adding a `<!-- generated from library/skills/<name>: edit there -->` line after the frontmatter.
  - `--check` exits non-zero on drift.
- [x] **New `sync-tools` skill** for new-layout projects. It pulls `library/skills/` into both folders, never overwrites customized files without asking, and running it twice changes nothing.
- [x] Add `.gitattributes` for line endings.

**Gate checks** (all passed 13 Dec: Claude and Codex discovery and explicit invocation in a project copied from the template; generator twice = no change; `--check` catches a hand edit; sync keeps local edits unless forced):
- Repeat the Phase 0 discovery tests on a project made from the template: Claude (`claude.cmd -p`) and Codex (`codex.cmd exec`) each see `AGENTS.md` and the skills, and neither auto-invokes the side-effecting skills.
- `build_template.py` run twice leaves a clean `git status`, and `--check` passes.
- A legacy project's `/sync-tools` still lists components.

### Phase 3: Pilot (closed 24 Dec 2026)

Josh closed this gate on 24 Dec and approved Phase 4. The baseline comparison was waived, because the "before" rows were never filled in. So the pilot does not show that the new process is faster or cheaper.

- [x] Create a fresh sample project from the template with `/new-project`. Project: "Eye in the Sky" dashboard, `Documents\Claude Projects\eye-in-the-sky` (folder copied 13 Dec; plan in its `docs/plan.md`).
- [x] Run at least one Direct, one Pair and one High-risk task, plus one non-code task (a document or research brief).
- [x] Log each task in the baseline table in `phase-0-findings.md` (P1–P11; P10 and P11 have gaps).
- [x] Run Codex review by hand (`codex.cmd review`) on the High-risk task, and record what only Codex caught (4 bugs, see P7 and P8).
- [x] Note friction and turn repeated friction into fixes (notes in `phase-0-findings.md`; fixes are in Phase 4).

**Gate checks:**
- The pilot log is compared with the baseline.
- Josh decides what Phase 4 hardens and which lab items have earned a trial.

### Phase 4: Harden (closed 24 Dec 2026)

- [x] **Guardrail hooks** in `scripts/hooks/`: Python, with a `--selftest` flag, called as `python scripts/hooks/<name>.py` from both `.claude/settings.json` and `.codex/config.toml`.
  - Block edits to `.env` and secrets.
  - Block force-push.
  - Block commits that include unrelated staged files, or that fail the project's verify command.
  - Each hook defines its behavior when Python is missing, when there's no test suite, and when the project is docs-only.
  - Use the JSON deny form for Codex. Document the `apply_patch` gap rather than hiding it.
- [x] **Codex plugin.**
  - Install `codex-plugin-cc` with the review gate left off.
  - Wire High-risk work to `/codex:review` after the tester, falling back to `manager` with a note when Codex is unavailable.
  - Add `.codex/agents/reviewer.toml` (read-only).
- [x] **Upgrade and restore.**
  - Write an opt-in migration guide for the 15 legacy projects.
  - Write a restore procedure from tag `v1` and branch `v1-legacy`.
  - Test that customized files survive an upgrade.

**Gate checks:**
- Each hook's self-test passes.
- Each block is demonstrated live in Claude and in Codex on Windows, with the result recorded.
- One High-risk task is reviewed by both models.

**Result, 24 Dec 2026:** merged to `main` (PR 2) with Josh's approval. Tested on Linux and Windows. Real Claude Code sessions blocked a force-push, a `.env` write and a folder delete on Windows, and Josh approved the hooks in Codex on Windows, where they blocked a command.

- Built: three guardrails in `library/hooks/`, switched on by `.claude/settings.json` and `.codex/hooks.json`; the Codex review step in `/dev-team`; the reviewer agent; `docs/upgrade-and-restore.md`; `scripts/acceptance.py`.
- Different from the plan: `/dev-team` runs `codex review` itself, because the plugin blocks Claude from starting `/codex:review`. Codex hooks are in `hooks.json`, not `config.toml`. The reviewer agent is read-only by instruction, because Codex ignores a sandbox setting in agent files.
- Review: three Claude fix rounds, then a Codex review that found three more serious gaps. A fourth round closed them but caused new ones, and a fifth fixed those, checked by comparing old and new decisions on 3,451 sample commands. A second Codex review found three more gaps; a last round fixed two of them. Josh agreed that later finds are listed below instead, unless they are worse than having no guardrails. Josh approved each extra round.
- Known limits, not fixed:
  - `git clean -x` deletes ignored files, including `.env`, and isn't blocked.
  - Two heredocs on one line, an indented `"@` inside a PowerShell here-string, and some quoted Windows paths in a commit message can block a harmless command.
  - A command with one unclosed quote and about 40,000 escaped quotes is slow enough to time out, and then it isn't checked.
  - `git --work-tree=<folder>` isn't followed: paths are judged from the folder the command runs in.
  - Inside a `secrets` folder that isn't in a Git repo, a session that starts there can change its files.
  - After a command enters a `secrets` folder, the guard doesn't notice it leaving through `popd`, `cd -` or the end of `( )`, so a later write in the same command can be blocked. Run the write as its own command.
  - From inside a `secrets` folder, `> $null`, `> "$LOG"` and similar can be blocked.
  - Links into a `secrets` folder under another name, wildcards in the folder's name (`sec*/`), and a separate repo inside it aren't recognized.
  - If one command changes a file and also commits it, the project check runs before the change. Commit in a separate command.
  - A folder can still lose a `.env` through `find -delete` or a script. Folders that tools rebuild, such as `dist` and `node_modules`, can be deleted even if they hold one.
  - `rm -r` on a path longer than the system allows, or in a folder this user can't open, makes the secrets guard fail with a warning, and then nothing in that command is checked.
  - In PowerShell, `Remove-Item a,b -Recurse`, `config\* -Recurse` and `-Path:config -Recurse` aren't recognized, and `-Force` alone is treated like `-Recurse`.
  - Deleting `bin`, `.svelte-kit` or `.vercel` is blocked if a `.env` is inside. `git add -f` with `-n` or `-u` is judged like a plain `git add -f`.
  - Deleting many very large folders in one command can time out, and then it isn't checked.
  - `.env.example.local` counts as a secret file.

### Phase 5: Expand (closed 24 Dec 2026)

- [x] `/retro` proposes edits and removals. It never prunes automatically. It ships in the template, for Claude only.
- [x] Caps: `AGENTS.md` under 200 lines, about 10 skills, 5 agents and 4 hooks in the template. Adding one at a cap means removing one. `scripts/acceptance.py` checks this. With `/retro` the template has 10 skills, so the next one has to replace one.
- [x] Promote items from `library/lab/README.md` only when the pilot or later use shows the need. Reviewed on 24 Dec: nothing in the lab has met its own test yet (a problem hit at least twice, then a two-week trial), so nothing was promoted.

## Acceptance checklist for the whole overhaul

"Script" means `scripts/acceptance.py`.

- [x] A fresh project works without access to the template repo. (Script)
- [x] Claude and Codex both find the intended instructions and skills. (Real sessions on Windows. Codex lists only `audit-phase` and `markitdown`; it loads `start-of-day` and `publish-to-github` when asked by name.)
- [x] Side-effecting skills need explicit invocation in both tools. (Script. One exception: Claude can start `publish-to-github` itself, because `/new-project` uses it. It asks before creating anything.)
- [x] A failed verification blocks an automated commit, tested in both tools on Windows. (Real sessions)
- [x] Unrelated staged changes stay untouched. (The commit guardrail blocks a commit that would take them; its self-test covers this.)
- [x] Memory archiving keeps every entry. (A real `/end-of-day` on Windows, checked with the script)
- [x] Running sync or the generator twice produces no new changes. (Script)
- [x] Customized files survive an upgrade. (Script)
- [x] A project works without Codex or the optional plugins. (Script)
- [x] The previous template version can be restored. (Script)
- [x] The 15 legacy projects' `/sync-tools` still works. (A project made from `v1` listed everything on `main`. None of the 15 real projects was synced.)

## Backups

- Tag `v1` and branch `v1-legacy` (both on GitHub, at `2150610`)
- `Archive/Claude-Projects-Templates-v1-2026-12-13.zip` (720 files)
