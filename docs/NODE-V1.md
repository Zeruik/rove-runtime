# RN1 · local node experiment / 本地节点实验

Fixed before execution. One trusted child process, one clock epoch, no network.
60 ticks at 10 simulated ms. Temperature every tick, humidity every second
tick, software batch markers every tenth tick. Include a step at tick 30,
delayed visibility at 20 and 40 (+9 ms vs +1 ms), no model for markers.
Both arms require all 96 observations in identical archives, strict age
<8 ms for live delivery, identical on-time values and threshold notifications.
Count every late observation against the denominator. Score next-tick
persistence against all 59 temperature targets, separating late or expired
targets. No future input. A hint never discharges a measurement deadline.
Count all producer pipe bytes, archive writes and serialized subscriber events
including expiry, correction and shutdown. Report diagnostic bytes separately,
wall and CPU time, peak memory and receive-to-event latency. Compare ordinary
and assisted in both orders. No network, OS framing or disk allocation claims.

## Run / 运行

From the checkout with Python 3.10+ and C++17. Create build/rn1 first.
Use a new archive name. In Windows cmd.exe with MinGW:

```
g++ -std=c++17 -O2 -Iinclude examples/node.cpp -o build/rn1/node.exe -lpsapi
build\rn1\node.exe | py -3 -I -B tools/rove_node.py --record build/rn1/day.rn1
py -3 -I -B tools/rove_node.py --history < build/rn1/day.rn1
py -3 -I -B tests/node.py build/rn1/node.exe
```

Linux shell:

```
g++ -std=c++17 -O2 -Iinclude examples/node.cpp -o build/rn1/node
build/rn1/node | python3 -I -B tools/rove_node.py --record build/rn1/day.rn1
python3 -I -B tools/rove_node.py --history < build/rn1/day.rn1
python3 -I -B tests/node.py build/rn1/node
```

Add `--assist` to the receiving command for optional hold hints. The ordinary
path still sends all fields and delta notification policies apply to
the numeric streams. Batch markers never get hints. The producer reports
CPU seconds and peak bytes to stderr. Always check both exit statuses.

在仓库根目录创建 build/rn1 后运行。默认仅推送观测及变化通知。接收命令可加
`--assist`，仅为温度额外产生保持预测。录制文件必须新建，回放仅用
`--history`。检查生产及消费两端退出状态，摘要验证成功前历史行均为暂定。
文件结束只证明已接收前缀完整，不能证明生产者未提前退出。仅可信本地合成数据，
无设备、控制、网络或硬实时显示能力。

## Contract

In a Python application with tools on the import path:

```python
from rove_node import Intent, Node

node = Node({1: Intent(delta=500), 3: Intent()})
events = node.feed(b"RN1 lab 1 1 0 1000000 21000\n")
cancelled = node.revoke(1)
final = node.close()
```

One single-writer session. RN1 lab lines carry integer kind (1 milli°C,
2 thousandths of a percent RH, 3 batch index), per-kind sequence from 1,
capture ns, simulated visible ns and integer value. The producer uses separate
TypedRuntime graphs. One Python node filters this multiplexed pipe locally.
The trusted pipe is neither authenticated nor protected against raw replay.
Drop the session on parse errors, call close("fault") and invalidate all
hints on clock failure or disconnect. Advance simulation time explicitly
with advance(ns) during inactivity. Revoke clears that field's hint.
Age and hint expiry are exclusive. Late measurements remain in the archive.
Thresholds are relative to the last notified live sample, including an initial
notification. A model is a trusted synchronous callable of the current scalar
returning (estimate, radius) in the same unit. Specify a versioned model name,
horizon and grace in Intent. Only one pending hint per kind. Avoid blocking
or reentrant models. Error is actual minus estimate. Radius is a declared
tolerance, not a calibrated probability. The CLI's expiry uses simulated
visibility, never a wall clock guarantee. History has its own magic and SHA-256
footer. Check complete iteration before using any rows. A digest detects
corruption but does not authenticate a source.

## Results / 结果

[Raw orders and costs](../evidence/rn1.jsonl) include the first unframed run
and the corrected archive format. Review found raw replay ambiguity,
model cancellation during prediction and process-wide memory accounting.
The original Windows measurement harness also used the wrong process handle
width. Corrected before collecting Windows results. Tests now reject history
as live, malformed versions, duplicate order, corrupt or incomplete archives
and callback cancellation leaks. The CLI creates files exclusively.

Windows and Ubuntu-demo WSL each ran ordinary / assisted / assisted / ordinary.
Both delivered 90/96 on the simulation clock, 6 late, 15 identical notifications.
For 59 possible next temperature targets, two had late sources, two expired,
55 were corrected and 54 were inside ±50 m°C. Conditional MAE 46.36 m°C,
step error 2010 m°C. An additional final hint ended at disconnect.
The ordered event bytes are 17066 vs 43636 plus the same 3640 pipe and 3721
archive bytes, totaling 24427 vs 50997. No savings or accuracy advantage shown.
The 81-byte framing overhead is included. Diagnostic stderr is separate.
Timing quantiles (p50/p95/p99 ns) begin after line receipt and end after
buffered event writes. They exclude transport and durable flush. Elapsed
includes process startup and file close. Reader peak is cumulative across
arms and post-run checks. Windows CPU accounting is coarse. No per-arm memory
or tail-latency win can be inferred. Short simulated runs have no wall-clock
deadline verdict. This source experiment is outside the H4 kit and D6.

两端均为 90/96 模拟及时、6 条迟到、15 条相同通知。59 个预测目标中可校正
55 个，54 个在声明容差内。阶跃误差 2.01°C。辅助总字节超过普通两倍。
仅比较同一发布订阅路径上增加本地旁路的代价。历史不计及时，进程累计内存
不能当成单模式内存。预测默认关，D6 和现有发布保持不变。
