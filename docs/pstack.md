# 可选：恢复 pstack

> 当前 Codex 使用 [Astra 主控和 Luna 执行](agent-setup-2026-12.md)。本文保留安装、汉化和旧版模板的说明。恢复器仍写入 `~/.agents/pstack-models.md`，当前 Codex 适配器默认读取 `~/.codex/pstack-models.md`。

Codex 版上游：https://github.com/pstack-ports/codex-pstack 。以下是已验证版本的安装入口；新环境先用 CLI help 核实支持。

```sh
codex plugin marketplace add pstack-ports/codex-pstack
codex plugin add pstack@codex-pstack
codex plugin list --marketplace codex-pstack --json
```

`restore.py --with-pstack --apply` 额外安装 `~/.agents/pstack-models.md`。全局规则直接读取插件的 `poteto-mode` 和 Codex 适配说明。恢复脚本不会下载插件、创建提供方或迁移凭证。

## 汉化 Codex 技能菜单和插件详情

[Codex 0.15.51](https://github.com/pstack-ports/codex-pstack/blob/3679611f0242ad55d4afdd304e8565076b18e4eb/PORTING.md) 和 [Antigravity 4.0.0](https://github.com/pstack-ports/agy-pstack-next/blob/a65942860084eeb0f73721f73fb048ae33a870f9/PORTING.md) 都基于上游 `aa9d1dfec8`。Codex 有 62 个技能。Antigravity 把部分原则放进常驻规则，将 `how`、`why`、`teach` 合并为 `understand`，保留 13 个技能入口。

Codex 从安装缓存读取技能菜单，从本地市场副本读取插件详情。在仓库根目录分别预览两处改动。以下命令适用于默认的 Codex 主目录。

```powershell
$market = Join-Path $HOME '.codex/.tmp/marketplaces/codex-pstack'
python scripts/localize_codex_pstack.py
python scripts/localize_codex_pstack.py --plugin-dir $market
```

核对路径和 `skippedSkills` 后，给需要汉化的命令加上 `--apply`。缓存里有多个版本时，用 `--plugin-dir` 指定插件列表中启用的版本目录。自定义了 `CODEX_HOME` 时，请按实际位置调整市场路径。

脚本会先备份原文件到 Codex 主目录的 `backups/pstack-localization/`，再更新插件介绍、示例提示和技能描述。命令名、执行正文和调用策略保持原样。新技能缺少译文时会跳过，可在 `scripts/codex_pstack_zh.json` 补充。重复运行时，`changed` 为 0 表示无需写入。

汉化会在本地市场副本留下改动。升级前检查差异并保留已有修改。更新可能覆盖译文，升级后可重新预览并应用。

## 旧版恢复模板的模型分工

模型模板保存角色偏好。下表列出预算换算后的目标强度。

| 工作 | 模型与强度 | 边界 |
|---|---|---|
| 代码定位、边界明确的实现、机械修改、重复验证 | GPT-6 Luna High | 先有明确验收条件；枚举文件、校验和及执行测试直接用工具 |
| 常规功能、重构、一般 Bug 修复、综合判断 | GPT-6.1 Sol Medium | 主 Agent 保留产品决策与最终集成 |
| 模糊排查、并发、数据一致性、跨模块复杂修改、关键审查 | GPT-6.1 Sol High | 常规角色遇到这些风险时提升一级，不将 High 用于所有任务 |
| 独立方案意见、需求对照、阶段审核、跨厂商裁判 | 百炼 DeepSeek-V4.1-Flash-1017 | 默认只读；不虚构 Codex 风格的推理强度 |
| 重大架构、系统边界或实质审查争议 | GPT-6 Astra Medium | 仅只读，最高 Medium；无法表达上限时不启动 |

Terra 不再作为默认开发或审查席。Sol 已是主模型时，可直接处理复杂任务，不为复刻主会话再开同模型子 Agent。委派按实际收益使用，不强制每个任务开一轮多模型评审；用户明确要求的阶段审核和人工关卡始终优先。

角色配置中，功能、Bug、优化和综合判断使用 Sol；swarm 使用 Luna；Arena 执行席为 Sol + DS，交叉裁判池为 DS；interrogate 审查席为 Sol High + DS。Arena 的裁判必须与父模型来自不同厂商；如果父模型本身是 DS，当前只有 DS 的裁判池就没有合格席位，须说明并按工作流跳过或先取得有效配置，不能冒称独立跨厂商判断。

### 预算换算

模板保留 `# budget: medium`，按当前 setup-pstack 规则，显式起始强度降低一级：角色行中的 `high` 实际为 Medium，`xhigh` 实际为 High。只换算一次，不把起始值直接传给子 Agent。DS 行不填 effort，调用时使用提供方自身默认，不继承 Codex 的 reasoningEffort。模型名称与强度是两个字段，不拼接模型 slug。

旧模板查找项目的 `.agents/pstack-models.md`。当前 Codex 适配器优先查找项目的 `.codex/pstack-models.md`。恢复器不修改 `config.toml` 或具名角色配置。请核对实际调用参数。

## 旧版 T3 跨提供方路由

GPT 使用官方 Codex；百炼 DS 使用 T3 的 `delegate_task`，不把 DS slug 传给只支持 GPT 的原生 spawn。当前路由偏好为：

```json
{"providerInstanceId":"bailian","driverKind":"claudeAgent","model":"deepseek-v4.1-flash-1017","options":{}}
```

`options: {}` 用于清除继承的 Codex 专用参数。驱动名 `claudeAgent` 表示传输适配器，实际模型仍是 DeepSeek；判断模型厂商时不能把它算作 Claude。首次委派前按 T3 规则读取 `orchestrator_capabilities`，核实提供方、模型和选项，不反复发现或轮询正在运行的任务。新审核和复审都建立新的 delegate_task，遵从返回的 next，子 Agent 不再委派，不另开顶层 thread。

新机器不一定存在 `bailian` 这个提供方别名。缺失时明确报告，保留配置并暂停该席位，不静默改走 deepseek_official 或继承父模型。其他宿主先发现其授权的跨提供方能力，不照搬 T3 参数或安装新路由。能力目录可见、实际调用成功与审核质量是不同的验证层次；配置文件不是强制执行的路由器。

若要重新选模型，运行 `$pstack:setup-pstack`，核对本机可用模型和目标配置路径。上面的 Astra Medium 限制只适用于旧方案。

上游默认显式调用 `poteto-mode`。个人全局规则要求非琐碎工程任务直接读取该入口。首次使用时可用 `$pstack:poteto-mode` 验证。

## Antigravity (agy)

Antigravity 版上游：https://github.com/pstack-ports/agy-pstack-next （已核对 v4.0.0：插件名简化为 `pstack`，主协调技能为 `poteto-mode`，共 13 个技能 + 1 个常驻规则 `rules/AGENTS.md`）。

```powershell
# 1. 安装（或更新）插件
agy plugin install https://github.com/pstack-ports/agy-pstack-next
git -C "$env:USERPROFILE\.gemini\config\plugins\pstack" pull --ff-only origin main

# 2. 恢复 Antigravity 全局规则（包含 poteto-mode 与专项技能的自动路由）
python scripts/restore.py --agent antigravity --apply

# 3. 仅汉化斜杠菜单与插件简介（保留给 AI 阅读的英文正文不变）
python scripts/localize_agy_pstack.py
python scripts/localize_agy_pstack.py --apply

# 4. 验证插件结构与一致性
agy plugin validate --strict --json "$env:USERPROFILE\.gemini\config\plugins\pstack"
node "$env:USERPROFILE\.gemini\config\plugins\pstack\scripts\check-conformance.mjs"
```

Antigravity 通过 `templates/GEMINI.md` 选择相应技能，默认沿用当前会话模型。
- **更新插件前保留汉化**：若已运行过 `localize_agy_pstack.py --apply`，后续拉取上游更新前可先执行 `git -C ... stash` 再 `pull` 并重跑 `python scripts/localize_agy_pstack.py --apply`（或 `git stash pop`）。

Claude Code、Cursor 等其他宿主使用各自的插件和配置流程。
