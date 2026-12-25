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

    def test_skill_dropped_from_root_list_is_reported_and_removed(self):
        manifest = self.repo / "library/manifest.toml"
        text = manifest.read_text(encoding="utf-8")
        self.assertIn('"end-of-day", "checkpoint"]', text)
        manifest.write_text(text.replace('"end-of-day", "checkpoint"]', '"end-of-day"]'), encoding="utf-8")
        own = self.repo / ".claude/skills/mine/SKILL.md"
        own.parent.mkdir()
        own.write_text("mine", encoding="utf-8")
        r = self.build("--check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("stale", r.stdout)
        self.assertEqual(self.build().returncode, 0)
        self.assertFalse((self.repo / ".claude/skills/checkpoint").exists())
        self.assertTrue(own.is_file())
        self.assertEqual(self.build("--check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
