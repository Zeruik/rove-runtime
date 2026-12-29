# Local SDK acceptance / 本地回调隔离验收

[Source kit and API](RFC-010.md) · [Measured rows](../evidence/reader-isolation.jsonl)

One finite paused C++ synthetic trace per arm, played as a burst. Temperature
readers share the same topic. Slow depth 2, fast and humidity depth 1.
First slow callback sleeps 100 ms except in ordinary mode. Require the same
fast coverage as ordinary with no extra timeout. Every trial checks contiguous
sequence accounting including gaps and equality of all 96 archived rows.
Simulation age <8 ms at dequeue. Separately require <20 ms on the host from
queue offer to direct handoff or callback confirmation. This excludes
upstream stalls before offer. Humidity arrives after the first temperature,
so the shared loop stall before its offer is outside that latency measure.

|Mode|Fast Win /60|Fast WSL /60|Fast measured tail ms Win / WSL|Humidity Win / WSL of 30|
|---|---:|---:|---|---|
|Ordinary|58|58|0.140 / 0.229|28 / 28|
|Shared blocking|57|57|100.298 / 100.196|28 / 28|
|Only slow isolated|58|58|1.838 / 0.540|28 / 28|
|All callbacks threaded|5|2|4.936 / 12.118|3 / 1|

Nearest-rank p99 equals the maximum with at most 60 timed rows. Gaps have
no latency. All-threaded fast tails use only 7 and 4 timed events including
two invalidations each. The other 53 and 56 rows were gaps. **This arm
failed coverage.** Short synchronous reads remain the default. No timing
or delivery guarantee for arbitrary callbacks or CPU-heavy code.

Isolating the blocker restored fast coverage but increased fast tail over
ordinary. The slow worker had zero successes. Row 1 timed out, rows 2–60
were a gap (55 overflow, 2 paused, 2 closed). No late retry. Timeout was
observed at 22.557 / 21.155 ms, before actual worker exit. Elapsed from
grant scheduling through cleanup was 103.08 / 104.94 ms. WSL Python
process CPU increased from 6.07 to 10.95 ms over ordinary. Windows process
CPU was quantized to 15.625 ms for every final arm. Initial coarse Windows
clock probing also reported zero elapsed for short work. Final elapsed
measurements use perf_counter_ns. One sample per mode per platform,
no throughput inference. Each uses 3,908 pipe bytes and a 3,721-byte archive.
In-process objects and scheduler costs are not wire traffic.

Both fresh source trees compiled and ran the discovery example and the
documented application. The example received all 96 recorded rows in the
receipt, which makes no claim about callbacks. RFM1 outputs matched the
prior fixture and the RGD1 suite matched all five logical byte totals,
archive digest and ten malformed checks. Review found generator returns
could count as work, a timer failed to stop waiting, and close could race
handoff. Regression includes generator and exception rejection, source
close, task cancellation with unknown sequence, cancellation during work,
a callback ignoring cancellation, deadline quarantine and actual thread
exit. Test functions use bounded waits. No physical devices or networking.

仅把慢端移到独立线程时快端覆盖恢复，慢端仍失败。全线程在突发输入下
丢失大量样本，不能推荐为默认模式。现有 ROS 实验不覆盖本接口。
未执行公网 CI 或发布，D6 原失败保留。
