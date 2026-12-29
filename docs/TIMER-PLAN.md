# N5 · Producer wakeup A/B / 生产者等待对照预注册

Base 7d287ab. Fixed before N5 timing. [N4](CONTINUOUS.md) and its abort remain unchanged. N4 Windows ordinary 17/19 and WSL ordinary 19/19 are historical observations, excluded from this comparison.

## Hypothesis and contrast

A local one-shot wait may reduce upstream deadline misses on this Windows installation. Both arms use the same executable and C++ steady_clock timeline. Do not change the reference clock, timer resolution, priorities, affinity or power settings. No spinning or compensating by releasing early. Recheck the steady clock after each wait. No hard real-time claim.

- A uses the rechecked sleep_until loop. B changes only the producer wait. Windows uses an unnamed high-resolution waitable timer with relative delays rounded up to 100 ns. Linux uses clock_nanosleep with CLOCK_MONOTONIC relative to the remaining interval. Recompute from the original target each time. The Linux mechanism is a portability check, not the same Windows intervention. Slow reader sleeps use A in both arms.
- Log the actual backend and any fallback. A failed native wait degrades explicitly to A and disqualifies a native comparison. Test forced unavailability outside the timed sample. No adjustment to the system clock.
- One fresh process per arm. Twelve adjacent pairs per platform, alternating AB, BA six times on Windows and BA, AB six times under Ubuntu WSL. Serial, no warmup, no trimming. Retain every partial row, late sample and failed pair. Never repeat to improve numbers. Stop on infrastructure or integrity failure, record the failure and check existing outputs before resuming. Pair observations may share host conditions.

## Fixed workload and accounting

Use the [N4 schedule](CONTINUOUS-PLAN.md) in ordinary mode only. Same 20 generated temperatures, variance, archive hash, inline runtime, two single-slot readers, gap #5, loss #13–16 on the stressed reader, revoke at 1950 ms and verify empty at #20. Suspend the stressed reader after #6 until 1160 ms. If #6 was overwritten record a missed injection, not a successful recovery. Keep scheduled capture +8 ms earliest dispatch and +20 ms deadline. Each reader has 19 opportunities. Missing, late, stale (>350 ms), absent or >0.25°C error fails that opportunity. A ≥1°C jump requires that exact source by the deadline. Hints disabled. Full application bytes per trial are one 976 B recording, 18 and 14 × 48 B display sends including overwritten copies, zero RDN1, zero hints, zero fallback data. Same service and cost in A and B. No savings claim.

Use nanoseconds since the process trial origin. Record scheduled targets, generation and dispatch starts, consumer mailbox sample time and value, return from the locked read, actual slow wake, probes, close, CPU, peak memory and wall time. Keep the N4 eligibility decision at the locked sample time. Also report stricter return-time eligibility separately. Report median, p95 and p99 nearest rank for generation slip, dispatch slip relative to +8 ms, dispatch to sample and scheduled capture to sample and return. Quantiles include late and empty callbacks. Missing callbacks have no invented latency.

## Decisions

Primary endpoint per OS is the median paired B minus A difference in normal reader qualifying slots per 19. Report all 12 differences and the third through tenth ordered differences as a two-sided sign interval (96.14% coverage under independent continuous pairs sharing a median, conservative with ties, descriptive under host dependence). A directional improvement requires lower endpoint >0, no increase in total normal critical misses, no stale or incorrect exposure, no missing injection, no archive failure and no backend fallback. Report AB and BA separately. No pooling platforms or readers. The same interval on per-pair normal p95 latency differences is exploratory. Always show totals and complete 19/19 trials. Full service requires both readers 19/19.

For each stressed reader report #8 misses, lost callbacks, actual pause release vs 1160 ms, time to first fresh accurate measured return after release, first on-time correct return on a post-pause tick (#12 or later), #16 expiry, #17 on-time reconnect with source #17 and missing recoveries. Never credit a recovered value to an earlier missed slot. No physical rendering, IPC, ROS performance or production control inference.

固定时钟、轨迹、负荷与评分，只改变生产者等待方式。每个平台保留全部十二对原始记录和顺序效应。普通与慢订阅者分开报告。每次共 2512 字节。不得用恢复后的值补算突变，不宣称流量收益。仅限普通民用教学软件仿真。
