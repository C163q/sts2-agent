# 本地 MCP 接入与公共调用规则

本地 stdio MCP 服务在游戏外运行，通过本地文件目录与游戏内 Mod 通信。本文说明如何安装并接入客户端，并集中定义**所有 MCP 工具共用的规则**（输出预设、场景上下文、操作许可、错误恢复和动作回执格式）。

## 通信方式

```mermaid
flowchart LR
    A["Agent 客户端"] <-->|"stdio / MCP"| B["Python MCP 服务"]
    B <-->|"本地 JSON 文件"| C["游戏内 Mod"]
    C <-->|"Godot 主线程"| D["游戏状态与原生操作"]
```

- 游戏侧通过环境变量 `STS2_AGENT_IPC_DIR`、MCP 侧通过 `--ipc-dir` 指向**同一个本地目录**。
- 游戏未启动或未设置环境变量时，MCP 服务仍可正常完成握手与工具列表查询；调用 `get_observation` 成功返回画面时，说明两侧已经连通。连接排错见[正常游戏指南](live-game.md#更新与排错)。
- 底层文件协议、原始令牌和调试 CLI 见[构建与文件协议](roundtrip.md#原型接口)。

## 安装与游戏前提

需要先按[正常游戏指南](live-game.md)安装并启用 Mod、配置好游戏启动时的 `STS2_AGENT_IPC_DIR`。Python 版本要求见[项目 README](../../README.md#当前版本与前提)，依赖定义在 [requirements-mcp.txt](../../requirements-mcp.txt)。

Linux 在仓库根目录创建虚拟环境并安装依赖：

```sh
python3 -m venv .tmp/mcp-venv
.tmp/mcp-venv/bin/python -m pip install -r requirements-mcp.txt
# 也可使用 uv：uv pip install --python .tmp/mcp-venv/bin/python -r requirements-mcp.txt
```

Windows PowerShell（Python 3.12+）：

```powershell
python -m venv .tmp\mcp-venv
.\.tmp\mcp-venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
```

### 接入 Codex CLI

在仓库根目录注册为本地 MCP 服务（使用绝对路径，方便从任意目录启动 Codex）：

```sh
# Linux
codex mcp add sts2 -- "$PWD/.tmp/mcp-venv/bin/python" "$PWD/scripts/mcp_server.py" --ipc-dir "$PWD/.tmp/live/ipc"
```

```powershell
# Windows PowerShell
$root = (Get-Location).Path
codex mcp add sts2 -- "$root\.tmp\mcp-venv\Scripts\python.exe" "$root\scripts\mcp_server.py" --ipc-dir "$root\.tmp\live\ipc"
```

用 `codex mcp list` 检查注册结果，在 Codex CLI 中用 `/mcp` 确认连接，再让模型调用 `get_observation` 验证连通。对应的 TOML 配置示例（见 [Codex MCP 文档](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)）：

```toml
[mcp_servers.sts2]
command = "/absolute/path/sts2_agent/.tmp/mcp-venv/bin/python"
args = ["/absolute/path/sts2_agent/scripts/mcp_server.py", "--ipc-dir", "/absolute/path/sts2_agent/.tmp/live/ipc"]
tool_timeout_sec = 60
```

- 服务默认等待游戏响应 40 秒（可通过 `--timeout <秒>` 调整），客户端的 `tool_timeout_sec` 建议略大于该值。
- 破坏性动作（如 `end_turn`）在非交互式 `codex exec` 下可能因默认审批策略被拦下；若已明确允许自动执行，可单独为该工具配置 `approval_mode = "approve"`（详见 [Codex 配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)）：

  ```toml
  [mcp_servers.sts2.tools.end_turn]
  approval_mode = "approve"
  ```

其他支持 stdio 的 agent 客户端复用相同的命令和参数即可。

## 工具范围

完整定义和输入 schema 以 [tool_registry.py](../../src/sts2_mcp/tool_registry.py) 为准。游玩中随时可用 `get_observation({"preset": "actions_only"})` 查询当前画面允许调用的工具。

| 分类 | 工具 | 详细说明 |
| --- | --- | --- |
| 基础观察 | `get_observation` | [基础观察](observation.md) |
| 串行调用 | `run_sequence` | [一次调用多个工具](#一次调用多个工具) |
| 战斗与药水 | `inspect_targets`、`play_card`、`play_cards`、`end_turn`、`use_potion`、`discard_potion` | [战斗与药水操作](combat.md)、[动作结算与事件](transitions.md) |
| 选牌与查看战场 | `inspect_selection`、`select_card`、`selection_option`、`set_selection_view` | [选牌与查看战场](card-selection.md) |
| 专门查看与浏览 | `inspect_hand`、`inspect_combatants`、`inspect_ui`、`inspect_potions`、`inspect_relics`、`inspect_relic_detail`、`inspect_deck`、`inspect_pile`、`inspect_card_detail`、`close_card_view` | [专门查看与牌堆浏览](inspections.md) |
| 地图与选路 | `inspect_map`、`close_map`、`travel_to_node` | [地图查看与选路](map.md) |
| 常规房间 | `inspect_rewards`、`claim_reward`、`proceed`、`inspect_rest_site`、`choose_rest_option`、`inspect_treasure`、`loot_treasure`、`open_shop`、`inspect_shop`、`buy_item`、`close_shop` | [常规房间](rooms.md)、[前进与跳过](#前进与跳过) |
| 先古、事件与占卜 | `inspect_ancient`、`choose_ancient_option`、`advance_dialogue`、`inspect_event`、`choose_event_option`、`respond_to_confirmation`、`set_divination_tool`、`divine` | [先古、事件与占卜](events.md) |
| 主菜单与单人模式 | `main_menu_option` | [主菜单与单人模式](character-selection.md#主菜单与单人模式) |
| 百科大全 | `compendium_option`、`inspect_card_library`、`inspect_compendium`、`inspect_run_result` | [百科目录](character-selection.md#百科大全)、[卡牌总览](character-selection.md#卡牌总览)、[遗物收集](character-selection.md#遗物收集)、[药水研究所](character-selection.md#药水研究所)、[怪物图鉴](character-selection.md#怪物图鉴)、[角色数据](character-selection.md#角色数据)、[历史记录](character-selection.md#历史记录) |
| 单人选角 | `select_character`、`adjust_ascension`、`character_select_option` | [单人角色选择](character-selection.md) |
| 暂停菜单 | `open_pause_menu`、`pause_menu_option`、`respond_to_confirmation` | [暂停菜单](run-ending.md#暂停菜单) |
| 终章、结算与时间线 | `advance_dialogue`、`proceed`、`inspect_run_result`、`run_result_option` | [终章与结算流程](run-ending.md#终章与结算流程)、[时间线](run-ending.md#时间线) |
| 可选截图 | `capture_screenshot`（需在 `mcp-config.json` 中显式启用） | [可选截图工具](screenshots.md) |

## 一次调用多个工具

后续步骤的参数已经确定时，用 `run_sequence` 按顺序调用本服务的其他工具。例如，打出两张牌，全部打出且仍可操作时结束回合，再查看新一回合的手牌。

```json
{
  "calls": [
    {"name": "play_cards", "arguments": {"cards": [{"card_id": 7, "target_id": 3}, {"card_id": 8}]}},
    {"name": "end_turn"},
    {"name": "inspect_hand", "arguments": {"preset": "summary"}}
  ]
}
```

`calls` 可列出 1～16 步。`name` 填工具原名，省去客户端添加的前缀。`arguments` 使用该工具的参数和预设，无参数时可省略。服务在执行第一步前校验整组参数，执行时逐步检查[操作许可](#如何取得与延续操作许可)和游戏状态。整组调用共用会话锁，下一步可以直接使用上一步生成的许可。

`results` 按调用顺序列出各步单独调用时的结果。中途停止时，已经执行的动作仍然生效。根据最后一条回执决定下一步。

| 返回字段 | 含义 |
| --- | --- |
| `stop_reason: "completed"` | 全部步骤执行完毕 |
| 其他 `stop_reason` | 选牌、战斗结束等沿用该步的 `transition.stop_reason`。界面更新中返回 `not_ready`。动作结算后仍有牌未打出时返回 `card_not_played`，丢药、领奖或购买未成功时返回相应的 `status` |
| `error`、`failed_index` | 执行时出错。`failed_index` 从 0 开始，`results` 保留出错前的结果。按[错误恢复规则](#调用和错误语义)处理失败的步骤 |

实现见 [GameSession](../../src/sts2_mcp/game_session.py)。[连续出牌图形用例](../../tests/game/data/gui_suite_play_cards.json)中的 `sequence`、`sequence_energy` 和 `sequence_choice` 分别验证正常结束回合、能量不足和中途选牌。

## 公共输出规则

### 输出预设（`preset`）与空值过滤

观察、查看和动作工具都接受可选参数 `preset`，默认为 `"default"`。`run_sequence` 在每一步的 `arguments` 中设置预设。

| 预设 | 行为 |
| --- | --- |
| `default`（默认） | 与 `full` 内容范围相同，但递归省略普通对象中的 `null` 字段以及下面列出的个别 `false` 标记，减少冗余 token |
| `full` | 保留全部显式 `null` 字段和布尔标记（动作工具仍返回精简回执，不附带整页观察） |
| 专用预设 | 如 `summary`、`actions_only`、`top_bar`、`selectable`，在 `default` 基础上进一步精简，具体字段见各工具文档 |

在 `default` 模式下，**以下字段刻意保留，不会被过滤**（源码见 [null_fields.py](../../src/sts2_mcp/output/null_fields.py)）：

- 所有数组里的 `null` 元素（例如空药水槽、空充能球槽、未识别首领槽位），保证数组长度与下标不变；
- `transition.events` 中的全部 `null` 字段；
- 选牌已展开比较（`upgrade_preview`、`upgrade_previews`、`enchant_previews`、`transform_previews`）中 `before` 和 `after` 两侧的全部字段（包括随机变牌的 `after: null`；但未展开时的整个 `upgrade_preview: null` 会省略）；
- 宝箱房可见或更新中（`treasure.status` 为 `visible` / `not_ready`）时的 `treasure.relic: null`，明确表示当前没有可领取遗物；
- `summary` 模式下隐藏生命时的 `health: null`。

`0`、`false`、空字符串和空容器一般都会保留，**只有两处默认省略 `false`**：
- 遗物条目（`relics[]` 与 `top_bar.relics[]`）中的 `grayed_out: false` 和 `pulsing: false`（`melted: false` 会保留，用来表示蜡质遗物尚未熔化）；
- `transition.events[]` 中 `card_played` 事件的 `autoplay: false`（自动出牌时保留 `autoplay: true`）。

每次工具返回都是独立的快照或回执，不是增量补丁；省略字段不表示“沿用上次值”，也不代表 0 或空集合。需要明确看到全部空值时请传 `preset: "full"`。

### 公共筛选参数与部分缺失

用于裁剪工具输出的参数（如 `card_ids`、`slot_indices`、`relic_indices`、`sources`、`reward_ids`、`option_ids`、`item_ids`、`kinds`）遵循同一约定：

- 省略或传 `null` 表示返回全部；传 `[]` 表示不返回对应条目（仍会完成整页校验并刷新操作许可）。
- 重复项自动去重，输出顺序保持游戏原生顺序。
- [卡牌总览](character-selection.md#卡牌总览)的 `types`、`rarities`、`costs` 操作游戏复选框，`[]` 清除该组限制。总览的 `card_ids` 遵循上述输出规则。
- 若请求中包含不存在的项（无论是部分未命中还是全部未命中），有效内容正常返回（全未命中时对应列表为空），缺失项统一合并到顶层 `errors` 数组；此时仍属于成功读取（MCP `isError` 为 `false`）并会刷新操作许可，调用方需要主动检查 `errors`。
- 下标类筛选（如药水槽、遗物、战斗对象）始终按**未筛选列表的原始位置**定位，压缩数组时通过 `slot_indices`、`relic_indices` 或 `source_indices` 给出原下标映射。

### 成功结果的场景上下文与封装

- 每个游戏工具的成功结果都包含 `scene`（当前战斗/房间/结算场景）和 `screen`（覆盖状态与当前查看页），与同一帧的 `get_observation` 保持一致。串行调用时从各步的结果中读取。详见[场景上下文](observation.md#场景上下文与页面状态)。
- 成功结果同时写入 `structuredContent` 和紧凑 JSON 格式的 `content` 文本块；占卜调用 `inspect_event({"include_image": true})` 时会额外附带一个 `image/png` 内容块。

## 动作返回格式

出牌、用药/丢药、结束回合、选牌、买东西、搜刮、选项、选路、前进、结算按钮等**游戏动作**不返回整页观察，而是统一返回精简回执（见 [action_output.py](../../src/sts2_mcp/output/action_output.py)）：

| 字段 | 说明 |
| --- | --- |
| `scene`、`screen` | 动作结束时的场景和覆盖状态 |
| `available_actions` | 当前允许调用的工具名列表 |
| `transition` | 停止原因 `stop_reason`、完整性 `complete` 与期间事件 `events`，详见[动作结算与事件](transitions.md) |
| `selection` | 仅当前存在待处理选牌时出现，只含 `type` 和 `status` |
| `notes` | 适用的界面更新、选牌导航或人工输入提示 |
| `main_menu` | 动作结束时仍在主菜单或单人模式菜单的[当前按钮](character-selection.md#主菜单与单人模式) |
| `compendium` | 进入[百科大全](character-selection.md#百科大全)后的目录和可操作按钮 |
| `relic_collection` | [遗物收集](character-selection.md#遗物收集)的分类、各类数量、先古之民分组标题和返回按钮 |
| `bestiary` | [怪物图鉴](character-selection.md#怪物图鉴)的分组数量、选中条目、当前面板与可用控件 |
| `card_library` | [卡牌总览](character-selection.md#卡牌总览)的可见卡池、当前筛选、排序、显示开关和结果数量 |
| `run_history` | [历史记录](character-selection.md#历史记录)的选中玩家、对局摘要、分幕楼层号和翻页按钮 |
| `statistics` | [角色数据](character-selection.md#角色数据)的总体统计和各角色战绩 |
| `potion_lab` | 打开[药水研究所](character-selection.md#药水研究所)后的分类、各类数量和返回按钮 |
| `character_select` | 动作结束时仍在选角页的[当前选择与控件状态](character-selection.md#角色选择) |
| `card_plays` | 连续出牌（`play_cards`）及未完成批次的后续动作回执中的逐张状态 |
| `potion_discard` | 仅 `discard_potion` 返回的槽位、名称与排队/丢弃状态 |
| `purchase_result` / `reward_result` | 仅购买商品或领取奖励时返回的具体结果 |

最新手牌、费用、资源、敌人意图或选牌候选，按需再调 `get_observation` 或对应的 `inspect_*` 工具获取。

### 前进与跳过

`proceed()` 点击当前已显示且启用的原生 Skip / Proceed 按钮，统一适用于奖励、宝箱、休息处、已完成事件、先古之民、占卜结束、已关闭商品页的商店，以及建筑师对话的最后一步。根据房间不同，它可能打开地图、返回父事件、进入下一幕或进入结算。

- 推进先古之民或建筑师中间对话用 `advance_dialogue()`；
- 选牌界面的跳过或确认用 `selection_option()`；
- 结算页按钮用 `run_result_option()`。

实现集中维护在 [GameAdapter.Proceed.cs](../../src/Sts2Agent/Adapter/GameAdapter.Proceed.cs)。

## 调用和错误语义

游戏动作必须基于最新画面，避免按过期信息误出牌或误点选项。MCP 会话（[GameSession](../../src/sts2_mcp/game_session.py)）在内部替模型保管最近一次有效采样得到的**状态令牌**（`snapshot_id`）作为操作许可，提交动作时自动附上并由 Mod 在主线程复核。

### 如何取得与延续操作许可

1. **初次取得**：调用 `get_observation`、任意 `inspect_*` 详情，或页面切换/关闭工具（如 `inspect_map`、`close_card_view`、`set_selection_view`、`set_divination_tool`）成功后，会话就会获得最新许可，**可以直接执行合法动作，无需多调一次 `get_observation`**（例如 `inspect_hand` → `play_card`、`inspect_map` → `travel_to_node`）。
2. **动作间延续**：执行一次游戏动作会消耗旧许可。如果返回结果同时满足以下条件，会话会自动用新状态延续许可，可以直接继续下一个动作（如 `play_card` → `play_card` → `end_turn`）：
   - `transition.complete == true`，且 `available_actions` 包含至少一个游戏动作；
   - 画面达到可操作状态。`player_ready` 或 `action_completed` 时，当前界面可见且没有待处理的选牌。`action_completed` 也允许继续操作已经可见的战斗外地图、暂停菜单或百科页面。`choice_required` 时，受支持的选牌界面或放弃确认框已可见。
   - `play_cards` 结果中不含 `unknown`，且 `discard_potion` 结果不是 `unknown` 或 `not_discarded`。
3. **不延续许可的情况**：首次进入胜负结算（`run_won` / `run_lost`）、`complete: false`、需要人工输入、遇到 `unsupported` 选牌、无可执行动作，或者请求超时/取消/异常时，会撤销当前许可。此时需先调用观察或对应详情工具读取当前画面，再决定下一步（结算页后续翻页或解锁返回 `action_completed` 且满足上述条件时，可继续延续许可）。
4. **截图不影响许可**：`capture_screenshot` 不会生成新许可；如果截图前后画面令牌没变，会保留原有的操作许可。

用 `inspect_card_library` 调整总览条件，或用 `inspect_card_detail`、`inspect_relic_detail` 操作详情窗口时，需要最新许可。读取、切换和关闭成功后会刷新许可。

单个连接内的所有工具调用严格串行执行。排队等待的请求只能使用它发起时已有的许可，不能借用前面请求在排队期间刚产生的新许可。

### 出错时是否保留已有许可

本地参数错误在发送给游戏前就会被拒绝，**原有许可保持不变**。游戏返回的错误按下表处理（前提是调用前本来就有许可，失败不会凭空造出新许可）：

| 请求类型 | 保留原有许可的条件 |
| --- | --- |
| 纯读取（`get_observation`、只读 `inspect_*`） | 返回 `invalid_request` / `illegal_action` / `expired_request`，且没有触发任何 UI 交互或动作提交 |
| 页面查看/切换（`inspect_map`、`inspect_deck`、`inspect_pile`、调整总览的 `inspect_card_library`、显式带 `view_upgrades` 的 `inspect_selection`、`close_*`、`set_*`） | 游戏明确保证本次请求尚未点击或改变界面（`ui_unchanged: true`），且执行记录一致 |
| 游戏动作 | 游戏明确保证尚未提交动作也未改变界面（`action_submitted: false`），例如能量不足、目标不在范围、当前页已覆盖 |
| 截图保存 | 已在只读状态下成功截得图像、令牌与旧许可相同，且失败属于已知的本地落盘拒绝（如文件已存在、目录无权限） |

以下情况无法证明界面未动，一律**清除许可，要求重新观察**：
- 地图节点、奖励行或结算项已经开始滚动后才失败；
- 宝箱已经打开，但在第二步领取遗物时失败；
- 连续出牌已经提交了前几张，后续失败；
- 请求图片（如占卜附图）失败；
- `stale_state`、控制权冲突、超时、连接异常、取消或响应格式错误。

### 错误与恢复指引

业务错误返回 `isError: true`，载荷为 `{"error": {"code": "...", "message": "...", "recovery": "..."}}`。当操作是否已经执行无法确认时，额外包含 `"outcome": "unknown"`。原始堆栈和路径只写进标准错误（stderr），标准输出（stdout）只用于 MCP 协议消息。

| `code` 或 `recovery` | 含义与建议做法 |
| --- | --- |
| `observation_required` | 当前没有操作许可；先调用 `get_observation` 或相关 `inspect_*` 读取画面 |
| `controller_busy` | 另一个 MCP 连接正在控制该 IPC 目录；先断开对方，再重新调用 |
| `stale_state` | 游戏状态已变化；重新观察后再操作 |
| `choose_legal_action` | **原有许可仍有效**，可直接根据已有信息修正动作或换一个合法操作 |
| `correct_request` | 参数格式或取值有误；修正参数后重发（无许可时仍需先观察） |
| `illegal_action` / `expired_request` | 按返回的 `recovery` 处理：是 `choose_legal_action` 可直接继续，否则先观察 |
| `timeout` / `game_error` | 执行结果未知（`outcome: "unknown"`）；**禁止自动重试动作**，先观察游戏实际状态 |
| `transport_error` | 检查游戏进程、Mod 状态、IPC 路径和权限，恢复后再观察 |

## 控制锁与服务退出

- **独占控制锁**：同一个 IPC 目录同一时刻只允许一个 MCP 连接控制游戏。服务在首次访问游戏时对目录内的 `.mcp-controller.lock` 加系统文件锁，直到进程退出才释放；仅做握手和工具发现不占锁。请勿手动删除锁文件。
- **优雅退出**：收到 stdin EOF、stdout 管道断开、Linux `SIGINT`/`SIGTERM` 或 Windows Ctrl+C / Ctrl+Break 时，服务会取消正在等待的文件请求、释放控制锁并以状态码 0 退出（实现见 [mcp_server.py](../../src/sts2_mcp/mcp_server.py) 与 [stdio_transport.py](../../src/sts2_mcp/stdio_transport.py)，回归测试见 [test_mcp_shutdown.py](../../tests/python/test_mcp_shutdown.py)）。已经发给游戏的请求可能仍会继续完成，重连后请先观察当前状态。

## 验证与范围

不启动游戏的单元测试见[代码结构与验证](architecture.md#无需游戏的验证)。

验证真实游戏内的 MCP 动作链（Linux 与 Windows 均适用）：先按[构建与隔离实例](roundtrip.md#前提与构建)准备好隔离运行时，再分别在两个终端运行：

```sh
# 终端一：启动带测试战斗场景的图形窗口（Windows 将 python3 换为 python）
python3 scripts/run_roundtrip.py --windowed --play-scenario armaments_free --potion-scenario skill

# 终端二：待主菜单加载完成后运行（Windows 使用 .\.tmp\mcp-venv\Scripts\python.exe，报告路径每次换新）
.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_action_observations --report .tmp/action-chain/run.json
```

脚本会创建战斗并依次验证连续动作、选牌、截图、结束回合和过期令牌拦截，通过后输出 `PASS`。Linux 批量多局回归请用[图形测试套件](gui-testing.md)。
