# Codex critique of the overhaul plan

13 Dec 2026. Codex's review of [overhaul-plan.md](overhaul-plan.md), saved as received. [phase-0-findings.md](phase-0-findings.md) checks its claims.

## Verdict

Approve the direction, but revise the plan before implementation. The shared rulebook, deduplication, cross-model review and verification guardrails are worthwhile. The plan tries to build too much infrastructure before proving that the foundation works. Cut roughly 40% of the initial scope.

## 1. Biggest risks

| Priority | Risk | Recommendation |
| --- | --- | --- |
| Critical | Existing projects could break when the library changes | Establish backward compatibility before restructuring `library/`. |
| Critical | Hooks promise stronger enforcement than the design demonstrates | Test actual enforcement independently in both tools. |
| Critical | Cross-model review is mandatory and optional simultaneously | Define exactly when shipping is blocked. |
| High | Automatic synchronization could overwrite customizations | Generate copies deliberately and detect drift. |
| High | Budget-based routing could downgrade risky tasks | Separate task risk from available budget. |
| High | Multiple agents could corrupt shared memory | Establish a single writer and conflict policy. |
| Medium | Too many features ship before the pilot | Move the pilot immediately after the shared foundation. |

- **Existing projects aren't isolated.** `/sync-tools` clones the default branch and expects `library/agents/`, `library/skills/` and `library/commands/`. The proposed structure removes two of them. Preserve the old interface through a transition period. `v1` and `v1-legacy` already exist: verify them instead of recreating them.
- **Hooks are oversold.** Define what happens with no test suite, a missing Python or a crashing hook, previously staged changes, files changing after tests pass, commits from another app, and documentation-only projects. `end-of-day` stages memory files and then runs a plain `git commit`, which can include unrelated staged changes. Fix that before automating further.
- **Shared skills aren't fully interchangeable.** Claude uses `disable-model-invocation: true`. Codex uses `agents/openai.yaml` with `allow_implicit_invocation: false`. Keep shared instructions, allow small tool-specific config files, and test both explicit and unintended automatic invocation.

## 2. Internal contradictions

- Two models must agree before shipping, vs. Claude's manager replaces Codex when quota runs out.
- Opus handles HARD implementation, vs. Sonnet handles it.
- Opus remains the manager, vs. Sonnet becomes the manager.
- One fix round maximum, vs. `fix-until-green`.
- Four hooks only, vs. extra startup-check and sync hooks.
- About 10 skills, vs. nine listed plus four lane checkers plus converted commands.
- Two-week admission trial, vs. one-week pilot.
- Phase 0 is read-only, vs. creating branches, installing software and changing config.
- Existing projects stay untouched, vs. modifying their sync commands.
- `library/` is the single source of truth, vs. a sync script that copies between two template folders without defining how the library populates them.
- The concentric-loops diagram is missing; there's only a placeholder.

## 3. What's missing

- **A source-of-truth strategy.** Edit only in `library/`, generate the template from a manifest, mark generated copies, provide a read-only drift check, and preserve downstream customizations. Avoid silently rewriting files at every session start.
- **A definition of done for the overhaul:** a fresh project works offline from the template; both tools discover the intended instructions; side-effecting skills need explicit invocation in both; a failed verification blocks an automated commit; unrelated staged changes stay untouched; memory archiving keeps every entry; syncing twice changes nothing; customized files survive an upgrade; a project works without Codex or optional plugins; the previous version can be restored.
- **Memory ownership.** The primary session is the sole writer. Workers return summaries. Checkpoints are safe to repeat, and simultaneous updates never silently drop entries.
- **Budget measurement.** Before and after: time, agent calls, usage where observable, first-pass verification, human interventions, defects found only by Codex.
- **Privacy and portability.** Data ownership doesn't settle device-management limits, external AI processing, student information or cross-provider sharing. Add a project-level setting for whether external research, cross-provider review and cloud processing are permitted.

## 4. What's overbuilt

Keep: shared `AGENTS.md`, 7-day memory archiving, the dev-team pipeline, independent Codex review (pilot it), and Windows guardrails (test them).

Simplify: the five-tier router. Defer: the scribe agent, the custom plugin, the monthly tooling watch and TikTok intake. Start the five lanes as reusable checklists. Move dynamic workflows to the lab. Drop `fix-until-green` initially. Replace automatic 30-day pruning with recommendations: frequency of use is a poor measure of value.

## 5. Simplify the router

| Level | Execution | Trigger |
| --- | --- | --- |
| Direct | One session and verification | Small, understood, reversible work |
| Pair | Implementer and independent tester | New behavior or meaningful changes |
| High risk | Approved plan, implementation, testing, independent review | Sensitive data, migrations, irreversible changes, major uncertainty |

Questions need no routing. Parallel execution is an option within a level. Risk overrides file count. When usage is low, reduce scope or postpone. Keep the required verification level.

## 6. Restructured rollout

0 Verify → 1 Clean → 2 Foundation → 3 Pilot (two weeks, fresh project) → 4 Harden → 5 Expand. The pilot moves forward so the architecture is proven before most of it is built.

## 7. Open questions

- **Flatten the nested repo?** Yes, eventually, after confirming that no scripts, shortcuts or workspaces depend on the path.
- **TikTok intake?** Defer. A `library/lab/README.md` candidate list is enough.
- **Bitwarden sync?** Move it back to the library as opt-in.

## Bottom line

Build a small, portable template with optional capabilities. Fix the duplication, establish shared instructions, make verification dependable, and measure whether Codex review improves results. Approve the read-only part of Phase 0 now. Revise the rest before implementation.
