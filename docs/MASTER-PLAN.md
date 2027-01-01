# Rove Runtime · TechABJ · 施工书 / Build plan

Goal · An original offline-first robotics middleware for civilian research, education and software simulation. The first target is a reproducible alpha. These are gates, not completion claims. See [STATUS](STATUS.md) and [DECISIONS](DECISIONS.md).

目标是让开发者从干净源码运行合成温度传感器、识别丢包及背压、在隔离的进程间传递同一消息、记录并复现结果。所有实测均为纯软件。不得接设备、发执行器命令或加入武器功能。核心由本项目原创，禁止把 ROS 内核、分支或重命名组件当成自有实现。只在明确许可和审核后采用基础依赖、开放标准和隔离适配器。

|编号 / Target|依赖|实现与现场验收 / Acceptance|风险与备用方案 / Fallback|
|---|---|---|---|
|D1 范围与研究|无|读任务书，确认名称、官方接口、许可、威胁、基准口径及决策记录|同名须限定品牌。未核实项保留未知|
|D2 内核|D1|原生 C++ 节点、命名空间、类型、注册与发现、调度、发布订阅。验证生命周期和队列满时的可重复行为|先单线程确定性调度，拒绝未定义并发|
|D3 进程边界|D2|本地隔离 IPC、独立协议、确认与重连、CLI 实时图。启动两个真实进程，验证截断、乱序、断开恢复与取消|首版使用继承管道，无可访问控制端口。独立网络与共享内存另测|
|D4 开发者路径|D2|服务、校验参数、模拟时钟、简化 QoS、可取消任务与 SDK。独立编译示例并验证边界|明确支持子集，无硬实时承诺|
|D5 可观测与桥接|D3,D4|记录与回放、图形诊断、合成样例，验证 ROS 2 温度消息与查询的映射|无 ROS 时仅报告离线契约测试，单列实机验收步骤，禁止替代真实 ROS 结果|
|D6 验证|D3–D5|Windows 与独立 Linux 原生构建、实际入口、跨端字节互读、失效恢复、版本回归、负载和独立复核|同机同进程数、负载、暖机、批次、QoS 才对比。缺基线标为未测|
|D7 发布|D6|双语 SDK、安装和卸载、真实截图、架构与数据流图、品牌、变更、隐私、安全、版权、SBOM、校验清单、干净重建，核对仓库后发布 alpha|无权限则保留本地可复现候选和明确阻塞，禁止覆盖已有仓库或公开私有材料|
|R1 互操作|D7|隔离 ROS 2 发行版/RMW 逐项测 topic、服务、QoS。ROS 1 在另一隔离环境复测。记录差异与降级|不加载未知二进制，按许可源级移植或重写，不将映射等同协议或 ABI|
|R2 演进|D7|按实测优化复制、排队、内存与安装。扩展共享内存、跨机认证传输、动作、SDK 与插件隔离|每项独立可关闭，测量退化即停止推广，保留可用旧版本|
|R3 稳定线|R1,R2|分离稳定分支、冻结 API/协议/记录样本，测试旧读新、新读旧、迁移和回滚|不兼容先复现、记录最小输入及指标，默认拒绝危险降级，保留前版与原始记录|

## Release discipline · 交付约束

- 每次恢复先读本文件、STATUS、DECISIONS 和 git status。每阶段保存真实命令、环境、成功和失败证据。用独立解析器与干净导出交叉验证，记录未覆盖项。
- 临时品牌 Rove Runtime，由 TechABJ 个人持有，公开联系 zeruik@qq.com。仓库、二进制及包名优先 rove-runtime。发布前复查 GitHub、包索引与商标，同领域已有同名产品，不主张排他或已获法律许可。
- API、线协议、记录格式与插件契约分别编号。发布门槛包括版本对齐、前一格式固定向量、未知版本拒收、可验证回滚和依赖清单。稳定分支仅在达到稳定门槛时建立。
- 默认离线，仅使用合成数据。Windows/Linux 均从源代码编译。单作业、限制迭代与内存，不更改全局环境。首周不覆盖 macOS、移动端、真实硬件或整个 ROS 生态。

## After the initial acceptance / 独立 alpha 验收之后

|Track|Dependencies and executable exit criteria / 依赖和验收|
|---|---|
|R4 · Ordinary sensors|First prove real ROS 2 Temperature in both directions with an independent native endpoint. Then add synthetic IMU using documented units, frame, quaternion and covariance handling. No entity control. Separate ROS 1, ROS 2, RMW and release baselines.|
|R5 · Event interchange|Publish a versioned, read-only event envelope for independent visualization and verification. Use sequence, simulation time, schema, source digest and record position. Reject unknown versions and test replay equivalence. No cross-project imports, writes, coupled release schedule or shared state.|
|R6 · Latency and pressure|Retain per-platform matched local and IPC baselines. Measure fan-out and memory allocations before adopting pools, optional low-copy shared memory or scheduling changes. Test burst and sustained rates, backpressure, deadlines, loss, duplicates and restart-to-first-delivery.|
|R7 · Multi-host|Only after opt-in security review and authorization. Pin host hardware, link, clocks, payload, QoS and process count. Report RTT without halving, or one-way with clock error bounds. Include CPU, memory, p50/p95/p99, useful throughput, drops, reordering and recovery windows. Dispatch no control traffic to external devices.|
|R8 · Compatibility lines|Maintain old-reader and new-reader fixture suites, typed errors, source and runtime version matrix. Write migrations into new files, verify field equivalence and rollback using original readers. Keep release tags immutable.|
|R9 · Diagnostics and install|Audit event provenance, isolation, anonymous local operation and byte-level evidence. Test update, rollback and removal on clean Windows and Linux installations. Publish measured regressions and known unsupported combinations.|

跨项目协作只通过明确版本的只读事件接口开展。未经授权不得读取其他项目工作树。先保证温度互通的独立证据，再扩展合成 IMU 与其他民用传感器。涉及网络或设备必须有单独评估和授权。

## Continuous work / 持续改进 · 2026-12-27

The product owner requested an ongoing engineering cycle. Keep the verified independent alpha, preserve history, then discover the next high-impact problem from real use. For each change record observation → hypothesis → matched experiment → decision → implementation → regression → independent check → rollback. A release is a checkpoint. Never infer completion from a schedule or a test count.

|Priority / release track|Scope and release gate|Fallback and stop condition|
|---|---|---|
|P0 · 0.1.0-alpha.1|Reproducible native kernel, SDK, CLI, both portable archives, bilingual offline inspection, safety and source release. Verify real startup, failed output, restart, cancellation and records from clean paths|Leave unsupported features explicit. No account ambiguity, private files, unverified assets or unmatched claims|
|P0 · next alpha|Separate Windows and Linux user installation. Select destination including non-system drives, distinguish program, configuration, cache, recordings and projects. Verify checksums, first run, preexisting files, interrupted upgrade, restart, rollback, removal and data preservation in fresh test roots|Keep portable path. Do not alter the development host's global settings. No implicit login items, driver or privileged install|
|P0 · integration evidence|Cross-platform CI. Pin official ROS 2 distribution and RMW in a disposable offline execution environment, verify both directions with a read-only simulation. Keep native and ROS artifacts distinct|Refuse network exposure, untrusted builds and paid capacity. Report absent runtimes separately|
|P1 · measured runtime|Experiment with allocation, immutable payload reuse, batching, depth, scheduling, wakeups and IPC. Compare p50/95/99, throughput, recovery, CPU, peak RAM, startup and offered-load loss with integrity checks|No regression hidden behind averages. Retain the existing implementation and golden vectors until gates pass|
|P1 · desktop experience|Windows x64, Win10/11, ARM64 as available. DPI, Chinese, spaces, long paths, relocations, concurrent versions, no GPU and offline launch. Optional desktop and menu shortcuts, login start off, protocol and file handlers opt-in only. Inspect real UI and rollback failure injection|Only change explicitly selected user integration. Only remove app-owned, unmodified files. Require specific informed choice for any personal data deletion|
|P1 · Linux native|Test headless and X11/Wayland separately. XDG per-user paths, launcher, desktop integration and optional login startup. Evaluate tar.gz, deb, rpm and AppImage by distribution and ABI. Record Ubuntu, Debian, Fedora and Chinese Linux derivatives separately for x86_64 and ARM64|No unverified platform claims. Avoid adding package-manager or graphics dependencies to the core|
|P2 · updates|Stable and prerelease channels, explicit check/update feedback, no hidden transfer of secrets, validate source and checksum or authorized signature, retain previous version. Rehearse failed update, offline, restart, migration and uninstall with an external user file|No fake signatures. No signing keys requested. Never run a command from a remote manifest|
|P2 · diagnostics|Measure startup, CPU, memory, frame timing and p95 interaction under high DPI, large records and software rendering. GPU, VRAM and power only with actual instrumentation. Evaluate vendor technologies under license, size, API, OS and quality constraints|Native SVG first. DLSS, FSR and XeSS stay out of message processing. Never alter sensor values, timing evidence or protocol bytes for display|

历史缺陷和失败复现不得因修复而删除。验收以真实入口、可解释结果与回退为准。每次恢复先看进度、历史与工作树，再自行决定下一项高收益工作。发行后继续测量、复核和修正，避免无依据地加入复杂依赖。

## R10 · Prediction–Publication–Correction / 预测—发布—校正

优先级 P1，依赖 D7 的已验证原生基线和 R6 的测量能力。按 [RFC 001](RFC-001.md) 先做单机纯合成仪表盘实验，采用独立预测类型、来源序号、目标时间、有效期、误差、模型版本、可选订阅与到达校正。实测链路权威且不变。对照保持上次实测、趋势、历史周期，实测延迟、准确性、资源、字节、偏钟、丢包及失准回退。若收益不清楚或出现退化，保留关闭状态与原始记录。普通 ROS 桥不传播预测，禁止预测直接授权实体动作。

R10.1 · 用 980/985、990/1008、1010/1016 毫秒的合成采集与可见时刻检验 1000 毫秒决策。按可见时间的保持预测误差必须为 4 °C，按采集时间泄漏未来数据的负对照为 0 °C。迟到消息不可重写已发布预测。

### R4.1 / R8 · Post-alpha.2

- 按 ADR 014 在临时目录验证替换前取消、临时文件缺失、提交后中断、锁冲突和数据保留。保留共享盘缺失与 ENODATA 两条独立记录。下一步在独立 Linux 文件系统及不同 WSL 版本比较同一探针，捕获失败的系统调用后再评估修复。
- 按 ADR 015 用 Jazzy 标准 Imu 和独立 Python 对端做隔离交换。下一步用独立时钟与会话重启注入丢包和乱序，验证超时后恢复。没有实测证据前不扩大到其他发行版、设备、ROS 1 或通用桥接。

### R4.2 · 故障与重连

验收以同一完整提交号的 Windows、Ubuntu 作业和独立 Jazzy 日志为准。实际共享盘异常、人工缺失、系统调用注入分别记录。下一步覆盖首次安装与卸载收尾时日志缺失、跨会话陈旧数据及发现超时。若生成新版包，另验包内程序、升级回滚、隐私及许可清单和公开下载摘要。

### R4.3 · 教学入口

从已安装的 SDK 订阅、录制、回放和诊断固定温度流。将独立合成 IMU 经公开 CSV 接口交给 Kinet，记录丢样和到达时间边界。后续检查更多编译器和异常中止时的部分记录。旧版 ROS 1 仅在已有合规隔离环境可用时验证，禁止复制其他项目的工作树或资产。

### R4.4 · 独立客户端读回

固定 Kinet 0.2.2 平面夹具。用独立的 Windows 与 Linux 订阅客户端核验两个时间、序号、加速度、回放摘要与录制摘要。外部程序互通证据和 CI 离线反例分列。未验证普通用户记录或实时连接，后续按实际需求再扩大范围。

## 预测订阅回归

按 RFC-001 保留四种策略、迟到与方向反转夹具，核对观测一致性和处理成本。下一步单独验证间隔抖动与连续丢失时的恢复。Humble 温度和 Jazzy IMU 分开验收。保持 alpha.3 冻结。

PPC-2 已按预注册条件停止晋级。后续若开发漂移诊断，先验证能否向订阅者解释拒绝原因，另设留出场景，保持准确时序和默认关闭。

有界队列恢复已完成源码与旧 SDK 对照。节点和主题注册分配失败也已复现并修复。独立新实包验收待定。保持预测关闭。

Alpha.4 候选以显示副本与归档隔离为门槛，验证旧记录、跨版本回滚、两平台实包及独立 Jazzy 通信。保留 PPC 停止条件。

Noetic 先完成隔离双向温度、只读服务和受控重连，单列回环实验与离线映射。长期资格测试、Master 中断与独立时钟重置仍未验证。不分发已停止维护的运行时。

已验证 Noetic 空闲会话间 Master 进程中断与显式恢复。下一步先定义传输中断时未确认样本的处理和取消规则，再验证带载恢复。保留隔离边界和 PPC 停止条件。

主线 [RFC 002](RFC-002.md) · PPC-3 先冻结实验。P3.1 四类事件、需求授权与撤销。P3.2 仅内存推测、预算与时钟防护。P3.3 温湿度五策略、全量记录与回放。P3.4 两平台独立核验后按门槛保留或停止。Noetic 工作进程中断另见 [实验](NOETIC.md)。

P3.1–P3.4 完成源码实验与复核，未晋级。[报告](PPC3-RESULTS.md)。P3.5 待验证长时间有限内存、多订阅撤销隔离和预算耗尽，保留普通观测回退。

P3.5 完成固定容量 C++ 接口、双读者回放与到期回归。P4 [冻结](RFC-003.md)及[实测](PPC4-RESULTS.md)完成，因成本停止。后续先研究不改变原始观测的通知存储成本，另开假设，禁止重用本轮测试集调参。

N1 [通知协议与室温示例](NOTIFY.md)实现并完成本地双平台验证。下一门槛为并发显示开销、长期流式背压和中断存储恢复。未通过实包与发布审查前维持源码预览。

N2 · 完成独占暂存、失败重试、逐帧浏览和冲突保护。仅用于固定室温示例。候选实包按发布检查表验收。后续的持续传输和并发显示需单列测量。

N3 · 固定显示契约与逐订阅者降级。复核首个失败候选、保留旧数据，按同一规则统计完整档案与显示字节。后续 N4 单独验证连续实时输入、慢读端阻塞和实际呈现期限，禁止从离线回放推断实时性。

N4 · [连续显示实测](CONTINUOUS.md)已保存。N5 另行预注册进程局部定时器实验，优先定位 Windows 派发前超时。不得调整 20 ms 门槛或全局计时精度。慢端仍需单独解决关键变化可见与界面主动清空问题。

N5 · [局部等待 A/B](TIMER.md) 已按预注册完成。N6 先验证慢端重连后的历史缺口可见性、过期拒绝、容量上限和授权撤销。维持原 20 ms 期限，补读不得回填及时率。

N6 · [慢端恢复](RECOVERY.md)已实测。N7 评估按需提供历史证据，区分当前读数、变化通知、获授权补读和明确拒绝。固定容量、过期撤销、实时与历史评分、完整字节均保留。不得因健康读者节省字节忽略慢端错过的关键变化。

N7 · [按需证据](DEMAND.md) 已实测。后续先验证请求延迟跨越下一次派发时的拒绝和有限保留窗口成本。不得通过延长授权或归档旁路改变原契约。

D1 · [Delivery v1](DELIVERY.md) 在 TypedRuntime 上分离多类型观测、有限状态和历史。双平台完成合作式暂停验证。D2 待验跨线程生产者与独立慢读者，重点限制每轮历史请求量、测试注销竞争与断流清屏。不能用历史填补实时失败。

D2 · [跨线程慢端](WORKER.md) 已验证。D3 先冻结同一工作负载和最旧优先对照，检验事件唤醒能否降低 CPU，单列撤销唤醒和漏唤醒。

D3 · [事件唤醒](WAKE.md) 已完成对照。D4 待验证独立显示截止时间与断流清屏，保留 Windows 唤醒前超期和总时延回退证据。

D4 · [独立显示租期](DISPLAY-LEASE.md) 已实测。后续优先验证独立渲染看门机制、失效状态可见时长和提前撤下的可用性代价。禁止调整本轮验收条件。

D5 · [独立监督与原始采样](VISIBILITY-GUARD.md) 已检验源端和线程阻塞。D6 待验证监督进程暂停时的显式降级和可用性代价，不将独立计时器当作硬实时保证。

D6 · [监督者失效与恢复](SUPERVISOR.md) 已记录。下一步仅按实际接收批次及序号水位验证恢复，未知未来输入不得推定已到达。保持原期限与拒发门槛。

[H1](HANDOFF.md) · 完成旧包跨语言离线交接。下一步独立验证分块输入、背压和撤销，保持权威档案可单独读取。D6 独立诊断，alpha.6 暂缓。

[H2](RFC-006.md) · 已验证逐帧交接与跨平台旧档案中断重接。后续区分应用重启与生产者重启，先设计绑定档案的持久游标和失败回退，禁止静默跳过未确认项。

[H3](RFC-007.md) · 已验证消费进程重启与未知状态处理。下一步研究完整旧日志回退检测的独立可信水位和容量耗尽时的归档迁移，保留原日志。

[H4](H4-ACCEPTANCE.md) · 独立源码包整合与旧日志回退已实测。未来放行需双平台 CI、指定 ROS 回归、正式包生命周期和完整公开审查，不替换 alpha.6。

H4 Preview 1 · 专用源码附件独立验收，不发 alpha.6。公开前核对完整提交、双 CI、旧资产、源码归档与附件。公开后匿名回下载核验。

[RN1](NODE-V1.md) · RN1 多类型本地订阅与历史边界已实测。下一步明确生产结束确认与隔离进程成本，旧接口回归后再评估。

[RN1 completion](NODE-V1.md) · 实测生产结束、撤权和 H4 大档案重连。下一步评估只读已核验快照复用的身份、失效和成本，保留全档回退。

[RWI1](WINDOW.md) · 固定大档的全档核验与窗口接续已分开验收。下一步实测连续跨块读取、消费者边界和旧日志迁移成本。

[RCS1](RCS1.md) · 全档核验后按需连续接续及 H4 整档日志迁移已实测。下一步核算长扫描及子进程切换代价。

[Local SDK scan](HISTORY-SCAN.md) · 已验证长扫描和短读的成本差异，整合 RN1/RWI1/RCS1 独立源码候选。下一步验证固定预算内复用子进程的收益与隔离成本。

[H5](HISTORY-SCAN.md) · H5 独立源码包验收，核对双 CI、标签、自动源码归档和匿名回下载。冻结 H4 与 alpha.5。

[RGD1](RFC-008.md) · 跨进程主题发现与生命周期实测完成。后续评估多发布者、会话代次和不同读者的背压隔离。

[RFM1](RFC-009.md) · 单录制者、多读者有界队列与重连已实测。下一步验证独立事件循环或进程内阻塞读者隔离，区分主机时间和模拟时间。

[Local SDK](RFC-010.md) · 本地 SDK 已隔离单个阻塞回调。全线程突发流交付不足。下一步在同样序列和预算下分开比较有节拍与突发源、回调切换与纯计算负载，不能把缺口计成功。

[RFC 011](RFC-011.md) · 补读与实时接口分离，固定突发和有节拍源完成对照。后续只在新场景验证批量消费与有界确认，保留普通订阅。

[Observation v1](OBSERVATION-ACCEPTANCE.md) · 普通观测接口 v1 为本地独立源码候选。保留原协议，H5 只交换 RN1 已封存历史。公开前仍须确认最终提交的独立 CI、整树和公开归档。

[RRH1](ROOM-FIELDS.md) · 先固定离线湿度单位和时钟契约。下一步在隔离官方环境检查序号重写与侧记录关联，实际消息验证前不升级兼容等级。

[MCP stdio](OBSERVATION-MCP.md) · 本地 MCP 只读实验已接入两个固定合成快照。后续评估独立规范客户端的互操作和显式授权的读者回执。禁用远程和执行入口。

[Independent MCP client](OBSERVATION-MCP.md#independent-client) · 跨语言客户端验证已完成。下一步在获准且已有的第三方宿主中核对能力发现。保留离线和固定数据范围。

MCP kit · [离线复验](MCP-KIT.md) 已完成。下一步只在已有授权、隔离且免费的宿主上验证工具发现与关闭。无可用宿主时保持本地。

[MCP companion](OBSERVATION-MCP.md#sdk-companion) · 已完成独立实包交叉对照。下一项核心研究拟验证按归档正文摘要、读者会话和主题序号关联的可选交付回执。固定双读者合成流，对照正常、取消、崩溃及重启，测缺失、重复、额外字节和尾延迟。缺回执保留未知，不改旧档、不改变普通订阅默认行为。

[RDR1](READER-RECEIPTS.md) · 已验证初代普通读者报告。下一步先验证真正跨进程退出和重启时的回执前缀、会话隔离及未知保留，再测额外成本与尾延迟。

[RDJ1](RECEIPT-RESTART.md) · 已验证真实退出与只读重启。下一步研究独立读者会话的已确认前缀见证，对照双文件同步回退与真正提前结束。先量化持久化开销与未知边界，不自动补投。

[RDW1](RECEIPT-WITNESS.md) · 已验证同盘共同回退反例。下一步优先研究普通订阅在读者重连时的会话切换与未知结果展示，保持见证可选，禁止自动补投。

[Evidence v1](EVIDENCE-ACCEPTANCE.md) · 本地实包与旧 SDK/MCP 联合验收完成。后续优先评估订阅过程中断时保留可核验前缀的成本与读者隔离。

[RLP1](LIVE-PROGRESS.md) · 快照与追加进度已完成。同步写入成本高。下一步先验证有界异步落盘与明确的待提交窗口，验证存储阻塞时普通读者隔离，不能提前确认。

[RLA1](ASYNC-EVIDENCE.md) · 已完成有界异步、存储阻塞与异常退出验收。下一步研究在不阻塞订阅者的情况下保留会话结束时的拒绝和未知计数，明确崩溃前未落盘状态不可推断。

[RLC1](RECOVERY-COUNTS.md) · 已验证从两次有界快照恢复历史计数。后续区分元数据自身写入失败和未生成，未留独立证据时保留未知。

[Room SDK](ROOM-SDK-ACCEPTANCE.md) · RQS1 · 已完成原 SDK 普通入口与可选回执的独立实包整合。后续优先处理写线程长期不返回时的可解释退出边界，不声称限时关闭。

Preview 2 · 固定 C++17、Python 和 Node 只读示例，保留旧版并按独立源码预览门槛核验。

[Room ROS history](ROOM-ROS-HISTORY.md) · RHC1 · 本地跨平台历史对照完成。下一步在已有隔离环境中验证 Humble 原始定义和原生字段序列化，未验证前仅列离线候选。

[Room exchange](ROOM-NODES.md) · RNX1 · 固定官方消息定义与两端本地预验，隔离 CI 单独核对三版真实回环。

[Room exchange](ROOM-NODES.md) · RNX1 · 三套隔离原生环境均实测往返。后续聚焦多在途乱序及撤销竞态，不以单条在途结果外推。

[Room overlap](ROOM-OVERLAP.md) · RNX2 · 单在途基线保留，新增有界双发布者、回调内取消及不同代主题重连验收。

[Room overlap](ROOM-OVERLAP.md) · RNX2 · 双发布者、在途撤销和代际重连已分环境记录。后续研究同主题缺少可信来源时的拒绝边界。

[Shared observations](ROOM-ENVELOPE.md) · ROE1 · 共享普通观测主题与独立消息包，专用主题和单条基线均保留。

[Shared results](ROOM-ENVELOPE.md) · Shared-topic lab complete. Retain RNX1 and RNX2. General concurrent windows and untrusted publishers remain outside the contract.

[RCT1](ROOM-TIME.md) · Fixed simulated clock bounds and independent reader complete. Independent clock calibration, arbitrary streams and native Linux timing remain unverified.

[RCP1](ROOM-PAIR.md) · Six fixed paired scenarios complete. Any further forecast study needs independent information and observable humidity outcomes.

[RHA1](ROOM-HINT.md) · Close hold research. Next verify ordinary receipt ownership across cancellation, reconnect and epoch changes.

[RSL1](ROOM-LIFECYCLE.md) · Local lifecycle overlay complete. Evaluate hosted cross-platform packaging separately before any candidate.

[RSR1](ROOM-RESTART.md) · Post-close paging verified across processes. Live crash resumption and independent progress witnesses remain out of scope.

[RSC1](ROOM-RESUME.md) · Surviving-owner replacement passed. Source or recorder restart and recovery of interrupted work remain unsupported.

[RRC1](ROOM-CUTS.md) · Source continuity and recorder interruption separated. Owner loss and physical storage durability remain outside the contract.

[Parity gates](PARITY-GATES.md) · Require every key scenario to match separately. Next compare equivalent dispatch and recovery duties. No aggregate parity claim.

[RIP1](ROOM-IPC.md) · Isolate generic dispatch and bounded backlog next. Compare ROS only with matched responsibilities in an available isolated environment.

[RBQ1](ROOM-BURST.md) · Test work-conserving FIFO dispatch under fixed arrivals next. Keep ACK semantics.

[RWH1](ROOM-HANDOFF.md) · Pause window scheduling experiments. Retain interruption contract for future recovery work.

[RNP1](ROOM-PROFILE.md) · Independent local typed parameter and lifecycle workflow. Future ROS parameter interoperation requires separate evidence.

[RPE1](ROOM-CHANGES.md) · Parameter observation now covers a single trusted client. Independent durable history and ROS interoperation remain unverified.

[RPJ1](ROOM-LEDGER.md) · Bounded closed history integrates lifecycle and RN1. Independent witness and multi-client services remain outside scope.

[room/1](ROOM-CLI.md) · Local candidate integrated. Hosted exact-source acceptance and ROS parameter interoperation remain unverified.

[Room SDK 1.0.0-preview.1](ROOM-KIT.md) · Separate package acceptance from the earlier hosted overlay pass. Check both native runners against the same source ZIP and recheck public bytes before promotion.

[RQS1](ROOM-STATS.md) · Add read-only room statistics with bounded admission, explicit terminal state, and independent process-loss checks. Reuse ordinary observation.

[RAJ1](ROOM-JOB.md) · Verify goal lifecycle on sealed sources, preserving earlier session IDs, raw records and unresolved outcomes. No runtime release.

[Room workflow](ROOM-FLOW.md) · Verify the integrated CLI and Python SDK with a common pinned source. Keep the original fresh-service and interrupted-job tests in the scoped native workflow.

[RLD1](ROOM-DIRECTORY.md) · Check explicit directory diagnostics across sealed and current sources without altering the ordinary subscription path.

[Two-room application](ROOM-APP.md) · Unify explicit dual-source registrations, historical queries and goal readback with a runnable local report.

[Room review](ROOM-REVIEW.md) · Use the parity matrix and independent review to separate local workflows from fixed historical transport. Native graph, parameter, service and action equivalence remain open.

[ROS 2 GetParameters](ROOM-ROS-PARAMETERS.md) · Keep historical ROS 2 reads separate from live parameter, event and lifecycle parity. Require explicit evidence for each.

[Historical ParameterEvent](ROOM-ROS-EVENTS.md) · Require separate evidence for historical mapping, live parameter changes and lifecycle compatibility.

[Event provenance](ROOM-EVENT-ORIGIN.md) · Separate archive provenance from receipt correlation. Require independent evidence before claiming session identity at the receiver.

[Action inventory](ROOM-ROS-ACTION.md) · Defer arithmetic Action until an approved isolated pair supplies a compatible type. Preserve fixed regression gates.

[Room CSV](ROOM-CSV.md) · Require explicit schemas, units and capability selection for offline adapters. Preserve unknown receipts and archive identity.

[Read-only preview](ROOM-PREVIEW.md) · Check declared capabilities and actual history separately. Keep optional offline previews out of ordinary subscriptions.

[Room SDK 1.0.0-preview.2](ROOM-KIT-2.md) · Require an isolated unpacked ZIP and original readers in both directions before publishing a local kit. Use tests/room_suite_check.py and verify.yml room_app_only.

[Atomic parameter lab](ROOM-ATOMIC.md) · Require readback, applied filter checks and native event evidence separately from request acknowledgement.

[Managed history](ROOM-MANAGED.md) · Verify response, primary state, callbacks and data access independently. Keep managed state separate from processing receipts.

[Late room readers](ROOM-QOS.md) · Completed fixed live-writer history depth checks. Writer exit and DDS lifespan remain open.

[Writer lifespan](ROOM-LIFESPAN.md) · Compared writer exit, finite DDS lifespan and archive age on synthetic pairs. Crash and persistent DDS remain untested.

[Room choices](ROOM-CHOICES.md) · Recorded developer selection table and small local application traces. Equivalent general middleware workloads remain open.

[Managed session binding](ROOM-BINDING.md) · Linked managed reads to two sealed SDK sessions. Concurrent transition and live synchronization remain open.

[Room compatibility v1](ROOM-COMPAT-V1.md) · Freeze the serial room example. Next define read/deactivation interleaving and unknown outcome acceptance before testing concurrency.

[Two local readers](ROOM-READ-CUT.md) · Next isolate delayed acknowledgements crossing a reactivation after a committed read.

[Late receipts](ROOM-LATE-ACK.md) · Checkpoint two trusted readers, one request per reader per activation. Multiple same-generation requests would require explicit operation identifiers.

[Operation IDs](ROOM-OPERATIONS.md) · Bounded local read IDs complete. Concurrent cancellation across a commit remains outside the checkpoint.

[Cancellation order](ROOM-CANCEL-ORDER.md) · Checkpoint fixed asynchronous cancellation orders. Crash recovery and unconstrained schedules remain unverified.

[Bounded model](ROOM-MODEL.md) · Checkpoint per-operation bounded oracle. Independent delayed older-session annotations remain outside this state space.

[Receipt review](ROOM-RECEIPT-REVIEW.md) · Preserve the offline two-kit recipe. Require independent durable session and commit evidence before extending receipt claims across supervisor restart.

[Worker exit](ROOM-COMMIT-REVIEW.md) · Worker restart checked with a surviving parent. Next unresolved boundary is recovering the expected original request identity after supervisor loss without trusting a leftover result.

[Supervisor restart](ROOM-SUPERVISOR-REVIEW.md) · Keep the ordered supervisor exit checkpoint. A surviving worker committing after owner loss and independent intent custody remain unverified.

[Late commit](ROOM-LATE-REVIEW.md) · Close the two ordered late-commit schedules here. Inspection during partial writes and joint rollback remain outside these observations.

[Audit review](ROOM-AUDIT-REVIEW.md) · Close finite receipt recovery experiments at this checkpoint. Before runtime adoption specify immutable selection and filesystem capabilities.

[Package scope](ROOM-PACKAGE-SCOPE.md) · Hold e82e2df as checkout evidence. Require independent packaging free of test imports and old ZIP assumptions before new SDK qualification.

[Receipt rules v1](ROOM-RECEIPTS-V1.md) · Keep the candidate internal pending immutable selection, packaging and clean installation. Cancellation has no persisted format.

[Cancellation v1](ROOM-RECEIPTS-V1.md) · Cancellation evidence now has an internal format. Keep stable snapshot selection, independent installation, migration and exact source qualification pending.

[Receipt checkpoint](ROOM-RECEIPT-CHECKPOINT.md) · Freeze b253a0d and the three import hashes. Resume at stable snapshot selection and clean package qualification when resources permit.

[Receipt view](ROOM-RECEIPT-VIEW.md) · Stop at the independent consumer checkpoint. Positive delivery and package lifecycle remain outside this run.

[Portable rollback](ROOM-PORTABLE-SWITCH.md) · Portable rollback verified for the local consumer. A packaged upgrade and native hosted qualification remain pending.

## 组合与任务图 / Composite and task graph

1. [本轮可选实验](COMPOSITE.md)覆盖 Node 稳定身份、Capability 类型、Flow 观测视图、Task 有界依赖及 Coordination 成员变更与资源记账的一小部分。Anticipation 仅为后续可取消的预准备和事实校正，默认关闭。Pub/Sub 保持可独立使用。研究问题是拓扑、证据和任务同时变化时如何一致失效并保留前台服务。等服务质量下对照常规注册表与 DAG，先验正确性，再测延迟分位、CPU、内存、交付率、安装调试和迁移成本。不得由分类推断性能。
2. 下一阶段定义可协商的 Capability / Task / Result / ResourceContract。节点可声明多领域、多能力、时效等级、平台及加速器、资源与负载、生命周期、适配器和接口版本。标签只筛选，按声明、授权、输入输出 schema、单位、时钟、来源、版本、期限、优先级、预算、取消与结果有效期匹配，禁止按名称猜测。应用调用逻辑能力，规划稳定 C ABI、C++ 接口、Python SDK 与可插拔传输及计算后端。ROS 1/2 Topic、Service、Action 桥逐版记录通过、失败、待验，Action 类型门槛仍暂停。
3. 未来协调先离线模拟节能和按需性能策略。弱节点保留前台资源，资源紧张时暂停或取消低优先级准备，回到普通响应。预测不能成为真实观测。实时关键任务留本机。仅对容忍延迟任务，比较本地、组合成员、显式授权远端及拆分执行的传输量、成本、期限、负载、可靠性和预算。断连、迟到或成员改变时取消、拒绝、保留未知或显式回退。仅允许预审能力，独立验收授权、签名和隔离后才讨论部署，禁止任意代码调用。本轮无远端或网络后端。

已有技术与后续强对照方向包括 ROS 2 composition/discovery、MoonBots (arXiv:2511.01437)、Ray/DAG 与边缘调度、Zenoh 数据中心式发布订阅和查询与边云路由、eCAL 跨平台共享内存和大数据诊断、LCM 轻量类型和回放、Orocos RTT 任务优先级与隔离、YARP 传输中立和设备适配。此清单为研究输入，未完成各项目官方接口与许可复核，未引入第三方实现。组合、预测与分配均不主张首创。保持 Rove 独立命名空间、协议与品牌，兼容层单独标识，逐项核对官方接口、LICENSE、NOTICE、作者、修改声明及 [ROS 商标规则](https://osralliance.org/ros-trademark-rules-and-guidelines/)，不复制其他项目代码、文档或标识。

## Capability v1 / 能力声明与确定性选择

[独立 C++17 入口、契约与验收](CAPABILITY.md)基于 83c7ff9，依赖既有 State 和本机合成时钟。已完成 Node 多标签、可撤销版本声明、精确端口匹配、预留资源筛选和组合观测调用方复核。普通路径不查询目录。旧任务图、协议与安装内容不变。回退时关闭 ROVE_CAPABILITY_LAB 或撤回本次独立提交，保留历史负证据。无新增依赖，未启用执行或自动重派。

下一项最有价值的对照是两个可信本地请求先后选中同一份剩余容量时，将选择与真正占用分开。以相同声明、失效顺序、队列与前台预算，对照普通带版本注册表加资源账本，验证过期选择不入队、不超卖、取消只释放一次、旧任务不被重新认领。先核对等服务的接受、拒绝、等待与未知，再测全程延迟、CPU 与内存。该对照待做，不能用本轮匹配次数替代。

## Result v1 / 派生结果与计算尝试

[契约、对照与回退](DERIVED-RESULT.md)基于 8c70620，复用 Scalar<1> 与 Capability 的接口描述。合成温度两输入、两读者、单在途、四条结果的固定场景验证了独立结果版本、输入依赖、读者资格、过期与历史身份。普通版本化缓存与懒 DAG 保留同样的数据和权限。两端结果一致，Windows 新路径略慢，不能由比较次数减少推导性能收益。关闭 ROVE_RESULT_LAB 即回退，旧路径无需迁移。

后续按需分辨率、懒求值和共享计算先定义哪种精度、时间窗和来源满足哪个读者。不同分辨率、近似结果或不同计算后端不能擅自当成等价。下一高价值对照为部分重叠的依赖集合，比较普通精确版本缓存与按依赖失效的实现，核对无关更新不误杀、相关更新不漏判、读者撤销不串扰，再计量保留成本、重算、等待和资源争用。当前整段失效规则不能直接用于该场景。原多请求资源预留仍待验。

## 异构适配路线 / Separate platform and provider gates

1. **平台 ABI、构建与运行**。逐项建立 x86-64、ARM64、RISC-V 与 Windows、Linux 的适用组合矩阵。K230 RTOS 单列明确的系统发行版、版本、工具链、运行库和目标板型，未指定或未实际验证一律待验。逐目标核对数据布局、字节序、对齐、时钟、内存上限、安装启动和回退。交叉编译或模拟通过不能替代目标平台实际运行。本轮仅上述 Windows 和 WSL 软件结果。
2. **Compute Provider**。独立公共契约隔离 CPU、GPU、NPU、KPU 厂商 SDK，声明可执行能力、模型产物格式与目标型号、精度、张量类型/布局/形状、算子限制、驱动与 SDK 版本、内存及当前可用性。应用调用逻辑能力，由适配桥核对目标与预算，缺后端或不兼容时明确 unavailable。仅在调用者允许且等价性、精度和预算满足时受控回退，保留实际提供方和产物版本。先做本地模拟提供方与编译契约测试，后续逐项审计许可、部署和输出一致性，实际设备和驱动验证需独立授权。本轮未实施该桥或接入设备。

资料线索待逐一复核。已有 ONNX Runtime Execution Providers 等机制，不能声称首创。[RK3588](https://www.rock-chips.com/a/en/products/RK35_Series/2022/0926/1660.html) 的 6 TOPS INT8 和多精度需结合 [RKNN C/C++ runtime](https://github.com/airockchip/rknn-toolkit2) 的目标版本核验。[K230](https://www.kendryte.com/product/k230) 的 INT8/INT16 与 [nncase KPU 运行接口](https://www.kendryte.com/k230_linux/en/main/api_reference/kpu_runtime_api.html) 分开核对，Linux 文档不能证明 RTOS 适配。[树莓派 AI HAT+](https://www.raspberrypi.com/documentation/accessories/ai-hat-plus.html) 的 13/26 TOPS 对应不同型号。标称 TOPS 不相加，不视作 Rove 实测。保持独立品牌与命名空间，逐项核对 LICENSE、NOTICE、作者和修改声明。未引入这些组件。

## Mean contract v1 / 纯计算有限契约

[本地契约与复验](MEAN-CONTRACT.md)依赖已有能力声明、Store 版本与读取许可。独立 C++ 实现将输入前提、可复核后置条件、存档身份和当前或历史资格分开。用显式条件与有限算术样本对照，已保留首次编号冲突失败。默认关闭 ROVE_CONTRACT_LAB，无新依赖。未使用外部工具或其代码，未证明传感事实、程序全域正确性或原生 ROS 互操作。
后续论文复核优先区分共同的观察逻辑和独立判定逻辑，并保留相对仅观察的额外成本。下一研究缺口是读取期间状态改变时如何在一致版本上获得证据。当前只适用串行本地合成时钟，不能声称原子快照、并发或持久见证。暂不扩展。

## Resource / Policy v1 — 本地合成决策

[契约、夹具与成本](RESOURCE-POLICY.md)基于 7e42574，复用 Capability 的执行位和 KiB 描述，独立接收版本化合成资源观测。有限策略只输出背景预算建议。已与固定预算及同约束显式状态机对照，保留首次夹具失败和切换增加的代价。关闭 ROVE_RESOURCE_LAB 即回退。无实际设备、功耗采集、任务调度或能源结论。后续研究需独立验收按节点订阅历史需求、可选预测的来源与失效、能源成本和失败回退。预测不能填补真实观测缺口，历史不可直接批准当前请求。

## 早期外部开发者试用 / Future onboarding gate

后续单独核实公开可试版本、预览资产与默认关闭的源码实验。基于 COMPATIBILITY.md 为 Noetic、Humble、Jazzy 逐版本列 Topic、Service、Action、参数、生命周期、消息类型、单位和 QoS，标明已证、未测、失败及复验入口。Windows/Linux 分别从干净目录验收安装、更新、卸载、保留数据和回退。提供一个无硬件合成温湿度入门例，保留原 ROS 路径并行对读，明确撤回方法与缺口。当前未执行外部试用或联系任何人，不承诺全面替代。

## Room SDK onboarding after c79bf80

[早期试用](START.zh-CN.md) · 已验证 Room preview.1 与 preview.2 独立源码包的双向配置和历史读取。按完整 API、参数协议、线格式、日志、类型和单位组合选择，未知拒绝，转换只写副本。普通路径不加历史。后续新版本必须先扩展受审组合和双向证据。未对旧包注入在线协商，独立 Linux 主机与外部试用待验。

## Room starter · native verification after 5d3e9b2

[入门验收与版本矩阵](ROOM-TRIAL-MATRIX.md) · 新一代 SDK 需保留已核两版的完整组合、独立校验及不可覆盖回退。下一缺口是无预装工具的可复验安装、原生 Bash 入门逐行使用和独立初学者验收。任何在线版本协商需在独立端点证明兼容与拒绝，不能复用离线结论。异构计算、资源和性能研究维持可选，须按同职责、同负载和完整损失对照，不进入普通入门路径。

## First result · after b85b2b3

[原生第一课](FIRST-RESULT.md) · 先以普通传输保全输入，显式核对需求、能力绑定与派生结果。后续组合时须把成员代次、读者权限、能力版本、输入依赖和时间映射一起复核。RDN1、组合图、资源策略仍为独立路径，未建立统一执行器。

## Demand trial · after 671942b

[按需计算与复用](DEMAND-RESULTS.md) · 原生第一课另获 Debian 13 独立核验。新对照只在 Windows 运行，普通惰性缓存同样共享。逐窗单读反例、时钟量化和本地 WSL 挂载失败保留。下一道门槛是可信独立 Linux 复核固定方案并验证更精确的资源计量，不能仅凭比较次数改默认策略。

## After 18385e2 · Linux checks and migration

[原生 Debian 受测范围](ROOM-TRIAL-MATRIX.md#debian) · 两代公开 Room 源码包在独立空目录编译，按同版中英文指南逐段验证双向切换、原档和拒绝语义。入口不需要 ROS 或系统级安装。首次安装系统工具链与图形操作仍待授权的洁净环境。

[同服务复核](DEMAND-RESULTS.md) · 固定负载的独立 Linux 复现已归档。仅检查原始记录，不增选轮次。前缀实现未显示稳定收益，普通路径保持默认。后续如研究开销，应单独核算输入更新、读时检查与计时开销，并固定授权、到期与历史义务。不得用减少服务量换成绩。

## After 4ec77c2 · History initialization

[固定方案](DEMAND-INIT-PLAN.md)和[配对验证](DEMAND-INIT.md) · 输入更新与旧版拒读、授权与按需命中、历史和记录复制已分段诊断。唯一候选在独立副本中去掉未写历史槽位的预清。十格仅三格达到预设标准，双读满载 p99 两种策略均连续八轮升高。停止推广，原头文件、普通订阅和旧证据不变。

后续若研究尾延迟，先用独立编译布局对照和时钟开销对照区分测量偏差与算法成本。保持同组服务及全部失败项，不按结果选择编译参数，不把存储试验扩张成 ROS 或实际设备性能承诺。

## After 4ac28c0 · 逐窗双读尾延迟诊断 / Two-reader tail diagnosis

[固定方案](DEMAND-TAIL-PLAN.md)与[双语复验](DEMAND-TAIL.md) · 同一二进制自对照的 P99 最大绝对差为普通 5、前缀 4 纳秒，均超过旧配对中位差 4.5、3 纳秒。保留全部结果，包括链接对齐失败和异常慢值。停止本次优化，不改默认。

下一项技术门槛是在稳定的独立环境预先固定同服务自对照并验证分辨能力。不能用少服务、改时效资格、丢极值、从分位数直接减去时钟耗时或扩大测试次数来挑选结论。只有波动足够小、有独立的机理证据，才评估新的局部候选。

## After d2c7441 · Offline Room profiles / Room 离线声明

[固定判据 / Fixed criteria](ROOM-OFFER-PLAN.md) · [双语示例 / Bilingual example](ROOM-OFFER.md) · [实测 / Record](../evidence/room-offer-debian.json)

仓库工具已能读回自己的 JSON 声明，SDK 版本、帧、日志、单位和会话摘要仍各自校验。新组合要先固定读写矩阵与拒绝规则，再用原包双向验证。后续仅在正常独立环境补测 Windows 命令和 2→2 显式重开。保留纳秒诊断停点，普通模式及原发行不变。<br>
The checker can reread its JSON declaration. Keep the SDK, frame, journal, unit and session pin checks separate. Freeze the reader/writer matrix and refusals before adding a new profile. Then check both directions with the actual kits. A Windows command check and explicit 2→2 restore remain open. Keep the timing investigation paused, ordinary defaults and releases unchanged.

## After 03a172b · First offline batch / 首次离线批次判读

[Guide / 入门](FIRST-BATCH.md) · [Checks / 核验](BATCH-CHECKS.md). The two published Room kits can exchange the same RN1 batch history using their existing components. Use the repository lesson to distinguish the declared observation, the reader’s age limit, recorder completion and unknown processing. Keep the clock check opt-in. Before promoting it to an SDK, test shared visibility across kinds and compatibility with every pinned kit. A Windows lesson run is still needed.<br>
通过既有组件，两代 Room 发布包可互读 RN1 批次历史。用源码示例区分观测声明、读者年龄上限、录制完成和处理未知。时序检查保持可选，未来纳入 SDK 前先验证多类别共用可见时钟及所有固定包的兼容性。本课仍待 Windows 实测。

## After 8681a3d · Shared RN1 source clock / RN1 写端共用时钟

[Source contract / 源端契约](RN1-ORDER.md) · The opt-in writer now checks all three kinds against one simulated visibility clock. Both pinned Room kits read the normal load and the reconstructed prior history. Before any packaging decision, verify the same source on native Windows and cover explicit reader clock advances or RGD1 state changes separately. Do not extend this result to independent writers.<br>
可选写端已能用同一个仿真可见时钟约束三类消息。两代固定原包均通过普通负载和重建旧档核验。考虑打包前先补 Windows 原生验证，并单独处理读端主动推进时钟或 RGD1 状态转换。不把当前结论扩大到多个独立写端。

## After ae08114 · Clock restarts and reuse / 换钟与回读

[Try RNE1 / 试用 RNE1](RN1-EPOCH.md) · A single source can use explicit reader progress and start a new clock in the next epoch. Check the last visible batch against its age in that epoch. Before promotion, verify native Windows and decide how RGD1 pause or reconnect would report the last confirmed reader tick. Multiple independent writers, clock translation and joint rollback detection remain open.<br>
单一来源可接收读端明确反馈，并在下一代重新起钟。回读按该代当时最后可见的批次判定年龄。推广前需核原生 Windows，并明确 RGD1 暂停或重连时如何报告读端最后确认的时刻。多写端、跨钟换算及共同回退检测仍待研究。

## After 4170a3f · Reader-scoped history / 限定读者的历史

[Offline entry / 离线入口](READER-WINDOW.md) · A verified external reader window can supply an optional in-memory RN1 index of historical references. Preserve its original units, selected clock and evidence times alongside the index. Before packaging, verify native Windows and define any portable retention of the independent window selection. Never derive missing evidence from a later cut.<br>
限定读者的已核验窗口可以另建内存中的 RN1 历史引用索引。原单位、所选时钟和证据时刻与索引分别保留。打包前需在原生 Windows 实测，并明确如何跨环境保管独立窗口选择。不得用后来的窗口填补当时缺失的证据。

## After 5aeea0e · Relative time across formats / 跨格式相对时间

[Contract / 契约](READER-CUT-PLAN.md) · The opt-in reader now checks the last possible cut from a whole-ms source. Keep other clock profiles separate. Before a wider exchange, decide how a caller can supply an independently retained source selection time for earlier, record-specific bounds. Never fill it from a rounded cutoff. Native Windows and upstream provenance remain unverified here.<br>
可选读端已检查整毫秒来源能覆盖的最后截止点。其他时钟格式保持独立。扩大交换范围前需明确如何独立保留并提供原查询时刻，以检查单份记录可能更早的上限。不能从取整后的截止点反推。此处仍未验证原生 Windows 或上游来源真实性。

## After 9bef40c · Record-specific checks / 按记录核验

[Try the separate reader / 试用独立读端](RECORD-WINDOW.md) · The caller can now supply a preverified source query without changing the window or native RN1. Before wider use, verify how an independent producer retains and hands off the selection and its digest across two sessions. Do not reconstruct missing evidence on receipt. Keep the ordinary subscription path and prediction defaults unchanged.<br>
调用方现可另给已核验的原查询，无需修改窗口或原生 RN1。扩大范围前需独立验证来源端跨两次会话保管和交接选择及摘要的过程。接收端不得补造缺失依据。普通订阅及预测默认设置不变。

## After 80102e6 · Repeated reads / 重复读取

[Fixed comparison / 固定对照](BINDING-CACHE.md) · Keep the bounded binding table opt-in. No fixed series used fewer total application bytes than the compact full selection. Before any broader use, verify that the producer and verifier retain independent selections across restart and can retire a session together. Measure the cost of that handoff under the same service. Do not extrapolate a crossover or weaken the evidence requirement.<br>
有界登记表保持可选。固定的各组中，应用总字节均未低于紧凑全量对照。扩大范围前，须验证来源端与核验方重启后仍独立保管选择依据且能共同终止旧会话，在同等服务下计入该交接成本。不外推收益起点，不减弱依据要求。

## RTI1 · Result history / 结果历史

[Try the source / 运行源码](../examples/result_history/README.md). Keep the lab opt-in. Rebuild and check the standalone source with `python3 -I -B -S tools/result_history_bundle.py --check`. The next gate is an independently maintained freshness source, separate from the supplied archive. Keep the joint rollback counterexample and existing SDKs unchanged.<br>
保持显式选用。上述命令在新目录编译并核对源码包。下一门槛是独立于待审档案的最新性依据，保留共同回退反例及已有开发包。
