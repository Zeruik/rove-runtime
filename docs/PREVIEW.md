# Display preview experiment / 预测显示实验

The synthetic signal is sampled at 10 Hz. At target + 5 ms each renderer uses only delivered observations. The offline oracle scores every tick except the first, including dropped inputs. All modes encode a 48-byte RVF per offered observation. There is no network and no prediction on the wire. The simulated delay distribution and process measurements are different quantities. Read [the protocol](RFC-001.md), [native program](../src/preview.cpp), [independent check](../tests/preview.py) and [180 summaries](../evidence/preview.jsonl).

|Scene|MAE °C hold|Trend|Seasonal|Shown trend %|Shown seasonal %|Lost|Arrival ms p50/95/99|
|---|---:|---:|---:|---:|---:|---:|---|
|periodic|0.200000|0.039998|0.000031|90.00|99.98|0|25/32/32|
|step|0.224078|0.069354|0.251015|87.70|76.64|0|25/32/32|
|mismatch|0.200000|0.044443|0.377751|88.89|33.33|0|25/32/32|
|irregular|0.555671|0.603687|0.498622|33.69|43.29|0|25/32/32|
|loss|0.202535|0.046618|0.115214|87.68|43.66|3521|25/32/32|
|burst|0.245643|0.096737|0.119672|83.74|62.99|15744|25/32/32|
|late|0.200000|0.019999|0.000031|100.00|99.98|0|65/65/65|
|fast|0.200000|0.200000|0.200000|0.00|0.00|0|25/32/32|
|slow|0.200000|0.200000|0.200000|0.00|0.00|0|25/32/32|
|veto|0.200000|0.200000|0.200000|0.00|0.00|0|25/32/32|

The periodic case repeats exactly every 40 samples. Step adds a 3.5 °C change every 137 ticks. Mismatch has a 36-sample period. Irregular adds deterministic nonperiodic-looking variation. Loss drops every 71st observation. Burst omits eight of 127. Late exceeds the hint TTL. Fast and slow declare ±15 ms of skew. Veto sets a stricter uncertainty ceiling. A hidden or expired estimate falls back to the previous visible observation. All models retain identical delivered records.

## Local resource measurements / 本地资源测量

Same laptop, shared load. Three rotated trials of 250,000 steps per mode after 4,096 warm-ups, one process at a time. Medians below cover the periodic scenario only. The native interval is publish through take. Processed time also covers validation and the optional model plus local hint dispatch. The rate includes data generation, RVF codec and scoring, excluding final sorting. Peak memory includes five double arrays sized to the trial. CPU is elapsed process CPU as a percentage of one logical processor. Short Windows CPU samples are quantized.

|Host|Mode|Native ns p50/95/99|Processed ns p50/95/99|Observed/s|CPU %|Peak MiB|
|---|---|---|---|---:|---:|---:|
|Windows|hold|100/200/200|200/300/300|1606019|85.3|13.74|
|Windows|trend|100/200/200|400/500/600|1001473|81.4|13.75|
|Windows|seasonal|100/200/200|500/500/600|1006255|78.8|13.76|
|WSL 2|hold|38/92/106|58/139/158|3001728|100.0|13.20|
|WSL 2|trend|40/45/66|179/201/278|2260896|99.0|13.18|
|WSL 2|seasonal|41/45/62|186/206/275|2305393|100.0|13.21|

合成场景用于验证可见时间、误差和回退。传输延迟来自模拟输入，CPU、进程工作集、吞吐和本地处理计时取自运行程序。理想周期事先已知，预测没有减少实测消息或加快采集。保留实测优先，预测默认关闭。

Run the preview test with --exe pointing to the native rove-preview binary. Without --bench it independently recomputes the decisions and errors for 600 ticks per scenario and checks the three observation streams for equality. With --bench it writes per-trial JSON lines.

## Decision / 结论

Keep the feature opt-in. With a known 40-sample waveform the seasonal estimate nearly duplicates the oracle after warm-up. A 36-sample waveform increases seasonal MAE to 0.377751 °C versus 0.200000 °C for hold. Step changes also make the seasonal estimate worse. On the irregular trace the trend estimate underperforms hold. In the late case the 65 ms delivery misses the 45 ms validity window, so the offline oracle can score a hint but no on-time residual can trigger cooling. At ±15 ms clock error or when the policy vetoes a preview, both models entirely revert to hold. Each mode still encodes 12,000,000 observation bytes per trial. Neither model accelerates the authoritative path or saves network bandwidth.

周期失配、突变及不规则数据都有误差变大的反例。晚到时，离线评分能看到真实差值，但过期提示不能靠迟来的残差触发当时的冷却。稳定性优先，使用前应选择适合数据的模型。当前不自动切换模型，不对外提供控制接口。
