import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/localize_codex_pstack.py'


class CodexLocalizationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.plugin = self.home / '.codex/plugins/cache/codex-pstack/pstack/0.15.51'
        self.manifest = self.plugin / '.codex-plugin/plugin.json'
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text(json.dumps({
            'name': 'pstack', 'description': 'English', 'version': '0.15.51',
            'interface': {'shortDescription': 'Short', 'longDescription': 'Long', 'defaultPrompt': 'Go'},
        }), encoding='utf-8')
        self.skill = self.plugin / '.agents/skills/poteto-mode/SKILL.md'
        self.skill.parent.mkdir(parents=True)
        self.skill.write_bytes(b'---\r\nname: poteto-mode\r\ndescription: English\r\n---\r\nBody\r\n')

    def localize(self, *args, expected=0):
        result = subprocess.run([sys.executable, str(SCRIPT), '--home', str(self.home), *args],
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_preview_apply_backup_and_repeat(self):
        unknown = self.skill.parents[1] / 'new-skill/SKILL.md'
        unknown.parent.mkdir()
        unknown.write_bytes(b'unknown')
        original = self.skill.read_bytes()
        self.assertEqual(self.localize()['changed'], 2)
        self.assertEqual(self.skill.read_bytes(), original)
        result = self.localize('--apply')
        self.assertEqual(result['written'], 2)
        self.assertEqual(result['skippedSkills'], ['new-skill'])
        self.assertEqual(unknown.read_bytes(), b'unknown')
        backup = Path(result['backup']) / self.skill.relative_to(self.plugin)
        self.assertEqual(backup.read_bytes(), original)
        localized = self.skill.read_bytes()
        self.assertIn('工作流'.encode(), localized)
        self.assertTrue(localized.endswith(b'\r\n---\r\nBody\r\n'))
        manifest = json.loads(self.manifest.read_bytes())
        self.assertEqual(manifest['version'], '0.15.51')
        self.assertIn('$pstack:poteto-mode', manifest['interface']['defaultPrompt'])
        self.assertEqual(self.localize('--apply')['written'], 0)

    def test_unsupported_description_leaves_manifest_untouched(self):
        original = self.manifest.read_bytes()
        self.skill.write_bytes(b'---\nname: poteto-mode\ndescription: >-\n  line\n---\n')
        self.localize('--apply', expected=1)
        self.assertEqual(self.manifest.read_bytes(), original)
