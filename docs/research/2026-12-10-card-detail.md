# 卡牌详情与升级预览调研

> 当前状态：已核对原生入口、翻页范围和现有遮挡行为。待确认工具契约，然后实施及验证。

核对日期为 2026-12-10。游戏为 Steam 正式版 v0.111.1（`cc1f9462`），程序集为游戏目录下 `data_sts2_linuxbsd_x86_64/sts2.dll`，场景资源取自 `SlayTheSpire2.pck`。项目基线为 `68bae2d`，隔离实例加载 Sts2Agent 0.87.1 和 RitsuLib 0.6.15。

## 原生入口

| 页面 | 打开方式与翻页范围 | 程序集入口 |
| --- | --- | --- |
| 商店库存的商品卡 | 右键查看这一张。购买资格与详情入口分别判断 | `NMerchantSlot.OnMouseReleased`、`NMerchantCard.OnPreview` |
| 全牌组 | 左键或右键。按原生牌组网格的当前列表翻页，初始升级状态随原牌组设置 | `NDeckViewScreen.ConnectSignals`、`NCardsViewScreen.ShowCardDetail` |
| 网格选牌 | 鼠标右键。按当前候选列表翻页，初始升级状态随网格设置。包括从战斗牌堆选牌以及牌组删牌、升级、附魔和变牌的候选阶段 | `NCardGridSelectionScreen._Ready`、`ShowCardDetail` |
| 卡牌奖励候选、选一张 | 右键查看这一张 | `NCardRewardSelectionScreen.InspectCard`、`NChooseACardSelectionScreen.OpenPreviewScreen` |
| 卡牌包确认页 | 点击展开的卡牌，查看这一张 | `NChooseABundleSelectionScreen.OnBundleClicked`、`OpenPreviewScreen` |
| 事件等的卡牌列表（`view_cards`） | 左键。按原生网格列表翻页 | `NSimpleCardsViewScreen.ConnectSignals`、`NCardsViewScreen.ShowCardDetail` |
| 对局历史里的牌组条目 | 点击。按历史牌组条目翻页。项目结算历史仅在原生页面已展开时可读 | `NDeckHistory.PopulateCards`、`ShowEntry` |
| 卡牌图鉴 | 左键或右键。按当前筛选结果翻页，检查卡牌已解锁 | `NCardLibrary.ShowCardDetail` |
| 多人玩家详情里的牌组条目 | 点击。按对方展示的牌组翻页 | `NMultiplayerPlayerExpandedState.ShowEntry` |

普通战斗手牌和手牌选牌没有这一浮层入口。抽牌堆、弃牌堆、消耗堆的浏览页也没有绑定卡牌点击或右键详情。依据 `NPlayerHand`、`NHandCardHolder`、`NCardPileScreen._Ready` 及 `scenes/screens/card_pile_screen.tscn`。休息处的升级确认和战斗中选择升级对象时的前后对照走各自的原生流程，已有 `inspect_selection` 读取。

`NInspectCardScreen` 的 `%Upgrade` 控件切换同一张牌的原版与升级版。已升级的牌默认展示升级版，切回原版时游戏在用于展示的副本上降级。`LeftArrow`、`RightArrow` 由原生列表决定是否显示。翻页时原生重新设置升级状态。`Backstop` 和取消键调用 `Close`，关闭动画结束后才恢复下层界面。依据 `NInspectCardScreen.Open`、`SetCard`、`UpdateCardDisplay`、`Close` 和 `scenes/screens/inspect_card_screen.tscn`。

## 拟定工具契约

- `inspect_card_detail` 负责打开和读取同一个原生浮层。用来源页已有的 `card_id` 或商店 `item_id` 打开，省略目标可读取已展开的详情。`view_upgrades` 设定升级开关，`direction` 每次按原生按钮翻一页。正文和关键词说明由这个工具返回。
- `get_observation` 保留原场景，浮层展开时设置 `screen.view: "card_detail"`。`card_detail` 包含当前牌面、升级状态和翻页可用性。卡牌继续使用 `face_full`、`face_default`、`summary`，操作和顶栏预设沿用各自的精简范围。浮层遮挡的页面内容按现有遮挡规则处理。`available_actions` 依据浮层实际就绪的控件。
- `close_card_view` 关闭顶层详情并返回原页面的最新操作上下文。来源为牌组或选牌时，保留原页排序、选中状态及升级设置。等待原生动画稳定，期间页面被人工替换时重新观察。
- 第一轮接入当前单人观察可识别的原生入口。只有来源页已公开且原生允许查看的卡牌可作为打开目标。商店和选牌复用既有标识，浮层仅返回当前一张。卡牌图鉴和多人页的打开入口需要各自的来源观察支持。

当前挂接位置见[基础观察](../development/observation.md)、[卡牌浏览](../development/inspections.md#牌组与战斗牌堆浏览)和[选牌](../development/card-selection.md)。可见范围以[项目规则](../observation.md)为准。

## 验证

隔离图形实例中，`check_test_deck_lifecycle` 和 `check_test_card_views` 共 12 项通过。验证了原生详情盖住牌组时现有牌组操作被拒绝、返回后恢复原场景，以及地图与牌组的叠层。报告为 `.tmp/2026-12-10-card-detail-probe/game/deck-lifecycle-checks.json` 和同目录 `card-view-checks.json`。

实施后逐入口核对 MCP 和手动打开的观察一致性，覆盖原版及升级切换、首末页控制、关闭后直接继续来源动作、动画中断和过期目标。核对观察各预设的牌面边界及详情工具的正文和提示。场景矩阵来自程序集和资源，基线图形检查覆盖牌组遮挡和返回路径。
