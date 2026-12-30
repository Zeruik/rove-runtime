# Demand and reuse · fixed pilot / 按需计算与复用试验方案

**Question / 问题** · With the same lazy sharing and retention obligations, does tracking a superseded prefix cost less than checking two source versions on read? This is a store-level diagnostic. It excludes ROS, transport, rendering, persistence, resource discovery, the capability directory and external execution.

在相同的按需共享、历史保留义务下，比较标记已失效结果前缀和读取时逐个检查两个输入版本的成本。仅测内存结果存储，不含 ROS、传输、渲染、持久化、资源发现、能力目录及外部执行。

## Freeze before running / 运行前固定

Use the unchanged [derived result store / 派生结果存储](../src/experimental/rove/derived_result.hpp). The strong ordinary reference uses the same Bank with a two-edge lazy version comparison, as in the [earlier experiment / 既往实验](DERIVED-RESULT.md). Both compute the same integer mean on explicit demand, reuse exact matches, retain four results, enforce reader grants and check validity on use. Only dependency invalidation varies. An eager or per-reader computation count is never a performance baseline.

复用现有存储。强普通基线与实验实现共用同一 Bank，分别在读取时逐条比序号或在更新时标记失效前缀。双方按需计算相同整数均值、共享完全匹配的结果、保留四条记录，核对读者权限与有效期。唯一替换项是依赖失效方式。不以每条更新或每位读者单独重算充当性能基线。

Each session has four windows starting at simulated 0, 10, 20 and 30 ms. Ingest a left reading once, valid until 50 ms. The right source advances every window with the **same value** but a new sequence and expires at +6 ms. Keep both grants on every window. A expires at +4 ms. B has history access until +9 ms. A prior result must be superseded immediately after a later input, and still reviewable by B. No missing result may be synthesized. A current read never launches work.

每个会话四窗，仿真起点为 0、10、20、30 毫秒。左侧仅输入一次，有效到 50 毫秒。右侧每窗同值换序号，窗内第 6 毫秒到期。每窗都配置两位读者。A 第 4 毫秒授权到期，B 可查看历史至第 9 毫秒。新输入使前一结果立即被替代，B 仍可按历史查看。缺失结果不能伪造，查询不触发计算。

| Profile / 情景 | Windows requested / 请求窗口 | Readers / 请求者 | Computations / 计算 | Hits / 复用 |
|---|---|---|---:|---:|
| idle / 无需求 | none / 无 | none / 无 | 0 | 0 |
| sparse / 稀疏 | last / 末窗 | A | 1 | 0 |
| sparse-pair / 稀疏双读 | last / 末窗 | A+B | 1 | 1 |
| full / 逐窗 | all / 全部 | A | 4 | 0 |
| full-pair / 逐窗双读 | all / 全部 | A+B | 4 | 4 |

Request at +1 ms. For every computed result, require A expired and B current at +4 ms, B expired but history readable at +6 ms, and no history for A. The independent counts and expected integer values are acceptance criteria. Fail on any discrepancy and preserve the failed output. No retry, no tuning.

在窗内第 1 毫秒发起请求。对每份计算结果，第 4 毫秒必须为 A 到期、B 当前可用，第 6 毫秒必须为 B 当前不可用、历史可读。A 始终不能查历史。逐项核对计数与预期整数值，偏差即停并保留失败，不重试或调参。

## Measurement / 计量

One C++17 optimized binary, one thread, one fresh process per cell. Two paired rounds in opposite mode order. Each cell warms 128 sessions and measures 65,536 more. The same preallocated latency buffer is touched for every cell. Use a monotonic clock for every explicit request through the returned usable record, including finish on a miss. Report nearest-rank p50/p95/p99 in ns, null for idle. Report whole-loop elapsed time, process user plus kernel CPU time, peak process resident bytes and store size. Allocation, warm-up and sorting are outside the loop timer. Peak memory includes startup and the measurement buffer. Keep zero times and clock quantization. Do not infer statistical significance, hard deadlines or net gain from two rounds. This measures a finite synthetic workload, not every application.

同一 C++17 优化二进制，单线程，每格独立进程，两轮颠倒顺序。每格预热 128 会话，实测 65,536 会话，预分配且触及同样的延迟缓存。用单调时钟从每次显式请求计到取得可用记录，未命中时含完成计算。按最近秩报告纳秒 p50/p95/p99，无需求记空。另计整循环耗时、进程用户态与内核态 CPU 合计、进程峰值驻留字节和存储对象大小。分配、预热和排序不计入循环，峰值内存含启动和测量缓存。保留零值与时钟量化，两轮不能推断显著性、硬期限或整体收益。
