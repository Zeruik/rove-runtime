# D5 · Independent software visibility

Frozen before runs. Keep D4 unchanged including age 45 ms inclusive, first
paint 85 ms stall per topic, 60 ticks, complete archive, all 76 live samples
required per reader. Use the same rove-worker child and pipe for each policy.
Ordinary, polling 50%, event 50% on each OS. Each runs owner, deadline and
5 ms early withdrawal once (reverse policy order on Linux). No selection.
Owner leaves visibility under the stalled renderer's control. Deadline and
early use a separate process and timer. Early is a cost experiment, not a
redefinition of the deadline. Record refused paints and premature blank time.
No moving thresholds. Preserve failed runs. No prediction or external action.

The software surface is the parent process's published pair of values. Sample
the raw pair every nominal 2 ms on a third execution path with no expiry
logic in the accessor. Bracket every read and write. Count definitely stale
observations and unavailable observations entirely inside the renderer stall
after expiry, including sample gaps. Absence of a stale sample is not proof.
Compare eight ping-pong offset brackets before and after each run. Keep the
full endpoint envelope and flag inconsistent clocks. No assumption of exact
synchronization or unobserved intermediate drift bounds.

Report every displaced or removed value against its original deadline. A write
must finish by the earliest possible deadline for timing credit. Late and
ambiguous removals, refused input, early coverage lost, delivery and display
failures stay separate. All D4 clear receipts remain distinct from D5 state.
Count D4 bytes, all pipe bytes including calibration, control and final audit
JSON, process CPU and sampled latency. Also test whole-source stalls, revocation,
restart and unexpected EOF. No physical display, hardware or hard timing claim.

## Run / 复现

Source experiment only. Do not mix these files with the held D4 binaries.
From a fresh checkout with Python 3.9+ and C++17:

```sh
cmake -S . -B build/guard -DCMAKE_BUILD_TYPE=Release
cmake --build build/guard --target rove-worker --config Release --parallel 1
python -I -B tools/visibility.py poll deadline --exe build/guard/rove-worker
python -I -B tests/visibility_edges.py
python -I -B tests/visibility_ledger.py
```

With multi-config MSVC use build/guard/Release/rove-worker.exe. For MinGW
append .exe. Use a trusted build in this checkout. Select ordinary, poll or
event and owner, deadline or early. Poll remains the worker default. Choose
event explicitly. Exit code zero means the runner completed. The JSON fields
display_state, slow_missed, late_renderer_clears and strict_gate summarize
shutdown and upstream failures. These derived fields were added after the
frozen runs. The CLI never grants release approval.

本轮显示面是独立 Python 父进程中两个实际存储值。C++ 子进程负责合成观测、
归档、交付和渲染。子进程通过本地管道实时交付显示副本。独立采样线程读取
当前内容，读取本身不做过期过滤。子进程恢复后提供的阻塞区间只用于事后比对。
这只能验证软件状态，不能说明物理屏幕、窗口合成器或安全关键控制行为。

## Contract and measurement

[Worker](../examples/worker.cpp) --frames is an experimental pipe protocol.
Eight sync exchanges, one origin, P (paint), C (blank), B (completed stall
interval), final child JSON, then eight closing exchanges. The display writes
are live. The ledger never synthesizes a blank from an expiry timestamp.
Each process uses its monotonic clock. For every exchange the parent's send
and receive times bound the sampled child timestamp under a constant offset.
Intersect eight brackets at each end. Use the envelope of those two intervals
expanded by one reported parent clock resolution. Store relative times only.
This conditional uncertainty interval cannot bound drift between exchanges,
clock calibration error or physical visibility. Endpoints overlapped on all runs.

[Display](../tools/visibility.py) accepts only the synthetic frame feed.
Owner relies on incoming C or replacement. Deadline schedules a separate
local timer at the earliest estimated expiry. Early targets 5 ms before it
and refuses frames inside that margin. A condition variable serializes the
watchdog and renderer input. No timer uses a callback from the child.
This parent can itself stall. A disconnect closes both slots and joins the
threads. Cancellation and restart use distinct sessions. A previously copied
value cannot be recalled. No prediction, device I/O or action.

Writes store reason, topic, previous ID, new tuple or null, and timestamps
bracketing the state change. The new tuple is [sequence, capture, first invalid,
value]. Reads store [before, after, temperature ID, humidity ID], 0 for absent.
The sampler takes raw snapshots under the same lock. It never calls the guard.
The [checker](../tests/visibility_ledger.py) verifies IDs, values, transitions,
D4 ledger and times. For each topic the stall test requires the entire read to
fall after first expiry and before resumption, allowing for the offset envelope.
Both blank and stale can in principle be seen in one stall. Sampling gaps are
unknown intervals. A retire is a removal or a replacement not provably before
expiry. A timely ordinary replacement is not counted as an expiry success.
Early blank time is a lower bound summed over topics until the earlier of
the next paint or earliest expiry. Rejected paints are extra losses.

## Fixed results / 固定结果

Plan blob 4e6792c2607f5b5c152325c0578565ee9d292f22.
[Windows](../evidence/guard-windows.jsonl) · [WSL Linux](../evidence/guard-linux.jsonl).
Each row aggregates three runs, one per transport. Worst lateness is the upper
edge of each observed retirement bracket in ms. All byte counts include D4,
both directions of the pipe, clock exchanges and the child report. Frame B
includes D4 and P/C only. Excludes local sampler storage and final exported
diagnostic file. CPU sums child active and supervisor process CPU in ms.
Windows deltas are coarsely quantized. One run per cell cannot establish speed.

| System / policy | Slow live / 228 | Parent paints | Timely retire | Worst ms | Stale reads | Frame B | All B | CPU ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Win owner | 150 | 141 | 0/54 | 49.955 | 54 | 45889 | 69679 | 62.50 |
| Win deadline | 150 | 140 | 0/54 | 15.508 | 24 | 45791 | 69534 | 93.75 |
| Win early | 149 | 138 | 36/51 | 9.714 | 2 | 45758 | 69453 | 62.50 |
| WSL owner | 150 | 141 | 0/54 | 40.585 | 125 | 45688 | 69422 | 101.22 |
| WSL deadline | 150 | 141 | 0/54 | 0.269 | 4 | 45688 | 69422 | 123.09 |
| WSL early | 150 | 138 | 51/51 | 0 observed | 0 | 45688 | 69421 | 117.50 |

Every run archived and delivered 76/76 fast. Each policy group recovered 14
historical samples separately across polling and event. All 323 upstream
D4 clears were late. In each OS, the owner exposed stale data in all six
post-expiry stall windows. Both timer policies independently observed blank in
six of six such windows with no stale sample *inside those windows*. Outside
them the deadline policy still exposed stale readings. Maximum full offset
envelope width was 43.9 µs Windows and 140.83 µs WSL. Longest bracketed
sample gap was 21.8742 ms Windows and 2.581083 ms WSL. Raw stale counts
must not be compared as rates across these sampling schedules.

Early withdrawal discarded two arriving Windows paints and three WSL paints.
It lost at least 126.10 and 246.77 ms respectively of otherwise valid display
time summed across topics. There was an additional Windows ordinary slow miss.
The WSL 51/51 applies only to the surviving retirement opportunities.
No traffic savings, hard timing assurance or release pass.

The [Windows](../evidence/stall-windows.jsonl) and
[WSL](../evidence/stall-linux.jsonl) process probes deliberately slept a
single-thread source for 160 ms. The parent observed a blank before resumption
only with the watchdog. Its removal was still late by up to 7.832 ms and
0.129 ms respectively. This is a cooperative whole-source stall, not an OS
suspend or a stalled supervisor. The probes also test unexpected EOF,
revocation, rejected post-close writes and fresh session startup.

独立看门路径在两系统共 12 个阻塞窗口内都采到空白，原路径均采到过期值。
严格按时撤下仍为 0/108。提前 5 ms 会拒绝尚有效的画面并损失显示时间。
Windows 仍有 15 次迟到，WSL 的 51/51 只覆盖剩余机会。所有原始失败保留，
不调整门槛，不更新候选包或发布。下一步需单独验证监督进程本身被阻塞时的
失效边界。软件不能保证整个系统停止调度时已显示的内容会自动消失。
