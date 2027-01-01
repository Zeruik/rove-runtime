# Resource policy v1 / 本地资源观测与决策

[Header](../src/experimental/rove/resource_policy.hpp) · [Synthetic input and checks](../tests/resource_policy.cpp) · [All run records](../evidence/resource-policy-v1.jsonl)

Base 7e42574. This optional C++17 experiment consumes caller-supplied synthetic snapshots. It returns advice only. No background thread, telemetry probe, power setting, allocation, task, device, network or prediction. No new dependencies. Leave ROVE_RESOURCE_LAB off (default) or revert this source checkpoint. No persisted state or migration.

## Draft decision · When to prepare a result / 决策草案 · 何时提前计算

**Start on demand.** A reader often asks for a report total. If a new edition has the same total, the earlier answer still describes the earlier edition. Use ordinary on-demand evaluation as the sole correctness reference. A request for history may name that edition explicitly. A cached answer never becomes a new observation.

**从按需计算开始。** 读者经常查询报表合计。报表换版后，即使总数相同，旧答案仍属于旧版。正确性只以普通按需计算为准。查历史时可以明确指定旧版，缓存结果不能充当新观测。

**Available today.** [RDN1](RFC-004.md) budgets notification bytes. [Result reuse](DERIVED-RESULT.md) and the resource advice above are separate experiments. A display hint grants no computing budget. The following decision rules propose how to connect them. They add no runtime setting.

**现有边界。** [RDN1](RFC-004.md) 限制通知字节数。[结果复用](DERIVED-RESULT.md) 与本页的资源建议是独立实验。显示提示不授予计算预算。以下为衔接规则草案，未新增运行时开关。

1. **May we prepare?** Keep speculation off by default. Only consider disposable, side-effect-free work. Use history visible before the decision. Decline if demand evidence, supply, source, freshness or a credible cost ceiling is unknown. Protect foreground capacity and reserve the upper cost bound from the remainder. A good past hit rate cannot guarantee the next request.<br>
   **能否提前计算？** 默认关闭推测。只考虑可丢弃、无副作用的计算。只用决策前已可见的历史。需求依据、供电、来源、时效或可信成本上限不明时不提前计算。先保护前台容量，再从余量中按上限预留。历史命中率不能保证下一次需求。
2. **What was spent?** Charge each completed increment once. On withdrawal or cancellation, stop at a defined boundary and release only the unused reservation. Keep uncertain charges unresolved. Never infer completion from a debit or automatically retry an unknown operation.<br>
   **实际花了多少？** 每个已完成增量只扣一次。授权撤回或取消时在约定边界停止，只释放未用预留。支出不明时保留未知。扣账不能证明任务完成，未知操作不自动重试。
3. **May we serve it?** On a real request, recheck reader permission, generation, operation, contract revision, input identity and content, result origin and exclusive expiry. Discard a mismatch. Compute on demand from eligible inputs or report unavailable. Without a request, deliver nothing.<br>
   **能否交付？** 实际请求到达后，重新核对读取权限、代际、操作、契约版本、输入身份与内容、结果来源及有效期。到期即失效。不匹配就丢弃，用合格输入按需计算，否则明确不可用。没有请求就不交付。

### How to decide whether it helps / 怎样判断是否值得

Preparing a single-use answer can move work before a request. A miss adds work. A future resource node should show supply, estimated runtime and thermal headroom with units, source, sample time, expiry and uncertainty. Keep goals separate. For latency, compare request-to-visible P95/P99 under an energy cap. For energy, compare measured joules for the whole workload under the same latency target. Operation counts cannot establish watts or battery life.

提前准备一次性答案能把工作移到请求前，猜错则增加工作。未来的资源节点应展示供电、预计续航和热余量，并注明单位、来源、采样时刻、有效期和不确定性。低延迟目标在能耗上限内比较请求到可见的 P95/P99。节能目标在相同延迟要求下比较整段负载的实测焦耳数。操作次数推不出瓦数或续航。

Compare on-demand execution, a versioned shared cache and optional preparation on the same held-out requests, including multiple readers and periods without demand. Match outputs, freshness, coverage and retention. Include idle time, checks, memory, discarded work and fallback. Report misses and refusals separately. Leave preparation off without measured benefit for the chosen goal.

用同一批留出请求比较按需计算、带版本的共享缓存和可选预计算，覆盖多读者与无需求时段。结果、鲜度、覆盖率和保留义务须一致。计入空闲期、校验、内存、丢弃和回退，分列未命中与拒绝。所选目标没有实测收益就保持关闭。

## Reproduce / 复验

From the repository root on Windows or Linux under WSL, run one of the following. Each successful binary emits 53 event rows, a summary and 18 batch measurements. Source inputs are in fixture(), including omissions and explicit units.

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/resource_policy.cpp -o resource.exe
.\resource.exe
```

```sh
cmake -S . -B build/resource-v1/linux -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE=-O2 -DROVE_RESOURCE_LAB=ON -DBUILD_TESTING=ON
cmake --build build/resource-v1/linux --target rove-resource -j1
./build/resource-v1/linux/rove-resource
```

## Contract / 规则

Create one rove::resource::v1::Policy(node, session) for a single serialized source. Call update(now_ms, observation) once per new observation, or update(now_ms, std::nullopt) for an explicit outage. Keep the response associated with that input. Replace previous advice on every event, even when unknown. Discard advice at the exclusive until_ms boundary if no next event arrives. No autonomous timer. A new session starts a fresh policy.

| Aspect | Synthetic v1 rule |
|---|---|
| Identity and age | Schema 1, matching nonzero node and session, increasing sequence, nondecreasing receipt and capture clocks in the same simulated ms domain. Capture ≤ receipt < expiry. Maximum lease 1500 ms from capture. A new matching v1 sequence is consumed even on invalid payload. No replay to repair it. |
| Presence | Require known supply, draw in mW, temperature in m°C (−40000 to 125000), headroom in slots and KiB. Battery additionally requires charge in 0–1000 permille and estimated remaining seconds. External supply may omit these two fields. A known zero is distinct from missing. Estimates are supplied synthetic metadata. |
| Default and reserve | Missing or invalid evidence means unknown, zero background, no usable lease. On valid input preserve 2 slots and 128 KiB before any background advice. Report reserve_short if even that is unavailable. Each whole background lane uses one slot and 64 KiB. Never add successive budgets. |
| Close immediately | No spare lane, temperature ≥80000 m°C, draw ≥30000 mW or battery charge ≤200 permille or remaining time ≤600 s. Report the first applicable reason in this order after checking the reserve. |
| Resume | Require temperature ≤70000 m°C, draw ≤22000 mW and, on battery, charge ≥250 permille and remaining time ≥900 s. Require consecutive acceptable samples on the same supply with the previous lease still valid at each receipt. A confirming capture must be ≥1000 ms after the first qualifying receipt. Missing, invalid, skipped or interrupted evidence resets recovery. |
| Hysteresis | While open, values between stop and resume thresholds can stay open. While closed, the same band resets recovery. An open external source allows up to two lanes and a battery up to one. Shrink to measured simulated spare capacity immediately. |

中文使用边界：默认先保护前台。未知、缺测、过期和时钟回退都不给背景预算。供电来源改变后重新累计恢复条件，不能靠重复查询旧数据证明持续恢复。输出只描述当前合成观测能容纳的背景预算上限，由调用方在下一事件或到期时作废。没有实际占用、停止任务或保障前台服务。所有阈值均为对照夹具的假设，不是硬件建议。

## Comparison / 结果

The ordinary fixed policy caps eligible background work at one lane on either supply. The strong reference uses the same two/one ceilings as the candidate and a separate three-phase transition table with an absolute recovery timestamp. Both share envelope validation with the candidate. Hand-set reason and lane expectations check the 53 inputs separately. Shared code limits independence.

Both builds matched the strong reference on every event. Each saw 17 unknown, 24 foreground-only, four single-lane and eight two-lane decisions. The fixed path allowed one lane at the same 12 eligible events. The candidate switched mode 23 times versus 21 fixed, counting from unknown. In particular 255 KiB instead of 256 KiB cut the external ceiling to one lane. That fluctuation adds two transitions with no measured task benefit. No event breached the foreground reserve when issuing background advice.

| Batch means in ns per event, median (min–max) | Fixed | Strong reference | Candidate |
|---|---:|---:|---:|
| Windows GCC 16.2 | 10.97 (10.27–17.75) | 11.93 (10.33–16.85) | 7.54 (7.15–20.06) |
| WSL Linux GCC 13.3 | 8.70 (8.62–9.18) | 5.95 (5.79–6.33) | 5.32 (5.08–5.78) |

Six rotating rounds per implementation, each with 128 fresh policies and 6784 decisions. Steady clock includes construction, validation, transition and checksum, excluding fixture construction and logging. Object sizes were 80 B candidate vs 72 B each reference, 96 B input and 24 B advice. Compilers can optimize this small loop. Host scheduling was uncontrolled. No latency percentiles, RSS, energy or task throughput were measured. WSL reported its existing configuration warning.

首轮 Windows 在 old-capture 断言处停止。夹具将采集时刻改为 1400 ms，却保留到期 3900 ms，2500 ms 租期超出上限。修正为 2900 ms 到期后，2400 ms 收到的旧样本仍需等待，2401 ms 新采集样本才满足恢复条件。另保留 excess-lease 超长租期拒绝。首次失败及其输出前缀单列。新策略增加了 8 B 对象大小和两次切换。模拟场景的较低计时中位数不能推断普遍加速、实际耗电量、续航或节能。
