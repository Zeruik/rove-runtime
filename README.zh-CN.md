<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

[English](README.md) · [SDK](docs/SDK.md) · [安装后订阅、录制、回放与诊断](docs/LESSON.md) · [兼容矩阵](docs/COMPATIBILITY.md) · [实测报告](docs/RESULTS.md) · [下载版本](https://github.com/Zeruik/rove-runtime/releases)

# 用本地仿真理解机器人消息传递

**0.1.0-alpha.4** · 原创 C++17 内核 · Windows x64 与 WSL 2 中的 Ubuntu x86_64 已运行

[启动室温通知实验](docs/NOTIFY.md) · 源码预览。逐条查看失联、校正与撤销，回放完整观测。

[有界显示 SDK 与 PPC-4](docs/PPC4-RESULTS.md) · C++17 源码预览。选择性预测未通过额外字节预算，继续默认关闭。

[PPC-3 源码实验](docs/PPC3-RESULTS.md) · 四种替代策略均未同时通过误差、可用性与流量门槛。预测默认关闭。

让订阅者慢一点，观察消息何时被丢弃，再回放完整输入。Rove Runtime 把虚拟传感器、有限队列和读端放在一个可观察的原生节点图中。默认离线运行，无需 ROS、后台服务或硬件连接。

**alpha.4 新增** · [慢订阅恢复](docs/SDK.md)需要先用 subscribe_display 创建显示副本，再在暂停时显式调用 discard_paused。普通订阅拒绝此操作。归档和待确认观测必须使用普通订阅。注册失败会回滚。[队列实验](docs/RESUME.md)

**预测仍默认关闭。** [首轮三角波实验](docs/RFC-001.md)有局部收益。[预注册复验](docs/PPC-RESULTS.md)中恒速外推在 54 项比较中有 24 项误差上升，包括阶跃与噪声。仅供软件仿真，未验证实体设备或普遍性能优势。

**沿用 alpha.3 的保护** · 已有安装的日志缺失时停止操作。检查磁盘访问，依次运行 status 和 verify。若仍失败，保留原目录并另选空目录安装。参阅[恢复指南](setup/MANAGER.md)。[隔离 Jazzy IMU 实验](docs/COMPATIBILITY.md)覆盖进程重启、跳过采集、时钟偏差和重复拒绝。预测默认关闭且与实测分离。[Noetic 实验](docs/NOETIC.md)仅在发布后的独立源码环境运行。

下方查看器和安装器截图来自 alpha.2。性能表沿用原测试版本。Windows 和 Linux 包均未签名，解压前请对照 SHA256SUMS.txt 校验下载文件。

![实际录制的虚拟温室曲线，当前定位在第 112 帧](docs/images/replay-zh.png)

截图取自真实运行的离线回放页。内置虚拟温室共有 180 条数据，第 112 秒的读数为 **24.28 °C**。解压后直接用浏览器打开 [site/index.html](site/index.html)，可拖动时间线、逐帧前进、切换语言或载入自己的记录。载入前会校验完整文件，数据留在本地。

## 第一次运行

下载对应平台的便携包，与发布页上的 SHA-256 清单核对，解压到新目录。下列命令在解压目录运行。源码包先执行[源码构建](#源码构建)。每次录制都用新的文件名，以免覆盖已有数据。

**Windows PowerShell**

```powershell
.\bin\rove-runtime.exe about
.\bin\rove-runtime.exe demo --scene greenhouse --record room.rvr
.\bin\rove-runtime.exe replay --input room.rvr
.\bin\rove-runtime.exe graph --count 6 --depth 2 --every 3 --pace-ms 150
```

**Linux**

```sh
./bin/rove-runtime about
./bin/rove-runtime demo --scene greenhouse --record room.rvr
./bin/rove-runtime replay --input room.rvr
./bin/rove-runtime graph --count 6 --depth 2 --every 3 --pace-ms 150
```

最后一条命令应显示 `produced=6  delivered=3  dropped=3  rejected=0  high_water=2`。加上 `--policy reject` 后，队列保留原有样本，拒绝 3 次新写入。加上 `--json` 可得到逐行 JSON 事件。在回放页点击“打开 .rvr”，选择刚录制的文件。

## 预测只用于合成仪表盘

运行 `bin/rove-preview --model trend --scene step --count 180 --trace`。默认 hold 保留上次实测。trend 和 seasonal 明确启用预测，分别使用趋势和历史周期。每帧分列观测、预测和校正，oracle_c 仅供事后评分。任何预测都不会写入 ROS 话题或 RVR 文件。[预测实测与失败场景](docs/PREVIEW.md) · [时间可见性反例](docs/RFC-001.md) · [队列实测](docs/QUEUES.md)

## 按用户安装与回滚

Windows 解压后打开 **RoveSetup.exe**，可选非系统盘的新目录或空目录。桌面、开始菜单、登录启动都默认关闭。Linux 通过 `bin/rove-manage` 安装到独立目录，可按需添加用户级桌面入口。两个平台都保留便携启动方式。请先核对发布摘要，软件尚未签名。详见[分平台安装、校验与回滚](docs/INSTALL.md)。

![Windows 原生安装器，真实启动画面，未选择目标目录](docs/images/setup-zh.png)

## 源码构建

准备可信的 C++17 GCC 兼容编译器和 Python 3.10 以上版本。Windows 使用带 windres 的 x64 MinGW-w64。原生 CLI 独立运行，无需 Python。构建脚本串行工作，不下载依赖，不写全局配置。

```powershell
py -3 -I -B tools/build.py --test
.\build\windows\rove-runtime.exe demo --count 4
py -3 -I -B tools/link.py --exe build/windows/rove-runtime.exe --count 32 --lose-ack 5 --restart-at 12
```

```sh
python3 -I -B tools/build.py --test
./build/linux-native/rove-runtime demo --count 4
python3 -I -B tools/link.py --exe build/linux-native/rove-runtime --count 32 --lose-ack 5 --restart-at 12
```

最后一条命令会启动专属子进程，丢弃一次确认，并在第 12 条消息发送前停止测试子进程。新进程从确认点恢复，最终 JSON 中应看到 32 条确认和 1 次重启。[安装、卸载与回滚指南](docs/INSTALL.md)

## 已实现的范围

![原生架构思维导图与支持边界](brand/architecture.svg)

- 单线程调度，支持节点命名空间、发现、生命周期、轮询、只读温度消息、每个读端独立的有界队列。
- 只读健康检查、带校验的时间参数、可取消的采样任务。提供房间与虚拟温室两种仿真。
- Python 父进程与 C++ 工作进程通过私有管道通信，使用 48 字节帧、校验和、确认与有限重试。崩溃前未确认的样本可能重复投递。
- 终端节点图、输入记录、确定性数据回放与双语浏览器诊断页。可直接阅读 [C++ 示例](examples/room.cpp)和[协议说明](docs/PROTOCOL.md)。

![原始输入、投递、背压与回放数据流](brand/flow.svg)

## 性能实测

同一台 i7-12700H 笔记本，每条路径五轮。下表按列取各轮统计量的中位数。进程内从发布计到取出，跨进程为 Python 与原生程序的完整往返。吞吐包含校验开销。Windows 计时精度限制了对亚微秒差异的判断。

|平台|路径|p50 / p95 / p99 微秒|条/秒|
|---|---|---:|---:|
|Windows 11|进程内|0.100 / 0.100 / 0.200|8,843,547|
|Windows 11|管道往返|18.700 / 46.100 / 72.700|41,337|
|Ubuntu · WSL 2|进程内|0.038 / 0.040 / 0.040|15,100,527|
|Ubuntu · WSL 2|管道往返|32.184 / 47.373 / 70.146|28,218|

WSL 2 管道往返的单轮 p99 在 68.412–79.315 微秒间变化。请结合[完整报告中的 CPU、内存、对照与可靠性口径](docs/RESULTS.md)和 [40 轮记录](evidence/trials.jsonl)解读。另有[同消息 Jazzy 对照](docs/PAIRED.md)，范围只涵盖隔离 Linux 虚拟机的进程内投递。

## 兼容边界

|对象|本版证据|
|---|---|
|SDK v0、RVF 1.0、RVR1|双端原生构建、文件互读与独立黑盒测试|
|ROS 1 Noetic|[发布后隔离实测](docs/NOETIC.md)双向各 20 条合成温度消息、Trigger、Empty、受控重连。alpha.4 仍仅含离线映射|
|ROS 2 Jazzy|alpha.1 的映射为离线验证。发布后 [独立 Jazzy 环境](docs/ROS2.md) 收发合成温度各 1,000 条，100 次 Trigger 查询成功|
|ROS 原生协议、外部插件、源码与 ABI 兼容|不支持直连或加载外来插件，适配器能力单列|
|真实硬件、硬实时、macOS、移动端、跨机传输|本版未验收|

[兼容矩阵与真实验收方案](docs/COMPATIBILITY.md) · [安全边界](docs/SECURITY.md) · [决策记录](docs/DECISIONS.md) · [更新记录](CHANGELOG.md) · [贡献规范](CONTRIBUTING.md)

## 项目归属

**TechABJ** 个人项目 · [zeruik@qq.com](mailto:zeruik@qq.com)。原创部分采用 [MIT](LICENSE) 许可证。[声明](NOTICE) · [依赖许可](docs/DEPENDENCIES.md) · [SBOM](SBOM.cdx.json)

项目与 ÉTS Capra 的 Rove 机器人及 Path Robotics 的 Rove 系统无关联。请使用完整项目名称和 `rove-runtime` 命令。详见[名称初查与品牌规范](docs/BRAND.md)。
