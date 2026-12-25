# Generated from library/hooks/guard_secrets.py by scripts/build_template.py. Edit the library copy.
"""Guardrail: block edits to .env files and secrets folders.

Self-test: python scripts/hooks/guard_secrets.py --selftest
Reading is not covered. .env.example, .env.sample and .env.template stay editable,
and so do scripts and notes inside a secrets folder.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hook_common import bash, check_cases, event_folder, git, is_secret, program, run_guard, simple_commands, tool_input  # noqa: E402

# Every argument of these is written or removed.
WRITES_ALL = {"tee", "rm", "del", "erase", "touch", "truncate", "shred", "mv", "move", "ren", "rename",
              "set-content", "sc", "add-content", "ac", "clear-content", "clc", "out-file", "tee-object",
              "remove-item", "ri", "new-item", "ni", "move-item", "mi", "rename-item", "rni", "unlink"}
# Only the last argument (or -Destination) is written.
WRITES_LAST = {"cp", "copy", "copy-item", "cpi", "install", "ln"}
VALUE_FLAGS = {"-value", "-inputobject", "-itemtype", "-encoding"}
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
        paths += plain
    elif name == "dd":
        paths += [a[3:] for a in args if a.startswith("of=")]
    elif name == "git" and args and args[0] in ("add", "stage", "rm", "mv", "checkout", "restore"):
        paths += plain[1:]
    return paths


def decide(event: dict):
    data, cwd = tool_input(event), event_folder(event)
    paths = [str(data[k]) for k in ("file_path", "notebook_path", "path") if data.get(k)]
    command = data.get("command") or data.get("patch") or data.get("input")
    if command:
        text = command if isinstance(command, str) else "\n".join(map(str, command))
        paths += PATCH_FILE.findall(text)
        if event.get("tool_name") != "apply_patch":
            for words, _ in simple_commands(command, cwd):
                paths += written_paths(words)
    if not paths:
        return None
    top = git(cwd, "rev-parse", "--show-toplevel")
    roots = [cwd] + ([Path(top.strip())] if top else [])
    for p in paths:
        if all(is_secret(p, r) for r in roots):
            return "deny", (f"Blocked: {p} holds secrets, so Claude and Codex don't change it. "
                            "Tell Josh which variable names are needed; he edits the file himself. "
                            "Put names without values in .env.example.")
    return None


def selftest() -> int:
    def edit(path, tool="Edit", key="file_path"):
        return {"tool_name": tool, "tool_input": {key: path}, "cwd": "/work/app"}

    def patch(body):
        return {"tool_name": "apply_patch", "tool_input": {"command": body}, "cwd": "/work/app"}

    cases = [(p, edit(p), "deny") for p in (
        ".env", "/work/app/.env", "C:\\work\\app\\.env", ".ENV", ".env.local", "config/.env.production",
        "secrets/key.txt", "/work/app/secrets/key.txt", ".env.", ".env::$DATA")]
    cases += [(p, edit(p), None) for p in (
        ".env.example", ".env.sample", "src/env.py", "environment.md", "docs/secrets.md", ".envrc",
        "/home/secrets/app/deep/main.py", "secrets/pull_env_from_vault.py")]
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
        "bash -c 'echo A > .env'", "python x.py &> .env")]
    cases += [(c, bash(c, "/work/app"), None) for c in (
        "cat .env.example", "grep -c = .env", "cp .env.example .env.sample", "echo '.env' >> .gitignore",
        "python app.py 2>&1", "ls > out.txt", "git add src", "echo 'write > .env'", "git status 2>/dev/null",
        "Set-Content -Path a.txt -Value .env", "cp .env /tmp/backup")]
    return check_cases("guard_secrets", cases, decide)


if __name__ == "__main__":
    sys.exit(run_guard(decide, selftest))
