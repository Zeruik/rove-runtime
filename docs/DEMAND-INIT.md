# Should each session clear every history slot?<br>每个会话都需要预清全部历史槽位吗？

**Keep the current implementation.** Only 3 of 10 comparisons qualified. The candidate helped idle sessions on this host. With both readers requesting every window, its request p99 was higher in all eight rounds under **both** dependency policies. The checked-in header and ordinary subscription path are unchanged.<br>
**保留原实现。** 十格仅三格通过。候选在这台主机的空闲场景有改善。两位读者每窗都请求时，两种依赖策略下的请求 p99 都连续八轮变差。仓库头文件与普通订阅路径未改。

[Fixed plan / 预先固定方案](https://github.com/Zeruik/rove-runtime/blob/260d6de6bfb51d7879a63264fabda54f22b1da70/docs/DEMAND-INIT-PLAN.md) · [Diagnostic / 剖析](../evidence/demand-hotspots-debian.jsonl) · [Builds / 构建记录](../evidence/demand-init-setup.json) · [Regressions / 回归输出](../evidence/demand-init-regression.jsonl) · [160 process records / 160 份进程记录](../evidence/demand-init-debian.jsonl)

## 1 · What changed / 唯一改动

The [existing store / 原存储](../src/experimental/rove/derived_result.hpp) retains four immutable records. Starting a session initializes all four, even if nobody asks for a result. The [test driver / 试验入口](../tests/demand_init.py) creates two private include directories. In one it copies the source byte for byte. In the other it removes only the braces in `std::array<Record,4> archive{};`. Unused slots then have uninitialized fields. The store must assign a complete record before raising its readable count. Both builds return owned values and enforce the same access, supersession and expiry rules.<br>
原存储保留四条不可变记录。即使没有人请求结果，开始会话时也会初始化全部槽位。试验在两个独立的头文件目录中构建。第一份逐字节复制原文件，第二份只移除上面声明中的空花括号。候选未写槽位中的字段未初始化，必须先完整写入记录，再提高可读数量。两种构建均按值返回，授权、替代和到期规则相同。

Only these isolated binaries use the candidate. Do not serialize a bank's raw memory or expose spare slots. Reusing storage does not erase prior bytes. There is no claim about confidential data handling, concurrency or hard real time.<br>
候选仅限独立试验程序。禁止把存储对象的原始内存直接序列化或向调用者暴露空闲槽位。复用存储不会擦掉以前的字节。本试验不能证明机密数据处理、并发或硬实时能力。

## 2 · Locate the cost / 定位开销

[Phase probe / 分阶段程序](../tests/demand_hotspots.cpp) · 16 interleaved stores, 128 warm-up sessions and 16,384 measured sessions per cell. Each number is total stage time divided by the number of stage invocations, in ns. Timers surround batches. The empty timer is shown without subtracting it. Dashes mean no such request.<br>
每批交错处理 16 个存储，每格预热 128 个会话，实测 16,384 个。下表以阶段总时间除以阶段调用数，单位为纳秒。时钟包围整批，列出空计时成本但不扣除。横线表示没有此类请求。

| Stage / 阶段 | Lazy idle / 普通闲 | Prefix idle / 前缀闲 | Lazy full-pair / 普通双读 | Prefix full-pair / 前缀双读 |
|---|---:|---:|---:|---:|
| Empty / 空计时 | 3.7 | 1.3 | 1.2 | 1.2 |
| Construct / 构造 | 59.4 | 80.4 | 92.9 | 39.8 |
| Input update / 单次输入 | 12.0 | 4.3 | 6.5 | 2.2 |
| Grant both / 两人授权 | 36.6 | 12.9 | 6.8 | 6.5 |
| Prior history and stale refusal / 旧历史与拒绝 | — | — | 52.5 | 25.7 |
| First request / 首次请求 | — | — | 46.1 | 36.9 |
| Commit / 完成写入 | — | — | 52.2 | 31.9 |
| Shared hit / 复用命中 | — | — | 52.8 | 32.7 |
| Grant boundary / 授权边界 | — | — | 46.3 | 21.5 |
| Expiry check / 到期检查 | — | — | 9.4 | 6.0 |
| History permissions / 历史权限 | — | — | 37.4 | 23.8 |
| Indexed scalar control / 索引取标量对照 | — | — | 1.7 | 1.7 |
| Indexed record copy control / 索引复制整条对照 | — | — | 34.4 | 3.3 |

- **Allocation and locking / 分配与锁** · Calibrated direct calls to scalar new, array new and pthread mutex lock were all zero inside the measured stages. Linked wrappers do not count inlined operations, other allocators or calls internal to shared libraries. The original latency buffer is allocated before its loop.<br>
  经校准的三类直接调用在受测循环内均为零。链接插桩不计内联操作、其他分配器或共享库内部调用。原负载在循环前分配计时缓冲。
- **Index and copy / 索引与复制** · The contract lookup indexes two serials. A readable record uses a checked serial minus one. Both controls read an already materialized history object by index. Writing a scalar and writing 160 bytes are controls, not isolated cache lookup measurements. Wide differences even on the copy control rule out attributing these times to an invalidation algorithm.<br>
  契约按两个序号槽直接索引，记录按校验后的序号减一取值。两个对照都从已有历史对象中按下标读取，分别写标量和 160 字节整条记录，未单独测出缓存查找耗时。复制对照本身波动很大，不能把这些时间归因于失效算法。
- **Initialization / 初始化** · GCC 14.2 emitted a clear of 80 eight-byte words for the archive in both original traces. That clear disappears in both candidate traces. The measured executables' text sizes were 21,477 and 21,445 bytes. Generated instruction layout also changes. This identifies a common write cost, not the cause of every timing difference.<br>
  GCC 14.2 在两种原始路径中都生成了清零 80 个八字节字的操作，在两种候选路径中均消失。两个正式测量程序的代码段分别为 21,477 和 21,445 字节，指令布局也有变化。这定位了共同的写入成本，未证明它是全部时差的原因。

## 3 · Equal service / 先核对服务

The uninstrumented [workload / 正式负载](../tests/demand_trial.cpp) used native Debian 13 x86-64, g++ 14.2.0, C++17, -O2, one child process at a time on the same allowed virtual CPU. All 160 children exited 0 with empty stderr. Each warmed 128 sessions and measured 65,536. The five profiles and eight balanced rounds give 40 processes per configuration. Timing covers the whole loop, including correctness checks. The request clock spans request through a usable record, including finish on a miss. It excludes ingestion, separate grant and history probes, and transport.<br>
未插桩的正式负载使用原生 Debian 13 x86-64、g++ 14.2.0、C++17 和 -O2。子进程串行运行在同一允许的虚拟 CPU 上。160 个进程退出码均为 0，标准错误为空。每进程预热 128 个会话、实测 65,536 个。五种情景、八轮平衡顺序，每配置 40 个进程。整循环含正确性检查。请求计时从请求到取得可用记录，未命中时包含完成计算，不含输入、独立授权与历史探针或传输。

| Per configuration / 每配置 | All four / 四者一致 |
|---|---:|
| Sessions / 会话 | 2,621,440 |
| Requested records / 请求返回 | 7,864,320 |
| Calculations / 计算 | 5,242,880 |
| Shared hits / 复用命中 | 2,621,440 |
| Expired reads / 到期拒绝 | 10,485,760 |
| History reads at expiry / 到期时读历史 | 5,242,880 |
| Superseded refusals / 被替代后拒绝 | 3,145,728 |
| Sum of returned m°C / 请求结果毫摄氏度数值和 | 169,269,615,600 |

Each store remained 1,032 bytes. Per configuration, five 32-byte inputs per session represent 419,430,400 bytes. Retained records represent 838,860,800 bytes. The 21,495,808 logical record returns including live probes and authorized history represent 3,439,329,280 bytes at 160 bytes each. These separate counts exclude status envelopes and are neither measured copies nor wire bytes. Lazy made 66,060,288 dependency checks and prefix 38,273,024 with either layout. This count excludes prefix writes. History never counts as a current delivery.<br>
两种布局存储对象均为 1,032 字节。按每配置、每会话五个 32 字节输入计算，输入对象体积共 419,430,400 字节。留存记录体积为 838,860,800 字节。含当前值探针及获准历史在内，共返回 21,495,808 条逻辑记录，按每条 160 字节计 3,439,329,280 字节。各项分开计算，不含状态外壳，不能当成实测复制量或网络字节。两种布局下普通缓存均检查依赖 66,060,288 次，前缀缓存均为 38,273,024 次，未计前缀写入。历史不计入当前交付。

## 4 · Decision / 判定

A and B are lazy with clearing and write-first, respectively. C and D are prefix with the same two layouts. AB means B relative to A, CD means D relative to C. The cells show **median within-round percentage changes**, with counts of strictly lower rounds out of eight in parentheses. Negative is lower. Idle percentiles are undefined. Profiles range from no requests through last-window single and double reads to all-window single and double reads.<br>
A、B 是普通惰性缓存的预清和首写布局，C、D 是前缀缓存的预清和首写布局。AB 表示 B 相对 A，CD 表示 D 相对 C。表中为**同轮配对百分比变化的中位数**，括号内是八轮中严格下降次数，负值表示降低。空闲无请求时延。情景依次为无请求、末窗单读或双读、逐窗单读或双读。

| Pair / 配置 | Wall % / 耗时 | CPU % / 处理器时间 | Request % / 请求 p50 / p95 / p99 | Gate / 门槛 |
|---|---:|---:|---:|---|
| AB · idle | -18.43 (7) | -18.35 (7) | — / — / — | Pass / 通过 |
| AB · sparse | -16.24 (8) | -16.17 (8) | -2.53 / -6.36 / -10.96 | Pass / 通过 |
| AB · sparse-pair | -10.15 (6) | -10.16 (6) | -1.35 / -1.19 / -5.77 | Fail / 未过 |
| AB · full | -4.67 (7) | -4.66 (7) | -3.22 / -1.92 / -4.02 | Fail / 未过 |
| AB · full-pair | +5.16 (3) | +5.36 (3) | +2.67 / +5.10 / +8.82 | Fail / 未过 |
| CD · idle | -20.27 (8) | -20.26 (8) | — / — / — | Pass / 通过 |
| CD · sparse | -7.94 (6) | -8.00 (6) | -1.25 / +1.11 / -1.89 | Fail / 未过 |
| CD · sparse-pair | -10.50 (6) | -9.26 (6) | +2.70 / +1.06 / +1.96 | Fail / 未过 |
| CD · full | -5.63 (5) | -5.41 (5) | -2.33 / -5.74 / -1.61 | Fail / 未过 |
| CD · full-pair | -6.43 (5) | -6.44 (5) | 0.00 / 0.00 / +6.06 | Fail / 未过 |

The plan required at least 5% lower median wall and CPU costs with seven or more lower rounds for **each** metric. Median paired peak memory and all applicable latency changes must be nonpositive. Only idle under both policies and lazy sparse qualified. Process peak changes had a zero median for every group. The two observed peaks were 12,189,696 and 12,451,840 bytes, including startup and a 4 MiB timing buffer. These peaks cannot isolate a 1,032-byte store.<br>
固定标准要求耗时和 CPU 时间的配对中位变化都至少降低 5%，且两项各至少七轮下降。进程峰值与适用的各时延分位数配对中位变化都不能上升。仅两种策略的空闲格和普通缓存稀疏单读通过。各格进程峰值配对变化中位数均为零。实测两个峰值为 12,189,696 和 12,451,840 字节，含启动高水位和 4 MiB 计时缓冲，无法单独辨别 1,032 字节存储对象的成本。

For full-pair, median process p99 was **51 → 58 ns** for lazy and **50 → 53 ns** for prefix. The ratios of these medians differ from the median of eight paired ratios. At round 6, lazy full-pair wall time rose from 45.186 to 93.044 ms. CPU rose from 41.233 to 93.035 ms. We kept the observation. Its cause is unknown. Virtual CPU load, frequency and cache state were not isolated.<br>
逐窗双读时，八轮进程 p99 的中位值在普通缓存中为 **51 → 58 纳秒**，在前缀缓存中为 **50 → 53 纳秒**。两个中位值之比与上表八个配对比值的中位数不同。第六轮普通缓存逐窗双读耗时从 45.186 增至 93.044 毫秒，CPU 时间从 41.233 增至 93.035 毫秒。保留该反例，原因未知。虚拟 CPU 负载、频率与缓存状态未隔离。

<details>
<summary>Paired minimum and maximum changes / 配对变化的最小值和最大值</summary>

| Pair / 配置 | Wall % / 耗时 | CPU % / 处理器时间 | Request p99 % / 请求尾延迟 |
|---|---:|---:|---:|
| AB · idle | -39.83 … +7.17 | -39.60 … +7.22 | — |
| AB · sparse | -26.84 … -10.10 | -26.81 … -9.92 | -28.57 … +7.69 |
| AB · sparse-pair | -23.23 … +5.72 | -23.22 … +5.70 | -17.54 … +10.87 |
| AB · full | -22.20 … +8.98 | -22.19 … +9.09 | -17.91 … +6.90 |
| AB · full-pair | -4.32 … +105.91 | -4.32 … +125.63 | +5.88 … +28.30 |
| CD · idle | -28.95 … -9.58 | -25.92 … -9.74 | — |
| CD · sparse | -17.81 … +23.66 | -17.82 … +23.48 | -17.74 … +11.54 |
| CD · sparse-pair | -34.45 … +9.76 | -23.18 … +9.83 | -14.04 … +30.43 |
| CD · full | -30.05 … +54.04 | -30.05 … +54.04 | -13.85 … +10.53 |
| CD · full-pair | -23.14 … +10.74 | -23.15 … +10.73 | +1.92 … +9.26 |

</details>

### Compare policies fairly / 同布局对比策略

Compare prefix with lazy under **the same initialization**. Values are matched median percentage changes in wall / CPU / request p99. For example, D beat B on full-pair in the paired medians but lost on sparse-pair. This comparison cannot make the D versus C tail regression disappear. The [earlier Windows and Linux pilot / 先前双平台试验](DEMAND-RESULTS.md) remains separate.<br>
前缀与普通缓存必须采用**同一初始化方式**。每格为整循环耗时、CPU 时间、请求 p99 三项配对变化中位数，单位为百分比。D 相对 B 在逐窗双读的三项中位数更低，在稀疏双读则更高。这项对照无法抵消 D 相对 C 的尾延迟退步。前次双平台试验独立保留。

| Demand / 需求 | AC · Clear / 预清 | BD · Write-first / 首写 |
|---|---:|---:|
| idle | +3.54 / +3.10 / — | +7.07 / +7.25 / — |
| sparse | -1.42 / -1.42 / +0.96 | +9.62 / +9.70 / +23.90 |
| sparse-pair | +0.59 / -2.29 / -1.26 | +2.23 / +2.23 / +7.34 |
| full | -2.13 / -2.12 / +0.85 | +4.06 / +4.04 / +0.85 |
| full-pair | -5.16 / -4.96 / -3.85 | -6.40 / -6.40 / -8.64 |

## 5 · Try it locally / 本机复验

**Read the evidence first.** From the repository root, Python 3.10+ with the standard library can check the published records offline. This does not run the workload. The [reviewer / 独立检查器](../tests/demand_init_review.py) rebuilds the order and expected service counts independently of the runner. Each reported array contains the minimum, median, maximum percentage change and count of lower pairs. The last line should show `qualifying_cells=3` and `review_default=false` for this archive.<br>
**先只读核验。** 在仓库根目录用 Python 3.10 或更新版本的标准库检查公开存档，无需重新跑分。检查器独立重建次序和预期服务计数。每个数组依次列出最小、中位、最大百分比变化和下降次数。本次存档最后一行应显示三格达标，不进入默认策略评审。

```sh
python3 -I -B -S tools/verify.py
python3 -I -B -S tests/demand_init_review.py
```

**Optional local experiment.** Use only a clean, trusted checkout in a private directory with preinstalled Linux x86-64 tools matching this trial. The developer needs g++ with UBSan, GNU ld, taskset and Python. No ROS or installation step. The [slot guard / 槽位核验](../tests/demand_slots.cpp) reuses storage over 64 sessions per layout, verifying 256 complete commits and 1,856 pairs of refused current and historical reads from unwritten or out-of-range slots. Only the guard uses UBSan and library assertions. It does not detect every uninitialized read. The old result scenario, 243-case contract exercise and eight-line [native lesson / 原生第一课](FIRST-RESULT.md) matched across layouts, excluding auxiliary test timings.<br>
**可选本机试验。** 在独立私有目录使用受信的干净源码和已安装的同类 Linux x86-64 工具。需要带 UBSan 的 g++、GNU ld、taskset 和 Python，无需 ROS 或安装步骤。每种布局用同一存储连续建立 64 个会话，核验 256 次完整提交和 1,856 组未写入或越界位置的当前与历史拒绝。仅槽位核验使用 UBSan 和标准库断言，无法检测所有未初始化读取。除辅助计时外，两版的旧结果场景、243 个契约检查和八行原生第一课输出一致。

First profile the unchanged header. This separate probe requires GNU/Linux x86-64 linker wrapping. Keep the four JSON lines. It has no direct pass threshold for speed.<br>
先剖析未修改的头文件。这一独立探针需要 GNU/Linux x86-64 的链接包装功能。保存四行 JSON，它们不能直接判定性能通过。

```sh
mkdir -p build && mkdir build/result-profile &&
  g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental \
    tests/demand_hotspots.cpp -Wl,--wrap=_Znwm,--wrap=_Znam,--wrap=pthread_mutex_lock \
    -pthread -o build/result-profile/probe &&
  build/result-profile/probe > build/result-profile/probe.jsonl
```

Run the next commands separately. Stop on any failure. Read `build/demand-init-4ec77c2/setup.json` before starting the measurement. Use only the binaries you just built. The driver refuses an existing output directory on preparation and an existing timing log on measurement. It preserves failed output. It does not start another trial automatically.<br>
下面命令逐条执行。失败即停。测量前检查上述构建目录中的 `setup.json`，只运行自己刚编译的程序。准备时若目录已存在，或测量时发现已有计时记录，程序会停止。失败输出保留，不会自动启动下一轮。

```sh
python3 -I -B -S tests/demand_init.py prepare
python3 -I -B -S tests/demand_init.py measure
python3 -I -B -S tests/demand_init_review.py --local
```

For rollback, leave the build directory and use the original headers. No system settings, SDK assets, package versions or subscriptions change. The experiment has no ROS transport, external devices, predictions or physical timing target. Windows, WSL and hosted CI were not exercised in this stage. A future investigation would need independent evidence on code layout and clock overhead before attributing the tail changes. Keep the default unchanged.<br>
回退时不用该构建目录，直接使用原头文件。系统设置、SDK 资产、版本和订阅方式均未改动。试验不含 ROS 传输、外接设备、预测或物理时限。本阶段未复测 Windows、WSL 或托管 CI。后续须独立核对指令布局与时钟开销，才能判断尾延迟变化原因。保留默认路径。
