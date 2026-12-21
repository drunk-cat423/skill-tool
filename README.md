# 我的 Agent 开发环境恢复包

> **2026-12-21 更新**　[Codex 两档分工、全局规则与路径速查](docs/agent-setup-2026-12.md) 记录了这次 Windows 配置。要恢复 Astra 主控、Luna 执行的方案，请先看这份记录。仓库的恢复模板仍是旧版，直接应用会带回旧的角色分工。

换电脑或换 agent 时，用这个仓库恢复工具选择、个人规则和可复用的操作方法。Windows 是已实测的平台；macOS 有官方安装路径与配置说明，但本仓库尚未在 macOS 实机验证。Linux 可使用 Cua Driver；Ego Lite 是否有对应构建必须先看官网，不承诺可用。

## 给新 agent 的第一句话

克隆此仓库后，在仓库目录开启聊天，发送：

> 阅读 skills/restore-dev-environment/SKILL.md 和 docs/agent-setup-2026-12.md，帮我恢复这套开发环境。先检测系统和 agent，预览计划并保留已有配置。Codex 用两档分工，Claude Code 保持独立。网页用 Ego Lite，原生桌面用 cua.ai Cua Driver，不抢真实鼠标和焦点。按本机实际能力验证，不迁移凭证或浏览器登录态。

这个入口可以由任意具备文件和命令行能力的 agent 直接读取，不要求先有 Skill 安装器。

## 自己操作：Windows + Codex

需要 Git、Python 3.11+、Codex。下列命令都在克隆后的仓库根目录运行。

```powershell
git clone https://github.com/drunk-cat423/skill-tool.git
cd skill-tool
python scripts/restore.py --with-pstack
```

以上命令只预览恢复计划。要沿用旧模板，核对差异后运行 `python scripts/restore.py --with-pstack --apply`。要使用两档分工，先按[配置记录](docs/agent-setup-2026-12.md)合并个人规则和角色表。恢复器不会改写 `config.toml`。相同内容重复执行不写文件，遇到差异会整体拒绝。只有明确允许替换时才加 `--overwrite`，它会先备份。

如果目标 Skill 或其父目录是 symlink/junction，脚本会拒绝通过链接写入，即使加 --overwrite 也不会绕过。已有官方 Ego Skill 的机器可能遇到这一情况，应保留官方 Skill 并由 agent 单独合并其余规则，不把供应商目录替换成本仓库入口。

然后完成工具安装和接入：

1. [安装 Ego Lite 并完成首次引导](docs/ego-lite.md)。Windows 从官网下载并安装，没有在此伪造一键安装脚本。
2. [安装 Cua Driver，并仅接入要使用的 agent](docs/cua-driver.md)。官方 `connect --client codex` 会安装其正式 Skill 并注册 MCP。
3. 按 [pstack 设置](docs/pstack.md)安装插件并按需汉化。恢复时加 `--with-pstack` 只会额外安装角色偏好。
4. 重启 agent，执行 [验收清单](docs/verification.md)。官方工具的提示、帮助和权限要求优先于本文的历史样例。

## Antigravity (agy)

要保留旧对话，见[把 AGY 聊天迁到 Codex 并在 Orca 里续聊](docs/agy-chat-migration.md)。下面的环境恢复命令不处理聊天历史。

Antigravity 全局规则位于 `~/.gemini/config/GEMINI.md`，可与 Codex 共享 `~/.agents/skills/`。两个宿主分别安装各自的 pstack 插件。

```powershell
python scripts/restore.py --agent antigravity
python scripts/restore.py --agent antigravity --apply
agy plugin install https://github.com/pstack-ports/agy-pstack-next
python scripts/localize_agy_pstack.py --apply
```

- `restore.py --agent antigravity --apply` 会安装 `templates/GEMINI.md` 和共享工具技能。全局规则直接读取 Antigravity 插件中的 `poteto-mode`。
- `localize_agy_pstack.py` 先预览（不加 `--apply` 仅输出 JSON），加上 `--apply` 后仅汉化斜杠菜单和插件详情页展示用的 `description` 与 `suggestedPrompts`，不改写任何给 AI 执行的英文正文。

## 换成 Claude Code 或其他 agent

恢复脚本也支持 Claude Code 的规则和 Skill 位置：

```sh
python scripts/restore.py --agent claude
python scripts/restore.py --agent claude --apply
```

其他 agent 使用其文档确认过的路径，显式传入，不猜配置目录：

```sh
python scripts/restore.py --agent generic --rules-file /absolute/path/to/agent-rules.md --skills-dir /absolute/path/to/skills
```

确认计划后加 `--apply`。Cursor 的 `.mdc` 头、其他 agent 的指令注册、模型路由及 MCP 注册仍按对应宿主执行，见 [跨 agent 适配](docs/other-agents.md)。`--with-pstack` 仅支持 Codex，其他版本使用各自 port 与 setup。

## 默认分工

| 用途 | 默认工具 |
|---|---|
| 搜索、打开原始网页、页面交互 | Ego Lite / ego-browser |
| Windows/macOS/Linux 原生应用、系统窗口、文件选择框 | cua.ai Cua Driver |
| 非琐碎工程任务 | 全局规则直接读取已安装插件的 poteto-mode。模型分工见 [pstack 设置](docs/pstack.md) |
| 桌面输入 | 先精确窗口、语义元素、background；禁止自动前台回退 |
| Codex 派工 | Astra 主控，边界明确的执行任务交给 Luna。见[角色与配置路径](docs/agent-setup-2026-12.md) |

Cua Driver 与 Codex 内置 Computer Use 不是同一产品。Vercel agent-desktop 保留为可选旧工具，不再默认选用；不要让两个控制器同时操作同一桌面。

## 包含什么

- `skills/restore-dev-environment/`：恢复入口。
- `skills/ego-browser/`：本仓库编写的轻量入口，实际 API 指引由安装版本的 `ego-browser skill` 提供；不冒充供应商完整 Skill。
- `skills/setup-cua-driver/`：安装、接入、冲突处理和验收指引。实际操作使用官方安装的 `cua-driver` Skill。
- `scripts/localize_codex_pstack.py` 和 `scripts/codex_pstack_zh.json` 用于汉化 Codex 技能菜单和插件详情，写入前备份原文件。
- [`templates/AGENTS.md`](templates/AGENTS.md)：Codex 的用户级规则。
- [`templates/CLAUDE.md`](templates/CLAUDE.md)：Claude Code 的用户级规则，也用作其他 agent 的通用模板。
- [`templates/GEMINI.md`](templates/GEMINI.md)：Antigravity 的用户级规则（含 `agy-pstack-next` 自动路由与宿主适配约束）。
- `templates/pstack-models.md` 保存旧版 Sol、Luna 和百炼 DS 分工。恢复前对照[两档配置记录](docs/agent-setup-2026-12.md)确认目标方案。
- `scripts/restore.py`：有预览、冲突检查和备份的文件恢复器。
- `scripts/localize_agy_pstack.py`：只汉化 Antigravity `agy-pstack-next` 插件展示用简介的幂等工具。
- `scripts/doctor.py`：只读检查工具是否存在及 Codex/Antigravity 配置状态，不输出凭证，不启动 GUI。

本仓库不保存 auth.json、完整 config.toml、MCP 令牌、浏览器 profile、cookie、代理订阅、GUI 主题或 Codex 内置运行时路径。账号登录和系统授权在新机器上重新完成。

## 检查恢复状态

```sh
python scripts/doctor.py
python -m unittest discover -s tests -v
```

doctor 的成功仅表示发现了命令或文件；真实网页及桌面操作必须按验收清单另测。来源及本机实测范围见 [sources.md](docs/sources.md)。
