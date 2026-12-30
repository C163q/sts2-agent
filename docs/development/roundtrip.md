# 构建、隔离实例与底层文件协议

本文面向开发者，说明如何从源码构建 Mod、运行不污染个人存档的独立游戏实例，以及 Mod 与 Python 客户端之间的底层文件 IPC 协议。正常游玩安装见[正常游戏指南](live-game.md)，agent 接入见[MCP 接入指南](mcp.md)。

## 前提与构建

开始构建前需要准备好四样东西（具体版本号见[项目 README](../../README.md#当前版本与前提)）：

1. **游戏本体**：已安装的 Linux 或 Windows x64 版《杀戮尖塔 2》。游戏路径由配置传入，构建时会自动识别对应平台的程序集。
2. **.NET 10 SDK 与 .NET 9 引用包**：按 [global.json](../../global.json) 安装 .NET 10 SDK，并在 .NET 安装目录的 `packs/` 下提供 `Microsoft.NETCore.App.Ref` 9.0.x。Mod 编译目标为 `net9.0`，由游戏自带的 .NET 9 运行时加载。构建过程只引用本地程序集，不访问远程 NuGet 源（见 [NuGet.Config](../../src/Sts2Agent/NuGet.Config)）。
3. **RitsuLib 目录**：使用完整的 Steam 创意工坊目录，或解压带 `compat/0.111.0/` 的 [variant-pack 发布包](https://github.com/BAKAOLC/STS2-RitsuLib/releases/tag/v0.6.18)。同系列补丁版只要仍提供该运行时，就可以用于准备隔离实例。脚本检查随包资源，`0.6.17` 起使用 `assets.rpak`，更早的包使用 `assets.zip`。见 [RitsuLib 资源格式变更](https://github.com/BAKAOLC/STS2-RitsuLib/releases/tag/v0.6.17)和[运行时文件检查](../../scripts/prepare_roundtrip.py)。
4. **Python**：文件客户端和隔离实例脚本仅使用标准库；运行 MCP 服务或测试套件需额外安装[MCP 依赖](mcp.md#安装与游戏前提)。

### 路径配置

Linux 在仓库根目录复制并编辑 `.env`，将 `Sts2Dir` 和 `RitsuLibDir` 设为本机绝对路径，然后加载到当前终端：

```sh
cp .env.example .env
# 编辑 .env 后加载
. ./.env
```

Windows PowerShell 直接设置同名环境变量（替换为实际路径）：

```powershell
$env:Sts2Dir = 'C:\Program Files (x86)\Steam\steamapps\common\Slay the Spire 2'
$env:RitsuLibDir = 'C:\Program Files (x86)\Steam\steamapps\workshop\content\2868840\3747602295'
```

### 构建 Mod

Linux：

```sh
env DOTNET_CLI_HOME=/tmp/sts2-agent-dotnet NUGET_PACKAGES=/tmp/sts2-agent-nuget DOTNET_CLI_TELEMETRY_OPTOUT=1 \
  dotnet build src/Sts2Agent/Sts2Agent.csproj \
  -p:Sts2Dir="${Sts2Dir:?请先配置并加载 .env}" \
  -p:RitsuLibDir="${RitsuLibDir:?请先配置并加载 .env}"
```

Windows PowerShell：

```powershell
dotnet build src/Sts2Agent/Sts2Agent.csproj
```

### 准备隔离运行时

为了避免测试污染个人存档，验证时使用独立复制到 `.tmp/roundtrip/runtime/` 的隔离运行时：

```sh
# Linux（Windows 将 python3 换为 python，参数传 $env:Sts2Dir 和 $env:RitsuLibDir）
python3 scripts/prepare_roundtrip.py --game-dir "${Sts2Dir:?请先配置并加载 .env}" --ritsu-lib-dir "${RitsuLibDir:?请先配置并加载 .env}"
```

可选参数 `--language zhs`（默认 `eng`）用于验证中文游戏界面下的英文输出。

准备脚本会核对游戏版本，复制 Mod 和完整的 RitsuLib（每次都会整包替换，清理旧残留），并写入测试配置（Linux 软链原游戏资源，Windows 复制资源）。注意：
- 重新准备前先关闭正在运行的测试实例；
- 游戏本体升级后应重新准备，避免可执行文件与资源版本错配；
- 目录通过 `installation.json` 绑定首次使用的游戏路径，切换路径时请先保留证据再清理 `.tmp/roundtrip`。

准备脚本本身的隔离检查可脱离游戏单独运行：

```sh
python3 -m tests.python.test_prepare_roundtrip
```

## 启动与验证

以下命令适合单个场景的手动验证；Linux 批量回归优先用[图形测试套件](gui-testing.md)。Windows 将 `python3` 换为 `python`，并在已登录的桌面终端加 `--windowed` 启动。

**终端一：启动独立实例**

```sh
python3 scripts/run_roundtrip.py
```

脚本会隔离用户数据目录（`.tmp/roundtrip/userdata/sts2_agent-roundtrip/`），关闭 Steam 初始化（`--force-steam off`），设置 `STS2_AGENT_IPC_DIR` 和 `STS2_AGENT_TEST_MODE=1`，并将日志写入 `.tmp/roundtrip/stdout.log` 与 `.tmp/roundtrip/game.log`。常用选项：

- `--windowed`：以图形窗口启动（核对画面、截图和渲染帧后采样必须加此项；无头模式仅用于验证协议和逻辑流程，可能输出音频/渲染器警告）。
- `--work-dir <目录>`：使用独立的 IPC、日志和存档目录。
- `--<类别>-scenario <名称>`：配置特定测试场景（如 `--play-scenario basic`、`--turn-scenario tyranny`，完整列表见 [test_scenarios.json](../../tests/game/data/test_scenarios.json)）。
- `--check-*`：启用对应的只读/原生自检入口（仅限隔离测试目录，不要用于正式游戏）。

**终端二：运行最小往返验证**

等游戏日志显示主菜单加载完成后执行：

```sh
python3 -m tests.game.verifiers.verify_roundtrip --ipc-dir .tmp/roundtrip/ipc --report .tmp/roundtrip/evidence.json
```

该脚本会从主菜单测试非法动作拦截、创建一场不存档的铁甲战士测试战斗、结束一回合，并验证回合推进、旧状态拒绝和重复请求幂等性。通过后输出 `PASS`。再次运行前需重启测试实例。

平时调试也可以直接用命令行客户端读取状态：

```sh
python3 scripts/roundtrip_client.py --ipc-dir .tmp/roundtrip/ipc get_state
```

涉及胜负结算与解锁的测试，需按[终章验证入口](run-ending.md#验证入口)单独启动独立实例。

## 原型接口

Mod 与外部进程通过本地目录（`STS2_AGENT_IPC_DIR`）交换 JSON 文件，后台线程每约 20ms 轮询请求，所有游戏读取与动作提交都在 Godot 主线程串行执行。该目录仅供本机可信进程使用。

### 请求与响应文件

- **请求**：写入 `requests/<id>.json`（`<id>` 为 32 位小写无连字符 UUID）。客户端必须先写 `.tmp` 再原子重命名为 `.json`，避免 Mod 读到半截文件。
  - 常见字段：`id`、`operation`、`expected_state`（需要状态校验的动作）、`arguments`（操作参数）、`response_options`（内部响应选项，目前支持 `{"include_divination_image": bool}`）。
- **响应**：Mod 原子写入 `responses/<id>.json`。
  - 成功：`{"id": "...", "ok": true, "state": {...}, "execution": {...}}`。
  - 失败：`{"id": "...", "ok": false, "error": {"code": "...", "message": "...", ...}, "execution": {...}}`。
- **请求去重**：相同 `id` 且缓存响应仍在时直接返回原响应，不会二次执行；一旦删除响应文件，就不再保证去重。

在 Windows 上，响应文件短暂占用时，[文件客户端](../../src/sts2_mcp/roundtrip_client.py)会在等待期限内重读同一个文件。

### 控制字段与执行记录

为了防止依据过时画面误操作，以及准确判断出错后能否继续沿用旧观察，底层协议包含几组仅限内部使用的控制字段（不会直接交给 LLM）：

- **`snapshot_id`（状态令牌）**：由当前可见观察、进程会话，以及战斗、界面操作、选择、药水、房间、弹窗等代次共同计算得出。任何动作提交前都会在主线程核对令牌是否仍然匹配。
- **`execution`（执行记录）**：响应根部的三个布尔值，记录本次请求在游戏内实际走到了哪一步：
  - `ui_interaction_started`：是否已经开始点击或滚动界面；
  - `action_submission_observed`：是否已观察到原生游戏动作提交；
  - `state_captured`：是否已完成一次完整快照采样。
  它们只记录“已经发生过的事”，全为 `false` 不代表能反推“游戏一定没变化”。
- **明确拒绝标记**：当请求在真正动手前就被适配器安全拒绝时，错误对象可附带：
  - `error.public_message`：允许直接展示给模型的公开原因（原始 `error.message` 仅作诊断日志）；
  - `error.action_submitted: false`（游戏动作）或 `error.ui_unchanged: true`（页面工具）：表明本次请求尚未提交动作或尚未改动 UI。MCP 会话会交叉核对这些标记与 `execution`，若出现矛盾直接按坏响应拒收。

### 底层错误码

| 错误码 | 含义 |
| --- | --- |
| `stale_state` | 缺少状态令牌，或令牌已过期 |
| `illegal_action` | 当前页面或游戏状态下不允许该操作 |
| `invalid_request` | 请求格式、字段或参数不合法 |
| `expired_request` | 请求在排队等待执行前已过期 |
| `timeout` | 等待动作完成或等待响应超时，执行结果未知（文件桥排队超时 30 秒、响应等待 35 秒，客户端默认 40 秒） |
| `game_error` | 游戏内部调用抛错，执行结果未知 |

遇到 `timeout` 或 `game_error` 时，操作可能仍在继续，**禁止换一个新 ID 自动重试动作**，应先重新读取当前状态。

### 文件接口与 MCP 工具的差异

大多数文件操作与[MCP 工具](mcp.md#工具范围)同名，主要差异如下：

| 方面 | 底层文件接口 / `roundtrip_client.py` | MCP 服务 |
| --- | --- | --- |
| 基础观察操作名 | `get_state` | `get_observation` |
| 状态令牌 | 游戏动作、卡牌详情的打开与切换、遗物详情的打开、翻页与关闭需从 `--raw` 获取 `snapshot_id` 并传 `--expected-state` | 由 `GameSession` 自动管理，对模型透明 |
| 输出范围与空值 | 底层响应保留完整空值；CLI 非 `--raw` 下，牌组、牌堆、卡牌详情、遗物详情、关闭卡牌页及连续出牌默认使用 `default`，`inspect_combatants`/`inspect_potions` 默认 `full`；`--raw` 返回原始包装；命令失败以非零退出码结束 | 统一默认 `preset: "default"`；动作返回精简回执 |
| 内部细节参数 | `inspect_combatants` / `inspect_potions` / `inspect_relics` / `inspect_compendium` 接受内部 `level: "full" \| "summary"` | 通过 `preset` 控制，不暴露 `level` |
| 占卜图片控制 | 省略 `response_options` 时默认带图（CLI 在非 `--raw` 模式关闭卡牌页或遗物详情时省略图片） | 仅 `inspect_event({"include_image": true})` 时请求图片 |
| 私有与兼容操作 | 保留旧别名 `close_deck`；测试模式下开放 `start_test_combat` 及套件接口；`capture_screenshot` 仅内部调用 | 不暴露私有测试接口与 `close_deck` |
