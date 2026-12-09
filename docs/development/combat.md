# 战斗与药水操作

本文覆盖战斗中的目标查询、单张/连续出牌、结束回合，以及战斗内外的药水使用与丢弃。

所有动作均沿用[MCP 公共调用规则](mcp.md#调用和错误语义)（`preset` 默认 `default`、返回精简动作回执、提交前明确拒绝可保留原许可），结算边界与期间事件见[动作结算与事件](transitions.md)。

## 目标查询（`inspect_targets`）

只读查询一张手牌或一瓶药水当前是否可用、是否需要指定目标以及可选范围，成功时刷新操作许可。

- **参数**：`card_id`（非负整数，手牌稳定 ID）或 `potion_slot`（非负整数，从左到右 0 起的原始药水槽位），**两者二选一**；可选 `preset: "default" | "full"`。
- 手牌查询仅在正常出牌画面可用；药水查询在允许丢弃的选牌界面也可用（此时 `usable: false`，`discardable` 单独反映能否丢弃）。已知合法目标时，可以直接出牌或用药，无需先查。

手牌查询返回示例（`full` 格式）：

```json
{
  "scene": "combat",
  "screen": {"status": "visible"},
  "card": {"id": 7, "name": "Strike"},
  "playable": true,
  "target_type": "any_enemy",
  "requires_target": true,
  "targets": [{"id": 3, "kind": "enemy", "name": "Leaf Slime (S)"}],
  "reason": null
}
```

药水查询返回 `potion: {slot_index, name}`、`usable`、`discardable`、`target_type`、`requires_target`、`targets` 和 `reason`。

关键规则：
- **`requires_target` 决定是否必须传 `target_id`**：为 `true` 时，即使只有一个目标也必须传；为 `false` 时**必须省略** `target_id`（传 `null` 会报错）。
- **`targets` 的含义**：需要选单体目标时列出合法目标；群体、自身或随机类型仅列出当前可见的指示范围，不预测随机命中结果，也不裁剪原生效果。战斗生物使用整数 `CombatId`，战斗外自身为 `"self"`，商人为 `"merchant"`。
- **取值范围**：卡牌 `target_type` 为 `none` / `self` / `any_enemy` / `all_enemies` / `random_enemy` / `any_player` / `any_ally` / `all_allies` / `osty`；药水为 `self` / `any_player` / `any_enemy` / `all_enemies` / `targeted_no_creature`。

## 单张出牌（`play_card`）

按游戏原生手动出牌流程打出一张当前可见的手牌。

- **参数**：`card_id`（必填，整数 `0..2147483647`）、`target_id`（仅 `requires_target: true` 时提供，整数 `0..4294967295`）。
- 费用、关键词和出牌条件全部交给游戏原生 `TryManualPlay` 判定；若卡牌引发选牌（如“武装”“发现”），动作会在选择界面停下并返回 `stop_reason: "choice_required"`，后续用[选牌工具](card-selection.md)继续。

## 连续出牌（`play_cards`）

一次请求中按顺序依次尝试将多张当前手牌送入原生手动出牌队列，效果仍按顺序结算。

```json
{
  "cards": [
    {"card_id": 7, "target_id": 3},
    {"card_id": 8}
  ],
  "preset": "default"
}
```

### 提交规则与常见坑点

- **整体前置校验**：`cards` 为非空数组（可只含 1 张），所有 `card_id` 必须是调用开始时已识别的手牌且不能重复；参数格式、初始引用或目标参数缺失/多余会在提交前整批拒绝。
- **按提交当时的费用检查**：游戏在每张牌入队时立刻检查当前能量与费用，不会预演前一张牌的回能或减费效果。例如 3 费时把 `Bullet Time` 和多张 1 费牌塞进同一批，`Bullet Time` 先扣光能量，后面的牌会在减费生效前被拒为 `not_submitted`。**依赖回能、减费或抽牌的连招，应先单独打出前置牌，等回执回来再出后续。**
- **逐项继续与零提交成功**：通过前置校验进入逐张提交后，如果某一张当前条件不符，会将其记为 `not_submitted` 并**继续尝试后面的牌**；即使整批最终一张都没入队，合法请求仍返回成功回执（因此调用方必须检查 `card_plays.results`）。
- **遇到边界立即停止新增提交**：出现选牌、胜负、回合变化或页面覆盖时，剩余未入队的牌记为 `not_submitted`；已入队的牌遵循游戏原生行为（手牌选择通常会取消队列中后续的出牌，即使候选极少时被原生自动完成并直接返回 `player_ready` 也是如此；发现/弃牌堆选择通常暂停并在选完后继续）。不会自动回滚、补发或换目标。

### 逐张结果（`card_plays`）

`play_cards` 的回执额外包含 `card_plays: {batch_id, results}`，`results` 按原请求顺序列出每项的 `index`、`card_id`、`target_id`、`status` 和 `reason`：

| `status` | 含义 |
| --- | --- |
| `not_submitted` | 未能入队（条件不符或遇到边界停止提交），附公开原因 |
| `queued` | 已进入原生队列，尚未开始执行 |
| `resolving` | 正在执行（例如停在选牌中） |
| `played` | 已真实进入手动出牌流程并结束 |
| `not_played` | 入队后被取消或执行检查拒绝，未实际打出 |
| `unknown` | 异常或上下文被替换，结果无法确认 |

如果批次因选牌暂停而未结束，后续带 `transition` 的动作回执（如完成选牌后）会用同一个 `batch_id` 附上更新后的完整 `card_plays`，直到整批进入终结状态。

**许可规则**：`results` 中只要有任意一项为 `unknown`，会话不延续许可，必须先重新观察（若已弹出选牌界面可直接 `inspect_selection`）；正常的 `queued` / `resolving` 可直接继续选牌。

## 结束回合（`end_turn`）

提交原生 `EndPlayerTurnAction`，等待敌方行动与回合切换完成，直到下一玩家回合可行动、触发选牌或战斗结束。

- **参数**：仅可选 `preset: "default" | "full"`。
- 回合结束、敌方行动或下回合开始时都可能触发选牌（如“暴政”“计划妥当”），此时会停在 `choice_required`，需用选牌工具处理，不能靠重复调用 `end_turn` 跳过。
- 详细停止原因与期间事件见[动作结算与事件](transitions.md)。

## 使用与丢弃药水（`use_potion` / `discard_potion`）

查看药水正文与槽位信息见[药水详情](inspections.md#药水详情inspect_potions)。

- **`use_potion`**：参数 `potion_slot`（必填，整数 `0..2147483647`），需要选目标时传 `target_id`（战斗生物整数 ID 或 `"merchant"`），不需要时必须省略。
- **`discard_potion`**：参数 `potion_slot`（必填），不接受 `target_id`。像“瓶中精灵”这类不可手动使用的药水，只要游戏允许移除，仍可丢弃。

### 适用场景与特殊药水

- 支持单人可行动战斗，以及顶栏可见且游戏允许操作的战斗外界面（事件、先古、休息处、宝箱、商店、地图、奖励、占卜）。选牌期间**禁止使用**药水；仅在受支持、就绪、未被覆盖、未切去查看战场、未进入确认预览且非结果页 `view_cards` 的选牌界面中，才可请求**丢弃**药水（战斗中还须处于玩家出牌阶段）。
- 单人模式下正面 `any_player` 药水（如“果汁”“血瓶”）直接作用于自己，不需要 `target_id`。
- **恶臭药水（`Foul Potion`）**：战斗中无需目标；在商店里必须先 `close_shop()` 关掉商品页露出商人，再传 `target_id: "merchant"` 投掷（对普通商人得金币，对假商人会直接触发战斗）。

### 丢弃药水的回执与排队（`potion_discard`）

`discard_potion` 的回执额外包含 `potion_discard: {slot_index, name, status}`：

| `status` | 含义 |
| --- | --- |
| `discarded` | 本次已实际丢弃，`transition.events` 中同步包含 `potion_discarded` |
| `queued` | 在占用队列的选牌界面中已提交原生丢弃，但需等选牌结束后才真正执行；此时仍停在 `choice_required`，可继续选牌，且该槽位不会重复提交。实际丢弃事件会出现在后续完成选牌的动作回执中 |
| `not_discarded` | 原生取消且药水仍在原槽位；不延续许可，需重新观察 |
| `unknown` | 无法确认是否由本次请求移除（例如被其他效果抢先移除时，`transition.events` 中仍有实际移除事件，但本次回执仍记为 `unknown`）；不延续许可，需重新观察，禁止自动重发 |

（注意：在休息处锻造等不占用动作队列的选牌界面中丢弃药水，可能会立刻执行并返回 `discarded`。）

## 代码与验证入口

- **代码**：
  - 出牌与目标：[GameAdapter.CardPlay.cs](../../src/Sts2Agent/Adapter/GameAdapter.CardPlay.cs)、[GameAdapter.CardPlayRules.cs](../../src/Sts2Agent/Adapter/GameAdapter.CardPlayRules.cs)、[TargetInspection.cs](../../src/Sts2Agent/Observation/TargetInspection.cs)、[card_play_details.py](../../src/sts2_mcp/output/card_play_details.py)、[card_batch_details.py](../../src/sts2_mcp/output/card_batch_details.py)
  - 结束回合：[GameAdapter.EndTurn.cs](../../src/Sts2Agent/Adapter/GameAdapter.EndTurn.cs)
  - 药水动作：[GameAdapter.Potions.cs](../../src/Sts2Agent/Adapter/GameAdapter.Potions.cs)、[GameAdapter.PotionRules.cs](../../src/Sts2Agent/Adapter/GameAdapter.PotionRules.cs)、[potion_action_details.py](../../src/sts2_mcp/output/potion_action_details.py)
- **命令行客户端**：`roundtrip_client.py` 支持 `inspect_targets --card-id/--potion-slot`、`play_card`、`play_cards --cards '[...]'`、`end_turn`、`use_potion`、`discard_potion`（动作均需 `--expected-state <令牌>`）。
- **游戏内验证**：
  - 图形套件：[gui_suite_v0_111_combat.json](../../tests/game/data/gui_suite_v0_111_combat.json)、[gui_suite_play_cards.json](../../tests/game/data/gui_suite_play_cards.json)、[gui_suite_potion_recovery.json](../../tests/game/data/gui_suite_potion_recovery.json)、[gui_suite_potion_discard_queue.json](../../tests/game/data/gui_suite_potion_discard_queue.json)
  - 隔离单测（从仓库根目录用 `-m` 运行，每次换新的 `--report` 路径）：
    - 出牌：`run_roundtrip.py --play-scenario basic` 配 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_card_play --scenario basic --report .tmp/roundtrip/play-basic.json`
    - 动作稳定：`run_roundtrip.py --windowed --play-scenario basic` 配 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_action_settling --report .tmp/settling-check/run.json`
    - 药水：`run_roundtrip.py --potion-scenario basic` 配 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_potion_actions --scenario basic --report .tmp/roundtrip/potion-basic.json`
