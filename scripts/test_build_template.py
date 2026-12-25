"""Tests for build_template.py. Run: python scripts/test_build_template.py"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class BuildTemplate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "repo"
        for d in ("library", "project-template", "scripts", ".claude"):
            shutil.copytree(REPO / d, self.repo / d)
        self.project = self.tmp / "project"
        shutil.copytree(REPO / "project-template", self.project)

    def build(self, *args):
        return subprocess.run([sys.executable, str(self.repo / "scripts" / "build_template.py"), *map(str, args)],
                              capture_output=True, text=True)

    def test_lock_cannot_delete_outside_its_folder(self):
        victim = self.tmp / "victim.txt"
        victim.write_bytes(b"keep")
        lock = self.project / ".claude/skills/checkpoint/.generated.json"
        original = lock.read_text(encoding="utf-8")
        for rel in ("../../../../victim.txt", str(victim), "..\\..\\..\\..\\victim.txt", "x/../../../../../victim.txt", "."):
            data = json.loads(original)
            data["files"][rel] = hashlib.sha256(b"keep").hexdigest()
            lock.write_text(json.dumps(data), encoding="utf-8")
            r = self.build("--dest", self.project, "--apply")
            self.assertTrue(victim.is_file(), rel)
            self.assertNotEqual(r.returncode, 0, rel)
            self.assertIn("outside its own folder", r.stderr)

    def test_normal_removal_still_works(self):
        lock = self.project / ".claude/skills/checkpoint/.generated.json"
        old = lock.parent / "old.md"
        old.write_bytes(b"old")
        data = json.loads(lock.read_text(encoding="utf-8"))
        data["files"]["old.md"] = hashlib.sha256(b"old").hexdigest()
        lock.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.build("--dest", self.project, "--apply").returncode, 0)
        self.assertFalse(old.exists())

    def test_missing_agents_stop_the_build(self):
        shutil.rmtree(self.repo / "library/agents/dev-team")
        r = self.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("has no agent files", r.stderr)
        self.assertTrue((self.repo / "project-template/.claude/agents/coder.md").is_file())

    def drop_checkpoint(self):
        manifest = self.repo / "library/manifest.toml"
        text = manifest.read_text(encoding="utf-8")
        manifest.write_text(text.replace('"end-of-day", "checkpoint"]', '"end-of-day"]'), encoding="utf-8")
        return self.repo / ".claude/skills/checkpoint"

    def test_a_copy_under_a_new_name_is_kept(self):
        copy = self.repo / ".claude/skills/my-checkpoint"
        shutil.copytree(self.repo / ".claude/skills/checkpoint", copy)
        (copy / "notes.md").write_text("mine", encoding="utf-8")
        self.assertEqual(self.build("--check").returncode, 0)
        self.assertEqual(self.build().returncode, 0)
        self.assertTrue((copy / "notes.md").is_file() and (copy / "SKILL.md").is_file())

    def contents(self, folder):
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def test_dropped_skill_is_listed_and_never_deleted(self):
        folder = self.drop_checkpoint()
        (folder / "notes.md").write_text("mine", encoding="utf-8")
        before = self.contents(folder)
        for args in ((), ("--check",)):
            r = self.build(*args)
            self.assertIn("stale", r.stdout)
            self.assertIn(".claude/skills/checkpoint", r.stdout)
            self.assertEqual(self.contents(folder), before)
        self.assertEqual(r.returncode, 1)
        shutil.rmtree(folder)
        self.assertEqual(self.build("--check").returncode, 0)

    def test_dropped_skill_in_the_template_is_listed_and_never_deleted(self):
        shipped = sorted((self.repo / "project-template/.agents/skills").iterdir())[0]
        folder = shipped.with_name("old")
        shutil.copytree(shipped, folder)
        lock = folder / ".generated.json"
        lock.write_text(lock.read_text(encoding="utf-8").replace(f"skills/{shipped.name}", "skills/old"), encoding="utf-8")
        before = self.contents(folder)
        self.assertIn("project-template/.agents/skills/old", self.build().stdout)
        self.assertEqual(self.contents(folder), before)
        self.assertEqual(self.build("--check").returncode, 1)

    def test_own_file_inside_a_shipped_skill_is_kept(self):
        own = self.repo / ".claude/skills/checkpoint/notes.md"
        own.write_text("mine", encoding="utf-8")
        self.assertIn("checkpoint/notes.md", self.build().stdout)
        self.assertTrue(own.is_file())
        self.assertEqual(self.build("--check").returncode, 1)

    def test_codex_skills_at_the_repo_root_are_left_alone(self):
        shutil.copytree(self.repo / "project-template/.agents", self.repo / ".agents")
        before = self.contents(self.repo / ".agents")
        self.assertEqual(self.build().returncode, 0)
        self.assertEqual(self.contents(self.repo / ".agents"), before)
        self.assertEqual(self.build("--check").returncode, 0)

    def test_edited_copy_of_a_removed_agent_stays_reported(self):
        (self.repo / "library/agents/dev-team/manager.md").unlink()
        copy = self.repo / "project-template/.claude/agents/manager.md"
        copy.write_text("edited", encoding="utf-8")
        for _ in range(2):
            self.assertIn("manager.md", self.build().stdout)
            r = self.build("--check")
            self.assertEqual(r.returncode, 1)
            self.assertIn("manager.md", r.stdout)
        self.assertEqual(copy.read_text(encoding="utf-8"), "edited")
        copy.unlink()
        self.build()
        self.assertEqual(self.build("--check").returncode, 0)

    def test_linked_skills_folder_stops_the_build(self):
        outside = self.tmp / "other"
        shutil.copytree(self.project / ".claude/skills", outside)
        skills = self.repo / ".claude/skills"
        shutil.rmtree(skills)
        try:
            skills.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("this computer can't make links")
        (outside / "checkpoint/SKILL.md").write_text("edited", encoding="utf-8")
        before = self.contents(self.tmp)
        r = self.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("is a link", r.stderr)
        self.assertEqual(self.contents(self.tmp), before)

    def test_unreadable_lock_stops_with_a_reason(self):
        lock = self.project / ".claude/skills/checkpoint/.generated.json"
        for text in ("null", "[]", "{broken", '{"files": []}'):
            lock.write_text(text, encoding="utf-8")
            r = self.build("--dest", self.project, "--apply")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("can't be read", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_agents_lock_cannot_delete_outside_its_folder(self):
        victim = self.project / "AGENTS.md"
        lock = self.project / ".claude/agents/.generated-dev-team.json"
        data = json.loads(lock.read_text(encoding="utf-8"))
        data["files"]["../../AGENTS.md"] = hashlib.sha256(victim.read_bytes()).hexdigest()
        lock.write_text(json.dumps(data), encoding="utf-8")
        self.assertNotEqual(self.build("--dest", self.project, "--apply").returncode, 0)
        self.assertTrue(victim.is_file())


if __name__ == "__main__":
    unittest.main()
