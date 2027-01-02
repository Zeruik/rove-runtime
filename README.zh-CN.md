<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

# 用本地仿真理解机器人消息传递

[English](README.md) · **[从零开始 · Windows / Linux](docs/START.zh-CN.md)** · [下载 Room SDK 预览 2](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2) · [版本与验证范围](docs/ROOM-TRIAL-MATRIX.md)

第一次接触 Rove？从仓库源码[用一条命令试读软件批次](docs/FIRST-BATCH.md)。把读者允许的年龄从 8 毫秒改成 9 毫秒，看看同一条消息为什么从过期变为可用，而原始记录毫无变化。无需安装 ROS 或连接设备。

同一条流交错写入多类消息时，可试用[仓库源码中的 RN1 写端检查](docs/RN1-ORDER.md)。原包不需要升级。

仿真时钟重启后，两批数据可能完全一样。用[按代回读示例](docs/RN1-EPOCH.md)查看当时能看到哪一批、是否已经过期。

用[限定读者的离线窗口](docs/READER-WINDOW.md)查看为什么一条观测对指定读者当时合格，本地引用却可能已过期。

如果已经下载了 Room SDK，可用 C++ 发布合成温湿度，用 Python 订阅六轮、查看 12 条记录，再试一次旧档回读。两条路径均需 Python 3.10+ 和 C++17 g++。

[第一课](docs/FIRST-BATCH.md)用软件批次演示过期与历史回读。[第二课](docs/FIRST-RESULT.md)从需求、能力和结果有效期讲起。[Debian 实操](docs/ROOM-TRIAL-MATRIX.md#debian)用两代发布包演示切换与回退。请留意两条第 4 组样本，恰好达到有效期就标为迟到。[缓存对照](docs/DEMAND-RESULTS.md)保留了前缀实现的耗时反例。

[历史槽位初始化与本机复验](docs/DEMAND-INIT.md) · Debian 上两种缓存的逐窗双读请求 p99 均连续八轮变差。候选只在独立构建副本中测试，不改默认路径。

[逐窗双读尾延迟诊断](docs/DEMAND-TAIL.md) · 后续小规模对照中，同一程序的波动足以盖过原先几纳秒的变化，原因仍未确定。保留早前全部负结果。

[结果历史 · 单文件 C++17 示例](examples/result_history/README.md)演示两个同为五个词的结果，哪个仍然有效，哪个只能作为历史回读。另存的代际下限能拦住旧表，但无法识别所有依据一起回退。

**选择版本** · [运行时 alpha.5](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.5) 是已发布的预览。Room SDK 是独立源码包。主分支 alpha.6 仍暂停发布。[兼容矩阵](docs/COMPATIBILITY.md)列出已验证的 ROS 接口。组合、能力、派生结果、契约和资源策略实验默认关闭。

<details>
<summary>更多 SDK、开发实验与历史证据</summary>

[Room SDK 1.0.0-preview.2](docs/ROOM-KIT-2.md) · 独立本地源码包，支持双源合成观测、只读统计、可取消任务与表格预览。

[本地温湿度 SDK 与命令行指南](docs/ROOM-CLI.md) · 源码候选，默认不写历史，支持显式配置恢复。

[记录器中断实验](docs/ROOM-CUTS.md) · 区分记录缺口、写入回执和处理未知，独立验证旧档。

[订阅进程中断与重连](docs/ROOM-RESUME.md) · 本地 C++ 与 Python 示例，记录进程持续运行。

[跨进程续读](docs/ROOM-RESTART.md) · 只读历史分页与可选会话回执核验。

[普通订阅生命周期](docs/ROOM-LIFECYCLE.md) · Preview 2 可选 C++17 与 Python 源码扩展。

[观测提示只读审计](docs/ROOM-HINT.md) · 仅供源码实验，默认普通观测。

[观测 SDK v1 预览 2](docs/ROOM-SDK.md) · [独立实包验收](docs/ROOM-SDK-ACCEPTANCE.md) · C++17 发布、Python 订阅和可选 Node 只读 MCP 客户端。默认只记录原始归档。

[观测 SDK v1 源码预览](docs/OBSERVATION-SDK.md) · [独立包验收](docs/OBSERVATION-ACCEPTANCE.md) · 默认普通本地订阅，历史补读单独计数。

[交付契约 v1 SDK 与命令行](docs/DELIVERY.md) · [跨线程慢读者](docs/WORKER.md) · [批量事件唤醒](docs/WAKE.md) · [独立显示观测 · 仅源码](docs/VISIBILITY-GUARD.md) · [监督者失效与恢复 · 仅源码](docs/SUPERVISOR.md) · [Python 档案与通知读取器](docs/HANDOFF.md) · [C++ 到 Python 逐帧读取](docs/RFC-006.md) · [持久消费回执](docs/RFC-007.md) · [H4](docs/LOCAL-SDK.md) · [H5 本地 SDK 预览](docs/LOCAL-CANDIDATE.md) · [完整扫描与局限](docs/HISTORY-SCAN.md)

[English](README.md) · [SDK](docs/SDK.md) · [安装后订阅、录制、回放与诊断](docs/LESSON.md) · [兼容矩阵](docs/COMPATIBILITY.md) · [实测报告](docs/RESULTS.md) · [下载版本](https://github.com/Zeruik/rove-runtime/releases)

</details>

## 运行时 alpha.5

**[H4 Preview 1 本地录制 SDK](docs/LOCAL-SDK.md)** · 独立、未签名的 C++17 与 Python 源码包。请使用专用附件 `rove-local-sdk-h4-preview.1.zip`。GitHub 自动源码包包含整个研发仓库。

运行时 **0.1.0-alpha.6** 仍拒发。[D6 显示实验](docs/SUPERVISOR.md) 未通过严格到期要求。H4 不包含该监督器或显示到期执行路径。已发布的运行时仍为 alpha.5。

虚拟房间突然升温时，显示端和记录器分别看到了什么？显示端错过第 5 条观测，第 6 条重连，第 19 条后撤销订阅。记录器保留全部 20 条测量。整个过程离线运行，无需设备、ROS、监听端口或后台服务。

**alpha.5 新增** · 运行 `bin/rove-notify` [逐条查看室温通知](docs/NOTIFY.md)。[RDN1](docs/RFC-004.md) 通过独立的有界管道传递订阅意图、通知和可选提示。[C++17 显示接口](include/rove/display.hpp) 核对字段授权、撤销与过期。归档与未确认观测继续使用普通订阅。[慢订阅恢复](docs/RESUME.md)仍需显式启用。

**预测默认关闭。** 显式加上 `--velocity` 后，恒速外推在突变前给出 21°C，下一条实测为 23°C。程序报告 2°C 残差并停止推测。[早期复验](docs/PPC-RESULTS.md)中恒速外推在 54 项比较中有 24 项误差上升。[PPC-3](docs/PPC3-RESULTS.md) 各替代方案均未通过全部门槛。[PPC-4](docs/PPC4-RESULTS.md) 每个平台都有 36 组中的 12 组超出局部字节预算。提示不写入测量档案，不进入 ROS 话题，也不触发外部动作。

**存储与恢复** · 通知示例先写入独占临时文件，同步内容，再生成 room.rvr，拒绝覆盖已有文件。已有安装缺少日志时停止操作。检查磁盘访问，依次运行 status 和 verify。若仍失败，保留原目录并另选空目录安装。参阅[恢复指南](setup/MANAGER.md)。

下方查看器和安装器截图来自 alpha.2。性能表沿用原测试版本。Windows 和 Linux 包均未签名，解压前请对照 SHA256SUMS.txt 校验下载文件。

![实际录制的虚拟温室曲线，当前定位在第 112 帧](docs/images/replay-zh.png)

截图取自真实运行的离线回放页。内置虚拟温室共有 180 条数据，第 112 秒的读数为 **24.28 °C**。解压后直接用浏览器打开 [site/index.html](site/index.html)，可拖动时间线、逐帧前进、切换语言或载入自己的记录。载入前会校验完整文件，数据留在本地。

## 第一次运行

请以发布页实际列出的版本和 SHA-256 清单为准。alpha.4 及更早版本不含 rove-notify。以下命令从核验后的 alpha.5 便携包解压目录运行，在旁边新建独立数据目录。请使用尚不存在的目录名。源码包先执行[源码构建](#源码构建)。使用管理器安装时，记录须另存到版本目录之外。

**Windows PowerShell**

```powershell
.\bin\rove-runtime.exe about
.\bin\rove-notify.exe
$bin = (Resolve-Path .\bin).Path
$data = New-Item -ItemType Directory ..\rove-room-data -ErrorAction Stop
Push-Location -LiteralPath $data.FullName
& "$bin\rove-notify.exe" --velocity --save
& "$bin\rove-runtime.exe" replay --input room.rvr
Pop-Location
.\bin\rove-runtime.exe graph --count 6 --depth 2 --every 3 --pace-ms 150
```

**Linux**

```sh
./bin/rove-runtime about
./bin/rove-notify
bin="$PWD/bin"
mkdir ../rove-room-data && (
  cd ../rove-room-data &&
  "$bin/rove-notify" --velocity --save &&
  "$bin/rove-runtime" replay --input room.rvr
)
./bin/rove-runtime graph --count 6 --depth 2 --every 3 --pace-ms 150
```

运行 `bin/rove-notify --velocity --at 8` 可定位阶跃校正。将 8 换成 5、19 或 20，分别查看失联、撤销和最后一条观测。每次保存请选择新工作目录。回放页打开 room.rvr 时只显示测量值。运行 `bin/rove-notify --budget 144`，观察只容纳订阅意图和关闭消息的最低通知预算。

最后一条命令应显示 `produced=6  delivered=3  dropped=3  rejected=0  high_water=2`。加上 `--policy reject` 后，队列保留原有样本，拒绝 3 次新写入。加上 `--json` 可得到逐行 JSON 事件。在回放页点击“打开 .rvr”，选择刚录制的文件。

### 对照新版源码的显示策略

运行 `rove-notify --help`，确认同时列出 `--display` 和 `--fallback`。[旧提交 4969d6d](https://github.com/Zeruik/rove-runtime/tree/4969d6d) 不含这两个选项，必要时请先[从新源码构建](#源码构建)。在可执行文件所在目录运行以下命令。Windows 将 `./rove-notify` 改为 `.\rove-notify.exe`。

```sh
./rove-notify --at 5
./rove-notify --velocity --at 8
./rove-notify --budget 144 --at 1
./rove-notify --budget 144 --fallback --at 1
```

第 5 条失联时，显示端应继续显示仍新鲜的第 3 条观测。第 8 条应同时保留 +2°C 校正并送达 23°C 实测。预算只有 144 字节时，通知流在第 1 条关闭并清空显示值。只有显式启用 `--fallback` 才允许另行传递普通观测，失联和撤销仍然有效。

三种二进制输出分别运行。`--record` 输出完整的 20 条 RVR1 观测，`--events` 输出 RDN1 控制事件，`--display` 输出选定的原始 RVF1 帧。[字节核算](docs/NOTIFY.md)同时计算三者。保持模式和普通投递均为 1,840 字节，恒速模式为 2,128 字节。有限样例**没有净流量节省**。[验收记录](docs/DISPLAY-ACCEPTANCE.md)

## 预测只用于合成仪表盘

运行 `bin/rove-preview --model trend --scene step --count 180 --trace`。默认 hold 保留上次实测。trend 和 seasonal 明确启用预测，分别使用趋势和历史周期。每帧分列观测、预测和校正，oracle_c 仅供事后评分。任何预测都不会写入 ROS 话题或 RVR 文件。[预测实测与失败场景](docs/PREVIEW.md) · [时间可见性反例](docs/RFC-001.md) · [队列实测](docs/QUEUES.md)

## 按用户安装与回滚

Windows 解压后打开 **RoveSetup.exe**，可选非系统盘的新目录或空目录。桌面、开始菜单、登录启动都默认关闭。Linux 通过 `bin/rove-manage` 安装到独立目录，可按需添加用户级桌面入口。两个平台都保留便携启动方式。请先核对发布摘要，软件尚未签名。详见[分平台安装、校验与回滚](docs/INSTALL.md)。

![Windows 原生安装器，真实启动画面，未选择目标目录](docs/images/setup-zh.png)

## 源码构建

准备可信的 C++17 GCC 兼容编译器和 Python 3.10 以上版本。Windows 使用带 windres 的 x64 MinGW-w64。原生 CLI 独立运行，无需 Python。构建脚本串行工作，不下载依赖，不写全局配置。

```powershell
py -3 -I -B tools/build.py --test
.\build\windows\rove-notify.exe
py -3 -I -B tools/link.py --exe build/windows/rove-runtime.exe --count 32 --lose-ack 5 --restart-at 12
```

```sh
python3 -I -B tools/build.py --test
./build/linux-native/rove-notify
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
|RDN1 v1.0|[本地显示追踪、管道及存储检查](docs/NOTIFY.md)。无 ROS 映射|
|ROS 1 Noetic|[隔离实验](docs/NOETIC.md)双向各 20 条合成温度消息、Trigger 与 Empty。另测 Master 重启和工作进程中断，确认结果未知时停止|
|ROS 2 Humble|[隔离冒烟测试](docs/ROS2.md)双向各 30 条温度消息与 Trigger|
|ROS 2 Jazzy|[独立仿真实验](docs/COMPATIBILITY.md)覆盖 Temperature、Trigger 与 Imu，检查进程重启、时间戳和序号|
|ROS 原生协议、外部插件、源码与 ABI 兼容|不支持直连或加载外来插件，适配器能力单列|
|真实硬件、硬实时、macOS、移动端、跨机传输|本版未验收|

ROS 结果来自独立环境中的指定源码版本。包内仅附适配器源码，不含 ROS 运行时。Noetic 已结束维护，旧代码只在隔离实验环境中运行。

[兼容矩阵与真实验收方案](docs/COMPATIBILITY.md) · [安全边界](docs/SECURITY.md) · [决策记录](docs/DECISIONS.md) · [更新记录](CHANGELOG.md) · [贡献规范](CONTRIBUTING.md)

## 项目归属

**TechABJ** 个人项目 · [zeruik@qq.com](mailto:zeruik@qq.com)。原创部分采用 [MIT](LICENSE) 许可证。[声明](NOTICE) · [依赖许可](docs/DEPENDENCIES.md) · [SBOM](SBOM.cdx.json)

项目与 ÉTS Capra 的 Rove 机器人及 Path Robotics 的 Rove 系统无关联。请使用完整项目名称和 `rove-runtime` 命令。详见[名称初查与品牌规范](docs/BRAND.md)。
