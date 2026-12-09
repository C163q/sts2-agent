# 先古之民、通用事件、确认弹窗与占卜

本文覆盖常规先古之民房间、问号通用事件、事件放弃确认弹窗以及占卜（Crystal Sphere）小游戏的接口。终章建筑师对话见[终章与一局结算](run-ending.md)，进入假商人后的购物见[商店](rooms.md#商店)。

---

## 先古之民

对应 `scene: "ancient"`，沿游戏原生对话与馈赠选择流程逐项推进。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_ancient` | 读取已展示对话、馈赠正文与逐项悬停解释 | `preset`（`default`/`full`/`summary`）、`option_ids`（非负整数数组，缺失项记入 `errors` 中的 `option_ids_not_found`） |
| `advance_dialogue` | 点击对话继续区域推进一句（与终章建筑师共用） | `preset` |
| `choose_ancient_option` | 点击一个启用的馈赠选项 | `option_id`（必填，非负整数）、`preset` |
| `proceed` | 选择完成后点击前进按钮（通常打开地图） | `preset` |

### 观察与常见遗物衔接

- `ancient` 对象包含 `status`、`name`、`epithet`（称号）、`description`、`dialogue[] {speaker, text}`、`options[] {id, title, description, enabled, lethal_warning}`、`continue` 与 `proceed`。基础观察和 `inspect_ancient(preset="summary")` 省略 `hover_tips` 与 `lethal_warning: false`（仅保留 `true` 的致死红框警告）。
- 翻页后选项 ID 重新分配，不复用旧页 ID；选项引发选牌、附魔、变牌、卡牌包或奖励时，动作会停在对应边界，交由[选牌工具](card-selection.md)或[奖励工具](rooms.md#战后奖励)处理。
- 几个常见先古遗物的原生衔接：
  - **低语耳环（`WhisperingEarring`）**：首回合自动出牌阶段由游戏自动打出并自动做期间选牌，结束后才把控制权交回玩家；
  - **佩尔之眼（`PaelsEye`）**：首次“未手动出牌”回合结束时直接获得额外玩家回合，`end_turn` 会直接停在该额外回合；
  - **佩尔之牙（`PaelsTooth`）**：领取时走多选删牌；战后返还并升级的随机卡牌由原生钩子决定；
  - **放电异虾（`ElectricShrymp`）**：走 `deck_enchant` 选牌与预览，注能牌在首回合自动打出。

**代码与验证**：[AncientInspection.cs](../../src/Sts2Agent/Observation/AncientInspection.cs)、[GameAdapter.Ancient.cs](../../src/Sts2Agent/Adapter/GameAdapter.Ancient.cs)、[ancient_details.py](../../src/sts2_mcp/output/ancient_details.py)；独立场景启动 `python3 scripts/run_roundtrip.py --windowed --ancient-scenario shrymp` 后运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_ancients --scenario shrymp --report .tmp/ancient-check/shrymp.json`，套件见 [gui_suite_ancient_inspection.json](../../tests/game/data/gui_suite_ancient_inspection.json) 与 [gui_suite_ancient_choice_recovery.json](../../tests/game/data/gui_suite_ancient_choice_recovery.json)。

---

## 通用事件

对应 `scene: "event"`（含默认事件页与战斗背景事件；如果问号节点直接进入战斗、商店或宝箱，则按实际房间使用对应工具）。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_event` | 读取当前页事件叙事正文、选项与悬停解释（占卜界面也复用此工具） | `preset`（`default`/`full`/`summary`）、`include_image`（仅占卜生效，默认 `false`） |
| `choose_event_option` | 点击一个启用的事件选项 | `option_id`（必填，非负整数）、`preset` |
| `proceed` | 点击事件完成后生成的前进按钮 | `preset` |

### 观察与交互边界

- 基础观察的 `event` 与 `inspect_event(preset="summary")` 相同，提供 `status`、`name`、`options[] {id, title, description, enabled, lethal_warning?}` 和 `proceed`，省略事件页面叙事 `description`、`hover_tips` 和 `lethal_warning: false`。需要阅读剧情正文或选项悬停提示时调用 `inspect_event()`。
- **普通选项 vs `proceed`**：事件中写着“继续”“离开”“战斗”的普通选项仍通过 `choose_event_option` 点击；只有事件全部结束后生成的底部前进按钮才用 `proceed()`。
- **危险项警告**：`lethal_warning` 直接反映游戏原生红框提示，单人模式下允许选择危险选项，工具不代做决定。
- **后续流程**：事件触发选牌、奖励、战斗或整局死亡时，分别停在 `choice_required`、`action_completed`、`player_ready`（首回合直接触发选牌或胜负时也可停在 `choice_required`、`combat_won` 或 `combat_lost`）或 `run_lost`。事件战斗后调用 `proceed` 的去向由游戏原生流程决定（例如 Battleworn Dummy 会回到父事件继续结算，普通事件战则正常打开地图）。未适配的专属小游戏或陌生弹窗会返回 `manual_input_required`。

### 事件确认弹窗

Trial 事件第二次拒绝会弹出原生“放弃本局”确认框，此时 `screen.view` 为 `"confirmation"`，基础观察直接提供 `confirmation` 对象（无需额外详情工具）：

```json
{
  "scene": "event",
  "screen": {"status": "visible", "view": "confirmation"},
  "confirmation": {
    "status": "visible",
    "type": "abandon_run",
    "title": "Are you sure?",
    "description": "Abandoning the game will result in a loss.",
    "options": [
      {"id": "confirm", "text": "Yes", "enabled": true},
      {"id": "cancel", "text": "No", "enabled": true}
    ]
  },
  "available_actions": ["respond_to_confirmation"]
}
```

- 调用 `respond_to_confirmation({"option": "cancel"})` 点击 No，返回原事件；
- 调用 `respond_to_confirmation({"option": "confirm"})` 点击 Yes，执行原生放弃流程并返回 `run_lost`（之后按[终章与一局结算](run-ending.md)继续）。
- 该工具仅处理当前单人 Trial 事件打开的确认框；其他未知弹窗仍返回 `manual_input_required`。

**代码与验证**：[EventInspection.cs](../../src/Sts2Agent/Observation/EventInspection.cs)、[GameAdapter.Event.cs](../../src/Sts2Agent/Adapter/GameAdapter.Event.cs)、[GameAdapter.Confirmation.cs](../../src/Sts2Agent/Adapter/GameAdapter.Confirmation.cs)、[event_details.py](../../src/sts2_mcp/output/event_details.py)；独立场景启动 `python3 scripts/run_roundtrip.py --windowed --event-scenario tea` 后运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_events --scenario tea --report .tmp/event-check/tea.json`，确认框套件见 [gui_suite_confirmation_recovery.json](../../tests/game/data/gui_suite_confirmation_recovery.json)。

---

## 占卜小游戏

对应 Crystal Sphere 事件，进入后 `screen.view` 为 `"divination"`，通过事件选项进入。支持**默认文字棋盘**与**按需附加棋盘 PNG**。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `get_observation` | 读取文字棋盘、碎片、剩余次数、当前工具与对白（不含教学与 PNG） | `preset` |
| `inspect_event` | 在 `get_observation` 基础上，于 `full`/`default` 附带教学说明；传 `include_image: true` 时在结果中附加当前棋盘 PNG | `preset`、`include_image`（布尔，默认 `false`） |
| `set_divination_tool` | 在大范围（`big`，3×3 按边界裁剪）和小范围（`small`，单格）间切换，不消耗次数；可直接调用，返回 `actions_only` 上下文 | `tool`（`"big"` / `"small"`）、`preset` |
| `divine` | 用当前工具揭开一个仍被覆盖（`#`）的格子，消耗一次次数 | `x`、`y`（整数 `0..10`）、`preset` |
| `proceed` | `phase` 为 `"finished"` 且前进按钮启用时离开小游戏 | `preset` |

### 文字棋盘格式

棋盘固定 `11×11`，左上角 `(0, 0)`，`x` 向右、`y` 向下（范围 `0..10`）。`divination.grid` 包含 11 行 `cell_rows` 和 `visible_fragments[]`：

| 字符 | 含义 |
| --- | --- |
| `#` | 仍被覆盖（揭开动画未结束时也可能暂留 `#`，实际能否点击以 `phase: "playing"` 且 `available_actions` 包含 `divine` 为准） |
| `.` | 已揭开且为空，或棋盘边缘空白 |
| `s` | 已露出图案局部，整体尚未全部揭开 |
| `S` | 该图案已全部揭开（不代表已领取对应奖励） |

- 每个 `s` / `S` 格在 `visible_fragments` 中记录 `{"x": 5, "y": 0, "appearance": "potion.base"}`（无法识别时为 `"unrecognized"`）。
- 图案不旋转，已知尺寸（宽×高）：普通药水 `1×3`、圆瓶 `2×2`、卡牌 `2×2`、遗物箱 `4×4`、金币 `1×1` 或 `2×1`（完整部位词表见 [divination_patterns.json](../../src/sts2_mcp/data/divination_patterns.json)）。卡牌仅在揭开顶部横幅时能看出稀有度，底层不会提前泄露迷雾下的图案或随机奖励。
- `divination.phase` 取值为 `playing` / `settling` / `finished`。揭开后可能中途触发奖励或选牌，按正常边界停下处理；若地图或牌组覆盖了棋盘，`divination.status` 变为 `covered`，关闭覆盖页后可继续。
- **可选图片**：仅 `inspect_event({"include_image": true})` 会附加一张裁剪自游戏视口的 PNG（MCP `ImageContent` 块，并在 `grid.image` 中记录宽高），不会自动存盘，与[截图存档工具](screenshots.md)完全独立。

**代码与验证**：[DivinationBoard.cs](../../src/Sts2Agent/Observation/DivinationBoard.cs)、[DivinationGlyphs.cs](../../src/Sts2Agent/Observation/DivinationGlyphs.cs)、[GameAdapter.Divination.cs](../../src/Sts2Agent/Adapter/GameAdapter.Divination.cs)、[divination_details.py](../../src/sts2_mcp/output/divination_details.py)；套件见 [gui_suite_divination_recovery.json](../../tests/game/data/gui_suite_divination_recovery.json)、[gui_suite_divination_tool_view.json](../../tests/game/data/gui_suite_divination_tool_view.json) 与 [gui_suite_event_inspection.json](../../tests/game/data/gui_suite_event_inspection.json)。
