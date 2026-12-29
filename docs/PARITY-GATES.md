# Rove 与 ROS 的逐项验收 / Parity gates

**目前未全面打平。** 选用 Rove 的明确理由是需要在可信单机上区分历史、迟到、回执未知和任务取消，并可独立回读。若应用要求原生 ROS 动态发现、服务、Action 或直接加载已有插件，目前应保留相应 ROS 环境。

[独立复验教程](ROOM-REVIEW.md) · [本地应用报告](../evidence/room-app.txt) · [旧节点回归](../evidence/room-nodes-regression.jsonl) · [详细映射](COMPATIBILITY.md)

## 证据范围 / Evidence scope

**原生回环**指真实 ROS 发布器与订阅者在同一个发行版内完成固定历史往返。**本地已验**只覆盖 Rove 自己的接口。**待验**表示没有同条件证据。每项分别验收，缺项和退步不能相互抵消。

|能力|Rove 当前实证|ROS 1 Noetic 对应边界|ROS 2 Humble / Jazzy 对应边界|结论|
|---|---|---|---|---|
|温度和相对湿度|[RNX1](ROOM-NODES.md) 每方向 6 条 Temperature、3 条 RelativeHumidity，摄氏度、湿度比例、时间戳和方差均检查|rospy / TCPROS，发布器改写 Header.seq|两版 rclpy / Fast DDS，Header 无 seq|三版原生历史回环通过。单条在途，未证跨版本桥接|
|来源与时间|[ROE1](ROOM-ENVELOPE.md) 共享主题历史标识另有实验，17 条匹配，1 条取消未知|序号不足以恢复来源|标准头缺少原始订阅者可见时间|标准字段不能独立归因。自定义载荷增加成本，来源键不提供认证|
|普通订阅与 QoS|[双来源](ROOM-APP.md) 每源 12 条，普通模式不写历史。慢消费者曾漏关键变化|回环队列 4，未锁存|回环深度 4，volatile|指定消息可收发。未覆盖完整 QoS、持续负载和重连组合|
|显式目录 RLD1|[两个独立目录](ROOM-DIRECTORY.md)，依赖绑定归档代次，旧句柄拒绝。租约 5 秒|未接 Master 注册与查找|未接 ROS graph 或 DDS 发现|本地已验。卡死可能在租约内未被发现|
|生命周期与参数|[room/1](ROOM-CLI.md) 设置、启动、暂停、关闭、只读快照与 8 项事件环。RPJ1 可选保留|未接参数服务器|Humble/Jazzy [GetParameters](ROOM-ROS-PARAMETERS.md) 已验固定只读历史适配。[ParameterEvent](ROOM-ROS-EVENTS.md) 专用历史主题每版收齐 4 条，仅 2 种内容。[一次性筛选节点](ROOM-ATOMIC.md) 已验原子改参、读回和原生事件。[历史读取节点](ROOM-MANAGED.md) 已验 GetState 和 ChangeState 两轮启停，未验通用映射或实际部署|每版 3 次回调，2 份结果。客户端取消后服务端仍继续，超时结果未知|
|请求响应 RQS1|[历史区间统计](ROOM-STATS.md)，2 个待处理、32 个登记编号，计算前取消，等待超时未知|已有独立健康探针，未映射统计服务|已有 Jazzy Trigger 探针，未验证原生统计服务|本地已验。健康探针不能证明区间查询互通|
|分段任务 RAJ1|[六段任务](ROOM-JOB.md)，单工作进程，每套 16 个编号，进度、取消意图、终态与回执分离|未接 actionlib|[固定镜像清单](ROOM-ROS-ACTION.md) 仅有 LookupTransform。无算术或统计类型，原生目标、反馈、取消和结果均待验|本地已验。第 6 段后丢失终态仍为未知|
|持久化与恢复|[主管退出](ROOM-OWNER.md)、[同源回读](ROOM-FLOW.md)，拒绝错误摘要，不重试未知|未证 rosbag 互读|未证 rosbag2 互读|有额外存储成本。同盘共同回退、断电和分布式去重未证|
|开发生态|C++17、Python 示例和独立源码包|无通用源码替换和插件 ABI|无通用源码替换和插件 ABI|插件、可视化和调试生态仍落后|
|预测、显示与性能|保持基线未被稳定超越，D6 严格到期 0/68|同职责跨进程性能待验|仅有下述历史快路径和本地对照|预测默认关，运行时 alpha.6 仍拒发，性能分支暂停|

## 可复查的数字 / What the counts mean

- [旧节点复验 52472992147](https://github.com/Zeruik/rove-runtime/actions/runs/52472992147/job/162328919486) 在 45bc79b 上运行既有隔离工作流。三个发行版的 RNX1 摘要逐字段与 [854d59d 基线](../evidence/room-nodes.jsonl) 一致，排除运行标识。每套 8 个文件未变，原始 9 条可见时间未知、1 条本地过期、慢读者 6 条缺口、末条湿度未知均保留。取消检查发生在回环完成后。
- [本地应用 52472662617](https://github.com/Zeruik/rove-runtime/actions/runs/52472662617) 是另一份夹具。两源分别有 12 条观测，RN1 各 513 B，摘要与参数历史分开。每源历史合计 5718 / 5760 B，已经包含 RN1。两任务新库 12288 B，三者相加 23766 B。16 条任务时曾测得 24576 B。文件长度不含瞬时日志、内存或操作系统开销。
- [本机跨进程](ROOM-IPC.md) Windows P99 为 36.15 对 34.45 µs，WSL 为 31.16 对 24.98 µs。两个平台吞吐点估计也较低。对照组是最小参考实现。WSL 早期 24 秒超时根因仍未知。

## 历史单进程对照 / Historical in-process measurements

[六组配对](PAIRED.md) · [原始记录](../evidence/paired-161422415373.jsonl)。各 1500 万条，零漏零重，单核均约 100%。在这条特定路径上，Rove 直接取队列的测量值更好。执行职责不同，不能用于本轮总体判定。

历史版本 7e4215b，Ubuntu 单核、相同消息、深度 1、单条在途、尽力交付、不保留。六轮各项中位数如下。Rove 直接取队列，Jazzy 走单线程执行器，两者承担的调度工作不同。不能把比值用于整套系统。

|路径|p50 / p95 / p99 ns|条/秒|峰值 RSS 字节|
|---|---|---:|---:|
|Rove typed queue + next|59 / 61 / 73.5|10,192,083|37,267,456|
|Jazzy rclcpp + spin_once|1869 / 1923.5 / 1976.5|501,076|47,603,712|

## 下一次如何判定 / Decision rule

1. Noetic、Humble、Jazzy 分开，锁定源码、平台、编译选项、消息、订阅数、时钟、执行器职责、持久性、负载及注入故障。分别对照单进程、跨进程和获准后的跨机。当前仅本地仿真。
2. 先验证完整性、及时覆盖、可见时间、取消、积压、丢重乱序、故障恢复、重启未知和真实回调次数。拒绝、未知、历史均不得冒充及时成功。普通与带同等证据路径分别比较。
3. 同时记录 p50/p95/p99、吞吐、CPU、峰值内存、实际字节、恢复时间和错误率。预注册配对顺序、重复数、统计方法和多指标置信界。高者优用 Rove/对照，低者优取倒数，零事件单列精确计数和风险界。零退让下同时单侧 95% 置信下界至少 1 才支持性能不劣，严格大于 1 才支持领先。证据不足保留待验。
4. 先补同职责端到端执行器和故障恢复，随后补发现、可靠传输和工具兼容。旧结果仅用于定位，不能代替当前版本验收。

Every required scenario must pass independently. No weighted score, no parity claim on missing data. Current measurements only establish a specific historical fast path.

[Local IPC](ROOM-IPC.md) · 两端 P99 和吞吐点估计未打平最小参考实现，ROS 1 和 ROS 2 同职责对照待验。

[RBQ1](ROOM-BURST.md) · 四组吞吐点估计低于最小参考，双平台九条窗口 P99 均高于原实现。

[RWH1](ROOM-HANDOFF.md) · 九条窗口改为到达即处理后，两平台慢端尾延迟与吞吐均退步，未达标。

[Event provenance](ROOM-EVENT-ORIGIN.md) · Humble / Jazzy 各 4 条标准事件共 624 B，可选本地文件加 439 B。可核对两份历史共 4 条变更，单条回执会话仍为未知。

[Room CSV](ROOM-CSV.md) · 离线历史表格逐字节还原已验。没有验证动态插件 ABI 或在线桥接。

[Late room readers](ROOM-QOS.md) · Humble / Jazzy 深度 3 双方 transient local 可回读第 3–5 对，模拟加入时第 3、4 对已过期。实时 QoS 和性能持平未证。

[Writer lifespan](ROOM-LIFESPAN.md) · 两版存活长时限读回 4、5，短时限和已退出发布者均未见历史。独立归档原样保留，实时性能未验。

[Room choices](ROOM-CHOICES.md) · 单核双进程逐条接入各组 12/12，管道开销较低，DDS 和适配职责不同，不计总体领先。

[Managed session binding](ROOM-BINDING.md) · 停用后旧 active 拒读，重新配置后旧会话拒读。仅限串行历史检查。

[Room compatibility v1](ROOM-COMPAT-V1.md) · Serial history only. Dynamic discovery, Action, live synchronization and concurrency remain open.

[Two local readers](ROOM-READ-CUT.md) · 停用前完成与停用后拒读分开，第二轮回执缺失保留未知。仅固定交错。
