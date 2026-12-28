# Results · 实测报告

**0.1.0-alpha.2 · 2026-12-27 UTC** · Intel Core i7-12700H, 14 cores / 20 logical processors. Windows 11 x64 build 26300, MinGW-w64 GCC 16.2.0, CPython 3.12.10. Ubuntu 24.04.5 x86_64, Linux 6.18.33.2 under WSL 2, GCC 13.3.0, CPython 3.12.3. Both on the same shared laptop. Linux used its own compiler, executable, process model and runtime under virtualization. No separate physical Linux host.

## Five trials per path / 每条路径五轮

The table reports the **median of each trial statistic**, plus the minimum and maximum trial p99. Rates and percentiles are independent summaries. Delivered counts are totals across five runs, excluding warm-up. No failures were observed in these closed-loop measurement runs.

|Platform|Path|p50 µs|p95 µs|p99 µs|p99 span µs|msg/s|CPU %|MiB|Delivered|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Windows|local|0.100|0.100|0.200|0.100–0.200|8,843,547|94.5|19.41|10,000,000|
|Windows|local_rvf|0.200|0.300|0.300|0.300–0.400|3,781,308|97.5|19.43|10,000,000|
|Windows|pipe_codec|16.500|36.600|59.500|55.800–82.500|48,273|84.4|23.00|150,000|
|Windows|pipe_graph|18.700|46.100|72.700|62.300–75.100|41,337|87.3|23.04|150,000|
|Linux WSL 2|local|0.038|0.040|0.040|0.040–0.054|15,100,527|100.0|18.72|10,000,000|
|Linux WSL 2|local_rvf|0.187|0.190|0.192|0.192–0.201|4,598,739|100.0|18.72|10,000,000|
|Linux WSL 2|pipe_codec|31.928|48.419|72.243|63.561–74.674|28,529|84.6|19.42|150,000|
|Linux WSL 2|pipe_graph|32.184|47.373|70.146|68.412–79.315|28,218|84.8|19.46|150,000|

[All 40 trial summaries](../evidence/trials.jsonl) · [Generated table](../evidence/medians.md) · [Protocol](BENCHMARK.md)

### Workloads / 口径

- The portable builds used C++17, -O2, -ffp-contract=off, no downloaded dependencies. Windows links compiler libraries statically, Linux dynamically. No CPU pinning, realtime elevation or load isolation. One benchmark at a time, Windows then WSL 2, reversing mode order every other trial. Shared machine load varied.
- **local** uses one process, one native writer and reader, one 32-byte temperature value (two uint64 and two doubles), depth 1, reject-on-full, batch 1, no artificial delays. The timer surrounds publish and take. **local_rvf** adds one 48-byte RVF encode and decode before publish. Each uses 20,000 warm-up and 2,000,000 timed iterations per trial. Throughput includes sample creation, checks and timing overhead. The latency interval omits creation and post-delivery validation.
- **pipe_codec** and **pipe_graph** use a Python parent and native C++ worker, two private pipes, 48-byte request, 48-byte ACK, one outstanding, no intentional sleep, 2,000 warm-up and 30,000 timed round trips per trial. Both include Python framing, CRC, pipe I/O, a monitoring thread, process scheduling and full ACK checking. Only pipe_graph dispatches through the local graph. The comparison is internal, with the same transport and message. The codec-only path confirms messages without application delivery.
- Timing uses a monotonic clock with nearest-rank percentiles. The Windows timer is visibly quantized at about 0.1 µs in this run. CPU is process time divided by elapsed time, expressed as a percent of one logical CPU. Short-window accounting can exceed 100% even for one worker. IPC sums both processes. Measurement windows for the child include the small delay from the warm-up ACK through shutdown.
- Memory means peak working set on Windows and VmHWM on Linux, including the 2,000,000 × 8-byte timing array in native trials. The IPC figure adds two separately measured peaks including Python and its sample list. This upper bound is not net kernel memory. Individual latency samples are transient. Sanitized summaries retain each run's duration, CPU, memory and delivery counts.

### Interpretation / 解读

In-process encoding added visible time in these trials. Windows pipe graph p99 varied from 62.300 to 75.100 µs and Ubuntu on WSL 2 from 68.412 to 79.315 µs. The IPC control and full graph distributions overlap. See [alpha.1 raw data](../evidence/alpha1/trials.jsonl), [historical medians](../evidence/alpha1/medians.md) and its [original report](https://github.com/Zeruik/rove-runtime/blob/v0.1.0-alpha.1/docs/RESULTS.md). Shared machine conditions differed substantially. Do not assign the difference between releases to a code change. A [same-message local comparison](PAIRED.md) used separate hardware and a different experiment.

本轮五次管道往返的 p99 范围在 Windows 为 62.300–75.100 微秒，Ubuntu WSL 2 为 68.412–79.315 微秒。进程内延迟只覆盖发布和取出，跨进程是完整往返。内存包含基准程序自身。历史波动保留在 alpha.1 报告，主机共享负载不同，不能用两组独立测量推算版本加速比或操作系统排名。

## Reliability / 可靠性

Across 40 trials the harness checked 40,600,000 iterations, including codec controls, with no unconfirmed responses, detected mismatches or unexpected queue rejections. This is a closed-loop test with one outstanding item. It does not establish behavior under arbitrary traffic or crashes.

- A six-sample stream with depth 2 and a reader every third tick delivered 2, 5, 6 under latest, dropping three. Reject delivered 1, 2, 4 and refused three. A fast replay of the source file recovered all six.
- Separate tests covered duplicate acknowledgement, worker restart after confirmed samples, timeout budgets, malformed versions, backward time, missing sequence, CRC errors, one hundred thousand frame input, cancellation and existing-file protection. A restart can re-deliver an unconfirmed frame.
- Windows and Linux read the same 304-byte six-sample fixture. Both generated a byte-identical 8,656-byte greenhouse file, SHA-256 `61043e06882406b5af13460f2587b5d698e24bbcf685633d4a5b328e045a2435`.

## Reproduce / 复现

After [building](../README.md), run one platform at a time from the repository root. The report utility checks completeness and recomputes rates, CPU ratios, medians and the viewer dataset. Reruns will vary.

```powershell
py -3 -I -B tools/benchmark.py --exe build/windows/rove-runtime.exe --rounds 5 --local-count 2000000 --pipe-count 30000
py -3 -I -B tools/report.py
```

```sh
python3 -I -B tools/benchmark.py --exe build/linux-native/rove-runtime --rounds 5 --local-count 2000000 --pipe-count 30000
python3 -I -B tools/report.py
```
