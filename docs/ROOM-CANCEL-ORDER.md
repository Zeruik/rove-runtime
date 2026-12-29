# Cancellation and read completion / 取消与读取提交

[Run 52488930790](https://github.com/Zeruik/rove-runtime/actions/runs/52488930790/job/162381891149) · [Implementation](../tests/room_read_cut.py) · [Traces](../evidence/room-cancel-order.jsonl)

Reader B, activation 2, three independent operation IDs. The key includes the sealed session ticket. A reader thread pauses after copying the twelve immutable synthetic history tuples. A separate dispatcher records cancellation intent. The gate lock serializes the final decisions. Each operation records v1 pending, v2 requested and a single v3 outcome. The controller releases the reader either after cancellation succeeds or before dispatching the final cancellation decision. A completed history read remains committed. The request remains visible in both cases.

|ID|Fixed order|v3 and internal rows|Observed read / cancel|
|---|---|---|---|
|2|Cancellation confirmed before releasing reader|cancelled, 0|cancelled / cancelled|
|3|Reader returns before cancellation decision|history, 12|history / terminal|
|4|Same as 3, suppress both receipts|history, 12|unknown / unknown|

取消请求只表达意图。终态 terminal 表示取消处理时操作已结束，不能据此单独判断读取成功。操作 4 的内部核验队列与调用方回执队列分开。两份回执都未进入调用方队列，故调用方保留未知。重复编号的负例止于准入，不重新执行或回滚。内存中结果确定后导出版本轨迹，仅作实验记录，无法证明断电持久性。

Windows and WSL ran the local fixture. Humble and Jazzy used the same local code under the managed reader at 4d4e016bb09118bd43e3ba9e6415c4277305303b with parameters, atomic_view, managed_history, late_history and lifespan enabled. Noetic ran only the original echo. Recheck the two summaries and 25 previous behaviors using Python 3 with `-I -B -S tests/room_cancel_order_review.py`. Lifespan intervals and callback order are checked separately from elapsed times.

Fixed barriers exercise two orders and an omitted-reply variant. No uncontrolled race coverage, ROS Action, network loss, crash recovery, or real-time guarantee. Archive data is historical. No live source or actuator is involved.
