# Same-activation reads / 同一激活期内的操作归属

[Isolated run](https://github.com/Zeruik/rove-runtime/actions/runs/52488104452/job/162379121068) · [Gate](../tests/room_read_cut.py) · [Evidence](../evidence/room-operations.jsonl)

RQS1 identifies a statistical query and RAJ1 a job. Neither identifies successive historical reads through the [managed reader](ROOM-BINDING.md). The existing grant contains reader, epoch and sealed session identity. The example adds an integer operation ID from 1 through 5 per grant. With two trusted readers the gate holds at most ten entries until reactivation. ID 1 retains the [previous schedule](ROOM-LATE-ACK.md). IDs 2–5 use one fixed observer with four reserved keys. This is local test logic, with no new ROS service, durable journal or SDK release.

|Reader A, epoch 1|Rows returned locally|Receipt before delayed 2|After delayed 2|
|---|---:|---|---|
|2 held acknowledgement|12|unknown|history|
|3 suppressed acknowledgement|12|unknown|unknown|
|4 cancellation at checkpoint|0|cancelled|cancelled|
|5 explicit fresh read|12|history|history|

同一份归档，操作 2、3、5 的读取结果完全相同。操作 4 在复制后、最终返回前由同步检查点取消。操作 5 是显式新请求。之后释放操作 2 的回执，仅更新编号 2。重复回执不改变结果，冲突成功回执不能覆盖取消。旧编号 2–5 的重复提交均未进入复制阶段。缺编号、浮点编号、越界编号及错误读者均拒绝。未自动重试，归档回读不证明原始订阅者收到或处理。

Windows and WSL ran the local SDK fixture. The isolated room workflow at d641e0d108c7ae88cf2dcdaeb7100e442a019e6b ran parameters, atomic_view, managed_history, late_history and lifespan. Humble and Jazzy ran these local operations inside the active lifecycle worker. Noetic ran the prior echo only. Both local platforms checked the two new summaries and 23 prior behaviors with `tests/room_operations_review.py` using Python 3 with `-I -B -S`. Lifespan comparison uses windows and callback order instead of identical elapsed times.

Only sequential extra reads with deterministic receipt delay and loss were exercised. The cancellation checkpoint does not measure an asynchronous cancel race. No claim of crash recovery, general ROS concurrency, identity authentication or exactly-once delivery.
