# N7 · Request a missed change / 按需补读突变证据

[Plan at 824f3bf](DEMAND-PLAN.md) · [Windows](../evidence/n7-win.jsonl) · [Ubuntu under WSL](../evidence/n7-wsl.jsonl) · [C++ mailbox](../include/rove/recovery.hpp) · [N6 comparison](RECOVERY.md)

**Both policies recovered history in 6/6 trials each. Neither achieved live service for both readers.** Every normal reader scored 19/19. Every paused reader scored 13/19. #7–10 had no callbacks, #11 was late, and #16 was unavailable after the previous measurement expired. #17 restored current data on time. The two original frames for #7 and #8 explain a 20.875°C to 23°C jump. The retained history lacks #9–10. The independent recorder retained all 20 observations. No prediction or archive lookup was used.

慢端恢复时先读第 11 条当前值。按需策略只在订阅契约明确允许、且通知同时报告遗漏与突变时索取历史。正常端不请求，慢端每轮一次。两种策略每轮都错过第 8 条实时期限。历史证据只用于解释，不能作为当前值或执行指令。

## Local cost / 本地计费口径

| Bytes per trial | C eager | D requested |
|---|---:|---:|
| RVR1 archive | 976 | 976 |
| Fast + slow RVF1 ingress | 1536 | 1536 |
| 11 local receipts × 104 | 1144 | 1144 |
| Request + status | 0 | 32 + 8 |
| Historical RVF1 copies | 192 | 96 |
| **Total** | **3848** | **3792** |

D avoided one 96 B pair at a cost of 40 B. Denials cost 40 B and return no frames. No timed request was refused. A separate check exercises each refusal. Memory stayed bounded at one current observation and two retained historical frames per reader. Both mailbox objects measured 384 B on Windows and 456 B under WSL. Counts exclude scheduling, test JSON and instrumentation. These are local typed records. There is no measured network benefit or savings claim for equal successful real-time service.

## Time / 时间

Three trials per policy and platform. Live return p50 / p95 / p99 in ms from scheduled capture, nearest rank over 57 normal or 45 stalled callbacks. The 12 missing callbacks per stalled group remain failures. Wake columns are medians of three in µs after the deliberate sleep ends.

| Host | Policy | Normal ms | Stalled ms | Wake to current µs | Wake to proof µs |
|---|---|---|---|---:|---:|
| Windows | C | 8.449 / 9.356 / 9.959 | 8.451 / 73.663 / 75.702 | 2.600 | 2.600 |
| Windows | D | 8.574 / 12.978 / 16.689 | 8.616 / 64.139 / 69.957 | 2.000 | 2.400 |
| WSL | C | 8.224 / 8.459 / 8.538 | 8.234 / 60.163 / 60.193 | 3.574 | 3.574 |
| WSL | D | 8.244 / 8.408 / 8.508 | 8.257 / 60.158 / 60.362 | 2.501 | 2.824 |

D request call durations were 200/200/200 ns on Windows and 128/418/135 ns under WSL. Actual #8 capture to D evidence return was 364.139–369.957 ms and 360.159–360.363 ms respectively. Small samples and timer quantization limit comparisons. Windows normal p95 increased in this run. No speed ranking or hard deadline guarantee.

## Contract and verification / 契约与复核

Policy::demand requires an explicit history grant. The owner issues one immutable session, reader and generation per local mailbox. A changed receipt permits a synchronous request using that route and the **receipt tick**. A matching request can return the last retained pair once before the next pulse or grant expiry. A later change before receipt can displace the earlier pair and is reported as overflow. Revocation and clock regression retire the route. These are trusted local identifiers, not authentication. The caller must recheck expiry before presentation. There is no remote protocol or persistent queue.

新增 fetches 字段每行依次为通知序号、请求开始和结束时间、状态及成功时的两份原帧。状态 0 成功、1 拒绝、2 不可用、3 已失效。当前读数与历史响应分开。撤销后不得重取。最晚到下一次派发就失去本次补读机会。每次失败清空输出。保留 [RFC 005](RFC-005.md) 的协议边界。

```sh
python -I -B tests/demand.py evidence/n7-win.jsonl
python -I -B tests/demand.py evidence/n7-wsl.jsonl
python -I -B tests/demand_review.py
```

For an independent new run follow the [N6 build instructions](RECOVERY.md), also compile tests/demand_edges.cpp with the same flags, run its executable and use an unused output path with `python -I -B tests/demand.py build/trial.jsonl --exe build/recovery`. [Edge tests](../tests/demand_edges.cpp) cover scope, no request, replay, loss and expiry. [Offline checks](../tests/demand_review.py) independently count bytes and reject missing, duplicate, early, substituted and unsolicited exchanges. No production release or ROS change.
