# Managed reader and sealed sessions / 生命周期与封存会话

[Run 52485097177](https://github.com/Zeruik/rove-runtime/actions/runs/52485097177) · [Evidence](../evidence/room-binding.jsonl) · [Binding](../tests/room_binding.py) · [Reader](../tests/room_managed.py)

Use the existing isolated room workflow at 55c64820f1dd6f7847c05b9a74ecd52a9abe9854 with parameters, atomic_view, managed_history, late_history and lifespan enabled. Confirm main SHA. For offline staging run `python -I -B -S tests/room_parameters_stage.py` with the existing compiler and pinned Room SDK. Windows and WSL both checked the two independent SDK runs, rejected swapped, duplicated and truncated seals, and validated the local projection. Native ROS checks ran only in the two isolated hosted ROS 2 images.

两次独立运行均正常关闭。SDK 检查封存摘要后给出 RPJ1，修订号 12，参数事件末序号 2，当前标记为 false。两份 RN1 原档逐字节相同，不能据此判断会话。测试按显式顺序把第一、第二份会话分别绑定到两次成功配置。每次绑定检查两份封存记录与既有来源文件、版本和固定归档摘要。原会话始终关闭，节点 active 仅允许读历史。

|Per distribution / 每版|Count|Decision|
|---|---:|---|
|history|3|Active with selected session. Each read returns the same 12 tuples.|
|unavailable|13|11 non-active checks plus 2 stale active labels after deactivation.|
|mismatch|6|Each activation rejects another session, an old revision and an unsupported schema.|
|unknown|4|Each activation omits the state or the ticket in separate negative cases.|

Only successful configuration advances the selection. A refused cleanup leaves the first active reader intact, accounting for its second successful read. Deactivation blocks access before cache release. Cleanup clears the binding. The first session cannot read the second activation. These fixed sessions share the same archive, so the three reads do not establish 36 new observations.

Trace rows contain zero-based lifecycle step, successful configuration count, probe, supplied state label, response and tuple count. The evidence export uses sdkRevision for the SDK revision printed as revision in the job and reserves revision for Git. No identifiers from temporary sessions are published.

GetState and ChangeState are native. The ticket and tuple inspection use a private local test pipe. Single client, serialized requests, trusted staging, no authentication or concurrent transition guarantee. Missing inputs are injected, not measured network loss. Unknown never triggers retry. No live Room SDK state change, processing receipt, task result, or real-time guarantee follows from lifecycle state.

旧 15 份摘要除运行标识外一致，另两份 Lifespan 的回调序列与发布者、期限及归档状态一致，时间单独保留。Noetic 只验证原有温湿度回环。未更改 SDK 包、运行时默认值或发布资产。
