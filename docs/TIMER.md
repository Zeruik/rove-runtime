# N5 · Local producer waits / 生产者局部等待实验

[Plan fixed at 76ef332](TIMER-PLAN.md) · [Windows raw data](../evidence/n5-win.jsonl) · [Ubuntu under WSL](../evidence/n5-wsl.jsonl) · [Independent recount](../tests/timer_review.py) · [N4](CONTINUOUS.md)

**Windows normal reader met the directional improvement rule. Both-reader service failed.** Each arm has 12 fresh processes × 19 scored slots per reader. Timing starts at scheduled synthetic capture, including any delay before data generation. The workload is ordinary delivery only. Prediction is off. No timer policy was enabled in the released runtime.

**Windows 正常端**的合格次数从 181/228 升至 228/228，按原计划判定改善。WSL 两种等待均为 228/228。慢端每轮暂停时都错过第 8 条突变。恢复当前温度不等于恢复错过的事件。两端合计字节不变，无预测、压缩或传输节省结论。旧版 [2.25°C 显示错误和 2°C 推测误差](DISPLAY-ACCEPTANCE.md)与 [N4 提前唤醒](CONTINUOUS-ABORT.md)均保留。

## What changed / 对照

A uses the C++17 steady-clock sleep-until loop and checks for an early wake. B replaces only the producer's wait in the [same executable](../tests/continuous.cpp). The reference clock and the stalled reader's wait stay the same. [LocalWait](../src/local_wait.hpp) owns one unnamed handle on Windows. It requests the high-resolution option and rounds a negative relative delay up to the next 100 ns in magnitude. Linux uses a relative CLOCK_MONOTONIC interval. Interruptions recheck the original steady-clock deadline. Native failures select ordinary sleep and report fallback. No global timer resolution change, priority change or busy polling. A forced unavailable backend passed on both platforms. No timed run fell back.

References: [CreateWaitableTimerExW](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createwaitabletimerexw), [SetWaitableTimer](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-setwaitabletimer), [clock_nanosleep](https://man7.org/linux/man-pages/man2/clock_nanosleep.2.html). Availability, resolution and scheduling are different questions. Windows support for the high-resolution flag begins with Windows 10 version 1803. Older versions were not tested.

## Normal reader / 正常订阅者

| Platform | Arm | Valid / 228 | Complete / 12 | Late dispatch | Missed #8 | CPU ms total | Peak MiB | Wall s total |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Windows | A | 181 | 0 | 47 | 5 | 0 | 4.156 | 24.091 |
| Windows | B | 228 | 12 | 0 | 0 | 31.25 | 4.152 | 24.009 |
| WSL | A | 228 | 12 | 0 | 0 | 36.219 | 3.875 | 24.002 |
| WSL | B | 228 | 12 | 0 | 0 | 37.453 | 3.875 | 24.002 |

Per-process CPU accounting was too coarse on Windows to estimate this small cost. Zero recorded ticks do not establish zero cost. Peak is the largest process working set or RSS. Wall time includes the scheduled two-second timeline per process. All normal late reads were already past the deadline at dispatch. This comparison supports the local intervention on this host. It cannot attribute N4 to a unique kernel, hardware or load cause.

**Pooled p50 / p95 / p99 in ms**, nearest rank. Generation slip includes all 240 captures. Dispatch slip uses each reader's own dispatch time relative to the +8 ms earliest visibility. Handoff starts at dispatch, not capture. Locked read and return use the scheduled capture origin. The stricter return-time score was identical for all arms and readers. No stale returned value was found.

| Platform | Arm | Generation slip | Dispatch slip | Handoff | Locked read | Return |
|---|---|---|---|---|---|---|
| Windows | A | 7.525 / 15.418 / 23.954 | 7.172 / 14.142 / 19.126 | 0.024 / 0.363 / 1.183 | 15.206 / 22.321 / 27.150 | 15.207 / 22.321 / 27.151 |
| Windows | B | 0.526 / 2.777 / 6.110 | 0.539 / 3.551 / 6.653 | 0.030 / 0.247 / 0.716 | 8.585 / 11.693 / 15.380 | 8.585 / 11.693 / 15.380 |
| WSL | A | 0.141 / 0.277 / 0.325 | 0.139 / 0.263 / 0.302 | 0.067 / 0.141 / 0.251 | 8.211 / 8.369 / 8.463 | 8.212 / 8.370 / 8.464 |
| WSL | B | 0.152 / 0.283 / 0.355 | 0.131 / 0.248 / 0.286 | 0.072 / 0.138 / 0.189 | 8.204 / 8.356 / 8.455 | 8.205 / 8.361 / 8.456 |

### Paired inference / 成对差异

Windows changes in qualified slots per 19, in pair order, were **+4, +6, +1, +4, +4, +4, +3, +5, +6, +4, +3, +3**. Median +4 with sign interval [+3,+5]. AB and BA subgroup medians +3.5 and +4. WSL had twelve zeros, interval [0,0], both subgroup medians zero. Exploratory median changes in within-trial normal p95 were −12.103 ms [−15.346,−8.741] and −0.026 ms [−0.110,+0.024] respectively. With 19 callbacks a trial's nearest-rank p95 is its maximum. It differs from the pooled p95 above.

The interval uses ordered differences 3–10 of 12. Nominal coverage is 1 − 2 × (1 + 12 + 66) / 4096 ≈ 96.14% for independent continuous pairs sharing a median. Ties can make it conservative. The same laptop and fixed alternating order can induce dependence or periodic load bias. Treat bounds as descriptive under those conditions. No claims about other machines, physical rendering, hard real time, network IPC or ROS performance.

## Stalled reader / 慢订阅者

Each row includes 48 overwritten opportunities (#7–10 in every trial), 12 missed critical steps and 12 empty #16 reads after expiry. No #8 miss was made good retroactively. No recovery was missing. Quantiles include late and empty callbacks, with missing opportunities scored as failures outside the quantiles. First fresh return and first timely return are relative to actual wake. The first fresh value can be a queued, late #11. First timely recovery requires #12 or later. No interval from this table measures a physical display.

| Host | Arm | Valid / 228 | #17 correct on time / 12 | Dispatch slip ms | Locked read ms | Wake slip ms | First fresh µs | First timely ms |
|---|---|---:|---:|---|---|---|---|---|
| Windows | A | 124 | 9 | 7.189 / 14.156 / 19.137 | 15.606 / 64.499 / 80.846 | 9.692 / 21.502 / 21.502 | 0.400 / 5.300 / 5.300 | 46.363 / 145.407 / 145.407 |
| Windows | B | 156 | 12 | 0.562 / 3.685 / 7.362 | 8.610 / 63.590 / 76.886 | 7.388 / 19.636 / 19.636 | 0.500 / 1.000 / 1.000 | 40.663 / 48.170 / 48.170 |
| WSL | A | 156 | 12 | 0.168 / 0.305 / 0.360 | 8.223 / 60.121 / 60.239 | 0.132 / 0.284 / 0.284 | 0.359 / 2.532 / 2.532 | 48.052 / 48.311 / 48.311 |
| WSL | B | 156 | 12 | 0.161 / 0.297 / 0.348 | 8.217 / 60.145 / 60.322 | 0.163 / 0.328 / 0.328 | 0.683 / 4.902 / 4.902 | 48.044 / 48.151 / 48.151 |

每轮 976 字节 RVR1 实测档案、864 字节正常端副本、672 字节慢端副本，控制、提示、回退数据均为零。总计 **2512 B**。所有覆盖的副本照计。所有归档摘要相同。模拟失联与暂停指向不同问题。读者恢复后能看到当前值，却不能从单槽邮箱推断曾发生的关键变化。下一步可验证带独立授权、有限容量和缺口标记的历史补读，不能将补读取作当时及时交付。见 [RFC 005 草案](RFC-005.md)。

## Audit and reproduce / 复核与复现

The first analysis attributed slow dispatch slip to the fast start. Static review caught this before reporting. Offline rescoring uses separate starts, counts capture #20 and flags a #6 return too late for a real stall. All 48 injections were effective. No workload rerun. [Scorer](../tests/timer_pair.py) reports all paired differences and recovery observations. The independent check recalculates scores, rejects altered chronology, stale and corrupt data, and tests fallback, missed injection and a trial with no callbacks.

```sh
python -I -B tests/timer_review.py
python -I -B tests/timer_pair.py evidence/n5-win.jsonl
python -I -B tests/timer_pair.py evidence/n5-wsl.jsonl
```

For a separate study only, build in an existing build directory. Windows MinGW used the same flags with -static and -lpsapi and an .exe suffix. Linux ran without external networking as an unprivileged user under WSL. One output per OS, exclusive creation.

```sh
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror -O1 -ffp-contract=off -Iinclude -pthread tests/continuous.cpp -o build/timer
./build/timer check
python3 -I -B tests/timer_pair.py build/new-timer.jsonl --exe build/timer
```

Raw columns are nanoseconds relative to trial origin. schedule = [capture target, earliest dispatch, slow dispatch]. source = [generation, fast dispatch]. decisions = [locked read, measurement sequence, Celsius]. returned records post-lock time. Zero denotes a missing event or value, interpreted using its sequence. Closing records the producer's revocation start. No display is scheduled for #20.
