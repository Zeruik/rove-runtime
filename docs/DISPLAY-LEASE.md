# D4 · Independent software display expiry

Freeze before timing. Keep D3's scheduled room fixture, ages, enrollment and
slow pauses. Use ordinary, poll 50%, event 50% then reverse on each OS.
Two independent software displays consume slow live copies only. No prediction.
Each display must clear after 45 ms inclusive age even without producer traffic.
Block each renderer once for 85 ms after its first paint. The first valid
temperature can be superseded during that interval. Record skipped pictures.
Report all renderer failures, including every positive expiry overshoot, even
one nanosecond. No hard real-time or physical screen claim. All 76 live samples
per reader remain the goal. Preserve all failed runs and full D2 accounting.
Measure process CPU, memory, scheduled-to-batch-done p95/p99, accepted paint
ages, expiry receipt and clear completion separately. Charge the extra inbox
offer and result, nonempty receipt, payload, and local expiry receipt. Check
cancellation, silence, deadline, replay and clock rollback separately.

## Use / 使用

Unsigned alpha.6 development candidate. No release or hard timing guarantee.
From an extracted native candidate run (add .exe on Windows):

```sh
bin/rove-worker ordinary --screen
bin/rove-worker 50 --poll --screen
bin/rove-worker 50 --event --screen
g++ -std=c++17 -pthread -Iinclude examples/expiry_sdk.cpp -o expiry-reader
./expiry-reader
python -I -B tests/expiry_ledger.py
```

Compile in a scratch copy, keeping managed images unchanged. The SDK example
starts a synthetic observation, waits without another producer pulse, clears
on timeout and rejects history. The Python command audits frozen data only.
CLI success indicates completed execution. Inspect late clears and live counts
separately. The SDK and CLI describe an in-memory software display, with JSON
output after completion. No physical panel, desktop compositor or GUI timing.

引入 `<rove/display_lease.hpp>`。每个显示线程独占一个 DisplayLease。
统一使用同一单调时钟原点，只有授权的实时观测可以进入 present。每次绘制都要调用
current 复查。deadline 为零表示无当前值。否则等待通知和截止时间中较早的一项，
即使没有新消息也要调用 advance。时钟倒退或撤销后必须重新建立授权。
先撤销收件箱，再唤醒显示端清理并等待线程退出。不能追回已经复制出去的值。
普通订阅、历史查询、预测状态与实际显示互相独立。预测关闭，事件等待显式开启。

Use a single renderer and a common monotonic epoch. A live receipt must be
trusted and issued under a valid subscription. Receipt tags are not external
authentication. The first invalid nanosecond is the earlier of lease end or
capture + inclusive max age + 1. Check current immediately before use.
Advance on timeout before processing queued input. A stale receipt clears,
history cannot refresh the slot, clock rollback closes it. A thread that
cannot run cannot repaint. Expiry can be determined locally on resumption.
No guarantee is made about old copies or pixels during the stall.

## Evidence / 原始记录

Plan blob 33db6969e76cd5d03dc8014b599fc50a961d8c5a.
[Windows](../evidence/expiry-windows.jsonl) · [WSL Linux](../evidence/expiry-linux.jsonl).
Each system ran ordinary, polling, event, event, polling, ordinary. All modes
include the same independent display timers. Poll/event selects only the
upstream slow subscriber. Software panels each stall once after first paint.
The flush window is 90 ms. Every raw surface event is
[kind, sequence, capture, first invalid, observed, committed] in relative ns.
Unavailable has no payload. Revoked ends the renderer. Clear receipt is the
first observed expiry, followed by completion of the in-memory reset.
Any positive overshoot counts as a miss. Surface bytes charge T + 4 per offer,
20 per nonempty reply plus any payload, 24 per expiry (sequence, deadline,
acknowledgement). D2 counts all upstream archive, live and historical traffic.
OS signals, private state, fixture control and diagnostic JSON are excluded.

Per run nearest-rank tails in ms. Batch includes the scheduled wait through
consumer processing. Paint includes the separate handoff from original capture.
Clear p99 is lateness beyond expiry, including deliberate blockage.

| OS/mode | CPU ms | Batch p95/p99 | Paint p95/p99 | Clear p99 | Paints | All B |
|---|---:|---:|---:|---:|---:|---:|
| Win ordinary | 0 | .881/1.371 | 20.597/41.389 | 52.509 | 47 | 10580 |
| Win poll | 0 | 4.950/9.611 | 22.897/40.384 | 48.305 | 47 | 14692 |
| Win event | 0 | 1.556/3.352 | 5.514/41.320 | 60.513 | 45 | 14592 |
| Win event | 0 | 2.991/6.222 | 22.599/41.036 | 51.486 | 47 | 14692 |
| Win poll | 15.625 | 6.907/9.005 | 21.004/42.954 | 43.679 | 47 | 14692 |
| Win ordinary | 0 | 1.728/2.153 | 20.123/40.405 | 45.612 | 47 | 10580 |
| WSL ordinary | 6.012 | .292/.403 | 20.310/40.197 | 40.546 | 47 | 10580 |
| WSL poll | 13.383 | 1.184/1.204 | 20.355/41.248 | 41.436 | 47 | 14692 |
| WSL event | 8.016 | .355/.408 | 20.396/40.224 | 40.509 | 47 | 14692 |
| WSL event | 9.139 | .416/.466 | 20.376/40.189 | 40.852 | 47 | 14692 |
| WSL poll | 14.918 | 1.195/1.309 | 21.247/40.326 | 40.859 | 47 | 14692 |
| WSL ordinary | 5.986 | .296/.364 | 20.304/40.257 | 40.578 | 47 | 10580 |

Each run archived 76/76, fast 76/76 and slow 50/76 with 24 gaps and two
stale refusals. Poll and event recovered seven of twelve requests, historical
only. All 215 clears were acknowledged late and completed late. Every recorded
paint was valid at commitment. Windows event run one lost four temperature
snapshots and refused one stale humidity copy downstream. Other runs lost
three temperature snapshots. The lower byte count reflects missed pictures.
Windows CPU is coarsely quantized. Peak memory 4.43–4.47 MB Windows and
4.23–4.26 MB WSL. The strict delivery and clear gates failed on both systems.

全部 215 次到期回执及清空均迟到，严格验收失败。每轮 76 条都已归档，慢读者
及时交付 50 条，实际绘制 45 或 47 条。历史补读不计入实时。显示线程阻塞期间
旧画面可能滞留，恢复时先失效再接收新值。不得将少传的数据作为节省。
