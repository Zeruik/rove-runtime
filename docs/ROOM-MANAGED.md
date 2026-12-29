# Managed history reader / 合成归档读取节点

## Scope / 范围

[Humble GetState](https://github.com/ros2/rcl_interfaces/blob/humble/lifecycle_msgs/srv/GetState.srv) and [Jazzy GetState](https://github.com/ros2/rcl_interfaces/blob/jazzy/lifecycle_msgs/srv/GetState.srv) return the current state. [Humble ChangeState](https://github.com/ros2/rcl_interfaces/blob/humble/lifecycle_msgs/srv/ChangeState.srv) and [Jazzy ChangeState](https://github.com/ros2/rcl_interfaces/blob/jazzy/lifecycle_msgs/srv/ChangeState.srv) report whether the requested transition could be initiated. See [reviewed source IDs](../evidence/room-managed-refs.jsonl) for the definitions and rclpy implementations. Branch review and installed type support are distinct checks.

[The test](../tests/room_managed.py) checks type support before spawning a fresh LifecycleNode. The only client target is /rove_lab_history_reader in the same disconnected, unprivileged, read-only container. It sends fixed transition labels once each, obtains a separate GetState reply and checks both state ID and label. A local test pipe inspects the child cache and returned history tuples. No application data service is exposed. There are no external targets, device inputs, physical actions or user-supplied names.

配置时按固定摘要校验合成 RN1 历史并加载六对温湿度记录。未激活时保留缓存但禁止读取。激活后可读取历史。停用后关闭读取，清理时释放缓存。第二次配置重新核验原档。读取限制由本例回调实现，不能推断所有 ROS 节点都自动屏蔽数据。

## Acceptance / 验收

Require one initial state check, independent readback after every request and a final callback trace containing only accepted transitions. An inactive node must deny data even when the archive is loaded. A refused cleanup while active must preserve access. Finalized is observed before destroying the node. A missing service reply fails the check with unknown outcome and no automatic retry.

Node readiness is independent of [RAJ1 job progress](ROOM-JOB.md). An active reader offers history. It proves neither timely delivery nor downstream processing. Shutdown cannot certify a committed job result, cancellation or receipt. This test does not map RNP1 sessions, demonstrate a general lifecycle bridge or exercise ROS Action.

## Reproduction / 复验

With Python 3.10+ and g++ run `py -3 -I -B -S tests/room_parameters_stage.py` on Windows or `python3 -I -B -S tests/room_parameters_stage.py` on Linux. Local staging checks the 12-row source and refuses a truncated copy. It does not start ROS. Use only the approved [room workflow](../.github/workflows/room.yml) with managed_history, atomic_view and parameters true, shared and overlap false. The default remains off. A missing ROS type blocks the native check. No installation fallback.

## Results / 结果

[Run 52480725665](https://github.com/Zeruik/rove-runtime/actions/runs/52480725665/job/162354345654) tested 3989a65 on attempt 1. Both images loaded LifecycleNode, GetState, ChangeState, State and Transition before running the reader. [Raw summary rows](../evidence/room-managed.jsonl) use request label, response, state ID, state label, cache present and accessible row count. Null row count means access withheld. The initial snapshot has no request.

|Per ROS 2 distribution|Humble|Jazzy|
|---|---:|---:|
|State and cache checks|14|14|
|Successful transitions and corresponding callbacks|9|9|
|Refused transitions with unchanged state|4|4|
|Active snapshots with 12 matching history tuples|3|3|
|Other snapshots with data withheld|11|11|
|Archive unchanged at exit|yes|yes|

两轮配置、激活、停用、清理后，从未配置状态关闭，读回 finalized。未配置时两次激活、未激活时重复配置、激活时清理均被拒绝。三次可读检查复用了同一份历史，不能累计为 36 条新观测。未模拟服务超时、并发管理、崩溃重启或回调失败。

All 11 [prior summaries](../evidence/room-atomic.jsonl) matched excluding run metadata. Noetic, Humble and Jazzy retained the 6 + 3 loopback. The two ROS 2 fixtures preserved read-only query results, historical event ambiguity, provenance cost and the applied update with unknown receipt. Noetic exercised no managed lifecycle.
