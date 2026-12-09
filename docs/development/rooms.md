# 常规房间：奖励、休息处、宝箱与商店

本文覆盖单人游玩中四类常规房间的查看与操作接口。所有房间共用[MCP 公共调用规则](mcp.md)（`preset` 默认 `default`、动作返回精简回执、提交前明确拒绝可保留许可）、[页面展示状态](observation.md#页面主体的展示状态)和[前进工具 `proceed`](mcp.md#前进与跳过)。

---

## 战后奖励

对应 `scene: "rewards"`，包括领完所有条目后只剩前进按钮的页面。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_rewards` | 读取完整可滚动奖励行与每行悬停帮助 | `preset`（`default`/`full`/`summary`）、`reward_ids`（整数 ID 数组，缺失项记入 `errors` 中的 `reward_ids_not_found`） |
| `claim_reward` | 逐项点击领取一条奖励 | `reward_id`（必填，整数）、`preset` |
| `proceed` | 点击当前暴露且启用的 Skip / Proceed 按钮 | `preset` |

### 奖励字段与领取结果

- 基础观察的 `rewards` 只提供静态字段（不含悬停帮助；`default`/`summary` 下与 `inspect_rewards(preset="summary")` 一致，`full` 保留空值），包含 `status`、`title`、`items[]` 和 `proceed {text, enabled, skips_remaining}`；每条 `item` 包含稳定整数 `id`、`type`（`gold` / `potion` / `relic` / `card` / `special_card` / `card_removal` / `unsupported`）、`text`、`enabled` 以及互斥奖励共用的 `linked_group`。
- `claim_reward` 回执额外包含 `reward_result: {reward_id, status, reason?}`：
  - `claimed`：已成功领取；
  - `not_claimed`：未领取且奖励行保留（最常见为药水栏已满 `reason: "potion_belt_full"`，此时可先 `discard_potion` 或合法 `use_potion` 腾出槽位后再领）；
  - `not_obtained`：奖励行已被游戏消耗，但玩家未获得该物品（例如持有**添水 Sozu** 时点击药水奖励）；
  - `pending`：触发了选牌或嵌套奖励页，停在输入边界，交由[选牌工具](card-selection.md)或新一轮奖励工具处理。
- 领取卡牌奖励后，若在选牌中点击 Skip，通常会退回奖励列表并保留该奖励行；跳过或重掷/献祭卡牌奖励的替代按钮见[卡牌奖励替代按钮](card-selection.md#特殊选牌界面说明)。
- 特殊事件战斗（如 Battleworn Dummy）后的 `proceed()` 会按原生流程返回父事件并等待其后续效果，而不是强行打开地图。

**代码与验证**：[RewardInspection.cs](../../src/Sts2Agent/Observation/RewardInspection.cs)、[GameAdapter.Rewards.cs](../../src/Sts2Agent/Adapter/GameAdapter.Rewards.cs)、[reward_details.py](../../src/sts2_mcp/output/reward_details.py)；套件 [gui_suite_reward_inspection_review.json](../../tests/game/data/gui_suite_reward_inspection_review.json) 与 [gui_suite_claim_reward_review.json](../../tests/game/data/gui_suite_claim_reward_review.json)。

---

## 休息处

对应 `scene: "rest_site"`。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_rest_site` | 读取火堆选项及悬停说明（恢复量、锻炼次数、禁用原因等） | `preset`（`default`/`full`/`summary`）、`option_ids`（原生字符串 ID 数组，如 `["HEAL", "SMITH"]`，缺失项记入 `errors` 中的 `option_ids_not_found`） |
| `choose_rest_option` | 点击一个当前启用的休息处选项 | `option_id`（必填，字符串）、`preset` |
| `proceed` | 熄火或选择完成后点击前进按钮（通常打开地图） | `preset` |

### 选项与流程

- 基础观察的 `rest_site` 提供 `status`、`prompt`、`options[] {id, text, enabled}` 和 `proceed`，不含顶层与选项 `description`（由 `inspect_rest_site` 提供；普通灰置选项通常仍可悬停读到原因）。
- 常见原生 `option_id`：`HEAL`（休息回血）、`SMITH`（打开 `deck_upgrade` 选牌锻造）、`DIG`（挖掘遗物）、`LIFT`（锻炼壶铃）、`KINDLE`（南瓜蜡烛填火）、`COOK`（打开 `deck` 选两张牌移除并加最大生命）、`CLONE`、`HATCH`。多人专用的 `MEND` 尚未适配。
- 锻造与烹饪复用[选牌工具](card-selection.md)：在预览页可用 `confirm` 提交或 `cancel_preview` 退回候选页；要放弃整个选择回到火堆（不消耗本次机会），需先 `cancel_preview` 再在候选页点击启用的 `cancel`。
- 持有 **Miniature Tent** 时，完成一次选择后游戏会移除已选项并重建剩余按钮，可继续观察或 `inspect_rest_site` 再选其他项。

**代码与验证**：[RestSiteInspection.cs](../../src/Sts2Agent/Observation/RestSiteInspection.cs)、[GameAdapter.RestSite.cs](../../src/Sts2Agent/Adapter/GameAdapter.RestSite.cs)、[rest_site_details.py](../../src/sts2_mcp/output/rest_site_details.py)；独立场景启动 `python3 scripts/run_roundtrip.py --windowed --rest-scenario smith` 后运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_rest_site --scenario smith --report .tmp/rest-check/smith.json`，套件见 [gui_suite_rest_site_inspection_review.json](../../tests/game/data/gui_suite_rest_site_inspection_review.json)。

---

## 宝箱房

对应 `scene: "treasure"`（仅支持单人宝箱，多人共享遗物投票未适配）。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `inspect_treasure` | 读取宝箱状态及已显现遗物的悬停说明 | `preset`（`default`/`full`/`summary`） |
| `loot_treasure` | 开箱并领取遗物；或先只开箱、再单独领取 | `open_only`（可选布尔，默认 `false`）、`preset` |
| `proceed` | 开箱后点击 Skip（跳过遗物）或领取后点击 Proceed | `preset` |

### 关键行为

- 基础观察返回 `treasure: {status, chest, relic, proceed}`，其中 `chest` 为 `closed` / `opening` / `open`。未开箱时不偷看掉落，且在 `status` 为 `visible`/`not_ready` 时，即使 `default`/`summary` 也会保留 `relic: null`，明确表示当前没有显现可领取遗物。
- **一步搜刮 vs 先看再拿**：
  - 直接调 `loot_treasure()` 会开箱、等金币/额外奖励流程，并顺手领走唯一遗物（若中途弹出额外奖励或选牌会先停下，处理完后如有剩余遗物需再次调用 `loot_treasure()`）；
  - 想先看清遗物说明再决定要不要拿：先 `loot_treasure({"open_only": true})` → `inspect_treasure()` → `loot_treasure()` 领取或 `proceed()` 跳过。
- **空箱与藏宝图**：
  - **白银熔炉**会使本宝箱房不生成普通金币和遗物，仍需开箱，开箱后 `relic` 保持 `null`，直接 `proceed()` 离开即可；
  - **藏宝图（Spoils Map）**随原生开箱流程在带任务标记的宝箱节点自动结算金币并移除卡牌（白银熔炉跳过普通宝藏时按原生逻辑也不会触发藏宝图，此组合目前仅核对过源码）。

**代码与验证**：[TreasureInspection.cs](../../src/Sts2Agent/Observation/TreasureInspection.cs)、[GameAdapter.Treasure.cs](../../src/Sts2Agent/Adapter/GameAdapter.Treasure.cs)、[treasure_details.py](../../src/sts2_mcp/output/treasure_details.py)；套件 [gui_suite_treasure_inspection_review.json](../../tests/game/data/gui_suite_treasure_inspection_review.json) 与 [gui_suite_loot_treasure_review.json](../../tests/game/data/gui_suite_loot_treasure_review.json)。

---

## 商店

对应 `scene: "shop"`，同时支持普通商人与假商人（观察不暴露假商人的隐藏身份）。

| 工具 | 作用 | 参数 |
| --- | --- | --- |
| `open_shop` | 点击商人打开商品页 | `preset` |
| `inspect_shop` | 读取商品页全部已展示货物、效果说明及精简顶栏 | `preset`（`default`/`full`/`summary`）、`item_ids`（整数数组，缺失项记入 `errors` 中的 `item_ids_not_found`）、`kinds`（`card`/`relic`/`potion`/`card_removal` 数组，与 `item_ids` 取交集） |
| `buy_item` | 购买指定商品或触发删牌服务 | `item_id`（必填，非负整数）、`preset` |
| `close_shop` | 点击返回按钮关闭商品页回到商人界面 | `preset` |
| `proceed` | 商品页已关闭时点击前进按钮离开商店 | `preset` |

### 观察、购买与特殊交互

- **商品页与基础观察**：
  - 未打开商品页时 `shop.view` 为 `"merchant"`、`items` 为 `null`（展开/收起动画中为 `"opening"` / `"closing"`）；
  - 打开后 `shop.view` 为 `"inventory"`，基础观察提供全部商品的 `id`、`kind`、`position`（如 `character_card:0`）、屏幕显示 `price`、`affordable`、`enabled`、`on_sale`、卡牌牌面及物品名；完整卡牌正文与商品效果由 `inspect_shop` 提供，且 `inspect_shop` 附带精简 `top_bar`（`gold`、`potion_slots`、`deck_count`、`relic_count`）。
- **前置拒绝与购买回执（`purchase_result`）**：价格不可读时 `price`/`affordable` 为 `null` 且不可购买；金币不足、已用删牌或商品不可交互时会在点击前直接返回顶层 `illegal_action`（保留原许可）。药水栏已满或持有添水等情况允许进入原生购买，通过成功回执的 `purchase_result: {item_id, status}` 返回结果：`status` 为 `success`、`failure_space`（药水栏满等）、`failure_forbidden`（如持有添水禁止买药水）、`failure_gold`、`failure_out_of_stock`、`canceled` 或 `pending`（进入删牌等选牌或奖励，需继续处理）。调用方先检查顶层错误，再读取 `purchase_result`。
- **删牌与送货员补货**：
  - 买删牌服务会打开原生牌组选牌，取消选牌不扣钱也不消耗服务；成功删牌后条目保留为 `used: true, enabled: false`。
  - **送货员**补货后，同一 `position` 会分配**新的 `item_id`**，必须重新读取后再买，不要复用旧 ID。
- **领主阳伞**：游戏会自动展开商品页并免费尝试买完初始商品，最后进入不可取消的免费删牌；自动购买期间拒绝商店动作，遇到选牌或奖励会停在输入边界。
- **恶臭药水（`Foul Potion`）**：只能在商品页关闭、露出商人时使用。此时顶栏药水槽会显示 `usable_here: true`（弹跳动画时带 `bouncing: true`），调用 `use_potion({"potion_slot": N, "target_id": "merchant"})` 即可（对假商人会直接进入战斗）。

**代码与验证**：[ShopInspection.cs](../../src/Sts2Agent/Observation/ShopInspection.cs)、[GameAdapter.Shop.cs](../../src/Sts2Agent/Adapter/GameAdapter.Shop.cs)、[GameAdapter.Purchase.cs](../../src/Sts2Agent/Adapter/GameAdapter.Purchase.cs)、[shop_details.py](../../src/sts2_mcp/output/shop_details.py)；独立场景启动 `python3 scripts/run_roundtrip.py --windowed --shop-scenario basic` 后运行 `.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_shop --scenario basic --report .tmp/shop-check/basic.json`，套件见 [gui_suite_shop_inspection_review.json](../../tests/game/data/gui_suite_shop_inspection_review.json)、[gui_suite_buy_item_review.json](../../tests/game/data/gui_suite_buy_item_review.json)、[gui_suite_open_shop_review.json](../../tests/game/data/gui_suite_open_shop_review.json) 与 [gui_suite_close_shop_review.json](../../tests/game/data/gui_suite_close_shop_review.json)。
