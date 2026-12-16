import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


DOCTOR = Path(__file__).resolve().parents[1] / 'scripts/doctor.py'


class DoctorTests(unittest.TestCase):
    def test_later_skill_selector_wins_without_exposing_other_config(self):
        with tempfile.TemporaryDirectory() as scratch:
            home = Path(scratch)
            legacy = home / '.codex/skills/agent-desktop/SKILL.md'
            legacy.parent.mkdir(parents=True)
            legacy.write_text('existing tool', encoding='utf-8')
            config = home / '.codex/config.toml'
            config.write_text('private_setting = "do-not-print-this-value"\n'
                              '[[skills.config]]\nname = "agent-desktop"\nenabled = false\n'
                              '[[skills.config]]\nname = "agent-desktop"\nenabled = true\n', encoding='utf-8')
            before = config.read_bytes()
            result = subprocess.run([sys.executable, str(DOCTOR), '--home', str(home)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('agent-desktop', json.loads(result.stdout)['legacySkillsPossiblyEnabled'])
            self.assertNotIn('do-not-print-this-value', result.stdout)
            self.assertEqual(config.read_bytes(), before)

    def test_reports_antigravity_and_pstack_auto_isolation(self):
        with tempfile.TemporaryDirectory() as scratch:
            home = Path(scratch)
            gemini_rules = home / '.gemini/config/GEMINI.md'
            gemini_rules.parent.mkdir(parents=True)
            gemini_rules.write_text('# GEMINI', encoding='utf-8')
            plugin_json = home / '.gemini/config/plugins/agy-pstack-next/plugin.json'
            plugin_json.parent.mkdir(parents=True)
            plugin_json.write_text(json.dumps({'name': 'pstack', 'version': '4.0.0'}), encoding='utf-8')
            codex_pstack = home / '.codex/skills/pstack-auto/SKILL.md'
            codex_pstack.parent.mkdir(parents=True)
            codex_pstack.write_text('# codex only', encoding='utf-8')

            result = subprocess.run([sys.executable, str(DOCTOR), '--home', str(home)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload['antigravityRulesPresent'])
            self.assertEqual(payload['antigravityPstackVersion'], '4.0.0')
            self.assertTrue(payload['codexPstackAutoIsolated'])

            shared_pstack = home / '.agents/skills/pstack-auto/SKILL.md'
            shared_pstack.parent.mkdir(parents=True)
            shared_pstack.write_text('# leaked', encoding='utf-8')
            result2 = subprocess.run([sys.executable, str(DOCTOR), '--home', str(home)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result2.returncode, 0, result2.stderr)
            self.assertFalse(json.loads(result2.stdout)['codexPstackAutoIsolated'])


if __name__ == '__main__':
    unittest.main()
