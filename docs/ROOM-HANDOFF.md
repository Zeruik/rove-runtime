# RWH1 · Window or immediate dispatch / 有界交接

**Decision: keep existing defaults and pause this performance branch.** With a slow third callback, immediate dispatch moved waiting upstream on both platforms. Sparse delivery improved, yet neither ACK tails nor CPU and throughput consistently improved.

[Fixed plan](ROOM-HANDOFF-PLAN.md) · [Local workflow](../tests/room_handoff.py) · [56 trial records](../evidence/room-handoff.jsonl) · [Inventory](../evidence/room-handoff.cdx.json)

From the source root with Python 3.10+ run `py -3 -I -B -S tests/room_handoff.py` on Windows or `python3 -I -B -S tests/room_handoff.py` on Linux. Uses the original Node with ordinary temperature and humidity, no prediction. A fresh child shares one logical CPU with the parent. W reads nine before serving, I serves each record as read. Both use the same two local pipes, FIFO and nine credits. The publisher cannot admit a tenth record and reads replies only after posting the entire window. Therefore callback completion can improve without prompt sender knowledge. Different pipe setup from RBQ1, compare only within this experiment.

## Results / 结果

Four paired trials per scenario and OS. Medians of per-trial metrics. Times in µs except combined CPU ms for 540 records. Read includes send and scheduling until receive returns. Queue starts after admission. Delivery spans pre-send to callback validation, ACK ends when publisher reads the reply. Receiver peak includes interpreter in MiB. The requested sleep is 1 ms before records 4 and 7 in sparse sessions or inside callback 3 in slow sessions. Actual host scheduling varies.

|Platform|Load|Policy|Read p50|Queue p50|Delivery p50 / p95 / p99|ACK p99|Events/s|CPU ms|Peak MiB|
|---|---|---|---:|---:|---|---:|---:|---:|---:|
|Windows|Sparse|W|6.90|1786.75|1805.35 / 3259.40 / 3697.05|5233.10|2714|15.63|22.16|
|Windows|Sparse|I|8.65|0.55|21.40 / 97.15 / 128.45|5435.90|2672.5|39.06|22.08|
|Windows|Burst|W|35.35|98.20|143.65 / 513.05 / 709.80|807.10|22881|23.44|22.18|
|Windows|Burst|I|94.50|0.30|102.15 / 336.90 / 502.80|557.25|27158.5|15.63|22.08|
|Windows|Slow|W|51.20|1368.30|1482.05 / 2048.05 / 2420.80|2441.50|5049.5|15.63|22.18|
|Windows|Slow|I|1424.95|0.45|1480.35 / 2210.20 / 2457.60|2488.25|4812.5|46.88|22.14|
|WSL|Sparse|W|21.69|1217.48|1240.83 / 2369.99 / 2482.59|2491.55|3703|17.03|20.13|
|WSL|Sparse|I|38.08|0.32|49.24 / 119.99 / 178.94|2408.54|3744.5|17.60|20.02|
|WSL|Burst|W|22.71|64.39|91.70 / 139.32 / 181.42|191.14|58093.5|9.27|20.15|
|WSL|Burst|I|84.74|0.21|90.11 / 147.67 / 173.89|180.31|55177.5|9.79|20.15|
|WSL|Slow|W|17.89|1193.00|1223.77 / 1319.61 / 1366.96|1413.19|6816.5|13.62|20.15|
|WSL|Slow|I|1198.94|0.26|1209.52 / 1332.18 / 1426.40|1465.48|6759|13.99|20.15|

Idle receiver blocks on input for a requested 200 ms. Median CPU was below timer resolution on Windows and 0.037 / 0.038 ms on WSL (W / I). Windows CPU ticks near 15.625 ms make ratios unreliable. These short trials have no statistical parity claim. WSL shares its host with Windows. A brief Windows fault-only check took place while the Linux suite was active.

## Reliability / 故障边界

48 complete trials, 25,920 verified responses, zero missing or duplicated ordinals. 23,040 measurements and 2,880 late events by simulation age, independent of host latency. Each trial accounted for 37,920 logical bytes including timing ACKs, excluding framing, startup, control and warmup. 2,880 window-full checks refused a tenth reservation before any extra send. The six timestamps per record under build/room-handoff were independently checked for order, window boundaries, dispatch policy and all five percentile series.

|Fault on each OS|Policy|Confirmed|Unknown to sender|Never sent|
|---|---|---:|---:|---:|
|Data EOF after three|W|0|3|6|
|Data EOF after three|I|3|0|6|
|Receiver exits after third callback before ACK|W or I|2|7|0|

发送方关闭数据管道，保留回执通道。W 在接收端取消三条等待项，发送者未收到确认，记未知。I 已逐条确认三条。第二种故障用进程直接退出，第三条虽调用成功，发送者仍然只能确认前两条。没有补发或持久处理推断。首次 Windows 退出检查后加入仅故障模式使用的同步点，确保发送九条后才退出。Windows 两个退出检查单独复核，结果一致。WSL 使用同步点。正常负载没有新增同步。

慢端下，I 的应用队列几乎为空，但后续帧在读取前等待，双端 P99 和确认尾延迟上升，吞吐下降。稀疏流下 I 的回调完成更快，但 Windows 确认 P99 反升。拒绝切换默认，暂停性能调参。原 [WSL 24 秒超时](ROOM-IPC.md) 未查明。本地未发现可用的 ROS 1 或 ROS 2 测试环境。本实验不证明硬实时、持久化或 ROS 对标结论，未发布版本。
