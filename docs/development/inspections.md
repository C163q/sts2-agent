# 专门查看与牌堆浏览

通过专门查看工具可以读取卡牌正文和悬停说明，也可以打开游戏的遗物详情、卡牌详情、牌组与战斗牌堆。

所有工具共用[MCP 公共输出与筛选规则](mcp.md#公共输出规则)：成功读取均会刷新内部操作许可，可直接继续合法动作；参数非法或明确未改动界面的拒绝保留原有许可。

## 共用约定

### 共用卡牌格式

跨工具的卡牌数据由 [card_format.py](../../src/sts2_mcp/output/card_format.py) 统一处理，分三种形态：

- **牌面格式**（`get_observation` 的 `full`／`default`）：包括当前可见的名称、牌型、稀有度、外观卡池、费用与颜色、不可打出标记、描边、附魔和 Affliction。列表条目附带页面使用的卡牌 ID。
- **完整格式**（卡牌查看工具的 `full`／`default`）：增加英文正文 `description` 和悬停解释。正文保留换行与动态数值，图标转为 `<Energy>`、`<Star>` 或 `<Icon:文件名>`。手牌、牌组、牌堆、卡牌总览和常规选牌列表的共享解释放在根级 `hover_tips[]`。单张详情、卡包和前后对照的解释随牌面返回。
- **摘要格式**（用于各工具 `summary`）：只保留 `id`、`name`、`type`、`energy_cost`、非空 `star_cost`、特殊费用颜色、非空 `unplayable_markers`、非 `none` 的 `outline`、可见 `enchantment` 和 `affliction`。

### 悬停解释去重与不可悬停提示

- **共享 `hover_tips[]`**：多个对象共用同一条关键词/卡牌说明（标题与正文均相同）时，在顶层去重为一条，并用 `card_ids`、`slot_indices`、`relic_indices` 或 `sources` 列出所有关联对象；标题相同但动态数字不同的解释会分别保留。
- **展示与悬停分离**：控件已显示在画面上、但当前交互被禁用无法悬停时，工具依然保留其静态数据，在 `full`/`default` 中附带 `notes.hover_tips_unavailable`（列出无法悬停的来源路径）；`summary` 不返回悬停正文与该提示（战斗对象、药水和遗物在 Mod 侧直接走静态读取）。

---

## 手牌详情（`inspect_hand`）

读取当前可见手牌的完整正文、共享悬停解释，以及战斗 HUD 上的能量、星星与牌堆计数（与 `card_ids` 筛选独立返回）。

- **参数**：`preset`（`default`/`full`/`summary`）、`card_ids`（手牌整数 ID 数组）。
- **返回**：`scene`、`screen`、`energy`、`max_energy`、`stars`、`draw_count`、`discard_count`、`exhaust_count`、`hand[]`、`hover_tips[]`（`summary` 省略 `hover_tips`、`notes.card_values`，并将能量合并为 `"3/3"`）。
- **缺失错误**：不在当前可见手牌中的 ID 合并为 `errors: [{"code": "cards_not_in_hand", "card_ids": [...]}]`（不区分不存在、已离手或不可见）。
- **提示**：有手牌时 `full`/`default` 附带 `notes.card_values`，提醒牌面数字是未瞄准具体敌人前的当前预览。
- **代码与验证**：[HandInspection.cs](../../src/Sts2Agent/Observation/HandInspection.cs)、[hand_details.py](../../src/sts2_mcp/output/hand_details.py)；只读校验运行 `python3 -m tests.game.verifiers.verify_hand --ipc-dir .tmp/live/ipc --output .tmp/live/hand.json --report .tmp/live/hand-check.json`，隔离自检加 `--check-hand`。

---

## 战斗对象与充能球（`inspect_combatants`）

读取当前无遮挡战场（及建筑师背景）上的玩家、敌人、友方召唤物、充能球与悬浮君王之剑。

- **参数**：`preset`（`default`/`full`/`summary`）、`sources`（点分隔路径字符串数组）。
- **返回**：`scene`、`screen`、`player`、`enemies[]`、`allies[]`、`hover_tips[]`（`summary` 合并 `health` 字符串、完全省略 `hover_tips`）。筛选压缩数组时额外提供 `source_indices` 映射原下标，无效路径合并为 `errors: [{"code": "combatant_sources_unavailable", "sources": [...]}]`。
- **出牌拖拽限制**：正在拖动/瞄准/打出卡牌（`InCardPlay`）期间，`summary` 仍可读，`full`/`default` 会拒绝并提示改用 `summary`。

### 充能球顺序

`player.orb_slots` 按**屏幕从左到右**排列，空槽保留 `null`；每个非空球的 `slot_index` 沿游戏原生队列**从右到左**编号，`0` 表示最右侧槽位（即 Dualcast 触发位）。容量为 `n` 时，数组下标 `i` 对应 `slot_index = n - 1 - i`。

3 个槽位仅有 1 个闪电球时的 `full` 示例：

```json
[null, null, {"slot_index": 0, "name": "Lightning", "passive": 3, "evoke": null}]
```

- `sources` 和 `hover_tips.sources` 使用**数组下标**（上例为 `player.orb_slots.2`），[充能球事件](transitions.md#期间事件transitionevents)使用 `slot_index`。
- 已有球的悬停说明由本工具读取，空槽通用帮助由 `inspect_ui` 提供。任一槽位被隐藏或裁剪时，整个 `orb_slots` 返回 `null`。

### 血条预示

基础观察与本工具共用 `hp_preview`（由 [HealthBarPreview.cs](../../src/Sts2Agent/Observation/HealthBarPreview.cs) 同步原生血条渲染）：

| 字段 | 含义 |
| --- | --- |
| `poison_damage` | 绿色段预示的下次毒掉血（含原生额外触发与修正，封顶当前生命）；未显示时为 `null` |
| `doom_threshold` | 紫色段表示的灾厄阈值；未显示（或毒已致死时原生隐藏紫色段）为 `null` |
| `lethal` | 血条数字呈致死绿色为 `"poison"`，致死紫色为 `"doom"`（原生已计入先触发的毒伤），普通颜色为 `null` |

无颜色段或血条不可读时，整个 `hp_preview` 为 `null`。

### `sources` 路径筛选

路径按**未筛选结果**的完整段精确匹配（`enemies.1` 不会匹配 `enemies.10`），常见示例：
- `player`、`player.block`、`player.powers`、`player.powers.0`、`player.orb_slots.0`、`player.sovereign_blades.0`
- `enemies`、`enemies.0`、`enemies.0.hp` / `max_hp` / `hp_display`（仅 `default`/`full`）、`enemies.0.health`（仅 `summary`）、`enemies.0.hp_preview`、`enemies.0.intents.0`
- `allies.0`、`allies.0.powers.0`

选中状态或意图时自动保留所属生物的 `id`/`name`。压缩后的数组用 `source_indices` 标出原下标，而 `hover_tips.sources` 始终保持规范原路径，可直接复用于下次 `sources` 请求。

- **代码与验证**：[CombatantInspection.cs](../../src/Sts2Agent/Observation/CombatantInspection.cs)、[combatant_details.py](../../src/sts2_mcp/output/combatant_details.py)；套件 [gui_suite_combatant_presets.json](../../tests/game/data/gui_suite_combatant_presets.json) 与 [gui_suite_hp_preview.json](../../tests/game/data/gui_suite_hp_preview.json)；CLI 支持 `inspect_combatants --preset ... --sources ...`。

---

## 界面悬停帮助（`inspect_ui`）

读取当前可见的顶栏（头像/进阶、生命、金币、房间、楼层、首领、地图/牌组/设置入口）和战斗通用区域（能量、星星、牌堆入口、结束回合、空充能球槽）的英文悬停说明。在[卡牌总览](character-selection.md#卡牌总览)页可查看筛选控件的说明，如 `card_library.costs.0`。在[角色数据](character-selection.md#角色数据)页，来源为 `statistics.overall.playtime` 和已显示进阶时的 `statistics.overall.ascensions`。

- **参数**：`preset`（`default`/`full`/`summary`，其中 `summary` 省略 `description`，只留 `title` 与 `sources`，适合先查有哪些可看来源）、`sources`（精确来源路径数组，如 `["top_bar.hp", "player.energy"]`）。
- **返回**：`scene`、`screen`、`hover_tips[]`（每项含 `title`、`description`、`sources`）。未匹配路径合并到 `errors: [{"code": "ui_sources_unavailable", "sources": [...]}]`。
- **代码与验证**：[UiInspection.cs](../../src/Sts2Agent/Observation/UiInspection.cs)、[ui_details.py](../../src/sts2_mcp/output/ui_details.py)；套件 [gui_suite_ui_context.json](../../tests/game/data/gui_suite_ui_context.json)，只读校验运行 `python3 -m tests.game.verifiers.verify_ui --ipc-dir .tmp/live/ipc --output .tmp/live/ui.json --report .tmp/live/ui-check.json`。

---

## 药水详情（`inspect_potions`）

读取当前暴露药水栏的槽位、药水正文、共享悬停说明与固定槽位帮助（使用与丢弃见[战斗与药水操作](combat.md#使用与丢弃药水use_potion--discard_potion)）。

- **参数**：`preset`（`default`/`full`/`summary`）、`slot_indices`（0 起的原始槽位数组，与 `use_potion.potion_slot` 一致）。
- **返回**：
  - `potion_slots[]`：按从左到右排列，空槽保留 `null`，占用项含 `name`、静态提示（如商店中恶臭药水的 `usable_here`/`bouncing`），`full`/`default` 另有 `description`；
  - `slot_indices[]`：仅显式传入筛选数组时返回，与 `potion_slots` 逐项对应原槽位；
  - `slot_tip`：`full`/`default` 固定返回一份通用药水槽帮助（满栏或空筛选也保留）；
  - `hover_tips[]`：`full`/`default` 的额外关键词解释，通过原始 `slot_indices` 关联。
- **缺失与不可读边界**：越界下标记入 `errors: [{"code": "potion_slot_indices_out_of_range", "slot_indices": [...]}]`（仍属成功读取）。若药水栏容器或**任一槽位/图标**隐藏、被裁剪或未就绪，基础观察将整栏标为 `potion_slots: null`，`inspect_potions` 返回 `illegal_action`（即使筛选的目标槽位本身可见）；这与“已显示但暂时无法悬停”不同，后者仍返回静态数据并附 `notes.hover_tips_unavailable`。
- **代码与验证**：[PotionInspection.cs](../../src/Sts2Agent/Observation/PotionInspection.cs)、[potion_details.py](../../src/sts2_mcp/output/potion_details.py)；套件 [gui_suite_potion_inspection.json](../../tests/game/data/gui_suite_potion_inspection.json)；CLI 支持 `--preset` 与 `--slot-indices`。

---

## 遗物栏（`inspect_relics`）

读取当前遗物栏中已显示的遗物名称、计数、图标状态、原生正文与附带悬停解释（不包含风味文本）。

- **参数**：`preset`（`default`/`full`/`summary`）、`relic_indices`（当前未筛选列表的 0 起下标数组；因遗物无稳定 ID，遗物增减或重排后需重新读取）。
- **返回**：
  - `relics[]`：每项含 `name`、可见整数 `counter`（无计数为 `null`，`0` 保留）、蜡质熔化 `melted`（`true`/`false`，非蜡质为 `null`）、图标置灰 `grayed_out`、激活发光 `pulsing`（后两项的 `false` 在 `default`/`summary` 中省略），`full`/`default` 另有 `description`；
  - `relic_indices[]`：仅显式传入筛选数组时返回，映射每项在未筛选列表中的原位置；
  - `hover_tips[]`：`full`/`default` 的去重附带解释，通过未筛选 `relic_indices` 关联。
- **缺失项**：越界下标记入 `errors: [{"code": "relic_indices_out_of_range", "relic_indices": [...]}]`（仍属成功读取）。
- **注意**：普通置灰（`grayed_out: true`）的遗物通常仍可正常悬停阅读说明。
- **代码与验证**：[RelicInspection.cs](../../src/Sts2Agent/Observation/RelicInspection.cs)、[relic_details.py](../../src/sts2_mcp/output/relic_details.py)；套件 [gui_suite_relic_inspection.json](../../tests/game/data/gui_suite_relic_inspection.json)，只读校验运行 `python3 -m tests.game.verifiers.verify_relics --ipc-dir .tmp/live/ipc --output .tmp/live/relics.json --report .tmp/live/relics-check.json`。

---

## 遗物详情窗口（`inspect_relic_detail`）

查看一组遗物的效果时，用 `inspect_relics` 读取遗物栏，或在[遗物收集](character-selection.md#遗物收集)页用 `inspect_compendium` 筛选。要阅读单件遗物的风味文本或翻页，用 `inspect_relic_detail` 打开原生窗口。

| 来源 | 打开参数 | 翻页范围 |
| --- | --- | --- |
| 遗物收集 | `relic_id`，当前页条目的 `id` | 整个收集页，跨分类，含占位条目 |
| 局内遗物栏 | `relic_index`，未筛选的 `inspect_relics` 列表下标 | 当前持有的遗物 |
| 对局历史 | `relic_index`，百科[历史记录](character-selection.md#历史记录)用 `run_history.relics` 下标，结算页用 `run_result.relics` 下标 | 当前玩家的遗物 |
| 商店 | `item_id`，商品的 `id` | 仅当前商品 |

下标从 0 开始。每次传一个打开或控制参数，省略时读取当前窗口。`screen.view` 为 `relic_detail`，`get_observation` 和工具均返回 `relic_detail.relic`。已发现的遗物显示 `name`、`rarity`、`description` 和 `flavor`，工具另附 `hover_tips`。`summary` 只保留名称与稀有度。窗口显示占位时返回 `status`（`unknown` 或 `locked`），`default` 和 `full` 附通用说明。

根据 `can_previous` 和 `can_next` 传 `direction: "previous"` 或 `"next"`。调用 `inspect_relic_detail({"close":true})` 返回来源页，回执包含当前上下文和可用操作。

- **代码与验证**：[RelicDetailView.cs](../../src/Sts2Agent/Observation/RelicDetailView.cs)、[GameAdapter.RelicDetail.cs](../../src/Sts2Agent/Adapter/GameAdapter.RelicDetail.cs)。[卡牌详情套件](../../tests/game/data/gui_suite_card_detail.json) 在牌组、商店和历史页交替打开遗物和卡牌详情。[暂停菜单验证](../../tests/game/verifiers/verify_pause_menu.py) 在百科入口可用时检查遗物收集与返回。

## 卡牌详情（`inspect_card_detail`）

打开卡牌详情前，先观察来源页，再把条目 ID 传给 `inspect_card_detail`。

| 来源 | 打开参数 | 可浏览的卡牌 |
| --- | --- | --- |
| [卡牌总览](character-selection.md#卡牌总览) | `card_id`，使用当前结果的整数 ID | 按筛选后的顺序浏览已发现的牌 |
| 全牌组 | `card_id`，使用 `deck:N` | 按当前牌组列表翻页 |
| 网格选牌、事件卡牌列表（`view_cards`） | `card_id`，使用候选的整数 ID | 按当前列表翻页 |
| 奖励候选、选一张、卡牌包确认页 | `card_id`，使用候选的整数 ID | 指定的一张候选卡 |
| 商店库存 | `item_id`，使用商品的整数 ID | 当前商品卡 |
| 对局历史的牌组 | `card_id`，使用可点击条目的 `card:N` | 按历史牌组列表翻页 |

普通手牌、手牌选牌和战斗牌堆浏览页没有原生详情入口。战斗中的网格选牌属于选牌界面。升级、附魔或变牌动作的前后对照见 [inspect_selection](card-selection.md)。

详情打开后，按 `can_view_upgrades` 设置 `view_upgrades`，或按 `can_previous`、`can_next` 传入 `direction: "previous"` 或 `"next"` 翻一页。每次至多传一个打开或控制参数，省略时读取当前详情。

`card_detail.card` 返回当前牌面。`default` 和 `full` 附带正文和悬停解释，`summary` 使用卡牌摘要。`view_upgrades` 记录复选框状态。`full` 用 `null` 表示控件不可用。打开或翻到已升级的牌时，游戏默认展示升级面。调用 `close_card_view` 返回来源页。

- **代码与验证**：[CardDetailView.cs](../../src/Sts2Agent/Observation/CardDetailView.cs)、[GameAdapter.CardDetail.cs](../../src/Sts2Agent/Adapter/GameAdapter.CardDetail.cs)、[gui_suite_card_detail.json](../../tests/game/data/gui_suite_card_detail.json)。

## 牌组与战斗牌堆浏览

全牌组、抽牌堆、弃牌堆、消耗牌堆共用游戏的**单一卡牌浏览层**：调用会真实打开或复用原生页面，一次返回完整可浏览列表，并**保持页面打开**，直到调用 `close_card_view()`（或人工返回）关闭。

打开其中任意一种卡牌页会替换当前已打开的卡牌页；地图位于独立图层，因此在地图之上打开牌组后，调用 `close_card_view()` 只关闭牌组，保留底层地图。

### 全牌组（`inspect_deck`）

- **参数**：
  - `preset`（`default`/`full`/`summary`）、`card_ids`（`deck:N` 字符串 ID 数组，缺失报告 `cards_not_in_deck`）；
  - `view_upgrades`（布尔，控制原生升级预览复选框）；
  - `sort_by`（`obtained` / `type` / `cost` / `name`）与 `descending`（布尔，需配合 `sort_by` 使用，省略为升序）。省略排序/升级参数时沿用页面当前设置（新打开默认获得顺序升序、关闭升级预览）。
- **返回**：`scene`、`screen`（`view: "deck"`）、`view_upgrades`、`sort {by, descending}`、`deck[]`（`id` 为本局稳定的 `deck:N`）、`hover_tips[]`。
- **注意**：按名称排序遵循游戏当前语言（中文界面按拼音，不保证英文按字母序）；按费用排序按原卡基础费用，开启升级预览降费后不保证按预览费用重排。

### 战斗牌堆（`inspect_pile`）

- **参数**：`pile`（必填：`draw` / `discard` / `exhaust`）、`preset`（`default`/`full`/`summary`）、`card_ids`（本场战斗稳定的 `pile:N` 字符串 ID 数组，缺失报告 `cards_not_in_pile`）。无排序/升级参数。
- **三种成功 `status`**：
  - `opened`：成功打开原生页面，`screen.view` 为 `draw_pile` / `discard_pile` / `exhaust_pile`，`cards[]` 为完整列表（`message` 为页底帮助，在 `summary` 中省略）；
  - `empty`：点击了可见的空抽牌/空弃牌入口，游戏弹出角色气泡但未打开页面，`cards: []`，`message` 为气泡文本；
  - `unavailable`：入口不可见或禁用（例如正常空消耗堆入口隐藏），未点击，`reason` 为 `entry_not_visible` / `entry_disabled`（`full` 返回 `cards: null`，`default`/`summary` 省略 `cards`，且不对 `card_ids` 做缺失检查）。
- **顺序保证**：抽牌堆严格按游戏页面的展示排序（稀有度/名称）返回，**绝不暴露真实抽牌顺序**。

### 关闭卡牌页（`close_card_view`）

关闭顶层的卡牌详情、牌组或战斗牌堆，等待来源页稳定（最多 2 秒），再返回与 `get_observation({"preset": "actions_only"})` 相同的上下文并刷新操作许可。

- **代码与验证**：[DeckView.cs](../../src/Sts2Agent/Observation/DeckView.cs)、[DeckInspection.cs](../../src/Sts2Agent/Observation/DeckInspection.cs)、[PileInspection.cs](../../src/Sts2Agent/Observation/PileInspection.cs)、[GameAdapter.Views.cs](../../src/Sts2Agent/Adapter/GameAdapter.Views.cs)、[deck_details.py](../../src/sts2_mcp/output/deck_details.py)、[pile_details.py](../../src/sts2_mcp/output/pile_details.py)。套件：[gui_suite_deck_inspection.json](../../tests/game/data/gui_suite_deck_inspection.json)、[gui_suite_pile_inspection.json](../../tests/game/data/gui_suite_pile_inspection.json)、[gui_suite_card_view_close.json](../../tests/game/data/gui_suite_card_view_close.json)。CLI 支持 `--preset`、`--card-ids`、`--view-upgrades`、`--sort-by`、`--descending`/`--ascending`、`--pile`。
