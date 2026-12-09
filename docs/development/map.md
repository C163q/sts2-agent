# 地图查看与选路

本组工具用于打开当前幕的原生地图、查看路线与可选节点、关闭地图以及移动到下一个房间。

| 工具 | 作用 | 主要参数 |
| --- | --- | --- |
| `inspect_map` | 打开或复用当前幕地图并返回节点、连线与候选（保持地图打开） | `preset`（`default`/`full`/`summary`/`selectable`）、`max_steps`（非负整数，默认 `0`） |
| `close_map` | 点击原生返回按钮关闭顶层地图，返回 `actions_only` 上下文 | `preset`（`default`/`full`） |
| `travel_to_node` | 点击当前可选地图节点，离开当前房间进入下一房间 | `node_id`（字符串，如 `"map:1:2:3"`）、`preset` |

## 场景上下文与基础观察

- 在战斗或普通房间上展开地图时，`scene` 保持原房间（如 `"combat"`、`"rewards"`），`screen` 为 `{"status": "covered", "view": "map"}`；只有在换幕入口这类本身就是原生地图房间的场景中，`scene` 才是 `"map"`。
- 地图展开且就绪时，`get_observation`（`full`/`default`/`summary`）会在 `map` 字段返回整幕的静态摘要（`act`、`current_node`、`can_travel`、`selectable_nodes` 和按类型分组的 `nodes_by_type`），不含连线；需要查看连线和节点详情时调用 `inspect_map`。

## `inspect_map` 参数与返回格式

`preset` 和 `max_steps` 只裁剪 Python 返回结果，地图本身照常打开并刷新操作许可：

- **`default` / `full`**：返回完整地图节点与连线；传入 `max_steps > 0` 时，只保留从当前位置沿有向连线最多走 `N` 步可达的子图（当前节点算第 0 步，本幕尚未进任何节点时最低行起点算第 1 步），结果增加 `max_steps` 字段，且 `nodes[].next` 只保留子图内部连线（边界处的 `next: []` 可能只是裁剪结果；`current_node`、完整 `visited_path` 和原生 `selectable_nodes` 仍保持全图范围）。
- **`summary`**：只返回 `act`、`current_node`、`can_travel`、`selectable_nodes` 与按类型分组的 `nodes_by_type`（同样支持 `max_steps` 裁剪）。
- **`selectable`**：优先于 `max_steps`（即使两者同传，也只看候选），仅返回当前 `selectable_nodes` 及其节点详情，不含 `next` 和 `visited_path`，适合有飞鞋等跨线候选时快速比较。

`full` 结构示例：

```json
{
  "scene": "combat",
  "screen": {"status": "covered", "view": "map"},
  "act": 1,
  "current_node": "map:1:1:2",
  "visited_path": ["map:1:0:3", "map:1:1:2"],
  "can_travel": false,
  "selectable_nodes": [],
  "nodes": [
    {"id": "map:1:0:3", "row": 0, "column": 3, "type": "ancient", "name": "Neow", "next": ["map:1:1:2"]},
    {"id": "map:1:1:2", "row": 1, "column": 2, "type": "monster", "next": ["map:1:2:1", "map:1:2:3"]},
    {"id": "map:1:2:1", "row": 2, "column": 1, "type": "unknown", "next": ["map:1:3:3"]},
    {"id": "map:1:2:3", "row": 2, "column": 3, "type": "rest_site", "next": ["map:1:3:3"]},
    {"id": "map:1:3:3", "row": 3, "column": 3, "type": "boss", "next": []}
  ]
}
```

关键字段说明：
- `act`：从 1 开始的幕号；`row`（自下而上 0 起）不是顶栏的全局楼层 `floor`。
- `nodes[].id`：本局、本幕按坐标生成的定位 ID（如 `map:1:2:3`），不可跨局使用。
- `type`：`ancient` / `boss` / `monster` / `elite` / `shop` / `treasure` / `rest_site` / `unknown` / `unrecognized`。
- `next`：地图上实际绘制的有向连线终点，不等于当前可点。
- `name`：先古之民或 Boss 的英文名称（普通敌人/精英等节点不提前透露遭遇）。
- `revealed_type`：仅当问号节点已被游戏揭晓具体类型时出现（仍保留 `type: "unknown"`）。
- `marked`：仅节点带额外任务标记（如藏宝图目标宝箱）时为 `true`。
- **飞鞋（`WingedBoots`）**：有剩余次数时，`selectable_nodes` 会按游戏原生规则包含非连线的下一排节点；`next` 仍保留原连线，且 `max_steps` 子图不会把无连线的飞鞋候选自动并入（可用 `preset: "selectable"` 查看全部候选）。

## 选路、跨幕与关闭页面

- **`travel_to_node({"node_id": "map:1:2:3"})`**：
  - 只能选择当前已展开地图中位于 `selectable_nodes` 的节点。`inspect_map` 成功后可直接调用，无需额外 `get_observation`。
  - 旅行会真正离开当前房间并**放弃未领取的奖励**。如果目标节点滚在屏幕外，Mod 会先滚动露出再点击（注意：一旦开始滚动就视为已产生交互，滚动后失败须重新观察）。
  - 返回[精简动作回执](mcp.md#动作返回格式)：进入普通房间返回 `action_completed`；进入战斗通常返回 `player_ready`，若首回合效果触发选牌或直接分出胜负，也可能停在 `choice_required`、`combat_won` 或 `combat_lost`。
- **Boss 与跨幕**：在奖励页调 `proceed()` 时，双 Boss 战的第一场后会打开只可选第二 Boss 的地图；每幕最终 Boss 后自动过渡到下一幕地图（等待跨幕动画就绪后返回 `action_completed`，再通过 `get_observation` 或 `inspect_map` 读取新幕候选）；第三幕最终 Boss 后进入[终章建筑师对话](run-ending.md)。
- **图层关系与 `close_map`**：
  - 在牌组/牌堆之上调用 `inspect_map` 会先关掉卡牌页再露出地图；
  - `close_map` 只在地图位于最上层且原生返回按钮启用时生效（不能穿透上层牌组页，也不能强行关闭开幕起点这类原生禁止返回的地图）。
  - 地图可合法覆盖在奖励页或占卜棋盘之上，关闭地图后可继续操作下层页面。

## 代码与验证入口

- **代码**：[MapInspection.cs](../../src/Sts2Agent/Observation/MapInspection.cs)、[MapView.cs](../../src/Sts2Agent/Observation/MapView.cs)、[GameAdapter.Map.cs](../../src/Sts2Agent/Adapter/GameAdapter.Map.cs)、[GameAdapter.Navigation.cs](../../src/Sts2Agent/Adapter/GameAdapter.Navigation.cs)、[map_details.py](../../src/sts2_mcp/output/map_details.py)。
- **游戏内验证**：
  - 图形套件：[gui_suite_v0_111_navigation.json](../../tests/game/data/gui_suite_v0_111_navigation.json)、[gui_suite_map_summary.json](../../tests/game/data/gui_suite_map_summary.json)、[gui_suite_travel_review.json](../../tests/game/data/gui_suite_travel_review.json)、[gui_suite_close_map_review.json](../../tests/game/data/gui_suite_close_map_review.json)。
  - 只读/开关校验：在已就绪且可关闭地图的单人战斗中运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_mcp_map --ipc-dir .tmp/live/ipc --output-dir <新目录>`；完整隔离测试用默认工作目录启动 `python3 scripts/run_roundtrip.py --windowed --check-map`，再运行 `python3 -m tests.game.verifiers.verify_map --ipc-dir .tmp/roundtrip/ipc --output-dir <新目录> --exercise-cases`（`--exercise-cases` 仅接受默认 `.tmp/roundtrip/ipc`）。
