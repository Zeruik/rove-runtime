# Capability selection v1 / 本地能力选择

[Header](../src/experimental/rove/capability.hpp) · [Executable and reference](../tests/capability.cpp) · [Raw JSON lines](../evidence/capability-v1.jsonl)

This C++17 source experiment selects an explicitly declared local capability. It starts no service, reserves no resources and runs no task. Ordinary subscriptions and the [composite graph](COMPOSITE.md) have no dependency on it. The default build omits the experiment. Turn ROVE_CAPABILITY_LAB off or revert this checkpoint to remove it. No stored data change.

在仓库根目录编译。Windows 用下方第一组，Linux 可用第二组。成功退出时检查 30 条逐例结果、组合读数和全部 18 批耗时。平台标签来自合成声明，与运行测试的宿主无关。

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/capability.cpp -o room.exe
.\room.exe
```

```sh
cmake -S . -B build/cap-v1/linux -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE=-O2 -DROVE_CAPABILITY_LAB=ON -DBUILD_TESTING=ON
cmake --build build/cap-v1/linux --target rove-capability -j1
./build/cap-v1/linux/rove-capability
```

## Using the declaration / 声明与选择

The following uses the same contract as the room fixture. Callers own the session, clock and source association.

```cpp
#include <rove/capability.hpp>
int main() {
    using namespace rove::capability::v1;
    Directory index(81);
    Port t{Shape::scalar,Unit::milli_c,1};
    Contract api{Function::read,1,2,1,t,t};
    Node n{2,environment|teaching,portable|offline,Platform::linux,
           rove::State::active,100,{2,96},{1,32}};
    n.offers[0] = Capability{7,api,{1,64},5,true};
    if (index.replace(2,0,n) != Change::ok) return 1;
    Request q{api,environment,offline,Platform::any,{1,64},90};
    auto m=index.select(q);
    if (!m.binding || !index.eligible(*m.binding,q)) return 2;
    if (index.replace(2,m.binding->revision,std::nullopt) != Change::ok) return 3;
    return index.eligible(*m.binding,q) ? 4 : 0;
}
```

| Check | Rule |
|---|---|
| Node | One serialized directory with caller-unique nonzero session, node IDs 1–8, three optional offers each. A nonzero capability ID is local to its node. Copy describe data before mutation. |
| Contract | read maps a scalar to a scalar. mean describes a series to scalar reduction only. Require all requested domain and trait bits and a matching platform unless any. Labels are filters only. |
| Version | Same function, major and adapter version. Offered minor must meet the requested minimum by declaration. Require identical input and output shapes, schema versions and units on their respective ports. No implicit unit conversion, negotiation over a wire or inferred backward compatibility. |
| Availability | A local permission flag defaults to false. Only active nodes qualify. configured and paused remain inspectable. Withdraw closed nodes with replace and an empty optional. No authentication or lifecycle transition engine. |
| Time and cost | Advance the monotonic synthetic nanosecond clock explicitly. Estimated finish must precede both declaration expiry and request deadline. Check declared slots and KiB against both request budget and available capacity after reserves. These are estimates, with no promise of admission. |
| Selection | Choose the lowest declared duration, then node ID, then offer ID. If no candidate qualifies, report the furthest stage reached by a single offer in Reason order. Invalid requests and elapsed request deadlines short-circuit. |
| Updates | Compare the expected revision before atomic whole-node replacement in a single event loop. Retain revision on withdrawal. Even an identical replacement invalidates old bindings. Another node changing does not invalidate this selection. eligible checks the original choice against a supplied request without reranking. It assigns no operation ID and proves no execution or delivery. |

调用方需同时检查能力绑定、原请求、来源和组合视图。成员编号相同不能证明跨会话身份。示例 consume 在同一合成会话内显式对应两个来源，读到 21341 m°C 与 56890 m%RH。撤销温度声明后拒绝沿用绑定，普通测量仍可读。重新登记后显式重新选择，温度更新至 21500 m°C 时绑定仍合格，但旧组合视图失效。示例没有自动重试或后台修改任务。不同时间域、未知来源、并发占用和跨进程恢复均未验证。

## Evidence / 实测边界

Base 83c7ff9. Windows GCC 16.2 and Linux under WSL GCC 13.3. A separate map registry filters valid declarations stage by stage and ranks surviving offers. It shares public records and fixture inputs, without calling the candidate matcher. Both agreed with expected outcomes on 30 selections per host, 10 matched and 20 refused. Independent assertions cover stale writes, duplicate offers, invalid reserves, malformed requests, session isolation and stale bindings. These assertions are outside the 30 comparisons. WSL printed a configuration warning on startup and completed successfully. No system settings changed.

Timing uses eight synthetic nodes with two offers each. In the all-labels-pass workload, 64 queries were checked individually for equal keys across three paths. Each recorded batch repeats those queries 512 times with a checksum. Six rounds rotate the first mode and retain all samples. Entries below are median batch means in ns per selection, with min–max across batches. No per-call tail measurement, CPU pinning or load isolation.

| Host | Flat, omit label predicates | Flat, require labels | Full Directory |
|---|---:|---:|---:|
| Windows | 42.72 (39.78–127.91) | 109.03 (45.20–530.43) | 63.76 (57.18–609.48) |
| WSL Linux | 46.78 (46.08–54.65) | 48.38 (47.76–49.47) | 57.17 (56.23–58.36) |

Only the two flat scans isolate the label predicates in code. They assume valid, live input at tick zero and return a compact key. Skipping predicates would be wrong in general. The directory also checks validity, reports rejection reasons and returns a revision-bound selection. Its object was 2448 B on both hosts, including eight rows. A Node was 288 B. Neither is process memory.

同轮平铺扫描开启标签检查减去跳过检查，中位差 Windows +68.48 ns，WSL +1.37 ns。Windows 波动很大，WSL 也有一轮负差。该差值混有调度和测量噪声，不能推断稳定开销或性能优势。结构化目录和精简扫描的职责不同。未测真实任务吞吐、ROS 性能或网络收益。

## Compatibility / 兼容

ROS 1 and ROS 2 temperature and relative humidity message types remain [separate adapter evidence](COMPATIBILITY.md). Their fields alone do not declare this resource budget, session or local permission. ROS 2 managed lifecycle and this snapshot of availability have different semantics. No ROS service, action or node discovery is provided here. No added dependencies. Future adapter work must test versions, units, provenance and expiry independently.
