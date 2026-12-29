# Local recovery diagnostics and IPC / 本地恢复诊断与跨进程对照

## ROC1 · Timeout still open / 超时仍未解决

The original [24 s failure](ROOM-OWNER.md) was a fresh recover process reading a stopped session. There is no live subscriber queue on that path. A later read found the renamed archive without a commit, no recovered copy and no recovery temporary. That snapshot cannot identify the original blocking operation. The original folder is unchanged. No automated retry.

Use `python3 -I -B -S examples/room_owner.py inspect SESSION --trace` for a read-only trace. Explicit recover accepts the same flag. Per-stage monotonic ns go to stderr, JSON stays on stdout. The ROC1 harness retains the last 20 stage starts on timeout. Silence before the first marker is ambiguous. Markers before operations bound the interval, including descheduling and logging overhead. They cannot prove a kernel or disk fault.

[Independent diagnostic runner](../tests/room_timeline.py) · [raw stage starts](../evidence/room-timeline.jsonl). Python 3.10+. Run `python3 -I -B -S tests/room_timeline.py` after compiling the two [ROC1 examples](ROOM-OWNER.md). The optional retained mode used here copies the local stopped failure fixture into three new session directories with new keys per OS. No arbitrary path. One ordinary diagnostic per platform at the original 24 s communication timeout. In two separate negative controls, sleep 4 s **before** receipt validation or rename with a test-only 2 s timeout. Both operating systems stopped at the intended marker, preserving originals and any temporary. No final recovery in either injected case. New cold CLI reads confirmed 9 history, 8 processing confirmations, row 6 unknown and no callback.

|Single diagnostic, ms|Launch to ready|Receipt checks|fsync to close marker|Rename to next marker|Total including exit|
|---|---:|---:|---:|---:|---:|
|Windows|377.18|14.25|0.94|0.86|450.18|
|WSL Ubuntu on shared drive|151.39|280.42|1.13|3.86|579.56|

原故障无分段记录，无法归因。回执核对包含多次文件访问，本次 WSL 开销突出，不能由此断定导致了 24 秒超时。保留既有超时，不以重试消除失败。下次自然中断先看最后阶段与临时文件，缺失标记仍记未知。没有断电验证。

## RIP1 · Equal work at the application boundary / 同职责对照

[Plan fixed before timing](ROOM-IPC-PLAN.md) · [runner](../tests/room_ipc.py) · [all trial summaries and fault outcomes](../evidence/room-ipc.jsonl). Run `py -3 -I -B -S tests/room_ipc.py` on Windows or `python3 -I -B -S tests/room_ipc.py` on Linux. The standalone parent and child use the first allowed logical CPU (0 here), no change to the shell or global settings. Raw per-frame timestamps retained under build/room-ipc in send, read, callback validated, ACK received order. All 28,800 rows checked against all four percentile series.

Medians of four trial results per mode. Sender clock immediately before sending through callback comparison on receiver clock, same host monotonic time. Throughput includes ACK wait. CPU is sum of two process times per measured trial, coarse Windows accounting. Startup includes spawn through ready. Python anonymous pipe, no transport or hardware generalization.

|OS / subscriber|p50 / p95 / p99 µs|ACK p99 µs|Records/s|CPU ms|Startup ms|
|---|---|---:|---:|---:|---:|
|Windows reference|16.35 / 25.30 / 34.45|58.55|34,844.5|46.88|161.72|
|Windows RN1|18.00 / 27.95 / 36.15|58.10|32,566.5|62.50|152.06|
|WSL reference|8.62 / 11.01 / 24.98|40.23|56,375.5|27.19|153.29|
|WSL RN1|10.35 / 16.78 / 31.16|42.67|56,038.5|32.14|191.31|

Each trial verified 1,800 events, 1,600 within simulated age and 200 explicitly late. 97,600 application bytes including 20 B per ACK, excluding warmup, synchronization, framing and CPU report. No durable acknowledgement. Each mode and OS rejected duplicate, gap and malformed inputs. After one confirmed record, disconnect and withheld ACK left the second unknown, without retry. The one-second threshold guards response readiness, not a hard limit on OS process creation or all pipe operations.

参考实现复用解码器，独立实施最小序号、时间和新鲜度判断。Rove 承担通用订阅事件处理，两端共用完整结果核对。两者均单条在途，读取完成前含发送与调度，不能独立归因于排队。单核低负载并不覆盖积压或多读者。Rove 的 P99 和吞吐点估计均未打平。样本有限，未建立统计不劣。下一步定位通用分发成本并验证有界多条在途语义，保留本轮基线。

Noetic unmeasured. Humble and Jazzy unmeasured. No ROS executables on the checked paths or ROS installation under the WSL standard prefix. No installation, downloads or hosted jobs. Earlier [in-process results](PAIRED.md) are ineligible here. [Parity gates](PARITY-GATES.md) remain open. No release.
