# Full-pair P99 diagnostic / 逐窗双读 P99 诊断方案

**Freeze before timing / 计时前固定** · [Source / 源码 4ac28c0](https://github.com/Zeruik/rove-runtime/tree/4ac28c078b1237266d31302de829c7e3525d5016) · [Original observations / 原记录](../evidence/demand-init-debian.jsonl) · [Original verdict / 原判定](DEMAND-INIT.md)

The median of the eight within-round write-first minus clear P99 differences was +4.5 ns for lazy and +3 ns for prefix. In the archived binaries all seven request clock call sites moved earlier by 16 and 32 bytes respectively. We ask if a fresh native Debian run can distinguish these magnitudes from self-variation, how moving code alone changes the measured tail, and how much whole-loop cost comes with reading the clock. No default, promotion or speed decision is available in this diagnostic.<br>
原八轮首写减预清的配对 P99 差值中位数，普通缓存为 +4.5 纳秒，前缀缓存为 +3 纳秒。原二进制中七处请求时钟调用分别前移 16 和 32 字节。先检查本次 Debian 环境能否从自身波动中分辨这两个量级，再看改变代码位置对尾延迟的影响，并估计计时读取带来的整轮成本。诊断不用于切换默认、推广候选或宣传提速。

## 1 · Hold service fixed / 同等服务

Use only the [original full-pair workload / 原逐窗双读负载](../tests/demand_trial.cpp) with the [same rules / 相同规则](DEMAND-TRIAL.md). One fresh serial process per cell, on the first CPU allowed to this process. Same compiler and optimized flags, 128 warm-up sessions, 65,536 measured sessions, five inputs, four windows and eight requests per session, 4 MiB timing vector. Keep the integer mean, both grants, history, expiry, prior-version refusal, checks, output counts and checksum. Real request times use the same start, finish and nearest ranks. Preserve every observed tail and resource cost. No networks, hardware, scheduling changes or ROS.<br>
每格一个独立进程，串行使用允许列表的首个 CPU。编译器和优化参数沿用原版。预热 128 个会话，实测 65,536 个，每会话五条输入、四窗、八次请求，计时数组 4 MiB。整数均值、两人授权、历史、到期、旧版本拒读、核对、计数和校验和不变。真实请求沿用原起止点和最近秩，保留全部尾值及资源成本。不涉及联网、硬件、系统调度设置或 ROS。

## 2 · Static controls / 静态对照

Let k = 16 bytes for lazy, 32 for prefix. A and B must reproduce the archived executable hashes. For C and D, link unused aligned C++ functions **before a copy with identical compiled instructions** and verify the actual displacement at all seven sites. Compare code offsets in the image. A and D match exactly, B and C match modulo 64. The linker can also shift nearby helper functions. Do not infer a particular cache or branch mechanism.<br>
令普通缓存 k 为 16 字节，前缀缓存为 32 字节。A、B 必须逐字节复现原可执行文件。C、D 在编译指令完全相同的目标文件副本之前链接未调用的对齐函数，核验全部七个调用位置的实际位移。按映像内偏移，A 与 D 完全相同，B 与 C 按 64 取余相同。相邻辅助函数也可能移动，不能推断具体缓存或分支机制。

| Arm / 组 | History / 历史 | Displacement / 位移 | Inner clock / 请求时钟 |
|---|---|---:|---|
| A | Clear / 预清 | 0 | Original / 原时钟 |
| B | Write-first / 首写 | 0 | Original / 原时钟 |
| C | Clear / 预清 | 64−k | Original / 原时钟 |
| D | Write-first / 首写 | k | Original / 原时钟 |
| E | Clear / 预清 | 0 | Constant / 常量 |
| F | Write-first / 首写 | 0 | Constant / 常量 |

For E and F only, direct the two inner clock reads to a constant time point in a separate translation unit. Require matching compiled hot instructions and relocation targets after normalizing just this callee, and equal call offsets to A and B respectively. Check again that outside elapsed and CPU clocks stay real. Keep the vector writes and original raw zeros. They are sentinels, **ineligible for any latency comparison**. Report only (A−E) and (B−F) whole-loop wall and CPU deltas per request for this cost. These include call routing and interactions. Never subtract a clock percentile from a service percentile.<br>
仅 E、F 将请求内的两次时钟读取改指独立编译的常量时点。只归一该被调函数后，编译的热段指令与重定位目标必须相同。调用位置须各自与 A、B 一致，外围耗时及 CPU 计时仍用真实时钟。保留计时数组写入和原始零值。零值为占位，**无资格进入任何延迟比较**。仅按每次请求报告 A−E 和 B−F 整轮耗时及 CPU 差值，包含调用路径和相互影响。绝不从服务分位数扣除时钟分位数。

## 3 · Order and interpretation / 顺序与解读

1. One empty steady-clock probe warms 1,024 pairs and captures four consecutive batches of 524,288 pairs. Report nominal resolution, zeros, minimum positive, p50/p95/p99 and maximum. This characterizes the instrument only. Then run two blocks of identical executable pairs. Block 1 visits lazy then prefix, AABB per policy. Block 2 visits prefix then lazy, BBAA per policy. For each policy take the **maximum absolute P99 difference** within its four equal pairs as the observed self-variation floor. Require nominal resolution and floor each strictly below the old effect for that policy to discuss a difference of that size. A failure marks it unresolved. The small descriptive controls below still measure instrument cost and the possibility of larger effects.<br>
   空计时预热 1,024 对，随后连续四批，每批 524,288 对。记录标称分辨率、零值数、最小正值、p50/p95/p99 及最大值。再做两组同程序自身对照，第一组普通后前缀，各 AABB，第二组前缀后普通，各 BBAA。每种策略以四对相同程序的 P99 差值绝对值最大值作为本次自身波动界线。仅标称分辨率和波动两者均严格低于旧差值，才讨论该量级的变化。否则标记无法分辨，仍用下列小规模描述性对照测计时成本和更大效应。
2. Four rounds, both policies per round, lazy first on odd rounds. Use EABDCF, FBCADE, FCDBAE, EDACBF. Each timed arm occupies each of the four middle positions once. E and F swap ends. Describe every raw record, including negative outcomes. For each policy report the four paired differences and their median in ns for B−A, D−A, B−C, C−A, D−B and D−C. Report wall, CPU, peak memory, p50/p95/p99. Use the same denominators for both layouts.<br>
   四轮，每轮两种策略，奇数轮普通在先。按上列次序，每个真实计时组轮流占据中间四个位置，E、F 交换首尾。保留全部原始记录和不利结果。按策略列出上述六项 P99 配对差值及中位数，单位纳秒。保留整轮耗时、CPU、内存峰值和各延迟分位数。两种布局的分母一致。
3. A contrast is distinguishable in this limited screen only when **all four** differences have the same nonzero sign and its absolute median exceeds both the self-variation floor and the nominal clock resolution. To support a position explanation for the previous direction, also require a resolved old scale, positive B−A, positive C−A and negative D−B passing this screen, and smaller absolute matched medians (D−A and B−C) than B−A. Otherwise leave that attribution open. Even agreement would not prove causation. No repeated sampling, outlier removal, fitted threshold or alternative optimization in this protocol.<br>
   只有四轮同号且均非零、差值中位数的绝对值同时超过自身波动和标称分辨率，才记为这次小样本能分辨。若要支持位置因素解释上次方向，还需旧量级可辨，B−A、C−A 为正且 D−B 为负并分别通过上述条件，且两组位置匹配后的差值中位数绝对值均小于 B−A。否则归因仍未知。即使符合也不能证明因果。不补跑、不剔除异常值、不按结果调门槛或另选优化。
4. At most 16 self-checks + 48 diagnostic processes, excluding the empty probe and static builds. Save the first failure and stop on invalid setup, wrong identity, changed work, stderr, timeout (30 s per measured child) or nonzero exit. Keep earlier data and implementation unchanged. No substitution of historical data for this run.<br>
   除空计时和静态构建外，最多 16 个自身对照进程和 48 个诊断进程。准备不符、身份错配、服务量改变、标准错误、超时（每个测量子进程 30 秒）或非零退出，保留现场并停止。原数据和实现不动，不用历史记录填本轮空白。

## Preflight correction before timing / 计时前的静态修正

[First setup failure / 首次构建失败](../evidence/demand-tail-preflight.json) · The original object has a 64-byte .text alignment. Linking the initial pads moved the clear sites by 0 and 64 bytes instead of 32 and 48. Setup stopped. No clock probe or timed cell ran. On this x86-64 build only, align the first unused function to 64 bytes and use GNU objcopy on a **private relocatable object copy** to request 16-byte .text alignment for C and D. Require equal section contents and unchanged relocation records before linking, then check each final offset. Never change any runtime executable. The timing plan, displacements, service and rejection rules above remain fixed.<br>
原目标文件的 .text 按 64 字节对齐。首次预清组的期望位移为 32 和 48 字节，实际为 0 和 64，故在准备阶段停止。未运行时钟探针或计时格。仅在此 x86-64 构建中将首个空函数对齐到 64 字节，再在 **C、D 的独立可重定位目标文件副本**上用 GNU objcopy 设置 .text 按 16 字节对齐。要求链接前代码段内容和重定位表不变，链接后核对每一处实际偏移。不改任何运行时可执行文件。以上计时方案、目标位移、服务和判定规则维持原定值。
