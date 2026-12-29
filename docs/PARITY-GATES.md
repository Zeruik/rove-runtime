# Rove 与 ROS 的逐项验收 / Parity gates

目标是所有关键场景、每个关键指标至少打平，再争取领先。缺证据即待验，任何一项落后都不能用其他项抵消。当前未达到总体打平。

|范围|现有证据|判定|
|---|---|---|
|单进程单读者 Temperature|[历史六组配对](PAIRED.md) · [原始记录](../evidence/paired-161422415373.jsonl)，各 1500 万条，零漏零重|在该路径上的延迟和吞吐实测领先 Jazzy，单核均约 100%|
|来源、可见性和处理状态|[独立来源键](ROOM-ENVELOPE.md)，[主管退出](ROOM-OWNER.md) 后仍区分历史与处理|比裸消息头提供更多事实。有额外成本，未和带同等应用回执的 ROS 对照|
|ROS 1 Noetic、ROS 2 Humble/Jazzy|[固定标准温湿度历史回环](ROOM-NODES.md)，[接口清单](COMPATIBILITY.md)|指定接口互通。未证明 ROS 1 性能持平或跨版本通用兼容|
|跨进程、跨机、多订阅者、断线与持久化|局部仿真、存在超时和慢读者漏报|同等可靠性与资源尚未证明|
|自动发现、QoS、生命周期、参数、动作、插件、调试及可视化生态|仅有部分本地实现与适配，不能直接加载原生插件|功能和生态落后|
|预测和显示|提示未胜保持基线，D6 严格到期 0/68|默认关闭预测，继续隔离失败候选|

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

[RQS1](ROOM-STATS.md) · Local bounded historical requests and pre-computation cancellation only. No ROS service parity or benchmark.

[RAJ1](ROOM-JOB.md) · Historical statistics with feedback, cancellation and stored results on a trusted local kit. Native ROS actions and performance parity unverified.

[RLD1](ROOM-DIRECTORY.md) · Explicit kit-owned roles and local dependencies only. Dynamic ROS graph discovery and equivalent availability guarantees remain unverified.
