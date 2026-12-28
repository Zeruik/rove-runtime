# Bounded display SDK and PPC-4 / 有界显示与选择性预测

**Source preview only.** [Preregistered RFC 003](RFC-003.md) at 01bda86, [288 measured rows](../evidence/ppc4.jsonl), [previous stop](PPC3-RESULTS.md). **Do not adopt**. Selective estimates met the measured error and coverage criteria but failed the local byte cap in 12 of 36 cells on each platform. Simple velocity and median slopes beat selective on clean smooth signals. No network, hardware, safety or ROS performance conclusion.

**保留普通观测，预测默认关闭。** 五点历史足够平滑才允许外推。阶跃、噪声和偏钟测试中选择性策略全部退回观测。退回仍有保持旧值的误差，阶跃最大达 3°C。模型失配时不能预先看见第一次突变。平滑无故障时提示与结算额外用了 92,119 字节，超过同时段观测的 29,237 字节。没有通过全部预注册门槛。

## C++17 source API / 源码接口

[Header](../include/rove/display.hpp) · [client and tests](../tests/display.cpp). The trusted owner forwards copies after acquisition. Bind each field to a single scalar source and unit. Use one monotonic time unit throughout. Attach a separate ticket for each requested field. Store grants and tickets with the owner. Give consumers only their own read results.

```cpp
#include <rove/display.hpp>
using namespace rove::display;
Panel<2,3> panel(100000); // microseconds in this example
auto reader = panel.subscribe({0,350000}, {0,900000,350000});
if (reader && panel.advance(108000) &&
    panel.observe({0,1,100000,103000,108000,21.0})) {
    auto snapshot = panel.read(*reader);
    panel.revoke(*reader);
}
```

- A panel owns fixed arrays. No backlog, dynamic containers or callbacks on its update path. Choose dimensions for the available memory. Slot exhaustion refuses new subscriptions. Slow readers skip intermediate displays. Use the original runtime for complete observations and recording.
- Single thread, single process. Only the owner advances time, registers readers and offers model output. Use advance before delivery and each display decision, including silence. Reject clock rollback by permanently closing this instance. Grant expiry and hint expiry are exclusive. Measurement freshness includes equality. Call gap on a detected disconnect. Old or invalid observations invalidate the affected field's hint. After a gap the panel requires two consecutive observations. The model separately checks raw clock cadence and history quality.
- Demand and grant both opt in. Hints are separate from measured values. One matching attempt per eligible source, revision 1, width within tolerance, exact next target, arrival before target, lifetime at most one period past target. Only read a hint at or after target while source and grant remain fresh. The next observation replaces it. Settlement and residuals live in the [experimental model](../tools/ppc4.py). No SDK action or service consumes hints.
- Revoke invalidates every copy of that ticket, including on slot reuse. A grant describes owner limits, not a reusable authentication credential. To withdraw permission the owner must also refuse new subscriptions. Already returned snapshots cannot be recalled. Tickets never cross processes, separately loaded modules or replay sessions. Recreate management events in order for replay.
- 显示槽只存最新值。撤销后旧票不能读新槽。格外注意，调用方必须在静默时推进时间、失联时报告 gap，并自行管理重新授权。这里没有跨进程鉴权、持久化授权或硬件控制。

### Fault and replay evidence

Independent review reproduced a freshness defect. With cadence 100, visible times 105 and 205, the previous value expired before the next delivery for age limit 100 but not 105. The first reader incorrectly lost eligibility at target 300. Retain the prior sequence separately from displayable data. Both readers now accept at 300, only the second can still read at 301. Other tests include grant mismatch, late or duplicate input, model width rejection, cross-panel tickets, revoked copies, capacity, expiry, interruption and rollback.

On Windows MinGW x64 and Ubuntu WSL x86-64, Panel<2,3> occupied 688 bytes per instance (excludes external model, runtime, recorder and process overhead). Each system ran two identical passes of 1,000,000 simulated observations with 1,000 revocations per pass. The ordinary InlineRuntime archive reader verified every sequence, time and value. The display checksum was 10246638940280582440 in all passes. This checks deterministic synthetic replay, not crash persistence. An additional Python-to-C++ replay compared 14,400 decisions per system across 36 selective traces. Ordinary and assisted readers agreed on the observation and only the authorized reader could see a hint.

## Held-out results / 独立测试

1,094 eligible training windows chose coefficient 1. Of 1,095 calibration windows the rank-1042 absolute residual gave half-width 0.015698°C. Correlated windows and model shift preclude a guaranteed coverage level. A detected miss suppresses hints for five decisions. The evaluator still counts the error of a hint whose target is invisible to the display. 25 hints were invalidated on missing input. 73 visible misses triggered fallback.

Per system, each method received identical synthetic input, 401 measurements per cell and 14,112 available targets of 14,400 overall. The outage affects the optional display only. There were 96 reconnects per policy. The selective display made 2,659 predictions, 2,586 inside the interval. Coverage applies only to hints. 0/0 means no prediction. Both platforms produced the same scores. The following values use three seeds once, mean cell MAE in °C, pooled counts and bytes, maximum selective error over all available displays.

|Wave|Link|Hold|Velocity|Median slope|Selective|Covered / hints|Misses|Invalidated|Extra B|Observed B|Max °C|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|smooth|clean|0.05004|0.00678|0.00904|0.01250|897/933|36|0|92119|29237|0.0864|
|smooth|outage|0.05321|0.01275|0.01662|0.02024|737/768|31|15|75557|26304|0.2352|
|smooth|drift|0.05004|0.05004|0.05004|0.05004|0/0|0|0|0|29237|0.0876|
|step|clean|0.09500|0.19000|0.09500|0.09500|0/0|0|0|0|20952|3.0000|
|step|outage|0.10638|0.19415|0.10638|0.10638|0/0|0|0|0|18852|3.0000|
|step|drift|0.09500|0.09500|0.09500|0.09500|0/0|0|0|0|20952|3.0000|
|noise|clean|0.51594|0.90785|0.66509|0.51594|0/0|0|0|0|29219|1.5637|
|noise|outage|0.51528|0.88640|0.64911|0.51528|0/0|0|0|0|26286|1.5637|
|noise|drift|0.51594|0.51594|0.51594|0.51594|0/0|0|0|0|29219|1.5637|
|mismatch|clean|0.24627|0.16924|0.27311|0.22405|525/528|3|0|51164|29020|1.2510|
|mismatch|outage|0.25749|0.18356|0.27964|0.23826|427/430|3|10|41462|26110|1.6207|
|mismatch|drift|0.24627|0.24627|0.24627|0.24627|0/0|0|0|0|29020|1.3086|

### Local Python costs / 本地开销

Median of 36 cell percentiles in µs. One test worker per policy and platform. CPU ms includes generation, recording and scoring. Timed decisions exclude those steps. Peak working set or ru_maxrss includes Python. Same host, serial execution, simulated time, no network. Extra bytes include local hints and settlements. The aggregate 260,302 extra bytes fall below 314,408 observation bytes but cannot cancel individual failures. These figures do not measure native C++ throughput.

|OS|Policy|p50|p95|p99|CPU ms|Peak MiB|Extra B|
|---|---|---:|---:|---:|---:|---:|---:|
|windows|hold|6.30|8.40|36.35|234.38|17.65|0|
|windows|velocity|16.05|22.05|42.70|390.62|17.76|664159|
|windows|robust|19.45|28.55|61.60|468.75|17.89|637783|
|windows|selective|8.80|11.50|47.25|390.62|17.62|260302|
|wsl|hold|2.69|2.91|3.96|94.52|17.63|0|
|wsl|velocity|7.53|8.33|11.35|149.78|17.63|664159|
|wsl|robust|8.35|9.60|13.81|157.38|17.63|637783|
|wsl|selective|3.28|3.76|6.87|125.37|17.75|260302|

## Reproduce / 复现

From the repository root with Python 3.12 and GCC C++17. Use py -3 on Windows, append .exe to the client filename and add -static with MinGW. The oracle independently rebuilds all non-timing results from the frozen protocol. For fresh evidence concatenate one UTF-8 JSONL study output from each platform without BOM. Timings vary.

```sh
g++ -std=c++17 -O2 -Iinclude tests/display.cpp -o display
./display
python3 -I -B tests/ppc4_replay.py ./display
python3 -I -B tests/ppc4_oracle.py evidence/ppc4.jsonl
python3 -I -B tools/ppc4.py
```

The experiment uses only the standard library and existing SDK. No new dependency, wire protocol, package, model deployment, ROS adapter change or release. Future tests need new seeds and preregistration.
