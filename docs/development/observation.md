# 游戏基础观察（`get_observation`）

`get_observation`（底层文件操作名为 `get_state`）读取游戏当前画面的结构化英文快照，是了解当前场景、可用工具和主要静态信息的总入口。允许读取的范围见[可见信息边界](../observation.md)，公共空值与许可规则见[MCP 接入指南](mcp.md#公共输出规则)。

## MCP 输出预设

`get_observation` 只接受一个可选参数 `preset`，每次调用都会实时采样、完整校验并刷新内部操作许可：

| `preset` | 返回内容 |
| --- | --- |
| `default`（默认） | 完整基础观察，按[公共规则](mcp.md#输出预设preset与空值过滤)省略普通空值 |
| `full` | 与 `default` 内容范围相同，保留全部 `null` 和布尔标记 |
| `summary` | 在 `default` 基础上进一步精简：合并血量与能量格式、卡牌改用共用摘要、顶栏只留关键数字、省略战斗单位的空子列表（`powers`、`orb_slots`、`sovereign_blades`） |
| `actions_only` | 最小上下文：仅 `scene`、`screen`、`available_actions`，以及存在待处理选牌时的 `selection: {type, status}` 和页面更新提示 `notes.presentation` |
| `top_bar` | 在 `actions_only` 基础上附带 `default` 顶栏（保留 `relic_count`，去掉 `relics` 列表） |

### `summary` 精简规则

- **战斗单位**（`player`、`enemies[]`、`allies[]`）：
  - `hp` / `max_hp` / `hp_display` 合并为 `health` 字符串（如 `"70/80"`、`"∞"`、`"dead"`、`"unknown"`；隐藏或不完整时显式保留 `health: null`）；
  - 保留可见的 `hp_preview`（毒/灾厄血条预示）和友方 `block_shared_with`；
  - 省略空的 `powers`、`orb_slots`、`sovereign_blades`（非空球槽仍保留槽位顺序和空槽 `null`）。
- **玩家能量**：完整的 `energy` / `max_energy` 合并为 `"3/3"` 并省略 `max_energy`（数字不完整时省略）；`stars` 保持原整数。
- **所有标准卡牌**：使用[共用卡牌摘要](inspections.md#共用卡牌格式)（保留身份、费用、可见附魔/Affliction 和非空标记，去掉稀有度、卡池、正文与提示）。
- **顶栏**：只保留 `gold`、`potion_slots`、`deck_count`、`relic_count`。

## 场景上下文与页面状态

### `scene` 与 `screen`

基础观察、动作回执和所有返回 `scene` 的详情工具共用同一套上下文定义（实现见 [ObservationContext.cs](../../src/Sts2Agent/Observation/ObservationContext.cs)）：

- **`scene`**：当前所处的战斗、房间或结算场景，取值为 `combat`、`rewards`、`rest_site`、`treasure`、`shop`、`ancient`、`event`、`map`、`epilogue`、`run_result`、`main_menu` 或 `unrecognized`。
  - 地图、牌组、牌堆、卡牌详情和遗物详情使用原场景的 `scene`（例如战斗中看牌组，`scene` 依然是 `"combat"`）；
  - 只有当前房间本身就是原生地图入口（如换幕后尚未选择先古节点）时，`scene` 才是 `"map"`；
  - `unrecognized` 表示当前画面未匹配已支持场景，也可能正在加载过渡，需结合 `screen` 和 `available_actions` 判断。
- **`screen.status`**：当前场景的可见状态，取值为 `visible`、`covered`、`hidden`、`not_ready` 或 `not_applicable`。
- **`screen.view`**：仅在识别到覆盖页或专门视图时出现，取值为 `map`、`deck`、`draw_pile`、`discard_pile`、`exhaust_pile`、`card_detail`、`pause_menu`、`compendium`、`potion_lab`、`main_menu`、`singleplayer`、`character_select`、`timeline`、`divination`、`confirmation`、`epilogue`、`run_result`。

例如在事件房打开全牌组，无论调 `get_observation` 还是 `inspect_deck`，返回的上下文都是 `scene: "event"`、`screen: {"status": "covered", "view": "deck"}`。

地图、牌组或牌堆覆盖下层房间时，`screen.status` 为 `"covered"`，但顶部栏如果仍然暴露在屏幕上，依然会照常读取。

卡牌详情、遗物详情、暂停菜单和局内百科页面覆盖房间内容与顶栏，`available_actions` 随当前覆盖页更新。

### 页面主体的展示状态

菜单、房间、卡牌详情等页面的主体对象用 `status` 表示展示进度。该字段与 `screen.status` 分开，例如暂停菜单为 `visible` 时，底层房间仍为 `covered`。

- `visible`：页面已展示完成（具体按钮是否可点仍以 `enabled` 和 `available_actions` 为准）；
- `not_ready`：页面仍在播入场动画或渐显文字，内容与可用动作可能还不全。此时会附带 `notes.presentation` 指出更新中的区域，稍后重新读取即可；
- `covered`：主体被其他页面遮挡，其下内容通常置为 `null`（结算页被覆盖时仍保留 `phase` 和空列表）。

房间主体的状态判定见 [PresentationState.cs](../../src/Sts2Agent/Observation/PresentationState.cs)。

## 主要玩法字段

以下说明以 `full` 完整结构为准（`default` 会按公共规则省略普通 `null`；完整契约见 [contracts/observation.py](../../src/sts2_mcp/output/contracts/observation.py)）。

### 通用与战斗字段

| 字段 | 说明 |
| --- | --- |
| `scene`、`screen` | 当前场景与页面覆盖状态 |
| `available_actions` | 当前允许调用的查看与操作工具名（不含 `get_observation`、截图与私有测试入口）；具体参数合法性仍在调用时复核 |
| `notes` | 客户端附带的英文说明（见[数值预览与提示说明](#数值预览与提示说明)），无适用内容时省略 |
| `turn` | 战斗中结束回合按钮显示的当前回合数；非战斗或未显示时为 `null` |
| `player` | 战斗中的玩家信息：`character`、生命（`hp`/`max_hp`/`hp_display`/`hp_preview`）、`block`、`energy`/`max_energy`/`stars`、`powers[]`、`hand[]`、`orb_slots`、`sovereign_blades[]`、牌堆计数（`draw_count`/`discard_count`/`exhaust_count`） |
| `enemies[]` | 从左到右排列的可见敌人：`id`（战斗 `CombatId`）、`name`、生命与 `hp_preview`、`block`、`powers[]`、`intents[]`（`category`/`value`） |
| `allies[]` | 从左到右排列的可见友方召唤物（如奥斯提）：`id`、`name`、生命与 `hp_preview`、`block`、`powers[]`；共享玩家格挡时带 `block_shared_with: "player"` |
| `buttons.end_turn` | 结束回合按钮的英文文字与 `enabled` 状态 |
| `top_bar` | 顶栏可见信息：`hp`/`max_hp`、`gold`、`floor`、`ascension`、`deck_count`、`room_icon`、`bosses[]`、`potion_slots`、`relics[]`、`relic_count` 及地图/牌组/设置入口可见性 |

几个容易踩坑的细节：
- **生命与格挡**：死亡显示和无限生命分别映射为 `hp_display: "dead"` / `"infinite"`，不会从模型偷补数字；正常显示的生命条没有格挡图标时归一化为 `block: 0`，隐藏则保持 `null`。
- **充能球顺序**：`player.orb_slots` 数组按**屏幕从左到右**排列，空槽为 `null`；非空球的 `slot_index` 则沿原生队列**从右到左**编号（`0` 是最右侧槽位，即 Dualcast 触发位置）。任一槽位被隐藏或裁剪时，整个 `orb_slots` 返回 `null`，避免把未知槽误当空槽。详见[充能球顺序](inspections.md#充能球顺序)。
- **毒与灾厄血条预示**：`hp_preview` 给出绿色毒伤段、紫色灾厄阈值和致死字体判断，详见[血条预示](inspections.md#血条预示)。
- **顶栏遗物数量**：`top_bar.relic_count` 表示原生遗物栏登记的持有总数，不受视口或悬停限制。

### 各场景主体与专门查看分工

基础观察提供当前页面的静态字段。卡牌正文、悬停解释、事件叙事和地图连线由对应的详情工具按需提供。

| 字段 | 场景 / 页面 | 基础观察提供的内容 | 详情或用法 |
| --- | --- | --- | --- |
| `main_menu` | 主菜单 / 单人模式菜单 | 可见按钮、英文文字与可用状态 | [主菜单与单人模式](character-selection.md#主菜单与单人模式) |
| `compendium` | 百科大全 | 可见栏目、说明与可操作按钮 | [百科大全](character-selection.md#百科大全) |
| `card_library` | 卡牌总览 | 当前条件、数量和完整牌面列表。`summary` 省略列表 | [卡牌总览](character-selection.md#卡牌总览) |
| `relic_collection` | 遗物收集 | 分类、先古之民分组与遗物条目，`summary` 保留分类数量与分组标题 | [遗物收集](character-selection.md#遗物收集) |
| `bestiary` | 怪物图鉴 | 侧栏条目、当前选择与行动或统计面板。`summary` 用分组数量和选中条目替代完整侧栏 | [怪物图鉴](character-selection.md#怪物图鉴) |
| `statistics` | 角色数据 | 总体统计和整页角色战绩 | [角色数据](character-selection.md#角色数据) |
| `potion_lab` | 药水研究所 | 按分类排列的药水与占位，`summary` 只列分类和数量 | [药水研究所](character-selection.md#药水研究所) |
| `character_select` | 标准模式选角 | 可见角色、当前选择、进阶控件和按钮 | [角色选择](character-selection.md#角色选择) |
| `timeline` | 从主菜单打开的时间线 | 当前阶段、已显示的内容与可用条目 | [时间线](run-ending.md#时间线) |
| `selection` | 选牌界面 | 选择类型、状态、提示、数量限制、已选 ID、按钮、升级预览状态、候选牌面与已展开比较 | [inspect_selection](card-selection.md) |
| `rewards` | 战后奖励 | 标题、完整可滚动奖励行（静态文字与状态）、前进/跳过按钮 | [inspect_rewards](rooms.md#战后奖励) |
| `rest_site` | 休息处 | 提示、选项名称与启用状态、前进按钮（不含说明正文） | [inspect_rest_site](rooms.md#休息处) |
| `treasure` | 宝箱房 | 箱子状态、已显现遗物的名称与启用状态、前进按钮（可见时保留 `relic: null`） | [inspect_treasure](rooms.md#宝箱房) |
| `shop` | 商店 | 界面状态（商人/商品页）、已展示商品的价格/可买状态/卡牌牌面、开关与前进按钮 | [inspect_shop](rooms.md#商店) |
| `ancient` | 先古之民 | 名称、称号、已显示对话、馈赠正文、仅 `true` 的致死警告、继续/前进按钮 | [inspect_ancient](events.md#先古之民) |
| `event` | 通用事件 | 事件名、选项效果、启用状态、仅 `true` 的致死警告、前进按钮（不含页面叙事） | [inspect_event](events.md#通用事件) |
| `pause_menu` | 暂停菜单 | 状态、可见选项 ID、英文文字与可用状态 | [暂停菜单](run-ending.md#暂停菜单) |
| `confirmation` | 放弃确认框 | 来源、标题、后果说明与确认/取消按钮 | [事件确认](events.md#事件确认弹窗)、[暂停菜单](run-ending.md#暂停菜单) |
| `divination` | 占卜小游戏 | 11×11 文字棋盘、可见碎片、剩余次数、工具、当前对白（不含教学与 PNG） | [inspect_event](events.md#占卜小游戏) |
| `epilogue` | 建筑师对话 | 当前完整气泡与继续/前进按钮 | — |
| `run_result` | 一局结算 | 阶段、横幅、正文、分数、徽章、发现统计、物品名/牌面、提示标题与按钮 | [inspect_run_result](run-ending.md) |
| `map` | 已展开地图 | 整幕按类型分组的节点 ID（`nodes_by_type`）、当前节点与可选节点（不含连线） | [inspect_map](map.md) |
| `deck` | 已打开全牌组 | 完整静态牌面列表、当前排序与升级预览状态（不含正文与悬停解释） | [inspect_deck](inspections.md#牌组与战斗牌堆浏览) |
| `relic_detail` | 遗物详情窗口 | 当前遗物、正文、风味文本与翻页状态 | [inspect_relic_detail](inspections.md#遗物详情窗口inspect_relic_detail) |
| `card_detail` | 卡牌详情浮层 | 当前放大的单张牌面、升级复选框和翻页控件状态 | [inspect_card_detail](inspections.md#卡牌详情inspect_card_detail) |
| `pile`、`cards`、`message` | 已打开战斗牌堆 | 当前牌堆类型、完整静态牌面列表与页底帮助（`summary` 省略 `message`；不含正文与悬停解释） | [inspect_pile](inspections.md#牌组与战斗牌堆浏览) |

## 基础观察中的卡牌字段（牌面格式）

基础观察的 `full`／`default` 使用[共用牌面格式](inspections.md#共用卡牌格式)，`summary` 使用卡牌摘要。下面是一张手牌的牌面：

```json
{
  "id": 0,
  "name": "Defend",
  "type": "Skill",
  "rarity": "basic",
  "visual_card_pool": "ironclad",
  "energy_cost": "1",
  "star_cost": null,
  "unplayable_markers": [],
  "outline": "cyan"
}
```

- `id`：同一战斗会话内的稳定卡牌实例 ID（同名副本不同 ID，重抽回手复用原 ID，不因手牌位置变化重排）。
- `name`：英文基础名加牌面当前可见的升级后缀（如 `True Grit+`）；未知或锁定牌保持占位标题，不暴露真实名称、牌型、稀有度或卡池。
- `type` / `rarity` / `visual_card_pool`：已识别卡牌的固有牌型、稀有度与实际外观卡池。
- `energy_cost` / `star_cost`：界面显示的费用文本（保留 `X`、`?` 等）。费用文字出现非默认颜色时附带 `energy_cost_color` / `star_cost_color`（`red` / `green` / `blue` / `other`）。
- `unplayable_markers`：费用图标上显示的禁用标记位置（`energy` / `star`）；为空不代表一定能打出。
- `outline`：当前牌框描边颜色（`none` / `cyan` / `gold` / `red` / `other`），仅反映外观，不代表合法性判断。
- `enchantment` / `affliction`：仅在已识别卡牌的原生附魔图标或 Affliction 覆盖可见时输出（附魔含 `name`、可见整数 `amount` 与置灰 `dimmed`；Affliction 含 `name`）。

## 数值预览与提示说明

客户端会根据当前返回内容自动附带简短英文 `notes`（见 [public_output.py](../../src/sts2_mcp/output/public_output.py)），帮助模型避免误解数值或界面状态：

- `enemy_attack_intents`：战斗结果包含敌人意图时出现，提醒攻击意图已包含当前易伤等预览修正（估算实际掉血仍需考虑格挡与奥斯提代受伤）。
- `card_values`：仅在 `inspect_hand` 返回手牌时出现，提醒牌面数值是当前上下文预览，瞄准具体敌人后可能变化。
- `selection`：有待处理选牌、切回战场或被覆盖时，提示如何切换眼睛或关闭覆盖页。
- `map`：基础观察包含 `map` 时，提醒连线已省略、需要细节请调 `inspect_map`。
- `divination`：占卜棋盘可见时，说明坐标规则、字符含义与已知图案尺寸。
- `presentation`：页面主体处于 `not_ready` 时，指出仍在更新的区块。
- `hover_tips_unavailable`：专门详情中某些已显示图标当前无法悬停时，列出对应来源路径。
- `interaction`：遇到未支持的弹窗或界面时，提示需要人工处理。

## 采样机制与调试

- **采样时机**：图形模式下在 Godot 主线程的 `RenderingServer.FramePostDraw`（渲染帧后）读取；无头模式回退到 `SceneTree.ProcessFrame`。采样不刷新 UI、不切换游戏语言。
- **命令行读取**：调试或排查问题时，可用文件客户端读取当前画面：

  ```sh
  # 玩法格式（不含控制元数据）
  python3 scripts/roundtrip_client.py --ipc-dir .tmp/live/ipc get_state

  # 原始协议格式（保留 snapshot_id、schema_version、各代次与 session）
  python3 scripts/roundtrip_client.py --ipc-dir .tmp/live/ipc get_state --raw
  ```

- **代码入口**：原生采样见 [GameObservation.cs](../../src/Sts2Agent/Observation/GameObservation.cs)，Python 校验与预设见 [observation_details.py](../../src/sts2_mcp/output/observation_details.py) 与 [observation_presets.py](../../src/sts2_mcp/output/observation_presets.py)。游戏内验证可使用图形套件 [gui_suite_observation_presets.json](../../tests/game/data/gui_suite_observation_presets.json) 与 [gui_suite_display_readers.json](../../tests/game/data/gui_suite_display_readers.json)，或独立启动 `--windowed --capture --check-observation` 跑 Mod 侧可见性自检。
