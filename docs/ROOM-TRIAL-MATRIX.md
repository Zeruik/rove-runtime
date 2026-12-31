# Room starter compatibility / Room 入门兼容矩阵

[First run](START.md) · [从零开始](START.zh-CN.md) · [Tested source / 受测源码](https://github.com/Zeruik/rove-runtime/tree/246cc48768ac3a941d233a10ba308d35535dda54) · [Records / 实测记录](../evidence/room-trial-native.jsonl)

**First choice / 首选** · Room SDK 1.0.0-preview.2 for offline synthetic temperature and humidity. Use ordinary subscriptions with prediction off. Use preview.1 for rollback. Neither source kit needs ROS.

首次试用选 Room SDK 1.0.0-preview.2，离线跑合成温湿度。默认普通订阅，预测关闭。保留 preview.1 用于回退。两套源码包都无需安装 ROS。

## 1 · Source kits / 源码包

| Check / 环境 | Python · g++ · SQLite | Input / 输入 | Result / 实测 |
|---|---|---|---|
| Windows local / 本机 | 3.12.10 · 16.2.0 · 3.49.1 | Both published ZIPs / 两代已下载发布包 | Pass / 通过 |
| [Windows Server 2025](https://github.com/Zeruik/rove-runtime/actions/runs/52714742857/job/163145432797) | 3.12.10 · 15.2.0 · 3.49.1 | Fresh builds, release SHA256 / 重建并核对发布摘要 | Pass / 通过 |
| [Ubuntu 24.04](https://github.com/Zeruik/rove-runtime/actions/runs/52714742857/job/163145432453) | 3.12.3 · 13.3.0 · 3.45.1 | Fresh builds, release SHA256 / 重建并核对发布摘要 | Pass / 通过 |

The [hosted check](../tests/room_suite_check.py) builds both kits from repository files, verifies the **entire ZIP** against the two published hashes, extracts each into an empty folder and runs the [offline tutorial checker](../tools/room_trial.py). Ubuntu runs on a native Linux VM, outside WSL. The local Windows check also exercised PowerShell extraction and preview.2 history inspection. Hosted jobs invoke the corresponding compiler and CLI operations from Python. They start with preinstalled tools. Those jobs did not test public downloads or the Bash blocks. See the separate Debian trial below. GUI installers, a fresh OS toolchain installation and Python 3.14 remain unverified.

[托管检查](../tests/room_suite_check.py)从仓库重建两代包，用发布摘要比对**整个 ZIP**，各自解压到空目录，再跑[离线教程检查](../tools/room_trial.py)。Ubuntu 使用独立 Linux 虚拟机，无需 WSL。本机另实测了 PowerShell 解压与预览 2 的历史查询。托管任务从 Python 调用等效编译和 CLI 操作，使用预装工具。这些任务未测公开下载或 Bash 命令。另见下方独立 Debian 实测。图形安装器、全新系统装依赖和 Python 3.14 仍待验证。

| Reader path / 读取路径 | Observed on all three / 三处结果 |
|---|---|
| preview.1 and preview.2 independently / 两版各自运行 | 12 ordinary samples without history, 12 with history / 普通模式 12 条无历史，另开历史模式 12 条 |
| 1 → 2 upgrade / 升级 | 12 historical rows, 20/8 ms settings, 12 fresh samples / 读旧档 12 条，恢复 20/8 毫秒设置，新会话 12 条 |
| 2 → 1 downgrade / 降级 | Same values, history unchanged / 同值，原历史不变 |
| 1 → 1 after upgrade / 切回原版 | Original can still be inspected and settings reused / 原档仍可读，设置可复用 |
| Mismatched pins / 摘要错误 | Both versions stopped with pin_mismatch, unknown, no retry / 两版均停止，回执未知，不重试 |
| Damaged copy / 损坏副本 | RN9 header rejected, archive_mismatch / 拒绝损坏副本，保留原档 |
| Incompatible offers / 不兼容声明 | Six changed profile fields and two unknown SDK cases rejected offline / 离线拒绝六种字段变更与两种未知 SDK |

The hosted suite also checked the older **Observation SDK Preview 2** reader on 12 rows and recovered its nine-row fixture unchanged. That SDK has a separate version line. The matrix covers a local subset only. No binary ABI, runtime upgrade, online negotiation, or automatic conversion. Keep both closed originals and pins. Stop on any mismatch.

托管套件还用旧 **Observation SDK Preview 2** 读取了 12 条记录，并原样恢复其九条夹具。它与 Room SDK 独立编号。矩阵只覆盖本地子集，不承诺二进制 ABI、运行时升级、在线握手或自动转换。保留两版已关闭的原档及独立摘要，遇不匹配立即停止。

### Debian

[Published ZIP check / 发布包核验](../evidence/room-trial-debian.jsonl) · [Bash trial / 终端复验](../tests/room_bash_trial.py) · [English steps](START.md) · [中文步骤](START.zh-CN.md)

Native Debian 13 x86-64 with Bash 5.2.37, Python 3.12.16, SQLite 3.55.0 and g++ 14.2.0. Both unsigned source ZIPs came directly from their public release URLs. The outer sizes and SHA256, internal manifests, MIT license and 16 / 24 SBOM file entries matched. Both compiled separately in an empty local path containing a space and Chinese characters. Existing tools were used.<br>
原生 Debian 13 x86-64，使用预装的 Bash 5.2.37、Python 3.12.16、SQLite 3.55.0 和 g++ 14.2.0。两份未签名源码包均从公开发布地址匿名下载。包大小和 SHA256、包内清单、MIT 许可及两版物料清单的 16 / 24 项文件均核对通过。在含空格和中文的空路径下分别编译。

| Step / 步骤 | Result / 结果 |
|---|---|
| Ordinary / 普通订阅 | Per version, 10 measurements + 2 late, no history folder / 每版 10 条及时、2 条迟到，未生成历史目录 |
| Deadline / 时限 | Both fields at sequence 4 became visible at 68 ms after capture at 60 ms. Age equals the 8 ms limit, so both are late / 两类第 4 条均于 60 毫秒采集、68 毫秒可见，等于 8 毫秒上限即迟到 |
| 1 → 2 → 1 and 2 → 1 → 2 / 双向切换 | 12 historical rows, then 12 fresh samples under a distinct session using 20/8 ms. Reopened originals agree, each RN1 archive is 517 bytes / 每次读 12 条历史，复用 20/8 毫秒设置在新会话产生 12 条。切回核对原档无变化，每份 RN1 档案 517 字节 |
| Copy collision / 同名副本 | Both copies refused overwrite with `FileExistsError` / 两个方向均拒绝覆盖 |
| Cancelled prefix / 取消后的前缀 | Preview.2 read 4 records as `closed_prefix`. Restore stopped with `incomplete_session` / 预览 2 可查询四条已关闭记录，拒绝恢复设置 |
| Pin from another session / 混用会话摘要 | Preview.2 stopped with `pin_mismatch`. Both refused restores exited 2 with `unconfirmed=unknown`, `retry=false` / 预览 2 拒绝错误摘要。两次恢复拒绝均退出 2，回执未知，不自动重试 |

To repeat only this exercise, put the two **unmodified** ZIPs in one folder. From a checkout of the repository, pass that folder in place of `ZIP_FOLDER`. The script compares all 14 code blocks in both guides. Only five reviewed, digest-locked Linux blocks run, with the kit number and destination reversed for the second direction. No package installation or network is needed. Private session logs stay in the ignored build directory. Temporary kit copies are removed on success.<br>
复验时将两份**未修改**的 ZIP 放入同一目录。从仓库根目录运行下方命令，将 `ZIP_FOLDER` 换成存包目录。脚本比较中英文教程的全部 14 段代码，只执行经审阅且锁定摘要的 5 段 Linux 命令，反向试验仅切换版本号和目标目录。无需安装依赖或联网。会话日志保存在不提交的构建目录，成功后清理临时安装副本。

```sh
python3 -I -B -S tests/room_bash_trial.py "ZIP_FOLDER"
```

These are simulated timestamps. This run did not test OS installation, interactive desktop steps, Windows, WSL, ROS, binary compatibility or real-time delivery. The original WSL mount failure is still unresolved. No inference of processing from a successful read.<br>
时间戳来自仿真。本次未测系统安装、桌面交互、Windows、WSL、ROS、二进制兼容或实时交付。先前 WSL 挂载失败仍未解决。读取成功不能推断处理已完成。

### Offline declarations / 离线声明

[Run the preflight / 运行预检](ROOM-OFFER.md) · [Fixed matrix / 固定矩阵](ROOM-OFFER-PLAN.md) · [Debian record / Debian 记录](../evidence/room-offer-debian.json)

Both Room preview versions can supply or read the same six-field declaration in the repository checker. All four directions match when the full array is intact. This check is separate from copying an archive. Three directions exercised archive reopening and settings restore in this run (1→2, 2→1 and 1→1). The check made no change to either published kit.<br>
仓库检查器可按两个 Room 预览版本的共同契约，双向核对完整六项声明。四个方向均能匹配相同的数组。声明核验与复制归档分别验收，本轮另在 1→2、2→1、1→1 三个方向实际重开历史并恢复设置。两个发布包均未修改。

### Shared RN1 components / 共用的 RN1 组件

[Batch lesson / 批次入门](FIRST-BATCH.md) · [Debian run / Debian 记录](../evidence/first-batch-debian.json)

Both Room previews include the C++ `Route<3>` and Python RN1 reader. An independent reader from each kit reopened the same 172-byte batch history in both upgrade and rollback orders. The lesson supplies its own clock check and uses the graph client from the source tree. Neither kit's Room profile or RPJ1 settings history gained a batch field. The earlier open 2→2 **settings restore** is separate.<br>
两个 Room 预览包都有 C++ 批次路径和 Python RN1 读端。用两版独立读端分别按升级和回退顺序读回同一份 172 字节的批次历史。时序检查由示例提供，节点图客户端来自源码。Room 专用配置及 RPJ1 设置历史均未新增批次字段。先前待验证的 2→2 **设置恢复**仍单独保留。

## 2 · Historical ROS echo / ROS 历史回环

[Independent job / 独立任务](https://github.com/Zeruik/rove-runtime/actions/runs/52714749443/job/163145454692) · [Procedure / 验证方法](ROOM-NODES.md) · [Pinned images / 固定镜像](../.github/workflows/room.yml)

| ROS | Temperature out / back · 发 / 回 | RelativeHumidity out / back · 发 / 回 | Header.seq |
|---|---:|---:|---|
| ROS 1 Noetic | 6 / 6 | 3 / 3 | rewritten by publisher / 发布者重写 |
| ROS 2 Humble | 6 / 6 | 3 / 3 | absent / 无 |
| ROS 2 Jazzy | 6 / 6 | 3 / 3 | absent / 无 |

This separate loopback lab uses the nine-row Observation archive, one outstanding message at a time, an independent echo process and local source identity. All three records match the [earlier results](../evidence/room-nodes.jsonl) excluding run, job and revision. Eight source and receipt files stayed unchanged. All nine original subscriber visibility times remain unknown in the ROS projection. One local expiry and six slow-reader gaps remain. The last humidity receipt stays unknown. Successful echo proves neither freshness nor processing. The Room starter does not install a ROS bridge.

独立隔离回环使用 Observation 九条历史档、单条在途、独立回传进程和本地来源标识。除任务号与提交外，三份摘要与[旧结果](../evidence/room-nodes.jsonl)一致。八份原始与回执文件未变。ROS 字段无法还原九条原订阅者可见时间。保留本地一次过期、慢端六处缺口和最后一条湿度回执未知。回传成功不能证明及时或已处理。Room 入门包不安装 ROS 桥。

| Interface / 接口 | Scope beyond this run / 本轮以外的范围 |
|---|---|
| ROS 2 [GetParameters](ROOM-ROS-PARAMETERS.md) · [atomic settings / 原子设置](ROOM-ATOMIC.md) | Earlier isolated tests only. Two client results from three queries. Timeout can leave an applied setting / 既往隔离实验，三次查询收到两次结果，设置超时后仍可能已应用 |
| ROS 2 [ParameterEvent](ROOM-EVENT-ORIGIN.md) | Historical events, 0/4 receipts uniquely identified by content / 历史事件，单靠内容唯一关联回执 0/4 |
| ROS 2 [lifecycle](ROOM-MANAGED.md) · [history depth](ROOM-QOS.md) · [lifespan](ROOM-LIFESPAN.md) | Earlier lab subsets only. Historical data can be stale / 既往限定子集，历史可读仍可能过期 |
| Native [Action](ROOM-ROS-ACTION.md) | Suitable test type missing. Local tasks do not establish interoperability / 缺合适测试类型，本地任务无法证明互通 |
| General services, discovery, plugin ABI, hard real time / 通用服务、发现、插件 ABI、硬实时 | No parity claim for any distro / 三个版本均未证实持平 |

For offline reproduction follow step 4 of the guide. For maintainers the [verification workflow](../.github/workflows/verify.yml) uses only `room_app_only=true`. The separate room workflow uses its default options in isolated digest-pinned containers. No external ROS graph, equipment, or device commands are required.

离线复现见教程第 4 节。维护者使用[验证工作流](../.github/workflows/verify.yml)，仅选择 `room_app_only=true`。独立 room 工作流使用默认选项与固定摘要的隔离容器，无需外部 ROS 图、实体设备或设备指令。
