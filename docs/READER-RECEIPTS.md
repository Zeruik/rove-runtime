# RDR1 · 普通观测回执 / Observation receipts

本地开发实验。保持 SDK v1、RN1、MCP 和默认订阅不变。固定合成源在一个事件循环中向三个独立队列发布。无需外部命令、设备、模型或网络。预测关闭。

Run from the checkout with `py -3 -I -B -S examples/room_receipts.py` or `python3 -I -B -S examples/room_receipts.py`. The example emits one report per reader. The test `tests/room_receipts.py` uses the pinned Observation SDK Preview 1 ZIP at build/obs-release/final.zip and its actual Fanout and Reader implementations. An in-memory synthetic adapter supplies graph events. No C++ process, desktop host or network transport was exercised here.

## Evidence contract / 核验规则

|事实 / fact|证据 / evidence|限制 / limit|
|---|---|---|
|recorded|RN1 完整解码及独立正文摘要 / complete archive plus expected body receipt|No claim about any reader|
|delivered|RFM1 read returned a matching observation to this reader|No proof of processing|
|confirmed|Reader reported processed after local list append, before the next read|No durable or external effect guaranteed|
|unknown|No report, missing acknowledgement or unobserved tail|Never retried implicitly|
|expired|Source or queue age ≥ 8 ms simulated at handoff|No value handed out|
|gap|Contiguous range and aggregate causes|No invented per-row cause|
|history|Explicit verified recorder lookup after end, only for a gap or expiry|Cannot change delivery or confirm processing|

Use `tools.observation_receipts.report(raw, body_sha, session, reader, kind, events)`. Supply trusted expected bindings separately. The local log is an ordered list of [elapsed_ns, event] pairs. Elapsed time starts at the lesson's monotonic origin. RN1 capture, visible and RFM1 at are simulation ns. Never subtract times from different clocks. Reader generation 1 only, joined before start, plain read only. The expected topic is kind 1 or 2 in the fixed lab schema. Inputs are trusted in-memory dictionaries. There is no signature, durable log, tamper protection or proof against a lying reader.

RFM1 stays unchanged. RDR1 adds processed and history events with matching session, reader, generation, kind and sequence. No later observation confirms a missing ack. An unsealed prefix preserves witnessed facts with the remaining tail unknown. A clean revoke with no queued loss closes the log. Other revoke forms, timed reads, reconnect generations and delayed asynchronous acknowledgements are outside this prototype. Reject inconsistent order, value, clocks, digest or identity. The verifier never invokes callbacks or requests recovery.

## Windows & WSL Ubuntu / 复验

[Raw events and reconciled facts](../evidence/room-receipts.jsonl) · Same 389-byte RN1 archive and application values with and without logging. The ordinary temperature reader received 5 of 6, confirmed 4, deliberately lost acknowledgement 2 after processing and expired 4 at exactly 8 ms. The lagging reader waited for completion, lost 4 to overflow and 2 to closure, then explicitly read 2 from history. It still has zero live deliveries. Humidity acknowledged 1 and 2 before revocation. The archive contains 3, whose reader outcome remains unknown. All 18 invalid cases were rejected on each platform.

两个温度读者各有独立队列，普通容量 6，慢端容量 2。湿度容量 6。温度第 2 条展示同一条记录的三种事实：已归档、普通读者已收到但处理结果未知、慢读者仅历史补读。无回执基线保留所有未知，不能从应用值反推回执。

Compact JSON event snapshots alone added 4393 bytes on Windows and 4399 on WSL, for 4782 and 4788 bytes including the archive. This excludes the derived report, Python memory and storage overhead. These are diagnostic sizes for one fixture, not bandwidth or latency benchmarks. Clocks and session IDs vary. No claim about crash persistence, independent processes, timing guarantees, ROS interoperability or exactly-once processing.

[RDJ1 · 退出与重启 / process restart](RECEIPT-RESTART.md) extends this local experiment without changing RDR1.
