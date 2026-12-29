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

## Verified producer completion / 生产端完整回执

Use this entry for the fixed local lab trace. Recompile examples/node.cpp
using the command above. Run one of these with a new archive path. Use only
a trusted executable you built yourself. No shell or network service is needed.

```
py -3 -I -B tools/rove_session.py build/rn1/node.exe day.rn1 --stats
python3 -I -B tools/rove_session.py build/rn1/node day.rn1 --stats
```

Add `--assist` for the local side channel. The old direct pipe is unchanged
and still cannot certify producer completion. The new launcher adds
`--sealed` to the child command. The child declares RN1-BEGIN lab 60 30 6,
sends the original RN1 bytes and ends with RN1-END lab and decimal CRC32 of
the data lines including LF. The receiver pins the count per type and checks
sequence, monotone times, CRC, EOF, clean child exit and archive close. A
30-second timer attempts to kill a stuck direct child. It cannot bound
downstream writes, OS stalls or descendants.

Only commit the batch after one final JSON receipt with state complete
and successful launcher exit. Counts certify source rows, including late
and revoked rows held by the separately authorized recorder. They do not
certify downstream processing. Receipt sha256 covers only data lines.
A missing seal, broken line or nonzero exit leaves the result unknown.
Invalid schema, interior gaps, wrong counts, checksum mismatch or extra
bytes are rejected. No final receipt also means unknown. On failure retain
the partial file for diagnosis and start a new session in a fresh path.
Do not promote partial archives to history. A valid archived prefix from
the old pipe is not a receipt. No authentication, durability across power
loss, replay protection or exactly-once guarantee.

Python SDK callers can import rove_session with tools on the import path,
then call `run(Path(exe), Path(new_archive), rn.lab(), binary_output)`
with rove_node imported as rn. It returns a separate success receipt or
raises. The lower-level receive iterator needs a caller-owned child wait,
archive and output cleanup. In a single-threaded callback, revoke a kind
via node.revoke(kind). Remaining notifications and hints in that same
batch must also stop. Separate archive access is for the recorder only.

优先用上面的独立启动命令，仅读取自编译可信程序。默认关闭预测。
生产者声明温度 60、湿度 30、批次 6。只有收到最终 complete 回执且启动程序
成功退出才确认整批完整。缺尾、截断、异常退出或没有最终回执时按未知处理，
缺帧、校验失败或多余数据明确拒绝。不要用旧管道的文件摘要推断生产者完整。
回执只确认源记录，不保证下游处理。撤权只作用于该订阅者，独立录制权限另计。

### Verification / 验证

Create build/seal and run `python -I -B tests/node_session.py PATH_TO_NODE`.
Run `python -I -B tests/sdk_reconnect.py PATH_TO_EXTRACTED_H4` with the
trusted H4 directory containing rove_sdk and the compiled room-pull program.
[Raw measurements](../evidence/node-session.jsonl) include pre-fix and
corrected runs. Independent review and reproduction showed measurement,
revoked, notify, hint on immediate revocation. Per-event permission checks
now yield only measurement, revoked. The other 36 observations remain and
the authorized archive contains 96. A real child exiting 7 after a valid
seal produced no success or finalized history. Other protocol faults use
controlled in-memory input.

Windows and WSL Ubuntu-demo, two runs per mode in fresh processes, order
ordinary, assisted, assisted, ordinary. Same fixed 8 ms simulation target.
Both still delivered 90/96 on time and 15 delta notifications, byte-identical
ordinary events and archived measurements. Assisted 55/59 corrected,
54/59 in tolerance, step error 2.01°C. No physical deadline claim.

| Logical bytes | Ordinary | Assisted |
|---|---:|---:|
| Child pipe with framing | 3685 | 3685 |
| Archive | 3721 | 3721 |
| Event output including receipt | 17259 | 43829 |
| Total | 24665 | 51235 |

Stderr adds 35–38 B in corrected runs. Parent start to first output was
203–218 ms on Windows and 81–89 ms on WSL. Reader peak working set or
VmHWM was 21.62–21.79 MB and 19.70–19.73 MB respectively. Reader process CPU
includes interpreter startup through receipt output. Producer CPU and peak
are separate. One host, few trials, coarse CPU counters. No speed ranking.

H4 comparison uses a fixed 4096-row RVR1 archive and two separate journals.
Each fresh client reads 196624 B locally, uploads 196624 B and receives
196628 B of verification echo before credit. A confirms 1–8 with 192 B of
credit and 576 B of replies, total 591608 B including journal. B exits
without confirming 5. A new process refuses implicit retry, then explicitly
retries 5 and finishes through 8. B totals 1182284 B, including 216 B of
credit and 648 B of replies. Same eight unique rows, one repeated reply.
This tests a small prefix, not consumption of all 4096 rows. Timings include
fresh client wall time and separate in-client setup through verification.
Report bytes, fixture preparation and post-test comparisons are outside
data-path totals. This was a local pipe. No network savings demonstrated.

双平台同一模拟时限下普通与辅助均及时 90/96。普通 24665 B、辅助 51235 B。
H4 对同一 4096 条档案仅消费前 8 条，两个日志分别花费 591608 B 和
1182284 B，后者仅第 5 条显式重试。重连仍需全档核验，没有证明节流。
