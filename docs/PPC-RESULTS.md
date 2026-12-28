# PPC-2 · Cross-scenario check / 跨场景验证

[Preregistered plan](PPC-PLAN.md) frozen in 2d3997d before execution. [Primary](../evidence/ppc2.jsonl) and [reproduction](../evidence/ppc2-repeat.jsonl) each contain 24 processes × 9 cells × 8,192 decisions. A separate Python implementation reconstructed counts and errors. All 216 cell records matched the second execution exactly within each platform. These are deterministic simulations with repeated timing measurements. The seeds shift phase for sine and step and vary the noise sequence. Repeated identical sequences do not add independent statistical evidence.

**Stop rule triggered.** Velocity degraded 24 of 54 comparisons in each run (four scenarios × three seeds × two systems). It helped only on the two smooth cases without drift. Preserve the opt-in experiment and frozen alpha.3. No production or ROS performance claim.

每轮在同一目标时间比较四种策略。始终使用独立生成的下一时刻合成真值评分，即使订阅者收不到该样本。实地缺少真值时无法这样评分。全时域 MAE 包括首次、丢样、提示过期及门控拒绝时保持最近可见观测的误差。各行取六个系统与种子组合的算术平均。保持预测与仅观测的全时域误差相同，覆盖率与恒速相同。最后一列只比较恒速真正显示提示的相同时间点，顺序为恒速 / 保持。单位为 °C。

|wave / condition|hold|velocity|guarded|velocity coverage|guarded coverage|paired MAE|
|---|---:|---:|---:|---:|---:|---:|
|smooth / clean|0.12500|0.01226|0.01226|99.99%|99.99%|0.01225 / 0.12500|
|smooth / drift|0.12500|0.12500|0.12500|0.00%|0.00%|—|
|smooth / loss|0.15065|0.06734|0.06734|73.84%|73.84%|0.01225 / 0.12507|
|step / clean|0.09668|0.19336|0.09668|99.99%|96.77%|0.19338 / 0.09669|
|step / drift|0.09668|0.09668|0.09668|0.00%|0.00%|—|
|step / loss|0.11658|0.18811|0.13074|73.84%|71.49%|0.19342 / 0.09654|
|noise / clean|0.66792|1.16585|0.91535|99.99%|54.07%|1.16591 / 0.66792|
|noise / drift|0.66792|0.66792|0.66792|0.00%|0.00%|—|
|noise / loss|0.66657|1.03228|0.86410|73.84%|42.91%|1.16471 / 0.66944|

Under +100 ppm cadence mismatch, the exact interval check inhibited all hints. This tests source cadence against a configured period, without simulating independent clock synchronization. On a step the forecast misses the transition then extrapolates it again. The guard helps on the following decision but cannot anticipate the first jump. On noise even the guarded subset loses to holding the same observations.

每轮 52,468 次过期探测均拒绝。主时间线扣留这些提示，副本在失效边界尝试送达。每次展示提示时在副本检查取消和重置后的旧会话拒收。每个决策比对默认订阅和辅助订阅的观测值、序号、采样时间、可见时间与方差。选择接收只决定展示权限，属于单线程可信本地调用约定，不提供身份认证或跨进程访问控制。未向 ROS、录制或设备输出提示。

## Processing costs / 处理成本

Median per column across the three seeds. Times in ns are nearest-rank p50/p95/p99 over all nine cells of one process, including skipped input. Ingest covers the observation queue. Assist covers dashboard receipt, model and optional hint queue. Select covers view and display value. Total spans all three with clock calls. Percentiles do not add. CPU and throughput also include synthetic generation, scoring, validation, extra safety probes and partial JSON output. These probes run more often with assistance. Peak resident bytes include the four timing arrays. Windows CPU counters are coarse in these short runs. Compare within a system only. No pacing, actual network, device, screen or ROS timing.

|run / system / mode|ingest|assist|select|total|decisions/s|CPU ms|peak bytes|
|---|---:|---:|---:|---:|---:|---:|---:|
|1 windows observations|200/200/400|100/100/200|100/100/100|300/400/500|1931372.0|31.25|7155712|
|1 windows persistence|200/200/300|200/400/500|100/100/100|400/700/900|1530007.0|46.875|7176192|
|1 windows velocity|200/200/400|200/400/500|100/100/100|400/700/900|1585463.0|46.875|7172096|
|1 windows guarded|200/300/300|200/400/600|100/100/100|400/700/900|1453464.0|31.25|7176192|
|1 wsl observations|42/79/99|38/69/74|35/65/75|115/212/245|4087018.0|18.048|6533120|
|1 wsl persistence|51/87/99|150/239/260|43/60/67|243/381/411|3329514.0|22.154|6557696|
|1 wsl velocity|45/91/109|131/254/280|37/62/71|213/401/441|2841557.0|25.958|6557696|
|1 wsl guarded|52/57/77|119/157/200|37/43/49|208/252/320|3836464.0|19.181|6537216|
|2 windows observations|200/400/500|100/300/300|100/200/200|300/800/900|1727310.0|46.875|7155712|
|2 windows persistence|200/400/500|300/600/900|100/200/200|500/1100/1600|1076629.0|62.5|7176192|
|2 windows velocity|200/300/500|300/600/800|100/100/200|500/1100/1500|1438213.0|46.875|7184384|
|2 windows guarded|200/400/600|300/800/900|100/200/200|500/1400/1700|1365460.0|62.5|7176192|
|2 wsl observations|54/56/72|48/50/51|45/47/58|147/158/174|4390994.0|16.786|6516736|
|2 wsl persistence|57/61/103|168/176/220|48/55/63|273/288/360|2920309.0|25.259|6557696|
|2 wsl velocity|55/90/106|164/258/301|47/67/79|266/417/466|2890222.0|25.496|6598656|
|2 wsl guarded|54/57/90|136/165/204|45/53/60|235/271/326|3293127.0|22.399|6520832|

## Reproduce / 复核

From the repository root with GCC C++17 and Python 3. Run each platform separately in a fresh build directory. Store new results outside evidence. The first harness used explicit platform labels. The repeat used the checked-in automatic labels. A compile-time Delivery name collision was qualified before collecting any measurements.

Windows PowerShell

```powershell
g++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -Werror -Iinclude tests/ppc_matrix.cpp -lpsapi -o build/matrix.exe
py -3 -I -B tests/ppc_trials.py build/matrix.exe | Set-Content -Encoding ascii build/windows.jsonl
```

Linux under WSL, same checkout

```sh
g++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -Werror -Iinclude tests/ppc_matrix.cpp -o build/matrix
python3 -I -B tests/ppc_trials.py build/matrix >build/linux.jsonl
cat build/windows.jsonl build/linux.jsonl >build/both.jsonl
python3 -I -B tests/ppc_oracle.py build/both.jsonl
python3 -I -B tests/ppc_oracle.py evidence/ppc2.jsonl
python3 -I -B tests/ppc_oracle.py evidence/ppc2-repeat.jsonl
```

The oracle recomputes scores and checks counter consistency. Timings must be measured anew. Native Linux outside WSL needs its own platform cohort.
