# RBQ1 · Bounded room subscriptions / 有界普通订阅

[Plan](ROOM-BURST-PLAN.md) · [implementation](../tools/room_inbox.py) · [workflow](../tests/room_burst.py) · [72 trials](../evidence/room-burst.jsonl) · [source inventory](../evidence/room-burst.cdx.json)

**Keep Node as the default.** Ordinary reduces the median time spent serving a record, but neither platform meets the burst tail gate. This opt-in checkout module adds no dependency to the published SDK.

## Local use / 本地试用

From the source root in Python 3.10+ with trusted synthetic records only.

```python
from tools.rove_node import Intent, Node
from tools.room_inbox import Inbox, Ordinary

reader = Inbox(Node({1: Intent(), 2: Intent()}), capacity=2)
for row in (b"RN1 lab 1 1 0 1000000 21000\n", b"RN1 lab 2 1 0 1000000 45000\n"):
    if not reader.offer(row):
        break
while reader.completed < reader.issued and reader.state in ("open", "overflow"):
    reader.consume(lambda ticket, events: print(ticket, events))
reader.cancel()
```

Use Ordinary in place of Node only for evaluation. The ordinary branch reuses decoded fields and skips the empty expiry sweep. It delegates to Node for pending hints, model activity, missing subscriptions, delta and predictor intents. The experiment does not enable hints. Serialization, revocation, clock rollback, age and existing optional event behavior are checked separately.

单消费者同步 FIFO，容量 1 至 256，每帧至多 128 B。offer 只表示入队。满载时拒绝当前帧并停止接收，允许排空先前帧。取消清理等待项，已开始的回调可以结束。解码、序号或时间错误使会话失效。回调抛错时保留未知票号并取消余项，不重试。票号只在当前实例内有效，completed 表示本次调用正常返回，不能据此推断持久提交。无跨线程安全或跨进程去重承诺。

## Evidence / 实测

Run `py -3 -I -B -S tests/room_burst.py` on Windows or `python3 -I -B -S tests/room_burst.py` on Linux. A is a minimal reference, B unmodified Node, C Ordinary. All use the same Inbox, one CPU, same anonymous pipe and same callback checks. The receiver fills a credit window before draining it. Waiting includes filling that window, earlier callbacks, ACK writes and scheduling. Service includes dequeue through callback verification. Delivery begins immediately before send and ends at successful validation. The sender waits for all acknowledgements before starting another window. Results are medians of six trials per row. Timing columns are µs. CPU is combined process ms per 900 events, memory is receiver process peak MiB.

|OS|Depth|Path|Service p50|Queue p50|Delivery p50 / p95 / p99|Events/s|CPU ms|Peak MiB|
|---|---:|---|---:|---:|---|---:|---:|---:|
|Windows|1|A|4.30|0.30|18.45 / 23.35 / 52.90|31835.5|31.25|22.17|
|Windows|1|B|5.90|0.30|20.50 / 30.70 / 48.75|28228.5|31.25|22.10|
|Windows|1|C|4.30|0.30|18.50 / 28.10 / 43.50|30486|31.25|22.08|
|Windows|9|A|4.45|105.65|147.40 / 249.75 / 368.30|33091|31.25|22.21|
|Windows|9|B|5.85|111.95|159.95 / 248.60 / 311.95|31864.5|31.25|22.09|
|Windows|9|C|4.30|106.70|154.85 / 247.15 / 322.70|32991.5|15.63|22.01|
|WSL|1|A|3.60|0.22|10.75 / 13.90 / 28.22|57321|15.71|20.09|
|WSL|1|B|5.09|0.23|12.59 / 20.09 / 29.67|49687|18.12|20.09|
|WSL|1|C|3.51|0.22|10.75 / 18.52 / 27.56|54044.5|16.66|20.09|
|WSL|9|A|3.25|54.02|75.48 / 118.35 / 150.66|65797.5|13.69|20.09|
|WSL|9|B|4.64|67.45|99.62 / 149.76 / 176.57|53729.5|16.75|20.09|
|WSL|9|C|3.13|51.83|77.12 / 129.82 / 195.64|59860|14.98|20.09|

All 64,800 events validated, 7,200 explicitly late by simulated age, zero missing or duplicate responses. Each trial used 63,200 logical payload bytes including 36 B per timestamped ACK, excluding warmup, control messages and pipe framing. Earlier RIP1 ACKs were smaller. Kept six timestamps per record under build/room-burst, independently rechecked monotonic order and all six percentile series. Separate deterministic checks covered overflow and drain, cancellation inside a callback, callback exception, malformed, duplicate and gap refusal. An unknown callback was observed once in each injected case and never retried.

九条窗口下，排队中位时间远高于分发时间。C 的分发中位数和吞吐点估计四组都优于 B，但吞吐均低于 A，两平台九条窗口的 P99 均比 B 差。不能从分位数相减推断具体调度原因。Windows CPU 以约 15.625 ms 跳变，无法据此声称节省一半。短时单机样本未证明统计不劣。下一步应研究不等待窗口填满即可处理的有界订阅，保持同等发送节奏和确认职责。

[ROC1 timeout](ROOM-IPC.md) remains unresolved. No Noetic, Humble or Jazzy runtime located on checked local paths. No ROS benchmark, network, hardware or release. [Parity gates](PARITY-GATES.md) still open.
