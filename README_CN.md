# xiangsu-cli-research

[English](README.md) | [简体中文](README_CN.md)

这是一个独立、非官方的研究型 CLI，用于检查和谨慎修改由像塑创建的工程文件。

公开版本仅离线处理用户提供的工程目录，不包含像塑软件、官方工程、专有素材、
应用生成代码、访问凭证、运行时桥接插件或内部 SDK 探测工具。

## 研究目标

本项目的长期目标，是探索 AI 智能体和其他自动化工具能否将自然语言提示词转化为
一批可继续编辑的抖音特效工程。

例如，自动化流程可以接收一段描述人脸特效的提示词，识别所需组件和参数，创建或
修改对应的可视化编程图，验证工程结构，并生成多个版本供创作者审核。自动化工具的
定位是加速重复性的特效制作工作，最终检查、测试、素材权利确认和发布仍应由创作者
负责。

当前仓库属于早期互操作性研究，并不是完整可用的“提示词生成特效”生产系统。

## 研究结果

本次研究形成了一套可用的离线工具，并进一步明确了当前能够可靠自动化的范围。

### 已实现或基本实现

- 发现、检查、验证、备份和比较工程文件。
- 读取可视化编程图中的节点、端口、连线、变量和组件属性。
- 在默认试运行和自动备份保护下，执行范围明确的图结构与属性修改。
- 修改许多现有人脸特效参数，包括妆容、美型、美颜及相关组件设置。
- 建立可重复的检查流程，判断工程文件修改是否被保留。

因此，现有的人脸特效已经可以较可靠地进行检查和参数修改，但每次修改结果仍需在
编辑器和手机端进行测试。

### 尚未成功

- 根据提示词可靠生成完整的互动小游戏。
- 让复杂可视化编程逻辑在编辑器预览和手机运行时中保持一致。
- 在无需人工修正的情况下，完整自动化游戏状态、物理、计分、多次机会和结算逻辑。

研究过程中制作了一个足球小游戏实验工程。它完成了工程文件和图结构修改阶段，但
运行时行为始终不够稳定。因此，该实验被视为未成功的原型和工程经验来源，而不是
本项目已经支持的功能。

总体而言，参数驱动的人脸特效是目前较实际的自动化方向。复杂互动特效仍需要更深入
的行为验证和更可靠的制作接口，才能实现可信赖的提示词批量生产。

## 功能范围

- 检查、验证、备份和比较用户拥有的工程目录。
- 汇总实体、组件、可视化图节点、端口、连线和执行流程。
- 通过默认试运行和备份机制，谨慎执行范围明确的图结构修改。
- 记录互操作性研究中的观察结果和失败经验。

## 安装

```bash
cd agent-harness
python -m venv .venv
. .venv/bin/activate
pip install -e .[dev]
cli-anything-xiangsu --help
```

## 使用示例

```bash
cli-anything-xiangsu --json project validate /path/to/your/project
cli-anything-xiangsu --json project diff before after
cli-anything-xiangsu --json graph summary /path/to/your/project
cli-anything-xiangsu --json graph trace /path/to/your/project "Video Record"
cli-anything-xiangsu --json graph set-port /path/to/your/project NODE PORT 0.8
```

支持的图结构修改默认只进行试运行。仅应在已备份且由你拥有或获准修改的工程上使用
`--apply`。

## 与 CLI-Anything 的关系

本项目独立开发，其 CLI harness 方法和工程结构受
[HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything) 启发。
它不是 CLI-Anything 的官方项目，也未获得 HKUDS 的背书。

CLI-Anything 使用 Apache-2.0 许可证。本项目同样使用 Apache-2.0，详情请参阅
[NOTICE](NOTICE) 和 [LICENSE](LICENSE)。

## 法律与伦理声明

本项目是独立、非官方的教育与互操作性研究项目，与字节跳动、抖音、像塑或 HKUDS
不存在隶属、授权或背书关系。产品名称仅用于说明兼容目标。

请仅处理你拥有或获准检查的工程和数据。使用者有责任遵守适用法律、软件许可证和
平台条款。使用前请阅读 [LEGAL.md](LEGAL.md)。

## 公开版本排除内容

本仓库有意排除了：

- 官方或第三方特效工程及媒体素材。
- 应用程序二进制文件、SDK 文件、缓存、日志和账号信息。
- 应用生成代码和手机预览包。
- 运行时桥接插件和内部 SDK 探测实验。
- 从官方实例衍生的工程专用配方。

## 许可证

本项目使用 Apache License 2.0，详情请参阅 [LICENSE](LICENSE) 和
[NOTICE](NOTICE)。
