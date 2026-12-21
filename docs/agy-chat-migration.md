# 把 Antigravity 聊天迁到 Codex，再在 Orca 里续聊

2026 年 12 月 19 日，我在 Windows 上用 Orca 自带的 Codex CLI 0.179.0 做了这次迁移。先把 Antigravity（AGY）的文字消息转换为 Codex 的本地历史文件，再让 Orca 从会话历史中恢复原生聊天。原记录留在 AGY，两边后续消息不会同步。

**如果已能在 Orca 的会话历史里找到完整的 Codex 记录，直接从第 5 步开始。** 重复导入会产生多份历史。

这是一次本地迁移的操作记录。仓库的 `scripts/restore.py` 只恢复开发环境，不迁移聊天。下文的数据库字段、事件格式和接口都与当时版本有关。换版本时，先用一条无敏感信息的短对话验证格式。

## 1. 确认数据位置，先留原件

| 用途 | 本次使用的位置 |
|---|---|
| AGY 桌面版 | `~/.gemini/antigravity/` |
| AGY 命令行版 | `~/.gemini/antigravity-cli/` |
| 两个 AGY 目录下的会话索引与正文 | `conversation_summaries.db`、`conversations/<会话 ID>.db` |
| Codex 历史与归档 | `$CODEX_HOME/sessions/`、`$CODEX_HOME/archived_sessions/`，默认主目录为 `~/.codex` |
| Codex 本地索引 | `$CODEX_HOME/state_5.sqlite`、`$CODEX_HOME/thread_history_1.sqlite` |
| Orca 搜索索引与原生会话映射 | `%APPDATA%/orca/ai-vault/session-search.sqlite`、`%APPDATA%/orca/agent-session-domain.db` |

先确认 Orca 正在使用的 Codex 可执行文件、主目录和登录账户。源数据库只读打开。需要复制仍在写入的 SQLite 数据库时，使用一致性备份，避免只复制主文件而漏掉 WAL 中的记录。

在本地保留源会话 ID、目标线程 ID、工作目录、消息数、最后一问和附件清单。目标文件存在时先备份，遇到重复线程就停下来核对。不要把聊天正文、数据库、附件、身份字段、日志或本地映射清单提交到 GitHub。

## 2. 从 AGY 提取对话

我用 Python 的 `sqlite3` 以 `mode=ro` 打开桌面版的索引，先列出顶层会话，跳过子任务。

```sql
SELECT conversation_id, title, workspace_uris, step_count
FROM conversation_summaries
WHERE nesting_depth = 0
ORDER BY last_modified_time DESC;
```

逐条查找对应的 `conversations/<会话 ID>.db`。桌面版没有正文文件时，再查命令行版，并使用那一侧的索引、工作目录和正文。若要覆盖只存在于 CLI 的会话，还需单独枚举 CLI 索引并去重。

本次排除了 13 条以前从 Orca 迁到 AGY 的旧摘要。先核实来源和内容，避免把短对话误判为重复记录。工作区 URI 需要解码并核实目录存在。有 3 条没有原目录，我把它们放到预先选定的本地工作目录，并在清单中标注。

### 用两份数据交叉核对

1. 在索引库的 `conversations_fts` 中按 `conversation_id` 过滤，按 `chunk_index` 排序。分别读取 `user_body` 和 `agent_body`，以及对应的 `user_step_byte_offsets` 和 `agent_step_byte_offsets`。
2. 把正文编码成 UTF-8 字节，按相邻两个偏移量切出一条消息。最后一条取到该段末尾。解码后按步骤编号保存。直接按字符下标切片会把中文或表情切错。
3. 从单会话库的 `steps` 按 `idx` 排序读取。先确认总行数与 `step_count` 一致。本次版本中，`step_type` 为 14 和 15 的记录分别对应用户和助手文字。
4. 按编号把两边对齐。解析 `step_payload` 和 `metadata` 中的二进制字段，复核角色、文本、原始时间和附件。引用消息可能使用不同结构。遇到差异就单独核查，不拼接猜测的内容。
5. 只保留非空文字，按原顺序排列。连续追问之间没有回答就留空。写入前检查敏感信息，仅在导入副本中脱敏。附件先确认路径有效，再附上本地文件链接。

例如一段正文是 `你好\nOK`，第二条消息的 UTF-8 起点是第 7 个字节（从 0 计），按字符计则是第 3 个位置。两种下标不能混用。

## 3. 生成 Codex 历史文件

我先在隔离的 `CODEX_HOME` 中创建临时样本，对照同版本 Codex 原生会话的首行、轮次和消息结构。一个会话对应一个 JSONL 文件，每行一个事件。文件路径按首条消息的本地日期组织。

```text
sessions/YYYY/MM/DD/rollout-YYYY-MM-DDTHH-MM-SS-<线程 ID>.jsonl
```

线程和轮次使用稳定标识，便于重复运行时识别已导入的记录。本次用首条消息时间和源会话标识生成线程 ID，再结合源步骤编号区分轮次和显示项。每行保留原始时间，`ordinal` 从 0 连续递增。

| 事件 | 本次的转换方式 |
|---|---|
| `session_meta` | 首行记录线程标识、工作目录、工作区、版本、提供方和历史模式。正式导入时只按目标账户的原生样本核对归属字段 |
| `event_msg / task_started` | 每次用户提问开启一轮 |
| `response_item / message` | 供后续请求使用。用户用 `input_text`，助手用 `output_text`。**不填手工生成的请求项 ID** |
| `event_msg / item_completed` | 供界面展示。保留独立的显示编号、角色、正文和时间 |
| `event_msg / task_complete` | 下一次提问前或会话结束时收尾。没有助手回复时不补写答案 |

用户消息先写请求项，再写显示事件。助手消息先写显示事件，再写请求项。同一轮中，助手中间段标为 `commentary`，最后一段标为 `final_answer`。核对时只对比一套展示消息，不把两类事件重复计数。

下面是修正后的请求项片段，省略了外层事件、轮次和时间字段。显示事件的 ID 仍然保留。

```json
{
  "type": "message",
  "role": "user",
  "content": [{"type": "input_text", "text": "示例问题"}]
}
```

## 4. 先试一条，再批量导入

本次通过 Codex 的 `app-server` 和标准输入输出调用下列接口。接口名用于说明顺序，不能作为终端命令直接执行。

1. 在隔离目录先写一条样本。启动 `codex app-server --stdio`，完成 `initialize` 和 `initialized` 握手。
2. 用 `thread/read` 核对线程 ID 和文件路径。用 `thread/resume` 确认能恢复，检查 `canAcceptDirectInput`。这一步不发送用户消息。
3. 用 `thread/turns/list` 按升序读取完整消息，设置 `itemsView=full`，按 `nextCursor` 翻页直到读完。逐项比较角色、正文和次序，单独核对最后一问。
4. 用 `thread/name/set` 给标题加上 `[Antigravity]` 前缀。重新启动隔离进程，再用 `thread/list` 和完整读回确认记录可以重新打开。
5. 正式导入前，对照当前账户下同版本的原生会话。检查目标索引、历史目录和归档目录，确认没有相同线程。仅创建新文件，遇到同名文件就停止。先导入一条，用 `currentAccountOnly=true` 验证归属，再处理其余会话。

若遇到 `history_base`，当前文件可能只记录最新一段。先按父线程、截止事件序号和字节偏移确认完整历史。不要拿最后一段覆盖整条对话，也不要手工改索引表来制造“已导入”的状态。

## 5. 在 Orca 里恢复到侧栏

1. 进入对应项目的 **Session History**，筛选 **Codex**，搜索 `Antigravity`。若只显示当前项目，先切换到会话原工作目录。普通文件夹可以作为文件夹项目添加。
2. 对照本地清单检查标题、工作目录、消息数和最后一问。已有原生标签页时，先确认它关联的 Codex 线程，避免重复恢复。
3. 在目标记录的操作菜单选择 **Resume in New Native Chat**。我当时通过 Cua Driver 后台操作 Orca 的原生窗口，先恢复一条，再处理其余记录。
4. 检查侧栏是否出现可继续输入的聊天。按 Orca 会话标识关联到 Codex 线程标识，确认指向原来导入的那一条。相同标题不能证明是同一条会话。

模型设置单独检查。旧会话可能保留自己的模型和推理强度，详见[旧会话的模型设置](agent-setup-2026-12.md#orca-旧会话的两个问题)。

## 6. 验证续聊，排查 HTTP 400

第一次导入后，历史能显示，实际续聊却返回 `This request does not support user-supplied input item IDs.`。我在隔离副本里用虚构文本和本机接收端检查了 Codex 发出的请求。出错会话会把 53 个手工生成的 ID 一起发出。修正后仍能读出 53 条消息，请求中的这批 ID 降为 0。

**只对确认由同一转换脚本生成的历史应用这项修复。** 新导入按第 3 步直接省略请求项 ID。已有记录按下面的方式处理。

1. 保留原始文件和 SHA-256 清单。核对源会话、目标线程、工作目录与当前分段。发现别的进程正在写入时，先等它结束。
2. 在副本中限定导入区间，逐项确认请求项与显示事件的角色和内容一致。只处理 `type = "response_item"` 事件中由导入器生成的 `payload.id`，不动原生续聊记录、显示编号、线程 ID 或轮次 ID。
3. 已建立字节索引的文件需要保持偏移。本次把对应字段及分隔符替换为等长的 JSON 空白，重新解析每行，确认除了目标字段外没有数据变化。不要对所有历史做全局字符串替换。
4. 确认原文件未变化后再写入。用新进程读回并核对每条消息、原失败状态和历史边界。发现内容不一致就停止，保留备份和差异。旧进程可能仍持有缓存。
5. 用虚构内容验证请求结构。若需真实续聊，另发经授权的无副作用消息。不要重放历史中可能触发提交、部署或发送消息的指令。

## 本次验收记录

- 16 条主会话共 776 条文字消息，其中用户 251 条、助手 525 条。5 处连续追问保留了原有空缺。
- 10 个附件沿用本地链接，移动源文件后链接可能失效。导入副本遮盖了 1 处凭据。工具日志、内部思考、子任务和原应用的执行状态未迁入。
- 16 条均通过隔离读回和本机请求检查。Orca 中的 16 条原生会话均能对应到导入的 Codex 线程。其中一条后来收到了真实模型回复，其余没有为验收而批量发消息。
