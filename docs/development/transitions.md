# 动作结算、画面稳定与期间事件

所有游戏动作（出牌、用药/丢药、结束回合、选牌、买东西、搜刮、房间与事件选项、选路、前进、结算操作）在执行完成后，都会在回执中返回统一的 `transition` 对象，用来说明**动作停在了哪里**以及**执行期间屏幕上发生了哪些可见变化**。

## `transition` 结构与停止原因

```json
{
  "transition": {
    "stop_reason": "choice_required",
    "complete": true,
    "events": [
      {
        "sequence": 1,
        "type": "damage",
        "source": {"kind": "card", "name": "Wither"},
        "target": {"id": 0, "kind": "player", "name": "The Ironclad"},
        "hp_loss": 3,
        "blocked": 0
      }
    ]
  }
}
```

- **`complete`**：`true` 表示已顺利到达下方某个正常停止边界，且事件缓冲没有截断。当出现 `timeout`、`interrupted`，或单次动作事件记录位置达到 **512** 上限被截断时，`complete` 为 `false`（该上限同时计入尚未公开而被丢弃的占位记录，因此返回的 `events` 少于 512 条时也可能已截断，不能只看数组长度判断）。
- **`stop_reason`** 取值如下：

| `stop_reason` | 含义 |
| --- | --- |
| `player_ready` | 战斗中已恢复玩家可行动，队列清空且画面与有限动画稳定（`end_turn` 还要求下一玩家回合已开始） |
| `choice_required` | 流程暂停在待操作的[选牌界面](card-selection.md)或[放弃确认框](run-ending.md#暂停菜单)。按当前选项继续，`unsupported` 的选牌界面需人工处理 |
| `action_completed` | 动作已到达下一个可交互界面（如事件下一页、奖励、暂停菜单或主菜单） |
| `selection_resolved` | 非战斗选牌已完成，但未落入上述某个已知房间边界；需重新观察当前状态 |
| `combat_won` / `combat_lost` | 原生事件已确认本场战斗胜利或失败（战斗胜利会等战后奖励页或离房流程就绪） |
| `run_won` / `run_lost` | 战斗外确认整局胜利或失败（结算页就绪时以游戏原生胜负横幅为准；失败也可能在结算页显现前由原生失败通知触发 `run_lost`） |
| `manual_input_required` | 遇到未支持的原生弹窗或专属界面，停止自动操作，等待人工介入 |
| `action_canceled` | 原生动作被取消并恢复可行动，仍保留期间事件，需重新观察 |
| `timeout` | 提交后 **25 秒**内未到达上述任一边界；游戏可能仍在结算，禁止自动重发 |
| `interrupted` | 原对局、房间或战斗上下文已失效（如外部切换/退出），无法继续追踪 |

## 动作完成与画面稳定

游戏内部的逻辑结算常常比屏幕动画更快（例如一张牌逻辑上已进弃牌堆，但飞牌动画还没落完，牌堆计数还没跳）。为了防止刚返回就拿到过时的界面数字或很快失效的令牌，动作返回前会等待有限的界面更新收尾：

- **常规完成与战斗胜利**：等待卡牌预览与飞牌动画、生物死亡退场与血条/意图/格挡/能力图标的有限过渡、手牌描边淡出、顶栏金币计数、药水与遗物入栏动画（包括佩尔之翼、Happy Flower 等激活后的计数恢复）结束，并且连续 **250 毫秒**观察快照不变。
- **选择边界（`choice_required`）**：优先在需要玩家输入时立即返回，不会卡死在被选择暂停的父流程或无关动画上；但会等待选择界面本身就绪（例如“发现”三选一的 350ms 初始禁点期、或锻造取消预览后的描边淡出），避免返回无法点击的界面。
- **房间入场过渡**：先古之民的称号横幅入场、火堆说明文字淡出、事件正文渐显与结算打字/分数条动画也会纳入就绪判断。
- **装饰性动画不阻塞**：环境循环动画、伤害飘字等纯视觉装饰不会拖住返回。
- **超时兜底**：等待依赖游戏继续渲染帧；动作内等待超过 **25 秒**仍未稳定会返回成功回执中的 `transition.stop_reason: "timeout"`（`complete: false`），部分阶段等待或底层通信超时则返回顶层 `error.code: "timeout"`（底层文件桥另设 30 秒排队期限与 35 秒响应期限，MCP 客户端默认等待 40 秒）。无论哪种超时，动作都可能仍在执行，均须先观察当前状态，禁止自动重发。

注意：`get_observation` 和 `capture_screenshot` 读取的是调用瞬间的画面，不会主动等待动画稳定；且基础观察不回放 `transition.events`。

## 期间事件（`transition.events`）

所有事件共享本次动作内从 `1` 递增的 `sequence` 序号（上限 512 条）。在 `default` 预设下，**事件内的所有 `null` 字段都会保留**，仅省略 `card_played.autoplay: false`。

| 事件 `type` | 主要字段与含义 |
| --- | --- |
| `combat_started` | 仅含 `sequence`/`type`；表示同次动作中从一场战斗切入了另一场新战斗，后续的生物和卡牌 ID 属于新战斗 |
| `card_played` | 已进入出牌流程：`card {id, name}`、`autoplay`（布尔）、可选 `target`；自动出牌时附核实到的 `source`（或 `null`） |
| `card_selected` / `card_deselected` | 选牌界面实际接受的选中或取消：`card {id, name}`（含原生替换旧牌时的先取消后选中；确认提交或关闭页面不生成取消） |
| `card_drawn` / `card_discarded` / `card_exhausted` | 本地玩家卡牌的抽牌、弃置、消耗：`card {id, name}` |
| `card_added` | 公开展示的新生成牌或永久入组牌：`card {id, name}`、`pile`（`deck`/`hand`/`draw`/`discard`/`exhaust`/`play` 或去向不明时的 `null`） |
| `card_moved` | 已有牌跨战斗牌堆的可见移动：`card {id, name}`、`from_pile`、`to_pile`（不与抽牌/弃置/消耗/出牌重复，也不暴露堆内位置） |
| `card_removed` / `card_upgraded` / `card_downgraded` / `card_enchantment_changed` | 永久牌组中的删牌、升级、降级或附魔变动：`card {id, name}`、`pile: "deck"` |
| `card_stats_changed` / `card_energy_cost_changed` | 永久牌组中基础数值或基础费用直接修改：`card {id, name}`、`pile: "deck"`（同次动作中同一张牌的同类修改合并为一次） |
| `relic_obtained` / `relic_removed` / `relic_melted` | 遗物获得、失去或蜡质遗物熔化：`relic {name}`（熔化不会触发移除事件） |
| `relic_counter_changed` | 已显示遗物的计数标签变化：`relic {name}`、`before`、`after`（无计数标签的一侧为 `null`） |
| `orb_channeled` / `orb_evoked` / `orb_removed` | 充能球入栏、激发、离栏：`target`、`orb {name}`、`slot_index`（从右到左 0 起，随队列变化） |
| `orb_slots_changed` | 充能球槽位总数变化：`target`、`before`、`after`（0–10） |
| `potion_obtained` / `potion_used` / `potion_discarded` | 药水入栏、使用移除或丢弃：`potion {slot_index, name}` |
| `damage` | 直接伤害：`target`、`hp_loss`（生命隐藏时为 `null`）、`blocked`，可选 `actor`、`source` |
| `hp_changed` | 非直接伤害引起的公开血量变化（治疗、直接处决、战斗外损血等）：`target`、`before`、`after` |
| `block_changed` | 格挡变化：`target`、`before`、`after`（普通伤害消耗的格挡记在 `damage.blocked` 中） |
| `energy_changed` / `stars_changed` / `max_energy_changed` | 战斗中玩家能量、星星或能量上限变化：`target`、`before`、`after`（星星计数器首次显现时 `before` 可为 `null`） |
| `max_hp_changed` / `gold_changed` | 最大生命（玩家或可见友方召唤物）或金币变化：`target`、`before`、`after` |
| `power_changed` | 状态变化：`target`、`name`、`change`（`applied` / `modified` / `removed`）、`before`、`after`（无计数图标或不存在的一侧为 `null`） |
| `died` / `revived` | 可见生物死亡或复活。返回 `target`，死亡可附 `source`。同一生物复活前只记录一次死亡 |
| `creature_added` | 新加入战斗且已经显示的敌人或友方召唤物。返回 `target {id, kind, name}`，ID 与战斗观察一致 |

### 记录边界与常见细节

- **可见性**：原生通知早于动画时，记录器先占位，等身份或数字显示后再发布。页面被覆盖或动作结束时，仍待显示的条目随之丢弃。
- **不暴露隐藏顺序与内部因果**：原生洗牌期间不会逐张发 `card_moved`；抽牌堆顺序始终不公开；`damage.source` 和 `died.source` 只反映直接伤害或明确处决来源，不构建整条因果树（例如首领死后随从被清理、召唤物攻击后自毁，不归因于外层出牌）。
- **合并与去重**：金币、能量、星星的滚动动画不会拆成逐帧事件，只记录公开的起止端点；房间切换期间的入房效果（如 Maw Bank、Planisphere）会等新房间显示出结果后再发布；永久变牌以 `card_removed` + `card_added` 表达。
- **特殊战斗机制说明**：
  - **死亡召唤**：Phrog Parasite 的 Wriggler 和 Stock 补充的 Axebot 会等死亡动画后显示。每只新单位单独记录 `creature_added`。新 Axebot 使用新的战斗 ID，加入事件排在其初始 Stock 状态变化之前。
  - **奥斯提与君王之剑**：奥斯提攻击的 `actor` 为奥斯提；奥斯提替主人挡伤时，会按原生结果分别记录主人格挡、奥斯提掉血与溢出到主人的伤害。君王之剑攻击的 `actor` 为玩家、`source` 为君王之剑卡牌。
  - **遗物计数连续刷新**：如 Pen Nib 在第 10 张攻击结算时标签会依次刷新，因此可能记录 `9→0→10→0` 这类连续可见变化。
  - **未单设事件的机制**：目前没有专门的偷牌事件（如偷窃草蜢的被偷牌可通过 `inspect_combatants` 的 Swipe 悬停提示查看）或充能球被动数值变化事件。
  - **战斗外 ID**：战斗外玩家尚无 `CombatId` 时，事件里的玩家 `target.id` 统一为 `0`（`kind: "player"`）。
  - **永久牌与战斗副本**：`pile: "deck"` 中的 `card.id` 对应永久牌组实例，不能直接拿去出牌。

## 代码与验证入口

- **实现**：事件缓冲与各类记录器位于 [src/Sts2Agent/Events/](../../src/Sts2Agent/Events/)，画面稳定判断位于 [ActionSettling.cs](../../src/Sts2Agent/Actions/ActionSettling.cs) 与 [GameAdapter.Settling.cs](../../src/Sts2Agent/Adapter/GameAdapter.Settling.cs)，Python 校验见 [transition_details.py](../../src/sts2_mcp/output/transition_details.py)。
- **隔离验证**：
  - 图形套件：[gui_suite_turn_transitions.json](../../tests/game/data/gui_suite_turn_transitions.json)（胜负停止边界、牌堆移动与战斗召唤）、[gui_suite_v0_111_navigation.json](../../tests/game/data/gui_suite_v0_111_navigation.json)（灾厄致胜后奖励续接）。
  - 单场景脚本：启动 `python3 scripts/run_roundtrip.py --turn-scenario <场景>` 后，运行 `python3 -m tests.game.verifiers.verify_end_turn --ipc-dir .tmp/roundtrip/ipc --scenario <场景> --report <新报告路径>`。可用场景包括 `normal`、`tyranny`、`wither`、`wither_death`、`enemy_death`、`well_laid_plans`、`boulder`、`doom`、`stampede`、`revive`、`blocked`、`hellraiser`、`exhaust_block`、`hidden_hp`。
