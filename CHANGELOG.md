# Changelog · 更新记录

## Observation SDK v1 Preview 1 · independent source

Ordinary typed local observation, optional isolated callback and bounded
history with explicit unknown outcomes. Includes a C++17 producer and a
Python consumer. H5 compatibility covers sealed RN1 records. No runtime
release. [Guide](docs/OBSERVATION-SDK.md).


## 0.1.0-alpha.6 · Candidate / 候选

- Add rove-delivery and rove-worker to native packages. [Independent display expiry](docs/DISPLAY-LEASE.md) separates live data, timed clears and history. Original recordings and ROS mappings stay unchanged.
- 新增独立显示到期与回执。事件等待须显式选择，预测默认关闭。清空超时如实记录，不能保证实时性。
- Keep [D1](docs/DELIVERY.md), [D2](docs/WORKER.md) and [D3](docs/WAKE.md) evidence including increased traffic, polling cost and the Windows deadline miss.

## 0.1.0-alpha.5 · Room notifications / 室温通知

- [Display acceptance](docs/DISPLAY-ACCEPTANCE.md) preserves the failed first candidate. Refresh measured values independently of hints. Refuse an exhausted route unless --fallback is explicitly allowed. No byte savings on the fixed trace.
- 计入完整档案与显示副本后没有流量净收益。预算不足清空显示，只有显式授权才可回退普通观测。
- Add [rove-notify](docs/NOTIFY.md), field-limited display tickets and a separate RDN1 stream with reserved settlement and close bytes. Use --at to inspect a sample. The 20-sample lesson stages and syncs the recording before publishing it without overwrite. RVF 1.0 and RVR1 remain unchanged.
- Keep prediction off after the PPC-3 and PPC-4 stops. The optional velocity display misses the sudden step by 2°C. No hint enters the archive or a ROS topic.
- Include isolated [Noetic lab sources](docs/NOETIC.md), separate from the [Humble and Jazzy labs](docs/ROS2.md). A missing acknowledgement stops the legacy exchange. No ROS runtime is shipped.
- 新增有界通知与授权显示，支持定位失联、校正与撤销。保留实测流、旧格式和预测默认关闭。室温记录先同步再发布，拒绝覆盖。旧版 ROS 仅在隔离实验中使用。

## 0.1.0-alpha.4 · Pre-release

- Opt in with subscribe_display before clearing paused display copies. Ordinary subscriptions reject discard. Registration failures roll back. Recompile the header-only SDK. RVR1 and RVF 1.0 remain unchanged.
- Include the SDK lesson, fixed planar replay example and isolated Humble temperature test. Predictions stay disabled after the [cross-scenario stop](docs/PPC-RESULTS.md).
- 暂停时仅允许清空显式登记的显示副本。普通订阅保留队列。新增注册失败回退和隔离仿真验证。预测实验未通过推广门槛。

## 0.1.0-alpha.3 · Released

- Stop when an established owner has no journal. Report Linux ENODATA at lookup and read. Preserve unknown data and require an explicit retry. The historical shared-drive cause remains unknown.
- Exercise process departure, rediscovery and synthetic IMU recovery in the isolated ROS 2 Jazzy lab. The portable runtime does not load ROS. SDK v0, RVF 1.0, RVR1 and the disabled prediction default are unchanged.
- 新增安装状态缺失保护与存储错误诊断，补充 Jazzy 合成 IMU 跨进程重连、偏钟及重复拒绝。保留原始记录格式，未验证 ROS 1 实际互通或实体设备。

## 0.1.0-alpha.2 · Released

- Support single-type C++ graphs with explicit traits. Preserve SDK v0 shared Temperature samples by default. Add an optional small-value snapshot mode and fair bounded batches.
- Add a restricted, independently tested ROS 2 Jazzy simulation adapter, an equal-message measurement harness and the opt-in prediction RFC.
- 增加显式类型约束、可选的小消息队列和有界轮转批次。补充隔离的 Jazzy 实测与预测研究方案。原有 RVF1、RVR1 和已发布版本不变。

- Include an optional offline per-user installation manager, native Windows setup, Linux desktop helper and a separate synthetic prediction client with causal visibility tests.
- 支持按用户安装、可选桌面入口、升级与回退。预测客户端保持与观测路径分离，加入时钟、会话和可见性反例。

## 0.1.0-alpha.1 · 2026-12-27

First independent educational simulation slice. 首个可运行的纯软件仿真版本。

- Native C++17 SDK and CLI with graph registry, typed temperature, single-owner scheduling, bounded queues, health requests, simulated time and cancellation.
- RVF 1.0 on private pipes with acknowledgements, last-frame deduplication, bounded restart from a complete checkpoint and RVR1 data replay.
- Original room and greenhouse examples, offline bilingual trace viewer, actual benchmark summaries and reproducible failure fixtures.
- Offline ROS 1/2 field conversions only. No live bridge, hardware, hard real-time certification, network endpoint, distributed discovery or plugin loading.
- 修复 Windows 子进程退出后的管道错误处理、不完整恢复点、无效重试预算和特殊设备路径。双平台验证范围见[测试证据](docs/VALIDATION.md)。

Initial compatibility baseline. There is no earlier public Rove Runtime version. Future changes must retain these vectors or introduce a new explicit format. See [version policy](docs/PROTOCOL.md).
