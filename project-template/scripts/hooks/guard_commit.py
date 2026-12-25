# Generated from library/hooks/guard_commit.py by scripts/build_template.py. Edit the library copy.
"""Guardrail: a commit names its files, and the project's check passes first.

Self-test: python scripts/hooks/guard_commit.py --selftest

The check is set in scripts/project-check.json:
    {"command": ["python", "verify.py"], "timeout_seconds": 300}
An empty command means there is nothing to run (a documents-only project): the
commit goes ahead with a note. The check runs on the files as they are in the
folder, not on a separate copy of the commit.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hook_common import bash, event_folder, git, git_commands, holds_secret, is_forced_add, is_powershell, is_secret, is_secret_from, resolve, run_guard, tool_input, untracked_secret  # noqa: E402

CONFIG = Path("scripts") / "project-check.json"
MAX_TIMEOUT = 540  # below the 600 s hook timeout, so this guard answers first
MEMORY_FILES = {"project-context.md", "project-memory.md", "project-context-archive.md",
                "project-memory-archive.md", "codex-handoff.md"}
LONG_WITH_VALUE = {"--message", "--file", "--author", "--date", "--template", "--reuse-message",
                   "--reedit-message", "--fixup", "--squash", "--trailer", "--cleanup", "--pathspec-from-file"}
SHORT_WITH_VALUE = "mFCct"
IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
EVERYTHING = {":/", "*", ":", ":/*"}


def parse(args: list[str]) -> dict:
    out = {"paths": [], "all": False, "include": False, "dry_run": False}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            out["paths"] += args[i + 1:]
            break
        if a == ">":
            i += 2
            continue
        if a.startswith("--"):
            if a in LONG_WITH_VALUE:
                if a == "--pathspec-from-file":
                    out["include"] = True  # the list can't be read here
                i += 1
            elif a == "--all":
                out["all"] = True
            elif a == "--include":
                out["include"] = True
            elif a == "--dry-run":
                out["dry_run"] = True
        elif a.startswith("-") and len(a) > 1:
            for k, ch in enumerate(a[1:], start=1):
                if ch in SHORT_WITH_VALUE:
                    if k == len(a) - 1:
                        i += 1
                    break
                if ch in "uS":  # optional value, attached
                    break
                out["all"] |= ch == "a"
                out["include"] |= ch == "i"
        else:
            out["paths"].append(a)
        i += 1
    return out


def staged(folder: Path) -> list[str]:
    """Staged files, leaving out a .env that is being removed from Git: that commit is the fix."""
    def names(*extra: str) -> list[str]:
        return [p for p in (git(folder, "diff", "--cached", "--name-only", "-z", *extra) or "").split("\0") if p]
    removed = {p for p in names("--no-renames", "--diff-filter=D") if is_secret(p)}
    return [p for p in names("--no-renames") if p not in removed]


def add_paths(args: list[str], folder: Path) -> list[str]:
    """Full paths that one git add takes. Bare -A and -u take the whole repo."""
    paths = [a for a in args if not a.startswith("-")]
    broad = any(a in ("--all", "--update") or re.match(r"^-[a-zA-Z]*[Au]", a) for a in args)
    return [a if a in EVERYTHING else str(resolve(a, folder)) for a in paths] or ([":/"] if broad else [])


def whole_repo(path: str, top: Path, folder: Path) -> bool:
    if path in EVERYTHING:
        return True
    want, root = real(resolve(path, folder)), real(top)
    return root == want or root.startswith(want.rstrip(os.sep) + os.sep)


def real(path) -> str:
    return os.path.normcase(os.path.realpath(path))


def secret_in_commit(commit: dict, added: list[str], folder: Path, top: Path, forced: list[str] = []) -> str | None:
    """A secret file this commit would save, looking inside named folders too."""
    named = [p for p in commit["paths"] if is_secret_from(p, folder, top, folder)
             and (not resolve(p, folder).is_dir() or holds_secret(resolve(p, folder), only_addable=True))]
    if named:
        return named[0]
    in_index = [] if commit["paths"] and not commit["include"] else staged(folder)
    places = [str(resolve(p, folder)) for p in commit["paths"] if p not in EVERYTHING] + added
    if commit["all"]:  # -a takes every changed file Git already tracks
        places.append(":/")
    found = []
    if forced:  # git add -f also takes ignored files, which git status doesn't list
        taken = untracked_secret(top, from_top(forced, top))
        if taken and (not commit["paths"] or commit["include"] or covered(taken, commit["paths"], top, folder)):
            return taken
    if places:
        listing = git(top, "status", "--porcelain", "-z", "-uall", "--no-renames", "--", *from_top(places, top)) or ""
        for entry in listing.split("\0"):
            state, path = entry[:2], entry[3:]
            if path and "D" not in state and (state != "??" or covered(path, added, top, folder)):
                found.append(path)
    return next((p for p in in_index + found if is_secret(p)), None)


def from_top(paths: list[str], top: Path) -> list[str]:
    return [os.path.relpath(real(p), real(top)) if p not in EVERYTHING else "." for p in paths]


def covered(path: str, names: list[str], top: Path, folder: Path) -> bool:
    """True if a repo-relative path is one of the named files, or inside a named folder."""
    full = os.path.normcase(os.path.join(os.path.realpath(top), os.path.normpath(path)))
    for n in names:
        if n in EVERYTHING:
            return True
        want = real(resolve(n, folder))
        if full == want or full.startswith(want + os.sep):
            return True
    return False


def scope_problem(commit: dict, added: list[str], folder: Path, top: Path) -> str | None:
    fix = 'Name the files this task changed: git commit -m "..." -- <files>'
    if commit["all"]:
        return f"git commit -a takes every changed file. {fix}"
    if any(whole_repo(p, top, folder) for p in commit["paths"]):
        return f"That commit names the whole folder. {fix}"
    if commit["paths"] and not commit["include"]:
        return None
    before = staged(folder)
    if any(whole_repo(a, top, folder) for a in added):
        return f"git add for the whole folder, then a commit with no file list, takes everything. {fix}"
    extra = [p for p in before if not covered(p, added + commit["paths"], top, folder)]
    if extra:
        shown = ", ".join(extra[:5]) + (f" and {len(extra) - 5} more" if len(extra) > 5 else "")
        return f"These files are already staged and this commit doesn't name them: {shown}. {fix}"
    return None


def load_check(top: Path) -> tuple[list[str], int]:
    path = top / CONFIG
    if not path.is_file():
        return [], 0
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    command, seconds = data.get("command", []), data.get("timeout_seconds", 300)
    if not isinstance(command, list) or not all(isinstance(c, str) and c for c in command):
        raise ValueError('"command" must be a list of words, such as ["python", "verify.py"]')
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        raise ValueError('"timeout_seconds" must be a number above 0')
    return command, min(int(seconds) or 1, MAX_TIMEOUT)


def run_check(top: Path) -> tuple[str, str] | None:
    """None when the check passed, else ("deny" or "note", text)."""
    try:
        command, seconds = load_check(top)
    except (ValueError, OSError, AttributeError) as e:
        return "deny", f"Commit blocked: {CONFIG.as_posix()} can't be read ({e}). Fix it, then commit."
    if not command:
        return "note", (f"No project check is set in {CONFIG.as_posix()}, so this commit was not verified.")
    shown = " ".join(command)
    # A path such as .venv/bin/python is relative to the project. which() finds npm.cmd on Windows.
    exe = str(top / command[0]) if re.search(r"[\\/]", command[0]) else shutil.which(command[0]) or command[0]
    with tempfile.TemporaryFile() as out:  # a file, so a child that keeps running can't hang us
        try:
            r = subprocess.run([exe, *command[1:]], cwd=top, stdin=subprocess.DEVNULL, stdout=out,
                               stderr=subprocess.STDOUT, timeout=seconds)
        except subprocess.TimeoutExpired:
            return "deny", f"Commit blocked: the project check ({shown}) didn't finish in {seconds} seconds."
        except OSError as e:
            return "deny", f"Commit blocked: the project check ({shown}) couldn't start: {e}"
        if r.returncode == 0:
            return None
        size = out.seek(0, os.SEEK_END)
        out.seek(max(0, size - 1500))
        tail = out.read().decode("utf-8", "replace").strip()
    return "deny", f"Commit blocked: the project check ({shown}) failed with code {r.returncode}.\n{tail}"


def decide(event: dict):
    command = tool_input(event).get("command")
    if not command:
        return None
    added: list[str] = []
    forced: list[str] = []
    note = None
    checked: dict[Path, tuple[str, str] | None] = {}
    for sub, args, folder in git_commands(command, event_folder(event), is_powershell(event)):
        if sub in ("add", "stage", "rm", "mv"):
            added += add_paths(args, folder)
            if is_forced_add(sub, args):
                forced += add_paths(args, folder)
            continue
        if sub != "commit":
            continue
        commit = parse(args)
        top_text = git(folder, "rev-parse", "--show-toplevel")
        if commit["dry_run"] or not top_text:
            continue  # nothing is committed, or git itself will refuse
        top = Path(top_text.strip())
        secret = secret_in_commit(commit, added, folder, top, forced)
        if secret:
            return "deny", f"Commit blocked: {secret} holds secrets and must not reach GitHub."
        git_dir = Path((git(folder, "rev-parse", "--absolute-git-dir") or "").strip())
        special = any((git_dir / n).exists() for n in IN_PROGRESS)
        first = git(folder, "rev-parse", "--verify", "-q", "HEAD") is None
        if not special and not first:
            problem = scope_problem(commit, added, folder, top)
            if problem:
                return "deny", "Commit blocked. " + problem
        if commit["paths"] and not commit["include"] and all(
                real(resolve(p, folder)) in {real(top / m) for m in MEMORY_FILES} for p in commit["paths"]):
            continue  # saving memory must work even while the project is broken
        if top not in checked:
            checked[top] = run_check(top)
        if checked[top]:
            if checked[top][0] == "deny":
                return checked[top]
            note = checked[top]
    return note


def selftest() -> int:
    failures = total = 0
    env_backup = dict(os.environ)
    for k in list(os.environ):
        if k.startswith("GIT_"):
            del os.environ[k]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve() / "my repo"
            repo.mkdir()

            def run(*a: str) -> None:
                subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                                "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)

            def check(label: str, command, expected: str | None, contains: str = "") -> None:
                nonlocal failures, total
                total += 1
                result = decide(bash(command, str(repo)))
                got = result[0] if result else None
                if got != expected or contains not in (result[1] if result else ""):
                    failures += 1
                    print(f"FAIL {label}: expected {expected} {contains!r}, got {result}")

            def config(value) -> None:
                (repo / "scripts").mkdir(exist_ok=True)
                (repo / CONFIG).write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

            ok = {"command": [sys.executable, "-c", "raise SystemExit(0)"]}
            bad = {"command": [sys.executable, "-c", "print('2 tests failed'); raise SystemExit(3)"]}
            run("init", "-q")
            for name in ("a.txt", "b.txt", "project-memory.md"):
                (repo / name).write_text("1\n", encoding="utf-8")
            run("add", ".")
            check("first commit, no check set", "git commit -m x", "note")
            run("commit", "-qm", "init")
            for name in ("a.txt", "b.txt", "project-memory.md"):
                (repo / name).write_text("2\n", encoding="utf-8")
            check("not a repo", f'git -C "{tmp}" commit -m x', None)
            check("no check set", "git commit -m x -- a.txt", "note", "not verified")
            config({"command": []})
            check("documents only", "git commit -m x -- a.txt", "note")
            config(ok)
            check("check passes", "git commit -m x -- a.txt", None)
            run("add", "b.txt")
            check("unrelated staged, files named", "git commit -m x -- a.txt", None)
            check("unrelated staged, no names", "git commit -m x", "deny", "b.txt")
            check("add then commit", "git add a.txt && git commit -m x", "deny", "b.txt")
            check("names all staged", "git add b.txt && git commit -m x", None)
            check("include", "git commit -i -m x -- a.txt", "deny", "b.txt")
            check("commit -a", "git commit -am x", "deny", "-a")
            check("commit --all", "git commit --all -m x", "deny")
            check("whole folder", "git commit -m x -- .", "deny")
            check("add everything", "git add -A && git commit -m x", "deny")
            check("add -Av", "git add -Av && git commit -m x", "deny", "takes everything")
            check("PowerShell .\\", "git add .\\ ; git commit -m x -- .\\", "deny", "whole folder")
            check("PowerShell add only", "git add .\\ ; git commit -m x", "deny", "takes everything")
            check("PowerShell add only, no space", "git add .\\; git commit -m x", "deny", "takes everything")
            check("git rev-parse", "git commit -m x -- $(git rev-parse --show-toplevel)", "deny", "whole folder")
            check("git rev-parse, spaced", "git commit -m x -- $( git rev-parse --show-toplevel )", "deny", "whole folder")
            check("backtick pwd", 'git commit -m x -- "`pwd`"', "deny", "whole folder")
            check("tilde plus", "git commit -m x -- ~+", "deny", "whole folder")
            check("command inside backticks", "echo `git commit -am x`", "deny", "-a")
            check("full path of the repo", f'git commit -m x -- "{repo}"', "deny", "whole folder")
            check("$PWD", 'git commit -m x -- "$PWD"', "deny", "whole folder")
            check("timeout", "timeout 60 git commit -am x", "deny", "-a")
            check("trailing backslash", f'Set-Location "{repo}\\"; git commit -am x', "deny", "-a")
            check("unknown variable folder", 'cd "$SOMEWHERE" && git commit -am x', "deny", "-a")
            check("message with substitution", 'git commit -m "$(date)" -- a.txt', None)
            (repo / "sub").mkdir()
            check("parent folder", "cd sub && git commit -m x -- ..", "deny", "whole folder")
            check("one folder", "cd sub && git commit -m x -- .", None)
            check("add . in a repo with nothing else", "git add . ; git commit -m x", "deny")
            check("message mentions -a", "git commit -m '-a --all' -- a.txt", None)
            check("message flag joined", "git commit -m'-a' -- a.txt", None)
            check("dry run", "git commit --dry-run", None)
            check("amend with other files staged", "git commit --amend --no-edit", "deny")
            check("from another folder", f'cd "{tmp}" && git -C "{repo}" commit -m x', "deny", "b.txt")
            check("nested shell", "bash -c 'git commit -m x'", "deny")
            check("another work tree", f'git --work-tree="{tmp}" commit -am x', "deny", "-a")
            check("another work tree, two words", f'git --git-dir .git --work-tree "{tmp}" commit -am x', "deny", "-a")
            check("only a mention", "echo git commit -a", None)
            check("secret file", "git commit -m x -- .env", "deny", "secrets")
            (repo / "src" / "secrets").mkdir(parents=True)
            (repo / "src" / "secrets" / "key.json").write_text("{}", encoding="utf-8")
            (repo / "lib" / "secrets").mkdir(parents=True)
            (repo / "lib" / "secrets" / "store.ts").write_text("x", encoding="utf-8")
            check("code in a secrets folder", "git add lib/secrets && git commit -m x -- lib/secrets", None)
            check("data in a secrets folder", "git commit -m x -- src/secrets", "deny", "secrets")
            check("secret inside a named folder", "git add src && git commit -m x -- src", "deny", "key.json")
            check("untracked secret not added", "git commit -m x -- src a.txt", None)
            (repo / ".env").write_text("A=1\n", encoding="utf-8")
            run("reset", "-q")
            run("add", "-f", ".env")
            check("staged .env", "git commit -m x", "deny", "secrets")
            run("commit", "-qm", "oops", "--", ".env")
            (repo / "conf").mkdir()
            (repo / "conf" / ".env").write_text("A=1\n", encoding="utf-8")
            (repo / "conf" / "c.txt").write_text("1\n", encoding="utf-8")
            (repo / ".git" / "info" / "exclude").write_text("conf/.env\n", encoding="utf-8")
            check("ignored .env in a forced folder", "git add -f conf && git commit -m x -- conf", "deny", "conf/.env")
            check("ignored .env, no names", "git add -f conf && git commit -m x", "deny", "conf/.env")
            check("ignored .env, not forced", "git add conf && git commit -m x -- conf", None)
            check("forced folder, other file committed", "git add -f conf && git commit -m x -- conf/c.txt", None)
            run("rm", "-q", "--cached", ".env")
            check("untracking .env", 'git commit -m "Stop tracking .env"', None)
            run("commit", "-qm", "stop tracking")
            config(bad)
            check("check fails", "git commit -m x -- a.txt", "deny", "2 tests failed")
            check("memory files skip the check", "git add project-memory.md\n"
                  'git commit -m "Checkpoint" -- project-memory.md', None)
            check("memory plus code runs it", "git commit -m x -- project-memory.md a.txt", "deny")
            check("same name in a subfolder runs it", "git commit -m x -- sub/project-memory.md", "deny")
            config({"command": [sys.executable, "-c", "import time; time.sleep(30)"], "timeout_seconds": 1})
            check("check hangs", "git commit -m x -- a.txt", "deny", "didn't finish")
            config({"command": ["no-such-program-here"]})
            check("check can't start", "git commit -m x -- a.txt", "deny", "couldn't start")
            config("{not json")
            check("broken settings", "git commit -m x -- a.txt", "deny", "can't be read")
            config({"command": "python verify.py"})
            check("command is not a list", "git commit -m x -- a.txt", "deny", "list of words")
            config(ok)
            (repo / ".git" / "MERGE_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
            check("finishing a merge", "git commit --no-edit", None)
            check("finishing a merge with -a", "git commit -a --no-edit", None)
            run("add", "-f", ".env")
            (repo / ".git" / "MERGE_HEAD").unlink()
            run("commit", "-qm", "tracked .env", "--", ".env")
            (repo / ".git" / "MERGE_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
            check("merge, tracked .env unchanged", "git commit -a --no-edit", None)
            (repo / ".env").write_text("A=2\n", encoding="utf-8")
            check("merge with -a takes a changed .env", "git commit -a --no-edit", "deny", ".env")
            check("merge without -a leaves it", "git commit --no-edit", None)
    finally:
        os.environ.clear()
        os.environ.update(env_backup)
    print(f"guard_commit: {total - failures} of {total} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run_guard(decide, selftest))
