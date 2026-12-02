# 本地 MCP 接入

本地 stdio MCP server 在游戏外运行，通过文件 IPC 与 Mod 通信。游戏由用户启动，模型由 agent 客户端调用。接入时先完成[安装](#安装与游戏前提)与客户端配置，再读取当前观察检查连通性。

## 通信方式与连接状态

```mermaid
flowchart LR
    A["LLM 客户端"] <-->|"stdio / MCP"| B["Python MCP server"]
    B <-->|"本地 JSON 文件"| C["游戏内 Mod"]
    C <-->|"Godot 主线程读取与动作"| D["游戏状态及原生流程"]
```

游戏启动时，Mod 读取环境变量 `STS2_AGENT_IPC_DIR`；Python 服务使用 `--ipc-dir`。双方须指向同一个目录。未设置游戏侧环境变量时，Mod 会加载但关闭通信入口；Python 服务不会因此阻止 MCP 握手或列出工具。

一次 `get_observation` 的流程如下：

1. Python 将其转换为文件操作 `get_state`，生成新的 UUID 请求 ID，先写临时文件再原子发布到 `requests/<id>.json`。
2. Mod 的后台任务约每 20 毫秒检查请求目录，将请求排入主线程队列；图形游戏在渲染帧后处理，无窗口实例在 `ProcessFrame` 处理。
3. 游戏线程读取当前可见状态，或在动作请求中核对令牌与合法性并调用原生流程。等待结算时通过异步帧继续推进游戏，不阻塞主线程等待外部文件或 LLM。
4. 后台将结果原子写入 `responses/<id>.json`；Python 等待匹配 ID 的响应，校验并过滤字段，再返回 MCP JSON 给客户端。

动作请求还携带 MCP 会话保存的观察令牌，防止依据过期观察执行操作；该令牌不交给 LLM。协议字段与重复请求语义见[文件接口](roundtrip.md#原型接口)，动作等待边界见[动作观察说明](end-turn.md#动作完成与画面稳定)。

MCP 初始化和工具发现确认服务可用。`get_observation` 成功返回当前画面时，游戏内 Mod 已响应。连接失败时见[安装排错](live-game.md#更新与排错)。

## 工具范围

客户端在连接时读取工具目录。使用 `get_observation({"preset":"actions_only"})` 可查看当前画面允许调用的工具，具体参数及候选见各专题。[可用工具字段](observation.md#玩法字段)

| 任务 | 工具 | 参数与结果 |
| --- | --- | --- |
| 读取当前画面 | `get_observation` | [观察预设与字段](observation.md#mcp-输出预设) |
| 查看手牌、查目标及出牌 | `inspect_hand`、`inspect_targets`、`play_card`、`play_cards` | [手牌](hand-inspection.md)、[目标与出牌](card-play.md) |
| 查看、使用及丢弃药水 | `inspect_potions`、`use_potion`、`discard_potion` | [药水详情](potion-inspection.md)、[药水动作](potion-actions.md) |
| 查看战斗对象、遗物与界面帮助 | `inspect_combatants`、`inspect_relics`、`inspect_ui` | [战斗对象](combatant-inspection.md)、[遗物](relic-inspection.md)、[界面帮助](ui-inspection.md) |
| 结束本回合 | `end_turn` | [停止原因与期间事件](end-turn.md) |
| 处理卡牌选择 | `inspect_selection`、`select_card`、`selection_option`、`set_selection_view` | [候选、预览、选择与确认](card-selection.md) |
| 查看牌组与战斗牌堆 | `inspect_deck`、`inspect_pile`、`close_card_view` | [牌组](deck-inspection.md)、[战斗牌堆](pile-inspection.md) |
| 查看地图并选路 | `inspect_map`、`travel_to_node`、`close_map` | [地图查看与旅行](map-inspection.md) |
| 领取奖励与前进 | `inspect_rewards`、`claim_reward`、`proceed` | [奖励](rewards.md)、[前进与跳过](#前进与跳过) |
| 使用休息处 | `inspect_rest_site`、`choose_rest_option` | [休息处](rest-site.md) |
| 打开宝箱并领取 | `inspect_treasure`、`loot_treasure` | [宝箱](treasure.md) |
| 查看库存并购物 | `open_shop`、`inspect_shop`、`buy_item`、`close_shop` | [商店](shop.md) |
| 阅读先古之民并选择馈赠 | `inspect_ancient`、`choose_ancient_option`、`advance_dialogue` | [先古之民](ancients.md) |
| 阅读并处理事件 | `inspect_event`、`choose_event_option`、`respond_to_confirmation` | [事件与确认弹窗](events.md) |
| 进行占卜 | `inspect_event`、`set_divination_tool`、`divine` | [占卜棋盘与操作](divination.md) |
| 推进建筑师对话及结算 | `advance_dialogue`、`inspect_run_result`、`run_result_option` | [终章与结算](run-ending.md) |
| 保存当前画面 | `capture_screenshot`（可选） | [截图配置与接口](screenshots.md) |

玩法工具接受 `preset`，由各专题定义可用值。见[输出预设](#输出预设)。

## 安装与游戏前提

需要支持 stdio MCP 的客户端，并安装[当前基线](../../README.md#当前版本与前提)中的 Mod、依赖与 Python。安装、更新及两端版本排错见[正常游戏指南](live-game.md#更新与排错)。MCP 的 Python 依赖由 [requirements-mcp.txt](../../requirements-mcp.txt)定义；标准库文件客户端不需要 MCP SDK。

在 Linux 仓库根目录创建虚拟环境并安装依赖。

```sh
python3 -m venv .tmp/mcp-venv
```

```sh
.tmp/mcp-venv/bin/python -m pip install -r requirements-mcp.txt
```

本机也可使用已安装的 uv：

```sh
uv pip install --python .tmp/mcp-venv/bin/python -r requirements-mcp.txt
```

在 Windows 仓库根目录使用 Python 3.12 或以上版本执行。

```powershell
python -m venv .tmp\mcp-venv
.\.tmp\mcp-venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
```

正常 Steam 游戏的 Mod 安装和启动变量见 [正常游戏加载与读取](live-game.md)。游戏的 `STS2_AGENT_IPC_DIR` 必须与 MCP 的 `--ipc-dir` 指向同一目录，例如 `.tmp/live/ipc`。

## 接入 Codex

在 Linux 仓库根目录执行以下命令注册本地工具。绝对路径允许从任意目录启动 Codex。

```sh
codex mcp add sts2 -- "$PWD/.tmp/mcp-venv/bin/python" "$PWD/scripts/mcp_server.py" --ipc-dir "$PWD/.tmp/live/ipc"
```

在 Windows 仓库根目录使用 PowerShell 注册。

```powershell
$root = (Get-Location).Path
codex mcp add sts2 -- "$root\.tmp\mcp-venv\Scripts\python.exe" "$root\scripts\mcp_server.py" --ipc-dir "$root\.tmp\live\ipc"
```

```sh
codex mcp list
```

重新加载 MCP 连接并启用 `sts2`，在 Codex CLI 用 `/mcp` 查看连接，然后调用 `get_observation` 检查游戏响应。见 [Codex MCP 配置](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)。

对应的 TOML 配置示例为：

```toml
[mcp_servers.sts2]
command = "/absolute/path/sts2_agent/.tmp/mcp-venv/bin/python"
args = ["/absolute/path/sts2_agent/scripts/mcp_server.py", "--ipc-dir", "/absolute/path/sts2_agent/.tmp/live/ipc"]
tool_timeout_sec = 60
```

`end_turn` 标为会改变游戏的动作，Codex 可能要求授权。交互会话可按客户端提示批准；非交互 `codex exec` 默认不能弹出批准请求，未经授权时会报 `MCP tool call requires approval, but approval policy is never`。已明确授权自动结束回合时，可仅为这个工具增加以下配置，或通过 `-c 'mcp_servers.sts2.tools.end_turn.approval_mode="approve"'` 对单次会话生效：

```toml
[mcp_servers.sts2.tools.end_turn]
approval_mode = "approve"
```

该设置只预先批准这个工具，不改变其他工具或沙箱策略。配置字段见 [官方配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)。历史 Codex 验证的授权方式及环境见[首次接入记录](../research/2026-10-29-mcp-plan.md)。

其他 agent 使用相同的可执行文件、参数和 stdio 传输配置，配置文件格式由各客户端决定。服务默认等待游戏响应最多 40 秒，可通过 `--timeout` 调整；客户端工具超时应留出余量。

场景与覆盖页面统一遵循[观察上下文](observation.md#场景上下文)；工具类型不改写 scene。

## 输出预设

玩法 JSON 工具均接受可选的 `preset`：

| 预设 | 行为 |
| --- | --- |
| `default`（默认） | 与本工具 full 的内容范围一致，递归删除普通对象字段中的 `null`，以及下述指定字段的 false |
| `full` | 保留本工具原有完整输出及其中的空值；动作仍返回精简回执，不附送完整观察 |
| 专用预设 | summary 继承 default 后进一步精简；selectable、actions_only 按各工具契约返回 |

过滤保留以下例外：所有数组的 `null` 元素；`transition.events` 中已有的全部空值；选牌已展开的升级、附魔、变牌比较中 before / after 两侧的全部内容与空值。后者包括随机变牌的 `after:null`，但未展开的整个 `upgrade_preview:null` 可以省略。宝箱房 `treasure.status:"visible"` 时，保留已有的 `relic:null`，明确当前没有展示可领取遗物；covered 时仍省略，不据此推断隐藏内容。

`0`、`false`、空字符串、空数组、空对象通常保留。仅省略根 `relics[]` 和 `top_bar.relics[]` 的 `grayed_out/pulsing:false`，以及 `transition.events[]` 中 `type:card_played` 的 `autoplay:false`；自动出牌的 true、其他 false（包括 melted）及事件 null 不受影响。数组长度、顺序和引用下标不变；过滤后为空的对象仍保留。省略不表示沿用上次值；普通省略字段不表示零、否或空集合，上述局部字段按各自契约解释。每次结果独立表达当前读取内容；需要明确空值和上述 false 时使用 full。

例如普通遗物的 `counter:null`、`melted:null` 在 default 中省略，蜡质遗物的 `melted:false/true` 保留。遗物 summary 同样省略普通空值与两个 false 图标字段。`inspect_deck` / `inspect_pile` 同样使用 full/default/summary，默认完整内容。

各工具专用预设的完整字段规则由对应接口维护：`get_observation` 的 summary／top_bar 见[观察预设](observation.md#mcp-输出预设)，UI 帮助、手牌、选牌、药水和遗物摘要见各工具说明。专用 summary 的空列表精简按各工具契约处理。

该参数只控制 Python 公开输出，不转发给 Mod；先完整校验响应，再进行原有筛选与统一空值过滤；许可依据完整状态判断，公开投影成功后才发布。部分成功的 `errors`、顶层错误及显式请求的占卜图片保留。截图工具不提供 preset。其他标准库文件调用继续保留原有空值；牌组／牌堆 CLI 的 --preset 共用上述 Python 投影，底层 Mod 始终采样完整卡牌。

可选筛选 `sources`、`card_ids`、`relic_indices` 统一接受省略或 `null` 表示全部，`[]` 表示空集合；重复项去重、原生顺序不变。有效与无效项并存时保留成功内容，并用 `errors` 合并缺失项。位置引用以当前未筛选列表为准，遗物通过顶层 `relic_indices` 对应压缩结果。工具登记与参数职责见[代码结构](architecture.md#工具登记与参数)。

## 成功结果的场景上下文

玩法 JSON 的成功结果统一包含 `scene` 和 `screen`，分别表示当前房间／结算场景及覆盖页，与同次基础观察一致；详情不按工具名重建场景。手牌、目标、药水和遗物也遵循该规则。截图存盘结果保持文件信息格式。

原生详情从本次完整快照复制上下文、令牌及协议标识；Python 对新协议要求完整上下文，再进行筛选与预设。旧片段样本按其实际提供字段兼容读取。原生请求与执行元数据见[文件协议](roundtrip.md#原型接口)，不进入 LLM 结果。

## 调用和错误语义

MCP 会话保存最近一次有效观察的状态令牌，并将其用于动作请求。模型通过公开工具决策，令牌由会话内部管理；Mod 在游戏线程复核当前状态与动作合法性。

### 取得与续接动作许可

成功的基础观察、专项详情和页面查看／切换／关闭结果会刷新许可。可以直接从相关详情开始，例如 `inspect_hand → play_card`、`inspect_map → travel_to_node`；需要操作下层页面时先关闭覆盖页。

游戏动作消耗已有许可。完整校验动作响应后，满足以下条件才以新状态续接许可：

- `transition.complete == true`，且 `available_actions` 包含实际游戏动作。
- `player_ready` 或 `action_completed` 时，当前操作画面可见且没有待处理选择；`choice_required` 时，受支持的选择界面已可操作。

例如 `get_observation → play_card → play_card → end_turn` 可逐步续接，每步根据上一结果重新决策。需要新手牌、费用、目标或候选时按需查看。多个独立请求串行执行；调用只能使用自身开始时已有的许可及代次，排队期间产生的新许可供后续调用使用。

特殊结果按各自契约处理：

| 结果或场景 | 后续操作 |
| --- | --- |
| 连续出牌含 `unknown` | 先读取当前状态；已显示选牌时可直接 inspect_selection。正常 queued/resolving 可继续当前选择，见[逐张结果](card-play.md#逐张结果) |
| 丢弃药水为 `queued` | 继续当前选择；unknown/not_discarded 先读取，见[丢弃排队](potion-actions.md#丢弃结果与排队) |
| 战斗外地图上的用药／丢弃完成 | 满足正常续接条件时可继续操作。screen.status:covered 描述下层房间，地图仍可用；战斗内用药另按[场景条件](potion-actions.md#场景与停止边界)判断 |
| 胜负、不完整结果、人工输入边界或无实际可执行动作 | 撤销动作许可；读取当前状态后按支持的交互继续。终局仍可提供无需已有许可的只读工具 |
| 超时、异常、取消或执行结果未知 | 重新观察后决定；已提交的操作可能继续执行，禁止自动重发 |

### 拒绝后保留已有许可

本地参数错误在发送前拒绝，保留已有许可。原生错误按下表的执行证据处理；这些规则均以请求前已有许可为前提。

| 请求类别 | 保留条件 |
| --- | --- |
| 纯读取 | 原生明确返回 invalid_request/illegal_action/expired_request，且执行证据与只读事实一致 |
| 页面查看或切换 | 工具登记允许此恢复，且原生明确保证本请求未进行 UI 交互，证据一致 |
| 游戏动作 | 工具登记允许此恢复，且原生证明整次请求尚未提交动作、未改变 UI |
| 截图保存 | 原生取图有效且只读证据完整、采样令牌与旧许可一致；具体成功与保存拒绝条件见[截图边界](screenshots.md#画面与动作边界) |

保留条件由[ToolSpec](../../src/sts2_mcp/tool_registry.py)的执行分类与恢复策略登记，[GameSession](../../src/sts2_mcp/game_session.py)核对原生标记和执行事实。`inspect_selection` 省略 view_upgrades 时为纯读取，显式传入时按页面操作处理。各接口维护具体拒绝原因和操作条件。

以下边界会影响整次请求的证明：

- 地图节点、奖励与结算选项开始滚动时已发生交互，滚动后的失败须重新观察。
- 开箱后再领取是同次请求的第二阶段，已开箱后无法再证明整次请求未交互。
- 连续出牌部分提交后，后续失败按已提交动作处理。
- 请求图片的操作可能在取图失败前已改变游戏；此类失败返回 `outcome:unknown` 并要求观察。

缺少保证、矛盾响应、stale_state、控制权冲突、连接失败、超时、异常或取消会清除许可。外部状态即使在明确拒绝后改变，下一动作仍会接受 Mod 的状态复核。取消同时撤销许可代次，等待或在途请求随后返回也无法重新发布该代许可。

### 错误与恢复指引

顶层业务错误为 `isError:true`，对象包含 `error.code/message/recovery`；执行结果未知时另有 `outcome:unknown`。message 仅使用已确认可公开的原生说明或本地参数提示，原始异常与路径留在诊断日志。标准输出专用于 MCP 消息，内部日志写入标准错误。

| 错误或 recovery | 处理 |
| --- | --- |
| `observation_required` | 先用 get_observation 或相关专项详情读取当前状态 |
| `controller_busy` | 断开占用控制权的连接，再读取；当前连接仍可握手和发现工具 |
| `stale_state` | 读取当前状态，重新核对动作或页面 |
| `choose_legal_action` | 已有许可保留，可据已有信息纠正请求或选择合法操作，按需查看详情 |
| `correct_request` | 修正参数；尚无许可时先取得有效观察 |
| `illegal_action/expired_request` | 按 recovery 处理；未保留许可时先观察 |
| `timeout/game_error` | 先观察实际结果，禁止自动重试动作 |
| `transport_error` | 检查游戏、Mod、IPC 路径、权限与响应格式，再观察 |

## MCP 结果封装

成功结果的 `structuredContent` 是玩法对象，`content` 同时提供相同对象的紧凑 JSON 文本。占卜的 `inspect_event({"include_image":true})` 另附独立 PNG 内容块；JSON 保留文字棋盘，图片与[截图存档](screenshots.md)分别配置。正文的换行和空格保留，终端与证据文件使用两空格缩进。

生产 MCP 与非 raw 文件客户端共用[成功解码](../../src/sts2_mcp/output/response_pipeline.py)：先检查必需字段、类型与同次上下文，再生成输出预设、筛选和空值投影。完整响应通过校验后才发布新动作许可。原始通信包装、控制令牌及私有测试入口留在内部，文件原型见[底层协议](roundtrip.md#原型接口)。

## 前进与跳过

`proceed()` 点击当前已显示、启用且可交互的原生 Skip/Proceed。适用奖励、宝箱、火堆、已完成事件、先古之民、占卜结束、商品页已关闭的商店和建筑师最后一行；它可能打开地图、结束子奖励、恢复父事件、换幕或进入结算。后续选择由对应工具处理。对话中段使用 `advance_dialogue`，选牌按钮使用 `selection_option`，结算页使用 `run_result_option`。

[GameAdapter.Proceed.cs](../../src/Sts2Agent/Adapter/GameAdapter.Proceed.cs)集中目标选择、具体拒绝原因和原生点击，执行与 `available_actions` 使用同一判断。保留事件战斗日志、先古之民／宝箱的上下文检查和各原生后续流程；状态过期在目标判断前拒绝，第一次点击前才可证明未提交。参数为 `preset:default/full`，默认 default；返回下述精简动作回执。

## 动作返回格式

出牌、药水、结束回合、选牌、购买、搜刮、选项、选路及结算等游戏动作统一返回以下内容：

| 字段 | 内容 |
| --- | --- |
| `scene`、`screen` | 当前场景、覆盖状态及已识别的查看页 |
| `available_actions` | 当前可用的查看和操作工具名称 |
| `transition` | 原有停止原因、完成标记及完整事件序列，字段见[期间事件](end-turn.md) |
| `potion_discard` | 仅 discard_potion 提供本次请求的槽位、名称及结果；排队与实际事件的关系见[药水动作](potion-actions.md#丢弃结果与排队) |
| `selection` | 仅有待处理选择时出现，只含 `type` 和 `status` |
| `notes` | 适用的页面更新、选牌查看／返回或人工输入提示；页面进度见[场景上下文](observation.md#场景上下文) |
| `purchase_result`、`reward_result` | 原生流程有相应结果时保留，区分成功、失败及未获得 |
| `card_plays` | 连续出牌及其未完成批次的后续动作返回逐张状态，通过 batch_id 关联；详见[逐张结果](card-play.md#逐张结果) |

实现与单次结果体积对照见[动作回执精简验证](../research/2026-11-01-compact-actions.md)。

回执聚焦动作结果、期间事件和下一交互边界。最新手牌、资源、费用和候选通过 `get_observation` 或专项详情取得；抽牌、随机生成、费用变化与回合切换后，按新决策所需的信息查看。

例如 `play_card → inspect_selection → select_card → inspect_selection → selection_option` 分别读取候选与确认预览，详情同时刷新状态令牌。`get_observation` 的完整内容、`actions_only` 预设、纯详情和切换查看页工具的格式不受动作精简影响。底层文件 IPC 仍保留完整状态和事件，等待稳定及过期校验也使用完整状态。

调用失败时按[错误与恢复指引](#错误与恢复指引)处理。

## 控制进程与生命周期

每个 IPC 目录只允许一个实际控制游戏的 MCP 连接。初始化和工具发现不占锁；首次游戏请求获取 `.mcp-controller.lock` 系统锁，持有到服务进程退出。其他连接返回 `controller_busy`，不向游戏发请求；原连接断开后可在同一连接重新尝试。不要通过删除锁文件抢占控制权。

单个连接内的请求串行执行。玩家和文件客户端可以改变游戏状态，Mod 在主线程复核后续 MCP 请求的令牌与合法性。

### 服务退出

stdin EOF、stdout 管道断开或控制台中断会取消会话和文件响应等待，释放控制锁，以状态码 0 退出。Linux 处理 `SIGINT` 和 `SIGTERM`，Windows 处理 Ctrl+C 和 Ctrl+Break。已发布到游戏的请求可能继续执行，重新连接后先读取当前状态。

[stdio 退出流程](../../src/sts2_mcp/mcp_server.py)负责信号与会话取消，[stdio 流适配](../../src/sts2_mcp/stdio_transport.py)为 SDK 提供可取消的管道读写。[文件客户端](../../src/sts2_mcp/roundtrip_client.py)通过 `check_cancelled` 回调停止等待。回归验证见[退出测试](../../tests/python/test_mcp_shutdown.py)。

## 验证与范围

自动检查覆盖 stdio、控制锁、错误恢复和输出校验。见[无需游戏的验证](architecture.md#无需游戏的验证)。

验证游戏内的动作链时，先按[往返指南](roundtrip.md#前提与构建)构建和准备隔离运行时，再在仓库根目录的两个终端分别执行。

```sh
python3 scripts/run_roundtrip.py --windowed --play-scenario armaments_free --potion-scenario skill
```

主菜单出现后，用已安装 MCP 依赖的 Python 运行验证器。每次指定新的报告路径。

```sh
.tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_action_observations --report .tmp/action-chain/run.json
```

Windows 使用 `python` 启动游戏，将验证命令的解释器换成 `.\.tmp\mcp-venv\Scripts\python.exe`。脚本从独立实例的主菜单创建战斗，检查连续操作、选牌、截图、回合推进及旧令牌拒绝。成功输出 `PASS`，将回执写入指定报告。

各专题维护对应验证入口。Linux 可通过[图形测试套件](gui-testing.md)复用窗口运行多局。

工具目录与参数由 [ToolSpec 登记](../../src/sts2_mcp/tool_registry.py)生成。更新工具说明和接口时见[变更入口](architecture.md#变更入口)。
