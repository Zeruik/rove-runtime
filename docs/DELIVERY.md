# Delivery v1 · indoor lab acceptance

Source candidate after N7. Freeze before timing. Run one ordinary and one contract session per OS, then reverse the order. Same 60 scheduled ticks at 20 ms, capture stamped at scheduled time. Temperature every tick, humidity every third tick. No source at ticks 28–30. Independent fast and slow subscribers per stream, inclusive age budgets 18 and 45 ms. Slow polls suspended at 9–19, 27–29 and 35–42 inclusive. Two short temperature/humidity excursions at ticks 12 and 39. Forecast off.

Require exact independent archive and correct fast samples including both excursions. Report every deadline miss. Slow must report coverage against all emitted samples, explain overwrites separately from age refusal at tick 30 and never display a refused value. The unchanged all-live gate fails if any reader misses any sample. Pull every overwritten sequence once under a slow-only grant with an eight-value ring. Compare against ordinary latest-only with identical manual age filter, no recovery. No retroactive live credit. Repeat deterministic tests for lease, cancellation, denied access, correction and expiry. No network, no ROS in this scenario.

Count application payload at archive and reader boundaries, including explicit extension handoff, receipt metadata, requests, history and unsuccessful replies. Report native object sizes separately from logical bytes. Exclude polling, local ticket setup and transport framing. Report scheduled-to-read nearest-rank p95/p99 for timely live values, process CPU time, elapsed and peak resident memory per run. No speed inference from two short pairs.

## Run it / 本地运行

Source candidate only. The frozen alpha.5 packages do not include these files.
C++17, no middleware daemon or sensor. Use a fresh build folder.

```sh
cmake -S . -B build/delivery -DCMAKE_BUILD_TYPE=Release
cmake --build build/delivery --config Release --parallel 1
cmake --install build/delivery --config Release --prefix build/lab
build/lab/bin/rove-delivery --trace
build/lab/bin/rove-delivery --ordinary
g++ -std=c++17 -Ibuild/lab/include build/lab/share/rove-runtime/examples/delivery_sdk.cpp -o build/reader
build/reader
```

Windows PowerShell uses the same commands with .exe on the program names.
With GCC alone build the CLI from the repository root with
`g++ -std=c++17 -O2 -Iinclude examples/delivery.cpp -o rove-delivery`
(append `-lpsapi` for MinGW). Use `./rove-delivery --help`.

仅在源码候选中提供。运行上面的命令即可启动纯软件室温和相对湿度演示。
默认输出 JSON，增加 `--trace` 在标准错误流查看每次覆盖、过期及累计补读。
`--ordinary` 走原有发布订阅路径。独立示例展示读取、清屏、历史查询及撤销。
及时交付目标未达时程序仍正常输出统计，退出码 0 只代表运行完成。

## Contract / 交付契约

Include `<rove/delivery.hpp>`. Use `rove::delivery::v1::Channel<T,Readers,Depth>`
per topic, with small self-contained trivially copyable values and Rove MessageTraits.
One trusted serialized owner supplies monotonic nanoseconds to every method.
Clock regression rejects that operation. On a new clock epoch create a new channel
and discard old tickets. Tickets are local capabilities valid only during the
object lifetime. Do not share calls across threads or trust remote grant requests.
This is a versioned C++ source API. No stable binary layout or new RDN1 wire code.

* `subscribe({1,max_age_ns,lease_until,history,hints},now)` grants future samples only.
  Refuse unsupported versions, invalid budgets, expired grants and exhausted slots.
  A nonempty ticket denotes issuance. Check each result for later revocation or expiry.
  Cancel explicitly. The ordinary TypedRuntime remains independently usable.
* `publish` accepts ordered valid observations with nondecreasing capture times.
  `read` returns one latest unread value or a status. Skips count overwritten accepted
  samples, independent of source sequence gaps. The inclusive age limit applies
  on read. Recheck `fresh(ticket,seq,now)` before every repaint even with no traffic.
  Clear on false, including supersession, silence, rollback and exclusive lease end.
  There is no wakeup thread. The caller schedules repaint and invalidation checks.
* `recover` is an explicit repeatable query against the shared Depth ring.
  History never advances the live cursor. Evicted means outside the provable window,
  including possible sequence holes. Missing means absent within the window or ahead.
  Keep a separate archive. Limit request work per scheduler turn in real integrations.
* Hints default off. `suggest` accepts one pending scalar estimate per opted-in reader,
  in the topic's primary units, with source sequence, issue, target, exclusive expiry,
  model ID, center and nonnegative interval half-width. No calibrated confidence claim.
  Poll `notice` for the pending estimate or consume one terminal status. Only an exact
  next target stamp before expiry and with fresh source yields a correction reference.
  Otherwise invalidate. Cancellation and lease end deny access. Never use as observation,
  history, actuator command or authorization. Existing ROS bridges receive no extension.

每个主题单独授权。每名读者保留一个游标和一个可选提示槽，缓存由同主题共享。
只允许可信单线程调度。渲染前必须再次调用 fresh，断流也要定时检查并清屏。
历史查询可重复，不能给实时交付补分。evicted 表示无法再核实，不证明原先发布过。
提示默认关闭，校正只返回实测序号。旧 ROS 接口保持原有范围，未新增湿度桥接。

## Frozen results / 固定结果

Original plan through “two short pairs” has Git blob ffc8a2836cef6347270bef6b871c37ccd55dc9a4.
See [Windows](../evidence/delivery-windows.jsonl) and [Linux under WSL](../evidence/delivery-linux.jsonl).
Run `python -I -B tests/delivery_ledger.py` from source to reconcile all eight rows.

| Per run, both systems | Ordinary | Delivery v1 |
|---|---:|---:|
| Temperature fast / slow live | 57/57 · 37/57 | 57/57 · 37/57 |
| Humidity fast / slow live | 19/19 · 13/19 | 19/19 · 13/19 |
| Fast / slow live excursion observations | 4 / 0 | 4 / 0 |
| Slow overwritten / stale | 24 / 2 | 24 / 2 |
| History recovered / outside ring | no query | 19 / 5 |
| Archive + handoff + all reader bytes | 2280 + 0 + 3832 | 2280 + 2280 + 7576 |
| Total application bytes | 6112 | 12136 |

Native payloads 32/24 B. Each nonempty extension reply counts 20 B of logical
code, sequence and skip fields plus any payload. Each history request adds 8 B.
Channel sizes 632/568 B include slots and ring. The recorder is an in-memory
array. No serialized traffic, durability, concurrent worker or hard real-time claim.
Fast temperature p95/p99 ms in execution order (ordinary, v1, v1, ordinary)
were 9.06/15.01, 5.97/7.05, 4.09/9.38, 1.40/2.08 on Windows and
0.354/0.486, 0.247/0.268, 0.287/0.321, 0.284/0.317 on WSL.
Windows CPU deltas were below accounting resolution. Linux CPU 1.44–2.32 ms.
Peak process memory 4.37–4.45 MB Windows and 3.92–3.98 MB Linux.
The fast side retained all samples in this cooperative stall test. Both modes
failed all-live delivery. Extra diagnostics and history nearly doubled payload.
No evidence of bandwidth savings, speedup or benefit from prediction.

两平台每轮慢端均丢失两次突变的实时可见性。覆盖 24 条，另拒绝过期值 2 条。
扩展接口补读 19 条，5 条超出保留窗口。快端本次全收，不保证抢占式并发隔离。
应用字节接近翻倍，Windows CPU 时间粒度不足，不能据此宣称零成本。
