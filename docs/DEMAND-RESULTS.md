# Demand and reuse · Windows and Debian / 按需计算与复用 · 双平台对照

[Fixed plan / 预先固定方案](https://github.com/Zeruik/rove-runtime/blob/3482c5a7c77308c6ad05422710fc4c67140bfbad/docs/DEMAND-TRIAL.md) · [C++ workload / 负载](../tests/demand_trial.cpp) · [Runner and checks / 执行与检查](../tests/demand_trial.py) · [Windows · 20 runs / 20 份记录](../evidence/demand-trial-win.jsonl) · [Debian · 20 runs / 20 份记录](../evidence/demand-trial-debian.jsonl)

**Keep both implementations experimental.** Under the same requests, the ordinary lazy cache and Rove’s prefix store did exactly the same work at the application level. Neither saved a calculation over the other. Fewer dependency comparisons did not consistently reduce elapsed time.<br>
**两项实现均保留为实验。** 同一组请求下，普通惰性缓存和 Rove 前缀存储向应用提供了相同服务。双方计算次数相同。减少依赖比较并未稳定缩短耗时。

## Correctness first / 先核对正确性

Each cell had 65,536 sessions. Each session supplied five inputs, including four identical right-hand values with increasing sequence numbers. Neither store computed anything without demand. Sparse demand computed once and full demand four times. Adding the second reader produced one or four shared hits respectively without an extra calculation.<br>
每格 65,536 个会话。每个会话输入五条观测，右侧四次同值但序号递增。无需求时均不计算。稀疏请求计算一次，逐窗请求计算四次。增加第二位读者后分别复用一次和四次，没有额外计算。

For each full-pair process, 524,288 requests returned current results. The separate boundary checks observed 524,288 expired reads, 262,144 authorized history reads at expiry and 196,608 refusals of superseded versions. All 20 processes passed the fixed value, identity, permission, supersession and count checks. Expiry checks were additional probes, never credited as timely requests.<br>
逐窗双读时，每进程 524,288 次请求返回当前结果。另行检查得到 524,288 次到期拒绝、262,144 次到期时授权历史读取和 196,608 次旧版本拒绝。20 个进程均通过预定的数值、身份、权限、替代和计数检查。到期检查额外统计，不计入及时交付。

## Windows timing and memory / Windows 时间与内存

Windows x86-64, g++ 16.2.0, C++17, one local thread. The two numbers in each timing cell are rounds 1 and 2. The dependency column counts comparisons per session, lazy then prefix. It excludes the prefix write on each input. The loop includes these writes, grant checks, measurement overhead and correctness checks.<br>
Windows x86-64，g++ 16.2.0，C++17，本机单线程。各时间格依次给出第一轮和第二轮。比较次数按每会话统计，先普通后前缀，不含每次更新时的前缀写入。整循环计时包含这些写入、权限检查、计时与正确性核对。

| Demand / 需求 | Checks / 比较 | Lazy wall ms / 普通耗时 | Prefix wall ms / 前缀耗时 |
|---|---:|---:|---:|
| Idle / 无 | 0 → 0 | 5.93 / 6.36 | 5.95 / 6.37 |
| Sparse / 稀疏单读 | 8 → 5 | 16.61 / 16.06 | 16.86 / 14.60 |
| Sparse pair / 稀疏双读 | 10 → 6 | 29.68 / 23.40 | 24.29 / 24.63 |
| Full / 逐窗单读 | 50 → 29 | 45.44 / 52.35 | 59.38 / 54.64 |
| Full pair / 逐窗双读 | 58 → 33 | 87.82 / 94.22 | 87.38 / 81.53 |

- **Latency / 时延** · Every active cell reported request p50 and p95 of 100 ns. P99 was 100 ns except for the second lazy sparse, sparse-pair and full cells at 200 ns. Idle percentiles are null. These coarse readings cover only request through record return, including finish on a miss. They exclude input ingestion, historical probes and transport.<br>
  有请求时，p50 与 p95 均为 100 纳秒。p99 除普通缓存第二轮稀疏单读、稀疏双读和逐窗单读为 200 纳秒外均为 100 纳秒。无需求记空。读数粒度较粗，只覆盖请求到返回记录，未命中时含计算完成，不含输入、历史检查和传输。
- **CPU / 处理器时间** · Process CPU readings fell on 15.625 ms increments, including zeros for short loops. Full-pair lazy used 62.5 / 93.75 ms and prefix used 78.125 / 93.75 ms. These counters cannot resolve small differences. A zero does not imply free execution.<br>
  进程 CPU 时间呈 15.625 毫秒步进，短循环出现零值。逐窗双读普通路径为 62.5 / 93.75 毫秒，前缀路径为 78.125 / 93.75 毫秒。无法据此分辨微小差异，零值不代表没有成本。
- **Memory / 内存** · Both stores occupy 1,032 bytes each on this build. Process peak working sets sampled before sorting ranged from 9,204 to 9,228 KiB, including a 4 MiB timing array in every process. Peak working set cannot isolate the store.<br>
  本构建中两种存储对象均为 1,032 字节。排序前取得的进程峰值工作集为 9,204 至 9,228 KiB，各进程均含 4 MiB 计时数组。进程峰值无法单独归因于存储对象。

The two full-pair wall times favor the prefix implementation. Both full single-reader times favor the ordinary baseline. The sparse results reverse across rounds. This does not justify a default change, a speed ratio or a ROS comparison. The independent Debian reproduction below preserves this Windows result.<br>
逐窗双读两轮的整循环耗时均以前缀实现较短，逐窗单读则均以普通基线较短。稀疏请求两轮方向相反。证据不足以切换默认策略、宣传加速倍数或对标 ROS。下方独立 Debian 复现保留本次 Windows 结果。

## Independent native Debian reproduction / 独立原生 Debian 复现

The fixed C++ workload at commit `9f83692afc3cffbe72ae0802649eaa99b6dd62b5` was built with native Debian 13 x86-64, GCC 14.2, C++17 and the same optimization and warning flags. An independent local supervisor retained each process's raw output and exit status. All 20 fresh processes (two opposite-order rounds of five paired workloads) passed; the observed semantic counts and dependency comparisons matched the archived Windows rows exactly. The fixed source and header hashes were unchanged. [20 Debian summaries / 20 份 Debian 进程记录](../evidence/demand-trial-debian.jsonl).<br>
固定提交在原生 Debian 13 x86-64、GCC 14.2、C++17 下以相同优化及警告参数实际编译。独立本地监督程序保存各进程原始输出及退出状态。两轮相反顺序、五项成对负载共 20 个独立进程全部通过，语义计数和依赖比较计数与 Windows 存档一致，固定源码及头文件摘要未变。

| Demand / 需求 | Lazy wall ms / 普通耗时 | Prefix wall ms / 前缀耗时 | Checks per session / 每会话比较 |
|---|---:|---:|---:|
| Idle / 无 | 3.108 / 3.175 | 3.199 / 3.368 | 0 → 0 |
| Sparse / 稀疏单读 | 7.317 / 7.658 | 7.437 / 8.666 | 8 → 5 |
| Sparse pair / 稀疏双读 | 10.675 / 10.546 | 10.758 / 11.051 | 10 → 6 |
| Full / 逐窗单读 | 21.999 / 26.447 | 22.564 / 22.733 | 50 → 29 |
| Full pair / 逐窗双读 | 36.194 / 37.007 | 36.410 / 39.125 | 58 → 33 |

Dependency comparisons decrease 37.5–43.1% for non-idle workloads, but the prefix implementation is slower in 9 of 10 paired Linux wall-time comparisons. The comparison count excludes prefix updates. The two implementations both report 1,032-byte stores and an identical 13,500,416-byte process peak; the process peak includes the timing array and startup high-water mark and cannot establish equal algorithm memory. This is two descriptive rounds, not a statistically established performance advantage; Windows and Linux timing are not pooled. The same workload, no repeated trials or tuning, no hardware, ROS transport, or end-to-end scheduling. Keep both experimental.<br>
有需求负载中依赖比较减少 37.5–43.1%，但 Linux 的 10 个成对耗时对比里 9 个前缀实现更慢。比较次数不含前缀更新开销。两者存储对象均为 1,032 字节、进程峰值均为 13,500,416 字节；进程峰值包含计时数组和启动高水位，不能据此断定算法内存相等。仅两轮描述性对照，非统计意义的性能领先；不同平台不合并。未重复选优或调参，未接硬件、ROS 传输或端到端调度。两项均保持实验状态。

Independent capture used the fixed C++ workload directly instead of executing the public Python launcher, because raw output must be retained even on timeout or malformed JSON; exact original workload and original execution order were preserved. No timeout, malformed output, or nonzero exit occurred.<br>
独立验证直接运行固定 C++ 负载，未执行原 Python 启动器，以保证超时或 JSON 异常时的原始输出留存；原负载及执行顺序完全保留。实际无超时、格式错误或非零退出。

## Compare the saved runs / 核对存档

Run `python3 -I -B -S tests/demand_archive.py` from the repository root. On Windows replace `python3` with `py -3`. This [offline check / 离线检查](../tests/demand_archive.py) checks both published files against their fixed digests, workload ID, process order, input-derived checksums, service counts and metric ranges. It does not compile anything or start a benchmark.<br>
从仓库根目录执行上面的命令。Windows 将 `python3` 换成 `py -3`。脚本核对两份公开文件的固定摘要、负载编号、进程顺序、根据输入推算的校验和、服务计数和指标范围，无需编译或重新跑分。

Each cell counts pairs where **prefix was higher / equal / lower** than lazy. Higher elapsed time, CPU time, peak memory or latency is worse. Each platform has ten matched pairs, eight with requests. Idle has no latency sample. This table preserves ties, including the coarse Windows counters.<br>
每格为前缀实现相对普通惰性缓存的**较高 / 相同 / 较低**组数。这些指标均越低越好。每个平台有十组同条件对照，其中八组有请求，空闲没有请求时延。保留全部相同读数，包括 Windows 计时粒度造成的并列。

| Metric / 指标 | Windows | Debian 13 |
|---|---:|---:|
| Loop wall time / 循环耗时 | 6 / 0 / 4 | 9 / 0 / 1 |
| Process CPU time / 进程 CPU 时间 | 1 / 6 / 3 | 9 / 0 / 1 |
| Process peak / 进程内存峰值 | 6 / 1 / 3 | 0 / 10 / 0 |
| Request p50 / 请求中位时延 | 0 / 8 / 0 | 0 / 5 / 3 |
| Request p95 / 请求时延 | 0 / 8 / 0 | 0 / 4 / 4 |
| Request p99 / 请求尾延迟 | 0 / 5 / 3 | 4 / 2 / 2 |

Debian full-pair CPU time was 36.198 / 37.005 ms for lazy and 36.365 / 39.129 ms for prefix. A request can finish quickly while maintaining the store costs more over the loop. Both policies perform the same computations and reuse the same results. The pilot cannot attribute the time difference to any one operation. No default change.<br>
Debian 逐窗双读时，普通路径两轮 CPU 时间为 36.198 / 37.005 毫秒，前缀路径为 36.365 / 39.129 毫秒。单次请求可以很快，整个循环的维护成本仍可能更高。两者计算和复用次数相同，本试验无法把耗时差异归因到某个单独操作。默认策略保持不变。

The independent archive review compared all 20 Debian summaries to the original process outputs and checked zero exit codes, empty error streams, file digests and the unchanged source inputs. The public check works from the two summaries alone. It cannot reconstruct per-request samples or verify a local capture it does not have.<br>
独立复核逐行对照了 Debian 的 20 份进程原始输出，并核对退出码均为 0、标准错误为空、文件摘要及固定源码未变。公开检查器只依赖两份汇总档，无法重建逐次请求数据，也无法核验未随仓库提供的原始采集目录。

## Reproduction / 复现

Use a fresh checkout and trusted compiler. Stop on compile failure. The runner creates the log exclusively and will not overwrite an earlier result. Each process reports one summary. Individual latency samples are held in memory only.<br>
使用全新检出目录和可信编译器。编译失败即停。执行脚本独占新建日志，不覆盖既有结果。每个进程输出一份摘要，单次延迟样本只留在内存。

**Windows PowerShell / Windows 命令行**
```powershell
New-Item -ItemType Directory -Path build/demand-3482c5a -ErrorAction Stop
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/demand_trial.cpp -o build/demand-3482c5a/trial.exe -lpsapi
if ($LASTEXITCODE -eq 0) { py -3 -I -B -S tests/demand_trial.py }
```

**Linux reproduction command / Linux 复现命令**
```sh
mkdir -p build && mkdir build/demand-3482c5a &&
  g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/demand_trial.cpp -o build/demand-3482c5a/trial &&
  python3 -I -B -S tests/demand_trial.py
```

The output stays in `build/demand-3482c5a/trial.jsonl`. Do not pool different platforms or count simulated deadlines as actual scheduling latency.<br>
结果写入上述构建目录。不同平台分开报告，不把仿真期限当作实际调度延迟。
