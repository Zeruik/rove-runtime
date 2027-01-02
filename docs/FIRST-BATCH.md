# Can I still use batch 42? / 第 42 批现在还能用吗？

**First exercise for ROS learners / 给 ROS 初学者的第一步**

Imagine a simulator processing files in batches. This exercise generates only the batch numbers. Your application needs the latest batch number while the source is active. A message can arrive intact and already be too old. Try changing just the reader’s time limit.<br>
假设仿真程序分批处理文件。本课只生成批次编号。应用想知道当前处理到哪一批，来源停止后就不再显示旧值。一条完整收到的消息也可能已经过期。试着只改读者的时间要求。

## 1 · Run locally / 在本地运行

Use the [Rove source tree](https://github.com/Zeruik/rove-runtime). On GitHub choose **Code → Download ZIP**, extract it to a new folder outside your ROS workspace and open a terminal beside `examples` and `tools`. The two Room SDK release ZIPs do not include this lesson. Use Python 3.10+ and a trusted C++17 g++ on your path. [Tool checks](START.md#prepare-the-tools) · [中文准备步骤](START.zh-CN.md#准备工具链).<br>
从 [Rove 仓库首页](https://github.com/Zeruik/rove-runtime)选择 **Code → Download ZIP**，在 ROS 工作区外解压到新目录。在能看到 `examples` 和 `tools` 的目录打开终端。此课随仓库源码提供，两个 Room 发布包均未收录。准备 Python 3.10 或更新版本，并确保终端能找到可信的 C++17 编译器 g++。

**Linux · tested on Debian 13 / 已在 Debian 13 实测**

```sh
python3 -I -B -S examples/first_batch.py
```

**Windows PowerShell · tested on Windows 2025 x64 / 已在 Windows 2025 x64 实测**

```powershell
py -3 -I -B -S examples/first_batch.py
```

The [independent two-platform CI run](https://github.com/Zeruik/rove-runtime/actions/runs/53267106348) at [89d37a8](https://github.com/Zeruik/rove-runtime/commit/89d37a8c64f4a8b6938815a4978d7572cb3c8826) executed both age settings and the two pinned Room SDK readers on Windows 2025 AMD64 (Python 3.15.3 selected by `py -3`, MinGW g++ 15.2.0) and Ubuntu 24.04 x86-64 (Python 3.12.3, g++ 13.3.0). Both reported identical lesson output hashes and identical 172-byte history, including both round trips, preview.1 → preview.2 → preview.1 and preview.2 → preview.1 → preview.2. This verifies the local synthetic lesson, not ROS, hardware, latency or a new runtime release.<br>
[独立双平台 CI](https://github.com/Zeruik/rove-runtime/actions/runs/53267106348) 在固定提交 [89d37a8](https://github.com/Zeruik/rove-runtime/commit/89d37a8c64f4a8b6938815a4978d7572cb3c8826) 上实际检查 Windows 2025 AMD64（`py -3` 选用 Python 3.15.3，MinGW g++ 15.2.0）和 Ubuntu 24.04 x86-64（Python 3.12.3，g++ 13.3.0），两种时效设置与两代 Room SDK 的输出摘要一致，172 字节记录双向回读和回退均通过。仅验证本地合成教学，不代表 ROS、硬件、时延或新版运行时发行。

The command compiles just the [batch source](../examples/first_batch.cpp), runs it over a local pipe, verifies a temporary RN1 recording and removes its temporary folder under `build`. No downloads, ROS installation, background service or hardware. Times below belong to a simulation.<br>
命令只编译[批次来源](../examples/first_batch.cpp)，经本地管道读取数据，核验一份临时 RN1 记录，并清理 `build` 下本次生成的临时目录。无需下载依赖、安装 ROS、启动后台服务或连接设备。下文使用仿真时间。

## 2 · Change one requirement / 只改一项需求

In the [Python reader](../examples/first_batch.py), the offer says **what the source can provide**. The intent says **what this reader can use**.<br>
[Python 读端](../examples/first_batch.py)先看**来源能提供什么**，再声明**自己能用什么**。

1. `Route<3>::descriptor(3)` declares three batch markers on `/lab/batch` with schema `batch/1` and unit `batch`. Here the first 3 means message kind and the second means row count.<br>
   来源声明能提供三条批次编号，主题为 `/lab/batch`，数据结构为 `batch/1`，单位为 `batch`。第一个 3 是消息类别，第二个 3 是预计条数。
2. `rn.Intent(age=8 * rn.MS)` requests observations younger than 8 ms. The [local graph](../tools/rove_graph.py) checks the requested schema before granting recording. The reader checks age locally. This lesson explicitly requests a temporary recording. Ordinary subscriptions still need no archive.<br>
   读者要求数据年龄严格小于 8 毫秒。[本地节点图](../tools/rove_graph.py)先核对请求的结构版本，匹配后才准许录制。读者在本地判断时效。本课显式申请临时录制，普通订阅仍无需存档。
3. Check the RN1 source `lab`, the message sequence and the two times. For batch 42, sequence 2 was captured at 10 ms and became visible at 18 ms. Its age is exactly 8 ms.<br>
   先核对 RN1 来源标识 `lab`、消息序号和两个时间。第 42 批是第 2 条消息，10 毫秒采集，18 毫秒才可见。年龄恰好为 8 毫秒。

```text
source=lab seq=2 batch=42 capture_ms=10 visible_ms=18 event=late use=expired
```

Now ask for **9 ms**. On Windows, replace `python3` with `py -3`.<br>
现在改为 **9 毫秒**。Windows 用户将 `python3` 换成 `py -3`。

```sh
python3 -I -B -S examples/first_batch.py --age-ms 9
```

| Simulated instant / 仿真时刻 | Age < 8 ms / 小于 8 毫秒 | Age < 9 ms / 小于 9 毫秒 |
|---|---|---|
| 1 ms · 41 first visible / 41 首次可见 | current / 可用 | current / 可用 |
| 8 ms · check 41 again / 再查 41 | expired / 已到期 | current / 可用 |
| 18 ms · 42 first visible / 42 首次可见 | late / 到达时已过期 | current / 可用 |
| 22 ms · 43 first visible / 43 首次可见 | current / 可用 | current / 可用 |
| 23 ms · source closed / 来源关闭 | unknown / 未知 | unknown / 未知 |

**Look for the same `archive_sha256` in both runs.** The reader changed its decision. Neither the source nor the delivery time improved. At 8 ms the example explicitly checks the first marker again, even without a new message. At closure it withholds batch 43 even though it is only 3 ms old. These are application decisions at specified instants. There is no continuous display guarantee.<br>
**比较两次输出的 `archive_sha256`，应当完全相同。** 改变的是读者的判断，来源和交付时间都没变。第 8 毫秒即使没有新消息，示例也会主动复查第一条。来源关闭时，第 43 批虽只有 3 毫秒，也不再当作当前值。这些是应用在指定时刻的判断，不保证画面持续按时刷新。

```text
recording=complete history_only=[41, 42, 43] processing=unknown retry=false
```

**What to do next / 如何处理结果** · Use a current row only at the checked time. Withhold an expired or unknown value. Keep all three rows for historical review. A recording receipt establishes that this local stream finished. There is no downstream processing receipt, so keep that outcome unknown and do not reissue work.<br>
当前值只在核对的时刻可用。遇到过期或未知时停止展示当前值，三条原记录仍供历史复核。录制回执说明本地数据流完整结束。下游处理没有回执，结果保留未知，不重新派发。

## 3 · What carries over from ROS? / 哪些经验可以从 ROS 带过来？

| Scope / 范围 | Verified / 已验证 | Boundary / 边界 |
|---|---|---|
| Native Rove / Rove 原生 | C++ declaration, Python intent, RN1 visibility and history. Both Room previews supply the underlying route and reader.<br>两版都带底层路径和读端，实测 C++ 声明、Python 需求、RN1 可见时间与历史。 | The graph client and [clock check](../examples/batch_route.hpp) are source additions. This describes an observation. The [experimental compute directory](CAPABILITY.md) has no batch unit.<br>节点图客户端和[时序检查](../examples/batch_route.hpp)由仓库源码提供。这里声明观测能力。[实验计算目录](CAPABILITY.md)没有批次单位。 |
| [ROS 1 Noetic](ROOM-NODES.md) | Separate adapter tests returned six Temperature and three RelativeHumidity rows. [Health calls](NOETIC.md) used Trigger and Empty.<br>隔离适配器回环 6 条温度和 3 条相对湿度，另测过 Trigger、Empty 健康查询。 | The publisher can rewrite sequence numbers. Original visibility is unknown. No verified mapping of this batch lesson.<br>发布者可重写序号，原可见时间未知。本课的批次映射未验证。 |
| [ROS 2 Humble and Jazzy](ROOM-COMPAT-V1.md) | Separate 6 + 3 historical echoes, selected parameter calls, historical events, lifecycle and QoS checks.<br>两版各独立回环 6 + 3 条历史，另验部分参数调用、历史事件、生命周期和服务质量策略。 | Header lacks the ROS 1 sequence field. This lesson has no ROS batch bridge. [Action](ROOM-ROS-ACTION.md) testing remains blocked by missing suitable types.<br>消息头缺少 ROS 1 的序号字段。本课不提供 ROS 批次桥。实验环境缺少合适类型，Action 仍待验。 |

Neither kit loads ROS plugins or directly speaks ROS wire protocols. Keep your ROS workspace. The local node is `/lab/source`. The RN1 row uses the fixed label `lab`, which cannot authenticate a writer. The synthetic `visible` time comes from the example. Do not infer a subscriber's visible time from a ROS capture timestamp.<br>
两个开发包都不加载 ROS 插件，也不直接实现 ROS 传输协议。保留原 ROS 工作区。本地节点是 `/lab/source`。RN1 行里使用固定标签 `lab`，不能据此认证发布者。这里的 `visible` 来自合成示例，不能用 ROS 采集时间推断订阅者何时看到消息。

## 4 · Optional upgrade and rollback / 可选的升级与回退

Keep the two original [Room ZIPs and hashes](START.md#sha256) together in a separate folder. From the **repository root**, replace `ZIP_FOLDER` with that folder. [中文校验表](START.zh-CN.md#sha256).<br>
将两份[原始 Room ZIP](START.zh-CN.md#sha256)放在同一个独立目录，按表核对摘要。从**源码仓库根目录**运行，将 `ZIP_FOLDER` 替换为存包目录。

```sh
python3 -I -B -S tests/first_batch.py "ZIP_FOLDER"
```

This checks the two unsigned source kits in separate temporary folders, compiles the lesson against each set of original headers and imports each published reader in its own processes. A preview.1 recording goes to preview.2 and back to preview.1. The other recording takes the reverse route. Each read returns only three historical rows. This checks RN1 interoperability. It does not add a batch field to the Room CLI, change settings or update a runtime.<br>
测试在独立临时目录核验两个未签名源码包，分别使用原包头文件编译，并在独立进程中导入各自发布的读端。预览 1 写入的历史由预览 2 读完再交回预览 1，另一份走相反顺序。每次只读出三条历史。该检查验证 RN1 互读，不给 Room 命令行新增批次字段，不迁移设置，也不升级运行时。

**If it stops / 遇到错误** · Missing `examples/first_batch.py` usually means you opened an SDK folder. Use the repository root. For `FileNotFoundError` check `g++ --version`. On schema mismatch, truncation or a different archive, keep the original files and use the matching source and receipt. Never relabel the data or retry automatically.<br>
找不到入口文件时先确认打开的是源码仓库根目录。遇到 `FileNotFoundError` 请检查 `g++ --version`。若结构版本不符、尾标缺失或归档错误，保留原文件并核对来源和回执，不修改标签、不自动重试。

[Measured output / 实测输出](../evidence/first-batch-debian.json) · [Clock failures and checks / 时序反例与验收](BATCH-CHECKS.md) · [Room settings migration / Room 设置迁移](ROOM-TRIAL-MATRIX.md)

## 5 · Combining fields / 合并多类观测

The single-route check above cannot see other fields. When one writer interleaves batch markers with another kind, follow the [optional RN1 source example](RN1-ORDER.md). It checks the whole stream's visibility clock and leaves the two SDK releases unchanged.<br>
上面的单路径检查无法看见其他类别。如果同一写端交错产生批次和另一类数据，请参阅[可选 RN1 写端示例](RN1-ORDER.md)。它核对整条流的可见时钟，两代发布包均不变。
