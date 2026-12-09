# 在正常游戏中安装与运行

本指南说明如何将 Mod 安装到 Steam 正式版《杀戮尖塔 2》（支持 Linux 与 Windows x64），并验证通信是否连通。隔离测试实例的搭建见[构建与隔离实例](roundtrip.md)，版本要求见[项目 README](../../README.md#当前版本与前提)。

## 安装文件

先按[构建指南](roundtrip.md#前提与构建)配置本机路径并构建 Mod。**退出游戏后**，把同一次构建生成的 `Sts2Agent.dll` 和 `Sts2Agent.json` 复制到游戏目录的 `mods/Sts2Agent/` 下。

Linux（在仓库根目录、已加载 `.env` 的终端中执行）：

```sh
mkdir -p "${Sts2Dir:?请先配置并加载 .env}/mods/Sts2Agent"
cp src/Sts2Agent/bin/Debug/net9.0/Sts2Agent.dll src/Sts2Agent/bin/Debug/net9.0/Sts2Agent.json "${Sts2Dir:?请先配置并加载 .env}/mods/Sts2Agent/"
```

Windows PowerShell（在仓库根目录、已设置 `$env:Sts2Dir` 的终端中执行）：

```powershell
$modDir = Join-Path $env:Sts2Dir 'mods\Sts2Agent'
New-Item -ItemType Directory -Path $modDir -Force | Out-Null
Copy-Item -LiteralPath 'src\Sts2Agent\bin\Debug\net9.0\Sts2Agent.dll',
    'src\Sts2Agent\bin\Debug\net9.0\Sts2Agent.json' -Destination $modDir
```

**依赖项 RitsuLib**：如果已经在 Steam 创意工坊订阅了兼容版本的 RitsuLib，直接沿用即可。手工安装时，将完整发布包解压到 `<游戏安装目录>/mods/STS2-RitsuLib/`，保留 `shared/`、`compat/`、`assets.zip` 等全部内容。

## 配置通信目录并启动游戏

Mod 通过环境变量 `STS2_AGENT_IPC_DIR` 确定本地文件通信目录。未设置该变量时，Mod 会正常加载但不会开启通信入口。

- **Linux**：在 Steam 中右键游戏 → “属性 → 通用 → 启动选项”，填入以下内容（把路径替换为本机绝对路径，保留 `%command%` 和已有参数，详见 [Steam 启动选项说明](https://help.steampowered.com/en/faqs/view/145A-FE54-F37B-278A)）：

  ```text
  env STS2_AGENT_IPC_DIR="/absolute/path/to/sts2_agent/.tmp/live/ipc" %command%
  ```

- **Windows**：在仓库根目录的 PowerShell 中写入当前用户的环境变量，然后**完全退出并重新启动 Steam** 让游戏继承变量（若日志仍提示变量未设置，注销 Windows 重新登录）：

  ```powershell
  $ipcDir = Join-Path (Get-Location).Path '.tmp\live\ipc'
  [Environment]::SetEnvironmentVariable('STS2_AGENT_IPC_DIR', $ipcDir, 'User')
  ```

启动游戏，在游戏内 Mod 界面启用 **RitsuLib** 和 **`STS2 Agent Roundtrip Spike`**，按提示重启游戏。

## 检查连接

游戏启动后，在仓库根目录运行一条只读请求（Windows 将 `python3` 换为 `python`）：

```sh
python3 scripts/roundtrip_client.py --ipc-dir .tmp/live/ipc get_state
```

连通时会返回当前画面的 JSON，例如主菜单下包含 `"scene": "main_menu"`。加 `--raw` 可查看包含 `snapshot_id` 和 `schema_version` 的原始协议响应。字段含义见[基础观察](observation.md)。

接下来按[MCP 接入指南](mcp.md#安装与游戏前提)配置 agent 客户端，确保 MCP 的 `--ipc-dir` 指向同一个通信目录。

## 更新与排错

- **更新**：Mod 更新后需退出游戏、重新复制 DLL 和清单再启动；Python 代码或配置更新后，重连 MCP 客户端即可。Mod 与 Python 侧应保持同批版本配套更新。
- **读取超时**：依次检查游戏是否在运行、Mod 是否已启用、双方通信目录是否一致以及目录权限。查看游戏日志：
  - 看到 `[Sts2Agent] Main-thread pump attached.` 说明通信已启动；
  - 看到 `STS2_AGENT_IPC_DIR is unset, bridge disabled.` 说明游戏进程没有继承到环境变量。
- **字段校验报错或与文档不符**：用 `get_state --raw` 检查 `schema_version`，并核对游戏日志中的 Mod 版本与[兼容基线](../../README.md#当前版本与前提)。
- **动作超时**：动作可能仍在游戏内继续执行，不要自动重试；先调用 `get_observation` 确认实际状态。详见[错误与恢复指引](mcp.md#错误与恢复指引)。
