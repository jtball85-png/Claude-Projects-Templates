# Generated from library/hooks/guard_push.py by scripts/build_template.py. Edit the library copy.
"""Guardrail: block force-pushes. Self-test: python scripts/hooks/guard_push.py --selftest"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hook_common import bash, check_cases, event_folder, git_commands, is_powershell, run_guard, tool_input  # noqa: E402

OPTIONS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec", "--recurse-submodules"}
REASON = ("Force-push blocked: it can erase commits on GitHub. Pull and merge instead, then push normally. "
          "If a force-push is really needed, Josh runs it in his own terminal.")


def forces(args: list[str]) -> bool:
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in OPTIONS_WITH_VALUE:
            skip = True
        elif a.startswith("--forc") or a in ("--mirror", "--mirro", "--mirr", "--mir", "--mi", "--m"):
            return True
        elif a.startswith("-") and not a.startswith("--"):
            if "f" in a[1:].split("o")[0]:  # text after -o is that option's value
                return True
        elif a.startswith("+"):  # +branch forces that branch
            return True
    return False


def decide(event: dict):
    command = tool_input(event).get("command")
    if not command:
        return None
    for sub, args, _ in git_commands(command, event_folder(event), is_powershell(event)):
        if sub == "push" and forces(args):
            return "deny", REASON
    return None


def selftest() -> int:
    blocked = ["git push --force", "git push -f origin main", "git push --force-with-lease=main:abc",
               "git push -uf origin x", "git push origin +main", "git push --mirror",
               "git -C ../other push --force", "cd app && git push -f", "git add . ; git push --force",
               "bash -c 'git push --force'", 'pwsh -Command "git push -f"', "cmd /c git push --force",
               "GIT_SSH=x git push --force", "& 'C:\\Program Files\\Git\\bin\\git.exe' push --force",
               "git push origin main \\\n  --force", "git push origin main `\n  --force",
               ["bash", "-lc", "git push --force"], 'echo "a" && git push "--force"',
               "if git fetch; then git push -f; fi", "timeout 60 git push --force", "sudo -u me git push -f",
               "git push origin ${BRANCH} --force", "git push origin $(git branch --show-current) -f",
               'git push origin "$(git branch --show-current)" --force', "git push origin HEAD@{0} -f",
               'x="$(git push --force)"', 'Set-Location "C:\\Users\\j\\My Proj\\"; git push --force',
               "cd C:\\proj\\; git push -f", 'cd "C:\\My Proj\\" && git push --force',
               "foreach ($b in $x) { git push -f origin $b }"]
    allowed = ["git push", "git push -u origin main", "git push --follow-tags", "git push -o force=1",
               "git push origin feature-f", "git commit -m 'never git push --force'", "echo git push --force",
               "git commit -F - <<'EOF'\nstop using\ngit push --force\nEOF",
               "git commit -m \"$(cat <<'EOF'\nsay \"no\" to\ngit push --force\nEOF\n)\"",
               "git log --format=%f", 'git commit -m "say \\"git push --force\\" is bad" -- a', "timeout 5 git push", "rm -f push", "git push # not --force", "git push --no-force-with-lease"]
    cases = [(str(c), bash(c), "deny") for c in blocked] + [(str(c), bash(c), None) for c in allowed]
    cases.append(("PowerShell tool", bash('cd ".\\my app\\"; git push -f', tool="PowerShell"), "deny"))
    cases.append(("no command", {"tool_name": "Bash", "tool_input": {}}, None))
    cases += [("backticks", bash("git push origin `git branch --show-current` --force"), "deny"),
              ("src\\;", bash("cd src\\; git push -f"), "deny"),
              ("read both ways", bash('ls .\\ ; echo \\"; git push -f'), "deny"),
              ("nested", bash("echo " + "$(" * 8 + "git push -f" + ")" * 8), "deny"),
              ("PowerShell path in a message",
               bash('git commit -m "Document the ..\\ form, say \\"hi; git push -f\\"" -- a.txt'), None),
              ("find with \\;", bash("find . -name x -exec echo {} \\; ; git push -f"), "deny")]
    begun = time.monotonic()
    for odd in ("${" * 20000, "$(" * 20000, "$(" * 20000 + ")" * 20000, "`" * 20001, "{" * 20000, "C:\\" * 20000, '"C:\\a"' * 20000, "<<A\n" * 5000, '"' * 20001):
        decide(bash(odd))
    cases.append(("long odd commands stay fast", bash("git push -f" if time.monotonic() - begun < 20 else ""), "deny"))
    return check_cases("guard_push", cases, decide)


if __name__ == "__main__":
    sys.exit(run_guard(decide, selftest))
