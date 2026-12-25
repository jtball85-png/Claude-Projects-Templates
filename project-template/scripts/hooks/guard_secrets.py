# Generated from library/hooks/guard_secrets.py by scripts/build_template.py. Edit the library copy.
"""Guardrail: block edits to .env files and secrets folders, and deleting a folder that holds one.

Self-test: python scripts/hooks/guard_secrets.py --selftest
Reading is not covered. .env.example, .env.sample and .env.template stay editable,
and so do code and notes inside a secrets folder.
"""
from __future__ import annotations

import glob
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hook_common import bash, check_cases, event_folder, git, git_call, holds_secret, is_forced_add, is_powershell, is_secret, is_secret_from, program, resolve, run_guard, secret_below, simple_commands, tool_input, untracked_secret  # noqa: E402

# Every argument of these is written or removed.
WRITES_ALL = {"tee", "rm", "del", "erase", "touch", "truncate", "shred", "mv", "move", "ren", "rename",
              "set-content", "sc", "add-content", "ac", "clear-content", "clc", "out-file", "tee-object",
              "remove-item", "ri", "new-item", "ni", "move-item", "mi", "rename-item", "rni", "unlink"}
# Only the last argument (or -Destination) is written.
WRITES_LAST = {"cp", "copy", "copy-item", "cpi", "install", "ln"}
VALUE_FLAGS = {"-value", "-inputobject", "-itemtype", "-encoding"}
DELETES = {"rm", "remove-item", "ri", "rd", "rmdir", "del", "erase"}
PATCH_FILE = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", re.M)


def written_paths(words: list[str]) -> list[str]:
    paths = [words[i + 1] for i, w in enumerate(words[:-1]) if w == ">"]
    if ">" in words:
        words = words[:words.index(">")]
    if not words:
        return paths
    name, args = program(words[0]), words[1:]
    plain = [a for i, a in enumerate(args)
             if not a.startswith("-") and not (i and args[i - 1].lower() in VALUE_FLAGS)]
    if name in WRITES_ALL:
        paths += plain
    elif name in WRITES_LAST:
        for i, a in enumerate(args[:-1]):
            if a.lower() in ("-destination", "-t"):
                paths.append(args[i + 1])
        paths += plain[-1:]
    elif name in ("sed", "perl") and any(re.match(r"^-[a-zA-Z]*i|^--in-place", a) for a in args):
        scripted = any(a in ("-e", "-f", "--expression", "--file") for a in args)
        paths += plain if scripted else plain[1:]  # the first word is the edit itself, not a file
    elif name == "dd":
        paths += [a[3:] for a in args if a.startswith("of=")]
    return paths


def deleted_folders(words: list[str], here: Path) -> list[Path]:
    """Folders this command deletes with everything in them."""
    if program(words[0]) not in DELETES:
        return []
    args = words[1:words.index(">")] if ">" in words else words[1:]
    if not any(re.match(r"^(-[a-zA-Z]{0,3}[rR][a-zA-Z]{0,3}|--recursive|-rec[a-z]*|/s)$", a, re.I) for a in args):
        return []
    found = []
    for a in args:
        if a.startswith("-") or a.lower() in ("/s", "/q"):
            continue
        full = resolve(a, here)
        found += [Path(p) for p in glob.glob(str(full))] if re.search(r"[*?\[]", a) and not full.exists() else [full]
    return [f for f in found if f.is_dir()]


def git_paths(sub: str, args: list[str]) -> list[str]:
    plain = [a for a in args if not a.startswith("-")]
    if sub in ("add", "stage", "mv"):
        return plain
    if sub == "rm":  # --cached leaves the file alone: it is how a tracked .env gets fixed
        return [] if "--cached" in args else plain
    if sub == "restore":
        staged_only = ("--staged" in args or "-S" in args) and not ("--worktree" in args or "-W" in args)
        return [] if staged_only else plain
    if sub == "checkout":  # without "--", a word such as feature/secrets is a branch
        if "--" in args:
            return args[args.index("--") + 1:]
        return [a for a in plain if re.split(r"[\\/]", a)[-1].lower().startswith(".env")]
    return []


def decide(event: dict):
    data, cwd = tool_input(event), event_folder(event)
    folders: list[Path] = []
    forced: list[tuple[Path, list[str]]] = []
    paths = [(str(data[k]), cwd, False) for k in ("file_path", "notebook_path", "path") if data.get(k)]
    command = data.get("command") or data.get("patch") or data.get("input")
    if command:
        text = command if isinstance(command, str) else "\n".join(map(str, command))
        paths += [(p, cwd, False) for p in PATCH_FILE.findall(text)]
        if event.get("tool_name") != "apply_patch":
            for words, here in simple_commands(command, cwd, is_powershell(event)):
                paths += [(p, here, False) for p in written_paths(words)]
                folders += deleted_folders(words, here)
                call = git_call(words, here)
                if call:
                    sub, args, folder = call
                    adding = sub in ("add", "stage") and not is_forced_add(sub, args)
                    if is_forced_add(sub, args):
                        names = [str(resolve(a, folder)) if resolve(a, folder).exists() else a
                                 for a in args if not a.startswith("-")]
                        forced.append((folder, names or [":/"]))
                    paths += [(p, folder, adding) for p in git_paths(sub, args)]
    if not (paths or folders or forced):
        return None
    tops: dict[Path, Path | None] = {}

    def repo(folder: Path) -> Path | None:
        if folder not in tops:
            text = git(folder, "rev-parse", "--show-toplevel")
            tops[folder] = Path(text.strip()) if text else None
        return tops[folder]

    roots = [cwd] + ([repo(cwd)] if repo(cwd) else [])
    for p, here, adding in paths:
        # Judge the path as it is written, then where it leads from the folder the command runs in.
        if not all(is_secret(p, r) for r in roots) and not is_secret_from(p, here, repo(here), cwd):
            continue
        full = resolve(p, here)
        if not full.is_dir() or holds_secret(full, adding):  # a folder is judged by the files in it
            return "deny", (f"Blocked: {p} holds secrets, so Claude and Codex don't change it. "
                            "Tell Josh which variable names are needed; he edits the file himself. "
                            "Put names without values in .env.example.")
    for folder in folders:
        inside = secret_below(Path(os.path.normpath(folder)))
        if inside:
            return "deny", (f"Blocked: deleting {folder.name or folder} would also delete {inside}, which holds secrets. "
                            "Delete the other files by name, or ask Josh to delete the folder.")
    for folder, names in forced:
        inside = untracked_secret(folder, names)
        if inside:
            return "deny", (f"Blocked: git add -f would also add {inside}, which holds secrets. "
                            "Add the files you need by name.")
    return None


def outside_cases(tmp: Path) -> list:
    """Keys outside the repo, and repos whose own or parent folder is named secrets."""
    app, vault, named, parent = tmp / "app", tmp / "vault", tmp / "secrets", tmp / "x" / "secrets" / "tool"
    for d in (app, named, parent):
        d.mkdir(parents=True)
        git(d, "init", "-q")
        (d / "config.json").write_text("{}", encoding="utf-8")
    (vault / "secrets" / "prod").mkdir(parents=True)
    (vault / "secrets" / "prod" / "key.json").write_text("x", encoding="utf-8")
    key = "vault/secrets/prod/key.json"
    cases = [(f"{c} (outside the repo)", bash(c, str(app)), "deny") for c in (
        f"rm ../{key}", "rm ~/secrets/prod/key.json", "rm $HOME/secrets/aws/cfg/key.json",
        "cd ../vault/secrets/prod && rm key.json", "cd ../vault && rm secrets/prod/key.json",
        "cd ../vault/secrets && rm $PWD/prod/key.json")]
    cases += [("full path, not in a repo", bash(f"rm '{tmp}/{key}'", str(tmp)), "deny"),
              ("Write, full path, not in a repo",
               {"tool_name": "Write", "tool_input": {"file_path": str(tmp / key)}, "cwd": str(tmp)}, "deny")]
    ordinary = ("git add .", "git restore .", "rm -r .", "git add config.json", "echo x > out.json", "git -C . add .")
    cases += [(f"{c} (in {d.relative_to(tmp).as_posix()})", bash(c, str(d)), None) for d in (named, parent) for c in ordinary]
    cases += [(f"cd into {d.name}, then add", bash(f"cd '{d.as_posix()}' && git add .", str(tmp)), None) for d in (named, parent)]
    return cases


def nested_cases(tmp: Path) -> list:
    """A .env inside an ordinary folder."""
    git(tmp, "init", "-q")
    for name in ("config/.env", "config/app.json", "src/a.py", "src/deep/.env", "vault/secrets/key.json", "docs/.env.example",
                 "node_modules/x/.env", "dist/.env", "app/node_modules/x/.env", "my files/.env"):
        (tmp / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp / name).write_text("x", encoding="utf-8")
    (tmp / ".gitignore").write_text(".env\nnode_modules/\n", encoding="utf-8")
    no = ("rm -rf config", "rm -r config/", "rm -fr ./src", "rm --recursive config", "cd src && rm -rf deep", "rm -rf vault",
          "rm -rf .", "rm -rf *", "rm -rf conf*", "rm -rf 'my files'", "Remove-Item config -Recurse -Force",
          "Remove-Item -Recurse -Force .\\config", "cmd /c rd /s /q config", "rm -rf docs config",
          "git add -f src", "git add -f .", "git add --force src/deep", "git add -Af", "cd src && git add -f .", "git -C src add -f deep")
    ok = ("rm -rf docs", "rm -rf node_modules", "rm -rf dist", "rm -rf app", "rm -f config/app.json", "rm config/*.json", "rm -rf nothere",
          "git add src", "git add -f src/a.py", "git add -f docs", "git add -f dist/x.js", "rmdir config", "ls -R config", "git rm -r --cached config",
          "Remove-Item docs -Recurse -Force", "Remove-Item config\\app.json -Force")
    return [(f"nested: {c}", bash(c, str(tmp)), "deny") for c in no] + [(f"nested: {c}", bash(c, str(tmp)), None) for c in ok]


def folder_cases(tmp: Path) -> list:
    """Real folders: src/secrets holds code, vault/secrets holds a key, kept/secrets an ignored key."""
    git(tmp, "init", "-q")
    for name in ("src/secrets/manager.ts", "vault/secrets/key.json", "kept/secrets/a.ts", "kept/secrets/key.json",
                 "vault/secrets/prod/key.json", "src/secrets/api/client.ts"):
        (tmp / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp / name).write_text("x", encoding="utf-8")
    (tmp / ".gitignore").write_text("kept/secrets/key.json\n", encoding="utf-8")
    ok = ("git add src/secrets", "git add src/secrets/", "rm -r src/secrets", "git add kept/secrets",
          "cd src && git add secrets", "git add src/secrets/api", "rm -r src/secrets/api",
          "cd src/secrets && rm manager.ts", "git -C src add secrets", "git -C src restore -- secrets/manager.ts",
          "cd vault/secrets && rm ../notes.txt", "cd vault/secrets && cd .. && rm notes.txt")
    no = ("git add vault/secrets", "rm -r vault/secrets", "git add -f kept/secrets", "rm -r kept/secrets",
          "cd vault && git add secrets", "cd src && rm -r ../vault/secrets",
          "rm -r vault/secrets/prod", "git rm -r vault/secrets/prod", "git add vault/secrets/prod",
          "Remove-Item -Recurse vault/secrets/prod", "git add -vf kept/secrets", "git add -Af kept/secrets",
          "cd vault/secrets && rm key.json", "cd vault/secrets && rm -r prod", "cd vault/secrets/prod; echo x > key.json",
          "git -C vault restore -- .env", "git -C vault restore secrets/key.json", "git -C vault/secrets rm key.json",
          "git -C vault checkout -- .env", "git --no-pager -C vault add -f .env", "cd vault/secrets && rm *",
          f"cd '{tmp}/vault/secrets' && rm key.json")
    inside = str(tmp / "vault" / "secrets")
    return [("session opened inside secrets", bash("rm key.json", inside), "deny"),
            ("and writing outside it", bash("rm ../notes.txt", inside), None)] + [
        (c, bash(c, str(tmp)), None) for c in ok] + [(c, bash(c, str(tmp)), "deny") for c in no]


def selftest() -> int:
    def edit(path, tool="Edit", key="file_path"):
        return {"tool_name": tool, "tool_input": {key: path}, "cwd": "/work/app"}

    def patch(body):
        return {"tool_name": "apply_patch", "tool_input": {"command": body}, "cwd": "/work/app"}

    cases = [(p, edit(p), "deny") for p in (
        ".env", "/work/app/.env", "C:\\work\\app\\.env", ".ENV", ".env.local", "config/.env.production",
        "secrets/key.txt", "/work/app/secrets/key.txt", ".env.", ".env::$DATA",
        "secrets/template.json", "secrets/sample.key", "secrets/example.json", ".env.sample.production")]
    cases += [(p, edit(p), None) for p in (
        ".env.example", ".env.sample", "src/env.py", "environment.md", "docs/secrets.md", ".envrc",
        "/home/secrets/app/deep/main.py", "secrets/pull_env_from_vault.py",
        "src/secrets/manager.ts", "app/secrets/page.tsx", "secrets/.env.example", "secrets/.gitignore",
        "secrets/key.json.example", ".env.example.bak")]
    cases += [("notebook", edit("secrets/a.ipynb", "NotebookEdit", "notebook_path"), "deny"),
              ("write", edit(".env", "Write"), "deny"),
              ("patch update", patch("*** Begin Patch\n*** Update File: .env\n@@\n-A=1\n+A=2\n*** End Patch"), "deny"),
              ("patch move", patch("*** Begin Patch\n*** Update File: a\n*** Move to: secrets/a\n*** End Patch"), "deny"),
              ("patch text only", patch("*** Begin Patch\n*** Update File: README.md\n+echo x > .env\n*** End Patch"), None)]
    cases += [(c, bash(c, "/work/app"), "deny") for c in (
        "echo A=1 > .env", "echo A=1 >> .env", "echo A=1 >.env", "echo x | tee -a .env", "cp .env.example .env",
        "rm -f .env", "sed -i 's/a/b/' .env.local", "mv .env old", "Set-Content -Path .env -Value 'A=1'",
        "'A=1' | Out-File .env", "Copy-Item a -Destination .env", "git add -f .env",
        "cat > .env <<'EOF'\nA=1\nEOF", "cat <<'EOF' > .env\nA=1\nEOF", "cat <<EOF >.env\nEOF",
        "bash -c 'echo A > .env'", "python x.py &> .env", "timeout 9 rm .env", "git checkout -- .env", "git checkout .env", "git rm .env",
        "git restore .env", "echo \"$(date)\" > .env", "sed -i -e s/a/b/ .env")]
    cases.append(("PowerShell", bash('Set-Location "C:\\a b\\"; Remove-Item .env', "/work/app", "PowerShell"), "deny"))
    cases += [(c, bash(c, "/work/app"), None) for c in (
        "cat .env.example", "grep -c = .env", "cp .env.example .env.sample", "echo '.env' >> .gitignore",
        "python app.py 2>&1", "ls > out.txt", "git add src", "echo 'write > .env'", "git status 2>/dev/null",
        "Set-Content -Path a.txt -Value .env", "cp .env /tmp/backup",
        "git rm --cached .env", "git restore --staged .env", "git checkout -b feature/secrets",
        "git checkout feature/secrets", "sed -i 's/config/.env/' README.md", "touch secrets/.gitkeep",
        "rm -rf node_modules/secrets")]
    cases += [(c, bash(c, "/work/app"), None) for c in ("cp .env.example .env.example.bak", "rm .env.local.sample")]
    with tempfile.TemporaryDirectory() as tmp:
        for name, more in (("in", folder_cases), ("out", outside_cases), ("nested", nested_cases)):
            folder = Path(tmp).resolve() / name
            folder.mkdir()
            cases += more(folder)
        return check_cases("guard_secrets", cases, decide)


if __name__ == "__main__":
    sys.exit(run_guard(decide, selftest))
