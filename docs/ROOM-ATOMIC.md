# ROS 2 atomic parameter lab / 合成历史筛选的原子参数实验

## Contract / 范围

The [Humble](https://github.com/ros2/rcl_interfaces/blob/humble/rcl_interfaces/srv/SetParametersAtomically.srv) and [Jazzy](https://github.com/ros2/rcl_interfaces/blob/jazzy/rcl_interfaces/srv/SetParametersAtomically.srv) service definitions require all or none. [Reviewed source IDs](../evidence/room-atomic-refs.jsonl) identify branch texts separately from installed container packages.

[The fixture](../tests/room_atomic.py) creates a disposable rclpy node and one client in separate processes. The only target is /rove_lab_view in the existing disconnected, nonroot, read-only room container. Native SetParametersAtomically and GetParameters use the node's built-in services. Its validation callback requires two integer fields together. The observer filters native /parameter_events for changed fields on this node, ignoring declarations. The pipe coordinates the deliberate delay and independently checks local filter counts. Parameter traffic and event delivery use ROS 2.

- view.max_age_ms applies a strict age cutoff of 1–9 simulated milliseconds.
- view.take_every keeps one of every 1–6 historical pairs, starting at sequence 1.
- Inspection counts retained temperatures and humidity separately. A recorded simulated lag of 8 ms at pair 4 and 1 ms elsewhere gives an independent expected count for each configuration. All 12 input rows remain in the read-only RN1 file.

这两个参数仅影响一次性软件节点的历史筛选。不会改动原始采样配置、旧 SDK、真实节点或设备。Rove 的 RNP1 会话修订和 RPJ1 归档凭据没有映射进 ROS 服务。事件时间不用于推断原始订阅者可见时间、响应时延或处理回执。

## Verification / 复验

Use `py -3 -I -B -S tests/room_parameters_stage.py` or `python3 -I -B -S tests/room_parameters_stage.py` with the existing C++17 g++ and Python tools. This checks the local filter and history only. The native portion requires the approved [room workflow](../.github/workflows/room.yml) with atomic_view and parameters true, shared and overlap false. Leave the opt-in off for ordinary historical tests. No Action inventory is needed.

Each set attempt is sent once. Compare both fields on native readback and require the server's independent sample to agree. A valid value alongside stride zero must leave both defaults intact. For the last request the validator pauses before commit. The client waits for a 50 ms budget, removes its pending request and cancels the local future before releasing the validator. A later change event and a separate read can show current state. Neither retroactively supplies the missing service reply. No automatic retry.

## Results / 实测

[Run 52479856206](https://github.com/Zeruik/rove-runtime/actions/runs/52479856206/job/162351458476) tested 34d4360 on attempt 1. Windows and WSL independently produced the same archive hash and offline counts. [Humble and Jazzy](../evidence/room-atomic.jsonl) both yielded these results. Pairs use age in ms followed by stride.

|Attempt|Reply|Readback|Changed pair observed|Temperature / humidity retained|
|---|---|---|---|---|
|Initial|—|8, 1|—|5 / 5|
|1, 0|Rejected, view_bounds|8, 1|None observed|5 / 5|
|9, 2|Successful|9, 2|9, 2|3 / 3|
|1, 1|Unknown after local cancellation|1, 1|1, 1|0 / 0|

最后一次调用在验证回调中被刻意阻塞。客户端停止等待后，服务端仍应用了新值。原请求没有收到答复。再次读取只能确认当时的状态。筛选结果为零，原档案仍有 12 条记录。50 ms 是人工等待预算。事件计数仅覆盖本轮观察窗口。未验证并发写者、重启持久性、实际设备、实时保证或透明兼容。

The historical [6 + 3 loopback](ROOM-NODES.md), [read-only query](ROOM-ROS-PARAMETERS.md), [historical events](ROOM-ROS-EVENTS.md) and [optional local provenance](ROOM-EVENT-ORIGIN.md) retained their previous summaries, including zero uniquely attributable historical receipt sessions. Noetic ran only the historical loopback.
