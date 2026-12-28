# Noetic · 隔离的旧版互通实验

**Alpha.5 includes the source of this isolated experiment.** Rove ships no legacy runtime and the notification demo never starts ROS. The frozen alpha.3 and alpha.4 downloads have offline ROS 1 field mapping only. [Run 52225033058](https://github.com/Zeruik/rove-runtime/actions/runs/52225033058) on [7e0bcb9](https://github.com/Zeruik/rove-runtime/tree/7e0bcb92874c03e48b1ba0bf98a4fa7a9f14cc86) exercised a real Master and separate rospy peer processes in an isolated Linux container. [Selected JSON log lines](../evidence/noetic-52225033058.jsonl) retain the two session mappings and native worker counters. These short functional tests do not satisfy the [larger qualification plan](COMPATIBILITY.md) or establish performance.

**仅限隔离实验。** alpha.5 附带实验源码，不含 Noetic 运行时。原生 Rove 只处理 RVR1、RVF 和本地消息。Master、XML-RPC 和 TCPROS 由旧版官方库提供。无原生 ROS 协议、源码替换、插件 ABI、跨机、实时性或设备支持。预测不参与此路径。

## Master loss between sessions / 会话间发现恢复

[Run 52226091663](https://github.com/Zeruik/rove-runtime/actions/runs/52226091663) at [918cd2d](https://github.com/Zeruik/rove-runtime/commit/918cd2d18b266634c69ad480e17b50180dbf5608) used the same pinned container and [separate peer](../tests/noetic_peer.py). The first peer departed, both connection counts reached zero, the inbound queue was empty and the first native worker had closed. The adapter retained the publisher and the last acknowledged timestamp. The test killed its own Master child, confirmed connection refusal, and waited for a replacement on the same loopback address with the expected PID.

[Selected log lines](../evidence/noetic-52226091663.jsonl) record four registrations before the fault, zero after restart and four after explicit recovery. The adapter uses the [Noetic Master API](https://github.com/ros/ros_comm/blob/1.17.4/tools/rosgraph/src/rosgraph/masterapi.py) to register the existing publisher, subscriber and two health services. It checks ownership, node URI and both service URIs before starting another peer. That peer verified original outbound sequences 11–20 and both services. An old 110.25 s sample was rejected. The next ten return observations reached the new worker with zero retries. After each worker closed, Trigger returned unavailable and Empty returned the expected explicit server refusal.

[Offline probes](../tests/noetic_contract.py) simulate a foreign owner, partial registration, an unexpected subscriber and incorrect node or service addresses. These are deterministic local checks. Registration is sequential. Failure ends the lab without starting another peer and may leave partial registrations until teardown. The outer container timeout bounds blocking calls. No automatic outage detection, concurrent registration safety, in-flight recovery, durable checkpoint, clock reset, arbitrary graph restoration or ROS 2 rediscovery is claimed.

旧 Master 进程退出后，原有四项注册均丢失。桥仍在运行，显式恢复固定发布、订阅和两项只读服务，再启动新客户端。仅覆盖空闲会话边界。测试没有在传输中途切断连接，也没有验证任意第三方节点。旧版发行包未改变。

## First observed exchange / 首轮实测

- A static Linux build of the Rove CLI wrote 20 synthetic room observations into a temporary recording. The adapter published these as sensor_msgs/Temperature in two groups of ten. The independent peer checked every frame, sequence, timestamp, °C value and variance.
- The peer sent ten valid temperatures per session in return. Each entered a native graph worker through private pipes and required an ACK bound to the entire sample. Both workers closed with ten deliveries and zero retries. No historical user data was involved.
- Each peer called std_srvs/Trigger and std_srvs/Empty once. Both query the same read-only native health operation. Trigger returns success and active. Empty carries no fields in either direction. Worker absence after each session produced negative Trigger and a service exception for Empty. The first run checked only the exception type. The follow-up also requires the specific server refusal and checks the positive health payload explicitly. A temporary ROS log directory permission warning in the first run prompted explicit creation as the container user.
- The first peer unregistered, exited and left zero connections in both directions. The bridge and Master stayed alive. The harness explicitly started a fresh peer and worker. The first new packet repeated the old 110.25 s timestamp with a new sequence of 1. The bridge rejected it at the timestamp watermark. The next ten packets succeeded. This tests a controlled restart with a continuing simulated clock. No crash-resilient checkpoint, master restart, independent clock reset or automatic retry is claimed.

两个会话各收发 10 条有效温度消息。第二个客户端额外发了一条旧时间样本，接收端拒收。日志四元组依次为会话、ROS 线序号、Rove 本次工作进程序号和采集纳秒。第一轮 1–10 对应 1–10。第二轮 2–11 对应 1–10。没有伪造补样。没有把服务成功等同于物理操作授权。

## Contract differences / 契约差异

|Aspect|Noetic experiment|Existing ROS 2 tests|
|---|---|---|
|Transport|Master on loopback, rospy TCPROS, unlatched, one exchange in flight|rclpy with Fast DDS, sensor QoS and a separate incompatible QoS probe|
|Sequence|rospy overwrites Header.seq at serialization. Keep source sequence and session separately. Forward publisher remains alive|Header lacks seq. Explicit external fixture ordering|
|Time|Unsigned secs and nsecs. Reverse fixture requires strictly increasing time across peer changes|Signed seconds field, restricted by mapper to nonnegative values. Separate Jazzy IMU timing tests|
|Health|Trigger and Empty query RVF Health. Empty failure travels as a service exception|Positive Trigger in Jazzy and Humble. No ROS 2 Empty claim|
|Failure|Planned peer replacement, stale time and absent worker. Separate offline test kills the worker before a send|Jazzy IMU process recovery, skew and duplicate rejection. No Noetic IMU claim|

The strict temperature profile accepts lab_probe, positive uint32 seq and canonical nanoseconds. Unlike the offline mapper, this fixture explicitly assigns local contiguous worker IDs after validation. [rospy serialization](https://github.com/ros/ros_comm/blob/1.17.4/clients/rospy/src/rospy/msg.py#L145) and [publisher behavior](https://github.com/ros/ros_comm/blob/1.17.4/clients/rospy/src/rospy/topics.py#L1048-L1066) prevent assuming an arbitrary application sequence is preserved. Payloads, clocks and restart schedule here are fixed. The profile excludes zero, wrap and epochs outside this harness. It is unsuitable for arbitrary live inputs.

## Isolation and reproduction / 安全与复核

[Noetic support ended 2025-05-31](https://index.ros.org/r/ros_comm/). The manual [Noetic-only workflow](../.github/workflows/noetic.yml) uses a disposable public Ubuntu runner, no repository token permissions, a pinned [Docker Official Image](https://hub.docker.com/_/ros) noetic-ros-base-focal linux/amd64 manifest sha256:4f01fa743be43da0e14ddf2ac29b5118d9c0eb4057c9761c13303b8a52fa9c4f, no image startup script, no outside network during execution, read-only root and five read-only staged files. UID 65534, no capabilities, no privilege escalation, one CPU, 640 MiB, 100 processes and a bounded temporary filesystem. No host device mounts or credentials. Legacy code must remain inside this lab.

Runtime package metadata showed BSD for rosmaster and rospy 1.17.4, std_msgs 0.5.14, sensor_msgs 1.13.2 and std_srvs 1.11.4. The CI log records SHA-256 for the four definitions and ROS type identifiers. The image includes other separately licensed software. No runtime or generated code is redistributed. A pinned image does not restore security maintenance.

在已核对的公开仓库 main 上仅手动运行 Noetic 工作流。不要在办公本安装或启动旧版 ROS。离线检查可用 python3 -I -B tests/noetic_contract.py 加已验证的本地 rove-runtime 路径，覆盖整数边界、乱序、重复、时间回退及工作进程退出后不提交序号。该检查不启动 ROS。保留独立模块边界，任何未来真实部署需重新评估支持周期、权限、身份、时钟和数据保留策略。

## Worker interruption / 带载中断

[Run 52226654602](https://github.com/Zeruik/rove-runtime/actions/runs/52226654602) on 5dbdc51 used the pinned simulation with --interrupt. [Selected log lines](../evidence/noetic-52226654602.jsonl) distinguish native worker delivery from the bridge's confirmation cursor.

1. While the peer was connected, the first native worker was terminated after four ACKs, before the fifth reverse sample was written. The bridge detected exit via poll, replaced the worker once from the last confirmed sequence and timestamp, checked health and submitted sample 5 once. All ten were confirmed. A second pre-write exit exhausts the budget and leaves the sample unsent in the offline regression.
2. After Master replacement and stale rejection, a test channel deliberately withheld the sixth valid reverse ACK after verifying it. The actual worker counted six deliveries, the bridge confirmed five. Session 2, ROS seq 7, local seq 6 at 206.25 s remains unconfirmed. Neither that request nor a service call is automatically retried. The peer observed two unavailable services. Outbound 17–20 were never sent. This is an injected ACK boundary failure, not measured TCP packet loss.

Only an untouched sample may cross to a fresh worker. No replay of previously submitted samples, journal persistence or exactly-once guarantee. 仅在确认尚未写入时允许更换一次工作进程。已提交而未确认的请求须停机核对。切勿把未发送、结果未知和处理成功混为一谈。
