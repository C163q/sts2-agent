# 在正常游戏中加载 Mod 并读取状态

适用于 Linux 和 Windows 的 Steam 游戏。支持的版本见[项目 README](../../README.md#当前版本与前提)，隔离测试见[往返验证指南](roundtrip.md)。

## 安装文件

按[构建指南](roundtrip.md#前提与构建)配置路径并生成产物。退出游戏后，在 Linux 仓库根目录执行以下两条命令。

```sh
mkdir -p "${Sts2Dir:?请先配置并加载 .env}/mods/Sts2Agent"
```

```sh
cp src/Sts2Agent/bin/Debug/net9.0/Sts2Agent.dll src/Sts2Agent/bin/Debug/net9.0/Sts2Agent.json "${Sts2Dir:?请先配置并加载 .env}/mods/Sts2Agent/"
```

在 Windows 仓库根目录的 PowerShell 中执行。

```powershell
$modDir = Join-Path $env:Sts2Dir 'mods\Sts2Agent'
New-Item -ItemType Directory -Path $modDir -Force | Out-Null
Copy-Item -LiteralPath 'src\Sts2Agent\bin\Debug\net9.0\Sts2Agent.dll',
    'src\Sts2Agent\bin\Debug\net9.0\Sts2Agent.json' -Destination $modDir
```

复制同一次构建的 DLL 和清单。已有兼容的创意工坊 RitsuLib 时沿用该安装。

手工安装依赖时，按[构建指南](roundtrip.md#前提与构建)获取完整发布包，将整个解压目录放入 `<游戏安装目录>/mods/STS2-RitsuLib/`，保留 `shared/`、`compat/`、`assets.zip` 等全部内容。

## Steam 启动配置

Linux 在游戏“属性 → 通用 → 启动选项”中设置通信目录，把示例路径替换为实际绝对路径。

```text
env STS2_AGENT_IPC_DIR="/absolute/path/to/sts2_agent/.tmp/live/ipc" %command%
```

保留 `%command%` 和已有启动设置。修改后完整重启游戏。见 [Steam 启动选项说明](https://help.steampowered.com/en/faqs/view/145A-FE54-F37B-278A)。

Windows 使用当前用户的环境变量。以下示例从仓库根目录运行，将通信目录设为仓库内的 `.tmp/live/ipc`。

```powershell
$ipcDir = Join-Path (Get-Location).Path '.tmp\live\ipc'
[Environment]::SetEnvironmentVariable('STS2_AGENT_IPC_DIR', $ipcDir, 'User')
```

完全退出 Steam 后，从开始菜单重新启动 Steam，使游戏继承该变量。如果日志仍显示变量未设置，注销 Windows 后重新登录。

启动游戏，在 Mod 界面启用 RitsuLib 和 `STS2 Agent Roundtrip Spike`，按提示重启。

## 检查连接

在仓库根目录执行只读请求。Windows 将命令中的 `python3` 换成 `python`。命令使用上方示例的通信目录。

```sh
python3 scripts/roundtrip_client.py --ipc-dir .tmp/live/ipc get_state
```

成功时返回当前画面的 JSON，例如在主菜单返回 `scene: "main_menu"`。加 `--raw` 可查看原始响应。字段见[基础观察](observation.md)。

配置 agent 客户端时，MCP 的 `--ipc-dir` 使用同一个通信目录。见[MCP 安装与接入](mcp.md#安装与游戏前提)。

## 更新与排错

- 更新 Mod 时退出游戏，替换 DLL 和清单后重新启动。更新 Python 服务或配置后重连 MCP 客户端。
- 读取超时时核对游戏进程、Mod 启用状态、通信目录和权限。日志中 `[Sts2Agent] Main-thread pump attached.` 表示 Mod 已启动通信，`STS2_AGENT_IPC_DIR is unset, bridge disabled.` 表示游戏未继承变量。
- 字段与预期不符时检查游戏启动日志、安装清单和 `get_state --raw` 中的 `schema_version`。见[文件协议版本](observation.md#读取和控制信息)及[兼容版本](../../README.md#当前版本与前提)。
- 动作超时后先读取当前状态，再决定下一步。见[MCP 错误与恢复指引](mcp.md#错误与恢复指引)。
