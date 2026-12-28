# Slow subscriber recovery / 慢订阅恢复

The [source SDK](SDK.md) adds explicit discard_paused. Default retention, topic ordering and atomic rejection remain unchanged. No data format or ROS change. The published alpha.3 package does not contain this extension.

## Reproduction

[Observed console results](../evidence/resume.jsonl) from Windows and Linux under WSL, x86-64 GCC. Each run hash-checked the frozen alpha.3 archive, installed it into a temporary root, verified it and ran its version command. Compiled the same two probes against installed headers and current source separately. Reverified and uninstalled the old package. WSL ran unprivileged with networking disabled. No new installer was built.

[Registration fault](../tests/subscribe_fault.cpp) replaces allocation only in a standalone test executable. In this GCC configuration the second allocation of a first subscription grows the topic reader list after inbox construction. An injected bad_alloc used to leave one unreachable inbox and consume a reader slot. An unknown overflow value of 2 then registered as a reader and evicted the oldest value on the second write. In both old installations the probe returned 1 with one orphan, one unintended drop and retry ID 2. Both fixed builds returned 0 with zero orphans, an explicit invalid_argument, no unintended drops and retry ID 0. This is controlled injection, not an OS memory exhaustion test. The injection index depends on standard library allocation behavior.

A subsequent Windows probe also failed the first map allocation during node and topic registration. Before rollback the output was orphan_nodes=1 orphan_topics=1 (exit 4). The additional source fix restores both counts to zero on Windows and WSL and preserves ID zero for retry. This extra probe ran separately after the archived comparison. It uses short names and reserved vectors. The baseline flag omits it to reproduce the original subscription probe.

[End-to-end simulation](../tests/resume.cpp) runs 4,096 cycles per graph. Each cycle publishes eight readings to fill a rejecting display queue, pauses its node for eleven more, then resumes for the twentieth reading. A separate depth-one rejecting archive subscriber takes each sample immediately and checks every field in memory. Each simulated step spans 100 ms. No real-time waiting or disk recording. Both shared and inline storage produced the following counts on each system.

|SDK / policy|archive deliveries|display deliveries|explicit drops|paused skips|full retries|
|---|---:|---:|---:|---:|---:|
|alpha.3 retain|81920|36864|0|45056|4096|
|source retain|81920|36864|0|45056|4096|
|source discard|81920|4096|32768|45056|0|

保留模式在恢复后第一次写入遇到满队列。程序确认归档端没有部分写入，再按序读完积压，原序号重试一次。显式清空模式每轮主动丢弃八条积压，恢复后首次写入成功。两种方式都检查归档序列完整、显示端恢复后的新样本和队列高水位。清空的代价是显示历史丢失，不能用于需要保留所有样本的订阅。此处基于合成温度数据，不代表网络链路或持续运行时长。

Run from the checkout with a build directory. For the old comparison use the installed include directory in place of include and add -DROVE_BASELINE to both compilations. The old fault probe is expected to exit 1. Add .exe on Windows.

```sh
g++ -std=c++17 -Iinclude -O0 tests/subscribe_fault.cpp -o build/fault
./build/fault
g++ -std=c++17 -Iinclude -O2 tests/resume.cpp -o build/resume
./build/resume
```

## Alpha.4 boundary

The earlier source-only comparison predates the permission check. Since alpha.4 only subscribe_display creates a discardable queue. A paused ordinary subscription throws logic_error and retains its backlog. Registration failures roll back. Keep the archive on a separate active node when pausing a display. See [SDK](SDK.md).
