# ROE1 · Shared historical observations / 共享主题历史观测

## Scope fixed before execution

Two independent trusted local replay publishers read the same frozen indoor archive. Each issues the same six temperatures and three humidity observations. One receiver. Use one shared standard topic per kind and one shared envelope topic for both kinds. Compare the plain RN1 body and ROE1 locally, then standard Temperature / RelativeHumidity and ROE1 in a UInt8MultiArray carrier on the three existing isolated images. Two outstanding replay admissions per round, one per publisher. Keep RNX1 and RNX2 separate.

Never pair a standard callback to an envelope. Bare standard message fields alone cannot select either replay publisher. The result is unknown even after another callback resolves. No use of callback order, graph identity, transport metadata or Header.seq. The envelope carries a declared source, recording and replay identity inside one message. It is trusted lab metadata only. No identity guarantee across untrusted senders.

Cancel A's second humidity admission while unresolved, reconnect only A for the subsequent rows, reject late old-generation evidence and duplicate admissions without retransmission. Keep raw archive bytes and local outcomes unchanged. Compare received message counts, serialization bytes and temporary length-prefixed storage plus original files. Do not infer network bytes, timing superiority or real-time availability. No new SDK, device, command interface or prediction.

## ROE1 fixed record / 固定格式

[Implementation](../tools/room_envelope.py) · big-endian, 106 bytes. Fixed simulated nanoseconds. Only pinned RN1 room history, never an instruction, prediction or live measurement. The owner supplies the expected recording and fresh replay IDs before accepting any packet.

| Byte range (inclusive) | Field |
|---|---|
| 0–3 | ASCII ROE1, reject other versions |
| 4–19, 20–35 | 16-byte recording session, distinct 16-byte replay scope |
| 36–67 | SHA-256 of the fixed 389-byte RN1 file |
| 68, 69–72, 73 | Publisher 1 or 2, nonzero uint32 generation, kind 1 temperature or 2 humidity |
| 74–81, 82–89, 90–97 | uint64 original per-kind sequence, capture and source visibility |
| 98–101 | int32 mC or m%RH |
| 102–105 | CRC32 of preceding bytes, accidental damage detection only |

The receiver verifies the complete archive and the row tuple. One owner opens one two-slot window for each successive archived row. Pending can become history_match, cancelled_unknown or unresolved_unknown. A second acceptance never advances state. Reconnection changes one generation after closing the previous window. A new owner needs a fresh replay scope. No durable duplicate filter across process restarts. A source label describes the replay publisher, not an independent sensor. This diagnostic has no independent authentication. A local counterexample changes the publisher byte and recomputes the checksum, producing exactly the other publisher's packet.

## Local baseline / 本地对照

[Windows and WSL experiment](../tests/room_packet.py) · two independently spawned publishers, one bounded queue, one receiver. Both systems recorded 18 RN1 body lines (616 bytes) and 18 ROE1 records (1908 bytes). Each temporary file adds 18 four-byte length prefixes. Measured storage 688 vs 1980 bytes, or 1077 vs 2369 including one common 389-byte archive. The archive is retained once, not copied per publisher. This compares logical application data without Python IPC framing or memory overhead. Both had 17 historical matches plus one cancelled unknown on the envelope path. The ordinary rows retain the lab source but no replay publisher label. No inference of individual ownership from order.

## Discovery boundary / 发现边界

[First run](https://github.com/Zeruik/rove-runtime/actions/runs/52455449818) at dc030ca failed on Humble before the first exchange. Its Subscription lacks get_publisher_count. Noetic and Jazzy completed. Both ROS 2 profiles now use Node.count_publishers on the fixed topic for graph counts. Publisher-side link checks and actual received records remain required. ROS 1 counts connections. Discovery alone never acknowledges a row.

## Shared topics / 三环境共享主题实测

[Run 52455881730](https://github.com/Zeruik/rove-runtime/actions/runs/52455881730/job/162272869674) · b05ac3c · [per-round observations](../evidence/room-shared.jsonl) · [test](../tests/room_shared.py). Existing isolated room workflow with shared=true. Noetic, Humble and Jazzy each received 18 standard messages and 18 carrier messages over nine rounds. The same two trusted processes each replay the same nine rows. Only one outstanding admission per publisher. Graph or connection counts on all three topics followed 2 → 1 → 2 → 0.

The standard path preserved the measurement fields. All 18 replay owners remain unknown **under the fields-only policy**. Noetic's first pair even shares seq 1. We did not evaluate transport-level identification. The custom ROE1 payload requires a decoder and cannot replace a standard sensor subscriber transparently. Its two publisher slots were checked in reverse callback order. Each environment had 17 historical matches. A's second humidity callback entered before cancellation, leaving its outcome unknown while B matched. A re-advertised in the same process with a new generation. Local duplicate and stale checks used retained bytes without resending. No processing acknowledgement or timeliness inferred. One original expired observation stayed expired.

| Profile | Serialized standard / carrier B | Temporary log standard / carrier B | Source plus one log B | Source plus both logs B |
|---|---:|---:|---:|---:|
| Noetic | 720 / 2124 | 792 / 2196 | 6767 / 8171 | 8963 |
| Humble | 792 / 2196 | 864 / 2268 | 6839 / 8243 | 9107 |
| Jazzy | 792 / 2196 | 864 / 2268 | 6839 / 8243 | 9107 |

Receiver-side reserialization and read-back length, four extra bytes per log entry. The eight unchanged input files totalled 5975 B in this run, including the 389 B RN1 archive. The first partial run had 5976 B with the same RN1 digest. Each alternative includes the source once. Both logs actually coexisted. The carrier adds 1404 B per 18 messages in each profile. No transport overhead, IPC coordination, filesystem allocation or durable storage guarantee measured.

两个可信合成发布进程共用温度、湿度和 ROE1 三个主题。三套环境都收到两路各 18 条。只看标准测量字段时不猜回放来源。ROE1 可追溯 17 条历史，另 1 条在回调中撤销，结果未知。原记录的过期标记保持不变。每个发布者仅允许一条在途，重连仅验证原进程重新发布。来源标签无法认证发布者。这里没有实测实时交付、网络节省或任意 ROS 节点兼容性。
