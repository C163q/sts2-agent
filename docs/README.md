# 项目文档入口与专项约定

本文说明项目文档分工及游戏资料的核对要求。通用写法见[文档规范](documentation.md)。

## 文档入口与职责

| 位置 | 职责 |
| --- | --- |
| [项目 README](../README.md) | 面向用户说明项目定位、当前能力、使用入口和必要前提 |
| [开发流程与协作约定](../AGENTS.md) | 开发阅读入口、实施与交付要求，详细操作通过链接引用 |
| [文档规范](documentation.md) | 可跨项目复用的文档编写与维护规则 |
| [开发与接口文档](development/README.md) | 持续维护构建、配置、Mod 加载、工具协议、错误语义及开发验证流程 |
| [可见信息边界](observation.md) | 游戏观察的信息范围与取舍原则 |
| `docs/research/` | 仍有效的调研、审阅与验证记录 |
| `docs/superpowers/` | 仍有效的设计规格与实施计划 |

任务结束后，现行规则同步到对应指南，阶段性文档及其附件移入本地 `docs/archive/`，详见[文档生命周期](documentation.md#文档的生命周期)。自动验证使用的固定数据归入 `tests/data/`。

当前兼容版本统一见[项目 README](../README.md#当前版本与前提)。任务记录注明各自的核对版本。

修改 [Mod 清单](../src/Sts2Agent/Sts2Agent.json)的 `version` 或 [MCP 服务入口](../src/sts2_mcp/mcp_server.py)的 `SERVER_VERSION` 时，同步更新项目 README 的版本表。[版本检查](../tests/python/test_readme_versions.py)会核对这两项。文件协议 `schema_version` 定义见 [GameObservation.cs](../src/Sts2Agent/Observation/GameObservation.cs)。

## 游戏与上游资料

- 涉及游戏 API、Mod 加载、Godot 或社区库兼容性的结论，记录核对日期、游戏版本与分支、相关依赖版本或提交，以及可定位的证据。
- 本地证据标明相对于游戏安装目录的文件路径及必要的类型或成员名；上游证据链接作者维护的文档或源码，依赖具体实现时尽量固定到版本或提交。
- 说明接口所属层次及适用范围：游戏加载入口与内部接口、Godot API、社区库扩展、本项目对外工具接口；稳定性承诺须有上游依据。
- 本机安装位置作为示例，实际路径通过配置提供。游戏程序集、资源、反编译产物、个人存档和密钥留在仓库外，文档引用必要的路径与标识。
- 游戏或依赖更新时，重新核对受影响结论。阶段性调研保留原始基线，新的当前结论写入持续维护文档或新的调研记录。
