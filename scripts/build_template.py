"""Generate skill, agent and hook copies from library/ (the single source of truth).

Usage:
  python scripts/build_template.py            regenerate project-template/ and this repo's .claude/skills/
  python scripts/build_template.py --check    report drift only; exit 1 if anything differs
  python scripts/build_template.py --dest DIR             report what a sync into project DIR would do
  python scripts/build_template.py --dest DIR --apply     apply that sync (new + unmodified files only)
  python scripts/build_template.py --dest DIR --apply --force NAME ...
                                              also overwrite the named customized units

Every generated folder holds a .generated.json lock: the hash of each file as
generated. A file whose current hash differs from its lock was edited locally
("customized") and is never overwritten without --force.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIBRARY = REPO / "library"
LOCK = ".generated.json"
TARGET_DIRS = {"claude": ".claude/skills", "codex": ".agents/skills"}


def norm(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def sha(data: bytes) -> str:
    return hashlib.sha256(norm(data)).hexdigest()


def with_marker(text: str, source: str) -> str:
    """Insert a generated-file note after the frontmatter of a Markdown file."""
    marker = (f"<!-- Generated from {source} by scripts/build_template.py. "
              "Edit the library copy, then rerun the script. -->\n")
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            cut = end + len("\n---\n")
            return text[:cut] + "\n" + marker + text[cut:]
    return marker + "\n" + text


@dataclass
class Unit:
    """One managed folder: its source, its destination and its expected files."""
    name: str
    source: str  # repo-relative, for the marker and the lock
    dest: Path
    files: dict[str, bytes] = field(default_factory=dict)


def skill_unit(name: str, dest_root: Path, target: str) -> Unit:
    src = LIBRARY / "skills" / name
    if not (src / "SKILL.md").is_file():
        sys.exit(f"manifest lists skill {name!r} but {src}/SKILL.md is missing")
    rel_src = f"library/skills/{name}"
    unit = Unit(f"{target}:{name}", rel_src, dest_root / TARGET_DIRS[target] / name)
    # Sort by text, not by Path: Windows compares paths without case, which
    # would reorder the lock files between computers.
    for f in sorted((p for p in src.rglob("*") if p.is_file()), key=lambda p: p.relative_to(src).as_posix()):
        rel = f.relative_to(src).as_posix()
        data = norm(f.read_bytes())
        if rel == "SKILL.md":
            data = with_marker(data.decode("utf-8"), rel_src).encode("utf-8")
        unit.files[rel] = data
    return unit


def agents_unit(group: str, dest_root: Path) -> Unit:
    src = LIBRARY / "agents" / group
    rel_src = f"library/agents/{group}"
    unit = Unit(f"agents:{group}", rel_src, dest_root / ".claude" / "agents")
    for f in sorted(src.glob("*.md"), key=lambda p: p.name):
        if f.name.lower() == "readme.md":
            continue
        unit.files[f.name] = with_marker(norm(f.read_bytes()).decode("utf-8"), rel_src).encode("utf-8")
    if not unit.files:
        sys.exit(f"manifest lists agent group {group!r} but {src} has no agent files")
    return unit


def hooks_unit(dest_root: Path) -> Unit:
    src = LIBRARY / "hooks"
    unit = Unit("shared:hooks", "library/hooks", dest_root / "scripts" / "hooks")
    for f in sorted(src.glob("*.py"), key=lambda p: p.name):
        note = f"# Generated from library/hooks/{f.name} by scripts/build_template.py. Edit the library copy.\n"
        unit.files[f.name] = note.encode("utf-8") + norm(f.read_bytes())
    if not unit.files:
        sys.exit(f"manifest ships hooks but {src} has none")
    return unit


def lock_path(unit: Unit) -> Path:
    # Agents share .claude/agents/ with any project-specific agents, so their
    # lock is named per group.
    if unit.name.startswith("agents:"):
        return unit.dest / f".generated-{unit.name.split(':', 1)[1]}.json"
    return unit.dest / LOCK


def load_lock(unit: Unit) -> dict[str, str]:
    p = lock_path(unit)
    if not p.is_file():
        return {}
    try:
        files = json.loads(p.read_text(encoding="utf-8")).get("files", {})
        if not isinstance(files, dict):
            raise ValueError('"files" is not a list of names and hashes')
    except (ValueError, AttributeError) as e:
        sys.exit(f"{p} can't be read ({e}). Restore it from git, then run this again.")
    base = unit.dest.resolve()
    for rel in files:  # these paths can be deleted, so none may point outside the folder
        if "\\" in rel or ":" in rel or not (base / rel).resolve().is_relative_to(base) or (base / rel).resolve() == base:
            sys.exit(f"{p} lists a path outside its own folder: {rel!r}. Nothing was changed there. "
                     "Restore the list from git, or remove the link if the file is one, then run this again.")
    return files


def plan_units(manifest: dict, dest_root: Path, root_mode: bool) -> list[Unit]:
    units: list[Unit] = []
    if root_mode:
        for name in manifest.get("root", {}).get("skills", []):
            units.append(skill_unit(name, dest_root, "claude"))
        return units
    for name, targets in manifest.get("skills", {}).items():
        for t in targets:
            if t not in TARGET_DIRS:
                sys.exit(f"skill {name!r}: unknown target {t!r}")
            units.append(skill_unit(name, dest_root, t))
    for group in manifest.get("agents", {}).get("groups", []):
        units.append(agents_unit(group, dest_root))
    if manifest.get("hooks", {}).get("ship"):
        units.append(hooks_unit(dest_root))
    return units


def classify(unit: Unit) -> dict[str, str]:
    """Status per file: ok, new, update, customized, remove, orphan-customized."""
    lock = load_lock(unit)
    status: dict[str, str] = {}
    for rel, data in unit.files.items():
        p = unit.dest / rel
        if not p.is_file():
            status[rel] = "new"
            continue
        cur = sha(p.read_bytes())
        if cur == sha(data):
            status[rel] = "ok"
        elif lock.get(rel) == cur:
            status[rel] = "update"
        else:
            status[rel] = "customized"
    for rel, h in lock.items():
        if rel in unit.files:
            continue
        p = unit.dest / rel
        if not p.is_file():
            continue
        status[rel] = "remove" if sha(p.read_bytes()) == h else "orphan-customized"
    if not unit.name.startswith("agents:") and unit.dest.is_dir():
        for p in unit.dest.rglob("*"):
            rel = p.relative_to(unit.dest).as_posix()
            if p.is_file() and rel != LOCK and rel not in status and "__pycache__" not in rel:
                status[rel] = "extra"
    return status


def write_unit(unit: Unit, status: dict[str, str], force: bool, prune: bool = False) -> None:
    """force overwrites edited generated files. prune also deletes files the generator doesn't ship."""
    lock = load_lock(unit)
    new_lock: dict[str, str] = {}
    for rel, data in unit.files.items():
        st = status[rel]
        p = unit.dest / rel
        if st in ("new", "update") or (st == "customized" and force):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            new_lock[rel] = sha(data)
        elif st == "ok":
            new_lock[rel] = sha(data)
        else:  # customized, kept: keep the old lock hash so it stays "customized"
            new_lock[rel] = lock.get(rel, "")
    for rel, st in status.items():
        p = unit.dest / rel
        if st == "remove" or (prune and st in ("orphan-customized", "extra")):
            p.unlink()
        elif st == "orphan-customized":  # stay listed, so --check keeps reporting it
            new_lock[rel] = lock[rel]
    unit.dest.mkdir(parents=True, exist_ok=True)
    lock_path(unit).write_text(
        json.dumps({"source": unit.source, "generator": "scripts/build_template.py",
                    "files": new_lock}, indent=2) + "\n", encoding="utf-8", newline="\n")


def lock_drift(unit: Unit) -> bool:
    want = {rel: sha(data) for rel, data in unit.files.items()}
    return load_lock(unit) != want


def stale_units(dest_root: Path, units: list[Unit], targets=tuple(TARGET_DIRS)) -> list[Path]:
    """Generated skill folders whose skill is no longer in the manifest.

    These are only ever listed, never deleted: they can hold someone's own
    files, or be links to another project. A copy under a new name isn't listed.
    """
    keep = {u.dest.resolve() for u in units}
    found = []
    for t in targets:
        base = dest_root / TARGET_DIRS[t]
        if not base.is_dir():
            continue
        for sub in sorted(base.iterdir()):
            if not (sub / LOCK).is_file() or sub.resolve() in keep:
                continue
            try:
                source = json.loads((sub / LOCK).read_text(encoding="utf-8")).get("source")
            except (ValueError, AttributeError):
                source = None
            if source in (None, f"library/skills/{sub.name}"):
                found.append(sub)
    return found


def report(units: list[Unit], statuses: list[dict[str, str]], stale: list[Path], root: Path) -> int:
    changes = 0
    for unit, st in zip(units, statuses):
        bad = {k: v for k, v in st.items() if v != "ok"}
        if not bad:
            continue
        changes += 1
        print(f"{unit.name}  ({unit.dest.relative_to(root).as_posix()})")
        for rel, v in sorted(bad.items()):
            print(f"    {v:18} {rel}")
    for s in stale:
        changes += 1
        print(f"stale (no longer in manifest)  {s.relative_to(root).as_posix()}  "
              "Never deleted for you: delete the folder yourself if you don't want it.")
    return changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dest", type=Path)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force", nargs="*", default=[], metavar="NAME")
    args = ap.parse_args()

    manifest = tomllib.loads((LIBRARY / "manifest.toml").read_text(encoding="utf-8"))

    if args.dest:
        dest = args.dest.resolve()
        units = plan_units(manifest, dest, root_mode=False)
        statuses = [classify(u) for u in units]
        stale = stale_units(dest, units)
        n = report(units, statuses, stale, dest)
        if not args.apply:
            print("Everything is up to date." if n == 0 else
                  "\nDry run. Rerun with --apply (and --force NAME for customized units) to write.")
            return 0
        for u, st in zip(units, statuses):
            forced = u.name in args.force or u.name.split(":", 1)[1] in args.force
            if any(v != "ok" for v in st.values()) or lock_drift(u):
                write_unit(u, st, forced, prune=forced)
        print("Applied. Customized files were kept unless forced." if n else "Nothing to apply.")
        return 0

    jobs = [(REPO / "project-template", False), (REPO, True)]
    all_units = [(root, plan_units(manifest, root, mode)) for root, mode in jobs]
    # The build writes only .claude/skills at the repo root, so look only there.
    stale = {root: stale_units(root, units, ("claude",) if root == REPO else tuple(TARGET_DIRS))
             for root, units in all_units}

    if args.check:
        drift = 0
        for root, units in all_units:
            statuses = [classify(u) for u in units]
            drift += report(units, statuses, stale[root], REPO)
            drift += sum(1 for u in units if lock_drift(u))
        print("No drift." if drift == 0 else "\nDrift found: edit library/, then run python scripts/build_template.py")
        return 1 if drift else 0

    for root, units in all_units:  # before writing anything
        for u in units:
            expected = root.resolve() / u.dest.relative_to(root)
            if u.dest.resolve() != expected:
                sys.exit(f"{expected} is a link, or is inside one, and leads to {u.dest.resolve()}. "
                         "Nothing was written. Replace the link with a real folder, then run this again.")

    for root, units in all_units:
        for u in units:
            st = classify(u)
            write_unit(u, st, force=True)
            for rel in sorted(rel for rel, v in st.items() if v in ("orphan-customized", "extra")):
                print(f"kept, not from library/  {(u.dest / rel).relative_to(REPO).as_posix()}  "
                      "Move or delete it yourself: --check fails while it's there.")
        report([], [], stale[root], REPO)
    print("Generated. Run with --check to confirm.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
