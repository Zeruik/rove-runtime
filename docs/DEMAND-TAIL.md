# Why did the full-pair P99 rise?<br>逐窗双读的请求 P99 为什么升高？

**The cause remains open. Keep the original implementation.** P99 is the latency at or below which 99% of requests finished. Here two simulated readers ask for a result in each of four windows. The [earlier trial / 前次试验](DEMAND-INIT.md) still stands. Skipping a 640-byte initial clear worsened P99 in 8/8 pairs for each cache. In this new, smaller run, the largest differences between identical programs exceeded the size of the old median changes. We cannot isolate that signal on this host.<br>
**原因仍未确定，保留原实现。** P99 指 99% 请求完成所需时间不超过的值。这里每个会话有四个窗口，两位模拟读者每窗都取结果。上次省去 640 字节的预清后，两种缓存各有八对数据，P99 每对都变差。这次独立小试验中，同程序之间的最大波动已超过上次变化的中位数。本机这批数据无法分辨原差异，旧结果照常保留。

[Plan fixed before timing / 计时前固定方案](https://github.com/Zeruik/rove-runtime/blob/05787b2a7bb0df80d74ae26c564f842e812e300e/docs/DEMAND-TAIL-PLAN.md) · [Static failure / 静态失败](../evidence/demand-tail-preflight.json) · [Build and positions / 构建与位置](../evidence/demand-tail-setup.json) · [Clock / 时钟](../evidence/demand-tail-clocks-debian.jsonl) · [Identical pairs / 自对照](../evidence/demand-tail-self-debian.jsonl) · [All new contrasts / 全部对照](../evidence/demand-tail-cells-debian.jsonl)

## 1 · Can we resolve a few nanoseconds? / 能分辨几纳秒吗？

The reference checks both source versions on read (lazy). The other store tracks which prefix of old records has been superseded (prefix). We paired consecutive runs of the **same executable** twice for each history layout. The table groups the two clear pairs first, then the two write-first pairs. These absolute maxima describe this small sample. They are not confidence limits.<br>
普通惰性缓存读取时核对两个来源版本。前缀缓存跟踪已被替代的历史记录范围。两种初始化布局各用**同一可执行文件**连续配对两次。下表先列两对预清，再列两对首写。最大绝对差只描述这个小样本，不能当成置信界限。

| Cache / 缓存 | Earlier median Δ / 旧配对中位差 ns | Self Δ / 同程序差 ns | Max abs / 最大绝对差 ns | Old scale / 旧量级 |
|---|---:|---|---:|---|
| Lazy / 普通 | +4.5 | +5, +1, +1, −5 | 5 | Unresolved / 无法分辨 |
| Prefix / 前缀 | +3 | −2, 0, +4, +2 | 4 | Unresolved / 无法分辨 |

The monotonic clock advertised 1 ns resolution. Across four batches of 524,288 consecutive empty pairs the shortest positive reading was 16 ns. No interval was zero. This describes an empty interval. It cannot tell us the smallest detectable difference between two distributions.<br>
单调时钟的标称分辨率为 1 纳秒。连续四批空计时，每批 524,288 对。最短正值为 16 纳秒，没有零值。空区间的观测耗时不能直接当作两个分布所需的最小差值。

| Batch / 批次 | Empty p50 / p95 / p99 ns · 空计时 | Max ns / 最大值 |
|---|---|---:|
| 1 | 20 / 22 / 23 | 130,632 |
| 2 | 20 / 21 / 22 | 167,800 |
| 3 | 19 / 21 / 22 | 480,815 |
| 4 | 19 / 21 / 22 | 81,617 |

## 2 · Change placement only / 只改变指令位置

The original two executables were reproduced byte for byte on native Debian 13 x86-64 with g++ 14.2.0-19, GNU binutils 2.44 and C++17 at `-O2`. The first link attempt failed before timing. A 64-byte alignment turned the requested 32 and 48 byte shifts into **0 and 64**. We kept this failure, corrected the placement of test objects, and checked code contents, relocations and final call offsets before freezing the protocol. No shipped binary was edited.<br>
在原生 Debian 13 x86-64 上沿用上述工具和参数，逐字节复现了两份旧可执行程序。首次链接在计时前失败，64 字节对齐把原定的 32 和 48 字节位移变成 **0 和 64**。保留失败记录后，只修正实验目标文件的放置方式，核对代码段、重定位及最终调用位置后固定方案。未编辑已发布程序。

For each cache, C links the same compiled work as A at a different position. D does the same for B. The table shows the first of seven clock call offsets relative to the image, in hex. A and D match at **all seven sites**. C is exactly 64 bytes after B at all seven. Equal offsets do not imply every surrounding instruction or helper has the same address or timing.<br>
每种缓存内，C 和 A 使用相同的编译指令，D 和 B 也一样，仅改变放置位置。下表列出七个时钟调用点中第一个相对映像起点的十六进制偏移。A 与 D 的**全部七处**均一致。C 的七处均比 B 后移 64 字节。位置匹配无法保证所有相邻指令或辅助函数的地址与耗时一致。

| Arm / 组 | History / 历史 | Lazy / 普通 | Prefix / 前缀 |
|---|---|---|---|
| A | Original clear / 原预清 | 3b79 | 4b29 |
| B | Original write-first / 原首写 | 3b69 | 4b09 |
| C | Moved clear / 移位预清 | 3ba9 | 4b49 |
| D | Moved write-first / 移位首写 | 3b79 | 4b29 |

**P99 differences in ns.** B−A is the original contrast in this run. D−A and B−C match the positions exactly or modulo 64. C−A and D−B move code within each design. D−C reverses the two positions modulo 64. Each cell lists rounds 1–4. A positive value means the left arm took longer.<br>
**P99 配对差值，单位纳秒。** B−A 是本轮的原布局对照。D−A 完全匹配位置，B−C 按 64 取余匹配。C−A 与 D−B 分别只对同一实现移位。D−C 将两个位置按 64 取余对调。每格按第一至第四轮排列，正值代表左侧更慢。

| Pair / 组 | Lazy / 普通 | Median / 中位 | Prefix / 前缀 | Median / 中位 |
|---|---|---:|---|---:|
| B−A | 0 / +2 / +1 / +2 | +1.5 | -1 / +6 / +4 / +2 | +3 |
| D−A | -2 / +2 / 0 / +2 | +1 | -2 / +2 / +2 / +2 | +2 |
| B−C | -9 / +2 / +2 / 0 | +1 | +1 / +7 / +3 / +4 | +3.5 |
| C−A | +9 / 0 / -1 / +2 | +1 | -2 / -1 / +1 / -2 | -1.5 |
| D−B | -2 / 0 / -1 / 0 | -0.5 | -1 / -4 / -2 / 0 | -1.5 |
| D−C | -11 / +2 / +1 / 0 | +0.5 | 0 / +3 / +1 / +4 | +2 |

**0 of 12 contrasts** passed the fixed screen. For example, B−C for prefix was positive in all four rounds, yet its +3.5 ns median was below the 4 ns self-difference. A single −11 ns or +9 ns comparison also cannot settle the cause. None of this establishes equality.<br>
**12 组对照均未达到预设的分辨条件。** 例如前缀缓存的 B−C 四轮都为正，但 +3.5 纳秒的中位差仍低于 4 纳秒的自身波动。单轮的 −11 或 +9 纳秒同样不足以确定原因。也不能据此判定两者持平。

## 3 · Cost of the timer path / 计时路径成本

E and F keep A and B's work but return a constant at each inner clock call. Their raw zero ranks are placeholders and never enter a latency comparison. The loop still writes the 4 MiB vector, reads real outer clocks and performs all service checks. For each round subtract the two **whole-loop** times and divide by 524,288 requests. The median uses unrounded pairs.<br>
E、F 保留 A、B 的工作量，请求内部的时钟调用返回常量。原始零值是占位，绝不计入请求时延。仍写满 4 MiB 数组，用真实外围时钟，执行全部服务检查。每轮用**整循环**时间相减，再除以 524,288 次请求。中位数按未舍入的配对值计算。

| Cache / 缓存 | Pair / 组 | Counter / 计量 | Four rounds / 四轮 ns | Median / 中位 ns |
|---|---|---|---|---:|
| Lazy / 普通 | A−E | Wall / 耗时 | 58.14 / 56.16 / 70.28 / 83.97 | 64.21 |
| Lazy / 普通 | A−E | CPU | 57.88 / 56.16 / 70.23 / 83.96 | 64.05 |
| Lazy / 普通 | B−F | Wall / 耗时 | 85.86 / 82.94 / 67.78 / 80.77 | 81.86 |
| Lazy / 普通 | B−F | CPU | 85.86 / 82.93 / 67.68 / 80.74 | 81.83 |
| Prefix / 前缀 | A−E | Wall / 耗时 | 42.74 / 50.16 / 76.92 / 195.98 | 63.54 |
| Prefix / 前缀 | A−E | CPU | 42.72 / 50.13 / 76.89 / 195.96 | 63.51 |
| Prefix / 前缀 | B−F | Wall / 耗时 | 42.02 / 45.17 / 71.26 / 57.83 | 51.50 |
| Prefix / 前缀 | B−F | CPU | 41.98 / 45.16 / 71.25 / 57.81 | 51.48 |

Every timed loop cost more than its constant-clock partner. The difference includes two calls per request, the path to the clock, interactions with other work and differences between fresh processes. Constant controls also ran at the ends of each block. **Do not subtract these values from P99.** The largest wall difference was 195.98 ns per request. In that prefix pair A took 127.534 ms and E took 24.784 ms, yet A's request P99 was 51 ns. The outer loop also includes input updates, history and expiry checks, and it counts extreme stalls beyond the 99th percentile. Their individual contributions are unknown.<br>
所有真实计时的整循环都比各自的常量对照更耗时。差值包含每请求两次调用、时钟读取路径、与其他工作的相互影响及独立进程间的差异。常量对照还固定在每组的首尾。**不能把这些数值从 P99 中扣掉。** 最大的耗时差值为每请求 195.98 纳秒。该轮前缀缓存 A 用时 127.534 毫秒，E 用时 24.784 毫秒，A 的请求 P99 为 51 纳秒。整循环还包括输入更新、历史和到期检查，以及第 99 百分位以上的极慢请求。各项贡献尚未分离。

## 4 · Service and raw costs / 服务与原始成本

All 64 workload processes exited 0 with empty stderr. The 16 self-checks and 48 diagnostics ran one at a time on allowed virtual CPU 0. Each warmed 128 sessions before measuring 65,536. Of the 33,554,432 service requests, 25,165,824 had real request clocks. All 8,388,608 constant-clock requests count toward service only. The previous 160 runs were read from disk, never added to these counts or repeated.<br>
64 个工作负载进程全部退出码为 0，标准错误为空。16 个自对照与 48 个诊断进程在允许的虚拟 CPU 0 上串行运行。每进程预热 128 个会话后测量 65,536 个。共服务 33,554,432 个请求，其中 25,165,824 个使用真实请求时钟，其余 8,388,608 个仅统计服务量。上轮 160 个进程仅读取存档，未补跑或合并计数。

| Per measured process / 每个进程的测量段 | Count / 数量 |
|---|---:|
| Explicit requests / 显式请求 | 524,288 |
| Computes and shared hits, each / 计算与复用命中各 | 262,144 |
| Expiry refusals / 到期拒读 | 524,288 |
| Authorized history at expiry / 到期时获准查历史 | 262,144 |
| Prior-version refusals / 旧版本拒绝 | 196,608 |
| Dependency checks, lazy / prefix · 依赖检查，普通 / 前缀 | 3,801,088 / 2,162,688 |
| Sum of returned m°C / 请求返回毫摄氏度数值之和 | 11,284,641,040 |
| Input / retained / all returned typed bytes · 输入 / 留存 / 全部返回对象字节 | 10,485,760 / 41,943,040 / 199,229,440 |

The same [volume convention / 体积口径](DEMAND-INIT-PLAN.md) counts five inputs, four retained results and nineteen returned records per session. It excludes status envelopes. These are logical typed bytes. No network or memory-bus traffic was measured. Each store stayed at 1,032 bytes. Peak resident size as reported by the child was 14,938,112 bytes throughout calibration and 15,200,256 throughout diagnostics. It includes process startup and the timing buffer, so it cannot isolate the store.<br>
沿用原口径，每会话五条输入、四条留存、十九条返回记录。按类型统计逻辑体积，不含状态外壳，未测网络或内存总线流量。存储对象保持 1,032 字节。子进程报告的峰值驻留内存在自对照中均为 14,938,112 字节，诊断中均为 15,200,256 字节。峰值包含启动和计时缓冲，无法单独衡量存储对象。

<details>
<summary>All 16 identical-program checks in execution order / 16 次自对照，按执行顺序</summary>

| Cache / 缓存 | Block / 组 | Arm / 方案 | p50 / p95 / p99 ns | Wall / 耗时 ms | CPU ms |
|---|---:|---|---|---:|---:|
| lazy | 1 | A | 37 / 46 / 51 | 38.379 | 38.385 |
| lazy | 1 | A | 38 / 51 / 56 | 41.900 | 41.896 |
| lazy | 1 | B | 38 / 49 / 55 | 38.435 | 38.433 |
| lazy | 1 | B | 37 / 48 / 56 | 37.592 | 37.590 |
| prefix | 1 | A | 41 / 51 / 52 | 40.424 | 40.421 |
| prefix | 1 | A | 39 / 48 / 50 | 42.053 | 42.052 |
| prefix | 1 | B | 38 / 46 / 51 | 35.387 | 35.384 |
| prefix | 1 | B | 40 / 49 / 55 | 47.294 | 47.294 |
| prefix | 2 | B | 37 / 49 / 57 | 44.806 | 44.811 |
| prefix | 2 | B | 38 / 48 / 59 | 40.048 | 40.039 |
| prefix | 2 | A | 39 / 48 / 50 | 37.868 | 37.866 |
| prefix | 2 | A | 38 / 49 / 50 | 38.491 | 38.489 |
| lazy | 2 | B | 37 / 47 / 55 | 35.127 | 35.122 |
| lazy | 2 | B | 39 / 49 / 50 | 38.506 | 38.509 |
| lazy | 2 | A | 38 / 46 / 50 | 39.762 | 39.759 |
| lazy | 2 | A | 38 / 49 / 51 | 40.713 | 40.711 |

</details>

<details>
<summary>All 24 lazy diagnostics / 普通缓存全部 24 次诊断</summary>

| Round / 轮 | Arm / 方案 | p50 / p95 / p99 ns | Wall / 耗时 ms | CPU ms |
|---:|---|---|---:|---:|
| 1 | E | — | 30.030 | 30.090 |
| 1 | A | 37 / 46 / 51 | 60.510 | 60.434 |
| 1 | B | 38 / 49 / 51 | 59.964 | 59.971 |
| 1 | D | 37 / 45 / 49 | 34.489 | 34.492 |
| 1 | C | 45 / 58 / 60 | 45.623 | 45.628 |
| 1 | F | — | 14.949 | 14.955 |
| 2 | F | — | 12.740 | 12.747 |
| 2 | B | 37 / 48 / 53 | 56.225 | 56.226 |
| 2 | C | 37 / 49 / 51 | 57.079 | 57.084 |
| 2 | A | 38 / 49 / 51 | 58.843 | 58.848 |
| 2 | D | 37 / 49 / 53 | 58.472 | 58.456 |
| 2 | E | — | 29.399 | 29.405 |
| 3 | F | — | 21.618 | 21.672 |
| 3 | C | 39 / 52 / 53 | 80.156 | 80.149 |
| 3 | D | 38 / 50 / 54 | 60.288 | 60.293 |
| 3 | B | 37 / 49 / 55 | 57.153 | 57.158 |
| 3 | A | 37 / 51 / 54 | 62.102 | 62.089 |
| 3 | E | — | 25.256 | 25.269 |
| 4 | E | — | 27.306 | 27.319 |
| 4 | D | 38 / 50 / 54 | 63.467 | 63.472 |
| 4 | A | 38 / 49 / 52 | 71.330 | 71.336 |
| 4 | C | 41 / 52 / 54 | 60.268 | 60.273 |
| 4 | B | 38 / 49 / 54 | 68.908 | 68.904 |
| 4 | F | — | 26.560 | 26.575 |

</details>

<details>
<summary>All 24 prefix diagnostics / 前缀缓存全部 24 次诊断</summary>

| Round / 轮 | Arm / 方案 | p50 / p95 / p99 ns | Wall / 耗时 ms | CPU ms |
|---:|---|---|---:|---:|
| 1 | E | — | 17.981 | 17.992 |
| 1 | A | 43 / 50 / 52 | 40.390 | 40.387 |
| 1 | B | 38 / 48 / 51 | 37.277 | 37.266 |
| 1 | D | 38 / 48 / 50 | 36.500 | 36.505 |
| 1 | C | 38 / 48 / 50 | 35.700 | 35.697 |
| 1 | F | — | 15.247 | 15.259 |
| 2 | F | — | 13.639 | 13.645 |
| 2 | B | 38 / 51 / 56 | 37.323 | 37.321 |
| 2 | C | 37 / 47 / 49 | 39.014 | 39.010 |
| 2 | A | 38 / 47 / 50 | 41.514 | 41.513 |
| 2 | D | 40 / 50 / 52 | 39.357 | 39.354 |
| 2 | E | — | 15.214 | 15.228 |
| 3 | F | — | 26.523 | 26.535 |
| 3 | C | 38 / 48 / 50 | 57.884 | 57.881 |
| 3 | D | 39 / 49 / 51 | 66.439 | 66.446 |
| 3 | B | 39 / 50 / 53 | 63.886 | 63.892 |
| 3 | A | 37 / 47 / 49 | 64.147 | 64.143 |
| 3 | E | — | 23.816 | 23.830 |
| 4 | E | — | 24.784 | 24.796 |
| 4 | D | 37 / 49 / 53 | 96.680 | 96.637 |
| 4 | A | 38 / 49 / 51 | 127.534 | 127.537 |
| 4 | C | 38 / 48 / 49 | 61.039 | 61.044 |
| 4 | B | 39 / 49 / 53 | 57.959 | 57.964 |
| 4 | F | — | 27.641 | 27.656 |

</details>

## 5 · Verify offline / 离线复验

From the repository root, use a trusted Python 3.10+ interpreter with its standard library. This path does **not** compile or benchmark. The [reader / 复核器](../tests/demand_tail_review.py) reconstructs schedule, work, positions, thresholds and all paired differences. Expect `old_scale_resolved` and `position_screen` both false for both policies. The [guard checks / 边界检查](../tests/demand_tail_guards.py) reject 15 faulty records or sets and test three artificial decision boundaries in memory. Those checks test software logic only.<br>
在仓库根目录使用可信的 Python 3.10 或更高版本与标准库。下列步骤**不编译、不跑分**。复核器重建顺序、服务量、位置、门槛及全部配对差值。两种策略的旧量级可辨与布局解释两项都应为假。边界检查在内存中拒绝 15 种错误，并以三组人工数据核对判定逻辑。这些人工数据不代表测量能力。

```sh
python3 -I -B -S tools/verify.py
python3 -I -B -S tests/demand_tail_review.py
python3 -I -B -S tests/demand_tail_guards.py
```

**Optional new experiment.** Use a fresh private checkout and the matching preinstalled native toolchain, including g++, GNU ld, objdump, objcopy and taskset. Run the [driver / 试验程序](../tests/demand_tail.py) and [C++ controls / C++ 对照](../tests/demand_tail_controls.cpp) only on a matching Linux x86-64 system. The exact prior executable hashes are mandatory. Check that the build folder `build/demand-tail-phase-4ac28c0` is absent. Run one step at a time. Inspect setup and self-check output before proceeding. A different compiler, linker, or installation can block the trial. Stop on any error and preserve the output. Do not replace slow readings.<br>
**可选新试验。** 使用独立的干净源码目录和与上述环境一致的预装工具链。仅在匹配的 Linux x86-64 环境运行，要求复现原二进制哈希。开始前确认上述构建目录不存在。逐条执行，检查构建信息及自身波动后再继续。编译器、链接器或安装环境不同都可能阻止试验。遇错保留输出并停止，不替换慢值。

```sh
python3 -I -B -S tests/demand_tail.py prepare
python3 -I -B -S tests/demand_tail.py calibrate
python3 -I -B -S tests/demand_tail.py measure
python3 -I -B -S tests/demand_tail_review.py --local
```

**Next decision.** Before another optimization, first demonstrate a tighter identical-program spread with independent measurements on a stable host. Keep the same service and report all trials. No tuning, default change, release, Windows or WSL run, ROS comparison or physical timing claim follows from this diagnostic. Prediction stays off.<br>
**下一步。** 先在稳定环境用独立数据证明同程序波动足够小，再考虑优化。保持服务量并报告所有轮次。本轮不调参、不切默认、不发版，未复测 Windows、WSL 或 ROS，不涉及物理时限。预测保持关闭。
