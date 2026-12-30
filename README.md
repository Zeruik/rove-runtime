<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

# Robotics middleware for local simulation<br>面向本地仿真的机器人中间件

Rove connects the parts of a robotics simulation through messages. You can change how you display, record or replay data without rewriting the program that produces it.<br>
Rove 用消息连接机器人仿真的各个部分。想换一种方式显示、记录或回放数据，可以保留原来的数据源。

Start with ordinary subscriptions on one computer. No robot, ROS installation or background service is required for the first lesson.<br>
第一课只用一台电脑和普通订阅，无需机器人、ROS 环境或后台服务。

[English tutorial / 英文教程](docs/START.md) · [Chinese tutorial / 中文教程](docs/START.zh-CN.md) · [Version matrix / 版本矩阵](docs/ROOM-TRIAL-MATRIX.md)

## 1 · How a message travels / 一条消息怎样传递

Imagine a simulator that processes data in batches. A recorder needs to know which batch just finished. The two parts agree on a topic and a message type.<br>
假设仿真程序分批处理数据，记录程序想知道刚完成的是哪一批。双方先约定主题和消息类型。

- **Node / 节点** · A named unit of work. One node produces batch numbers and another records them. Both can run in one process.<br>
  节点是有名字、负责一项功能的单元。一个节点生成批次编号，另一个节点记录它们。两者可以在同一进程里运行。
- **Topic / 主题** · A named channel. Here the publisher and subscriber both use `/lab/batch`.<br>
  主题是有名字的数据通道。这里发布者和订阅者都使用 `/lab/batch`。
- **Message / 消息** · One typed item. This example carries a sequence number, a simulation timestamp and a batch number.<br>
  消息是一条有类型的数据。本例包含序号、仿真时间戳和批次编号。
- **Publish / 发布** · The source declares its topic with `advertise()` and sends each message with `publish()`.<br>
  数据源用 `advertise()` 声明主题，再用 `publish()` 逐条发送消息。
- **Subscribe / 订阅** · The recorder calls `subscribe()` before publication to create a bounded queue. It calls `take()` to read the next item.<br>
  记录节点在发布前用 `subscribe()` 建立容量有限的队列，再用 `take()` 取出下一条消息。

![The source publishes batch 1 and the recorder reads it / 数据源发布批次 1，记录节点从队列读取](brand/first-message.svg)

Why does message 2 carry batch 1? In the [batch example / 批次示例](examples/local_graph.cpp), batches start at 0 and message sequences start at 1. The source records batch 1 at 100 ms. The reader sees it at 101 ms on the same simulated clock.<br>
为什么第 2 条消息写着批次 1？示例中的批次从 0 开始，消息序号从 1 开始。在同一个仿真时钟上，数据源在第 100 毫秒记录批次 1，读者在第 101 毫秒才看到它。

**What does success mean? / 成功意味着什么？**<br>
In the [native C++ API / 原生 C++ 接口](include/rove/runtime.hpp), `accepted` means the runtime queued the message for active readers. It says nothing about whether a reader finished processing it. If a receipt is missing, treat the outcome as unknown and avoid automatic retries.<br>
在原生 C++ 接口中，`accepted` 表示运行时已将消息放入活跃读者的队列。读者是否处理完毕，需要另看回执。回执缺失时保留未知，不自动重试。

<details>
<summary>When a reader falls behind / 读者跟不上时</summary>

Choose a queue depth and an overflow policy for each subscription. A full `Overflow::reject` queue on an active reader blocks this publication for all readers. No queue receives a partial update.<br>
每个订阅可选择队列容量和溢出策略。若某个活跃读者的 `Overflow::reject` 队列已满，这次发布会整体被拒绝，所有读者的队列均不更新。

With `Overflow::latest`, a full queue drops its oldest item to admit the new one. Check drop counts and sequence gaps. Reading history later cannot make a missed deadline count as timely delivery.<br>
使用 `Overflow::latest` 时，满队列会丢弃最早一条来接纳新消息。请检查丢弃计数和序号缺口。之后补读历史，仍不能把错过期限的消息算作及时交付。

[Queue tests / 队列实测](docs/QUEUES.md) · [Subscription lifecycle / 订阅生命周期](docs/ROOM-LIFECYCLE.md) · [Recovery / 恢复](docs/RESUME.md)

</details>

## 2 · How the parts fit together / 架构与分工

### Available in previews / 预览版可用

**Nodes and data flow / 节点与数据流** · The native runtime connects named nodes through typed topics. Nodes can be configured, active, paused or closed. A node can publish on one topic and subscribe to another.<br>
原生运行时通过有类型的主题连接具名节点。节点可以处于已配置、活跃、暂停或关闭状态。同一节点可以发布一个主题，同时订阅另一个主题。

**Delivery and observation / 交付与观测** · A recorder keeps observations for replay. A display can receive separate notifications. In runtime alpha.5, an optional display hint can be corrected when the next observation arrives. Predictions stay off by default and never enter the measurement archive.<br>
记录节点保存观测供回放，显示端可以单独接收通知。运行时 alpha.5 可在新观测到达后校正显示提示。预测默认关闭，预测值不会写入测量档案。

**Queries and tasks / 查询与任务** · Room SDK Preview 2 adds read-only statistics and cancellable jobs. A query asks for one answer. A job can report progress while it runs.<br>
Room SDK 预览 2 提供只读统计和可取消的任务。一次查询请求一个答案，长任务则能在运行中报告进度。

[Native SDK / 原生开发包](docs/SDK.md) · [Notifications / 通知](docs/NOTIFY.md) · [Room tools / 房间示例工具](docs/ROOM-KIT-2.md)

### Opt-in source experiments / 需单独启用的源码实验

These are separate local experiments. Ordinary subscriptions do not load them.<br>
以下各项为独立的本地实验，普通订阅不会加载它们。

- **[Capability / 能力](docs/CAPABILITY.md)** · Match a requested function to a declared version, data type and resource requirement. Selection alone runs no work.<br>
  根据声明的版本、数据类型和资源要求匹配所需功能。选中能力并不会执行任务。
- **[Composition and tasks / 动态组合与任务](docs/COMPOSITE.md)** · Group sources under one identity. A change in membership can invalidate work based on the old group.<br>
  将多个来源组合为一个逻辑节点。成员改变后，基于旧组合的任务结果可能失效。
- **[Result reuse / 结果复用](docs/DERIVED-RESULT.md)** · Readers can share a computed value when inputs and contracts match. Each reader still needs permission and a valid time window.<br>
  输入和契约一致时，读者可共享计算结果。每个读者仍须分别满足权限和有效期要求。
- **[Output checks / 输出核验](docs/MEAN-CONTRACT.md)** · Check a computed mean against its inputs. Missing evidence can leave the answer unknown.<br>
  用输入核对计算出的均值。证据不足时，结论可以是未知。
- **[Resources and energy / 资源与能源策略](docs/RESOURCE-POLICY.md)** · Simulated power, temperature and capacity inform a background budget while reserving foreground resources. This advice measures no real energy savings.<br>
  根据模拟供电、温度和容量给出后台预算建议，优先保留前台资源。实验未测量实际节能效果。

### Planned / 仅规划

**Compute provider / 计算提供方** · A provider would implement a declared capability on a compatible processor. The goal is to let applications request a function without choosing a machine. Hardware backends and remote scheduling still need separate validation.<br>
计算提供方将负责在兼容的处理器上实现已声明的能力。目标是让应用只请求功能，无需指定机器。硬件后端和远程调度仍需独立验证。

[Engineering roadmap / 工程路线](docs/MASTER-PLAN.md) · [Design decisions / 设计决策](docs/DECISIONS.md)

## 3 · Your first subscription / 第一次动手订阅

Use **Room SDK 1.0.0-preview.2** for this lesson. A C++ program publishes simulated temperature and humidity. A Python program subscribes to both types. This kit uses a local pipe and needs no ROS graph.<br>
本课使用 **Room SDK 1.0.0-preview.2**。C++ 程序发布模拟温湿度，Python 程序订阅这两类消息。两端通过本地管道通信，无需 ROS 节点图。

1. **[Download the source ZIP / 下载源码包](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2)** · Choose `rove-room-sdk-1.0.0-preview.2.zip`. Check the [SHA256 digest / 校验值](docs/START.md#sha256) before extracting into an empty folder.<br>
   选择上述文件名的 ZIP，核对 [SHA256 digest / 校验值](docs/START.zh-CN.md#sha256) 后解压到空目录。
2. **Set up your tools / 准备工具** · On [Windows guide / Windows 英文步骤](docs/START.md#windows) or [Linux guide / Linux 英文步骤](docs/START.md#linux), prepare Python 3.10+ with SQLite and a C++17 g++. Open a terminal in the folder containing `VERSION`.<br>
   按 [Windows guide / Windows 中文步骤](docs/START.zh-CN.md#windows) 或 [Linux guide / Linux 中文步骤](docs/START.zh-CN.md#linux) 准备带 SQLite 的 Python 3.10 或更新版本和支持 C++17 的 g++，在含 `VERSION` 的目录打开终端。
3. **Build and run / 编译运行** · Choose your platform below. Stop if compilation fails.<br>
   只执行对应平台的命令，编译失败时先停止。

**Windows PowerShell / Windows 命令行**

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

**Linux shell / Linux 终端**

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

**Read the output / 读懂输出** · Look for `complete` and 12 samples in six pairs. After the second pair, the period changes from 10 to 20 ms and the maximum sample age from 9 to 8 ms. Check each sample’s `event` for late data, even when the run completes.<br>
找到 `complete` 和六组共 12 条样本。第二组之后，周期从 10 毫秒变为 20 毫秒，样本有效期从 9 毫秒变为 8 毫秒。即使运行完成，也要逐条看 `event` 判断有无迟到。

The ordinary run writes no history. For the next exercise, use `--history` and save the session ID and pin separately. Use `inspect` to read a closed session. With `restore`, only the settings carry into a new run.<br>
普通运行不写历史。下一步可用 `--history` 留档，另存会话编号和摘要。用 `inspect` 只读已关闭的会话。用 `restore` 启动新会话时，只沿用旧设置。

[Hashes and recovery / 校验与恢复](docs/START.md#sha256) · [Chinese instructions / 中文操作步骤](docs/START.zh-CN.md#sha256) · [C++ example / C++ 示例](examples/room.cpp)

## 4 · Versions and rollback / 版本与回退

| Package / 软件包 | What to use it for / 适用范围 |
|---|---|
| [Room SDK / 房间开发包](docs/ROOM-TRIAL-MATRIX.md) | Preview 1 and 2 read each other’s tested histories. Keep separate folders.<br>预览 1 和 2 可互读已测历史，两版分目录保留。 |
| [Observation SDK / 观测开发包](docs/ROOM-SDK.md) | Separate Preview 2 with optional receipts and a read-only MCP client for progress queries.<br>独立的预览 2，可选回执和查询进度的只读 MCP 客户端。 |
| [Runtime / 运行时 0.1.0-alpha.5](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.5) | Published Windows and Linux preview with local recording and replay.<br>已发布的 Windows 和 Linux 预览版，支持本地记录与回放。 |
| [Development / 开发版 0.1.0-alpha.6](docs/SUPERVISOR.md) | Release held. The D6 display test met 0 of 68 strict expiry deadlines.<br>暂缓发布。D6 显示测试中，68 次清空均错过严格期限。 |

**Before upgrading / 升级前** · These previews are unsigned. Check the selected asset against its published digest. Close writers and back up data and pins outside the install folder. Test on a copy. To roll back, reopen the previous folder. To uninstall a portable kit, remove only that kit after backup.<br>
这些预览包未签名。请核对所选资产的发布摘要，关闭写入端，在安装目录外备份数据和摘要。用副本验证升级。回退时重新打开旧目录。卸载便携包前先备份，再仅移除该包。

[Runtime installation / 运行时安装](https://github.com/Zeruik/rove-runtime/blob/v0.1.0-alpha.5/docs/INSTALL.md) · [Storage recovery / 存储恢复](setup/MANAGER.md) · [All releases / 历史版本](https://github.com/Zeruik/rove-runtime/releases)

## 5 · Using ROS alongside Rove / 与 ROS 配合使用

Keep your ROS workspace separate. The native examples above use synthetic data without ROS or hardware control. The tests below use adapters in isolated environments. No ROS runtime comes with the starter kit.<br>
请保留独立的 ROS 工作区。上面的原生示例只用合成数据，无需 ROS，也不控制硬件。以下测试在隔离环境使用适配器，入门包不附带 ROS 运行时。

| Interface / 接口 | Verified scope and gaps / 实测与缺口 |
|---|---|
| [ROS 1 Noetic lab / 旧版隔离实验](docs/NOETIC.md) | Temperature, RelativeHumidity, Trigger and Empty in separate tests. Publishers rewrite sequence numbers. Noetic is end-of-life.<br>分别测过温度、相对湿度、触发及空服务。发布者会重写序号。该版已停止维护。 |
| [ROS 2 Humble and Jazzy tests / 两版实测](docs/ROOM-TRIAL-MATRIX.md) | Historical temperature and humidity echo. Separate tests cover Trigger, selected parameters, lifecycle and QoS. Jazzy also has an IMU test.<br>温湿度历史回环。另测过触发服务、部分参数、生命周期及服务质量策略。Jazzy 另有惯性测量单元测试。 |
| [Action and plugins / 动作与插件](docs/ROOM-ROS-ACTION.md) | No suitable installed Action type in the lab. Native plugin ABI, automatic discovery across machines and transparent replacement remain unverified.<br>实验环境缺少合适的动作类型。原生插件二进制兼容、跨机自动发现和透明替换均未验证。 |

Each of the three [historical loopbacks / 历史回环](docs/ROOM-NODES.md) returned six temperatures and three humidity readings, one message at a time. All nine original subscriber visibility times remain unknown. This is a separate fixture from the 12-sample lesson.<br>
三个版本均以单条在途方式回传 6 条温度、3 条湿度。原订阅者何时看到这 9 条数据仍然未知。这组历史记录与入门课的 12 条样本分开验证。

[Full compatibility matrix / 完整兼容矩阵](docs/COMPATIBILITY.md) · [Parity criteria / 持平标准](docs/PARITY-GATES.md)

## 6 · Results and limits / 实测结果与局限

- **[Starter checks / 入门验证](evidence/room-trial-native.jsonl)** · Native Windows and Ubuntu runners compiled both Room kits with preinstalled tools. Both rejected wrong pins and preserved the original archives.<br>
  原生 Windows 和 Ubuntu 运行器使用预装工具编译了两版 Room 开发包。两端均拒绝错误摘要并保留原档。
- **[Prediction costs / 预测成本](docs/DISPLAY-ACCEPTANCE.md)** · In one fixed trace, ordinary delivery and holding the last value each used 1,840 application bytes. Velocity hints used 2,128 bytes and missed a step by 2 °C.<br>
  在同一条固定轨迹中，普通交付和保持上一值各用 1,840 字节应用数据。恒速提示用了 2,128 字节，阶跃时误差为 2 °C。
- **[Performance / 性能](docs/RESULTS.md)** · In-process delivery and pipe round trips measure different amounts of work. The [Jazzy comparison / Jazzy 对照](docs/PAIRED.md) covers a narrow dispatch case. These results establish no overall speed advantage or hard real-time guarantee.<br>
  进程内交付与管道完整往返的计时范围不同。Jazzy 对照仅覆盖有限分发场景，无法证明整体更快或具备硬实时保证。

<details>
<summary>Replay, source and earlier experiments / 回放、源码与历史实验</summary>

![Offline replay of a synthetic greenhouse trace in alpha.2 / alpha.2 离线回放合成温室记录](docs/images/replay-en.png)

The alpha.2 screenshot shows sample 112 at 24.28 °C. Open `site/index.html` locally to review a recording. Keep history separate from live observations.<br>
这张 alpha.2 截图中，第 112 条样本为 24.28 °C。本地打开 `site/index.html` 可查看记录。请将历史与当前观测分开。

[Build from source / 源码构建](docs/INSTALL.md) · [Wire format / 消息格式](docs/PROTOCOL.md) · [Raw trials / 原始试验](evidence/trials.jsonl)

[Recording SDK / 录制开发包](docs/LOCAL-SDK.md) · [Archive windows / 分段读档](docs/HISTORY-SCAN.md) · [Restart tests / 重启验证](docs/ROOM-RESTART.md)

[Hint failures / 提示失败记录](docs/PPC-RESULTS.md) · [Budget limits / 预算限制](docs/PPC4-RESULTS.md) · [Earlier guide and commands / 旧版指南与命令](https://github.com/Zeruik/rove-runtime/blob/67455c62332c5f7140f91cb61dd4eb636a96497c/README.md)

</details>

## 7 · License and contact / 许可与联系

An independent project by **TechABJ**. Original code uses the [MIT license / MIT 许可证](LICENSE). Third-party notices retain their original attribution.<br>
**TechABJ** 的个人独立项目。原创代码采用 MIT 许可，第三方声明保留原署名。

Rove Runtime has no affiliation with ÉTS Capra’s Rove robot or Path Robotics’ Rove system.<br>
Rove Runtime 与 ÉTS Capra 的 Rove 机器人及 Path Robotics 的 Rove 系统均无隶属关系。

[Contact / 联系 TechABJ](mailto:zeruik@qq.com) · [Notices / 声明](NOTICE) · [Dependencies / 依赖审查](docs/DEPENDENCIES.md) · [SBOM / 软件物料清单](SBOM.cdx.json)

[Security / 安全](docs/SECURITY.md) · [Contribute / 参与贡献](CONTRIBUTING.md) · [Changelog / 更新日志](CHANGELOG.md) · [Brand / 品牌](docs/BRAND.md) · [Chinese reference / 中文详解](README.zh-CN.md)
