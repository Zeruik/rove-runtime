# Jazzy simulation · 隔离环境真实互通

**[Independent run 52115710156](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156)** · 2026-12-27 UTC · [tested commit](https://github.com/Zeruik/rove-runtime/tree/2050b4b8818b02248c606f96b78ad67efd0f8a3d) · [Ubuntu job](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156/job/161148742272). This test followed the frozen alpha.1 release. Its portable binaries contain no ROS libraries and cannot speak DDS directly.

在 Ubuntu 24.04 虚拟机的独立容器内运行了真实 ROS 2 Jazzy。测试只用合成消息，没有接入实验室网络或设备。独立 ROS 进程主动收发温度并检查服务。已发布的 alpha.1 仅附离线映射，后续适配代码、验证范围和版本须单独辨认。

|Observed path / 实测路径|Result|Scope|
|---|---|---|
|Native greenhouse recording → RVR1 replay validation → Python adapter → ROS 2 subscriber|1,000 of 1,000|Synthetic time, fixed lab_probe frame, Celsius and variance checked against a separate CLI run|
|Independent ROS publisher → adapter → native pipe worker|1,000 of 1,000 and 1,000 acknowledgements|Different synthetic values, ordered against a deterministic fixture. The ROS 2 header carries no sequence|
|Jazzy std_srvs/Trigger → correlated local Health|100 successful requests|Empty request, success and active response only|
|Best-effort publisher → incompatible reliable subscriber|1 incompatible QoS event, 0 deliveries|A separate negative topic. This test does not simulate packet loss|

The target was 10 Hz, keep-last 5, best effort, volatile. The adapter reported 100.410 s from its first scheduled transmission through shutdown grace. This includes deliberate pacing. It cannot estimate round-trip latency, throughput capacity or network reliability. A successful finite run makes no delivery guarantee for best effort. The offer and reply directions are logically linked by the test peer.

The generated file is validated using the runtime before forwarding. The reverse endpoint is a live C++ worker. Neither endpoint implements a native DDS parser. Synthetic time and the sequence oracle are deliberately restricted. There is no interpolation, frame transform, general-purpose robot bridge, actuator, ROS 1 conversion or plugin host.

## Pinned environment / 固定环境

|Component|Observed revision|
|---|---|
|Official library/ros Jazzy ros-base Noble, linux/amd64|sha256:5d9ea0b0c69ebbedb74ca51a841bbbfdcbae373bf3f6721480c56004606499aa|
|ros-jazzy-rclpy|7.1.13-1noble.20261212.151636|
|ros-jazzy-rmw-fastrtps-cpp|8.4.6-1noble.20261212.062637|
|ros-jazzy-sensor-msgs|5.3.8-1noble.20261212.093941|
|ros-jazzy-std-srvs|5.3.8-1noble.20261212.121213|

Reproduce from the [pinned workflow](https://github.com/Zeruik/rove-runtime/blob/2050b4b8818b02248c606f96b78ad67efd0f8a3d/.github/workflows/verify.yml) using the 1,000 setting. The 30 setting is a smoke check. The workflow fetches a public commit and pinned image before testing. In the simulation step the process has only loopback networking, no capabilities, an unprivileged UID, a read-only filesystem, volatile scratch space, 1 CPU and 768 MiB of RAM. Only a small allowlist of scripts and a native test binary are mounted. Domain 47, localhost discovery, no static peers and rmw_fastrtps_cpp are required. Domain IDs alone provide no security.

Review [the adapter](../adapters/jazzy.py), [the independent peer](../tests/jazzy.py), [the six-axis matrix](COMPATIBILITY.md) and [the official QoS definitions](https://github.com/ros2/rmw/blob/jazzy/rmw/include/rmw/qos_profiles.h). The original run did not exercise service disappearance, stale replies, IMU, competing publishers, packet loss, a second RMW or a physical host. Preserve these gaps in the evidence for this revision.

## Alpha.4 simulation scope / 仿真范围

The [previous exact run](https://github.com/Zeruik/rove-runtime/actions/runs/52223227989) includes Humble and Jazzy synthetic Temperature and Trigger. Humble uses graph discovery only to start. Both require actual replies and a negative QoS event. The new Jazzy IMU check pauses the shared receiver after the first input in each direction, rejects discarding the ordinary inbox and drops one opt-in display copy. It requires every archive sample and every subsequent display copy to match before exit. This is a local SDK operation inside the isolated adapter. No remote control operation or prediction topic is exposed.

Humble 仅验温度与健康响应。显示副本测试位于 Jazzy 独立仿真适配器内。首次收样后暂停、拒绝清空普通订阅、仅丢弃显示副本并恢复。未接入硬件。该轮仅测 ROS 2，ROS 1 的后续证据见 [Noetic 隔离实验](NOETIC.md)。
