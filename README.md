<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

# Rove Runtime · Robotics middleware<br>面向机器人仿真的中间件

**Which observations and computed results can a reader still use?**<br>
**此时此刻，读者还能用哪些观测和计算结果？**

Rove delivers and records observations in local robotics simulations. Its experimental C++ interfaces let you check a result against the reader’s needs, the available capabilities and the versions of its inputs.<br>
Rove 为本地机器人仿真提供观测交付和记录。实验性 C++ 接口进一步结合读者需求、可用能力和输入版本，判断一份结果是否仍然适用。

**Coming from ROS? / 从 ROS 开始了解 Rove？** [Lesson 1 · Read a software batch / 第一课 · 试读软件批次](docs/FIRST-BATCH.md)<br>
The same batch arrives 8 ms after capture. Change one reader requirement and see why it can be too old for one reader and usable for another. The recording stays identical. This lesson runs from the repository source.<br>
同一条批次消息在采集后 8 毫秒到达。只改读者的一项需求，看看为什么一位读者认为已过期，另一位仍可使用。原始记录完全相同。请从仓库源码运行本课。

[Lesson 2 · Native results / 第二课 · 原生结果](docs/FIRST-RESULT.md) · [Starter kit / 入门包](docs/START.md) · [Chinese guide / 中文指南](docs/START.zh-CN.md) · [Versions / 版本矩阵](docs/ROOM-TRIAL-MATRIX.md)

## 1 · Rove's native concepts / Rove 原生概念

Rove separates the data that was observed from the conditions under which a reader may use it. The five responsibilities below form the conceptual architecture; released preview interfaces, separately validated experiments and planned integration are explicitly distinguished. Ordinary message transport remains the reliable baseline.<br>
Rove 将已经观测到的数据与读者使用数据的条件分开。下面五项职责构成框架的概念架构，明确区分已发布预览、独立验证的实验与未来整合规划。普通消息传输仍是可靠的基础路径。

**Observation → Demand → Capability & resources → Task & result → Correction or fallback**<br>
**观测 → 需求 → 能力与资源判断 → 任务与结果 → 校正或回落**

The native teaching example below adds capability, result and contract checks to ordinary delivery; notification, composition and energy experiments remain separate.<br>
下方原生教学示例在普通交付的基础上串联能力、结果与契约核验；通知、组合和能源实验尚各自独立。

1. **Observation · preview / 观测 · 已发布预览** · Keep the original value, source, sequence and capture time. A new sequence means a new observation even if the value repeats. History records the past. A computed value stays separate from the source observation.<br>
   保留原值、来源、序号和采集时间。即使数值相同，新序号也代表新观测。历史只记录过去。计算结果与原始观测分开保存。
2. **Demand · preview and lab / 需求 · 预览与实验** · A display can specify the field, freshness window and byte budget through [RDN1 notifications / RDN1 通知](docs/RFC-004.md). Separately, lesson 2 declares which result each reader needs, when access ends and whether history is allowed.<br>
   显示端可通过 RDN1 指定字段、时效和字节预算。第二课另行声明每位读者要什么结果、何时到期，以及能否查看历史。
3. **Capability and resources · lab / 能力与资源 · 实验** · The [directory / 能力目录](docs/CAPABILITY.md) checks the interface version, units, permission, deadline and capacity left after a foreground reserve. A 63 KiB budget fails. A separate 64 KiB request qualifies. These are declared limits.<br>
   能力目录核对接口版本、单位、授权、期限，以及预留前台资源后剩余的容量。63 KiB 的预算不足，另一次明确允许 64 KiB 的请求才符合条件。这是模拟声明的限额。
4. **Task and result · lab / 任务与结果 · 实验** · A task is a request to compute something. An attempt may end without a result. A [committed result / 已提交结果](docs/DERIVED-RESULT.md) records its input versions and expiry. Readers can reuse the calculation while retaining separate permissions. The [contract check / 契约核验](docs/MEAN-CONTRACT.md) rejects a wrong mean and returns unknown if the capability binding is missing.<br>
   任务说明要算什么。一次执行尝试可能没有结果。已提交结果记录输入版本和有效期。读者可复用计算，各自的权限仍单独核对。契约核验会拒绝错误均值，缺少能力绑定时返回未知。
5. **Optional hint and correction · preview / 可选提示与校正 · 已发布预览** · With prediction explicitly enabled, a [display hint / 显示提示](docs/NOTIFY.md) can be corrected or invalidated by a later observation. If the budget is too small, the display can refuse the request or use ordinary delivery with explicit permission. Prediction is off by default. A hint never replaces an observation.<br>
   显式开启预测后，后续观测可以校正显示提示或使其失效。预算不足时，显示端可拒绝请求，或在明确授权后回落到普通交付。预测默认关闭，提示不会替代观测。

### Dynamic composition and resource policy / 动态组合与资源决策

**[Dynamic composition / 动态组合](docs/COMPOSITE.md) · Lab / 实验** · A combined view belongs to a particular set of sources. Replacing a member changes the group version. A late task result from the previous group cannot describe the new one. Sources can still be read independently.<br>
组合视图对应一组特定来源。更换成员会改变组合版本。旧组合的任务即使稍后完成，也不能代表新组合。各来源仍可独立读取。

**[Resource and energy policy / 资源与能源策略](docs/RESOURCE-POLICY.md) · Lab / 实验** · A separate model suggests a background budget from synthetic power, temperature and capacity. It switched modes 23 times against 21 for the fixed policy, with no measured task benefit. It does not change power settings.<br>
独立模型根据模拟供电、温度和容量建议后台预算。它切换了 23 次模式，固定策略为 21 次，未测得任务收益。模型不会更改电源设置。

**Compute provider · planned / 计算提供方 · 仅规划** · The goal is to request a logical capability without selecting a machine. Shared time and identity checks across these experiments, hardware backends and remote scheduling still need integration and validation.<br>
目标是让应用只请求逻辑能力，无需选定机器。各实验之间的时间与身份核验、硬件后端和远端调度仍待整合验证。

[Engineering roadmap / 工程路线](docs/MASTER-PLAN.md) · [Design decisions / 设计决策](docs/DECISIONS.md)

## 2 · Lesson 2 · One result, two readers / 第二课 · 一个结果，两位读者

A simulated room has two readings, 21 °C and 22 °C. A display and a reviewer both want the mean. The display has a short access window. The reviewer can also inspect history.<br>
仿真房间里有两条读数，21 °C 和 22 °C。显示端和复核端都想知道均值。显示端只获得短期授权，复核端还可以查看历史。

![Ordinary observations, experimental result checks and planned routing / 普通观测、实验性结果核验与规划中的调度](brand/first-result.svg)

**Ordinary subscription / 普通订阅 · 每次更新都交付** · In this example, both readers receive every update, three samples each, including a second 22 °C reading. Each application can decide what to do with them.<br>
本例中，两个普通订阅者都收到了全部三条样本，包括再次出现的 22 °C。应用可自行决定怎样使用这些数据。

**On request / 按需求核验** · The [source experiment / 源码实验](examples/first_result.cpp) keeps the same inputs. It calculates 21.5 °C once. At 6 ms, the display’s permission expires while the reviewer can still use that mean. At 7 ms, the next 22 °C reading has a new sequence number. The old mean now describes the previous pair. The reviewer can inspect it only as history.<br>
源码实验保留相同输入，只计算一次均值 21.5 °C。第 6 毫秒，显示端授权到期，复核端仍能使用该均值。第 7 毫秒，新的 22 °C 读数带来了新序号。旧均值描述的是上一组输入，复核端只能按历史查看。

[Run lesson 2 in C++ / 运行 C++ 第二课](docs/FIRST-RESULT.md) · [Actual output / 实际输出](evidence/first-result.jsonl)

These are simulated times. Windows and [native Debian 13 / 原生 Debian 13](evidence/first-result-debian.jsonl) produced the same eight lines. The earlier WSL mount failure remains unresolved. Ordinary delivery stays the default. This checks output only. Transport speed was not measured.<br>
以上均为仿真时间。Windows 和独立原生 Debian 13 的八行输出一致。此前 WSL 挂载失败仍未解决。默认仍走普通交付路径。本次核验输出，未比较传输速度。

### Does a saved result still apply? / 保存的结果现在还能用吗？

[Try the one-file C++17 example / 单文件 C++17 示例](examples/result_history/README.md) · [Source / 源码](examples/result_history/rove_history.cpp) · [Checked output / 实测输出](evidence/result-history.json)

Two text revisions both yield five words. Run `demo` to see which one is current, why withdrawal matters after a restart, and when a result becomes history. An independently kept minimum generation can reject an older file. If all evidence rolls back together, the reader cannot detect it.<br>
两次文本统计都是五个词。运行 `demo --zh`，查看哪一次仍然有效、撤销如何影响重启后的读取，以及到期后为何只能回读历史。另存的代际下限可以拦住旧档。若所有依据一同回退，读端仍无法识别。

## 3 · Transport basics for ROS learners / ROS 初学者的传输基础

Ordinary publish and subscribe is the common starting point. It remains usable on its own, without result matching or prediction. The terms below describe Rove’s native interfaces.<br>
发布和订阅是通用的消息传输基础。无需启用结果匹配或预测，也能独立使用。下面用 Rove 原生接口说明这些概念。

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

Sharing one stream across message types? The [optional RN1 source check](docs/RN1-ORDER.md) shows why a reader can reject an otherwise valid batch after an intervening message.<br>
同一条流包含多类消息时，为什么中间插入一条消息就可能让读端拒绝下一批？试试[可选 RN1 写端检查](docs/RN1-ORDER.md)。

After a clock restart, two batches can look identical. [Read the selected history](docs/RN1-EPOCH.md) to see which batch was visible then and whether it had expired.<br>
仿真时钟重启后，两批数据可能完全一样。用[按代回读示例](docs/RN1-EPOCH.md)查看当时能看到哪一批、是否已经过期。

[Check a reader window](docs/READER-WINDOW.md) to see why a historical observation can qualify for one reader while its local reference has already expired.<br>
用[限定读者的离线窗口](docs/READER-WINDOW.md)查看为什么一条观测对指定读者当时合格，本地引用却可能已过期。

**What does success mean? / 成功意味着什么？** · In the [native C++ API / 原生 C++ 接口](include/rove/runtime.hpp), `accepted` means the runtime queued the message for active readers. It says nothing about whether a reader finished processing it. If a receipt is missing, treat the outcome as unknown and avoid automatic retries.<br>
在原生 C++ 接口中，`accepted` 表示运行时已将消息放入活跃读者的队列。读者是否处理完毕，需要另看回执。回执缺失时保留未知，不自动重试。

<details>
<summary>When a reader falls behind / 读者跟不上时</summary>

Choose a queue depth and an overflow policy for each subscription. A full `Overflow::reject` queue on an active reader blocks this publication for all readers. No queue receives a partial update.<br>
每个订阅可选择队列容量和溢出策略。若某个活跃读者的 `Overflow::reject` 队列已满，这次发布会整体被拒绝，所有读者的队列均不更新。

With `Overflow::latest`, a full queue drops its oldest item to admit the new one. Check drop counts and sequence gaps. Reading history later cannot make a missed deadline count as timely delivery.<br>
使用 `Overflow::latest` 时，满队列会丢弃最早一条来接纳新消息。请检查丢弃计数和序号缺口。之后补读历史，仍不能把错过期限的消息算作及时交付。

[Queue tests / 队列实测](docs/QUEUES.md) · [Subscription lifecycle / 订阅生命周期](docs/ROOM-LIFECYCLE.md) · [Recovery / 恢复](docs/RESUME.md)

</details>

### Hands-on with the released kit / 用已发布的入门包动手订阅

This separate exercise uses **Room SDK 1.0.0-preview.2** without the experimental result layer. A C++ program publishes simulated temperature and humidity. A Python program subscribes to both types. This kit uses a local pipe and needs no ROS graph.<br>
这项独立练习使用 **Room SDK 1.0.0-preview.2**，不含实验性结果层。C++ 程序发布模拟温湿度，Python 程序订阅这两类消息。两端通过本地管道通信，无需 ROS 节点图。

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

**Read the output / 读懂输出** · Look for `complete` and 12 samples in six pairs. After the second pair, the period changes from 10 to 20 ms and the maximum sample age from 9 to 8 ms. Both samples at sequence 4 arrive exactly at the 8 ms limit. Their `event` is `late`. The other ten are `measurement`.<br>
找到 `complete` 和六组共 12 条样本。第二组之后，周期从 10 毫秒变为 20 毫秒，样本有效期从 9 毫秒变为 8 毫秒。序号 4 的两条数据刚好达到 8 毫秒上限，`event` 均为 `late`，其余十条为 `measurement`。

The ordinary run writes no history. For the next exercise, use `--history` and save the session ID and pin separately. Use `inspect` to read a closed session. With `restore`, only the settings carry into a new run.<br>
普通运行不写历史。下一步可用 `--history` 留档，另存会话编号和摘要。用 `inspect` 只读已关闭的会话。用 `restore` 启动新会话时，只沿用旧设置。

[Hashes and recovery / 校验与恢复](docs/START.md#sha256) · [Chinese instructions / 中文操作步骤](docs/START.zh-CN.md#sha256) · [C++ example / C++ 示例](examples/room.cpp)

## 4 · Versions and rollback / 版本与回退

| Package / 软件包 | What to use it for / 适用范围 |
|---|---|
| [Room SDK / 房间开发包](docs/ROOM-TRIAL-MATRIX.md) | Preview 2 offers read-only statistics and cancellable jobs. Both previews read each other’s tested histories.<br>预览 2 提供只读统计和可取消任务。两版可互读已测历史。 |
| [Observation SDK / 观测开发包](docs/ROOM-SDK.md) | Separate Preview 2 with optional receipts and a read-only MCP client for progress queries.<br>独立的预览 2，可选回执和查询进度的只读 MCP 客户端。 |
| [Runtime / 运行时 0.1.0-alpha.5](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.5) | Published Windows and Linux preview with local recording and replay.<br>已发布的 Windows 和 Linux 预览版，支持本地记录与回放。 |
| [Development / 开发版 0.1.0-alpha.6](docs/SUPERVISOR.md) | Release held. The D6 display test met 0 of 68 strict expiry deadlines.<br>暂缓发布。D6 显示测试中，68 次清空均错过严格期限。 |

**Before upgrading / 升级前** · These previews are unsigned. Check the selected asset against its published digest. Use separate folders. Close writers and back up data and pins outside the install folder. Test on a copy. To roll back, reopen the previous folder. To uninstall a portable kit, remove only that kit after backup.<br>
这些预览包未签名。请核对所选资产的发布摘要。两版分目录安装，关闭写入端，在安装目录外备份数据和摘要。用副本验证升级。回退时重新打开旧目录。卸载便携包前先备份，再仅移除该包。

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

- **[Demand and reuse / 按需计算与复用](docs/DEMAND-RESULTS.md)** · Both caches shared equally. The prefix store took longer in 6 of 10 paired Windows runs and 9 of 10 on Debian. Neither saved a calculation.<br>
  两种缓存的复用次数相同。各十组成对对照中，前缀实现在 Windows 上有六组更慢，在 Debian 上有九组更慢。双方计算次数相同。
- **[History initialization / 历史初始化](docs/DEMAND-INIT.md)** · In a separate Debian trial, skipping the initial clear helped idle sessions. With two readers on every window, request p99 rose in all eight rounds for both stores. Only 3 of 10 comparisons passed. The default stays unchanged.<br>
  另一次 Debian 试验中，省去预清在空闲时有改善。逐窗双读时，两种存储的请求 p99 均连续八轮升高。十格仅三格通过，保留原实现。
- **[Full-pair P99 / 双读尾延迟](docs/DEMAND-TAIL.md)** · In a smaller follow-up, two runs of the same executable could differ by more than the earlier median change. The cause remains open.<br>
  后续小规模对照中，同一程序两次运行的差异可超过原先的配对中位差。退化原因仍未确定。
- **[Starter checks / 入门验证](evidence/room-trial-native.jsonl)** · Native Windows and Ubuntu runners compiled both Room kits with preinstalled tools. A separate [Debian walkthrough / Debian 实操](docs/ROOM-TRIAL-MATRIX.md#debian) used the public ZIPs and verified both upgrade directions without changing either original.<br>
  原生 Windows 和 Ubuntu 运行器使用预装工具编译了两版 Room 开发包。独立 Debian 实测直接使用公开 ZIP，双向切换后两份原档均未改变。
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
