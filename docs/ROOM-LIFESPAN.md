# DDS lifespan, writer exit and replay / 三种期限

[Fixture](../tests/room_lifespan.py) · [Fixed run](https://github.com/Zeruik/rove-runtime/actions/runs/52482969577) · [Records](../evidence/room-lifespan.jsonl)

## Design / 实验

Use the existing room workflow at 5c587aeec6b96807cfefb4baf02a268c322cdfa0 with parameters, atomic_view, managed_history, late_history and lifespan enabled, shared and overlap disabled. The manual workflow is restricted to main. Confirm the run revision. Only the existing disconnected read-only containers with loopback and rmw_fastrtps_cpp participate. No ROS 1 lifespan inference.

Two fresh processes publish identical synthetic pairs 4 and 5 once each on separate typed topics for each offered lifespan. Both sides request reliable transient local history with KEEP_LAST 4. Only the writers set lifespan (0.5 or 60 s). One writer exits normally before reader initialization. Its exit code must be zero. The other stays alive until the independent reader finishes. After matching, observe for about two seconds, release pair 6 on both live lanes once, then observe for about two more seconds. Pipe traffic coordinates phases and timestamps only. Full standard message equality maps callbacks to the unique fixed archive tuples. No identity claim for other writers.

## Clock limits / 时间边界

All measured offsets are Linux monotonic nanoseconds relative to the parent epoch in each run. Each publish interval brackets all calls for that batch. Exit is the parent's observation of process completion. Join marks the start of reader initialization. Callback timestamps include waiting until the reader spins. The gap from the latest batch return to join and the interval from the earliest batch start to observation end bound application elapsed time. Scheduling, DDS internal timestamp choice, timer granularity and cross-clock offset are not calibrated. No claim about exact transport expiry or physical clock accuracy.

原始 RN1 归档与上一轮[晚订阅实验](ROOM-QOS.md)一致。模拟可见时间为 81 ms 时，第 4 对已达到或超过 8 ms 时限，第 5 对仍有效。这个时钟与实际发布进程分离。第 6 对仅检查匹配后的通路，仍是历史数据。未观察到回调只描述有限窗口内的现象。独立档案可回读，原订阅者何时看到、是否处理均未知，不自动重试。

## API failure retained / 首次失败保留

[First run](https://github.com/Zeruik/rove-runtime/actions/runs/52482526826) at d63b870 failed in Humble while collecting counts. Subscription.get_publisher_count was absent. No Humble lifespan summary was emitted. Cleanup also interrupted the waiting writer. Jazzy completed and its [first output](../evidence/room-lifespan-first.jsonl) is retained. Both [Humble](https://github.com/ros2/rclpy/blob/humble/rclpy/rclpy/node.py) and [Jazzy](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/node.py) expose Node.count_publishers for the fixed topic names. This reports graph counts. Live matching is checked separately at each writer endpoint and by the pair 6 callbacks. Neither timing nor expected sequences changed.

## Results / 结果

|Writer|Lifespan|Humble prior pairs|Jazzy prior pairs|Post-match on each distribution|
|---|---:|---|---|---|
|Alive|0.5 s|none|none|6|
|Alive|60 s|4, 5|4, 5|6|
|Exited|0.5 s|none|none|no new send|
|Exited|60 s|none|none|no new send|

Temperature and humidity sequences matched individually. No duplicate observed. Graph counts were one per live topic and zero per ended topic.

|Run|Latest batch return to reader start|Earliest batch start to end|Match report to release|Post return to end|
|---|---:|---:|---:|---:|
|Humble|1.128 s|5.345 s|2.005 s|2.006 s|
|Jazzy|1.137 s|7.342 s|2.001 s|2.007 s|

存活长时限通道收到已过应用期限的第 4 对。短时限通道没有收到模拟加入时仍有效的第 5 对。发布者主动退出时，即使观察窗口落在 60 秒内也未观察到旧数据。订阅方应独立检查来源、时钟和有效期，另保留可回放的原始档案。未测试异常崩溃、持久服务、不同 DDS 实现或实时性能。

Both runs preserved all 15 [previous summaries](../evidence/room-qos.jsonl) excluding run metadata. The sealed file was unchanged. Only the corrected run has both lifespan summaries. This fixture measures no middleware parity or speed advantage.
