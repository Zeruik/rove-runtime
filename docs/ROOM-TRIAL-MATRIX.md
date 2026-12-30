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

The [hosted check](../tests/room_suite_check.py) builds both kits from repository files, verifies the **entire ZIP** against the two published hashes, extracts each into an empty folder and runs the [offline tutorial checker](../tools/room_trial.py). Ubuntu runs on a native Linux VM, outside WSL. The local Windows check also exercised PowerShell extraction and preview.2 history inspection. Hosted jobs invoke the corresponding compiler and CLI operations from Python. They start with preinstalled tools. Manual downloads, GUI installers, clean OS package installation, Python 3.14 and copy-pasting the Bash blocks remain unverified.

[托管检查](../tests/room_suite_check.py)从仓库重建两代包，用发布摘要比对**整个 ZIP**，各自解压到空目录，再跑[离线教程检查](../tools/room_trial.py)。Ubuntu 使用独立 Linux 虚拟机，无需 WSL。本机另实测了 PowerShell 解压与预览 2 的历史查询。托管任务从 Python 调用等效编译和 CLI 操作，使用预装工具。手工下载、图形安装器、全新系统装依赖、Python 3.14 和逐段粘贴 Bash 命令仍待验证。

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
