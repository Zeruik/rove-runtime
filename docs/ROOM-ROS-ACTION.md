# ROS 2 Action and local RAJ1 / 任务兼容性边界

[RAJ1](ROOM-JOB.md) reads six pairs from a sealed archive. A Fibonacci calculation can test the ROS goal protocol with harmless, finite work. It cannot represent RAJ1 statistics, original archive identity, durable progress or result retention.

## Source review / 官方契约

|Source|Humble|Jazzy|Scope|
|---|---|---|---|
|example_interfaces|[action](https://github.com/ros2/example_interfaces/blob/humble/action/Fibonacci.action)|[action](https://github.com/ros2/example_interfaces/blob/jazzy/action/Fibonacci.action)|int32 order, int32[] sequence in result and feedback|
|action_tutorials_interfaces|[action](https://github.com/ros2/demos/blob/humble/action_tutorials/action_tutorials_interfaces/action/Fibonacci.action)|[action](https://github.com/ros2/demos/blob/jazzy/action_tutorials/action_tutorials_interfaces/action/Fibonacci.action)|feedback uses partial_sequence|
|rclpy|[client](https://github.com/ros2/rclpy/blob/humble/rclpy/rclpy/action/client.py) / [server](https://github.com/ros2/rclpy/blob/humble/rclpy/rclpy/action/server.py)|[client](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/action/client.py) / [server](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/action/server.py)|send_goal_async, cancel_goal_async, get_result_async and cooperative server cancellation|

Reviewed action definition Git blobs were 80b94e13645c79b60640c90f9dae7180badd874f and 9183d9e2c24e3909f01c1312222fa1544411e2b5 respectively in both branches. Upstream definitions provide a contract only. At commit 1e3a158 use the [fixed workflow](../.github/workflows/room.yml) with parameters=true, shared=false, overlap=false. Later parameter tests omit this inventory. Read RoomActionTypes from the installed rosidl_runtime_py action index after the room checks. Do not install packages, generate substitute types or point to an existing deployment.

## Acceptance contract / 验收契约

|Question|Local evidence|ROS 2 gate|
|---|---|---|
|Was work accepted?|Session, archive pin and numeric ID|Check acceptance and goal UUID separately for each request. Never derive UUID from a numeric ID alone.|
|How far did it get?|Latest committed segment|Validate each feedback prefix against independent arithmetic and its goal UUID. Feedback is transient.|
|Was it cancelled?|Intent alone leaves outcome unknown|Require the requested UUID in goals_canceling, then terminal CANCELED. Treat any partial payload as incomplete.|
|Did it finish?|Verify stored result and archive again|Require SUCCEEDED plus the exact expected sequence. A missing result stays unknown even after full feedback.|
|Did a downstream consumer process it?|Receipt unknown even after readback|No inference from result availability. Never resubmit automatically.|

[Local interruption evidence](../evidence/room-job.jsonl) covers Windows and WSL. RAJ1 retained unknown after interruptions at three and six segments. The cancellation test stopped after two segments. An interrupted cancellation request did not establish terminal cancellation. A stored result could survive a missing reply. These observations are specific to RAJ1.

## Installed scope / 实际可用范围

[Run 52476128434](https://github.com/Zeruik/rove-runtime/actions/runs/52476128434/job/162339209930) checked 1e3a158, attempt 1. [All fixed summaries and inventories](../evidence/room-action-inventory.jsonl) are retained. The [historical index check](https://github.com/Zeruik/rove-runtime/blob/1e3a158/tests/room_parameters.py) reads locally installed definitions inside each isolated ROS 2 image. It makes no graph or endpoint queries.

|Image in room.yml|Indexed action types|Arithmetic test status|
|---|---|---|
|Humble d36111ed657a|tf2_msgs/action/LookupTransform only|blocked|
|Jazzy 5d9ea0b0c69e|tf2_msgs/action/LookupTransform only|blocked|

两套镜像均缺少算术或统计任务类型。LookupTransform 表达坐标变换查询，与算术序列和归档统计的目标、反馈、结果语义不同。未调用该接口。没有启动 Action 客户端或服务器。CI 成功只证明清单读取与原有回归通过。没有测得任何原生 Action 接收、取消、反馈或完成。此限制仅适用于上述镜像。

All prior summary fields matched after excluding run metadata. Noetic, Humble and Jazzy each retained [6 + 3](../evidence/room-origin-nodes.jsonl). Each ROS 2 reader retained [2 results for 3 callbacks](../evidence/room-origin-query.jsonl) with one deliberate timeout, [4 events](../evidence/room-origin-standard.jsonl) and [zero identifiable receipt sessions](../evidence/room-origin.jsonl). The 624 B and optional 439 B remain specific to those historical events.

## Deferred fixture / 待验计划

仅当经批准的隔离环境预装同一示例类型，才使用两个独立本地软件进程和单在途目标。限定 order 为 6 或 7，另以 0 验证拒绝。示例自行约定 order 表示项数。每次一项，结果由独立固定向量核对。

1. Reject zero without publishing progress. Accept six and check the terminal sequence [0, 1, 1, 2, 3, 5].
2. Hold seven after feedback [0, 1] while allowing the executor to process cancellation. Correlate the cancel response and terminal status separately. Fail the case on wrong UUID, mismatched prefix or a success claim based only on cancel acceptance.
3. In a separate goal with a new UUID deliberately withhold the result past a bounded observation window. Record unknown, submit no replacement and keep any subsequent observation separate. Bound discovery and each response wait to ten seconds and retain every failure.
4. Preserve the prior room regressions in the same revision. Keep RAJ1 statistics local. Any future mapping to a typed archive goal requires a separately reviewed contract for source, pin, session, segments, units and retention.
