# C++ SDK v0 · 开发指南

[Install, subscribe, record and diagnose / 安装、订阅、录制、回放与诊断](LESSON.md)

The SDK is header-only. Include `<rove/runtime.hpp>` for the local graph and `<rove/wire.hpp>` for frame handling. No daemon, database, ROS package or device. Build the [standalone example](../examples/room.cpp) from the project root. The helper already runs this example with --test.

```sh
g++ -std=c++17 -O2 -Iinclude examples/room.cpp -o room
./room
```

Use `.\room.exe` on Windows. The example publishes four samples before reading. Only sequences 3 and 4 remain at depth two. The final line is `dropped=2`.

## Minimal graph / 最小节点图

```cpp
#include <rove/runtime.hpp>
#include <iostream>

int main() {
    rove::Runtime lab;
    auto probe = lab.add_node("/lab/probe");
    auto sink = lab.add_node("/lab/monitor");
    auto topic = lab.advertise(probe, "/lab/temperature");
    auto reader = lab.subscribe(sink, "/lab/temperature", 2, rove::Overflow::latest);
    lab.transition(probe, rove::State::active);
    lab.transition(sink, rove::State::active);
    if (lab.publish(topic, {1, 100000000, 20.0, 0.04}) != rove::Result::accepted)
        return 1;
    if (auto sample = lab.take(reader))
        std::cout << sample->celsius << " C\n";
    return 0;
}
```

|API|Contract / 契约|
|---|---|
|add_node, discover|Absolute ASCII segments separated by slash. Start each with a letter or underscore. Maximum 96 bytes. Duplicate and unknown names fail|
|advertise, subscribe|One writer per named temperature topic. 64 nodes, 64 topics, 128 readers, depth 1..4096. No type negotiation|
|transition|configured → active ↔ paused. Any open state can close permanently. Paused readers retain pending items and skip new input. Closing drops their remaining queue|
|subscribe_display|Same arguments as subscribe. Opt in for disposable UI copies only. Keep archives and unacknowledged input on ordinary subscribe|
|discard_paused(reader)|Alpha.4. Drop pending items from one opt-in display subscription on a paused node and return their count. Updates dropped. Empty returns zero. Invalid reader throws out_of_range. Other states throw logic_error|
|publish|One immutable owned copy shared across active readers. Strictly increasing sequence and nondecreasing simulated time. Returns accepted, inactive, invalid, out_of_order, full or no_reader|
|take, next|take reads a specified subscription. next polls round-robin across eligible readers. Empty returns a null sample. No thread safety or background dispatch|
|Overflow::latest|Evict oldest at capacity. The reader's dropped counter rises|
|Overflow::reject|When any active rejecting reader is full, the complete fan-out fails before queue mutation. Retry the same sequence only after making space|
|health|Local read-only service with request ID, success and status. Unknown nodes return not_found. The worker's binary service has only a successful active response|
|period, SimClock|Validated 1..60000 ms tick period. Nonnegative simulation time capped at 2^63−1 ns. Never substitute it for monotonic transport timing|
|SamplingJob|Finite 1..100000 sample task with progress and terminal completed or cancelled state. Cancellation never changes a completed task|
|wire::Session|Full-frame synchronous transport boundary. The caller supplies bytes. No listener. See [protocol](PROTOCOL.md)|

请在单一所有者线程调用图接口。名称与路由索引在当前图内有效，不能混用不同图的句柄。关闭后节点不再复用。发布时为所有读端共享一份只读消息，不能据此宣称端到端零拷贝。队列满时可丢弃最旧样本或整体拒绝写入，失败原因与计数需分别观察。

## Resuming a slow display / 恢复慢订阅

By default a full rejecting inbox still blocks fan-out on resume. To retain history, drain it and retry the same sequence. If only a fresh display matters, explicitly abandon its pending samples while paused. The display should have its own node because pausing affects every subscription on that node. Other nodes can continue consuming. A paused node skips new input. Skips are separate from drops.

```cpp
// Alpha.4. New display node, separate from the existing ordinary reader.
auto screen = lab.add_node("/room/display");
auto display = lab.subscribe_display(screen, "/lab/temperature", 2, rove::Overflow::reject);
lab.transition(screen, rove::State::active);
if (lab.publish(topic, {2, 200000000, 21.0, 0.04}) != rove::Result::accepted)
    return 2;
lab.transition(screen, rove::State::paused);
const auto abandoned = lab.discard_paused(display);
std::cout << "discarded=" << abandoned << '\n';
lab.transition(screen, rove::State::active);
if (!lab.take(reader)) return 3;
```

仅传入 subscribe_display 返回的显示副本编号。普通订阅会抛出 logic_error。归档与待确认观测必须留在普通订阅，禁止将显示队列作为唯一来源。此 API 不读写磁盘记录或传输确认。暂停整个节点仍会跳过新输入，关闭仍会清理该节点。节点编号与订阅编号可能同值，SDK 无法识别误传。默认保留积压，需要无损时先恢复并取完积压，再重试被拒绝的同一条消息。明确选择清空后无法撤销。队列清空最多访问已配置深度的所有槽，不释放容量，也不修改其他订阅或外部持有的快照。仅在单一所有者线程调用。未知溢出策略在注册前抛出 invalid_argument。注册分配失败时异常继续上抛，可在恢复资源后重试。详见[对照实验](RESUME.md)。

## Terminal / 终端

- `demo` defaults to 12 simulated room samples at 100 ms. `--scene greenhouse` uses a fixed one-second model tick and 180 samples by default. Its deterministic heating, shade, loss and bounded synthetic sensor variation are for teaching only. It is not a calibrated physical model.
- `graph` uses the same data path, with live state, depth, delivery, loss and most recent delivery delay in nanoseconds. A value of −1 means no sample has arrived. Wall-clock pacing includes terminal and queue time. Use `--pace-ms 0` to remove deliberate waiting.
- `--every N` reads one sample per N published attempts. Normal completion drains the queue. `--cancel-at N` ends after N inputs, discards pending samples and suppresses recording. Use a value below the total count.
- `--record name.rvr` captures source inputs before queue pressure. The bounded recording is committed to a new file at completion. A process crash before completion loses the buffered input. A disk error may leave an invalid partial file. It is not a durable event log.
- `replay --input name.rvr` prevalidates the entire file before queueing. The CLI preserves sample timestamps without waiting between them unless --pace-ms is set. The viewer is for visual inspection, not timing measurement.
- `worker` uses binary stdin/stdout. Prefer [the supervisor](../tools/link.py) with a trusted local executable. A matching ACK is required before advancement. Never connect a worker to an untrusted pipe.
- Exit codes are 0 on normal completion, 2 on rejected arguments or validation/runtime errors and 130 on cancellation. `--json` emits sample, graph and summary events as appropriate. Benchmark output is JSON. Protocol errors stop the current worker.

`demo` 模拟房间或温室，`graph` 显示实时节点图，`replay` 全量校验后重新投递每个输入。图中 −1 代表尚无可报告的投递延迟。模拟时钟与真实节奏分开。正常完成会排空队列，取消则清除待处理样本且不写新记录。录制在完成时落盘，断电或进程崩溃前的内存数据不能保证恢复。

## Independent consumers / 独立消费者

The recording contract is the compatibility boundary. Future readers should depend only on documented, versioned events. No shared repository, hidden local path, account, device or callback is needed. The [roadmap](MASTER-PLAN.md) separates proposed formats from verified ones.

## Typed queues and advisory displays / 消息与预测

The original Runtime still shares const Temperature samples. TypedRuntime accepts one payload type and validated traits per graph. InlineRuntime copies small value snapshots into individual reader slots. Use next_batch with a fixed array of deliveries, inspect only the returned prefix and release older objects when no longer needed. This is a bounded loop over the round-robin scheduler. [Measured tradeoffs](QUEUES.md) include cases where batching is slower.

Use the [separate preview program](../src/preview.cpp) for the [controlled study](PREVIEW.md). The [timeline](../include/rove/visibility.hpp) takes actual delivery events in monotonic receiver order. Only issue an estimate from data already received. Rendering requires explicit opt-in and never replaces the latest observation. See [the visibility example](../tests/visibility.cpp). No preview-specific wire, file or ROS conversion is registered.

[Offline Python reader / Python 离线读取器](HANDOFF.md) · C++ RVR1 + optional RDN1 and RVF1 copies.

[C++ producer and Python pull reader / 本地逐帧交接](RFC-006.md) · trusted finite replay, explicit confirmation and reconnection.

[RCP1 durable local progress / 本地消费进度](RFC-007.md) · explicit retries and crash boundaries.

[Local SDK candidate](LOCAL-SDK.md) · [H4 independent integration results / 整合验收](H4-ACCEPTANCE.md).
