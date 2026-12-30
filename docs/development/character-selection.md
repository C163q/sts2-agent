# 主菜单与单人角色选择

## 主菜单与单人模式

这两级菜单的 `scene` 都是 `main_menu`。观察与动作回执中的 `main_menu.options` 列出可见按钮的 `id`、英文 `text` 和 `enabled`。调用 `main_menu_option` 时，将已启用按钮的 `id` 传给 `option_id`。

| `screen.view` | `option_id` | 行为 |
| --- | --- | --- |
| `main_menu` | `singleplayer` | 打开单人模式菜单。首次游玩的档案直接进入选角页；待揭晓的章节可能使入口暂时禁用 |
| `main_menu` | `continue` | 有单人存档时取代单人模式入口，读取该存档并等待进入游戏画面 |
| `main_menu` | `timeline` | 打开[时间线](run-ending.md#时间线) |
| `main_menu` | `compendium` | 打开[百科大全](#百科大全) |
| `singleplayer` | `standard` | 进入标准模式的选角页 |
| `singleplayer` | `back` | 返回主菜单 |

菜单的 `status` 为 `not_ready` 时，等过渡结束再读取观察。为 `covered` 时，先手动关闭遮挡菜单的界面。选角页也使用这两个状态。

## 百科大全

从主菜单调用 `main_menu_option`，从[暂停菜单](run-ending.md#暂停菜单)调用 `pause_menu_option`，两处都传 `{"option_id":"compendium"}`。先检查对应菜单的 `options`。游戏隐藏入口时列表中没有这一项，入口可见但暂时禁用时为 `enabled: false`。

进入目录后，`screen.view` 为 `compendium`。局内的 `scene` 仍为原房间，`screen.status` 为 `covered`。从进入时的回执或 `get_observation` 读取 `compendium`。

| 字段 | 内容 |
| --- | --- |
| `status` | 目录的显示状态，含义与主菜单相同 |
| `sections` | 画面上的栏目，含 `id`、英文标题 `text`、原生按钮状态 `enabled` 和可见的 `description`。怪物图鉴和历史记录随档案进度显示 |
| `options` | Agent 可操作的按钮。将已启用的 ID 传给 `compendium_option`，其中 `back` 返回上一级 |

### 卡牌总览

从百科目录调用 `compendium_option({"option_id":"card_library"})`。进入回执和 `get_observation({"preset":"summary"})` 的 `card_library` 给出可见卡池 `pools`、当前条件和匹配数量 `count`。`get_observation()` 另列整页牌面 `cards`。

用 `inspect_card_library` 读取卡牌，也可以在一次调用中调整多个条件。省略的条件保持原值。例如，下面的调用在当前卡池查看 1 费攻击牌的升级版和胜场，按名称排序。

```json
{"types":["attack"],"costs":["1"],"sort_by":"name","view_upgrades":true,"view_stats":true}
```

| 参数 | 游戏内行为 |
| --- | --- |
| `pool` | 从 `pools` 选择一个卡池。传 `null` 取消选择，结果为空 |
| `types`、`rarities`、`costs` | 分别替换牌型、稀有度和费用的勾选项。同组取并集，组间取交集，`[]` 清空该组。`rarities_enabled` 为 `false` 时稀有度筛选停用 |
| `search` | 用 `search_language` 对应的游戏语言搜索已发现卡牌的名称和正文，如简体中文用 `"痛击"`。升级预览会影响正文匹配。传空字符串清空搜索框 |
| `sort_by`、`descending` | 按牌型、稀有度、费用或名称排序，指定排序时默认升序。游戏将锁定卡牌排在最后 |
| `multiplayer_cards` | 控制是否包含多人专属卡牌 |
| `view_stats`、`view_upgrades` | 分别控制每张牌的胜场 `victories` 和升级预览，可同时开启 |

结果中的 `cards` 按当前顺序从 0 编号。改动筛选或排序后使用新结果的 `id`。`card_ids` 只裁剪返回的卡牌和共享悬停说明，`count` 仍是整页数量。`preset: "summary"` 返回[卡牌摘要](inspections.md#共用卡牌格式)，保留可见的胜场与占位状态。

未知和锁定卡牌的 `status` 分别为 `unknown` 和 `locked`，费用显示 `"?"`，正文显示 `"???"`。已发现的牌可将 `id` 传给 [`inspect_card_detail`](inspections.md#卡牌详情inspect_card_detail) 的 `card_id`。详情打开时沿用总览的升级开关，在详情中切换只影响当前窗口。`close_card_view` 回到总览，`compendium_option({"option_id":"back"})` 回到目录。

### 浏览物品

遗物收集和药水研究所共用 `inspect_compendium`。打开子页后，进入回执和 `get_observation({"preset":"summary"})` 提供 `categories`，数量含未发现和锁定的条目。`get_observation()` 按分类列出整页可浏览的图标。

条目按当前页面的显示顺序从 0 连续编号，跨分类延续。已发现条目有英文 `name`，有角色专属描边时附 `character`。剪影的 `status` 为 `unknown`，锁形图标为 `locked`，悬停时显示相应的通用提示。游戏语言会影响排列，查询时使用当前页的 `id`。

`inspect_compendium` 返回 `relics` 或 `potions`。每项都带 `id` 和 `category`，`default` 和 `full` 另有正文 `description` 和通过 `ids` 关联的共享 `hover_tips`。同时传入多个筛选条件时取交集，保留原编号和顺序。省略筛选、空数组与部分缺失的处理见[公共筛选规则](mcp.md#公共筛选参数与部分缺失)。

### 遗物收集

从百科目录调用 `compendium_option({"option_id":"relic_collection"})`。分类见 `relic_collection.categories`，包含 `starter`、`common`、`uncommon`、`rare`、`shop`、`ancient`、`event`。初始遗物的 `row` 为 0（初始）或 1（升级后）。

先古遗物的 `ancient` 来自分组标题。进入回执和摘要中的 `relic_collection.ancients` 列出可筛选的标题，`???` 匹配所有名称尚未揭晓的分组。

| 调用 | 用途 |
| --- | --- |
| `inspect_compendium({"categories":["shop"],"preset":"summary"})` | 只列商店遗物的图标信息和占位 |
| `inspect_compendium({"ancients":["Neow"]})` | 查看涅奥分组的遗物效果 |
| `inspect_compendium({"ids":[0,5]})` | 按当前页编号查看两件遗物 |
| `inspect_relic_detail({"relic_id":0})` | 打开[遗物详情窗口](inspections.md#遗物详情窗口inspect_relic_detail)，可翻页阅读风味文本 |

### 药水研究所

从百科目录调用 `compendium_option({"option_id":"potion_lab"})`。原版游戏的 `potion_lab.categories` 示例见下方。

```json
{"common":20,"uncommon":20,"rare":20,"special":4}
```

| 调用 | 返回内容 |
| --- | --- |
| `get_observation()` | `potion_lab` 下按上述分类排列的完整列表，含屏幕外可滚动查看的条目 |
| `inspect_compendium({"categories":["rare"],"preset":"summary"})` | `potions` 中仅列稀有药水的图标信息和占位 |
| `inspect_compendium({"categories":["common","special"]})` | 普通与特殊药水的详情，含 `description` 和通过 `ids` 关联的共享 `hover_tips` |
| `compendium_option({"option_id":"back"})` | 返回百科目录 |

### 怪物图鉴

从百科目录调用 `compendium_option({"option_id":"bestiary"})`。游戏自动选中第一个已发现的条目，沿用上次离开时的面板。先看回执中的 `bestiary.mode` 和 `options`。

回执和 `get_observation({"preset":"summary"})` 保留选中条目 `selected`、当前面板和各分组数量 `categories`。完整观察用 `entries` 列出侧栏，`selected_id` 指向选中条目。分组来自已显示的幕和事件，数量包含未知条目。

| 调用 | 用途 |
| --- | --- |
| `inspect_compendium({"categories":["overgrowth","events"]})` | 按当前页的分组键查找侧栏条目，也可传 `ids` 筛选 |
| `compendium_option({"entry_id":10})` | 选择当前页中 `id` 为 10 的可用条目，必要时自动滚动 |
| `compendium_option({"option_id":"view_stats"})` | 切换到统计面板 |
| `compendium_option({"character_id":"silent"})` | 按统计面板 `stats.filters` 中已启用的角色筛选。`all` 汇总所有角色 |
| `compendium_option({"option_id":"view_actions"})` | 切换到行动面板，按按钮顺序读取 `moves` 中的行动名称 |
| `compendium_option({"option_id":"back"})` | 返回百科目录 |

条目按侧栏顺序从 0 编号。已发现条目提供 `name`、`enabled` 和名称颜色对应的 `rank`（`normal`、`elite`、`boss`）。未知条目仅含 `id`、`category` 和 `status: "unknown"`。行动按钮的动画播放由玩家在游戏内操作。

统计面板的 `stats` 包含当前筛选 `character_id`、遭遇次数 `encounters`、击杀 `kills`、死亡 `deaths`、胜率 `win_rate` 和可见的角色台词 `quote`。若当前角色对新条目没有战绩，在统计面板换怪物会自动切回 `all`。在行动面板换怪物再切回统计时，游戏可能保留已置灰的角色，显示零次遭遇和 `"--%"`。以回执中的 `character_id` 为准。

### 角色数据

从百科目录调用 `compendium_option({"option_id":"statistics"})`。进入回执和 `get_observation` 的 `statistics` 一次列出整页数据，包括需要向下滚动才能看到的角色。

- `overall` 包含总体战绩和收集进度。进阶按全角色合计显示，如 `"10/50"`。历史节点总数尚未揭晓时用 `??` 表示，已遭遇事件显示为 `"N/A"`。
- `characters` 按画面顺序列出有记录的角色，包括游玩时间、胜负、当前和最高连胜。角色进阶是单个等级。页面未显示的进阶和最快获胜时间在 `full` 中为 `null`。

用 [`inspect_ui`](inspections.md#界面悬停帮助inspect_ui) 查看总体游玩时间和进阶的悬停说明，用 `compendium_option({"option_id":"back"})` 返回目录。

### 历史记录

从百科目录调用 `compendium_option({"option_id":"run_history"})`，游戏打开最近一局。目录中有历史记录入口时才可进入。后续操作仍用 `compendium_option`。

| 参数 | 操作 |
| --- | --- |
| `{"option_id":"older"}`、`{"option_id":"newer"}` | 依次对应左、右箭头。当前可用方向见 `run_history.options` |
| `{"player_index":1}` | 在多人记录中切换到第二个头像。使用 `players` 中已启用的 `index`，`selected` 标出当前玩家 |
| `{"option_id":"back"}` | 返回百科目录 |

进入、翻页和切换玩家的回执与 `get_observation({"preset":"summary"})` 都在 `run_history` 中给出对局摘要、牌组张数、遗物数量和各幕楼层号。结局文字的绿色和红色分别对应 `outcome` 的 `run_won` 和 `run_lost`。游戏显示记录读取失败时，返回 `out_of_date: true` 和导航按钮。

`get_observation()` 还列出路线图标、徽章、药水槽、遗物和牌组。相同卡牌按原生列表合并，`count` 为该行张数。点击牌组或遗物可打开[卡牌详情](inspections.md#卡牌详情inspect_card_detail)或[遗物详情](inspections.md#遗物详情窗口inspect_relic_detail)，关闭后回到当前记录。

`inspect_run_result()` 提供选中玩家的楼层详情和物品说明。卡牌与遗物的 `obtained_on` 列出悬停时高亮的楼层。按[公共筛选规则](mcp.md#公共筛选参数与部分缺失)传入 `floors` 可缩小路线范围，例如 `inspect_run_result({"floors":[1,8]})`。楼层号从 1 开始，跨幕连续。每层的 `details` 包括房间、当时的生命和金币、行动记录、奖励与跳过项。`preset: "summary"` 在楼层详情中只保留房间和资源。

## 角色选择

选角页的 `screen.view` 为 `character_select`。在 `get_observation` 的 `character_select` 中读取当前选择和可用控件。

| 字段 | 内容 |
| --- | --- |
| `characters` | 按游戏按钮顺序排列的角色。锁定项 ID 为 `locked:N`，`full` 中名称为 `null`。随机项 ID 为 `random` |
| `selected_id`、`details` | 选中的角色及可见面板，提供解锁条件或角色简介、起始生命、金币与遗物 |
| `ascension` | 当前进阶的等级、标题、说明和箭头可用性 `can_decrease`、`can_increase`。面板隐藏时在 `full` 中为 `null` |
| `options` | 确认开局和返回按钮的 ID 与可用状态 |

| 工具 | 参数与行为 |
| --- | --- |
| `select_character` | 将 `characters` 中 `enabled: true` 的 ID 传给 `character_id`。可以点开启用的锁定项查看解锁条件。选择 `random` 时，游戏在开局时决定角色 |
| `adjust_ascension` | `direction` 为 `increase` 或 `decrease`。可选的 `repeat` 指定点击次数（1～10，默认 1）。达到所选角色已解锁的最高进阶或 0 级时提前停止，回执的 `character_select.ascension.level` 为实际等级 |
| `character_select_option` | `option_id` 为 `embark` 时确认开局，为 `back` 时返回上一级 |

留在选角页时，可以从动作回执读取新的选择和控件状态。首次开局若弹出教程偏好设置，回执的停止原因为 `manual_input_required`。这类弹窗和首次解锁进阶的说明都需要手动处理。

## 验证入口

- 主菜单的观察与动作共用 [MainMenuView.cs](../../src/Sts2Agent/Observation/MainMenuView.cs) 的按钮判定，动作入口见 [GameAdapter.MainMenu.cs](../../src/Sts2Agent/Adapter/GameAdapter.MainMenu.cs)。
- 百科目录的显示与返回见 [CompendiumView.cs](../../src/Sts2Agent/Observation/CompendiumView.cs) 和 [GameAdapter.Compendium.cs](../../src/Sts2Agent/Adapter/GameAdapter.Compendium.cs)。验证时分别使用无胜负记录、必须先揭晓时间线和已有进度的档案，核对隐藏、禁用及两个入口的返回路径。
- 选角的观察与动作共用 [CharacterSelectView.cs](../../src/Sts2Agent/Observation/CharacterSelectView.cs) 的控件判定，动作入口见 [GameAdapter.CharacterSelect.cs](../../src/Sts2Agent/Adapter/GameAdapter.CharacterSelect.cs)。
- 2026-12-30 核对正式版 v0.111.1（`cc1f9462`，Linux，RitsuLib 0.6.28）。游戏目录下 `data_sts2_linuxbsd_x86_64/sts2.dll` 的 `NRelicCollectionCategory.LoadRelics` 决定分组和排序，`NInspectRelicScreen.UpdateRelicDisplay` 决定详情与占位内容。图鉴的条目、面板与筛选分别见同一程序集的 `NBestiary.CreateEntries`、`ToggleMode` 和 `DisplayCharacterData`。角色数据取自 `NGeneralStatsGrid.LoadStats` 和 `NCharacterStats.LoadStats` 填入的标签。
- 同一版本中，`NCardLibrary.UpdateFilter` 和 `ShowCardDetail` 决定筛选与详情范围，`NCardLibraryGrid.GetCardVisibility` 决定占位，`NCardLibraryStats.UpdateStats` 显示胜场。[CardLibraryView.cs](../../src/Sts2Agent/Observation/CardLibraryView.cs) 读取整页，[CardLibraryControls.cs](../../src/Sts2Agent/Actions/CardLibraryControls.cs) 操作控件。输出测试见 [test_inspect_card_library.py](../../tests/python/test_inspect_card_library.py)。
- 用已发现 `Stardust` 的储君档案验证 X 星费。`NCard.UpdateStarCostVisuals` 直接显示 `X`。总览中的卡牌没有持有者，调用 `CardModel.GetStarCostWithModifiers` 解析 X 星费会导致游戏崩溃。
- [RunHistoryView.cs](../../src/Sts2Agent/Observation/RunHistoryView.cs) 读取历史页，楼层悬停使用原生 `NMapPointHistoryHoverTip`。测试见 [test_run_history.py](../../tests/python/test_run_history.py)。用有多局历史的档案运行 [暂停菜单验证](../../tests/game/verifiers/verify_pause_menu.py)，覆盖翻页、玩家切换和详情返回。
- 2026-12-31 核对 Linux 和 Windows 正式版 v0.111.1（`cc1f9462`）及 RitsuLib 0.6.28。游戏程序集 `sts2.dll` 的 `NRunHistory.RefreshAndSelectRun` 在显示读取失败提示后可能重新抛出异常。创意工坊目录 `compat/0.111.0/STS2-RitsuLib.Runtime.dll` 中的 `NRunHistoryRefreshAndSelectRunSuppressRethrowPatch` 会抑制异常，留下空任务。`RunHistoryView.CompleteFailedLoad` 在提示已显示且返回任务为空时补上已完成的任务，避免 `TaskHelper.RunSafely` 等待空任务导致游戏崩溃。
- 遗物分类与分组见 [RelicCollectionInspection.cs](../../src/Sts2Agent/Observation/RelicCollectionInspection.cs)，筛选与详情测试见 [test_inspect_relic_detail.py](../../tests/python/test_inspect_relic_detail.py)。
- 怪物图鉴的条目与当前面板见 [BestiaryView.cs](../../src/Sts2Agent/Observation/BestiaryView.cs)，筛选、占位和面板切换测试见 [test_bestiary.py](../../tests/python/test_bestiary.py)。
- 角色数据见 [StatisticsView.cs](../../src/Sts2Agent/Observation/StatisticsView.cs) 和 [test_statistics.py](../../tests/python/test_statistics.py)。用已有进度的档案运行 [verify_pause_menu.py](../../tests/game/verifiers/verify_pause_menu.py)，核对百科子页和返回路径。
- 药水研究所的图标与悬停读取见 [PotionLabInspection.cs](../../src/Sts2Agent/Observation/PotionLabInspection.cs)，分类、筛选与信息边界测试见 [test_inspect_compendium.py](../../tests/python/test_inspect_compendium.py)。
- MCP 输出与许可测试见 [test_main_menu.py](../../tests/python/test_main_menu.py)、[test_compendium.py](../../tests/python/test_compendium.py) 和 [test_character_select.py](../../tests/python/test_character_select.py)。
- 在[隔离实例](roundtrip.md#启动与验证)中，用新档案验证直接选角和首次教程弹窗。用有进度的档案验证标准模式入口、随机角色、进阶上下限和时间线解锁。分别用仅含单人和仅含多人存档的档案核对继续按钮。
