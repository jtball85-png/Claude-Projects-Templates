---
name: dev-team
description: Run a task through the architect → coder → tester → manager pipeline at the level the task's risk calls for. Usage: /dev-team [direct|pair|high] [spec:<path or section>] <task>. Best for new behavior and risky changes; skip it for small, understood edits.
disable-model-invocation: true
---

<!-- Generated from library/skills/dev-team by scripts/build_template.py. Edit the library copy, then rerun the script. -->

# Dev Team: plan, implement, verify, review

Task: $ARGUMENTS

If no task was given, ask for one and wait.

## 0. Pick the level

Take `direct`, `pair` or `high` from the arguments. The old names still work: `easy` = direct, `medium` = pair, `hard` = high. If no level is given, pick one using the router in AGENTS.md and state it with a one-line reason before starting ("Pair: new behavior in two files").

- **Direct:** do it in this session, plus its own verify check. Stop here.
- **Pair:** coder → tester.
- **High risk:** plan → **Josh approves the plan** → coder → tester → manager.

Risk decides the level, not file count. Data or schema changes, secrets or security, migrations, irreversible actions and unclear requirements are High risk even when the change is one line.

**Spec:** if the arguments name a `spec:` (or the task is a step of an existing build-order doc that already designs it), the spec is the plan: skip the architect. At High risk, still show the spec section being built and get approval.

Models: the architect runs on Opus. The coder, tester and manager run on Sonnet at every level (their agent files set this; don't override it).

Every prompt to a subagent must be self-contained: the goal, the spec text or its exact location, relevant file:line pointers, what has been ruled out, and the AGENTS.md rules that bite for this task.

## 1. Architect (only when no spec exists)

Delegate the task to the `architect` subagent.

- **Pair:** show the plan to Josh in a few lines and continue. Don't wait.
- **High risk:** show the plan and wait for approval before any code is written.

## 2. Coder

Delegate the plan (or spec) to the `coder` subagent.

## 3. Tester

Delegate to the `tester` subagent to verify the coder's change independently: read the diff, run the verify scripts, and look for undisclosed bugs, not just confirm the report.

## 4. Manager (High risk only, or when the tester reports something ambiguous)

Delegate the original task, the plan or spec, the coder's diff, and the tester's report to the `manager` subagent for review.

## 5. Fix loop (one round)

- If the reviewer (manager for High risk, tester for Pair) reports the work is done: tell Josh in a couple of sentences and stop.
- If it leaves fix notes and this is the **first** time through: delegate the notes to the `coder`, then repeat the tester (and the manager, for High risk) once.
- If notes remain after that one fix round: stop and show Josh the unresolved notes. Do not send a second fix round.

## 6. Ship

Josh approves shipping. Commit only after the required checks passed, and commit only the files this task changed (`git commit -m "..." -- <files>`).

---

Do not skip the steps the level requires, even if the change looks obviously correct. That judgment call is exactly what this workflow exists to check. When usage is low, cut scope or postpone; never drop to a lower level's checks.
