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
| 观察与查询 | [读取当前画面](docs/development/observation.md)，按需查看手牌、战斗对象（含充能球与毒／灾厄血条预示）、药水、遗物及界面帮助，详见[专门查看与牌堆浏览](docs/development/inspections.md) |
| 主菜单与单人开局 | [继续单人存档、查看时间线，或选择角色和进阶难度开始标准模式](docs/development/character-selection.md) |
| 战斗与药水 | [目标查询、单张或连续出牌、结束回合与使用／丢弃药水](docs/development/combat.md)，以及[动作结算与期间事件](docs/development/transitions.md) |
| 选牌与浏览 | [选牌、确认、跳过与查看战场](docs/development/card-selection.md)、[卡牌详情和升级预览](docs/development/inspections.md#卡牌详情inspect_card_detail)、[全牌组与战斗牌堆浏览](docs/development/inspections.md#牌组与战斗牌堆浏览) |
| 地图与房间 | [查看地图与选路](docs/development/map.md)，操作[战后奖励、休息处、宝箱房与商店](docs/development/rooms.md) |
| 先古与事件 | [先古之民对话与馈赠、通用事件、确认弹窗及占卜小游戏](docs/development/events.md)（占卜支持文字棋盘与按需附图） |
| 百科大全 | [从主菜单或局内暂停菜单进入](docs/development/character-selection.md#百科大全)，在[卡牌总览](docs/development/character-selection.md#卡牌总览)筛选卡牌、查看升级和胜场，浏览[遗物收集](docs/development/character-selection.md#遗物收集)、[遗物详情](docs/development/inspections.md#遗物详情窗口inspect_relic_detail)、[药水研究所](docs/development/character-selection.md#药水研究所)和[怪物图鉴](docs/development/character-selection.md#怪物图鉴) |
| 战绩与历史 | 在百科大全查看[角色数据](docs/development/character-selection.md#角色数据)，或从[历史记录](docs/development/character-selection.md#历史记录)查看单局牌组、遗物和各层的行动与奖励 |
| 暂停与存档 | [继续、放弃本局或保存并退出](docs/development/run-ending.md#暂停菜单) |
| 一局结算 | [建筑师对话、胜负结算、解锁及返回主菜单](docs/development/run-ending.md) |

Agent 可以[一次调用多个工具](docs/development/mcp.md#一次调用多个工具)，例如出牌后结束回合并查看新手牌。可按需启用[截图存档工具](docs/development/screenshots.md)。尚未支持的界面和弹窗需要手动操作。

## 当前版本与前提

| 项目 | 当前版本或要求 |
| --- | --- |
| 游戏 | Linux 或 Windows x64 `v0.111.1`，Steam 正式分支，构建 `cc1f9462` |
| 本项目 Mod | `0.99.0` |
| MCP 服务 | `0.103.0` |
| RitsuLib | 推荐 `0.6.28`，需包含适配游戏 `0.111` 的运行时。见[构建指南](docs/development/roundtrip.md#前提与构建) |
| .NET | 从源码构建 Mod 需要 .NET 10 SDK 和 .NET 9 引用包 |
| Python | Linux 3.10 或以上，Windows 3.12 或以上。按[MCP 接入指南](docs/development/mcp.md#安装与游戏前提)安装依赖 |

另需支持 stdio MCP 的 agent 客户端。

## 安装与使用

1. 构建并安装 Mod，设置游戏的通信目录，然后启动游戏启用 Mod 和依赖。见[安装与启动指南](docs/development/live-game.md)。
2. 安装 MCP 服务的 Python 依赖并配置客户端，让 `--ipc-dir` 指向游戏的通信目录。见[MCP 接入指南](docs/development/mcp.md#安装与游戏前提)。
3. 让 agent 调用 `get_observation`。读取游戏画面后，可以从主菜单开始或继续单人对局。

更新时请使用同一份源码中的 Mod 和 MCP 服务，见[更新与排错](docs/development/live-game.md#更新与排错)。

## 更多文档

- [工具与场景说明](docs/development/README.md)：各项操作的参数、输出和适用范围。
- [开发流程与协作约定](AGENTS.md)：参与项目开发的阅读入口、实施与验证要求。
