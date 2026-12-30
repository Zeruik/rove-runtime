# Local mean contract v1 / 合成均值契约

[Header](../src/experimental/rove/mean_contract.hpp) · [Executable reference](../tests/mean_contract.cpp) · [Raw rows](../evidence/mean-contract-v1.jsonl)

Source-only, default OFF, base 0284cf1. No new dependency, code generator, solver or external contract tooling. Revert the checkpoint or disable ROVE_CONTRACT_LAB. No changes to installed APIs, ordinary subscriptions, capability matching, result retention or stored formats.

## Run / 复验

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/mean_contract.cpp -o contract.exe
.\contract.exe
```

```sh
cmake -S . -B build/contract-v1/linux -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE=-O2 -DROVE_CONTRACT_LAB=ON -DBUILD_TESTING=ON
cmake --build build/contract-v1/linux --target rove-contract -j1
./build/contract-v1/linux/rove-contract
```

Use the Room fixture in the executable. Select a mean capability, compute one local result through Store, keep the expected version separately from the candidate copy, then call
`rove::contract::v1::inspect(store, directory, reader, claim, tick)`.
It returns a report only. A decision applies to this observation instant. Pass the original request, permit, selected binding and expected ID from trusted local state. Never accept caller-selected limits or a cached report as authorization.

## Checks / 判定

| Axis | Evidence required |
|---|---|
| pre | The requested and submitted contracts must be identical. Only mean 1.0 or 1.1, adapter 1, schema 1, m°C series to m°C scalar. Both source sequences and values must satisfy Scalar<1>. Each capture must precede or equal production, strictly before each upper bound. |
| post | For 64-bit sum S and claimed output m, S − 2m must be zero or a unit remainder of the same sign as S. The exclusive cutoff must equal the earlier input cutoff. Skip this check on invalid inputs. |
| identity | The record and producer must have valid local identities. Compare the expected version, contract, producing attempt, both ordered input snapshots including clocks and sequences, production and expiry ticks and value against the separately read Store copy. |
| eligibility | For current use, read the exact version through the reader permit and recheck Directory.eligible on the selected binding, original request, declared duration, slots, KiB and reserve. An eligible provider with a newer minor does not loosen exact result identity. For historical review require the separate history permission and an actual archived record. No current binding is required for that review. |

Any failed check rejects. With no failures, missing evidence stays unknown. All checks must pass before current or historical is returned. Historical is never upgraded to current. A revoked history permit and an absent archive both yield no witness through Store.history. The wrapper cannot infer which. An absent current record cannot authorize retry. An observation with insufficient budget fails eligibility even if the stored value is correct. This deliberately strict reuse rule checks current declared availability. It neither measures actual capacity nor proves the selected node produced the result.

The trusted serialized caller supplies one monotone synthetic tick. inspect advances the existing clocks and may increment Store read counters. If a tick is missing or rejected, no positive observation is returned. Advancement is sequential, not atomic. If the directory rejects a tick, the store may have advanced already. Resynchronize explicitly before the next check. Inspection never requests, retries or commits work.

中文要点：先看 decision，再按四项检查定位原因。两个输入一增一减时均值仍正确，存档身份不符必须拒绝。缺证据且没有确定冲突时保留未知。已过期或被替代的数据只能通过另行授权的历史入口核对。此处核对的是本地结果副本与同一 Store 中的记录，不能证明真实世界传感值、独立持久见证、发布者身份、回执、资源占用或安全性。

## Counterexample and extent / 反例和范围

First Windows run had 24 named cases. Added a contradictory identity case with expected serial 4, candidate serial 1 and no record 4. The original implementation waited for a witness to compare IDs and left the contradiction unknown. The new test failed at the report comparison (line 115, exit 3). Check known ID contradictions before requiring corroboration. Expected 4 and candidate 4 with missing record 4 remains unknown. The original 24 results were preserved. The evidence retains that earlier run and the regression failure separately.

Windows GCC 16.2 and Linux under WSL GCC 13.3 agreed on 25 cases each. Three current, two historical, fourteen rejected, six unknown. All four checks, Store status and disposition matched separately written explicit conditions using integer division and tuple equality. It shares the real Store and Directory observation code. It is independent as a decision rule only. WSL printed its existing configuration warning.

The additional finite check uses all ordered pairs from {−273150, −3, −2, −1, 0, 1, 2, 3, 100000} m°C with answer offsets {−1, 0, 1}. Of 243 unwitnessed claims, the 81 arithmetically correct ones remain unknown and 162 fail. No claim of general proof, real sensor validity, concurrency coverage or ROS parity.

## Cost / 开销

Six rounds, 8192 calls per mode per round, monotonic elapsed time, alternating full-check order with the observation-only control rotating through the three positions. Same eight claims repeated (two eligible, budget shortage, wrong mean, missing value, missing binding, historical lookup, wrong attempt). Each full path observes the same facts and checks a checksum of all report fields. Observation-only consumes status, presence of eligibility and value, with no claim validation and no use decision. It has fewer responsibilities. Creation of the fixture and printing are excluded.

| Host | Observe only | Explicit checks | Contract | Paired contract minus observe |
|---|---:|---:|---:|---:|
| Windows | 55.29 | 101.97 | 81.60 | +22.99 |
| WSL Linux | 32.59 | 45.20 | 40.43 | +7.63 |

Medians of batch means in ns per call. Last column is the median of six within-round differences. Claim and Report occupied 296 B and 24 B respectively on both builds. The earlier Windows run used two modes and is not pooled. Windows contract batch means ranged from 69.35 to 125.62 ns. Optimizer, tuple construction and host scheduling can affect the comparison.

计时仅覆盖指定的内存检查，未隔离系统负载。完整检查比只读观察多花时间；本次比等职责显式判定用时少，不能推广为契约机制普遍加速。无网络、真实设备、ROS 或托管 CI 新实证。
