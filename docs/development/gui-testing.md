# Linux 图形测试套件

`scripts/gui_suite.py` 用于在 Linux 上启动一个独立的图形游戏窗口，按 JSON 清单顺序执行多局端到端测试。同一用例内的多个步骤共享同一对局，通过真实 stdio 连接 MCP 服务并执行原生操作，适合改动后的批量回归。

Windows 目前按[MCP 动作链验证](mcp.md#验证与范围)单独运行单个验证器。

## 运行方式

先按[构建指南](roundtrip.md#前提与构建)编译 Mod 并准备好隔离运行时，再使用已安装[MCP 依赖](mcp.md#安装与游戏前提)的 Python 执行：

```sh
# 运行默认冒烟套件（tests/game/data/gui_suite_smoke.json）
.tmp/mcp-venv/bin/python scripts/gui_suite.py --output .tmp/gui-suite-smoke

# 指定专项清单
.tmp/mcp-venv/bin/python scripts/gui_suite.py \
  --suite tests/game/data/gui_suite_selection_upgrades.json \
  --output .tmp/gui-selection-upgrades
```

- `--output` 必须是一个尚不存在的新目录。
- 任一步骤失败会立刻停止，不自动重试动作，保留全部日志和截图证据后自动关闭测试进程。
- 所有测试使用独立的 IPC 目录和测试存档，不会影响 Steam 正式存档；同次启动的多个用例虽会开启新局，但共享该独立进程与隔离测试进度。

常用清单入口（全部清单位于 [tests/game/data/](../../tests/game/data/)）：

| 验证范围 | 清单 |
| --- | --- |
| 默认快速冒烟 | [gui_suite_smoke.json](../../tests/game/data/gui_suite_smoke.json) |
| 连续动作、同局续接与战斗界面 | [gui_suite_v0_111_bootstrap.json](../../tests/game/data/gui_suite_v0_111_bootstrap.json) |
| 战斗出牌与后续选牌 | [gui_suite_v0_111_combat.json](../../tests/game/data/gui_suite_v0_111_combat.json) |
| 战后奖励、地图与遗物附魔 | [gui_suite_v0_111_navigation.json](../../tests/game/data/gui_suite_v0_111_navigation.json) |
| 覆盖页顶栏与可浏览列表边界 | [gui_suite_top_bar_views.json](../../tests/game/data/gui_suite_top_bar_views.json)、[gui_suite_browsable_content.json](../../tests/game/data/gui_suite_browsable_content.json) |
| 建筑师与一局结算 | 见[终章验证入口](run-ending.md#验证入口)（完整胜负与解锁须独立启动实例） |

## 清单格式

清单是一个 JSON 数组，每个顶层元素代表一个测试用例（会创建一局新游戏），`steps` 中的步骤在**同一局内连续执行**：

```json
[
  {
    "name": "combat_chain",
    "scenarios": {"play": "armaments_free", "potion": "skill"},
    "steps": [
      {"name": "actions", "verifier": "verify_action_observations.py", "args": []},
      {"name": "next_turn", "verifier": "verify_suite_continuation.py", "args": []}
    ]
  },
  {
    "name": "smith",
    "scenarios": {"rest": "smith"},
    "steps": [
      {"name": "upgrade", "verifier": "verify_rest_site.py", "args": ["--scenario", "smith"]}
    ]
  }
]
```

编写或修改清单时的规则（校验逻辑见 [tests/game/suite.py](../../tests/game/suite.py)）：

- `name` 在同级必须唯一，只允许字母、数字、下划线和连字符；用例名不能为保留名 `game`。
- `scenarios` 只能使用 [test_scenarios.json](../../tests/game/data/test_scenarios.json) 中的白名单名称（对应 `run_roundtrip.py --<名称>-scenario`）。`ending` 场景会写入进度解锁，禁止放入复用进程的套件。
- `verifier` 必须在 `suite.py` 的 `SUPPORTED_VERIFIERS` 白名单中登记；`args` 只支持 `[]` 或 `["--scenario", "<分支名>"]`。
- IPC 路径与报告路径由编排器统一注入；每个步骤默认新建 MCP 连接，并必须写出非空 JSON 证据。编排器会核对同局步骤的进程 PID、会话和局身份，以及下一用例是否确实切换了新对局。

## 生命周期、夹具与输出证据

套件启动游戏时会同时开启 `STS2_AGENT_TEST_MODE=1` 和 `STS2_AGENT_TEST_SUITE=1`，仅在底层文件 IPC 开放 `configure_test_run`、`reset_test_run` 和 `get_test_session` 三个私有控制操作，以及用于测试遮挡、不可悬停、滚动失败和媒体故障等边界条件的临时 UI 夹具。这些接口均不会暴露到 MCP 工具目录中。

局间切换通过原生 `NGame.ReturnToMainMenu` / `RunManager.CleanUp` 清理状态、等待特效回收并撤销临时夹具；若无法确认清理完成，套件会直接中止并销毁进程，不伪造状态继续复用。

运行结束后，输出目录包含以下内容：

| 路径 | 内容 |
| --- | --- |
| `report.json` | 总体结果、进程 PID 与会话、各局身份、耗时及本次测试 Mod 的 SHA-256 |
| `suite.json` | 本次实际执行的清单副本 |
| `game/` | 独立游戏进程的 IPC 目录、完整日志和测试存档 |
| `<用例>/<步骤>/` | `verifier.log`、`evidence.json`、该步截图与对应游戏日志片段 |
