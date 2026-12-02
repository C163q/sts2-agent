# sts2_agent

通过《杀戮尖塔 2》（Slay the Spire 2）的 Mod，向大语言模型（LLM）提供游戏观察与合法动作接口，用于自主游玩。

工具沿用玩家的操作流程，提供玩家能从界面获得的信息。具体规则见[可见信息边界](docs/observation.md)。

## 工作方式

支持 Linux 和 Windows x64 单人游戏，游戏、MCP 服务和 agent 客户端在本机运行。

- **游戏内 Mod** 读取可见信息并执行游戏操作，依赖 RitsuLib。
- **MCP 服务** 通过本地通信目录与 Mod 交换请求和结果，并用模型上下文协议（MCP）向客户端提供游戏工具。
- **Agent 客户端** 通过标准输入输出（stdio）连接 MCP 服务，由模型根据观察选择下一步操作。

## 当前能力

工具以英语 JSON 提供观察与操作结果，游戏界面可以继续使用中文。当前支持以下游玩环节：

| 范围 | 能力与说明 |
| --- | --- |
| 观察与查询 | [读取当前画面](docs/development/observation.md)，包括毒／灾厄血条预示；按需查看手牌、战斗对象、药水、遗物及界面帮助；专项工具见[查看说明](docs/development/README.md#专门查看) |
| 战斗 | [单张或连续出牌、查询目标](docs/development/card-play.md)，[结束回合并读取期间变化](docs/development/end-turn.md)，[使用或丢弃药水](docs/development/potion-actions.md) |
| 选牌与浏览 | [选择、确认或跳过卡牌](docs/development/card-selection.md)，查看[全牌组](docs/development/deck-inspection.md)和[战斗牌堆](docs/development/pile-inspection.md) |
| 地图与奖励 | [查看地图并选路](docs/development/map-inspection.md)，[领取、跳过战后奖励及前进](docs/development/rewards.md) |
| 房间交互 | 操作[休息处](docs/development/rest-site.md)、[宝箱房](docs/development/treasure.md)、[商店](docs/development/shop.md)与[先古之民房间](docs/development/ancients.md)，包括相应选择、交易和对话 |
| 事件 | 阅读并选择[事件选项、处理确认弹窗](docs/development/events.md)，操作[占卜小游戏](docs/development/divination.md)；占卜支持文字棋盘和按需附图 |
| 一局结算 | [建筑师对话、胜负结算、解锁及返回主菜单](docs/development/run-ending.md) |

可按需启用[截图存档工具](docs/development/screenshots.md)。各环节的操作条件与验证范围见对应说明；遇到尚未支持的界面或弹窗时，需要人工处理。

## 当前版本与前提

| 项目 | 当前版本或要求 |
| --- | --- |
| 游戏 | Linux 或 Windows x64 `v0.111.1`，Steam 正式分支，构建 `cc1f9462` |
| 本项目 Mod | `0.87.1` |
| MCP 服务 | `0.89.1` |
| RitsuLib | `0.6.15`，使用 `compat/0.111.0` 运行时，获取方式见[构建指南](docs/development/roundtrip.md#前提与构建) |
| .NET | 10 LTS SDK，用于从源码构建 Mod |
| Python | Linux 3.10 或以上，Windows 3.12 或以上。按[MCP 接入指南](docs/development/mcp.md#安装与游戏前提)安装依赖 |

另需支持 stdio MCP 的 agent 客户端。

## 安装与使用

1. 构建并安装 Mod，设置游戏的通信目录，然后启动游戏启用 Mod 和依赖。见[安装与启动指南](docs/development/live-game.md)。
2. 安装 MCP 服务的 Python 依赖并配置客户端，让 `--ipc-dir` 指向游戏的通信目录。见[MCP 接入指南](docs/development/mcp.md#安装与游戏前提)。
3. 让 agent 调用 `get_observation`，确认能读取当前画面后开始单人对局。

## 更多文档

- [工具与场景说明](docs/development/README.md)：各项操作的参数、输出和适用范围。
- [开发流程与协作约定](AGENTS.md)：参与项目开发的阅读入口、实施与验证要求。
