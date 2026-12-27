# Results · 实测报告

**0.1.0-alpha.1 · 2026-12-27 UTC** · Intel Core i7-12700H, 14 cores / 20 logical processors. Windows 11 x64 build 26300, MinGW-w64 GCC 16.2.0, CPython 3.12.10. Ubuntu 24.04.5 x86_64, Linux 6.18.33.2 under WSL 2, GCC 13.3.0, CPython 3.12.3. Both on the same shared laptop. Linux used its own compiler, executable, process model and runtime under virtualization. No separate physical Linux host.

## Five trials per path / 每条路径五轮

The table reports the **median of each trial statistic**, plus the minimum and maximum trial p99. Rates and percentiles are independent summaries. Delivered counts are totals across five runs, excluding warm-up. No failures were observed in these closed-loop measurement runs.

|Platform|Path|p50 µs|p95 µs|p99 µs|p99 span µs|msg/s|CPU %|MiB|Delivered|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Windows|local|0.100|0.200|0.200|0.100–0.200|5,384,287|100.9|19.41|10,000,000|
|Windows|local_rvf|0.300|0.400|0.500|0.400–0.600|2,319,004|92.1|19.42|10,000,000|
|Windows|pipe_codec|28.200|59.700|96.300|85.700–470.900|30,681|83.1|23.10|150,000|
|Windows|pipe_graph|34.800|68.600|105.300|82.300–138.300|26,593|84.2|23.07|150,000|
|Linux WSL 2|local|0.085|0.110|0.140|0.064–0.143|3,404,676|100.0|18.71|10,000,000|
|Linux WSL 2|local_rvf|0.371|0.459|0.575|0.262–0.579|1,143,188|100.0|18.75|10,000,000|
|Linux WSL 2|pipe_codec|80.612|167.972|729.393|105.779–1050.218|7,669|92.4|19.44|150,000|
|Linux WSL 2|pipe_graph|56.877|137.490|209.800|100.635–2263.771|13,792|87.6|19.43|150,000|

[All 40 trial summaries](../evidence/trials.jsonl) · [Generated table](../evidence/medians.md) · [Protocol](BENCHMARK.md)

### Workloads / 口径

- The portable builds used C++17, -O2, -ffp-contract=off, no downloaded dependencies. Windows links compiler libraries statically, Linux dynamically. No CPU pinning, realtime elevation or load isolation. One benchmark at a time, Windows then WSL 2, reversing mode order every other trial. Shared machine load varied.
- **local** uses one process, one native writer and reader, one 32-byte temperature value (two uint64 and two doubles), depth 1, reject-on-full, batch 1, no artificial delays. The timer surrounds publish and take. **local_rvf** adds one 48-byte RVF encode and decode before publish. Each uses 20,000 warm-up and 2,000,000 timed iterations per trial. Throughput includes sample creation, checks and timing overhead. The latency interval omits creation and post-delivery validation.
- **pipe_codec** and **pipe_graph** use a Python parent and native C++ worker, two private pipes, 48-byte request, 48-byte ACK, one outstanding, no intentional sleep, 2,000 warm-up and 30,000 timed round trips per trial. Both include Python framing, CRC, pipe I/O, a monitoring thread, process scheduling and full ACK checking. Only pipe_graph dispatches through the local graph. The comparison is internal, with the same transport and message. The codec-only path confirms messages without application delivery.
- Timing uses a monotonic clock with nearest-rank percentiles. The Windows timer is visibly quantized at about 0.1 µs in this run. CPU is process time divided by elapsed time, expressed as a percent of one logical CPU. Short-window accounting can exceed 100% even for one worker. IPC sums both processes. Measurement windows for the child include the small delay from the warm-up ACK through shutdown.
- Memory means peak working set on Windows and VmHWM on Linux, including the 2,000,000 × 8-byte timing array in native trials. The IPC figure adds two separately measured peaks including Python and its sample list. This upper bound is not net kernel memory. Individual latency samples are transient. Sanitized summaries retain each run's duration, CPU, memory and delivery counts.

### Interpretation / 解读

In-process encoding added visible time in these runs. The IPC control and full graph had overlapping trial ranges. The large WSL 2 tail and crossover between control and graph paths make a speed ranking unreliable. No ROS runtime was present for paired tests. No performance or reliability superiority over ROS can be inferred.

本次五轮结果不能用于平台排名。Windows 进程图管道 p99 的轮间范围是 82.3–138.3 微秒，WSL 2 为 100.635–2263.771 微秒。负载随时间变化，进程调度和计时分辨率影响显著。表中进程内延迟只覆盖发布和取出，跨进程是完整往返。内存包含基准程序自身。ROS 1、ROS 2 和其他中间件均无可配对的对照数据。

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
