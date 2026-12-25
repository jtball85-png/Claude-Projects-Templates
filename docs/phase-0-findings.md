# Phase 0 findings: verify and prepare

13 Dec 2026. Read-only checks for [overhaul-plan.md](overhaul-plan.md), following Codex's review in [overhaul-critique-codex.md](overhaul-critique-codex.md). Tests ran in a throwaway folder in the scratchpad (since deleted) and used both Claude Code versions installed on this computer, plus the Codex CLI bundled with the VS Code extension.

## The three findings that change the plan

1. **Claude Code does not read `.agents/skills/`.** Neither version found a skill placed there. Both found the same skill in `.claude/skills/`, and the Claude Code docs list only `.claude/skills/`. So shared skills need a generated copy in `.claude/skills/`; the plan's sync step stays.
2. **Codex reads `AGENTS.md` and `.agents/skills/` without any setup.** `allow_implicit_invocation: false` hid a skill from Codex's skill list. Claude's `disable-model-invocation: true` does the same in Claude. The two settings behave the same way but are configured differently, so each side-effecting skill needs both: the frontmatter key for Claude and `agents/openai.yaml` for Codex.
3. **Hook blocking on Windows is not reliable in Codex.** The docs say exit code 2 blocks. An open Codex issue says that on Windows, exit 2 doesn't block because hooks run under `pwsh -Command`. Blocking with a JSON `permissionDecision: "deny"` works there, but another issue says the deny doesn't stop `apply_patch` edits. Claude Code documents exit 2 as blocking, with recent fixes for PowerShell hooks. **Every guardrail hook must be tested in each tool before the plan says it "enforces" anything.**

## Fact table

| Plan claim | Result | Evidence |
| --- | --- | --- |
| Backups: tag `v1`, branch `v1-legacy`, zip | **Verified** | Tag `v1` is on GitHub and on this computer. Branch `v1-legacy` is on both. Both point at `2150610`. `Archive/Claude-Projects-Templates-v1-2026-12-13.zip` holds 720 files. |
| Claude Code reads `AGENTS.md` natively from v2.1.277, only when there's no `CLAUDE.md` | **Verified (docs), partly tested** | The [memory docs](https://code.claude.com/docs/en/memory) and the [changelog](https://code.claude.com/docs/en/changelog) confirm it. A `/config` setting called "Project instructions" can also load both files (`claude-md-and-agents-md`). CLI 2.1.235 ignored a lone `AGENTS.md`, as expected. In a normal folder, 2.1.346 read a lone `AGENTS.md`, and skipped it once a `CLAUDE.md` was added. So the template's `CLAUDE.md` must import it with `@AGENTS.md`. (2.1.346 ignores all project instructions in a temp folder.) |
| A `CLAUDE.md` containing `@AGENTS.md` imports it | **Verified** | CLI 2.1.235 quoted text from both files. 2.1.346 loads `CLAUDE.md` in the real `project-template/` folder. The import also works on old versions, so it's the safe choice. |
| Claude Code reads `.agents/skills/` | **Wrong** | Not found by 2.1.235 or 2.1.346. A control skill in `.claude/skills/` was found by both. |
| `disable-model-invocation: true` stops Claude invoking a skill on its own | **Verified** | In 2.1.346 the skill was hidden. Asked for the code only that skill holds, the model answered "UNKNOWN". |
| Codex reads `AGENTS.md` and `.agents/skills/` | **Verified** | `codex exec` (0.177.4) quoted the `AGENTS.md` test word and listed the `.agents/skills/` skill. |
| Codex `allow_implicit_invocation: false` | **Verified** | The skill was left out of Codex's skill list. |
| Codex supports hooks, shared Python scripts | **Verified with caveats** | `codex features list` shows `hooks` as stable and turned on. Windows blocking issues are described in finding 3 ([Codex hooks docs](https://developers.openai.com/codex/hooks), [issue #48183](https://github.com/openai/codex/issues/48183), [issue #27833](https://github.com/openai/codex/issues/27833)). |
| Claude hooks block with exit 2 | **Verified (docs)** | [Hooks reference](https://code.claude.com/docs/en/hooks). Any exit code other than 0 or 2 doesn't block. On Windows without Git Bash, a hook that crashes or times out *can* block. |
| `codex-plugin-cc` exists with `/codex:review`, `adversarial-review`, `rescue`, `transfer` | **Verified** | [openai/codex-plugin-cc](https://github.com/openai/codex-plugin-cc). Install with `/plugin marketplace add openai/codex-plugin-cc`, then `/plugin install codex@openai-codex`. It needs a local Codex CLI and Node 18.18 or later. `/codex:transfer` was added in v1.0.5. |
| Plugins install from a git address | **Verified** | Same mechanism as the plugin above: `/plugin marketplace add <owner/repo>`. |
| Dynamic workflows are off by default on Pro, and turned on in `/config` | **Verified** | [Workflows docs](https://code.claude.com/docs/en/workflows) and the settings reference. On Pro the default size is `small` from v2.1.271. |
| ChatGPT and Codex share one Plus allowance (since December) | **Unverified** | The [OpenAI Help Center](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) describes 5-hour and weekly Codex windows. No official source for "shared with ChatGPT since December" was found; the claim comes from a blog. Treat Codex budget as tight either way. |
| Codex CLI needs installing | **Partly wrong** | The VS Code extension bundles `codex.exe` (0.177.4), already signed in with ChatGPT, but it isn't on the PATH. The plugin expects `codex` on the PATH, so a global install (`npm i -g @openai/codex`) is still needed for Phase 4. |

## Environment

| Item | Value |
| --- | --- |
| Claude Code CLI on the PATH | Was 2.1.235. Updated to **2.1.346** on 13 Dec, so it now matches the extension. |
| Claude Code in the VS Code extension | 2.1.346 (older versions 2.1.334 and 2.1.341 are still installed) |
| Codex | Extension `openai.chatgpt` 26.1209, bundled CLI 0.177.4, signed in |
| Python | 3.14.3 (a real install, not the Store stub) |
| Claude sign-in | Renewed 13 Dec. It expires 12 Jan 2027. |
| PowerShell execution policy | Every level is `Undefined`, so Windows uses its default (Restricted) and blocks npm's `claude.ps1` and `codex.ps1`. Use `claude.cmd` and `codex.cmd`, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. No Group Policy sets it, so that change would stick. **For the overhaul:** hooks must call `python` directly, never a `.ps1` or a bare npm command, because Codex runs hooks under `pwsh -Command`. |
| Settings warning | One allow rule in `~/.claude/settings.json` (a `grep` rule for the food-fasting-tracker project) has a wildcard that also approves extra options. Worth tightening. |

## Bugs found

1. **The memory commit can include unrelated staged changes.** `end-of-day`, `checkpoint` and `new-project` run `git add <files>`, then a plain `git commit`. Anything you had already staged goes into that commit too. This is in both the root and template copies, for example [project-template/.claude/commands/end-of-day.md:123-124](../project-template/.claude/commands/end-of-day.md). Fix: `git commit -m "..." -- <files>`. Same fix in each place.
2. **The concentric-loops diagram is missing** from the overhaul plan; there's only a placeholder.
3. **A stale second clone of the template** sits at `Documents/GitHub/Claude-Projects-Templates`, 6 commits behind (last commit 18 Aug). Delete it or pull it, so nobody edits the wrong copy.

## Drift list (for Phase 1)

| Pair | State | Action |
| --- | --- | --- |
| Root `.claude/commands/{checkpoint,end-of-day,new-project,start-of-day}.md` vs the `project-template/` copies | All 4 differ. The template copies are newer (23 Sep vs 8 Sep) and include everything in the root copies, with one exception below. | Keep the template versions. One rule exists only in root: **root `start-of-day` stops before pulling if there's any uncommitted work. The template version stops only when the pull refuses.** Decide which rule to keep. |
| `library/commands/` vs template commands | `checkpoint.md` and `sync-tools.md` are identical | none |
| `library/agents/dev-team/` vs `project-template/.claude/agents/` | Same 4 agents. The library also has a `README.md`. | none |
| `library/skills/` vs `project-template/.claude/skills/` | Same, except `remove-ai-marks` is in the library only | Correct: not yet promoted to the template |

## Compatibility list: existing projects

15 projects have `/sync-tools`, and **every one** relies on the default branch having `library/agents/`, `library/commands/` and `library/skills/`:

- **Claude Projects:** Business Idea Generator, Class-Helper, Craps, Finance-Class, Josh Ball Art, Master Management Tool, Solo DND, VACE VC CLass Comparison, Character Sheet 5E, GC PM APP, food-fasting-tracker APP
- **GitHub:** Job-Funnel, Rosie-Spanish-Class, master-business-finance-program
- **School:** MGT498 Strategic-Management

4 of them have the current `sync-tools.md`. The other 11 have older wording but depend on the same folders.

**Implication:** keep `library/agents/`, `library/commands/` and `library/skills/` on `main` until these projects migrate, or add the new layout next to them. Don't edit 15 projects' `/sync-tools` to point at `v1-legacy`.

**Flattening the nested folder:** no shortcuts or scripts point at `Claude-Projects-Templates/Claude-Projects-Templates`. Only VS Code's recent-folders list does. Flattening is safe whenever you choose.

## Acceptance checklist for the whole overhaul (adopted from Codex)

- [ ] A fresh project works without access to the template repo.
- [ ] Claude and Codex both find the intended instructions and skills.
- [ ] Side-effecting skills need explicit invocation in both tools.
- [ ] A failed verification blocks an automated commit, tested in both tools on Windows.
- [ ] Unrelated staged changes stay untouched.
- [ ] Memory archiving keeps every entry.
- [ ] Running sync twice produces no new changes.
- [ ] Customized files survive an upgrade.
- [ ] A project works without Codex or the optional plugins.
- [ ] The previous template version can be restored.
- [ ] The 15 existing projects' `/sync-tools` still works.

## Usage baseline (fill in during your next real tasks, on the current template)

| Task | Type | Time | Agent calls | First-pass checks passed? | Times you stepped in | Usage seen (Claude / Codex %) | Defects only Codex found |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Small code fix |  |  |  |  |  | n/a |
| 2 | Medium code task |  |  |  |  |  | n/a |
| 3 | Non-code document |  |  |  |  |  | n/a |

Repeat the same three task types during the pilot to compare.

### Pilot log: Eye in the Sky (Phase 3)

The baseline rows above were never filled in, so these can't be compared with them yet. Times are PST. "Stepped in" counts Josh's decisions and hands-on actions; push approvals aren't counted.

| Task | Type | Time | Agent calls | First-pass checks passed? | Times you stepped in | Usage seen (Claude / Codex %) | Defects only Codex found |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 (Gate 1) | Direct: `/new-project`, `## Gates` section, GitHub repo | ~8 min (13 Dec 16:38–16:46) | 0 | Yes. Gate 1 tester: 6/6 pass, 3 minor doc notes, 2 fixed in one round | 2 (pasted the setup answers, confirmed the draft) | Not recorded (VS Code has no status line) / 0 | n/a |
| P2 (Gate 1) | Pair: `capture/README.md` via `/dev-team pair` | ~2 min (17:05–17:07) | 2 (coder, tester) | Yes, 5/5 | 1 (picked the task) | Not recorded / 0 | n/a |
| P3 (Gate 1) | Non-code: `docs/data-sources.md` research brief (VS Code + terminal capture) | ~34 min (16:46–17:20), mostly waiting on Josh's actions | 1 (Gate 1 tester, shared with P1) | Yes (same tester pass) | 4 (reloaded VS Code, "write it now", ran the terminal session, confirmed done) | 7% 5-hour, 10% weekly at 17:18 / 0 | n/a |
| P4 (Gate 2) | Pair: dashboard skeleton on sample data (`serve.py`, `collect.py`, `index.html`, `verify.py`), architect skipped (spec existed) | ~19 min (14 Dec 16:12–16:31) | 6 (coder, tester, coder fix, tester re-test, coder port fix, tester port re-test) | No. Tester left fix notes, fixed in one round; then a port bug (silent bind to a busy port on Windows) surfaced only when the page was opened in a browser | 3 (approved the gate, "open in a browser", approved an extra fix round beyond the one-round rule) | Not recoverable / 0 | n/a (no Codex review at Pair) |
| P5 (Gate 2 extra) | Pair: Claude vs Codex UI design competition, merged into `index.html` | ~52 min (15 Dec 13:57–14:49) | 1 tester (Claude's designs, judging and merge ran in the main session); Codex run 4 times (2 designs, judging, review) | No. Codex review: 7 issues (2 high). Tester: all claims pass, 3 minor edge cases. All fixed in one round | 2 (asked for the competition, asked for the design gallery) | Not recoverable / 0% → 17% 5-hour, 0% → 3% weekly (13:59–14:16) | 6 of 7: stale data looking fresh after a render failure (high), frozen "last reading" age, misaligned weekly bars, queue below the fold at 1400×900, forecast chips missing "by reset", uncommitted >10 shown by colour only. The tester also caught the false "All clear" |
| P6 (Gate 3) | Pair: live local data (git, context and memory files, `gh` PRs, last test run, Codex usage), architect skipped (spec existed) | ~83 min (15 Dec 14:59–16:22), of which ~66 min waiting on Josh; ~13 min of agent run time | 4 (coder, tester, coder fix, tester re-test) | Yes. Tester PASS 53/53 with 5 minor findings; Josh chose a fix round for 4 of them; re-test PASS 58/58 plus real-tool checks (`gh` missing, bad token, changed Codex format, detached and empty repos) | 2 ("gate 3 go", "tackle small issues and check the not-checked items") | Not recoverable / 0 (no Codex runs) | n/a (no Codex review at Pair) |
| P7 (Gate 4) | High risk: live Claude data and agent tracking (`statusline.py`, `hooks/event_log.py`, project hooks, the user-level `statusLine` key, panels 1, 3 and 4) | ~60 min to the end of the Codex review (16 Dec 13:44–14:44), of which ~20 min waiting on Josh and ~8 min lost to an interrupted session; ~25 min of agent run time. Live checks afterward, 15:23–15:37, overlapping P9 | 7 (architect, coder, tester, manager, coder fix, tester re-test, manager re-review), plus one architect run that was interrupted and resumed | No. Tester PASS 8/8, then the manager left one fix note (clocks of crashed sessions never stopped), fixed in one round, re-test 6/6. Codex then found 4 more bugs (see P8) | 7 (started `/dev-team`, asked about the stalled architect, approved the plan, approved the global settings change, approved the Codex review, approved the server restart, checked the page and asked for the terminal checks) | Not recorded (status line not installed yet) / 0% → 1% 5-hour, 3% → 3% weekly, ~117k tokens (14:44, under a minute) | 4 of 4: an ended session shown as active (P1), a subagent's model replacing the main session's, old prompt and agents restored on resume, unsafe appends during the log trim |
| P8 (Gate 4 fixes) | Pair: the 4 Codex findings, architect skipped (the findings were the spec) | ~13 min (15:04–15:17); ~12.5 min of agent run time | 2 (coder, tester) | Yes. All 4 fixes confirmed against the old code, 145 tests. 3 minor findings logged, not fixed | 1 (approved the task) | 12% 5-hour, 2% weekly at 15:28 (account-wide, 5-hour window opened ~15:00; also covers the Gate 4 live checks) / 0 | n/a (no Codex review at Pair) |
| P9 (port change) | Pair: make 8766 the default port, architect skipped (one-line spec written in the main session) | ~4 min (15:32–15:36), all but ~30 s agent run time | 2 (coder, tester) | Yes, 5/5, 146 tests | 1 (started the task) | Not recorded (VS Code) / 0 | n/a (no Codex review at Pair) |
| P10 (Gate 5) | Pair: `/checkpoint` and `/start-of-day` write `.eye/status.json` | Not recorded here (17 Dec; the transcripts are on Josh's computer) | At least 2 (coder, tester) | Yes. Tester PASS; one follow-up fix (move to the git root) was checked by `verify.py`, 152 of 152, but not re-tested. Josh's live check passed 22 Dec | Not recorded | Not recorded | n/a (no Codex review at Pair) |
| P11 (Gate 6) | Pair, then High risk for the security changes: all-projects page (eye-in-the-sky PR #33) | Opened 22 Dec, merged 24 Dec; working time not recorded | Not recorded | No. A second fix round was approved for the narrow-window layout. Final: 181 of 181 on Linux and on Windows | Not recorded | Not recorded | n/a (Codex unavailable: Claude-only review) |

Friction seen in Gate 1:
- `/dev-team` with only a level (`pair`) and no task stops to ask for a task.
- Settings changes don't reach a running VS Code session until the window is reloaded.
- The VS Code extension has no status line, so usage % can't be logged from VS Code.
- In the session that adds or removes hooks, every tool call shows a hook error until the window is reloaded.

How these rows were filled: from the session transcripts in `~/.claude/projects/<project>/*.jsonl` (prompt and agent-call timestamps, every `Agent` call, every `codex.cmd exec`) and Codex rollouts in `~/.codex/sessions` (`rate_limits` per event), not from memory. Push and commit approvals aren't counted as stepping in. Claude usage % can't be recovered: the VS Code extension has no status line and the transcripts don't record rate limits.

Friction seen in Gates 2–3:
- Subagent reports under-disclose changed tests: in Gate 3 the coder disclosed one renamed test, and the tester found two more whose expected values changed. The independent test pass caught it, as intended.
- Agent call counts and timings aren't logged anywhere automatically; they had to be dug out of transcripts after the fact. Claude usage % isn't logged at all from VS Code. Gate 4's event log and status line snapshots should fix both, for terminal sessions at least.
- Browser-only bugs (Gate 2's port clash) slip past unit tests; the Gate 3 tester's headless-Edge screenshot step caught nothing new but is now part of the check.
- Headless Edge screenshots only work from PowerShell, not Git Bash.

Friction seen in Gate 4:
- The tester and manager both passed code with 4 real bugs that Codex then found. One was visible in the tester's own output (panel 1 said Sonnet while the main session was Opus), but it wasn't flagged. Tester prompts should ask it to compare displayed values with what is actually true.
- At High risk, the Codex review came after the one fix round was used, so its findings needed a separate Pair task (P8). Running Codex before the manager would let one round cover both.
- The architect stopped when the Claude Code session ended, and nothing restarted it until Josh asked about it.
- Claude can't start `/dev-team` itself; Josh has to type it.
- The coder overstated its tests in P8: 2 of the 3 trim tests pass on the old code too. The tester caught it.
- The new project hooks took effect in the running VS Code session without a window reload, unlike in Gate 1.
- Claude usage % is now recorded, but only while a terminal session is open. P7 and P9 ran in VS Code, so they still have none. The Claude account also changed between P7 and P8, so P8's reading says nothing about P7.

## Decisions for the gate (all 12 approved 13 Dec; see the revised overhaul plan)

| Question | Recommendation |
| --- | --- |
| Codex review: required, or skipped when Codex runs out? | It blocks shipping only for high-risk work, and only when Codex is available. Otherwise Claude's manager reviews and the report says so. |
| Models | Sonnet for all coding and the manager. Opus only for the architect. |
| Fix rounds | One. Drop `fix-until-green`. |
| Router | 3 levels: Direct, Pair, High risk. Risk counts for more than file count. Questions need no routing. When usage is low, cut scope, not verification. |
| Memory files | The main session is the only writer. Workers return summaries. |
| Shared skills | One copy in `library/skills/`, generated into `.agents/skills/` (Codex) and `.claude/skills/` (Claude), with a header marking each copy as generated and a read-only drift check. No auto-sync at session start. |
| Hooks | Write each guardrail once, test it in each tool on Windows, and only then call it enforced. Start with the commit-scope fix and the `.env` block. |
| Existing projects | Keep the old `library/` folders on `main`. Don't edit the projects. |
| Pilot | Moves to Phase 3. Two weeks: code and non-code tasks. |
| Bitwarden sync | Back to `library/tools/` as opt-in |
| TikTok intake, scribe agent, lanes, custom plugin, monthly tooling watch, 30-day pruning | Defer. One `library/lab/README.md` holds the candidate list. |
| Root `start-of-day` uncommitted-work rule | Keep the stricter root rule: stop before pulling if anything is uncommitted. |

## Revised rollout

| Phase | Deliverable |
| --- | --- |
| 0. Verify | This document |
| 1. Clean | Fix the commit-scope bug. Reconcile the drift. Remove stale docs and Cowork references. Move `reference/` and Bitwarden out of the template. Keep the old `library/` layout. |
| 2. Foundation | `AGENTS.md` plus a `CLAUDE.md` that imports it. Canonical skills in `library/`, generated into both skill folders, with a drift check. The 3-level router in `AGENTS.md`. |
| 3. Pilot | A fresh project for two weeks, with code and non-code tasks, logged against the baseline. |
| 4. Harden | Hooks tested in both tools. The Codex plugin and review at high risk. Upgrade checks and a restore procedure. |
| 5. Expand | Only what the pilot showed a need for. |

## Still to do in Phase 0

- [x] Test a lone `AGENTS.md` with Claude Code 2.1.346 in a normal, non-temp folder: read when alone, skipped next to a `CLAUDE.md`.
- [x] Create branch `overhaul` and commit the plan, the critique and these findings.
- [x] Update the `claude` CLI to match the extension: now 2.1.346 (`npm i -g @anthropic-ai/claude-code@2.1.346`).
- [x] Renew the Claude sign-in. Done 13 Dec; it now lasts until 12 Jan 2027. In PowerShell this needs `claude.cmd auth login` (see Environment).
- [x] Install the Codex CLI on the PATH: `codex-cli 0.177.4`, already signed in with ChatGPT (it shares the extension's login).

Sources: [Claude Code memory docs](https://code.claude.com/docs/en/memory) · [Claude Code changelog](https://code.claude.com/docs/en/changelog) · [Claude Code skills](https://code.claude.com/docs/en/skills) · [Claude Code hooks](https://code.claude.com/docs/en/hooks) · [Claude Code workflows](https://code.claude.com/docs/en/workflows) · [Codex hooks](https://developers.openai.com/codex/hooks) · [Codex issue #48183](https://github.com/openai/codex/issues/48183) · [Codex issue #27833](https://github.com/openai/codex/issues/27833) · [openai/codex-plugin-cc](https://github.com/openai/codex-plugin-cc) · [OpenAI Help: Codex with your ChatGPT plan](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)
