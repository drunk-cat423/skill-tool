#!/usr/bin/env python3
"""Preview or apply Chinese display descriptions to an installed Codex pstack."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from restore import atomic_write, reject_linked_target


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, help='Explicit user home for isolated testing')
    parser.add_argument('--plugin-dir', type=Path, help='Explicit plugin root (required if multiple versions exist)')
    parser.add_argument('--translations', type=Path, default=SCRIPTS_DIR / 'codex_pstack_zh.json')
    parser.add_argument('--apply', action='store_true', help='Back up originals and write changes')
    return parser.parse_args(argv)


def resolve_paths(args):
    home = (args.home or Path.home()).expanduser().absolute()
    codex_home = home / '.codex'
    if args.home is None and os.environ.get('CODEX_HOME'):
        codex_home = Path(os.environ['CODEX_HOME']).expanduser().absolute()
    if args.plugin_dir:
        plugin_dir = args.plugin_dir.expanduser().absolute()
    else:
        cache = codex_home / 'plugins' / 'cache' / 'codex-pstack' / 'pstack'
        reject_linked_target(cache)
        versions = sorted(path for path in cache.iterdir() if path.is_dir()) if cache.is_dir() else []
        if len(versions) != 1:
            raise ValueError(f'Expected one installed pstack version, found {len(versions)}; specify --plugin-dir')
        plugin_dir = versions[0]
    reject_linked_target(plugin_dir)
    if not plugin_dir.is_dir():
        raise ValueError(f'Plugin directory not found: {plugin_dir}')
    return codex_home, plugin_dir


def load_translations(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or not isinstance(data.get('plugin'), dict) or not isinstance(data.get('skills'), dict):
        raise ValueError('Translations must contain plugin and skills objects')
    for key in ('description', 'shortDescription', 'longDescription', 'defaultPrompt'):
        if not isinstance(data['plugin'].get(key), str) or not data['plugin'][key]:
            raise ValueError(f'Missing plugin translation: {key}')
    if any(not isinstance(value, str) or not value for value in data['skills'].values()):
        raise ValueError('Skill translations must be nonempty strings')
    return data


def render_plugin_json(raw, translations, path):
    text = raw.decode('utf-8')
    data = json.loads(text)
    if not isinstance(data, dict) or data.get('name') != 'pstack' or not isinstance(data.get('interface'), dict):
        raise ValueError(f'Unexpected pstack manifest: {path}')
    if not isinstance(data.get('description'), str):
        raise ValueError(f'Missing manifest description: {path}')
    data['description'] = translations['description']
    for key in ('shortDescription', 'longDescription', 'defaultPrompt'):
        if not isinstance(data['interface'].get(key), str):
            raise ValueError(f'Missing interface field {key}: {path}')
        data['interface'][key] = translations[key]
    # Already-localized files must remain byte-identical, even if externally formatted.
    if data == json.loads(text):
        return raw
    newline = '\r\n' if '\r\n' in text else '\n'
    rendered = json.dumps(data, ensure_ascii=False, indent=2).replace('\n', newline)
    return (rendered + (newline if text.endswith('\n') else '')).encode('utf-8')


def render_skill_content(raw, translation, path):
    text = raw.decode('utf-8')
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip('\r\n') != '---':
        raise ValueError(f'Missing YAML frontmatter: {path}')
    closing = next((i for i in range(1, len(lines)) if lines[i].rstrip('\r\n') == '---'), None)
    if closing is None:
        raise ValueError(f'Unclosed YAML frontmatter: {path}')
    matches = [i for i in range(1, closing) if lines[i].startswith('description:')]
    if len(matches) != 1:
        raise ValueError(f'Expected one description field: {path}')
    index = matches[0]
    value = lines[index][len('description:'):].strip()
    if not value or value[0] in '|>&*!{[':
        raise ValueError(f'Unsupported description format; no files written: {path}')
    # Refuse folded scalars and quoted/plain continuations rather than leaving stale YAML.
    for line in lines[index + 1:closing]:
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if line[0].isspace() or not re.match(r'[A-Za-z_][\w-]*\s*:', line):
            raise ValueError(f'Multiline description is unsupported; no files written: {path}')
        break
    ending = '\r\n' if lines[index].endswith('\r\n') else '\n' if lines[index].endswith('\n') else ''
    lines[index] = 'description: ' + json.dumps(translation, ensure_ascii=False) + ending
    return ''.join(lines).encode('utf-8')


def build_plan(plugin_dir, translations):
    targets = [(plugin_dir / '.codex-plugin' / 'plugin.json', translations['plugin'])]
    skipped = []
    skills_dir = plugin_dir / '.agents' / 'skills'
    reject_linked_target(skills_dir)
    if not skills_dir.is_dir():
        raise ValueError(f'Missing skills directory: {skills_dir}')
    for directory in sorted(skills_dir.iterdir()):
        if not directory.is_dir():
            continue
        reject_linked_target(directory)
        path = directory / 'SKILL.md'
        if not path.exists():
            continue
        if directory.name not in translations['skills']:
            skipped.append(directory.name)
            continue
        targets.append((path, translations['skills'][directory.name]))
    plan = []
    for path, translation in targets:
        reject_linked_target(path)
        previous = path.read_bytes()
        renderer = render_plugin_json if path.name == 'plugin.json' else render_skill_content
        updated = renderer(previous, translation, path)
        plan.append((path, previous, updated))
    return plan, skipped


def run(args):
    codex_home, plugin_dir = resolve_paths(args)
    translations = load_translations(args.translations)
    plan, skipped = build_plan(plugin_dir, translations)
    changes = [item for item in plan if item[1] != item[2]]
    result = {'mode': 'apply' if args.apply else 'preview', 'pluginDir': str(plugin_dir),
              'files': [{'file': str(path.relative_to(plugin_dir)), 'status': 'unchanged' if old == new else 'update'} for path, old, new in plan],
              'skippedSkills': skipped, 'changed': len(changes), 'backup': None, 'written': 0}
    if not args.apply or not changes:
        return result, 0
    for path, previous, _updated in changes:
        reject_linked_target(path)
        if path.read_bytes() != previous:
            raise ValueError(f'Target changed after preview: {path}')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    backup = codex_home / 'backups' / 'pstack-localization' / stamp
    reject_linked_target(backup)
    records = []
    for path, previous, _updated in changes:
        saved = backup / path.relative_to(plugin_dir)
        reject_linked_target(saved)
        atomic_write(saved, previous)
        records.append({'target': str(path), 'backup': str(saved), 'sha256': hashlib.sha256(previous).hexdigest()})
    atomic_write(backup / 'manifest.json', json.dumps(records, ensure_ascii=False, indent=2).encode('utf-8'))
    result['backup'] = str(backup)
    for path, previous, updated in changes:
        reject_linked_target(path)
        if path.read_bytes() != previous:
            raise ValueError(f'Target changed before write: {path}; backup: {backup}')
        atomic_write(path, updated)
        result['written'] += 1
    return result, 0


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args = parse_args()
    try:
        result, code = run(args)
    except (OSError, ValueError) as error:
        result, code = {'error': str(error), 'note': 'On mid-apply failure, inspect backups and targets before retrying.'}, 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
