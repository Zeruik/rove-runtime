# Derived Result v1 / 派生结果与执行尝试

[Header](../src/experimental/rove/derived_result.hpp) · [Scenario and lazy reference](../tests/derived_result.cpp) · [Observed JSON lines](../evidence/derived-result-v1.jsonl)

Source-only C++17 example based on 8c70620. One local serialized Store, two synthetic temperature sources, two readers, one pending attempt and four retained results. The public runtime, subscription path, capability matcher, graph and installation do not use the experiment. Disable ROVE_RESULT_LAB (default OFF) or revert this commit. There is no migration.

## Replay / 复验

Run from the repository root with a C++17 compiler. No device access, plugins, network or external services.

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/derived_result.cpp -o result.exe
.\result.exe
```

```sh
cmake -S . -B build/result-v1/linux -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE=-O2 -DROVE_RESULT_LAB=ON -DBUILD_TESTING=ON
cmake --build build/result-v1/linux --target rove-result -j1
./build/result-v1/linux/rove-result
```

Expect exit 0, 29 named events, four historical reads, a comparison row and twelve timing batches. The first Windows build exposed an optional-to-bool conversion error in the revocation assertion. The test now checks has_value explicitly. Both final binaries ran. WSL emitted its existing configuration warning.

## Reading the example / 使用顺序

1. Create a Store with a caller-unique nonzero session. Advance a monotone synthetic nanosecond clock explicitly. Ingest two Scalar<1> values in m°C with strictly increasing sequence per fixed slot. Slot identities cannot be rebound in a session. Capture time cannot be in the future. Every accepted input carries an exclusive validity limit.
2. The trusted writer uses configure to give each reader an exact contract, exclusive cutoff and separate history permission. A policy change invalidates the old permit even if the fields repeat. These local IDs assume cooperative callers and provide no authentication.
3. Only request can start work. A hit returns a copy. A miss can yield an Attempt. finish rechecks the owner, dependencies and expiry before computing the integer mean, truncated toward zero. No external result bytes are accepted. Abandon releases the sole slot without a result. A pending attempt needs explicit finish or abandon even after expiry. Never reissue an unknown operation automatically.
4. The immutable retained Record has a session and result serial independent of the attempt serial, exact API, both input snapshots, production tick, earlier of the two source cutoffs and derived value. Validity is evaluated on access. A copy is a point-in-time answer. Call read again before use. Derived values never publish as observations or certify handling.
5. A stale permit is denied and an elapsed reader cutoff returns expired. An absent or foreign version is unknown for an eligible reader. A different contract returns incompatible. Changed inputs supersede old results, taking precedence over input expiry. Only valid reads expose a current value. history requires separate permission and returns a Historical record with its evaluated validity in a distinct History type. At capacity hits still work and new records return full. No silent eviction, background refresh or persistence across processes.

本例只有一个固定纯函数，两个输入位置为同一会话内稳定的来源。两种合约均为 mean 的 1.0 或 1.1、适配器 1、序列到标量、输入输出 schema 1、毫摄氏度。支持的次版本分别保留，接口可向下匹配也不能默认共享结果。每个读者独立检查资格、有效期和历史权限。原始测量由调用方保留，内存中的派生记录只保存计算所依赖的快照。

第一次尝试放弃后没有结果，第二次尝试才产生结果 1。两个读者共享 21500 m°C，到第 6 个时刻 A 的资格过期，B 仍可读。同一输入使用另一合约产生结果 2。第二路数值不变但序号递增，结果 1 立即被替代，仍可按历史身份核对。输入在计算中变化、读者重新授权或输入到期均拒绝原提交。第 4 条记录后继续保留历史，新增记录显式返回 full。已发出的副本不能物理撤回。

## Comparison / 对照

Both modes share the access, attempt, retention and arithmetic code. The reference is an ordinary versioned cache with a two-edge lazy DAG. It compares stored source versions on demand. The candidate records the last retained serial on every accepted source change. All earlier serials are superseded because **every** result depends on **both** slots. This shortcut is invalid for sparse or changing dependency sets. Neither mode scans the archive on updates. Fixed expected outcomes supplement the shared implementation. This is a controlled policy comparison, not independent validation of the common code.

| Main scenario, each host | Lazy cache | Prefix |
|---|---:|---:|
| Calculations / shared hits / history returns | 4 / 3 / 4 | 4 / 3 / 4 |
| Accepted input changes / extra invalidation assignments | 7 / 0 | 7 / 7 |
| Dependency comparisons including finish | 37 | 27 |
| Store bytes including four 160 B records | 1032 | 1032 |

One prefix comparison and one source sequence comparison each count as one check. Equal object sizes include compiler padding. Counts omit access checks, copies and index operations. The timed cycle includes construction, permissions, three input writes, two computations, a hit, a current read, a superseded read and a history lookup. Six alternating batches of 1024 cycles per mode, steady clock, checksum 42255360 each. Table reports median batch mean in ns per cycle and the range. This separate cycle does not include every rejection case.

| Local host | Lazy cache | Prefix |
|---|---:|---:|
| Windows GCC 16.2 | 122.85 (121.58–123.54) | 125.20 (123.05–126.17) |
| WSL Linux GCC 13.3 | 81.02 (80.85–81.31) | 80.68 (80.55–81.27) |

减少比较次数仍有失效写入成本，Windows 略慢，WSL 差距小且区间重叠。未隔离系统负载，编译器可内联和优化。未测真实任务、全进程内存、持久化、网络、分布式共享、ROS 或硬件。没有通用加速结论。
