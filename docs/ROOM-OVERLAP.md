# RNX2 · Two publishers and in-flight cancellation / 双发布者与在途取消

## Fixed contract before execution

Keep the [RNX1](ROOM-NODES.md) single-outstanding job as the default. Opt in to an isolated comparison on the same digest-pinned Noetic, Humble and Jazzy images. Two independent replay processes A/B read the same frozen nine-row history. One receiving process. Limit each publisher to one outstanding item and the receiver to two slots. Send both grants before resolving either, match in reverse issue order, and record actual callback order separately. This is bounded application overlap, not a promise about simultaneous transport.

Use identical measurements. Without topic lanes and source evidence compare only type, frame, capture stamp, measurement and variance. Never use Header.seq, arrival order or a surviving candidate after cancellation. If ambiguous leave the owner unknown. For the second analysis require both a fixed per-source, per-generation subscription lane and an independently retained matching source key. They are extra context. The side key is not in the standard message. Do not claim identity for indistinguishable same-topic publishers or authenticated attribution.

Pause A's second humidity callback after entry. Another thread cancels its pending association before release. Keep B active. Require actual graph disconnect on A, reconnect A on fresh generation topics, reject the old callback while new work is outstanding and continue only with subsequent history. Never resubmit the cancelled reading. No handling acknowledgement or ROS freshness is inferred. Preserve the historical expiry of temperature 4, second temperature's unknown processing, six slow-reader gaps and final humidity unknown. Keep all eight source files unchanged. Fail the run on timeout, overflow, duplicate acceptance or wrong binding. Record refused inputs and incomplete outcomes separately. No device, external network, command interface, prediction, speed comparison or release.

## Observed scope / 实测范围

[CI 52454602091](https://github.com/Zeruik/rove-runtime/actions/runs/52454602091/job/162268631566) · [tested revision 0703b15](https://github.com/Zeruik/rove-runtime/commit/0703b15f9de44269a838621ee245a7092744510a) · [application traces](../evidence/room-overlap.jsonl) · [trace review](../tests/room_overlap_review.py)

| Environment | B queued first, pairs | Wrong labels if always assigning A first, out of 18 | Ambiguous without lanes or keys, excluding Header.seq | Historical matches A / B | Cancelled unknown | Side-key payload B |
|---|---:|---:|---:|---:|---:|---:|
| Noetic | 5/9 | 10 | 18 | 8 / 9 | 1 | 4626 |
| Humble | 4/9 | 8 | 18 | 8 / 9 | 1 | 4698 |
| Jazzy | 4/9 | 8 | 18 | 8 / 9 | 1 | 4680 |

Every row is one bounded experiment. Queue order includes local callback scheduling and the deliberate cancellation barrier. The wrong-label column is a counterfactual derived from those queues. No such assignments were accepted. Never generalize these counts to packet ordering or loss rates. On Noetic the first five pairs had equal Header.seq. After reconnect A's temperature sequence restarted at 1 while B reported 4. ROS 2 has no such field. All 18 were ambiguous under the predeclared stable-field comparison. This projection removes publisher-specific routes and the header counter. The test does not compare all ROS middleware metadata, nor does it isolate the value of keys alone versus dedicated topics alone.

The two publishers are independent processes replaying the **same** archive and session. Each receives a fixed grant, publishes one standard message, and reports its locally retained key through a dedicated process pipe. The key contains the replay publisher, generation, message kind and RHC1 source key. The receiver independently reconstructs the expected bytes and checks the callback's fixed lane and exact stable fields. It collects both callbacks before committing results, B then A. No sequence, timestamp or arrival-order join. Key payload totals exclude pipe framing, synchronization, transport, archive and journal costs. Both routes and source metadata are trusted. No claim of authentication or recovery from a dishonest publisher.

A's humidity 2 callback paused after entry. A separate thread cancelled the outstanding association and released that callback. The measurement was received. Its application outcome remains unknown. B completed normally. Both old A subscriptions were removed and both publisher connections reached zero. New generation topics were established before continuing with temperature 4. A retained generation-1 callback was offered locally against the next humidity window and refused. This checks stale evidence after actual reconnect, without claiming a delayed ROS packet was observed. Duplicate resolution and swapped keys were local negative probes. No sample was republished. An expired historical record may be identified but cannot become timely. The unchanged archive still contains one expired temperature. Original processing and real-time visibility remain independent of historical matching.

三套环境使用同一固定九条合成归档、两个独立进程和一个接收节点。每个发布者最多一条在途，接收队列最多两条。两路相同观测不能仅靠时间和数值区分。取消发生在回调进入后、关联完成前。已收到不等于已处理，17 个历史匹配不能算作 17 个及时交付。额外源键走本地独立管道，依赖受信任的专用主题，不能推论共享主题也可可靠区分。八个输入文件逐字节不变。没有设备、外部网络或新发行。

## Reproduction / 复验

From a checkout run `python3 -I -B -S tests/room_identity.py` and `python3 -I -B -S tests/room_overlap_review.py` (Windows uses py -3). Both passed on Windows and WSL. The first tests both resolution orders, cancellation, missing and conflicting keys, stale callbacks, closure with unresolved records, and rejection of desktop ROS startup. The second independently checks the recorded per-pair outcomes, counters and ordering example. Neither starts ROS. The existing [manual isolated workflow](../.github/workflows/room.yml) accepts overlap=true for RNX2. Without it RNX1 remains selected. No new permissions, installation or SDK changes.
