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
import time
from bisect import bisect_right
from pathlib import Path

SHELLS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd"}
SHELL_COMMAND_FLAGS = {"-command", "/c", "/k", "-c"}
KEYWORDS = {"if", "then", "do", "else", "elif", "while", "until", "!", "try", "finally"}
WRAPPERS = {"sudo", "env", "command", "time", "nohup", "exec", "timeout", "nice", "ionice", "stdbuf", "winpty",
            "xargs"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
SAFE_WORDS = {"example", "sample", "template"}
# Code and notes in a folder named secrets: apps have src/secrets/, and the Bitwarden tool keeps scripts there.
NOT_SECRET_TYPES = tuple(
    ".py .ps1 .sh .bat .cmd .md .js .jsx .mjs .cjs .ts .tsx .vue .svelte .css .html .go .rs .java .kt .cs .rb "
    ".php .c .h .cpp .hpp .swift .dart .gitkeep .gitignore".split())

# Folders that tools rebuild. Deleting one loses nothing, even if a .env was copied into it.
REBUILT = {".git", "node_modules", ".venv", "venv", "__pycache__", ".next", ".nuxt", "dist", "build", "out", "target"}


# ---------- reading commands ----------

HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1")
HEREDOC_END = re.compile(r"[ \t]*([A-Za-z_]\w*|['\"]@)(?=\s|\)|$|[;|&])")


def strip_heredocs(text: str) -> str:
    """Drop heredoc and PowerShell here-string bodies: they are data, not commands."""
    lines = text.split("\n")
    ends: dict[str, list[int]] = {}
    for n, line in enumerate(lines):
        m = HEREDOC_END.match(line)
        if m:
            ends.setdefault(m[1], []).append(n)
    out: list[str] = []
    n = 0
    while n < len(lines):
        line = lines[n]
        opened = HEREDOC.search(line)
        stripped = line.rstrip()
        if opened:
            word, line = opened[2], line[:opened.start()] + "HEREDOC" + line[opened.end():]
        elif stripped.endswith(('@"', "@'")):
            word, line = stripped[-1] + "@", stripped[:-2] + "HERESTRING"
        else:
            word = ""
        later = ends.get(word, [])
        k = bisect_right(later, n)
        if word and k < len(later):
            n = later[k]
            lines[n] = lines[n][HEREDOC_END.match(lines[n]).end():]
            if opened:
                out.append(line)
            else:  # code can follow "@ on the same line
                lines[n] = line + lines[n]
                continue
        else:
            out.append(lines[n])
            n += 1
    return "\n".join(out)


def looks_like_powershell(text: str) -> bool:
    r"""Codex on Windows calls every shell "Bash", so guess from cmdlets and .\folder or C:\folder\ paths."""
    bare = re.sub(r"\"(?:\\.|[^\"\\])*\"|'[^']*'", '""', text, flags=re.S)  # not what a message says
    return bool(re.search(r"(?:^|[\s;|&(])(?:Set|Get|New|Remove|Copy|Move|Add|Out|Clear|Rename|Push|Test)-[A-Z][a-z]", bare)
                or re.search(r"(?:^|\s)\.{1,2}\\", bare)  # .\folder
                or re.search(r"(?:^|\s)[.\w][^\s'\"]{0,300}\\(?:;|\s*$)", bare)  # src\;
                or re.search(r"[A-Za-z]:\\[^\"'\n]{0,300}\\[\"']?\s{0,9}(?:[;|&\n]|$)", text))


def bracket_pairs(text: str) -> dict[int, int]:
    """Where each ( and { closes. One pass, so a long odd command stays fast."""
    pairs: dict[int, int] = {}
    waiting: dict[str, list[int]] = {"(": [], "{": []}
    for i, c in enumerate(text):
        if c in "({":
            waiting[c].append(i)
        elif c in ")}" and waiting["(" if c == ")" else "{"]:
            pairs[waiting["(" if c == ")" else "{"].pop()] = i
    return pairs


BRACES = re.compile(r"\{[^\s{}]*\}")


def split_commands(text: str, powershell: bool = False, depth: int = 0) -> list[list[str]]:
    """Split a Bash or PowerShell line into simple commands, each a list of words.

    Redirections become their own ">" word. Commands inside $(...) are listed too.
    """
    commands: list[list[str]] = []
    nested: list[list[str]] = []
    words: list[str] = []
    word: list[str] = []
    started = False
    text = strip_heredocs(text)
    pairs = bracket_pairs(text)
    escape = "`" if powershell else "\\"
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

    def inside(command: str) -> None:
        if depth < 25:
            nested.extend(split_commands(command, powershell, depth + 1))

    def expansion(at: int) -> int:
        """Copy ${...}, $(...) or `...` starting at `at` into the word. Returns its last index, or -1."""
        if text[at] == "`" and not powershell:
            end = text.find("`", at + 1)
            if end < 0:
                return -1
            inside(text[at + 1:end])
            word.append("$(" + text[at + 1:end] + ")")
            return end
        if text[at] != "$" or at + 1 >= n or text[at + 1] not in "({":
            return -1
        end = pairs.get(at + 1, -1)
        if end < 0:
            return -1
        if text[at + 1] == "(":
            inside(text[at + 2:end])
        word.append(text[at:end + 1])
        return end

    while i < n:
        c = text[i]
        after = text[i + 1] if i + 1 < n else ""
        if c in "'\"":
            started = True
            i += 1
            while i < n and text[i] != c:
                if c == '"':
                    end = expansion(i)
                    if end >= 0:
                        i = end + 1
                        continue
                    if text[i] == escape and i + 1 < n and text[i + 1] in '"$`\\':
                        i += 1
                word.append(text[i])
                i += 1
        elif c in "\\`" and after in ("\r", "\n") and after and (c == escape or not powershell):
            i += 2 if after == "\n" else 3  # line continuation
            continue
        elif c == escape and after and after in " '\"$&;|<>()`*?!#":
            word.append(after)
            started = True
            i += 1
        elif (c == "$" and after in ("(", "{") and after) or (c == "`" and not powershell):
            end = expansion(i)
            started = True
            if end < 0:
                word.append(c)
            else:
                i = end
        elif c == ">":
            if started and "".join(word) not in ("1", "2", "&", "*"):
                end_word()
            word.clear()
            started = False
            if after == ">":
                i += 1
            if i + 1 < n and text[i + 1] == "|":
                i += 1
            if i + 1 < n and text[i + 1] == "&":  # 2>&1 writes no file
                i += 2
                while i < n and text[i].isdigit():
                    i += 1
                continue
            words.append(">")
        elif c == "&" and after == ">":
            pass  # &> file: the ">" is handled next
        elif c == "{" and started and BRACES.match(text, i):  # HEAD@{1}, src/{a,b}
            end = text.index("}", i)
            word.append(text[i:end + 1])
            i = end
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
    return nested + commands


def program(word: str) -> str:
    name = re.split(r"[\\/]", word)[-1].lower()
    return re.sub(r"\.(exe|cmd|bat)$", "", name)


def strip_prefixes(words: list[str]) -> list[str]:
    """Drop VAR=x, sudo, timeout 60 and similar, leaving the real command."""
    i = 0
    while i < len(words):
        if words[i].lower() in KEYWORDS or re.match(r"^[A-Za-z_]\w*\+?=", words[i]):
            i += 1
        elif program(words[i]) in WRAPPERS:
            rest = words[i + 1:]
            target = next((k for k, w in enumerate(rest[:8]) if program(w) == "git"), None)
            i += 1
            if target is not None:
                return words[i + target:]
            while i < len(words) and re.match(r"^(-.*|\d+(\.\d+)?[smhd]?)$", words[i]):
                i += 1
        else:
            break
    return words[i:]


def simple_commands(command, cwd: Path, powershell: bool = False, depth: int = 0):
    """Yield (words, folder) for every simple command, following cd and nested shells."""
    if isinstance(command, list):
        groups = [[str(w) for w in command]]
    else:
        text = str(command)
        groups = split_commands(text, powershell)
        if not powershell and looks_like_powershell(text):  # only a guess, so check both readings
            other = split_commands(text, True)
            if other != groups:
                yield from follow(other, cwd, True, depth)
    yield from follow(groups, cwd, powershell, depth)


def follow(groups: list[list[str]], cwd: Path, powershell: bool, depth: int):
    here = cwd
    for raw in groups:
        words = strip_prefixes(raw)
        if not words:
            continue
        name = program(words[0])
        if name in ("cd", "pushd", "set-location", "push-location", "sl", "chdir"):
            target = [w for w in words[1:] if w.lower() not in ("--", "-path", "-literalpath", "/d")]
            if target:
                moved = resolve(target[0], here)
                if "$" not in str(moved) and len(moved.parts) < 200:  # an unknown variable: stay put
                    here = moved
            continue
        if name in SHELLS and depth < 3:
            windows = name in ("cmd", "pwsh", "powershell")
            for k, w in enumerate(words[1:], start=1):
                if w.lower() in SHELL_COMMAND_FLAGS or not windows and re.match(r"^-[a-z]*c$", w.lower()):
                    rest = words[k + 1:]
                    if rest:
                        inner = rest if windows and len(rest) > 1 else rest[0]
                        yield from simple_commands(inner, here, windows, depth + 1)
                    break
            continue
        yield words, here


def resolve(path: str, base: Path) -> Path:
    known = {"PWD": str(base), "pwd": str(base), "HOME": str(Path.home()),
             "CLAUDE_PROJECT_DIR": os.environ.get("CLAUDE_PROJECT_DIR", "")}

    def value(m: re.Match) -> str:
        return known.get(m.group(1) or m.group(2) or m.group(3)) or m.group(0)

    if path == "~+" or path.startswith("~+/"):
        path = str(base) + path[2:]
    asked = re.search(r"\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)", path)
    if asked:
        path = path.replace(asked[0], (git(base, "rev-parse", "--show-toplevel") or asked[0]).strip())
    path = re.sub(r"\$\{(\w+)\}|\$\(\s*(pwd)\s*\)|\$(?:env:)?(\w+)", value, path).replace("\\", "/")
    if re.match(r"^/[A-Za-z](/|$)", path) and os.name == "nt":  # Git Bash: /c/Users
        path = path[1] + ":" + (path[2:] or "/")
    try:
        p = Path(path).expanduser()
    except RuntimeError:
        p = Path(path)
    return p if p.is_absolute() else base / p


def git_call(words: list[str], here: Path):
    """(subcommand, args, folder) if these words run git, else None. Follows git -C."""
    if program(words[0]) != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] in GIT_OPTIONS_WITH_VALUE:
            if words[i] == "-C" and i + 1 < len(words):
                here = resolve(words[i + 1], here)
            i += 1
        i += 1
    return (words[i], words[i + 1:], here) if i < len(words) else None


def git_commands(command, cwd: Path, powershell: bool = False):
    """Yield (subcommand, args, folder) for every git call."""
    for words, here in simple_commands(command, cwd, powershell):
        call = git_call(words, here)
        if call:
            yield call


# ---------- secrets ----------

def is_sample(name: str) -> bool:
    """.env.example, .env.local.sample or .env.example.bak, but not template.json."""
    words = name.split(".")
    if len(words) > 2 and words[-1] in ("bak", "old", "orig"):
        words.pop()
    return len(words) > 1 and words[-1] in SAFE_WORDS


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
    if (name == ".env" or name.startswith(".env.")) and not is_sample(name):
        return True
    absolute = text.startswith("/") or re.match(r"^[A-Za-z]:", text)
    folders = parts[-2:] if absolute else parts
    if name.endswith(NOT_SECRET_TYPES) or is_sample(name) or "node_modules" in parts:
        return False
    return any(p in ("secrets", ".secrets") for p in folders)


def within(full: Path, top: Path) -> str | None:
    """`full` as a path inside `top` ("." for top itself), or None if it is somewhere else."""
    if full.is_relative_to(top):
        return full.relative_to(top).as_posix()
    # the same folder can have two names, through a link
    real, real_top = Path(os.path.realpath(full.parent)) / full.name, Path(os.path.realpath(top))
    return real.relative_to(real_top).as_posix() if real.is_relative_to(real_top) else None


def is_secret_from(path: str, here: Path, top: Path | None, start: Path) -> bool:
    """is_secret for where a path leads, when the command has moved to `here` from `start`.

    `top` is the repo that holds `here`. Folder names above a repo don't count.
    """
    full = Path(os.path.normpath(resolve(path, here)))
    inside = within(full, Path(os.path.normpath(top))) if top else None
    if inside is not None:
        return is_secret(inside)
    if here == start or resolve(path, Path("a")) == resolve(path, Path("b")):
        return False  # the command didn't move, or the path is a full one: its own text says enough
    try:
        return is_secret(os.path.relpath(full, start))
    except ValueError:  # another drive on Windows
        return is_secret(str(full))


def holds_secret(folder: Path, only_addable: bool = False) -> bool:
    """For an existing folder that is, or is inside, a secrets folder: does it hold more than code and notes?

    only_addable skips the files Git ignores.
    """
    if only_addable:
        listing = git(folder, "ls-files", "-co", "--exclude-standard", "-z")
        if listing is not None:
            return any(is_secret("secrets/" + f) for f in listing.split("\0") if f)
    for _, folders, files in os.walk(folder):
        folders[:] = [d for d in folders if d not in (".git", "node_modules")]
        if any(is_secret("secrets/" + f) for f in files):
            return True
    return False


def secret_below(folder: Path, seconds: float = 5) -> str | None:
    """A secrets file somewhere inside a folder, leaving out folders that tools rebuild."""
    if folder.name.lower() in REBUILT or folder.is_symlink():  # deleting a link leaves its target alone
        return None
    stop = time.monotonic() + seconds
    for at, folders, files in os.walk(folder):
        if time.monotonic() > stop:
            return None
        folders[:] = [d for d in folders if d.lower() not in REBUILT]
        for f in files:
            rel = (Path(at) / f).relative_to(folder).as_posix()
            if is_secret(rel):
                return rel
    return None


def is_forced_add(sub: str, args: list[str]) -> bool:
    """git add -f, which also takes files that .gitignore keeps out."""
    return sub in ("add", "stage") and any(re.match(r"^(--force$|-[a-zA-Z]*f)", a) for a in args)


def untracked_secret(repo: Path, names: list[str]) -> str | None:
    """A secrets file that git add -f of these names, seen from the folder `repo`, would take."""
    listing = git(repo, "ls-files", "-o", "-z", "--full-name", "--", *names) or ""
    return next((p for p in listing.split("\0") if p and "node_modules" not in p.split("/") and is_secret(p)), None)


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


def is_powershell(event: dict) -> bool:
    return event.get("tool_name") == "PowerShell"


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


def bash(command, cwd: str = ".", tool: str = "Bash") -> dict:
    return {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}
