# 主菜单与单人角色选择

## 主菜单与单人模式

调用 `get_observation` 读取当前菜单。主界面和单人模式菜单的 `scene` 都是 `main_menu`，`screen.view` 分别为 `main_menu` 和 `singleplayer`。停留在这两级菜单时，观察与动作回执都提供 `main_menu.status` 和 `main_menu.options`。按钮可见时返回 `id`、英文 `text` 和 `enabled`。动画或弹窗期间按页面状态等待或处理弹窗，再重新观察。

| `main_menu_option` 的 `option_id` | 原生行为 |
| --- | --- |
| `singleplayer` | 在主菜单选择单人模式。新档案会直达选角页，有对局记录时会打开单人模式菜单 |
| `continue` | 通过主菜单续玩当前档案中的单人存档，回执等待进入游戏画面。多人存档使用原生单独入口 |
| `timeline` | 从主菜单打开时间线，当前页使用 `screen.view: "timeline"` |
| `standard` | 从单人模式菜单进入标准模式的选角页 |
| `back` | 从单人模式菜单回主菜单 |

按钮何时可用由游戏决定。游戏存有一局单人游戏时，会改为显示继续入口。有待揭晓章节时，游戏可以暂时禁用单人入口。以当前观察的按钮状态为准。

从主菜单打开时间线后的 `scene` 为 `main_menu`，`get_observation` 和 `inspect_run_result` 返回 `timeline`。按 [时间线与章节规则](run-ending.md#结算观察run_result) 用 `run_result_option` 点击已启用的教程、章节、确认与返回选项。时间线的返回按钮可能要等本次待揭晓章节处理完成才可用。

## 角色选择

选角页使用 `scene: "main_menu"` 和 `screen.view: "character_select"`。基础观察的 `full`、`default` 和 `summary` 提供 `character_select`：

| 字段 | 内容 |
| --- | --- |
| `characters` | 原生页面显示的角色列表，按按钮顺序排列。每项包含 `id`、`name`、`locked`、`enabled`。锁定角色使用页面内的 `locked:N` 编号，名称未显示时为 `null`。游戏显示随机角色时，其 ID 为 `random` |
| `selected_id`、`details` | 当前选中的 ID 和面板内容。锁定角色可查看可见的解锁条件。已解锁角色按可见面板提供简介、起始生命、金币与遗物 |
| `ascension` | 当前显示的进阶等级、标题、说明，以及两个箭头的 `can_decrease`、`can_increase`。面板隐藏时为 `null` |
| `options` | 当前显示的 `embark`（确认开局）和 `back`（返回）及其可用状态 |

`select_character({"character_id": "ironclad"})` 选择列表中启用的角色。锁定与能否点击是两个状态，游戏允许点开锁定角色查看其解锁条件时，该角色可被选中。随机角色由游戏在确认开局后决定。

`adjust_ascension({"direction": "increase"})` 点击一次右箭头升一级。使用 `"decrease"` 点击一次左箭头降一级。切换角色后按游戏为该角色显示的进阶等级与箭头继续操作。

`character_select_option({"option_id": "embark"})` 按当前选择确认开局，等待进入可操作的游戏场景。使用 `"back"` 返回上一级菜单。首次开局若打开原生教程偏好弹窗，回执的 `transition.stop_reason` 为 `manual_input_required`。手动处理弹窗后重新读取观察。

留在选角页的动作回执包含 `status`、`selected_id`、`ascension` 和 `options`。页面过渡或解锁动画期间为 `not_ready`，弹窗遮挡时为 `covered`。首次解锁进阶时也可能弹出说明。手动关闭弹窗或等待动画结束后再读取观察。

## 实现与核对

[MainMenuView.cs](../../src/Sts2Agent/Observation/MainMenuView.cs) 与 [GameAdapter.MainMenu.cs](../../src/Sts2Agent/Adapter/GameAdapter.MainMenu.cs) 共用原生主菜单和单人子菜单的按钮判定。[CharacterSelectView.cs](../../src/Sts2Agent/Observation/CharacterSelectView.cs) 从原生选角页读取可见控件，与 [GameAdapter.CharacterSelect.cs](../../src/Sts2Agent/Adapter/GameAdapter.CharacterSelect.cs) 共用可用性判断。[Python 契约](../../src/sts2_mcp/output/character_select.py) 校验角色、进阶、按钮和页面上下文。

按 [构建与隔离实例指南](roundtrip.md#启动与验证) 准备验证环境。用新档案检查直达选角和首次教程弹窗，用有进度的隔离档案检查标准模式、时间线解锁、随机角色及进阶上下限。分别保留单人和多人存档，核对主菜单继续按钮的显示与续局目标。
