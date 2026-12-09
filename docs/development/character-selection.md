# 单人角色选择

在游戏中打开单人标准模式的选角页后，调用 `get_observation`。新档案可从主菜单的单人入口直接进入。有对局记录时，从单人模式菜单选择标准模式。

## 读取和操作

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

[CharacterSelectView.cs](../../src/Sts2Agent/Observation/CharacterSelectView.cs) 从原生选角页读取可见控件，与 [GameAdapter.CharacterSelect.cs](../../src/Sts2Agent/Adapter/GameAdapter.CharacterSelect.cs) 共用可用性判断。[Python 契约](../../src/sts2_mcp/output/character_select.py) 校验角色、进阶、按钮和页面上下文。

在兼容基线游戏的隔离实例中，可使用新档案检查锁定角色、首次教程弹窗和返回主菜单，使用已解锁的隔离档案检查随机角色、进阶上下限和确认开局。用 [构建与隔离实例指南](roundtrip.md#启动与验证) 准备运行环境。
