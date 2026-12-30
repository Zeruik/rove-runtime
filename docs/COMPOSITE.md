# Composite observations and tasks v1 / 组合观测与任务

Source-only experiment, opt in with C++17. No devices, sockets, external jobs, prediction or installed ABI. The normal runtime does not link this header. Remove the option or set it OFF to roll back. No data migration.

```sh
cmake -S . -B build/composite-cmake -DROVE_COMPOSITE_LAB=ON -DBUILD_TESTING=ON
cmake --build build/composite-cmake --target rove-composite rove-tests -j1
ctest --test-dir build/composite-cmake -R '^(composite|runtime)$' --output-on-failure
```

Alternatively compile [the executable example](../tests/composite.cpp) with
`g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental tests/composite.cpp -o composite-test`.
Run the binary from the build host. Use the exit status and JSON together.

## One serialized event loop / 单线程合成事件

* [Graph](../src/experimental/rove/composite.hpp) uses a nonzero caller-unique session, eight stable source IDs and sixteen retained job IDs. Each endpoint has one immutable capability here. Ingest existing Scalar<1> and Scalar<2> observations in milli-degrees C and thousandths of a percent RH. Check generation and increasing sequence. Supply acquisition time and exclusive validity bound in the same synthetic nanosecond clock. Call advance before handling events at a later tick. No wall clock freshness guarantee.
* Bind a temperature and humidity source using the expected topology epoch. Replacement, selected connection change and unbinding with (0,0) advance the epoch. Reconnection requires new data. A selected update invalidates the whole view, even the unchanged branch. View ends at the earlier validity bound. Independent sample access survives unbinding. Read current values through sample/view/result, never through diagnostic fields or provisional work.
* Submit a scalar truncation or a join on previously submitted temperature and humidity tasks. Only these built-ins exist. start chooses ready foreground work first, then background, by ascending ID in each lane. finish checks session, epoch, revision, ID, task version and typed output. Editing a scalar replaces its version and invalidates dependent joins. Failure, cancellation, invalidation and expiry release running charges. Terminal IDs cannot be resubmitted. The caller must explicitly choose a new request after fallback. No automatic retry, persistence, parallel workers or delivery receipt.
* Budget units model concurrent slots and declared memory, with foreground reserves and a reserved pending position. No OS resource enforcement or preemption. On a weak one-slot graph the background request returns fallback and a separate foreground request returns 21341 m°C.

中文复验要点：在仓库根目录按上方命令运行。先登记独立源，再用当前拓扑代号绑定温湿度组合。每次推进合成时钟后重新取视图。来源失联或过期时组合不可读，解组不删除独立源。任务编辑会使旧票据和下游结果失效。结果必须通过 finish 校验，再由 result 读取，不能将候选值当成观测。满队列、资源不足、任务失败和用户取消分开处理。按需显式提交前台任务，禁止把未知请求自动重发。默认关闭，关闭构建选项即可回退。

## Comparison and failure / 对照与失败

Starting tree fef5550. [Evidence](../evidence/composite-v1.jsonl). Same typed inputs, allowed information, operations, budgets and expectations in both implementations. A separate map registry and DAG recompute resource charges and use dependency versions. The candidate uses bounded arrays and incremental accounting. Both share types and the script. Compare topology, running totals and task IDs, versions, states and completed values at 35 main checkpoints, plus direct assertions for invalid replies, rejection, fallback and deadline ties. No randomized interleavings or timing comparison.

Windows initially rejected the test expectation at line 315. With inputs valid until tick 10, parent 1 and join 3 due at 5 and parent 2 due at 6, advancing to 5 classified 3 as obsolete because 1 cascaded first. The corrected pass expires directly due tasks before propagating dependency loss while the input view remains valid. Loss of the input view invalidates it first. Keep this distinction when extending the DAG.

双端对照同语义打平，峰值 2 个执行位、10 个声明内存单位，结束占用归零。2416 B 是此次编译的 Graph 对象大小，不含进程、外部输入或调用栈。未证明吞吐、时延或资源领先，未验证跨进程、ROS、真实时钟或多机。独立 Dot M1 两组各 214 主记录和 58 控制记录，112 报告行中 69 次需求分为 28 交付和 41 拒绝，43 未需求。按外部研究记录与强参考同语义打平，未合并、未在此复跑，不计入本次成绩。
