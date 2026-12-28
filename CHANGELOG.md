# Changelog · 更新记录

## 0.1.0-alpha.2 · Release candidate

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
