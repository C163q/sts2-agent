# 暂停、终章与一局结算

本文说明单人局内暂停、第三幕建筑师对话、胜负结算，以及从结算或主菜单打开的时间线。

## 暂停菜单

单人游玩时，`open_pause_menu` 点击右上角的「设置」。菜单覆盖当前房间，`scene` 保留房间类型，`screen.view` 变为 `pause_menu`。从 `get_observation` 的 `pause_menu.options` 中选取已启用的按钮，将其 ID 传给 `pause_menu_option`。

| `option_id` | 行为 |
| --- | --- |
| `resume` | 点击「继续」，关闭菜单并恢复游玩 |
| `compendium` | 打开[百科大全](character-selection.md#百科大全)，返回时仍处于暂停状态 |
| `abandon` | 点击「放弃」，打开确认框，停止原因为 `choice_required` |
| `save_and_quit` | 点击「保存并退出」，返回主菜单。稍后可从[继续游戏](character-selection.md#主菜单与单人模式)读取单人存档 |

放弃确认框的 `confirmation.source` 为 `pause_menu`。调用 `respond_to_confirmation` 时，`option` 为 `cancel` 会返回暂停菜单，为 `confirm` 会放弃本局并进入败北结算。

## 终章与结算流程

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `get_observation` | 读取当前完整气泡或当前结算页的静态内容 | `preset` |
| `advance_dialogue` | 推进建筑师对话一句（与先古之民共用） | `preset` |
| `proceed` | 点击建筑师对话最后的前进按钮，进入胜利结算 | `preset` |
| `inspect_run_result` | 读取结算页、时间线或百科[历史记录](character-selection.md#历史记录)的详情 | `preset`（`default`/`full`/`summary`），历史记录可按 `floors` 筛选楼层 |
| `run_result_option` | 点击 `run_result.options` 或 `timeline.options` 中启用的条目 | `option_id`（必填，字符串）、`preset` |

1. 第三幕最终 Boss 奖励页调用 `proceed`，进入建筑师对话。对话期间仍可查看画面上可用的顶栏和战斗信息。
2. 按 `available_actions` 调用 `advance_dialogue` 推进对话，到最后一句调用 `proceed`。胜利结算的停止原因为 `run_won`，败北为 `run_lost`。
3. 进入结算页后，调用 `get_observation` 或 `inspect_run_result` 取得操作许可，再从 `run_result.options` 选择按钮。
4. 点击 `main_menu` 返回主菜单。有新解锁时，该按钮可能显示为 `Unlock`，并先打开[时间线](#时间线)。

## 建筑师观察（`epilogue`）

```json
{
  "scene": "epilogue",
  "screen": {"status": "visible", "view": "epilogue"},
  "epilogue": {
    "status": "visible",
    "dialogue": {"speaker": "Ironclad", "text": "Enemy...\nKill..."},
    "continue": null,
    "proceed": {"text": "Continue", "enabled": true}
  }
}
```

当前气泡显示完整后返回正文。地图或牌组覆盖对话时，气泡正文随之隐藏。

## 结算观察（`run_result`）

结算后的观察以 `run_result` 展示当前阶段。

| 字段 | 含义 |
| --- | --- |
| `status` | 展示状态（`visible` / `not_ready` / `covered`），动画/打字/分数条未播完时为 `not_ready` |
| `phase` | `outcome`（首屏）、`summary`（计分汇总）、`tutorial`（时间线教程）、`timeline`（时间线）、`epoch`（章节故事）、`unlock`（解锁确认），原生提供时也识别 `history` 与 `leaderboard` |
| `title` / `texts` | 页面横幅，以及尚未结构化的正文、故事、进度（如 `[140/200]`）和英文转写的死亡原因/日期 |
| `score_lines` | 当前可见计分行：`[{label, value}]` |
| `badges` | 当前可见徽章名称与等级（`bronze`/`silver`/`gold`） |
| `discoveries` | 本局发现计数（`cards`/`relics`/`potions`/`enemies`/`epochs`）；悬停列表沿用原生最多列 10 项后省略的截断 |
| `cards` / `relics` / `potions` | 已揭示的解锁物品或历史页物品。`inspect_run_result` 的 `full`／`default` 提供解锁物品的正文和悬停解释。历史牌组的可点击条目以 `card:N` 打开[卡牌详情](inspections.md#卡牌详情inspect_card_detail)，历史遗物按下标打开[遗物详情](inspections.md#遗物详情窗口inspect_relic_detail) |
| `options` | 当前可操作按钮或时间线章节条目：`[{id, text, enabled}]`，调用 `run_result_option` 时原样传 `id` |

第三幕的 `Victory...?` 结局会先将玩家生命降到零。胜负以游戏显示的结算横幅为准。当前游戏禁用了结算页的 `View Run` 入口。

## 时间线

从结算进入时间线时，页面继续使用 `run_result`。从[主菜单](character-selection.md#主菜单与单人模式)进入时，`scene` 为 `main_menu`，`screen.view` 为 `timeline`，页面主体使用相同结构并放在 `timeline` 字段中。

待揭晓与已揭晓的章节分别显示 `Reveal` 和 `View`，ID 为 `epoch:N`。工具会先将目标条目滚入视口再点击，滚动后若失败需重新观察。章节翻页使用 `next_chapter` 或 `previous_chapter`。游戏可能要求先处理本次待揭晓章节才启用返回按钮。

## 验证入口

- **代码**：[EpilogueInspection.cs](../../src/Sts2Agent/Observation/EpilogueInspection.cs)、[RunResultInspection.cs](../../src/Sts2Agent/Observation/RunResultInspection.cs)、[GameAdapter.RunEnding.cs](../../src/Sts2Agent/Adapter/GameAdapter.RunEnding.cs)、[run_ending_details.py](../../src/sts2_mcp/output/run_ending_details.py)。
- **图形套件**：[gui_suite_run_ending.json](../../tests/game/data/gui_suite_run_ending.json)（第三幕入口与建筑师前进）、[gui_suite_result_option.json](../../tests/game/data/gui_suite_result_option.json)（结算翻页与拒绝恢复）、[gui_suite_result_inspection.json](../../tests/game/data/gui_suite_result_inspection.json)。
- 暂停操作见 [GameAdapter.PauseMenu.cs](../../src/Sts2Agent/Adapter/GameAdapter.PauseMenu.cs)，图形回归见 [gui_suite_pause_menu.json](../../tests/game/data/gui_suite_pause_menu.json)。验证保存退出时，在仓库根目录的两个终端分别执行以下命令，等游戏进入主菜单后再启动验证器。

  ```sh
  python3 scripts/run_roundtrip.py --windowed --pause-scenario saved --work-dir .tmp/pause-save/game
  ```

  ```sh
  STS2_AGENT_VERIFY_IPC_DIR="$PWD/.tmp/pause-save/game/ipc" .tmp/mcp-venv/bin/python \
    -m tests.game.verifiers.verify_pause_menu --scenario save --report .tmp/pause-save/evidence.json
  ```

- **完整胜负与解锁验证（须独立实例，勿放入复用套件）**：

  ```sh
  # 终端一：场景可选 victory_unlock / death / event_death
  python3 scripts/run_roundtrip.py --windowed --ending-scenario victory_unlock

  # 终端二：传入相同场景与新的报告路径（自定义 --work-dir 时用 STS2_AGENT_VERIFY_IPC_DIR 指定 ipc 目录）
  .tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_run_ending --scenario victory_unlock --report .tmp/ending-check/victory.json
  ```
