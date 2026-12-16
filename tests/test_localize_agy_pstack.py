import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import localize_agy_pstack  # noqa: E402


LOCALIZE = SCRIPTS / "localize_agy_pstack.py"


class LocalizeAgyPstackTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.plugin = Path(self.scratch.name) / "agy-pstack-next"
        self.plugin.mkdir(parents=True)
        (self.plugin / "plugin.json").write_bytes(
            json.dumps(
                {
                    "name": "pstack",
                    "version": "4.0.0",
                    "description": "English plugin description.",
                    "author": {"name": "Lauren Tan"},
                    "suggestedPrompts": ["english prompt 1"],
                },
                indent=2,
            ).encode("utf-8")
        )
        for skill_name in localize_agy_pstack.SKILL_DESCRIPTIONS:
            skill_file = self.plugin / "skills" / skill_name / "SKILL.md"
            skill_file.parent.mkdir(parents=True, exist_ok=True)
            content = (
                f"---\r\n"
                f"name: {skill_name}\r\n"
                f"description: >-\r\n"
                f"  English description for /{skill_name} and /pstack:{skill_name}.\r\n"
                f"---\r\n"
                f"\r\n"
                f"# {skill_name}\r\n"
                f"\r\n"
                f"Keep this English AI body intact.\r\n"
            )
            skill_file.write_bytes(content.encode("utf-8"))

    def run_localize(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, str(LOCALIZE), "--plugin-dir", str(self.plugin), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_every_skill_description_meets_conformance_contract(self):
        self.assertEqual(len(localize_agy_pstack.SKILL_DESCRIPTIONS), 13)
        for skill_name, lines in localize_agy_pstack.SKILL_DESCRIPTIONS.items():
            joined = " ".join(lines)
            self.assertIn(f"/pstack:{skill_name}", joined)
            self.assertIn(f"/{skill_name}", joined)

    def test_preview_apply_and_idempotency_preserve_bodies(self):
        preview = self.run_localize()
        self.assertEqual(preview["mode"], "preview")
        self.assertEqual(preview["written"], 0)
        self.assertTrue(all(item["status"] == "update" for item in preview["files"]))

        manifest_before = json.loads((self.plugin / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest_before["description"], "English plugin description.")

        applied = self.run_localize("--apply")
        self.assertEqual(applied["mode"], "apply")
        self.assertEqual(applied["written"], 14)

        manifest_after = json.loads((self.plugin / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest_after["description"], localize_agy_pstack.PLUGIN_DESCRIPTION)
        self.assertEqual(manifest_after["suggestedPrompts"], localize_agy_pstack.PLUGIN_SUGGESTED_PROMPTS)
        self.assertEqual(manifest_after["author"], {"name": "Lauren Tan"})

        poteto_raw = (self.plugin / "skills/poteto-mode/SKILL.md").read_bytes().decode("utf-8")
        self.assertIn("\r\n", poteto_raw)
        self.assertIn("name: poteto-mode\r\n", poteto_raw)
        self.assertIn("主工程编排器", poteto_raw)
        self.assertTrue(poteto_raw.endswith("Keep this English AI body intact.\r\n"))

        second = self.run_localize("--apply")
        self.assertEqual(second["written"], 0)
        self.assertTrue(all(item["status"] == "unchanged" for item in second["files"]))


if __name__ == "__main__":
    unittest.main()
