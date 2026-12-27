# RVF 1.0 · RVR1 · API v0

This is the initial frozen test contract. 当前测试契约限定为一个温度流，进程之间只用继承的匿名管道。No ROS wire support. Integer fields and IEEE 754 binary64 values are little-endian. Total frame size is always 48 bytes. No native struct layout is exposed.

|Offset|Width|Value / 含义|
|---:|---:|---|
|0|4|ASCII ROVE|
|4|1|major = 1|
|5|1|minor = 0|
|6|1|1 Temperature, 2 Temperature ACK, 3 Health request, 4 Health OK|
|7|1|reserved, must be zero|
|8|4|48, including header and checksum|
|12|8|uint64 sequence or request ID, 1 through 2^64−2|
|20|8|uint64 simulation nanoseconds ≤ 2^63−1|
|28|8|finite Celsius temperature in [−273.15, 10000]|
|36|8|finite variance in [0, 10^12] °C², zero denotes unknown|
|44|4|CRC-32/ISO-HDLC over the preceding 44 bytes|

CRC check value for ASCII 123456789 is 0xcbf43926. CRC bytes are little-endian. A session starts at sequence 1, time origin zero, or resumes with --resume and --stamp from a confirmed checkpoint. No sequence wrap. A new stream is required after 2^64−2. A session carries one ordered stream at /lab/temperature with frame_id lab_probe. Health requests use a separate correlation ID and all-zero time and value fields. Both binary64 values must be positive zero in health messages. Health checks do not consume data sequence numbers or evict the retry cache. Success echoes the ID. A worker accepts one outstanding frame at a time. After delivery, it returns kind 2 with identical sample fields. The last byte-identical retry within a live session is acknowledged without redelivery. Other duplicates, gaps, backwards time, unknown flags, unknown versions and short frames fail closed. An invalid frame closes the CLI worker with status 2 and no ACK for the failed frame. EOF between frames is clean. The Python supervisor permits two retries only on transport failure and enforces a five-second watchdog for its own child. An invalid ACK is a terminal error. Restart from the last confirmed sequence and time. The unconfirmed frame may be delivered twice across a process crash. Never infer persistent exactly-once delivery.

RVR1 recordings begin with 16 bytes. ASCII RVR1, uint32 frame width 48, uint32 count 1..100000, then uint32 CRC-32 over the first 12 bytes. Follow with exactly count kind-1 frames starting at sequence 1 and using nondecreasing time. No trailing bytes. Validate completely before exposing a sample. Existing files are never replaced. The CRC detects accidental errors and provides no authentication.

## Versions / 演进

- Independent identifiers for SDK API v0, wire 1.0, recording RVR1 and planned plugin protocol. Freeze accepted vectors under tests. Reject unknown versions even if structurally plausible. Never guess a downgrade or silently skip a field.
- A compatible patch must preserve the SDK example, prior version vectors, error behavior, queue semantics and both readers. Add a reader before a writer for new versions. Use explicit conversion into a new file, compare normalized counts and fields, and preserve the original for rollback. No implicit migration.
- Alpha source API may change with release notes. No C++ ABI guarantee. Keep main as the integration branch. Create stable/1.x only after 1.0 criteria are met. Backport critical fixes there with regression tests. Breaking wire changes require parallel readers and a new major. Roll back the executable and matching reader together.
- 发现不兼容先保存最小复现、系统和版本，拒绝含糊降级，保留原件，使用上一个已验证的读端重放。按发布版追踪错误率、兼容样本、恢复时间和性能变化。
