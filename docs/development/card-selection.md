# 选牌与查看战场

本组工具用于操作游戏中**已经打开的原生选牌界面**（包括战斗内选牌、战后卡牌奖励、休息处锻造/烹饪、商店删牌、先古之民与事件选牌）。

基础观察的 `selection` 只提供静态牌面，完整正文、悬停解释和升级预览开关由 `inspect_selection` 提供。公共预设、筛选、上下文和许可规则见[MCP 接入指南](mcp.md)。

## 工具总览

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_selection` | 读取完整候选、卡包、按钮、已展开预览及共享悬停解释；可选切换原生升级预览复选框 | `preset`（`default`/`full`/`summary`）、`card_ids`、`view_upgrades`（布尔） |
| `select_card` | 点击一张候选卡牌（多选为勾选/取消，单选可能立即提交） | `card_id`（非负整数）、`preset` |
| `selection_option` | 点击界面按钮（如确认、跳过、取消预览、退出选择、奖励替代按钮或选择卡牌包） | `option_id`（字符串）、`preset` |
| `set_selection_view` | 点击原生“眼睛”按钮，在查看战场和返回选牌之间切换 | `view`（`battlefield` / `selection`）、`preset` |

## 选牌数据结构与 `inspect_selection`

无论处于哪种选牌界面，外层 `scene` 始终保持底层房间（例如火堆锻造仍是 `scene: "rest_site"`，涅奥牌包仍是 `scene: "ancient"`）。`selection` 包含以下主要字段（无选牌时为 `null`）：

| 字段 | 含义 |
| --- | --- |
| `type` | `choose_one`、`reward`、`grid`、`combat_pile`、`deck`、`hand`、`hand_upgrade`、`deck_upgrade`、`deck_enchant`、`deck_transform`、`bundle`、`view_cards` 或 `unsupported` |
| `status` | `visible`（选牌界面可见）、`battlefield`（已切去查看战场）、`covered`（被牌组/地图等覆盖）、`unsupported`（尚未适配的选牌类型） |
| `prompt`、`min_select`、`max_select` | 界面提示文字（含卡包横幅与结果页底部说明）及数量限制 |
| `cards` | 完整可浏览候选列表（不受滚动位置截断）；隐藏或未支持时为 `null` |
| `selected_ids` | 当前已选中的卡牌 ID 列表 |
| `options` | 当前可见按钮的 `id`、英文 `text`、`enabled` |
| `can_view_battlefield` | 原生“眼睛”按钮当前是否可用 |
| `can_view_upgrades`、`view_upgrades` | 是否存在可操作的原生升级复选框，以及当前是否处于升级预览模式 |
| 预览与卡包字段 | 按类型出现：`upgrade_preview`（手牌升级）、`upgrade_previews`（牌组升级）、`enchantment` 与 `enchant_previews`（附魔）、`transform_previews`（变牌）、`bundles`（卡牌包） |

### `preset`、`card_ids` 与 `view_upgrades`

- **`preset`**：`default`（默认）和 `full` 提供完整牌面正文与悬停解释（`selection.cards` 的解释汇总去重到根级 `hover_tips`，`bundles[].cards` 与已展开比较两侧的解释保留在各自卡牌内）；`summary` 改用[共用卡牌摘要](inspections.md#共用卡牌格式)，并省略空预览数组和空 `bundles`（保留 `cards`、`selected_ids`、`options`、`selection.enchantment`）。
- **`card_ids`**：按整数 ID 筛选 `cards`、`bundles[].cards` 和已展开预览（预览按 `before.id` 匹配，保留整组 `before/after`）；`selected_ids`、提示和按钮始终保持完整。不存在的 ID 合并报告在 `errors: [{"code": "cards_not_in_selection", "card_ids": [...]}]`。
- **`view_upgrades`**：省略时不改动 UI（属于纯只读）；显式传 `true`/`false` 会真实点击原生升级复选框并等待画面稳定（目前见于 `deck_upgrade`、`deck_transform` 和 `view_cards`）。如果当前界面没有可操作的复选框，不会整次报错，而是返回当前数据并在 `errors` 中附带 `{"code": "upgrade_view_unavailable"}`。预览克隆复用原牌 ID，实际升级在确认提交后才发生。

## 选牌与按钮操作

### `select_card` 与 `selection_option`

- **`select_card({"card_id": 7})`**：点击对应候选。选牌被界面接受的勾选与取消会以 `card_selected` / `card_deselected` 记录在 `transition.events` 中（自动替换旧牌会先记取消再记选中）。如果目标滚在屏幕外，Mod 会先滚动露出并复核界面未变，再点击。
- **`selection_option({"option_id": "..."})`**：只允许点击 `selection.options` 中 `enabled: true` 的按钮。常见 ID：
  - `confirm`：提交当前选择（允许选 0 张的手牌选择也用它提交空选）；
  - `cancel_preview`：退出当前升级/附魔/变牌预览，回到候选列表并清空已选项；
  - `cancel`：放弃整个可取消的选择并返回原房间（如火堆或商店删牌）；
  - `skip`：跳过当前选牌或卡牌奖励；
  - `bundle:N`：选中第 N 个卡牌包；
  - `alternative:N`：卡牌奖励的遗物替代按钮（编号随当前页面位置生成，含义以 `text` 为准）。

动作完成后：未确认的多选停在 `choice_required`；提交完成后战斗内通常返回 `player_ready`，战斗外回到已知房间返回 `action_completed`，其余返回 `selection_resolved`。

## 特殊选牌界面说明

| 类型 | 操作方式与注意事项 |
| --- | --- |
| **卡牌奖励替代按钮**（`reward`） | `Sacrifice`（佩尔之翼）：消耗此份奖励不拿牌，每两次献祭触发获得遗物；`Reroll`（浮木）：重掷当前候选（每份奖励限一次，重掷后生成新候选 ID，不要复用旧 ID）。跳过卡牌奖励通常会返回奖励列表并保留该行 |
| **手牌升级**（`hand_upgrade`，如“武装”） | `select_card` 选中后停在 `choice_required` 并展开 `upgrade_preview`（`before`/`after` 复用同一原手牌 ID）；再点已选 ID 取消，点另一张改选，点 `confirm` 才真正升级。可升级手牌不足两张时，游戏可能直接自动处理而跳过界面 |
| **牌组升级与移除**（`deck_upgrade` / `deck`） | 选满后进入确认预览（`upgrade_previews`），预览期间 `cards` 为空，仅提供 `confirm`（提交）与 `cancel_preview`（退回候选页并清空已选）；要放弃整个选择，需先 `cancel_preview` 回到候选页，再点击该页启用的 `cancel` |
| **牌组附魔**（`deck_enchant`） | `selection.enchantment` 说明本次附魔效果，`enchant_previews` 展示已展开比较（多张附魔确认页原生可能只展示原牌，不会虚构附魔后预览） |
| **牌组变牌**（`deck_transform`） | `transform_previews` 每项含 `before`、`after`、`random`。原生随机轮换示意归一化为 `random: true, after: null`，不代表提前知道结果；确定变牌会给出 `after` |
| **卡牌包**（`bundle`） | 用 `selection_option({"option_id": "bundle:N"})` 整包选择，再用 `confirm` / `cancel_preview`，不能用 `select_card` 单拿包里某张牌 |
| **结果确认页**（`view_cards`，如潘多拉魔盒） | 展示已经完成变化的卡牌，只能调用 `confirm` 关闭，不能把其中卡牌当候选点击 |

## 查看战场（`set_selection_view`）

调用 `set_selection_view({"view": "battlefield"})` 点击原生“眼睛”按钮，可查看当前战场状态，用 `{"view": "selection"}` 返回选牌界面。

- 返回格式与 `get_observation({"preset": "actions_only"})` 一致（`scene`、`screen`、`available_actions`、`selection: {type, status}`），不带 `transition`，成功后刷新操作许可。
- 在战场视图下可以使用只读查看和允许的浏览页（牌组/牌堆/地图），但**不能出牌、结束回合或直接选被藏起来的候选**。
- 如果在选牌或查看战场期间打开了牌组/牌堆/地图，必须先用 `close_card_view` 或 `close_map` 关掉覆盖页，再继续操作。

## 代码与验证入口

- **代码**：[SelectionInspection.cs](../../src/Sts2Agent/Observation/SelectionInspection.cs)、[GameAdapter.Selection.cs](../../src/Sts2Agent/Adapter/GameAdapter.Selection.cs)、[selection_details.py](../../src/sts2_mcp/output/selection_details.py)、[selection_presets.py](../../src/sts2_mcp/output/selection_presets.py)。
- **命令行客户端**：`select_card --card-id N --expected-state <令牌>`、`selection_option --option-id confirm --expected-state <令牌>`、`set_selection_view --view battlefield`、`inspect_selection --view-upgrades/--no-view-upgrades`。
- **游戏内验证**：
  - 图形套件：[gui_suite_selection_upgrades.json](../../tests/game/data/gui_suite_selection_upgrades.json)、[gui_suite_selection_review.json](../../tests/game/data/gui_suite_selection_review.json)、[gui_suite_selection_view_review.json](../../tests/game/data/gui_suite_selection_view_review.json)。
  - 手牌升级独立验证：启动 `python3 scripts/run_roundtrip.py --windowed --play-scenario armaments`，再运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_hand_upgrade --report .tmp/upgrade-check/run.json`（报告目录须全新）。
