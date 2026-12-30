# Resource policy v1 / 本地资源观测与决策

[Header](../src/experimental/rove/resource_policy.hpp) · [Synthetic input and checks](../tests/resource_policy.cpp) · [All run records](../evidence/resource-policy-v1.jsonl)

Base 7e42574. This optional C++17 experiment consumes caller-supplied synthetic snapshots. It returns advice only. No background thread, telemetry probe, power setting, allocation, task, device, network or prediction. No new dependencies. Leave ROVE_RESOURCE_LAB off (default) or revert this source checkpoint. No persisted state or migration.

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
