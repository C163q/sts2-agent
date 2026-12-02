# 复用进程的图形测试

Linux 图形套件在一个独立游戏窗口中运行多个测试局。同一用例的各步骤共享该局，通过 stdio 连接 MCP 服务并执行原生操作。Windows 可按[MCP 验证](mcp.md#验证与范围)单独运行游戏内动作链。

## 准备与执行

先编译并准备隔离运行时。见[构建与准备](roundtrip.md#前提与构建)。

在仓库根目录使用已安装[MCP 依赖](mcp.md#安装与游戏前提)的 Python 执行：

```sh
.tmp/mcp-venv/bin/python scripts/gui_suite.py --output .tmp/gui-suite-example
```

`--output` 必须尚不存在。默认使用 [gui_suite_smoke.json](../../tests/game/data/gui_suite_smoke.json)，当前用例和步骤以该清单为准。失败立即停止，不自动重试动作；保留现场证据后关闭本次拥有的进程。

专项清单通过 `--suite` 指定，例如：

```sh
.tmp/mcp-venv/bin/python scripts/gui_suite.py --suite tests/game/data/gui_suite_selection_upgrades.json --output .tmp/gui-selection-upgrades
```

按改动范围选用清单。具体用例、场景和步骤以 JSON 为准。

| 范围 | 入口 |
| --- | --- |
| 连续动作、同局续接和战斗界面 | [gui_suite_v0_111_bootstrap.json](../../tests/game/data/gui_suite_v0_111_bootstrap.json) |
| 战斗效果及后续选牌 | [gui_suite_v0_111_combat.json](../../tests/game/data/gui_suite_v0_111_combat.json)及[出牌验证](card-play.md#范围与验证) |
| 战后奖励、地图和遗物附魔 | [gui_suite_v0_111_navigation.json](../../tests/game/data/gui_suite_v0_111_navigation.json)及[地图验证](map-inspection.md#调用与验证) |
| 建筑师与结算 | [结算验证](run-ending.md#验证入口) |
| 其他专项 | [接口索引](README.md)下各专题的验证入口，或[完整清单目录](../../tests/game/data/) |

套件用独立 IPC 和测试存档运行。同次启动的不同测试局共享测试进度及进程缓存。结算解锁及 `--check-*` 检查需要单独启动 [隔离实例](roundtrip.md#启动与验证)。

## 清单与同局步骤

清单格式示例：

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

每个顶层用例配置场景并创建一次新局；步骤连续执行，不重建或重置状态。各步骤默认新连 MCP 并先取得自己的许可。编排器核对同局步骤的 PID、会话及局身份，下一用例须有新的局身份。

- `scenarios` 使用[场景白名单](../../tests/game/data/test_scenarios.json)，对应 `run_roundtrip.py --<名称>-scenario`；`ending` 拒绝用于复用套件。
- 用例名唯一，不能为保留名 `game`；每例步骤名也须唯一。用例和步骤名只接受字母、数字、下划线及连字符。
- `verifier` 和允许的场景组合由 [suite.py 的 SUPPORTED_VERIFIERS 与 load_cases](../../tests/game/suite.py)校验；不能仅把旧脚本写进清单就认定支持进程复用。
- `args` 只接受 `[]` 或 `["--scenario", "场景名"]`；`--scenario` 是验证器的断言分支，须配合对应夹具。报告和 IPC 路径由套件管理；成功步骤必须产生非空 JSON 证据。

修改场景或验证器时，核对上述注册表、清单及测试。

## 生命周期与证据

套件通过 `STS2_AGENT_TEST_MODE=1` 与 `STS2_AGENT_TEST_SUITE=1` 双重门控提供仅文件 IPC 可用的 `configure_test_run`、`reset_test_run`、`get_test_session`。前两项需要最新状态令牌，配置只允许在没有对局的主菜单执行。

局间使用原生 `NGame.ReturnToMainMenu`／`RunManager.CleanUp`，等待夹具任务结束、释放引用并移除专用补丁。测试准备结束及退出本局前，等待普通／快速消耗特效自行退场，以完成持有卡牌节点的延迟回收。重复归还池节点的原生错误会令套件失败。无法确认清理完成时将进程标为不可复用并关闭；不直接重写玩家状态伪造新局。这不是正常游玩的“放弃对局”工具。

| 输出 | 内容 |
| --- | --- |
| `report.json` | 总结果、PID／会话、局身份、耗时及本次测试 Mod 的 SHA-256 |
| `suite.json` | 本次采用的清单副本 |
| `game/` | 自有进程的 IPC、完整日志与测试存档 |
| `<用例>/<步骤>/` | `verifier.log`、`evidence.json`、配置、截图及该步骤游戏日志 |

每次使用新目录，保留启动及执行失败的日志。套件关闭自有游戏进程，验证器超时时清理其进程组。设计与早期运行证据见[套件验证记录](../research/2026-11-01-gui-suite.md)。

## 显示与故障夹具

显示／悬停、顶栏、候选按钮与眼睛、商店焦点、奖励滚动、媒体故障等扰动仅在测试模式与套件双重门控下开放。夹具在 finally 或局间重置恢复 UI、引用和故障状态；其证据用于核对注入条件下的响应，自然游玩覆盖以对应验证记录注明的场景为准。

- [top_bar_views](../../tests/game/data/gui_suite_top_bar_views.json) 核对覆盖页、选择、换幕和弹窗下的实际顶栏，以及隐藏／透明／离屏和数字来源，见[顶栏核验](../research/2026-11-02-top-bar-visibility.md)。
- [browsable_content](../../tests/game/data/gui_suite_browsable_content.json) 核对完整列表、画外奖励定位、滚动、透明和容器裁剪边界，见[浏览审查](../research/2026-11-02-browsable-content-audit.md)。
- 当前基线禁用 View Run；历史页夹具构造隔离记录、实例化原生 NRunHistory 并验证读取与返回。verify_run_result_observation 的 history 场景复用该夹具，死亡和完整胜利解锁仍独立启动，见[结算验证](../research/2026-11-03-result-observation-implementation.md)。
- native_responses 核对文件媒体默认值、显式无图、取图失败的执行事实及 UI 变化后的错误；display_readers 核对静态展示与悬停入口分离。

架构组合的基线、验证范围与完整公开返回见[验收记录](../research/2026-11-04-refactor-stage-7.md)及[JSON 样例](../research/2026-11-04-refactor-contract-examples/README.md)。
