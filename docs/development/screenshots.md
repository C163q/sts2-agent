# 可选截图工具（`capture_screenshot`）

`capture_screenshot` 用于把调用时刻的游戏视口保存为本地 PNG 文件，方便人工核对画面与 JSON 观察是否一致。该工具**默认关闭**，需在配置文件中显式启用后才会出现在 MCP 工具目录里。

## 启用配置

在仓库根目录复制示例配置并按需编辑（`mcp-config.json` 已被 Git 忽略）：

```sh
cp mcp-config.json.example mcp-config.json
```

```json
{
  "screenshots": {
    "enabled": true,
    "directory": ".tmp/screenshots",
    "relative_to": "cwd"
  }
}
```

- MCP 启动时默认读取仓库根目录的 `mcp-config.json`，也可用 `--config /path/to/mcp-config.json` 指定其他文件。修改配置后需重启 MCP 连接生效。
- 启用时须填写 `directory`。绝对路径和以 `~` 开头的路径直接定位目录。相对路径默认以配置文件所在目录为基准（`"relative_to": "config"`）。
- 要保存到 Agent 工作区，在客户端的 stdio 设置中将 MCP 启动目录（`cwd`）设为该工作区，并在截图配置中使用 `"relative_to": "cwd"`。目录在 MCP 启动时确定，切换工作区后需从新目录重启连接。
- 首次保存时会创建目录。截图通过硬链接发布，请使用支持硬链接的文件系统，例如 Linux 常用文件系统或 Windows NTFS。
- 显式传入 `--config` 时，若文件缺失、JSON 损坏、含重复键或未知字段，MCP 会直接启动失败并把原因写到 stderr。

## 调用与返回

参数仅有一个可选的 `filename`（省略时自动生成 `UTC时间戳-随机后缀.png`）：

```json
{"filename": "01-before-play.png"}
```

成功返回保存后的绝对路径和像素尺寸（**不向模型返回图片内容或 base64**；需要视觉输入时由客户端自行读取该文件）：

```json
{
  "path": "/absolute/path/workspace/.tmp/screenshots/01-before-play.png",
  "width": 1280,
  "height": 720
}
```

- `filename` 限制：5–128 个字符，必须以小写 `.png` 结尾，不能包含路径分隔符、控制字符或 Windows 保留文件名。
- 绝不覆盖已有同名文件或符号链接（冲突时返回 `file_exists`）；保存过程先写临时文件再硬链接发布，失败不会留下半张损坏图片。

## 采样、限制与许可规则

- **采样范围**：在 Godot 渲染帧后截取游戏视口原始分辨率画面（保留当前游戏语言、悬停、遮挡和滚动状态）。游戏最小化或渲染暂停时可能超时；无头（headless）实例、空视口，或超过 **16,777,216 像素 / 32 MiB PNG** 上限时返回 `screenshot_unavailable`。
- **不参与也不破坏操作许可**：截图本身不生成新许可，也不支持 `preset`。若截图成功（或因文件已存在、目录无权限等已知本地落盘拒绝失败）且画面令牌与旧许可一致，原有的操作许可会继续保留；原生取图失败、令牌变化、超时或未知 I/O 错误会清除许可。
- **与前后调用的时间差**：推荐按 `get_observation` → `capture_screenshot` → 动作的顺序留档；两次调用间动画仍可能继续。选牌界面下截图不会自动切换“眼睛”视图。

| 错误码 | 处理方式 |
| --- | --- |
| `invalid_request` | 参数不合法按提示修改；工具未启用时开启 `screenshots.enabled` 并重启 MCP |
| `file_exists` | 换一个文件名或省略 `filename` |
| `screenshot_unavailable` | 确认运行的是图形窗口且分辨率未超限（不支持 headless） |
| `screenshot_save_failed` | 按提示检查目录、权限、路径长度、只读文件系统或磁盘空间；若标注 `outcome: "unknown"`，先检查目录里是否已生成文件再重试 |
| `timeout` / `transport_error` | 检查游戏与 IPC 连接，先看目录是否已有目标文件 |

## 代码与验证入口

- **代码**：[ViewportCapture.cs](../../src/Sts2Agent/Observation/ViewportCapture.cs)、[mcp_config.py](../../src/sts2_mcp/mcp_config.py)、[screenshot_tool.py](../../src/sts2_mcp/screenshot_tool.py)、[media.py](../../src/sts2_mcp/output/media.py)。
- **无需游戏的单测**：`.tmp/mcp-venv/bin/python -m unittest discover -s tests -t . -p test_screenshots.py`。
- **游戏内验证**：
  - 图形套件：`.tmp/mcp-venv/bin/python scripts/gui_suite.py --suite tests/game/data/gui_suite_screenshots.json --output .tmp/screenshot-check/gui`
  - 独立 headless / menu 验证：从新实例主菜单开始，headless 用 `python3 scripts/run_roundtrip.py --work-dir <独立目录>` 启动，`menu` 场景须额外加 `--windowed`；再通过 `STS2_AGENT_VERIFY_IPC_DIR="<独立目录>/ipc" .tmp/mcp-venv/bin/python -m tests.game.verifiers.verify_screenshots --scenario headless|menu --report <新报告路径>` 运行。
