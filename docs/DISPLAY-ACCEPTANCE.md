# When a display must refresh / 显示端何时必须刷新

A fixed regression after a known failure. No model selection or claim of out-of-sample performance. [Instructions](NOTIFY.md) · [Session](../include/rove/room.hpp) · [Original criteria](../evidence/display-first.txt).

## Same acceptance gate / 同一门槛

20 synthetic indoor temperatures every 100 ms. Keep every measurement in the recorder, including the display outage at #5 and the sample after cancellation. Score #1–19 at capture +8 ms, before revocation at the end of #19. At each of these 19 decisions a measurement must be available by +20 ms, age ≤350 ms and absolute error ≤0.25°C. For an adjacent step ≥1°C the displayed source must be the new measurement. A hint never counts. All 19 decisions and the step are required. The fixed clock tests logical eligibility only. The batch CLI cannot establish live capture-to-screen deadlines.

每组保留同一个 976 字节档案。第 5 条只有显示端断流。第 19 次判断后撤销，第 20 条仍照常归档。下表的合格数按模拟时钟判定。没有有效值、来源过旧或误差超限均记失败。预测值和残差不能冒充观测。最低预算拒绝提供服务仍计 **0/19**，显式普通回退另列。

| Revision / 方案 | RDN1 B | RVF1 B | Archive + display B | Valid / 19 | Missed step |
|---|---:|---:|---:|---:|---|
| Both · ordinary | 0 | 864 | 1840 | 19 | — |
| 4969d6d · hold | 432 | 192 | 1600 | 11 | — |
| 4969d6d · velocity | 936 | 144 | 2056 | 7 | #8 |
| 4969d6d · floor | 144 | 0 | 1120 | 0 | #8 |
| Revised · hold | 576 | 288 | 1840 | 19 | — |
| Revised · velocity | 864 | 288 | 2128 | 19 | — |
| Revised · floor refused | 144 | 0 | 1120 | 0 | #8 |
| Revised · floor + explicit ordinary | 144 | 864 | 1984 | 19 | — |

At [4969d6d](https://github.com/Zeruik/rove-runtime/tree/4969d6d), hold expired for #12–19. Velocity spent the last notice slot on speculation. At #8 and #9 the screen still showed #6 (20.75°C) instead of 23°C. **2.25°C** was the actual display error, even within the age limit. #10–19 had no usable reading. The separate provisional estimate was 21°C at #8, off by **2°C**. The original program supplied notice references. The old harness charged a 48-byte archive copy per notice. Original [Windows](../evidence/display-first-win.jsonl), [WSL](../evidence/display-first-wsl.jsonl) and [harness](../tests/display_first.py) preserved with LF endings and a license header on the script.

新版把提示限定在每个连续连接段至多一次，每对提示与结算共 144 字节，合计最多使用控制预算上限的三分之一。先结算，再决定本次必需观测，最后才判断是否还有预算发送可选提示。第 8 条仍出现 2°C 的预测误差，但另行送达第 8 条真实观测。第 12、16 条按年龄刷新。预算不足立即清值并关闭通知。只有预先同意普通通道时才继续传送观测。普通通道的字节另计。保持策略与普通订阅总量相同，恒速多 288 字节，显式回退多 144 字节。**本例没有净节省。**

## Timing / 实际回放计时

Run `python -I -B tests/display_acceptance.py <path-to-rove-notify>` with Python 3.12. [Windows x64](../evidence/display-revised-win.jsonl) and [Ubuntu x86_64 under WSL](../evidence/display-revised-wsl.jsonl). A persistent Python receiver checks subscription policy and the sender checks its response against the last RVF1 actually delivered. The harness uses the CLI's finite --display output, checked separately before timing. Ordinary takes all 18 visible copies from the same recorder. Every arm runs --save --events, with the ordinary control output discarded. Application bytes exclude test setup, IPC envelope, acknowledgements and OS overhead.

| Mode | Windows p50 / p95 / p99 µs | WSL p50 / p95 / p99 µs | Windows / WSL median batch ms |
|---|---|---|---|
| ordinary | 39.2 / 117.4 / 152.6 | 48.4 / 150.5 / 176.1 | 28.33 / 29.61 |
| hold | 39.0 / 114.3 / 206.5 | 46.1 / 138.3 / 178.4 | 25.39 / 26.77 |
| velocity | 31.5 / 105.4 / 158.2 | 53.8 / 133.2 / 231.1 | 26.62 / 25.66 |
| floor refused | 28.0 / 104.4 / 123.2 | 43.3 / 120.7 / 132.5 | 26.05 / 24.63 |
| explicit ordinary | 36.6 / 107.4 / 115.8 | 48.1 / 127.5 / 180.8 | 25.65 / 24.67 |

Four rotations, 76 round trips per row and platform, nearest rank, p99 is the maximum. Per-decision elapsed time covers packet preparation through receipt of the independent consumer decision. Batch time includes launching the recorder, saving, reading, temporary directory cleanup, checks and all 19 replay decisions. Display preflight and consumer startup are excluded. Small samples on a shared laptop, no speed ranking.

单次延迟是本机回放从组包到收到独立进程判断的往返时间。批次中位数包括启动、录制、读取、清理、校验和 19 次回放。不能据此断言连续流能在 20 毫秒内上屏。WSL 与独立 Linux 硬件有差异。接收策略来自本地可信配置，不提供远端身份验证。断流时无法保证感知丢失的突变。调用方须推进单调时钟来清除过期值。测试覆盖 [多订阅者、持续突变、授权撤销、失联、过期与回拨](../tests/display.cpp)，不涉及硬件、执行器或真实控制。
