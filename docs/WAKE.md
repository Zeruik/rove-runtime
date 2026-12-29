# D3 · Event-driven worker batches

Freeze before timing. Keep the D2 executable, 60 scheduled ticks, 57 temperature
and 19 humidity observations, 18/45 ms ages, excursions, pauses and outage.
Fix 50% oldest-first alternating requests, the same two eight-slot inboxes,
four credits per accepted offer, identical recorder and full D2 byte ledger.
Per OS run poll/event/event/poll. No selection or repetition of timed runs.
Measure a separate 2 s idle wait in each process, then active CPU, peak memory,
per-tick scheduled-to-batch-ready, ready-to-consumer-wake, wake-to-done and
scheduled-to-done p95/p99, fast and slow delivery, quota and expiry failures.
Batch once per simulation tick including display expiry checks during silence.
A merged tick must be reported. A historical receipt never earns live credit.
Expect fast 76/76, slow 50/76 (still fails full coverage), four fast excursions,
24 slow gaps, two stale refusals, seven historical returns and five denials.
Report deviations. No byte benefit claimed. A CPU win requires lower idle and
active process CPU in both orderings at equal outcomes. Do not infer precision
from Windows zero deltas. Test early and concurrent wake, cancellation, failure,
deadline, grant revocation and join independently of timing.

## Run / 使用

Source candidate after alpha.5. Build and install as in [D1](DELIVERY.md).
Use .exe on Windows. No extra service, network, system timer change or GPU.

```sh
build/lab/bin/rove-worker 50 --event
build/lab/bin/rove-worker 50 --poll --profile
build/lab/bin/rove-worker 50 --event --profile
g++ -std=c++17 -pthread -Ibuild/lab/include build/lab/share/rove-runtime/examples/wake_sdk.cpp -o build/wake-reader
build/wake-reader
python -I -B tests/wake_ledger.py
```

The last command checks frozen source evidence. The original ordinary and
0/50/100 CLI forms still work. Polling remains the default. Exit status zero
means the run completed. Check both readers' live counts for missed deadlines.

Use [WorkerSignal](../include/rove/wake.hpp) with [WorkerInbox](WORKER.md).
The [example](../examples/wake_sdk.cpp) demonstrates one batch. In a loop:

1. Use one signal per independent waiting worker. Keep the ordinary recorder
   and fast reader first. Offer copies and account for every busy refusal.
   Call pulse once after updating the group. No waiting for the consumer.
2. Pass the last processed generation (initially zero) and a finite steady-clock
   deadline to wait_until. On ready update that cursor and inspect all inboxes.
   Generation counts batches, not deliveries. A jump coalesces work. An unread
   snapshot may already have been superseded. Recheck freshness before painting.
   Use the earlier of display expiry and shutdown deadline. On timeout check
   freshness even without input. A ready result never extends authorization.
3. Revoke inboxes before cancel or fail. A wake grants no access. Stop on either
   terminal result. They take precedence over pending ready on the next check.
   Join all users before destruction. Earlier delivered copies cannot be recalled.
   Failed OS signaling can require waiting until the next finite deadline.

The generation and terminal flags share one atomic word. The 62-bit generation
fails closed at exhaustion. Windows uses a private auto-reset event. Linux uses
nonblocking eventfd with poll. A portable pipe fallback outside these targets
is unverified. Timed OS waits round up to milliseconds. No hard deadline guarantee.

普通订阅与归档保持原路径，慢端在各主题交接后共用一次唤醒。信号只提示检查，
不代表交付、权限或实测。每个等待者单独使用一个信号，先撤销收件箱再取消唤醒，
异常时调用 fail。退出前等待线程结束。显示期限到达时必须复核并清屏。
默认轮询，显式 --event 开启事件模式。--profile 增加两秒空闲段和原始时间戳。
仅合成民用室内环境，预测关闭，没有 ROS 消息或控制接口变更。

## Measured results / 实测

Plan through “independently of timing” frozen as Git blob
88dec76cb058939fe7686dbaf39a140ee2be31e6. [Windows](../evidence/wake-windows.jsonl)
and [WSL Linux](../evidence/wake-linux.jsonl) each ran P/E/E/P in order.
Raw ticks are [scheduled, batch ready just before signaling, worker observed,
worker finished] in nanoseconds from the active epoch. Zero wake means merged.
All 480 ticks were observed. Tails include paused ticks where only the pause
decision runs. Processing includes history work when requested. Wake includes
signal submission, OS scheduling and worker dispatch. These measurements do
not isolate kernel latency. Idle counts are application wait attempts.

Nearest-rank p95/p99 milliseconds per run. CPU is process time in milliseconds.

| Host / mode | Arrival | Wake | Processing | Total | Idle checks | Idle CPU | Active CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Win P | 4.947/6.783 | 4.572/6.251 | .014/.073 | 9.035/11.355 | 1062 | 15.625 | 0 |
| Win E | 2.806/14.863 | .038/.298 | .007/.010 | 2.817/14.872 | 1 | 0 | 0 |
| Win E | 4.665/8.672 | .050/.946 | .008/.030 | 4.677/8.686 | 1 | 0 | 0 |
| Win P | 3.135/6.583 | 2.275/3.966 | .006/.020 | 4.976/6.859 | 1160 | 0 | 0 |
| WSL P | .143/.165 | 1.008/1.090 | .005/.033 | 1.137/1.213 | 1809 | 16.082 | 10.349 |
| WSL E | .281/.299 | .094/.117 | .005/.035 | .359/.399 | 1 | .114 | 4.686 |
| WSL E | .287/.366 | .147/.217 | .005/.035 | .414/.511 | 1 | .059 | 5.835 |
| WSL P | .190/.260 | .973/1.083 | .008/.049 | 1.074/1.185 | 1798 | 16.571 | 11.805 |

Both WSL pairs satisfy the predeclared CPU criterion. Windows CPU is too
coarsely quantized and the slow reader missed one additional deadline. Peak
process memory 4.39–4.40 MB Windows, 4.13–4.15 MB WSL. There were no natural
busy refusals. Independent tests cover burst merging, stale signals, timeout,
32 handoffs, competing shutdown, cancellation and failure after revocation.

Every run archived 76/76 and delivered 76/76 fast with all four excursions.
Slow gaps 24, historical successes 7 of 12, three evictions and two quota
refusals. No slow excursion arrived live. History ages 40.24–168.64 ms.
Seven runs yielded 50/76 live and 10224 B under the full D2 ledger.
Windows E2 yielded 49/76 and 10200 B. At tick 20 the last humidity capture
was at 400 ms. Batch ready was 448.6184 ms, already beyond the 45 ms age
limit. The worker woke at 448.627 ms. Rejecting the extra stale humidity
omitted 24 B. This is a service failure, never a saving. Windows E1 tick 50
already had 14.863 ms of upstream delay. Cause unknown. Both Windows event
runs had worse total p99 than polling despite shorter wake tails.

WSL 两组事件等待均降低空闲和运行 CPU。Windows 的唤醒阶段缩短，但总时延
p99 两轮均升高，CPU 粒度不足。第二轮事件模式在唤醒前湿度已超期，慢端仅
49/76。少传 24 B 属于拒绝损失。所有慢端均未达到全量及时目标。后续应将
显示到期检查和生产者批次解耦，验证上游延迟时能否独立清屏。
