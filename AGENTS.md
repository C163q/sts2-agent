# 项目协作约定

本项目通过 Mod 和工具接口，让 LLM 自主游玩《杀戮尖塔 2》。项目定位、用户能力与兼容基线见 [README.md](README.md)。

## 阅读入口

- 按[开发与接口文档索引](docs/development/README.md)选择专题。修改代码前读[代码结构与验证](docs/development/architecture.md)。
- 编写或修改文档前，阅读并遵循[文档规范](docs/documentation.md)和[项目文档专项约定](docs/README.md)。

## 开发流程

1. 对照当前代码、文档与目标版本的上游资料核实需求。
2. 构建或验证前，按[构建指南](docs/development/roundtrip.md#前提与构建)准备依赖并配置本机路径。正常游玩按[安装指南](docs/development/live-game.md)，游戏验证使用[独立实例](docs/development/roundtrip.md#启动与验证)或 [Linux 图形套件](docs/development/gui-testing.md)。
3. 保持变更小而可验证，检查职责边界和重复逻辑。发现重构需求时说明依据和范围。
4. 选择[无需游戏的检查](docs/development/architecture.md#无需游戏的验证)和适用的[游戏内验证](docs/development/architecture.md#游戏内验证)。改动游戏 API 或生命周期时，验证游戏内加载及受影响的行为。同步相关持续维护文档。

## 实现约束

- 调用游戏、Godot、BaseLib 或 RitsuLib API 前，在目标版本的程序集、随附文档或上游源码中核对入口和行为。
- 游戏状态读取、动作执行与 LLM 调用保持职责分离。涉及 Godot 对象和游戏流程的操作须遵循游戏线程与生命周期要求；不得因外部请求阻塞游戏线程。
- 执行动作优先复用游戏现有的动作流程，不以直接改写状态替代正常游玩；核对动作合法性及状态是否仍然有效。
- 游戏观察遵循 [可见信息边界](docs/observation.md)，基础观察以当前静态画面为准，未展开的手牌效果由后续专门查看调用提供。
- 游戏安装路径应可配置。游戏程序集、资源、反编译产物、个人存档和密钥不纳入 Git；调研时记录版本及证据位置。
- 代码注释使用英文，项目文档使用中文。优先用清晰的命名表达意图；注释解释必要的原因、约束和取舍。
- [用户后续待办](docs/development/TODO.md)仅按用户明确要求维护和执行；调研建议、自行发现的问题及当前任务进度记入所属任务文档。

## 交付与提交

- 说明变更内容、验证结果和未验证范围。
- 完成独立变更并验证后，自行提交并合入 `main`，清理已合并的临时分支；提交范围限于本次任务，遵循 Conventional Commits，描述使用英文。
