# Codex 与 Claude Code 配置记录

2026-12-21 在 Windows 上核对。Codex 用 Astra 做判断和验收，Luna 做边界明确的执行任务。Claude Code 独立运行，沿用自己的模型、推理设置和连接。

> **换机前先看这里。** 本文记录本机生效的配置。仓库里的 [Codex 规则模板](../templates/AGENTS.md)、[Claude Code 规则模板](../templates/CLAUDE.md) 和 [pstack 角色模板](../templates/pstack-models.md) 仍是旧版本。恢复器不会自动装好下面的两档方案。先预览和比对，保留本机已有配置，避免用旧模板覆盖。

## 一次任务怎么分工

例如修复“任务重试后发了两次通知”。根因还不清楚时，Astra 先查调用链，决定在哪里处理重复请求。确定接口、可改文件和验收用例后，Luna 实现并跑用例。若发现必须改数据库结构，Luna 把证据交回 Astra。最终由 Astra 核对改动和实际发送次数。

| 职责 | 本机模型和强度 | 执行边界 |
|---|---|---|
| Codex 主会话 | `gpt-6.3-astra` · `high` | 理解需求、定位问题、定方案、拆分、整合和最终验收 |
| `luna_coder` | `gpt-6-luna` · `high` | 目标、做法、读写范围和验收方法都明确后，负责检索、实现、迁移或验证 |
| `astra_advisor` | `gpt-6.3-astra` · `high` | 与主会话同档，仅在需要独立复核时启用，保持只读 |

旧的 `explorer`、`reviewer` 和 `sol_coder` 自定义角色已归档。Codex 不再自动转给 Sol、Terra、DeepSeek 或其他供应商。Luna 不可用时，主控在授权范围内接手并说明。同模型复核不能算跨厂商评审。

## 配置放在哪里

下表用 `~` 表示用户主目录。Codex 一栏按默认主目录举例。设置过 `CODEX_HOME` 时，先核对实际路径。

| 要查的内容 | 路径 |
|---|---|
| Codex 个人规则 | `~/.codex/AGENTS.md` |
| 主模型、强度、并发和技能菜单 | `~/.codex/config.toml` |
| Codex 具名角色 | `~/.codex/agents/luna_coder.toml`、`~/.codex/agents/astra_advisor.toml` |
| pstack 项目配置 | 项目根目录下的 `.codex/pstack-models.md`，优先于个人配置 |
| pstack 个人配置 | `~/.codex/pstack-models.md` |
| 旧工具兼容路径 | `~/.agents/pstack-models.md`，本机与上一行是同一文件的两个硬链接 |
| Claude Code 个人规则和角色偏好 | `~/.claude/CLAUDE.md`、`~/.claude/rules/pstack-models.md` |
| 个人技能 | Codex 用 `~/.codex/skills/`，共享目录为 `~/.agents/skills/`，Claude Code 用 `~/.claude/skills/` |
| 本机只读体检脚本 | `~/.agents/scripts/check-agent-config.py`，没有随本仓库分发 |
| 本机改动前的备份 | `~/.codex/backups/`，按批次保存，只留在本地 |

[恢复器](../scripts/restore.py) 的 `--with-pstack` 仍把旧模板放到兼容路径。新机器上两个路径可能是不同文件。先检查项目覆盖，再比较两份个人配置。备份并合并差异后，以 Codex 路径为准。只有旧工具仍依赖旧路径时才需要兼容链接。编辑器若通过替换文件保存，硬链接可能断开。

## 全局规则改了什么

两边共用的偏好和操作边界写在各自的全局指令中。仓库根目录的 [AGENTS.md](../AGENTS.md) 只约束本仓库的维护工作。

- 全局指令写职责、触发条件和权限。具体模型版本和推理档位留在配置文件里。主会话可执行任务，只有顾问角色受只读约束。
- 非琐碎工程任务直接读取 `poteto-mode`。普通问答和简单修改直接处理。读写或审查 `.ts`、`.tsx` 时按需读取 `typescript-best-practices`，沿用项目风格。
- 联网和网页交互使用 [Ego Lite](ego-lite.md)，原生桌面和系统文件选择使用 [Cua Driver](cua-driver.md)。后台执行，不抢焦点，不自动切前台。委派时传递同样的限制。
- 每个新 PR 都需单独授权。修改项目依赖清单或 CI/CD 前先确认。保留原始数据、历史和失败状态，不擅自重试、发布或切换代理。检查配置只读取必要字段。
- Claude Code 的角色继承当前宿主。用 `claude plugin list` 确认插件实际位置，避免照抄插件里写给 Cursor 的路径。Codex 的两档配置不改变 Claude Code 的独立连接。

下面这段可以合并到用户级 `AGENTS.md` 的「模型与协作」一节。合并时移除与它冲突的旧分工，保留项目自身的权限限制。

```markdown
## 模型与协作

- 主控理解需求、定位根因、选择方案并最终验收。主模型读 `~/.codex/config.toml`。
- 目标、做法、读写范围和验收条件明确后交给 `luna_coder`。需要新决策或扩大范围时交回主控。
- 独立复核按需使用只读的 `astra_advisor`。具名角色的模型与强度读 `~/.codex/agents/` 下的对应 TOML。
- 子任务不再委派，并行任务的写入范围不重叠。执行者不可用时由主控接手并说明，不改用其他供应商。
```

Windows 的稳定入口是 `~/.local/share/ego/active_version_dir/ego-browser.exe` 和 `%LOCALAPPDATA%/Programs/Cua/cua-driver/bin/cua-driver.exe`。网页任务结束时等待 `await task.finish({ keep: [] })` 成功，桌面任务只清理自己创建的会话。

清理时归档了 Claude Code 的 7 个失效链接。`restore-dev-environment` 和 `setup-cua-driver` 在共享目录各保留一份，Claude Code 通过 Windows 目录联接访问。恢复器会拒绝穿过目录联接写入，遇到冲突应先检查真实目标。

## Codex 配置摘录

下列字段来自本机，合并时保留其他设置。已有 `[agents]` 段时只核对相应键。前两个键属于文件顶层。

```toml
model = "gpt-6.3-astra"
model_reasoning_effort = "high"

[agents]
enabled = true
max_concurrent_threads_per_session = 5
max_depth = 1
```

并发上限为 5，不要求每次开满。两个具名角色的 TOML 都设置了 `[agents]` 下的 `enabled = false`，防止子任务继续委派。顾问另设 `sandbox_mode = "read-only"`。Astra 委派以顾问配置的强度为上限，宿主无法遵守时不启动该委派。

### pstack 的 9 个角色项

`# budget: large` 保留显式强度，避免旧版预算把角色再降一档。角色行表明谁负责判断，具体实施仍按任务边界拆分。

```text
# defaults: 3
# budget: large

feature, refactoring: gpt-6.3-astra high
bug-fix: gpt-6.3-astra high
perf-issue: gpt-6.3-astra high
hillclimb: gpt-6.3-astra high
judgment and prose: gpt-6.3-astra high
arena runners: gpt-6.3-astra high, gpt-6.3-astra high
arena cross-judge pool: inherit-parent
swarm workers: gpt-6-luna high
interrogate reviewers: gpt-6.3-astra high, gpt-6.3-astra high
```

在这一版 Arena 中，交叉裁判池的 `inherit-parent` 不产生跨厂商裁判。需要跨厂商验证时，应明确说明当前不能完成这项验证。

## pstack 菜单保留哪些入口

Codex 的 pstack 0.15.51 提供 62 个技能，本机保留 16 个独立入口。其余 46 个按名称在 `[skills].config` 中设为 `enabled = false`。插件文件保留，工作流需要时可以按路径读取。升级后新增的技能可能再次出现在菜单里。

| 用途 | 入口 |
|---|---|
| 开始任务、查询用法 | `poteto-mode`、`poteto-help` |
| 源码陪读、回顾、通俗解释 | `teach`、`recall`、`bro` |
| 明确需求、设计接口、比较方案 | `reframe`、`architect`、`arena` |
| 审查代码、精简规则、检查类型设计 | `interrogate`、`no-prose`、`typescript-best-practices` |
| 创建和维护功能验证 | `create-verification-skill`、`maintain-verification-skill` |
| 形式化验证和状态图 | `create-formal-verification-skill`、`maintain-formal-verification-skill`、`statechart` |

`swarm` 继续隐藏。由 `poteto-mode` 判断是否并行，也可以在需求中说“把相互独立的检查并行做，最后汇总证据”。AGY 的原生 Swarm 有共享消息板，Codex 使用自己的子任务和消息工具。

菜单找不到入口时，先查启用的插件版本。默认缓存位于 `~/.codex/plugins/cache/codex-pstack/pstack/<version>/.agents/skills/`。工程入口为 `poteto-mode/SKILL.md`，宿主适配说明为 `poteto-mode/references/codex.md`。安装和汉化见 [pstack 设置](pstack.md)。

## Orca 旧会话的两个问题

完整步骤见 [AGY 聊天迁移记录](agy-chat-migration.md)，包括消息提取、Codex 导入、Orca 侧栏恢复和续聊验证。

**续聊返回 HTTP 400。** 此次从 AGY 迁入 16 条会话，共 776 条文字消息。迁移时给历史请求项手工生成了 ID。服务端拒绝了带这些 ID 的续聊请求，报错为 `This request does not support user-supplied input item IDs.`。

修复前逐条备份。只移除了已确认属于这批迁移的请求项 ID，保留显示编号、消息内容、顺序、时间、索引偏移和失败记录。16 条都做了隔离读回验证，其中一条后来收到了真实回复。遇到其他导入问题，先检查具体错误和历史分段引用，不能把这个处理套到原生消息上。

**改了默认模型，旧会话仍显示旧模型。** Orca 会话选项和 Codex 线程设置都能保留独立选择。此次 16 条 Orca 会话均读回 Astra High。当时 15 条空闲线程也通过了 Codex 侧核验，另一条仍由原进程占用，未强行写入。后续验收要分开记录全局默认值、会话选项和真实调用结果。

本机排查时用 `%APPDATA%/orca/agent-session-domain.db` 确认会话映射，用 `~/.codex/state_5.sqlite` 定位线程，用 `~/.codex/sessions/` 核对历史。数据库文件名随版本变化。优先使用宿主接口，不把数据库、原始聊天、备份或认证信息提交到 GitHub。

## 如何核对恢复结果

在仓库根目录预览恢复计划并检查安装情况。

```powershell
python scripts/restore.py --with-pstack
python scripts/doctor.py
```

若预览因目录联接停止，先核对真实目标。仓库的 `doctor.py` 只检查兼容路径是否存在。原 Windows 环境另有一份个人体检脚本，需要 Python 3.12 或更高版本。只有该文件存在时才运行。

```powershell
python "$HOME/.agents/scripts/check-agent-config.py"
```

这次个人体检通过 26 项静态检查。它核对模型配置、角色文件、共享技能、工具路径和公共规则。并发上限仍要单独核对。实际验收时，新开一个 Codex 会话查看默认模型，交给 Luna 一项边界明确的工作，再检查返回的证据。工具实测见[验收清单](verification.md)。
