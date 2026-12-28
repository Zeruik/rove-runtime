# N4 · Continuous room decisions / 连续室温显示

[Preregistration](CONTINUOUS-PLAN.md) at 312665a · [Early wakeup abort](CONTINUOUS-ABORT.md) · [Windows rows](../evidence/continuous-win.jsonl) · [WSL rows](../evidence/continuous-wsl.jsonl) · [N3 batch gate](DISPLAY-ACCEPTANCE.md)

**The fixed 20 ms service target failed on Windows.** Every late normal callback already had a dispatch start after the deadline. Across six modes, 22 of 114 dispatches were late (17 of 95 excluding refusal). Two generation starts were themselves late. Maximum measured dispatch start to normal mailbox decision was 1.765 ms. These timestamps locate the delay upstream. They cannot isolate the OS scheduler, timer, host load or runtime as a cause. Ubuntu on WSL had no late normal callbacks in this run. This single serial comparison does not rank operating systems.

**Windows 普通订阅仅合格 17/19。** 保持模式第 8 条虽收到正确的 23°C，仍因迟到判失败。两端所有慢读者在第 7–10 条都未回调，错过关键突变，第 11 条完成过晚。即使在暂停时发出观测也照计字节。慢读者第 16 条全部无值，许可有效的各组第 17 条恢复为当前读数。所有被实际读取的值都来自已发送的 RVF1，未发现过期值、数值超差或撤销后可读。拒绝组每端两个订阅均拒绝，显式回退组每端两个均回退。各组 20 条归档摘要完全一致。恒速提示独立结算，默认关闭，既不算读数也不进入档案。

## Results / 结果

Each row has two readers, 19 decisions due per reader. F = normal, S = stalled. Valid and failed counts include every slot. Missing callbacks are failures and have no latency. Quantiles in ms start at scheduled capture and end at the consumer's locked headless read, including empty reads. With 19 and 15 actual callbacks, nearest-rank p95 and p99 are both the maximum. Process CPU in ms covers initialization through join. Peak working set or RSS in MiB covers the whole process. Windows process time increments are coarse here. A zero reading cannot establish zero CPU cost.

| OS | Mode | F valid/fail | S valid/fail | F p50 / p95=p99 | S p50 / p95=p99 | CPU ms | Peak MiB | Wall ms | Archive + both B |
|---|---|---|---|---|---|---:|---:|---:|---:|
| win | ordinary | 17/2 | 13/6 | 14.71 / 22.75 | 14.71 / 84.48 | 0.000 | 4.26 | 2010.2 | 2512 |
| win | hold | 16/3 | 11/8 | 14.49 / 22.51 | 15.46 / 65.60 | 0.000 | 4.27 | 2006.2 | 2704 |
| win | velocity | 14/5 | 8/11 | 17.76 / 26.34 | 19.40 / 73.78 | 0.000 | 4.27 | 2000.9 | 3280 |
| win | floor | 0/19 | 0/19 | 14.94 / 22.13 | 14.95 / 61.93 | 15.625 | 4.27 | 2001.2 | 1264 |
| win | fallback | 15/4 | 10/9 | 16.68 / 23.25 | 16.70 / 68.64 | 0.000 | 4.27 | 2006.4 | 2800 |
| win | delta | 16/3 | 10/9 | 16.08 / 37.87 | 17.01 / 79.96 | 0.000 | 4.27 | 2006.4 | 1552 |
| wsl | ordinary | 19/0 | 13/6 | 8.30 / 8.39 | 8.32 / 60.17 | 5.732 | 3.84 | 2000.2 | 2512 |
| wsl | hold | 19/0 | 13/6 | 8.28 / 8.36 | 8.30 / 60.18 | 5.359 | 3.84 | 2000.2 | 2704 |
| wsl | velocity | 19/0 | 13/6 | 8.28 / 8.79 | 8.31 / 60.16 | 5.139 | 3.84 | 2000.2 | 3280 |
| wsl | floor | 0/19 | 0/19 | 8.25 / 8.32 | 8.28 / 60.17 | 5.004 | 3.88 | 2000.2 | 1264 |
| wsl | fallback | 19/0 | 13/6 | 8.25 / 8.29 | 8.28 / 60.13 | 4.324 | 3.84 | 2000.2 | 2800 |
| wsl | delta | 19/0 | 13/6 | 8.27 / 8.46 | 8.35 / 60.30 | 4.860 | 3.88 | 2000.9 | 1552 |

| Mode | Control per reader B | F / S measurement B | Archive + F only B | Archive + S only B |
|---|---:|---:|---:|---:|
| ordinary | 0 | 864 / 672 | 1840 | 1648 |
| hold | 576 | 288 / 288 | 1840 | 1840 |
| velocity | 864 | 288 / 288 | 2128 | 2128 |
| floor | 144 | 0 / 0 | 1120 | 1120 |
| fallback | 144 | 864 / 672 | 1984 | 1792 |
| delta | 0 | 288 / 288 | 1264 | 1264 |

**Only the normal WSL reader qualifies for the measured-only delta comparison.** There, ordinary and delta met 19/19 including #8 with the same archive. Delta used 576 fewer application bytes (31.3% of 1840). This omits the notification service entirely. There is no two-reader savings claim, no Windows gain under the gate and no demonstrated prediction gain. The floor's smaller count buys no valid decisions. Local synchronization, shared tick numbers, memory overhead, rendering and network framing are outside these application-byte counts.

只有 WSL 正常读者在纯观测服务下可以比较变化触发和普通订阅。该条件下少发 12 份观测副本。它不提供 RDN1 通知或预测服务。**双读者整体未达标。** 第 1160 毫秒后的慢端探针在普通与回退组看到第 11 条，稀疏组的第 8 条已过期并返回空值。第 1560 毫秒后的探针全部为空。查询时清除过期值不等于物理屏幕能在程序挂起时自行清屏。

## Reproduce / 复核

Inspect the archived trials with Python 3.12 without rerunning the workload.

```sh
python -I -B tests/continuous.py evidence/continuous-win.jsonl
python -I -B tests/continuous.py evidence/continuous-wsl.jsonl
```

For a new independent study, use an empty output path and an existing build directory. Windows MinGW adds `-static -lpsapi` after the source and uses an .exe suffix. Linux used Ubuntu under WSL, unprivileged with a separate network namespace. No ROS or hardware required.

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -O1 -ffp-contract=off -Iinclude -pthread tests/continuous.cpp -o build/continuous
./build/continuous check
python3 -I -B tests/continuous.py build/new-trial.jsonl --exe build/continuous
```

[Latest](../include/rove/latest.hpp) is an experimental local mailbox. The producer validates each control stream synchronously outside the two measurement mailboxes. The display threads never receive hints as samples. A pulse only schedules a read. Each slot keeps the most recent decoded observation and can overwrite intermediate pulses. The mailbox checks the age and lease on access. Its owner must call revoke to wake an idle waiter on shutdown. A client retaining a previous copy needs its own redraw timer. No lossless, hard real-time, concurrent control stream, IPC or physical rendering guarantee. No change to the released alpha.5 binaries. Next test a process-local timer against the same dispatch deadlines under a separate preregistration.
