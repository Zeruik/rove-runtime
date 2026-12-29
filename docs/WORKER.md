# D2 · Bounded cross-thread delivery

Freeze before timing. Use D1's 60 scheduled 20 ms ticks, synthetic temperature
each tick and humidity every third tick, silence 28–30, excursions 12 and 39.
Fast 18 ms, slow 45 ms inclusive, skip slow polls 9–19, 27–29, 35–42.
Per OS run ordinary, 0, 50, 100 then reverse. Ordinary uses owner-thread latest.
Other modes keep the fast reader and archive on the ordinary bus and offload
only the slow display to a separate thread. No waiting for its work.
All samples count even when deadlines fail. Require exact full archive,
fast 76/76 including all four excursion values, account for every slow loss,
never count historical arrivals as timely. Report any failure without reruns.

Attempt history on 0%, every second (starting with the first), or all slow
sequence gaps across both topics in poll order. Oldest first per gap.
Capacity eight per topic, four queries per successful offer including misses.
Log each requested sequence, refusal or success, and capture-to-receipt age
on success. Refusals retain only the latest valid display or clear it.
Measure all archive, handoff, live, request, status and history payloads
using D1 field sizes plus four bytes for each offer result. Include failed
attempts. No external fallback traffic. Report p95/p99, CPU and peak memory.
Compare only within these local workloads. Do not infer an N7 break-even.

## Use / 快速使用

Source-only C++17 candidate after alpha.5. Use the [D1 build steps](DELIVERY.md)
then run from the repository root. On Windows add .exe to executable names.

```sh
build/lab/bin/rove-worker ordinary
build/lab/bin/rove-worker 0
build/lab/bin/rove-worker 50
build/lab/bin/rove-worker 100
g++ -std=c++17 -pthread -Ibuild/lab/include build/lab/share/rove-runtime/examples/worker_sdk.cpp -o build/worker-reader
build/worker-reader
python -I -B tests/worker_ledger.py
```

Use `<rove/worker.hpp>` and `rove::delivery::v1::WorkerInbox<T,Depth,Requests>`.
See [independent example](../examples/worker_sdk.cpp). One owner issues a fixed
v1 grant for one worker, one topic and one local steady-clock epoch. Stamp with
`now()` or supply the same origin at construction. Lease end is exclusive.
Only plain, self-contained values up to 256 B with bounded non-reentrant traits.
Hints are refused. The existing ordinary bus, D1 Channel and ROS bridges remain
single-owner where applicable. Never pass their mutable state to the worker.

* Record first. Offer a copy without waiting for the inbox mutex. Busy (including
  possible spurious try-lock failure), invalid and closed are explicit non-delivery.
  Track source sequence gaps separately from skipped accepted inbox samples.
  No automatic retries. Rejected offers do not replenish history.
* A successful offer replaces the unread snapshot and resets the shared request
  quota, without carrying over unused credits. Reads and explicit historical
  queries serialize per inbox. Each authorized lookup consumes one credit even
  for repeats, missing or evicted samples. Limited returns no data before a ring
  search. This bounds lookups between offers, not call frequency or CPU time.
* Revalidate freshness before painting, including on silence. Never substitute
  recovered history. Cancel serializes with readers. Once it returns, no new
  value can be acquired. Earlier copies cannot be recalled. A racing operation
  may already have completed under the mutex. Join users before destruction.
  Never wait for cancellation or a consumer callback on the ordinary fast path.

每主题、每慢端各用独立收件箱，先归档再尝试交接。忙时立即拒绝，保留普通观测。
每次成功交接重置查询额度。重复查询和缓存窗口外的查询也消耗额度。
撤销与读取串行化，已经交付的副本无法收回。渲染前重检 fresh，失效清屏。
预测关闭。示例只使用合成温湿度，未增加 ROS 消息类型或使用实机。

## Evidence / 原始结果

Plan through “N7 break-even” frozen as Git blob 8728fa38fc1078d118847fa1a10344da0a58248a.
[Windows](../evidence/worker-windows.jsonl) and [WSL Linux](../evidence/worker-linux.jsonl)
each ran two opposite orders. Every row retained 76 samples and all four fast
excursion observations. Slow 50/76 live, 24 gaps, two stale, zero live spikes.
Every mode failed the all-reader timely goal. Slow gap requests use one shared
ordinal across topics. The example polls the atomic tick with a 1 ms local wait,
so OS scheduling can coalesce ticks. Counts below describe these runs only.

| Mode | All B | History B | Requested | Returned | Outside | Limited | Kept current after refusal |
|---|---:|---:|---:|---:|---:|---:|---:|
| ordinary | 6112 | 0 | 0 | 0 | 0 | 0 | 0 |
| 0% | 9680 | 0 | 0 | 0 | 0 | 0 | 0 |
| 50% | 10224 | 544 | 12 | 7 | 3 | 2 | 5 |
| 100% | 10568 | 888 | 24 | 8 | 5 | 11 | 16 |

Each worker run counts archive 2280 B, fast 2280 B, offers and outcomes 2584 B,
slow receipts 2536 B, plus requests and replies. Ordinary slow 1552 B.
Logical fields at application boundaries, excluding polling, synchronization,
grant setup, JSON logging and transport. Requests cost 8 B plus 20 B response
metadata and 32/24 B if successful. This differs from the N7 frame pair.
Request tuples are [sequence, result, scheduled capture ns, receipt ns,
kept current after refusal]. Actual successful historical ages were 40.12–162.69 ms
at half uptake and 80.28–222.04 ms at full uptake. No history received live credit.
The simulation recorder is memory-only and serves as a test oracle.

Fast temperature p95/p99 ranges in ms across the two ordinary or six worker runs:

| Platform | Ordinary p95 / p99 | Worker p95 / p99 |
|---|---|---|
| Windows | 1.53–1.74 / 2.23–3.35 | 1.08–4.80 / 1.94–6.26 |
| WSL | 0.287–0.291 / 0.300–0.369 | 0.194–0.272 / 0.266–0.528 |

WSL process CPU rose from 1.99–2.35 ms to 14.61–22.46 ms. Windows CPU
0–31.25 ms was coarsely quantized. Peak process memory 4.39–4.42 MB Windows,
3.94–4.14 MB WSL. Two inboxes total 1088 B Windows and 1152 B WSL, excluding
thread stacks. No busy offers occurred naturally. Separate fault injection held
a competing validation to force busy. Other checks cover racing cancellation,
four queries sharing two credits, invalid samples and grant isolation.

两平台各跑两轮正反顺序。快端全部及时，慢端仍只有 50/76。全请求比半请求只多恢复
一条，所有拒绝均保留有效当前值。普通路径成本最低，Windows 快端尾延迟出现增加，
WSL 轮询增加 CPU 开销。不能声称性能无回退、节省流量或硬实时。下一步验证事件唤醒和
按价值排序的有界历史查询，保留当前最旧优先的失败记录。
