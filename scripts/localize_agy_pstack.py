#!/usr/bin/env python3
"""Localize user-facing descriptions in agy-pstack-next without altering AI prompt bodies."""

import argparse
import json
from pathlib import Path
import re
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from restore import atomic_write, reject_linked_target


PLUGIN_DESCRIPTION = "Pstack 工程工具集与原生 Swarm 工作流，适配 Antigravity 的 /swarm、/boost 与 /teamwork。"

PLUGIN_SUGGESTED_PROMPTS = [
    "/pstack:poteto-mode 先写复现失败测试，在隔离工作树中修复根因并验证通过",
    "/pstack:crucible 在隔离工作树中对比三套正交架构方案，盲评排雷并综合最优解",
    "/pstack:interrogate 尝试用可执行复现打穿当前 diff，并排查调用方与发布影响面",
]

SKILL_DESCRIPTIONS: dict[str, list[str]] = {
    "poteto-mode": [
        "主工程编排器：基于 swarm 统筹功能开发、Bug 根因修复、调用方重构、性能优化、多阶段复杂任务及按需发 PR。适用于",
        "/pstack:poteto-mode、/poteto-mode 或复杂工程任务。",
    ],
    "crucible": [
        "多方案架构对比：在隔离工作树中并行探索多套设计或可运行原型，盲评排雷后综合最优解。适用于",
        "/pstack:crucible、/crucible 或技术选型与架构方案比较。",
    ],
    "interrogate": [
        "对抗式代码审查：在隔离工作树中构造可运行复现用例来“打穿”改动，并验证调用方、协议与灰度发布影响面。适用于",
        "/pstack:interrogate、/interrogate 或高风险 diff 审查。",
    ],
    "understand": [
        "代码库深度理解：并行梳理模块当前实现（how）、结合 git/PR/文档追溯设计成因（why）或交互式讲解（teach）。适用于",
        "/pstack:understand、/understand。",
    ],
    "bro": [
        "说人话翻译器：把上一条回复或指定段落改写成零术语的大白话，通俗易懂。适用于 /pstack:bro、/bro、“说人话”或去术语解释。",
    ],
    "reframe": [
        "需求拆解与术语对齐：把模糊描述翻译成专业术语、列出候选问题、借鉴相邻领域解法并重写需求。适用于",
        "/pstack:reframe、/reframe。",
    ],
    "no-prose": [
        "提示词与规则瘦身：审计面向 AI 的自然语言规则，能用类型/Lint/测试硬约束的改成代码，剩余文案经消融测试精简。适用于",
        "/pstack:no-prose、/no-prose。",
    ],
    "typescript-best-practices": [
        "TypeScript 最佳实践：强化类型系统与边界校验规范，提供具体语法与落地模式。读写或审查 .ts/.tsx 文件时，或",
        "/pstack:typescript-best-practices、/typescript-best-practices 适用。",
    ],
    "statechart": [
        "形式化模型校验与画图：用 TLC 检查 TLA+ 模型或审计 Lean 4 证明并生成 Mermaid 图，输出最短出错路径与证明缺口。适用于",
        "/pstack:statechart、/statechart。",
    ],
    "create-verification-skill": [
        "生成项目端到端验证技能：为当前仓库创建 .agents/skills/verify-<app>/，像真实用户一样驱动并验证 UI/CLI/服务。适用于",
        "/pstack:create-verification-skill、/create-verification-skill。",
    ],
    "maintain-verification-skill": [
        "维护与校准验证技能：比对源码漂移并逐项实测功能清单，让项目的 verify 技能和功能地图保持准确。适用于",
        "/pstack:maintain-verification-skill、/maintain-verification-skill。",
    ],
    "create-formal-verification-skill": [
        "生成形式化验证技能：针对并发、重试、状态机、解析器等高风险代码生成 .agents/skills/verify-<area>-formal/ 验证套件。适用于",
        "/pstack:create-formal-verification-skill、/create-formal-verification-skill。",
    ],
    "maintain-formal-verification-skill": [
        "同步与维护形式化验证：代码变更后定位受影响提交，更新模型/断言并重跑，区分“验证漂移”还是“代码真 Bug”。适用于",
        "/pstack:maintain-formal-verification-skill、/maintain-formal-verification-skill。",
    ],
}

_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---(\r?\n|$)", re.DOTALL)
_DESCRIPTION_BLOCK_RE = re.compile(r"^description:[^\r\n]*(?:\r?\n[ \t]+[^\r\n]*)*", re.MULTILINE)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, help="Explicit target user directory; useful for isolated testing")
    parser.add_argument("--plugin-dir", type=Path, help="Explicit agy-pstack-next plugin directory")
    parser.add_argument("--apply", action="store_true", help="Write the previewed localization changes")
    return parser.parse_args(argv)


def resolve_plugin_dir(args) -> Path:
    if args.plugin_dir is not None:
        return args.plugin_dir.expanduser().absolute()
    home = (args.home or Path.home()).expanduser().absolute()
    plugins = home / ".gemini/config/plugins"
    return plugins / "pstack" if (plugins / "pstack/plugin.json").is_file() else plugins / "agy-pstack-next"


def render_skill_content(raw_bytes: bytes, lines: list[str], skill_path: Path) -> bytes:
    """Replace only the frontmatter description block while preserving newline style and body."""
    text = raw_bytes.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    match = _FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError(f"Missing YAML frontmatter in {skill_path}")
    frontmatter, closing_sep = match.group(1), match.group(2)
    rest = text[match.end() :]
    block = f"description: >-{newline}" + newline.join(f"  {line}" for line in lines)
    updated_fm, count = _DESCRIPTION_BLOCK_RE.subn(lambda _m: block, frontmatter, count=1)
    if count != 1:
        raise ValueError(f"Missing description field in {skill_path}")
    return f"---{newline}{updated_fm}{newline}---{closing_sep}{rest}".encode("utf-8")


def render_plugin_json(raw_bytes: bytes, plugin_json_path: Path) -> bytes:
    """Update only description and suggestedPrompts in plugin.json."""
    text = raw_bytes.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    trailing = newline if text.endswith("\n") else ""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise ValueError(f"Invalid JSON in {plugin_json_path}: {err}") from err
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {plugin_json_path}")
    data["description"] = PLUGIN_DESCRIPTION
    data["suggestedPrompts"] = PLUGIN_SUGGESTED_PROMPTS
    formatted = json.dumps(data, ensure_ascii=False, indent=2)
    if newline != "\n":
        formatted = formatted.replace("\n", newline)
    return (formatted + trailing).encode("utf-8")


def build_plan(plugin_dir: Path) -> list[tuple[Path, bytes, bytes, str]]:
    reject_linked_target(plugin_dir)
    if not plugin_dir.is_dir():
        raise ValueError(f"Plugin directory not found: {plugin_dir}")

    targets: list[tuple[Path, object]] = [
        (plugin_dir / "plugin.json", render_plugin_json),
    ]
    for skill_name, lines in SKILL_DESCRIPTIONS.items():
        skill_path = plugin_dir / "skills" / skill_name / "SKILL.md"
        targets.append((skill_path, lambda raw, p=skill_path, l=lines: render_skill_content(raw, l, p)))

    plan: list[tuple[Path, bytes, bytes, str]] = []
    for path, renderer in targets:
        reject_linked_target(path)
        if not path.is_file():
            raise ValueError(f"Expected plugin file not found: {path}")
        previous = path.read_bytes()
        updated = renderer(previous, path) if renderer is render_plugin_json else renderer(previous)
        status = "unchanged" if updated == previous else "update"
        plan.append((path, previous, updated, status))
    return plan


def run(args):
    plugin_dir = resolve_plugin_dir(args)
    plan = build_plan(plugin_dir)
    result = {
        "mode": "apply" if args.apply else "preview",
        "pluginDir": str(plugin_dir),
        "files": [{"file": str(path.relative_to(plugin_dir)), "status": status} for path, _prev, _upd, status in plan],
        "written": 0,
    }
    if not args.apply:
        return result, 0
    for path, previous, updated, status in plan:
        if status == "unchanged":
            continue
        reject_linked_target(path)
        if path.read_bytes() != previous:
            raise ValueError(f"Target changed after preview: {path}")
        atomic_write(path, updated)
        result["written"] += 1
    return result, 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    try:
        result, code = run(args)
    except (OSError, ValueError) as error:
        result, code = {"error": str(error)}, 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
