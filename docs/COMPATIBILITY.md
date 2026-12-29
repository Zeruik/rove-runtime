# Compatibility ledger · 兼容性矩阵

Rove Runtime 0.1.0-alpha.6 development tree · Runtime release withheld. Native SDK and separate simulation labs. The native runtime has no ROS, DDS or Zenoh dependency. The published alpha.1 contains offline mappings only. A [post-release Jazzy test](ROS2.md) verified a narrow, separately hosted simulation bridge. No direct ROS wire, source drop-in or plugin ABI support. 纯软件验证仅覆盖表中明示的接口。ROS 1 与 ROS 2 分列验收，不能把离线字段验证当成真实通信。

[RNX1 · Isolated history round trips](ROOM-NODES.md) · Actual native ROS callbacks on Noetic, Humble and Jazzy for the fixed Temperature and RelativeHumidity history. Separate tests within each distro, 6 + 3 each way. No wire implementation, cross-distro bridge, callback-time or full semantic equivalence. 三套环境分别回环，原始订阅可见时间不能从 ROS 消息头推断。

[Parity matrix](PARITY-GATES.md) · [Independent checks](ROOM-REVIEW.md) · The current local directory, statistical requests and segmented jobs have separate software checks. RNX1 does not exercise their ROS counterparts.

## Evidence levels / 证据分级

|Evidence|Gate / 验收门槛|
|---|---|
|Reviewed / 已研究|Read named upstream contract. List fields, expected behavior and losses|
|Mapped / 映射已测|Offline values, errors, bounds and explicit loss tests in both directions|
|Bridged / 真桥接|Real independently started endpoints via a versioned adapter, pinned distro, RMW, type, QoS, direction and failure tests|
|Native wire / 原生协议|Direct discovery, negotiation, serialization and error recovery without adapter|
|Source / 源码|Named upstream source compiles unchanged and behavior passes|
|ABI / 二进制|A prebuilt plugin loads and unloads safely for a specified host, toolchain and ABI|
|Semantic / 行为|Independent timing, ordering, retry, cancellation, late join, side effects and resource bounds tests|

These are separate axes. A field conversion earns no source, ABI, protocol or full behavioral credit. Each result applies only to its listed version and direction. 各列互不推导。没有发行版、主机、方向与复现记录的结果不升级。

|Interface / 接口|Actual support / 实测状态|Route and missing behavior / 下一步|
|---|---|---|
|Rove SDK v0, RVF 1.0, RVR1|Native demo, C++ header SDK, private worker and recordings tested on Windows x64 and Ubuntu x86_64 under WSL 2|Single-owner graph, point-to-point pipes. No distributed broker or stable C++ ABI|
|ROS 1 Noetic sensor_msgs/Temperature|Alpha.4 offline only. Alpha.5 includes the [isolated lab source](NOETIC.md). The first lab exchanged 20 synthetic temperatures each way, lab_probe|Isolated rospy handles Master and TCPROS. No native ROS endpoint|
|ROS 2 Jazzy sensor_msgs/msg/Temperature|Mapped ↔ offline. Separate [Jazzy test](ROS2.md) delivered 1,000 synthetic messages each way|Isolated rclpy adapter with side sequence. No native DDS/Zenoh discovery, ROS type support or CDR|
|ROS 1 / ROS 2 std_srvs/Trigger|Mapped empty request → RVF Health and validated Health OK → success + active. Real local worker tested|Post-release Jazzy passed 100 positive requests. Noetic lab tested two positive calls and unavailable responses. No error-channel equivalence or remote cancellation|
|ROS 1 std_srvs/Empty|[Synthetic health probe](NOETIC.md), two positive calls|No arbitrary service routing|
|ROS 1 nodelet, ROS 2 pluginlib / components|Reviewed. Source, wire and ABI unavailable|Port reviewed code under its own license or use a separate native host. No foreign library loading|
|Nav2 GlobalPlanner, RViz Display|Reviewed. No runtime support|Lifecycle, TF, costmaps, rendering, Qt and Ogre contracts need separate hosts. Excluded from alpha|
|Actions, parameters, clocks|Local finite sampling task, progress, cancellation, tick interval and simulation clock only|No ROS actions, parameter event propagation, clock synchronization or service-level parity|
|ROS 1 ↔ ROS 2 ros1_bridge|Reference only|Connects the two ROS stacks. A separate Rove endpoint is still necessary|

## Field contract / 字段约束

- [Temperature](https://raw.githubusercontent.com/ros2/common_interfaces/jazzy/sensor_msgs/msg/Temperature.msg) keeps degrees Celsius, variance (0 means unknown), measurement timestamp and a fixed sensor frame. The mapper rejects unknown keys, negative time, unrecognized frames, nonfinite values and out-of-range values. Do not remap a steady-clock measurement to an epoch. Simulation timestamps must be explicitly selected at both ends.
- [Noetic Header](https://raw.githubusercontent.com/ros/std_msgs/noetic-devel/msg/Header.msg) has a sequence field. Noetic [time](https://raw.githubusercontent.com/ros/roscpp_core/noetic-devel/rostime/include/ros/time.h) uses unsigned seconds. This limited mapper refuses zero sequence rather than inventing continuity. A fresh stream must explicitly assign a session and handle resets.
- [Jazzy Header](https://raw.githubusercontent.com/ros2/common_interfaces/jazzy/std_msgs/msg/Header.msg) lacks sequence. [Time](https://raw.githubusercontent.com/ros2/rcl_interfaces/jazzy/builtin_interfaces/msg/Time.msg) uses signed 32-bit seconds and nanoseconds below one billion. Require an explicit sequence on import and reject negative seconds in this nonnegative simulation domain. Without side data this conversion loses sequence.
- [Trigger](https://raw.githubusercontent.com/ros2/common_interfaces/jazzy/std_srvs/srv/Trigger.srv) carries an empty request and a success flag with text. A missing or mismatched reply raises an error. Failure, timeout and a negative application response must remain distinct.

Run `python tools/ros_fields.py --ros 1` or `--ros 2` for a local example, then `python tests/adapters.py --exe <native-binary>`. No ROS software is loaded. 映射器只处理本地数据结构。ROS 2 序号必须额外传入，ROS 1 序号零值与超宽值不可自动转换。

## Architectural differences / 架构差异与来源

ROS 1 uses [Master registration and lookup](https://raw.githubusercontent.com/ros/ros_comm/noetic-devel/tools/rosmaster/src/rosmaster/master_api.py), with separate [TCPROS topic](https://raw.githubusercontent.com/ros/ros_comm/noetic-devel/clients/rospy/src/rospy/impl/tcpros_pubsub.py) and [service](https://raw.githubusercontent.com/ros/ros_comm/noetic-devel/clients/rospy/src/rospy/impl/tcpros_service.py) handshakes. [REP 3](https://www.ros.org/reps/rep-0003.html) records the end of Noetic support in May 2025. Use only an isolated, disposable legacy environment. The [ros1_bridge documentation](https://github.com/ros2/ros1_bridge) describes build-time mappings and the lack of official Ubuntu 24.04 support. Its [conversion rules](https://github.com/ros2/ros1_bridge/blob/master/doc/index.rst) can lose one-sided fields.

ROS 2 Jazzy is the first tested adapter target, based on [REP 2000](https://www.ros.org/reps/rep-2000.html). Client libraries use [rcl](https://github.com/ros2/rcl/blob/jazzy/rcl/src/rcl/publisher.c), the [rmw abstraction](https://github.com/ros2/rmw/tree/jazzy/rmw) and [rosidl](https://github.com/ros2/rosidl/tree/jazzy/rosidl_adapter) type generation. An independent implementation would need [name mapping](https://design.ros2.org/articles/topic_and_service_names.html), participant discovery, endpoint matching, serialized representation, [RTPS](https://www.omg.org/spec/DDSI-RTPS/2.5/About-DDSI-RTPS), [XTypes](https://www.omg.org/spec/DDS-XTypes/1.3/About-DDS-XTypes), QoS and request correlation. [rmw_zenoh](https://github.com/ros2/rmw_zenoh/blob/jazzy/docs/design.md) has its own keys, liveliness and router behavior. Shared data concepts alone cannot establish compatibility.

[pluginlib](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Pluginlib.html) uses base classes, declarations and build exports. [Components](https://github.com/ros2/rclcpp/blob/jazzy/rclcpp_components/include/rclcpp_components/register_node_macro.hpp) require node options and interfaces. See [composition](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Composition.html), [Nav2](https://github.com/ros-navigation/navigation2/blob/jazzy/nav2_core/include/nav2_core/global_planner.hpp) and [RViz](https://github.com/ros2/rviz/blob/jazzy/rviz_common/include/rviz_common/display.hpp). The planned plugin protocol is a separately supervised process with a signed manifest, version and capability allowlist. This design has no implementation or compatibility level yet.

## Live acceptance plan / 真实互通验收方案

The [first isolated run](ROS2.md) covered both temperature directions, positive health and the incompatible QoS case. Keep the following procedure as a regression gate.

1. Use a disposable, network-isolated VM without hardware, credentials, external peers or private files. Pin Ubuntu 24.04, ROS 2 Jazzy and rmw_fastrtps_cpp. Restrict DDS discovery to localhost, clear static peers, select a dedicated domain and verify traffic confinement before testing. The domain is not authentication. [Discovery controls](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html) do not cover rmw_zenoh. Leave its [router](https://github.com/ros2/rmw_zenoh/blob/jazzy/rmw_zenoh_cpp/config/DEFAULT_RMW_ZENOH_ROUTER_CONFIG.json5) disabled.
2. In distinct processes run synthetic Rove → adapter → ROS subscriber, then independent ROS publisher → adapter → Rove monitor. Use 1,000 known samples per direction at 10 Hz. Verify sequence side data, time, frame, temperature, variance, duplicates, order, limits and restart. Do not connect to physical topics. Repeat on a separately isolated Noetic installation.
3. Exercise the Jazzy [sensor QoS and service QoS](https://github.com/ros2/rmw/blob/jazzy/rmw/include/rmw/qos_profiles.h) separately. Sensor data uses keep-last 5, best effort, volatile. Services use keep-last 10, reliable, volatile. Test a best-effort publisher against a reliable subscriber as a negative match. Local queue policy is independent of DDS reliability.
4. Issue 100 read-only health requests, inject unavailable service, timeout, late reply and restart. Require correct correlation, no fabricated success and no stale state. Save versioned, synthetic, anonymized evidence for each direction and negative case. Measure matching workloads per [benchmark plan](BENCHMARK.md) before any comparison.
5. 仅按上面的独立实验证据标注对应的发行版、方向与功能。每个插件另查来源、许可证、签名和权限。若无法安全隔离，保留未支持状态。

## Explicit axes / 六维逐项矩阵

“—” means unsupported or untested in this alpha. “Fields” includes only the restrictions above. A separately hosted adapter will never imply direct binary compatibility.

|Target|Source / 源码|Protocol / 协议|Message / 消息|Semantics / 行为|Runtime / 运行时|ABI / 二进制|
|---|---|---|---|---|---|---|
|Rove 0.1.0-alpha.6 candidate|Delivery v1, WorkerInbox, WorkerSignal, DisplayLease|RVF and RVR1 unchanged|Synthetic humidity is local only|[Display expiry limitations](DISPLAY-LEASE.md)|Windows and WSL Linux|Recompile headers|
|Rove 0.1.0-alpha.5|SDK v0, display::Panel|RVF 1.0, RVR1 unchanged, separate RDN1 v1.0|Temperature v1 and display events on independent paths|Per-field grants, expiry, correction, cancellation and byte limits|[Finite notification trace](NOTIFY.md)|Recompile headers|
|Rove 0.1.0-alpha.4|SDK v0 plus display opt-in|RVF 1.0|Temperature v1|Paused display discard only, protected ordinary readers|Windows and WSL 2|Recompile headers|
|ROS 2 Humble Temperature and Trigger|—|—|Fields ↔|Synthetic temperature and positive health only|[Isolated Jammy lab](https://github.com/Zeruik/rove-runtime/actions/runs/52223227989)|—|
|Rove 0.1.0-alpha.3|SDK v0 example|RVF 1.0|Temperature v1|Queue, time, cancellation, recovery tests|Windows and WSL 2|No public binary ABI|
|ROS 1 Noetic Temperature|—|—|Fields ↔|Restricted time and frame|[Noetic lab](NOETIC.md) after alpha.4 ↔|—|
|ROS 2 Jazzy Temperature|—|—|Fields ↔|External sequence, isolated incompatible QoS check|Jazzy simulation ↔ via adapter after alpha.1|—|
|Noetic Trigger|—|—|Empty request and positive reply|Local status only|Isolated rospy after alpha.4|—|
|Noetic Empty|—|—|Empty request and response|Health query only|Isolated rospy after alpha.4|—|
|Jazzy Trigger|—|—|Empty request and positive reply|Positive status|100 calls via post-release adapter|—|
|Jazzy [Imu](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/Imu.msg)|—|—|Synthetic SI fields ↔|Explicit lab clock, local sequence, covariance sentinels|Jazzy isolated lab ↔ after alpha.2|—|
|ROS 1 nodelet|—|—|—|—|—|—|
|ROS 2 pluginlib, rclcpp components|—|—|—|—|—|—|
|Nav2, RViz|—|—|—|—|—|—|

[Jazzy lab run](https://github.com/Zeruik/rove-runtime/actions/runs/52200968079/job/161422415373) · [C++ adapter](../adapters/imu/jazzy.cpp) · [independent Python peer](../tests/imu_peer.py) · [native checks](../tests/imu.cpp)

At 7e4215b the isolated Jazzy Fast DDS lab exchanged 1,000 synthetic sensor_msgs/msg/Imu messages each way between separate processes, reliable depth 10, one outstanding. The peer and graph compared exact timestamps, frame IDs, quaternion xyzw, rad/s, m/s² and all three row-major covariance matrices. Unknown covariance uses all zeros. Unavailable estimates use a leading −1 and zero values in this profile. Invalid frame, malformed stamp, unknown clock, future, duplicate, rollback, expiry at 9 ms and recovery were local C++ checks. The simulated receiver tick is 1 ms after the expected capture, independent of wall time. No prediction topics, reconnect test, physical sensor, ROS 1 runtime or binary compatibility claim.

隔离 Jazzy 仿真中双向各验证 1000 条标准 IMU 消息。时钟约定由实验提供，接收序号本地生成。9 毫秒过期和时钟回退是本地注入，不能推断网络延迟或设备支持。此实验未打入 alpha.2。

### Restart probe in alpha.3 / 重连实验范围

The Python peer waits for both C++ endpoints to disappear before launching another C++ process on the same topics. A fresh receiver starts a new local sequence. The peer omits synthetic capture 3, then sends offsets of +2 ms, −8 ms and −18 ms relative to capture 4 before two valid observations. At a simulated arrival of capture 4 plus 1 ms these test future time, the 9 ms expiry boundary and a repeated stamp. Rejections must leave sequence and accepted stamp unchanged. Only the workflow log for the corresponding source revision can confirm success.

进程退出和重新发现由实际 Jazzy 节点完成。采集缺口与偏钟由合成对端生成。此测试不测网络丢包率、跨会话身份认证、断电、硬件或真实时钟同步。

### Kinet file exchange / 单向文件互通

The [teaching example](LESSON.md) writes a narrow synthetic subset of the [Kinet 0.2.1 CSV interface](https://github.com/Zeruik/Kinet/blob/v0.2.1/docs/FORMAT.md). A separately downloaded public Python application, SHA-256 b28136319ae53d35c952467c255eb66ee58b2a468a9eb77b495ad4706ce2cb81, was checked against the release metadata and checksum list. No Kinet code or runtime is bundled. Offline import, inspection, replay and 20 Hz alignment produced nine IMU events and three frames, source ID 0fc43950120e8336bc9b68f65e3e01b8d9b991ae2bfd877d2dfbbb28c6d2d3aa. Only gravity-free world-axis planar acceleration is exported. No live or bidirectional bridge.

### Independent adapter runs / 独立适配器验证

Commit 539162e passed [Noetic](https://github.com/Zeruik/rove-runtime/actions/runs/52230014831) and [Jazzy and Humble](https://github.com/Zeruik/rove-runtime/actions/runs/52230008389) in separate Linux environments. These runs identify the source baseline. Check the exact release commit independently. The Noetic worker can restart once before a write. An injected missing acknowledgement left one delivered observation unconfirmed and stopped the stream. Only measurement and read-only health paths were exercised. No RDN1 events reached ROS.

在隔离环境中验证了指定源码版本。Humble 限于温度和健康查询，Jazzy 另测 IMU。Noetic 仅在未写入时允许一次工作进程替换。已处理但未确认的样本不得重发。各实验不代表 ROS 1 与 ROS 2 直接互通。

### Post-release Noetic discovery / 发布后发现恢复

[Master restart evidence](NOETIC.md) covers a forced lab Master process exit between two idle sessions. Four fixed registrations were lost and explicitly rebuilt. The replacement peer verified Temperature in both directions, Trigger and Empty. This is separate from the ROS 2 DDS tests and from the offline codec. No release includes the legacy runtime.

### Legacy ROS 1 plan at alpha.4 / 发行时的历史计划

Subsequent [Noetic simulation](NOETIC.md) covers the narrow post-release test. 以下仅记录 alpha.4 发布时状态。

[ROS Noetic support ended on 2025-05-31](https://index.ros.org/r/ros_comm/). No isolated ROS 1 installation was available. Keep the existing offline mapping classification. Before any live check, review the provenance, redistribution terms, individual package licenses and security limits of an available archived environment. Require disposable offline isolation, loopback-only master and nodes, no credentials, hardware or shared work directories, a non-root account and bounded runtime. Record the exact distribution, packages and message definitions. Run independent rospy and adapter processes using synthetic sensor_msgs/Temperature only. Check Header sequence, secs/nsecs, frame, values and variance in both directions, then disconnect, reset the session and reject stale samples. Do not ship a legacy runtime in Rove.

Noetic 已停止维护。本次未下载旧运行时。仅在来源与许可核准、无外网和设备的独立环境中验证标准温度消息。旧版主节点和客户端仅可使用回环地址，并核对会话切换、序号、时间和单位。离线字段映射不能证明 ROS 1 实际通信。

### Kinet 0.2.2 · Fixed file round trip / 固定文件往返

The public [recording profile](https://github.com/Zeruik/Kinet/blob/v0.2.2/docs/FORMAT.md) was exercised using the [lesson](LESSON.md). The separately verified 0.2.2 Python application ran offline under Linux in an isolated temporary filesystem. Its actual replay was consumed by independently built Rove Windows and Linux clients. Both delivered nine planar observations, matched the replay digest, reconstructed the canonical source digest observed on 0.2.1 and reproduced the three alignment choices. At 100 ms event 8 is still unavailable until 101 ms. Only the external file test establishes this narrow interoperability. The CI fixture has no Kinet dependency. No general JSON parser, online protocol, full 3D IMU mapping, ABI, control authority or authentication is implied.

[RDN1 v1.0](RFC-004.md) · Separate optional byte stream with independent [local tests](NOTIFY.md). RVF1/RVR1 unchanged. No ROS mapping or shared-library ABI. Old clients use only measurements.

[RRH1](ROOM-FIELDS.md) · RelativeHumidity in Noetic and Jazzy has offline field checks only. No live publisher, subscriber, serialization or lifecycle equivalence claimed.

[Room ROS history](ROOM-ROS-HISTORY.md) · RHC1 · Preview 2 offline temperature and humidity comparison. Noetic/Jazzy file pins checked, Humble definitions subsequently checked under RNX1. Visibility and callback results cannot be inferred from Header.

[Room overlap](ROOM-OVERLAP.md) · RNX2 · Two independent publishers on dedicated generation topics. One outstanding per publisher. Callback cancellation leaves the processing result unknown. No shared-topic identity guarantee.

[Shared results](ROOM-ENVELOPE.md) · ROE1 shared history · Noetic, Humble, Jazzy · standard fields preserved without replay attribution. Explicit replay identity requires a custom decoder and trusted publishers.

[RNP1](ROOM-PROFILE.md) · Optional local C++/Python profile for transactional period and age validation, pause and resume. No ROS parameter or lifecycle services. 本地成组改参与生命周期已验，ROS 互操作待验。

[RPE1](ROOM-CHANGES.md) · Local only. Two predefined integer parameters with change history, no ROS parameter services or DDS event topic. ROS 互操作未验。

[ROS 2 GetParameters](ROOM-ROS-PARAMETERS.md) · Humble and Jazzy read a closed RPJ1 snapshot through an explicit rclpy GetParameters adapter. The local RNP1 and RPE1 paths remain standalone. No native event stream, live synchronization, mutation or ROS 1 parameter bridge.

[Historical ParameterEvent](ROOM-ROS-EVENTS.md) · Humble and Jazzy consumed standard ParameterEvent on a dedicated historical topic. The snapshot query alone has no live event stream. Session and revision remain local.

[Action inventory](ROOM-ROS-ACTION.md) · Native arithmetic Action tests blocked by the fixed image inventories. No actionlib or ROS 2 Action parity claim.

[Room CSV](ROOM-CSV.md) · Optional source-only RN1-HISTORY to canonical CSV and back. Temperature and humidity only. No dynamic loading or change to the original SDK.

[Read-only preview](ROOM-PREVIEW.md) · room-preview/1 reports an exact built-in profile match, unknown-only fields and unrepresentable requirements. The CSV wire profile stays room-csv/1.

[Atomic parameter lab](ROOM-ATOMIC.md) · Humble and Jazzy applied a native atomic parameter pair to a disposable historical row filter only. RNP1 and RPE1 remain standalone.

[Managed history](ROOM-MANAGED.md) · Humble and Jazzy native lifecycle labels and state readback passed for one isolated historical reader. The data gate is application logic. No RAJ1 or Action equivalence.

[Late room readers](ROOM-QOS.md) · Humble and Jazzy reliable late subscription with live Fast DDS writer, depths 1 and 3 and volatile readers tested on fixed room history only.

[Writer lifespan](ROOM-LIFESPAN.md) · Humble and Jazzy Fast DDS transient local, reliable depth 4 with 0.5 s and 60 s writer lifespan under graceful exit and live retention only.

[Room choices](ROOM-CHOICES.md) · Select snapshot, event, atomic update, managed reader, late history and expiry by evidence requirement.

[Managed session binding](ROOM-BINDING.md) · Humble and Jazzy native readback plus private local inspection of sealed Room sessions only.

[Room compatibility v1](ROOM-COMPAT-V1.md) · Pinned checklist, native API limits and standalone standard-library review.

[Two local readers](ROOM-READ-CUT.md) · Two trusted local threads with one native lifecycle client. No general concurrent ROS endpoint.

[Late receipts](ROOM-LATE-ACK.md) · Local receipt ordering only. No general concurrent or durable ROS receipt service.

[Operation IDs](ROOM-OPERATIONS.md) · Same-activation reads are local to the managed fixture. No native ROS cancellation API claim.

[Cancellation order](ROOM-CANCEL-ORDER.md) · Two local thread orderings in the isolated history fixture. No ROS Action claim.

[Bounded model](ROOM-MODEL.md) · Bounded local differential checks only. No new ROS interface or release.

[Receipt review](ROOM-RECEIPT-REVIEW.md) · Room SDK preview.1 writes and both previews inspect the same fixed history. The observer belongs to the checkout. Existing Humble/Jazzy lifecycle evidence was compared offline only.
