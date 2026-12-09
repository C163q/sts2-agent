# 终章与一局结算

本组接口覆盖单人模式第三幕结束后的**建筑师对话（`epilogue`）**，以及整局胜负后的**结算、时间线解锁与返回主菜单（`run_result`）**。工具不会自动新开一局，也不会操作从主菜单手动打开的独立时间线页面。

## 工具与整体流程

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `get_observation` | 读取当前完整气泡或当前结算页的静态内容 | `preset` |
| `advance_dialogue` | 推进建筑师对话一句（与先古之民共用） | `preset` |
| `proceed` | 点击建筑师对话最后的前进按钮，进入胜利结算 | `preset` |
| `inspect_run_result` | 读取当前结算/解锁页的完整效果说明与悬停解释 | `preset`（`default`/`full`/`summary`） |
| `run_result_option` | 点击 `run_result.options` 中启用的按钮或时间线章节条目 | `option_id`（必填，字符串）、`preset` |

典型流程：
1. 第三幕最终 Boss 奖励页调用 `proceed()` → 进入 `scene: "epilogue"`（建筑师背景仍保留当前可读的顶栏/战斗查看工具，地图或牌组覆盖时会隐藏底层气泡）。
2. 按 `available_actions` 依次调用 `advance_dialogue()`，到最后一句调用 `proceed()` → 进入 `scene: "run_result"`，动作回执返回 `stop_reason: "run_won"`（失败结局返回 `"run_lost"`）。
3. **首次进入结算页（`run_won` / `run_lost`）会撤销原有玩法许可**；调用 `get_observation()` 或 `inspect_run_result()` 取得当前页许可，再按 `run_result.options` 依次用 `run_result_option` 翻页、揭晓/阅读章节解锁或返回主菜单（后续翻页返回 `action_completed` 且满足公共条件时可延续许可，需要新按钮 ID 时按需读取详情）。
4. 注意：`main_menu` 按钮在有新解锁时文字可能显示为 `Unlock`，点击后会先进入时间线；**只有当 `scene` 变为 `"main_menu"` 时才真正回到了主菜单**。

## 暂停菜单

单人游玩时，`open_pause_menu` 点击右上角的「设置」。菜单打开后，`get_observation` 保留房间的 `scene`，将 `screen` 标为 `{"status": "covered", "view": "pause_menu"}`，并在 `pause_menu.options` 提供各选项的 `id`、英文按钮文字 `text` 和 `enabled`。以当前 `available_actions` 和选项状态为准。

| 调用 | 原生行为 |
| --- | --- |
| `pause_menu_option({"option_id": "resume"})` | 点击「继续」，关闭菜单并恢复游玩。 |
| `pause_menu_option({"option_id": "abandon"})` | 点击「放弃」，停在原生确认框，回执为 `choice_required`。 |
| `pause_menu_option({"option_id": "save_and_quit"})` | 点击「保存并退出」，按原生存档机制返回主菜单。回执中的 `scene: "main_menu"` 表示已返回。 |

放弃确认框的 `confirmation.source` 为 `"pause_menu"`。调用 `respond_to_confirmation({"option": "cancel"})` 会返回暂停菜单。调用 `respond_to_confirmation({"option": "confirm"})` 会放弃本局并进入败北结算。

图形回归见 [暂停菜单套件](../../tests/game/data/gui_suite_pause_menu.json)。验证保存退出时，先用新的工作目录启动隔离实例。

```sh
python3 scripts/run_roundtrip.py --windowed --pause-scenario saved --work-dir .tmp/pause-save/game
```

进主菜单后，在另一个终端执行验证器。

```sh
STS2_AGENT_VERIFY_IPC_DIR="$PWD/.tmp/pause-save/game/ipc" .tmp/mcp-venv/bin/python \
  -m tests.game.verifiers.verify_pause_menu --scenario save --report .tmp/pause-save/evidence.json
```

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

仅在当前气泡文字显示完整时返回正文，不提前透露后续台词。

## 结算观察（`run_result`）

结算后的观察以 `run_result` 展示当前阶段。通过 [主菜单](character-selection.md#主菜单与单人模式) 打开的时间线使用相同结构，字段名为 `timeline`。两条入口共用 `inspect_run_result` 和 `run_result_option`。

| 字段 | 含义 |
| --- | --- |
| `status` | 展示状态（`visible` / `not_ready` / `covered`），动画/打字/分数条未播完时为 `not_ready` |
| `phase` | `outcome`（首屏）、`summary`（计分汇总）、`tutorial`（时间线教程）、`timeline`（时间线）、`epoch`（章节故事）、`unlock`（解锁确认），原生提供时也识别 `history` 与 `leaderboard` |
| `title` / `texts` | 页面横幅，以及尚未结构化的正文、故事、进度（如 `[140/200]`）和英文转写的死亡原因/日期 |
| `score_lines` | 当前可见计分行：`[{label, value}]` |
| `badges` | 当前可见徽章名称与等级（`bronze`/`silver`/`gold`） |
| `discoveries` | 本局发现计数（`cards`/`relics`/`potions`/`enemies`/`epochs`）；悬停列表沿用原生最多列 10 项后省略的截断 |
| `cards` / `relics` / `potions` | 当前已揭示的解锁物品，或历史页的牌组条目和物品。解锁物品的正文由 `inspect_run_result` 提供。历史牌组条目提供卡名与牌面属性，使用其 `card:N` 打开[卡牌详情](inspections.md#卡牌详情inspect_card_detail)。 |
| `options` | 当前可操作按钮或时间线章节条目：`[{id, text, enabled}]`，调用 `run_result_option` 时原样传 `id` |

几个实用细节：
- **胜利横幅与零血**：原版第三幕“胜利？”流程会先让玩家生命归零再弹出 `Victory...?`，因此 `run_won` / `run_lost` 严格以游戏原生胜负横幅为准，不要用结算时 HP 为 0 判断胜负。
- **时间线与章节**：时间线中待揭晓与已揭晓的条目分别提供 `Reveal` / `View` 选项（ID 形如 `epoch:N`），打开章节后如原生提供翻页按钮可用 `next_chapter` / `previous_chapter`。如果目标条目滚在屏幕外，`run_result_option` 会先滚动露出再点击（滚动后若失败须重新观察）。
- **本局历史与榜单**：当前游戏版本中 `View Run` 入口本身被原版禁用；每日挑战榜单已按原生按钮识别，但尚未在真实 GUI 中实测。

## 验证入口

- **代码**：[EpilogueInspection.cs](../../src/Sts2Agent/Observation/EpilogueInspection.cs)、[RunResultInspection.cs](../../src/Sts2Agent/Observation/RunResultInspection.cs)、[GameAdapter.RunEnding.cs](../../src/Sts2Agent/Adapter/GameAdapter.RunEnding.cs)、[run_ending_details.py](../../src/sts2_mcp/output/run_ending_details.py)。
- **图形套件**：[gui_suite_run_ending.json](../../tests/game/data/gui_suite_run_ending.json)（第三幕入口与建筑师前进）、[gui_suite_result_option.json](../../tests/game/data/gui_suite_result_option.json)（结算翻页与拒绝恢复）、[gui_suite_result_inspection.json](../../tests/game/data/gui_suite_result_inspection.json)。
- **完整胜负与解锁验证（须独立实例，勿放入复用套件）**：

  ```sh
  # 终端一：场景可选 victory_unlock / death / event_death
  python3 scripts/run_roundtrip.py --windowed --ending-scenario victory_unlock

  # 终端二：传入相同场景与新的报告路径（自定义 --work-dir 时用 STS2_AGENT_VERIFY_IPC_DIR 指定 ipc 目录）
  .tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_run_ending --scenario victory_unlock --report .tmp/ending-check/victory.json
  ```
