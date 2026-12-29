# N6 · What happened while the reader slept? / 暂停时错过了什么

[Preregistered gates at 363aec6](RECOVERY-PLAN.md) · [Windows raw records](../evidence/n6-win.jsonl) · [Ubuntu under WSL](../evidence/n6-wsl.jsonl) · [Local C++ experiment](../include/rove/recovery.hpp) · [RFC 005](RFC-005.md)

**Current state recovered in all 18 trials. Only policy C could also show the original adjacent pair in all six of its trials. None met both live deadlines throughout.** The slow reader missed #7–10, returned #11 late, had no valid reading at #16 and reconnected on time at #17. It qualified 13/19 in every trial. The other reader qualified 19/19 each time. The recorder remained independent with all 20 original observations. All history was supplemental. No prediction, device or external action was involved.

**恢复现场** · 第 6 条后暂停的慢端醒来时，当前读数是第 11 条 23°C。只有策略 C 同时给出了第 7 条 20.875°C 和第 8 条 23°C 的原始证据。它明确报告第 7–10 次判断缺失，历史副本中第 9、10 条仍缺失。先前档案完整，恢复过程没有读取档案补数。第 8 条实际在采集后约 360–381 ms 才被慢端作为历史看到，远超 20 ms 期限。旧的 N4、N5 失败及 [2.25°C 显示错误](DISPLAY-ACCEPTANCE.md)继续保留。

## Replay the decisions / 查看证据

From the project root with Python 3.12, these commands verify saved data without starting the timed experiment.

```sh
python -I -B tests/recovery.py evidence/n6-win.jsonl
python -I -B tests/recovery.py evidence/n6-wsl.jsonl
python -I -B tests/recovery_review.py
```

| Local policy | Slow history at #11 | Explanation supplied by mailbox | Recovery gate | Application B |
|---|---|---|---:|---:|
| A · Latest | none | No receipt. Only the external scorer sees the skipped range. | 0/6 | 2512 |
| B · Bounded backlog | #8, #9, #10 | #7–10 skipped. One evicted. Change counted, previous sample missing. | 0/6 | 3800 |
| C · Change pair | #7, #8 | #7–10 skipped. Adjacency proved. #9–10 absent from retained history. | 6/6 | 3848 |

B stores three overwritten measurements separately from current state. It never paints a FIFO of stale values. C stores the last adjacent change of at least 1°C, including its predecessor. A separate counterexample goes up and back before the consumer runs. C then retains only the return pair and explicitly reports one lost pair. An input gap breaks adjacency. Neither mode claims the room was stable during loss. Without a history grant, no historical measurements, change flag or count are returned. A static review identified and removed a potential change-count disclosure before trials.

B、C 采用固定容量，按读者隔离。未获授权时不暴露历史帧或突变次数。恢复通知区分未回调、无输入、当前值过期、超时、重连和容量不足。不是所有遗漏都能被恢复。瞬时来回两次突变时，C 只保留后一组并报告前一组丢失。端点和缺失数量不能用来推断非连续缺失区间内的每条记录。

## Bytes and memory / 字节与容量

The recorder is 976 B. The fast and slow readers receive 18 and 14 × 48 B respectively, including all overwritten sends. Common ingress is 2512 B. B and C each add three fast and eight slow receipts × 104 B. B adds three history frames, C adds four because the fast reader also gets its authorized pair. History copies count again on output. This conservative local application accounting excludes synchronization, test JSON and diagnostic instrumentation. It is not network traffic. C costs **1336 B more** than A. No bandwidth saving.

| Policy | Current + history slots per reader | Peak history fast / slow | Windows mailbox B | WSL mailbox B |
|---|---|---|---:|---:|
| A | 1 + 0 | 0 / 0 | 112 | 184 |
| B | 1 + 3 | 0 / 3 | 432 | 504 |
| C | 1 + 2 | 2 / 2 | 384 | 456 |

Mailbox sizes include local synchronization and alignment, excluding the returned object, test harness and process memory. A uses the original [Latest](../include/rove/latest.hpp). Sizes and receipt layout are build-specific. No published ABI or RDN1 framing change.

## Timing / 时延

Values are nearest-rank p50 / p95 / p99 in milliseconds from scheduled capture to the consumer's return, including empty and late callbacks. Three rotations per platform, 57 normal and 45 stalled returns per policy. The other 12 stalled opportunities per policy per platform were absent and failed. The locked-read and return scores agreed. Every #16 was unavailable at age >350 ms and every #17 restored source #17 by its deadline. #20 remained unreadable after cancellation. No expired measurement was returned as current. All native timers remained active.

| Host | Policy | Normal ms | Stalled ms | Wake to latest µs | CPU ms total | Peak MiB |
|---|---|---|---|---|---:|---:|
| Windows | A | 8.927 / 11.839 / 12.263 | 9.122 / 74.664 / 77.341 | 0.700 / 1.300 / 1.300 | 0.000 | 4.199 |
| Windows | B | 8.576 / 9.907 / 10.451 | 8.802 / 61.008 / 79.603 | 2.800 / 2.800 / 2.800 | 0.000 | 4.148 |
| Windows | C | 8.663 / 11.303 / 11.668 | 8.597 / 64.049 / 80.829 | 2.700 / 2.800 / 2.800 | 0.000 | 4.145 |
| WSL | A | 8.197 / 8.341 / 8.438 | 8.207 / 60.128 / 60.221 | 1.225 / 1.358 / 1.358 | 8.394 | 3.887 |
| WSL | B | 8.201 / 8.363 / 8.466 | 8.214 / 60.114 / 60.157 | 2.704 / 2.806 / 2.806 | 9.134 | 3.887 |
| WSL | C | 8.223 / 8.376 / 8.454 | 8.223 / 60.141 / 60.221 | 2.816 / 3.653 / 3.653 | 10.241 | 3.887 |

Policy C reported historical #8 after 380.830, 377.010 and 364.050 ms on Windows and 360.173, 360.141 and 360.221 ms under WSL. Wake-to-latest starts after the deliberate suspension ends, with #11 already waiting. It excludes time asleep. Windows process CPU counters were too coarse to resolve work in these short trials. Zero ticks do not mean zero CPU. Small samples are descriptive. The sibling's score demonstrates isolation in this fixture, not a bound on scheduling or contention.

## Local contract / 接口约束

* Use a distinct trusted route per session, reader and grant generation. These identifiers prevent accidental cross-routing. They do not authenticate remote parties. The owner must pulse every scheduled tick, passing a null frame on loss. On malformed input, ordering failure or clock rollback, retire that mailbox. The owner must revoke to wake a blocked waiter at shutdown.
* Only Delivery.current is eligible for the display. Recheck freshness and grant at presentation. A suspended process cannot be relied on to repaint. Delivery.history is separately authorized evidence. Do not feed it to the current-state view. Timeline gaps and deadline failures remain visible even if historical data is available. Test the late bit at the locked read and compare actual return against the deadline independently.
* Receipts are local, versioned by the C++ namespace. In JSONL the read tuple is [sampled, returned, current sequence, Celsius, receipt, history hex]. Zero sampled means no callback. Receipt fields follow Receipt declaration order. The first three are session, reader and generation. Flag bits 1/2/4/8/16/32/64/128 mean skipped, input loss, unavailable, late, change, overflow, restored and expired. The source array records generation, fast dispatch and slow dispatch in ns from each trial's origin.
* [Protocol checks](../tests/recovery_edges.cpp) include revoked, unauthorized, cross-session and wrong-reader access, two changes, exact age boundary, rollback, disjoint gaps, damaged frames and sequence errors. [Independent recount](../tests/recovery_review.py) checks both data sets and deliberately alters source sequence, receipt, history, reader and pair ordering. No live data is used.

## New experiment / 新实验

Use an existing build directory and a new output path. Linux used unprivileged Ubuntu x86_64 under WSL with isolated networking. Windows x64 MinGW used the same flags plus -static and -lpsapi and .exe suffixes. Native producer waits are opt-in for this fixture. The release and ROS adapters are unchanged.

```sh
g++ -std=c++17 -O1 -ffp-contract=off -Wall -Wextra -Wpedantic -Werror -pthread -Iinclude tests/recovery_edges.cpp -o build/recovery-edges
./build/recovery-edges
g++ -std=c++17 -O1 -ffp-contract=off -Wall -Wextra -Wpedantic -Werror -pthread -Iinclude tests/recovery.cpp -o build/recovery
python3 -I -B tests/recovery.py build/new-recovery.jsonl --exe build/recovery
```

本实验是同进程本地接口，未验证实际屏幕刷新、跨进程恢复、特定发行包或真实硬件。下一步先评估按需提供历史证据，防止健康读者无条件重复接收同一原帧，并确保按需请求不会扩大历史权限。
