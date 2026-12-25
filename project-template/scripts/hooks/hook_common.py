# Generated from library/hooks/hook_common.py by scripts/build_template.py. Edit the library copy.
"""Shared code for the guardrail hooks. Standard library only.

A guard reads one PreToolUse event as JSON on stdin. To block, it prints a JSON
"deny" and exits 0. Claude Code and Codex both accept that form; exit code 2 is
not used because Codex on Windows may not treat it as a block.

The guards read command text. They catch accidents, not a determined workaround.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SHELLS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd"}
SHELL_COMMAND_FLAGS = {"-command", "/c", "/k", "-c"}
PREFIXES = {"sudo", "env", "command", "time", "nohup", "exec", "if", "then", "do", "else", "elif",
            "while", "until", "!"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
SECRET_SAFE_SUFFIXES = (".example", ".sample", ".template")
# Scripts and notes in a secrets folder (the Bitwarden sync tool keeps its scripts there).
NOT_SECRET_TYPES = (".py", ".ps1", ".sh", ".bat", ".md")


# ---------- reading commands ----------

def strip_heredocs(text: str) -> str:
    """Drop heredoc and here-string bodies: they are data, not commands."""
    text = re.sub(r"(?<!<)<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n(?:.*?\n)??[ \t]*\2(?=\s|\)|$)",
                  r"HEREDOC\3", text, flags=re.S)
    return re.sub(r"@(['\"])[ \t]*\n.*?\n\1@", "HERESTRING", text, flags=re.S)


def split_commands(text: str) -> list[list[str]]:
    """Split a Bash or PowerShell line into simple commands, each a list of words.

    Redirections become their own ">" or ">>" word.
    """
    commands: list[list[str]] = []
    words: list[str] = []
    word: list[str] = []
    started = False
    text = strip_heredocs(text)
    i, n = 0, len(text)

    def end_word() -> None:
        nonlocal started
        if started:
            words.append("".join(word))
        word.clear()
        started = False

    def end_command() -> None:
        end_word()
        if words:
            commands.append(words.copy())
        words.clear()

    while i < n:
        c = text[i]
        if c in "'\"":
            started = True
            i += 1
            while i < n and text[i] != c:
                if c == '"' and text[i] in "\\`" and i + 1 < n and text[i + 1] in '"$`\\':
                    i += 1
                word.append(text[i])
                i += 1
        elif c in "\\`" and i + 1 < n and text[i + 1] in "\r\n":
            i += 2 if text[i + 1] == "\n" else 3  # line continuation
            continue
        elif c == "\\" and i + 1 < n and text[i + 1] in " '\"$&;|<>()`*?!#":
            word.append(text[i + 1])
            started = True
            i += 1
        elif c == "&" and word and word[-1] == ">":
            word.append(c)
        elif c == ">":
            if started and "".join(word) not in ("1", "2", "&", "*"):
                end_word()
            word.clear()
            started = False
            if i + 1 < n and text[i + 1] == ">":
                i += 1
            if i + 1 < n and text[i + 1] == "|":
                i += 1
            if i + 1 < n and text[i + 1] == "&":  # 2>&1 writes no file
                i += 2
                while i < n and text[i].isdigit():
                    i += 1
                continue
            words.append(">")
        elif c == "&" and i + 1 < n and text[i + 1] == ">":
            pass  # &> file: the ">" is handled next
        elif c in ";|&(){}\n\r`":
            end_command()
        elif c in " \t":
            end_word()
        elif c == "#" and not started:
            while i + 1 < n and text[i + 1] != "\n":
                i += 1
        else:
            word.append(c)
            started = True
        i += 1
    end_command()
    return commands


def program(word: str) -> str:
    name = re.split(r"[\\/]", word)[-1].lower()
    return re.sub(r"\.(exe|cmd|bat)$", "", name)


def strip_prefixes(words: list[str]) -> list[str]:
    i = 0
    while i < len(words) and (words[i].lower() in PREFIXES or re.match(r"^[A-Za-z_]\w*\+?=", words[i])):
        i += 1
    return words[i:]


def simple_commands(command, cwd: Path, depth: int = 0):
    """Yield (words, folder) for every simple command, following cd and nested shells."""
    if isinstance(command, list):
        groups = [[str(w) for w in command]]
    else:
        groups = split_commands(str(command))
    here = cwd
    for raw in groups:
        words = strip_prefixes(raw)
        if not words:
            continue
        name = program(words[0])
        if name in ("cd", "pushd", "set-location", "sl", "chdir"):
            target = [w for w in words[1:] if w not in ("--", "-Path", "-LiteralPath", "/d")]
            if target:
                here = resolve(target[0], here)
            continue
        if name in SHELLS and depth < 3:
            for k, w in enumerate(words[1:], start=1):
                low = w.lower()
                if low in SHELL_COMMAND_FLAGS or (name not in ("cmd", "pwsh", "powershell")
                                                  and re.match(r"^-[a-z]*c$", low)):
                    rest = words[k + 1:]
                    inner = rest[0] if len(rest) == 1 or name in ("bash", "sh", "zsh", "dash") and rest else rest
                    if inner:
                        yield from simple_commands(inner, here, depth + 1)
                    break
            continue
        yield words, here


def resolve(path: str, base: Path) -> Path:
    if re.match(r"^/[A-Za-z](/|$)", path) and os.name == "nt":  # Git Bash: /c/Users
        path = path[1] + ":" + (path[2:] or "/")
    try:
        p = Path(path).expanduser()
    except RuntimeError:
        p = Path(path)
    return p if p.is_absolute() else base / p


def git_commands(command, cwd: Path):
    """Yield (subcommand, args, folder) for every git call."""
    for words, here in simple_commands(command, cwd):
        if program(words[0]) != "git":
            continue
        i = 1
        while i < len(words) and words[i].startswith("-"):
            if words[i] in GIT_OPTIONS_WITH_VALUE:
                if words[i] == "-C" and i + 1 < len(words):
                    here = resolve(words[i + 1], here)
                i += 1
            i += 1
        if i < len(words):
            yield words[i], words[i + 1:], here


# ---------- secrets ----------

def is_secret(path: str, root: Path | None = None) -> bool:
    """True for .env files (not .env.example) and data in a secrets folder."""
    text = path.strip().strip("'\"").replace("\\", "/")
    if root is not None:
        base = str(root).replace("\\", "/").rstrip("/") + "/"
        if text.lower().startswith(base.lower()):
            text = text[len(base):]
    parts = [p.split(":")[0].rstrip(" .").lower() if p not in (".", "..") else p
             for p in text.split("/") if p]
    if not parts:
        return False
    name = parts[-1]
    if (name == ".env" or name.startswith(".env.")) and not name.endswith(SECRET_SAFE_SUFFIXES):
        return True
    absolute = text.startswith("/") or re.match(r"^[A-Za-z]:", text)
    folders = parts[-2:] if absolute else parts
    if name.endswith(NOT_SECRET_TYPES):
        return False
    return any(p in ("secrets", ".secrets") for p in folders)


# ---------- git and the event ----------

def git(folder: Path, *args: str) -> str | None:
    """Output of a git command, or None if it fails."""
    try:
        r = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def read_event() -> dict:
    data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("the event is not a JSON object")
    return data


def tool_input(event: dict) -> dict:
    value = event.get("tool_input")
    return value if isinstance(value, dict) else {"command": value} if isinstance(value, (str, list)) else {}


def event_folder(event: dict) -> Path:
    return Path(event.get("cwd") or os.getcwd())


def deny(reason: str) -> None:
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                 "permissionDecisionReason": reason}})


def note(message: str) -> None:
    emit({"systemMessage": message})


def emit(value: dict) -> None:
    # ASCII only: the Windows console code page can't print everything.
    sys.stdout.write(json.dumps(value) + "\n")
    sys.stdout.flush()


def run_guard(decide, selftest) -> int:
    """Run one guard. decide(event) returns None, ("deny", reason) or ("note", text)."""
    if "--selftest" in sys.argv[1:]:
        return selftest()
    try:
        result = decide(read_event())
    except Exception as e:  # a broken guard warns; it must not stop all work
        print(f"{Path(sys.argv[0]).name} could not check this action: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    if result:
        (deny if result[0] == "deny" else note)(result[1])
    return 0


def check_cases(name: str, cases, decide) -> int:
    """Self-test helper: cases are (label, event, expected) with expected deny, note or None."""
    failed = 0
    for label, event, expected in cases:
        result = decide(event)
        got = result[0] if result else None
        if got != expected:
            failed += 1
            print(f"FAIL {label}: expected {expected}, got {result}")
    print(f"{name}: {len(cases) - failed} of {len(cases)} passed")
    return 1 if failed else 0


def bash(command, cwd: str = ".") -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}
