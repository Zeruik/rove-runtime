# PPC-3 · Room dashboard / 室内温湿度通知实验

**Stop at research.** [Protocol](RFC-002.md) frozen at eb3dcdd before trials. None of the four alternatives passed all gates. Keep ordinary observations as the default. No change to alpha.4, C++ SDK, recording formats or ROS behavior. [Previous negative result](PPC-RESULTS.md).

**不晋级。** 平滑且无故障时，线性预测降低了显示误差。阶跃时它把温度误差从 0.13 °C 放大到 0.26 °C。噪声下两种预测策略都变差。面积触发减少了显示字节，失联时却更早耗尽新鲜观测。原始采样没有减少。只测了本地软件合成数据，不能据此推断真实房间、网络或 ROS 性能。

## What changed / 实现与复核

[Dashboard](../tools/ppc_demand.py) is a local, single-owner Python prototype. Demand selects a policy within a trusted grant. Passive mode requires requested=True on a tick, outside the five scored policies. Without both permissions a predictive demand falls back to delta notices. A miss refreshes the observation, adaptive additionally suppresses speculation for five decisions. If a notification cannot fit, display may become unavailable. Expiry and revocation clear state even if diagnostic events cannot fit. The finite study retains its log in memory. No durable production queue, authentication, side effects on external systems or calibrated confidence level.

[First trial](../evidence/ppc3-first.jsonl) **failed** independent scoring. Windows seed 17 step/outage adaptive produced 403 hints instead of 409. Missing input incorrectly paused cooldown. Count missing ticks, retain the sequence watermark across gaps, test both. Repeated the complete matrix without changing the hypothesis. Only adaptive step/outage and noise/outage had different non-timing, non-resource fields. [Corrected data](../evidence/ppc3.jsonl) passed independent reconstruction of availability, notice and hint counts, coverage, MAE and common targets in all 180 cells. This verifier does not certify timing. Windows predictive seed 17 file pairs from the first trial also reproduced byte for byte on both systems after the fix, including signed corrections and gap invalidations.

## Outcomes / 结果

36 cells per policy, 21,600 decisions each. Every cell records and decodes 601 observations. The 18 input groups matched across policies and systems. Total archive volume 17,189,400 bytes across all trials in the corrected matrix, separate from dashboard traffic. All 900 simulated reconnects refreshed observations. Drift suppressed all hints. Same seeds on both systems repeat the same signals. Counts are not independent field samples.

|Policy|Events|Dashboard B|Available|Held|Hints|Inside both bounds|Invalidated|Resolved misses|MAE worse¹|Availability lower¹|Bytes ≥ periodic¹|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|periodic|20736|3573494|21060|21060|0|0|0|0|0|0|36|
|delta|10922|1897030|20904|20904|0|0|0|0|24|12|0|
|area|8664|1499262|20904|20904|0|0|0|0|22|12|0|
|predictive|38158|8639796|20920|7624|13296|8624|180|4612|24|8|24|
|adaptive|28448|6217436|20904|12182|8722|7764|106|956|18|12|24|

¹ Cells against matched periodic. Worse means either common-target MAE increases beyond numerical roundoff. Coverage uses simulator truth even when dashboard correction was unavailable. Invalidated hints therefore need not have been wrong. Each hint has one resolution or invalidation. A held value retains its acquisition time. See per-cell hint MAE, availability and archive hashes in the corrected data.

### Common-target MAE / 共同可用时域平均绝对误差

°C / relative humidity percentage points. Equal-weight cell means over both seeds and systems.

|Signal|Link|Periodic|Delta|Area|Predictive|Adaptive|
|---|---|---:|---:|---:|---:|---:|
|smooth|clean|0.0798/0.2132|0.1572/0.4223|0.1593/0.4257|0.0102/0.0182|0.0102/0.0182|
|smooth|drift|0.0798/0.2132|0.1572/0.4223|0.1593/0.4257|0.1572/0.4223|0.1572/0.4223|
|smooth|outage|0.0809/0.2164|0.1576/0.4229|0.1580/0.4228|0.0155/0.0332|0.0155/0.0332|
|step|clean|0.1300/0.3467|0.1300/0.3467|0.1300/0.3467|0.2600/0.6933|0.1300/0.3467|
|step|drift|0.1300/0.3467|0.1300/0.3467|0.1300/0.3467|0.1300/0.3467|0.1300/0.3467|
|step|outage|0.1301/0.3469|0.1301/0.3469|0.1301/0.3469|0.2545/0.6786|0.1329/0.3544|
|noise|clean|0.5268/2.0204|0.5259/2.0238|0.5228/1.9975|0.9192/3.5756|0.5971/2.2878|
|noise|drift|0.5268/2.0204|0.5259/2.0238|0.5228/1.9975|0.5259/2.0238|0.5259/2.0238|
|noise|outage|0.5266/2.0221|0.5260/2.0189|0.5254/2.0298|0.8942/3.4634|0.5976/2.2878|

### Local costs / 本地开销

Windows Python 3.12.10 and Ubuntu WSL 2 Python 3.12.3, x86-64 on one machine, serial runs. Median of 18 cell percentiles in µs per policy and system. Timed tick through display selection excludes acquisition, archival and scoring. CPU is mean process CPU over two workers per row, each computing nine cells including generation, recording and verification. Peak is the higher process working set or VmHWM, including interpreter. Process totals repeat on nine JSON rows and must not be summed nine times. Host scheduling and coarse CPU counters limit comparisons. No network latency or native Linux hardware inference.

|System|Policy|p50 µs|p95 µs|p99 µs|CPU ms|Peak MiB|
|---|---|---:|---:|---:|---:|---:|
|windows|periodic|45.5|92.0|303.3|570.3|21.34|
|windows|delta|18.6|122.0|1342.9|570.3|21.17|
|windows|area|18.9|88.8|241.2|507.8|21.14|
|windows|predictive|125.2|357.6|701.2|1179.7|23.88|
|windows|adaptive|87.4|279.6|1111.5|1000.0|22.85|
|wsl|periodic|18.2|25.3|51.8|230.3|20.41|
|wsl|delta|5.4|22.8|36.8|174.8|20.40|
|wsl|area|5.5|22.6|38.7|163.2|20.44|
|wsl|predictive|46.0|69.8|97.1|423.5|22.76|
|wsl|adaptive|22.7|58.5|90.5|346.1|21.73|

## Reproduce / 复现

Use Python 3.12 standard library from repository root. Use py -3 on Windows or python3 on WSL. The study prints 90 UTF-8 JSON lines per system. Concatenate both without BOM to check a fresh matrix with the oracle. Timing and resource values vary. Use a new empty directory for each file run. The file check uses the committed evidence.

```sh
python3 -I -B tests/ppc_demand.py
python3 -I -B tools/ppc_study.py
python3 -I -B tests/ppc3_oracle.py evidence/ppc3.jsonl
mkdir traces
python3 -I -B tools/ppc_study.py 17 predictive traces
python3 -I -B tests/ppc_replay.py traces
```

复算器独立生成信号并核对得分。回放器从观测文件重建通知、检查时间顺序和校正，再逐字节比较。撤权、权限、预算、时钟回退与失联后的旧序号另有回归。下一轮先验证有限内存下的订阅隔离和撤销，任何新预测假设另行预注册。
