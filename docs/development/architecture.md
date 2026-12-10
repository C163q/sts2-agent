# 代码结构与验证

本项目将**游戏内 Mod（C#）**、**本地文件客户端（Python 标准库）**和**MCP 服务（Python）**分层隔离：Mod 只在游戏主线程读取可见状态、执行原生动作；文件等待与 LLM 通信全部留在外部进程，不阻塞游戏线程。

兼容版本与依赖见[项目 README](../../README.md#当前版本与前提)，全部接口专题见[开发文档索引](README.md)。

## 一次请求的处理流程

```mermaid
flowchart LR
    A["LLM 客户端"] <-->|"stdio / MCP"| B["GameTools + GameSession"]
    B <-->|"本地 JSON 文件"| C["FileMailbox (后台线程)"]
    C <-->|"主线程队列"| D["RequestDispatcher + GameAdapter"]
    D <-->|"原生 API / UI"| E["Slay the Spire 2"]
```

1. **参数校验与拆分**：[GameTools](../../src/sts2_mcp/game_tools.py) 接收 MCP 参数，[request_arguments.py](../../src/sts2_mcp/request_arguments.py) 依据 [tool_registry.py](../../src/sts2_mcp/tool_registry.py) 的登记信息，校验公共与领域参数，并拆出三样东西：发给 Mod 的原生参数、Python 侧的输出参数（`preset`、筛选条件），以及执行类别（只读、页面切换、动作、截图）。
2. **串行会话与令牌管理**：[GameSession](../../src/sts2_mcp/game_session.py) 保证单连接串行发请求、持有该 IPC 目录的独占控制锁（[controller_lease.py](../../src/sts2_mcp/controller_lease.py)），并为动作自动附上最近一次有效观察的 `snapshot_id`。底层文件读写交给 [roundtrip_client.py](../../src/sts2_mcp/roundtrip_client.py) 在工作线程中等待。
3. **游戏主线程执行**：Mod 后台 [FileMailbox](../../src/Sts2Agent/Infrastructure/FileMailbox.cs) 轮询请求并排入主线程队列；[RequestDispatcher](../../src/Sts2Agent/Adapter/RequestDispatcher.cs) 分派给 [GameAdapter](../../src/Sts2Agent/Adapter/GameAdapter.cs)，在游戏线程复核当前页面、快照令牌和合法性，再沿游戏原生流程读取或执行。
4. **响应校验与输出精简**：[response_pipeline.py](../../src/sts2_mcp/output/response_pipeline.py) 先完整校验原生响应的字段和类型，再由 [public_output.py](../../src/sts2_mcp/output/public_output.py) 合并共享悬停提示和 `notes`，最后按 `preset` 与筛选条件裁剪（MCP 动作进一步精简为回执；非 `--raw` 文件客户端在原生响应含完整观察时保留完整状态）。**必须完整校验并生成最终结果后，才会刷新下一次动作的操作许可。**

## 目录职责

C# 工程由根目录 [Sts2Agent.sln](../../Sts2Agent.sln) 管理，Mod 源码统一使用 `Sts2Agent` 命名空间，按职责分目录存放。Python 源码位于 `src/sts2_mcp/`，`scripts/` 中的入口会自动引导路径，无需额外配置 `PYTHONPATH` 或安装包。

### 游戏内 Mod（`src/Sts2Agent/`）

| 目录 | 职责与关键入口 |
| --- | --- |
| [Infrastructure/](../../src/Sts2Agent/Infrastructure/) | Mod 入口与主线程任务泵（`BridgeMod`）、原子文件通信与超时缓存（`FileMailbox`）、请求/执行记录结构（`RequestExecution`）、统一反射辅助（`PrivateFields`） |
| [Adapter/](../../src/Sts2Agent/Adapter/) | 请求分派（`RequestDispatcher`）、按场景拆分的 `GameAdapter.*.cs`（可用工具列表与执行入口共用同一套判定条件）、响应组装（`ResponseBuilder`） |
| [Observation/](../../src/Sts2Agent/Observation/) | 基础观察与代次管理（`GameObservation`、`ObservationSnapshot`）、统一场景/遮挡判断（`ObservationContext`）、可见性边界（`VisibleUi`、`RunUi`）、各领域读取器（`*Inspection.cs`、`HealthBarPreview`）、原生浏览页控制（`CardView`/`DeckView`/`MapView`）和帧后截屏（`ViewportCapture`） |
| [Actions/](../../src/Sts2Agent/Actions/) | 原生交互辅助与有限动画等待（`ActionSettling`、`CombatMotion`、`PresentationMotion`、`CardPlayFailureCapture` 及选牌/商店/事件/导航任务跟踪），不直接篡改游戏状态 |
| [Events/](../../src/Sts2Agent/Events/) | 动作期间的共享有界事件缓冲（`TurnEventBuffer`、`ActionEventScope`）、各类公开变化记录器（资源、物品、永久牌组、战斗、充能球、遗物计数）和战斗生命周期交接（`CombatJournalScope`） |
| [Localization/](../../src/Sts2Agent/Localization/) | 脱离游戏全局语言的独立英文文本读取、格式化与悬停提示去重 |
| [Testing/](../../src/Sts2Agent/Testing/) | 隔离测试分派（`TestRequestDispatcher`）、测试场景夹具与自检入口，仅在开启测试环境变量时生效 |

### Python 外部层与测试

| 目录 / 文件 | 职责与关键入口 |
| --- | --- |
| [tool_registry.py](../../src/sts2_mcp/tool_registry.py) | 所有 MCP 工具的唯一登记表（`SPECS`）：名称、原生操作、schema、参数解析、解码器、预设投影、权限与恢复策略均从此派生 |
| [mcp_server.py](../../src/sts2_mcp/mcp_server.py)、[mcp_catalog.py](../../src/sts2_mcp/mcp_catalog.py)、[stdio_transport.py](../../src/sts2_mcp/stdio_transport.py) | stdio MCP 服务入口、全局说明、Linux/Windows 可取消管道适配与优雅退出 |
| [game_tools.py](../../src/sts2_mcp/game_tools.py)、[game_session.py](../../src/sts2_mcp/game_session.py)、[controller_lease.py](../../src/sts2_mcp/controller_lease.py) | 工具调用入口、串行会话、动作许可与进程独占锁 |
| [roundtrip_client.py](../../src/sts2_mcp/roundtrip_client.py) | 零第三方依赖的文件客户端与调试 CLI |
| [output/](../../src/sts2_mcp/output/) | 字段契约（`contracts/`）、领域校验（`*_details.py`）、成功解码流水线（`response_pipeline.py`）、共享提示与 `notes` 组装（`public_output.py`）、空值/预设/筛选/精简动作回执（`null_fields.py`、`filtering.py`、`card_format.py`、`observation_presets.py`、`action_output.py`）、公开错误与媒体校验（`error_output.py`、`media.py`） |
| [mcp_config.py](../../src/sts2_mcp/mcp_config.py)、[screenshot_tool.py](../../src/sts2_mcp/screenshot_tool.py) | 可选截图配置加载与独占落盘 |
| [scripts/](../../scripts/) | 常用启动与验证脚本（`mcp_server.py`、`roundtrip_client.py`、`prepare_roundtrip.py`、`run_roundtrip.py`、`gui_suite.py`） |
| [tests/python/](../../tests/python/)、[tests/csharp/](../../tests/csharp/) | 无需游戏的单元测试与 C# 纯逻辑检查 |
| [tests/game/](../../tests/game/) | 真实游戏验证：`suite.py`（图形套件编排）、`verifiers/`（验证脚本）、`data/`（套件清单与场景白名单） |

## 关键架构约定

开发或修改功能时，注意保持以下几个跨模块边界：

- **统一场景与上下文**：原生侧由 [ObservationContext](../../src/Sts2Agent/Observation/ObservationContext.cs) 统一决定 `scene` 和 `screen`，专项详情直接复用同次快照的上下文，绝不按工具名自行改写 `scene`。
- **工具登记唯一来源**：新增或修改工具时，在 `tool_registry.py` 的 `SPECS` 中声明其 schema、解析器、解码器、预设和拒绝恢复策略，不要在调用处通过函数签名或注解猜测行为。
- **单向输出依赖**：`output/` 中各领域读取器只能依赖 `contracts/` 或更基础的辅助模块，不能反向导入总装配层；`tests/python/test_output_architecture.py` 会自动检查循环依赖与边界。
- **先完整校验，后裁剪与授权**：无论 `preset` 是 `summary` 还是传入了空筛选 `[]`，都会先校验完整的原生响应，校验和投影全部成功后才发布新的操作许可。
- **展示与悬停分离**：控件是否“显示在画面上”与“当前能否触发悬停说明”分开判断；`VisibleUi` 按区域区分屏幕内控件、无需视口截断的图标和可滚动列表。详情与基础观察共用同一静态读取入口，避免两边口径打架。
- **严谨的反射读取**：通过 `PrivateFields.Read` 访问必需的私有字段，字段绑定缺失时直接失败；`Optional` 仅用于处理多类型 UI 的已知差异，不得用来掩盖游戏升级导致的 API 缺失。

## 变更功能的一般步骤

1. 先核对目标版本游戏程序集、实际 UI 表现和[可见信息边界](../observation.md)，确认操作走原生流程、数据符合可见范围。
2. 在 `src/Sts2Agent/` 的 `Observation/`、`Actions/` 或 `Events/` 实现采样、等待或记录，通过 `Adapter/` 接入主线程、可用工具列表和状态令牌校验。
3. 在 `src/sts2_mcp/` 补齐契约、响应校验、预设/筛选和 `tool_registry.py` 登记。工具描述只写用途和独特注意事项，公共规则统一维护在[MCP 接入指南](mcp.md)。
4. 跑完下方适用的自动检查和游戏内验证，并同步相关持续维护文档。

### 工具提示词

`tool_registry.py` 的工具描述先说明用途和适用界面，保留会影响下一步的条件。参数说明写清值从哪个观察字段取得，以及格式或语义中容易误解的部分。跨工具的调用顺序、预设和列表筛选规则放在 [mcp_catalog.py](../../src/sts2_mcp/mcp_catalog.py) 的服务说明里。

精简时比较实际发布的目录体积，并核对改写前后的参数约束。多种工具名称相似时，优先保留区分用途的信息。已有误用时，用具体的条件或结果说明如何处理。参见 [OpenAI 的函数定义指南](https://developers.openai.com/api/docs/guides/function-calling#best-practices-for-defining-functions)和 [Anthropic 的工具编写指南](https://www.anthropic.com/research/writing-tools-for-agents)。

## 无需游戏的验证

安装 [MCP 依赖](mcp.md#安装与游戏前提)后，在仓库根目录运行全部 Python 单元测试（使用本地假响应和真实子进程 stdio，不碰游戏存档）：

```sh
# Linux（Windows 使用 .\.tmp\mcp-venv\Scripts\python.exe）
.tmp/mcp-venv/bin/python -m unittest discover -s tests -t . -p 'test_*.py'
```

只检查输出边界和架构依赖：

```sh
.tmp/mcp-venv/bin/python -m unittest discover -s tests -t . -p 'test_output_boundaries.py'
.tmp/mcp-venv/bin/python -m unittest discover -s tests -t . -p 'test_output_architecture.py'
```

运行 C# 停止条件与事件缓冲纯逻辑检查（不依赖游戏程序集，需已安装 .NET 9 运行时）：

```sh
dotnet run --project tests/csharp/Sts2Agent.Checks/Sts2Agent.Checks.csproj
```

编译 Mod 需要配置本机游戏与 RitsuLib 路径，见[构建指南](roundtrip.md#前提与构建)。

## 游戏内验证

编译和纯单元测试不能替代真实游戏内的加载、线程、动画和 UI 表现验证。改动游戏 API、动画等待或页面生命周期后，必须跑真实游戏验证：

- **Linux 批量回归**：使用[图形测试套件](gui-testing.md)，按改动范围选择对应清单。
- **单场景或 Windows 验证**：按[隔离实例指南](roundtrip.md#启动与验证)启动独立游戏窗口，再运行对应专题文档中列出的验证脚本。
- **稳定性验证要点**：涉及新异步动画或页面切换时，确认动作返回后的状态令牌在静置 2 秒内不会自然漂移，且能直接用原 MCP 许可继续下一个动作。
