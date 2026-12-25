"""Check the template against the overhaul's acceptance list. Standard library and git only.

  python scripts/acceptance.py                       run every check that needs no AI session
  python scripts/acceptance.py --archive DIR --before REF
      after a real /end-of-day in project DIR: confirm that every memory line that
      existed at commit REF is still in a memory file or its archive

Works in temporary folders. Changes nothing in this repo. Uses committed files only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MEMORY = ("project-context.md", "project-memory.md", "project-context-archive.md", "project-memory-archive.md")
# /end-of-day replaces these on purpose, so their old text may go.
REPLACED = ("Last updated:", "Last commit:", "In progress:", "Branch:", "- [ ]")
RITUALS = ("start-of-day", "end-of-day", "checkpoint", "new-project", "dev-team", "sync-tools", "retro")
results: list[tuple[str, str]] = []


def run(*args, cwd: Path, ok: bool = True, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", **kw)
    if ok and r.returncode:
        raise AssertionError(f"{' '.join(map(str, args))}\n{r.stdout[-800:]}{r.stderr[-800:]}")
    return r


def git(cwd: Path, *args, ok: bool = True) -> str:
    return run("git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.autocrlf=false", *args, cwd=cwd, ok=ok).stdout


def build(repo: Path, *args) -> str:
    return run(sys.executable, repo / "scripts" / "build_template.py", *args, cwd=repo).stdout


def copy_of(ref: str, dest: Path) -> Path:
    git(REPO, "clone", "-q", "--no-hardlinks", "--no-checkout", REPO, dest)
    git(dest, "checkout", "-q", "--detach", git(REPO, "rev-parse", ref + "^{commit}").strip())
    return dest


def start_project(source: Path, dest: Path) -> Path:
    shutil.copytree(source, dest)
    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "init")
    return dest


def dirty(folder: Path) -> str:
    return git(folder, "status", "--porcelain")


def check(name):
    def wrap(fn):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            try:
                fn(Path(tmp).resolve())
                results.append(("PASS", name))
            except Exception as e:  # report every check, whatever breaks
                results.append(("FAIL", f"{name}\n       {type(e).__name__}: {e}"))
        print(*results[-1])
        return fn
    return wrap


def missing_lines(before: str, after: str) -> list[str]:
    """Non-blank lines of `before` that appear fewer times in `after`."""
    def count(text: str) -> Counter:
        return Counter(s for s in (line.strip() for line in text.splitlines()) if s)
    have = count(after)
    return [s for s, n in count(before).items() if have[s] < n and not s.startswith(REPLACED)]


def archive_check(folder: Path, ref: str) -> int:
    before = "\n".join(git(folder, "show", f"{ref}:{f}", ok=False) for f in MEMORY)
    after = "\n".join((folder / f).read_text(encoding="utf-8") for f in MEMORY if (folder / f).is_file())
    if not before.strip():
        print(f"FAIL no memory files found at {ref}")
        return 1
    lost = missing_lines(before, after)
    for s in lost[:20]:
        print("  missing:", s[:150].encode("ascii", "replace").decode())
    print("PASS every earlier memory line is still there" if not lost else
          f"FAIL {len(lost)} earlier line(s) are gone. Lines you completed or reworded can show up here; check each.")
    return 1 if lost else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archive", type=Path)
    ap.add_argument("--before", default="HEAD~1")
    args = ap.parse_args()
    if args.archive:
        return archive_check(args.archive.resolve(), args.before)
    if dirty(REPO):
        print("Note: uncommitted changes in this repo are not included in these checks.\n")

    @check("Rebuilding the template changes nothing")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        build(repo, "--check")
        build(repo)
        build(repo)
        assert not dirty(repo), dirty(repo)

    @check("Syncing a fresh project changes nothing, twice")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "p")
        for _i in range(2):
            build(repo, "--dest", p, "--apply")
            assert not dirty(p), dirty(p)

    @check("Edited files survive an upgrade, and unedited ones are updated")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "p")
        mine = {p / ".claude/skills/checkpoint/SKILL.md", p / ".claude/agents/tester.md",
                p / "scripts/hooks/guard_push.py", p / "AGENTS.md", p / ".claude/settings.json"}
        for f in mine:
            f.write_text(f.read_text(encoding="utf-8") + "\n# MINE\n", encoding="utf-8", newline="\n")
        for f in ("skills/checkpoint/SKILL.md", "skills/end-of-day/SKILL.md", "agents/dev-team/tester.md",
                  "agents/dev-team/coder.md", "hooks/guard_push.py", "hooks/guard_commit.py"):
            f = repo / "library" / f
            f.write_text(f.read_text(encoding="utf-8") + "\n# UPSTREAM\n", encoding="utf-8", newline="\n")
        build(repo, "--dest", p, "--apply")
        for f in mine:
            text = f.read_text(encoding="utf-8")
            assert "# MINE" in text and "# UPSTREAM" not in text, f
        for f in (".claude/skills/end-of-day/SKILL.md", ".claude/agents/coder.md", "scripts/hooks/guard_commit.py"):
            assert "# UPSTREAM" in (p / f).read_text(encoding="utf-8"), f

    @check("Guardrail self-tests pass from a project folder with spaces in its name")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "my project")
        for g in ("push", "secrets", "commit"):
            run(sys.executable, p / "scripts" / "hooks" / f"guard_{g}.py", "--selftest", cwd=p)
        assert not dirty(p), dirty(p)

    @check("Both hook settings files start the guardrails, and they block")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "my project")
        sub = p / "docs"  # a session can start in a subfolder
        def event(tool, data):
            return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": str(sub), "tool_input": data})
        push = event("Bash", {"command": "git push --force"})
        env = event("apply_patch", {"command": "*** Begin Patch\n*** Add File: .env\n+A=1\n*** End Patch"})
        safe = event("Bash", {"command": "git status"})
        def answers(argv, text, shell=False):
            r = subprocess.run(argv, input=text, cwd=sub, shell=shell, capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
            return '"deny"' in r.stdout
        def handlers(file):
            groups = json.loads((p / file).read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
            return [(g["matcher"], h) for g in groups for h in g["hooks"]]
        claude = [[h["command"], *(a.replace("${CLAUDE_PROJECT_DIR}", str(p)) for a in h["args"])]
                  for m, h in handlers(".claude/settings.json") if "Bash" in m]
        codex = [h["command"] for m, h in handlers(".codex/hooks.json") if "Bash" in m]
        patch = [h["command"] for m, h in handlers(".codex/hooks.json") if "apply_patch" in m]
        def scripts(file, tool):
            found = [name for m, h in handlers(file) if re.fullmatch(m, tool)
                     for name in re.findall(r"guard_\w+", json.dumps(h))]
            return sorted(found)
        every = ["guard_commit", "guard_push", "guard_secrets"]
        for tool in ("Bash", "PowerShell"):
            assert scripts(".claude/settings.json", tool) == every, tool
        for tool in ("Edit", "Write", "NotebookEdit"):
            assert scripts(".claude/settings.json", tool) == ["guard_secrets"], tool
        assert scripts(".codex/hooks.json", "Bash") == every
        assert scripts(".codex/hooks.json", "apply_patch") == ["guard_secrets"]
        for bad in (event("Bash", {"command": "echo A=1 > .env"}), event("Bash", {"command": "git commit -am x"})):
            assert sum(answers(c, bad) for c in claude) == 1 == sum(answers(c, bad, True) for c in codex)
        assert sum(answers(c, push) for c in claude) == 1 and not any(answers(c, safe) for c in claude)
        assert sum(answers(c, push, True) for c in codex) == 1 and not any(answers(c, safe, True) for c in codex)
        assert all(answers(c, env, True) for c in patch) and patch
        shutil.copytree(repo / "project-template", tmp / "no git")
        sub = tmp / "no git" / "docs"  # Codex, in a project that isn't a Git repository
        assert all(answers(c, env, True) for c in patch)

    @check("A project works with every Codex file removed")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "p")
        for d in (".codex", ".agents"):
            shutil.rmtree(p / d)
        for name in RITUALS:
            assert (p / ".claude" / "skills" / name / "SKILL.md").is_file(), name
        for g in ("push", "secrets", "commit"):
            run(sys.executable, p / "scripts" / "hooks" / f"guard_{g}.py", "--selftest", cwd=p)
        text = (p / ".claude/skills/dev-team/SKILL.md").read_text(encoding="utf-8")
        assert "Codex unavailable: Claude-only review" in text

    @check("Skills with side effects can't be started by Claude or Codex on their own")
    def _(tmp):
        for name in RITUALS:
            text = (REPO / "library" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            assert "\ndisable-model-invocation: true\n" in text.split("\n---\n")[0] + "\n", name
        for name in (*RITUALS, "publish-to-github"):  # the same rule for Codex, for those it gets
            if (REPO / "project-template/.agents/skills" / name).is_dir():
                text = (REPO / "project-template/.agents/skills" / name / "agents/openai.yaml").read_text(encoding="utf-8")
                assert "allow_implicit_invocation: false" in text, name

    @check("The template stays within its limits, and works on its own")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        p = start_project(repo / "project-template", tmp / "p")
        skills = {f.parent.name for d in (".claude", ".agents") for f in (p / d / "skills").glob("*/SKILL.md")}
        agents = list((p / ".claude/agents").glob("*.md"))
        hooks = [f for f in (p / "scripts/hooks").glob("*.py") if f.name != "hook_common.py"]
        lines = len((p / "AGENTS.md").read_text(encoding="utf-8").splitlines())
        assert len(skills) <= 10 and len(agents) <= 5 and len(hooks) <= 4 and lines < 200, (skills, agents, hooks, lines)
        links = [f for f in git(repo, "ls-files", "-s", "project-template").splitlines() if f.startswith(("120000", "160000"))]
        assert not links, links
        # only /sync-tools, and the guide's line about it, may mention the templates repo
        named = set(git(p, "grep", "-l", "Claude-Projects-Templates", ok=False).split())
        assert named <= {".claude/skills/sync-tools/SKILL.md", "docs/HOW-IT-WORKS.md"}, named

    @check("Everything older projects sync from is still in place")
    def _(tmp):
        old = git(REPO, "ls-tree", "-r", "--name-only", "v1", "library/agents", "library/commands",
                  "library/skills").split()
        now = set(git(REPO, "ls-tree", "-r", "--name-only", "HEAD", "library").split())
        gone = [f for f in old if f not in now]
        assert old and not gone, gone

    @check("An older project can be upgraded without losing its own files")
    def _(tmp):
        repo, legacy = copy_of("HEAD", tmp / "t"), copy_of("v1", tmp / "v1")
        p = start_project(legacy / "project-template", tmp / "p")
        own = {"project-memory.md": "# Mine\n", ".claude/agents/tester.md": "my tester\n",
               ".claude/commands/my-own.md": "my command\n", ".claude/skills/mine/SKILL.md": "my skill\n"}
        for f, text in own.items():
            (p / f).parent.mkdir(parents=True, exist_ok=True)
            (p / f).write_text(text, encoding="utf-8")
        build(repo, "--dest", p, "--apply")
        for f, text in own.items():
            assert (p / f).read_text(encoding="utf-8") == text, f
        for f in (".claude/skills/start-of-day/SKILL.md", ".agents/skills/start-of-day/SKILL.md",
                  "scripts/hooks/guard_push.py"):
            assert (p / f).is_file(), f
        build(repo, "--dest", p, "--apply", "--force", "dev-team")
        assert "You verify" in (p / ".claude/agents/tester.md").read_text(encoding="utf-8")

    @check("The old template can be restored exactly, keeping history")
    def _(tmp):
        repo = copy_of("HEAD", tmp / "t")
        v1 = git(REPO, "rev-parse", "v1^{commit}").strip()
        head = git(repo, "rev-parse", "HEAD").strip()
        git(repo, "switch", "-qc", "restore-v1")
        git(repo, "rm", "-r", "-q", ".")
        git(repo, "checkout", v1, "--", ".")
        git(repo, "commit", "-qm", "restore")
        assert not git(repo, "diff", "--stat", v1, "HEAD") and not dirty(repo)
        git(repo, "merge-base", "--is-ancestor", head, "HEAD")

    @check("The memory-archive check notices a lost entry")
    def _(tmp):
        before = "## Session A\n- one\n- same\n## Session B\n- same\nLast updated: 1\n"
        assert missing_lines(before, before.replace("Last updated: 1", "Last updated: 2")) == []
        assert missing_lines(before, "## Session B\n- same\n## Session A\n- one\n- same\n") == []
        assert missing_lines(before, "## Session A\n- one\n- same\n## Session B\n") == ["- same"]

    failed = sum(r == "FAIL" for r, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} passed")
    print("Still needs a person: a real /new-project, /end-of-day and /sync-tools session, and the guardrails "
          "blocking inside Claude Code and Codex on this computer.")
    return 1 if failed else 0


if __name__ == "__main__":
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        del os.environ[k]
    sys.exit(main())
