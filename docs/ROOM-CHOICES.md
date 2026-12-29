# Room developer guide / 温湿度应用语义选择

Use ordinary subscriptions by default. Keep the sealed source for independent replay. Explicit evidence costs extra storage. Prediction stays off. These are isolated synthetic examples with fixed trusted participants. Native tests below cover only Humble and Jazzy unless indicated. No runtime release.

|开发者需要 / Need|选择 / Path|实际证据与限制|
|---|---|---|
|回看普通历史 / Replay|[RNX1](ROOM-NODES.md) 与独立归档|Noetic、Humble、Jazzy 均回环 6 条温度与 3 条湿度。单条在途，9 条原订阅者可见时间都未知。|
|读关闭会话配置 / Snapshot|[GetParameters](ROOM-ROS-PARAMETERS.md)|三次独立请求收到两次答复。一次等待超时并取消本地 future，重读不能补签。|
|了解变化 / Changes|[ParameterEvent](ROOM-ROS-EVENTS.md) 与[可选来源](ROOM-EVENT-ORIGIN.md)|专用历史主题 4/4，624 B。另存 439 B 可核本地来源，仍有 0/4 回执能唯一配对。内容相同不能证明同一会话。|
|原子修改本地历史筛选 / Filter|[SetParametersAtomically](ROOM-ATOMIC.md)|无效组合整体拒绝，有效组合读回。最后一次客户端超时后仍应用，原请求未知。先查询状态，禁止自动重试。|
|控制合成历史读取可用性 / Availability|[GetState + ChangeState](ROOM-MANAGED.md)|每版 14 次状态核对，9 次转换接受、4 次拒绝，另有初始查询。应用只在 active 提供数据。任务结果另查，[Action](ROOM-ROS-ACTION.md) 缺可用类型，待验。|
|晚加入 / Late join|[Transient local](ROOM-QOS.md)|发布者存活、双方保留历史、深度 1 收到第 5 对，深度 3 收到第 3–5 对。volatile 读者窗口内未见旧数据。|
|判定过期 / Expiry|[Lifespan + 应用时钟](ROOM-LIFESPAN.md)|存活发布者的 60 秒通道仍送达模拟时已过期的第 4 对，0.5 秒通道未送达第 5 对。正常退出后两路均未见历史。依赖原始档案进行回读。|

Choose the receipt for the question being asked. Current state, past event, reader callback, processing result and replay eligibility are separate facts. Missing clock mappings leave freshness unknown. A timeout leaves completion unknown. No implicit retries. Historical fixtures in the rows above differ, so do not sum their denominators.

## Bounded application comparison / 有限应用对照

[Run](https://github.com/Zeruik/rove-runtime/actions/runs/52484252552) · [Code](../tests/room_application_pair.py) · [Raw traces](../evidence/room-application-pair.jsonl)

At 03df7e44e59be4f93b0025a3f499dccc036b126b select only parameters and application_pair in the manual room workflow. Check main SHA first. This runs the 6 + 3 echo, parameter snapshot, events and provenance. Other rows above link prior results, without rerunning those experiments.

Same hosted VM, separate disconnected containers by distro, one CPU quota, both application processes restricted to the same allowed logical CPU in each container. Four fresh pairs in pipe / ROS / ROS / pipe order. One warm-up and six sealed temperatures per trial, one outstanding until application acknowledgement. No throughput saturation. All arms validate identical input and use RN1 Node.feed with an 8 ms strict simulated age limit. Original historical processing remains unknown for every record. The local acknowledgement only proves this test classified that record.

Pipe sends canonical RN1 over a Python multiprocessing connection. The ROS arm constructs sensor_msgs/Temperature, uses reliable volatile KEEP_LAST 1 via rclpy and Fast DDS, checks the entire message against the next fixed tuple and restores sequence and simulated visibility from the archive. These fields cannot be recovered from arbitrary ROS temperature messages. DDS serialization, middleware threads, executor and extra conversion are included only on that arm. This compares two ways to feed a Rove application. It cannot establish core parity, ROS-wide speed, identical transport reliability or general delivery guarantees.

## Observations / 实测

|Container, CPU 0|Path|Received / expired|Classification median / max µs|ACK median µs|Combined CPU ms|Peak MiB sender / reader|
|---|---|---|---|---|---|---|
|Humble|RN1 pipe|12 / 2|29.414 / 53.173|44.388|0.612|18.12 / 18.11|
|Humble|ROS 2 to RN1|12 / 2|199.989 / 324.965|247.138|3.178|54.98 / 54.87|
|Jazzy|RN1 pipe|12 / 2|17.616 / 27.870|41.927|0.510|20.43 / 20.47|
|Jazzy|ROS 2 to RN1|12 / 2|105.334 / 149.266|228.521|3.021|67.84 / 68.22|

Each row pools two six-record trials. Trace tuples contain sequence, simulated classification, monotonic ns from before encoding to receiver validation and ns to sender ACK receipt on the common pipe. No gap or duplicate in the measured sequences. Each fourth sample expires at the simulated boundary. All 12 test ACKs per row were observed. The original six processing outcomes remain unknown in both passes. CPU sums both endpoints' process time deltas over both measured loops. Startup, warm-up, teardown and supervisor CPU are excluded. Peak RSS per endpoint is the higher Linux ru_maxrss across its two processes including startup, in KiB in the raw sender/receiver arrays after CPU ns. Shared pages may overlap. Maxima here give no stable p99. Do not rank distros or extrapolate to loaded systems.

首轮 [52483881121](https://github.com/Zeruik/rove-runtime/actions/runs/52483881121) 两版在首个管道预热时均因 RN1 content or order 中止，零有效样本。原校验把正文与含 schema、source、event 的归档记录直接比较。本地复现后恢复三个固定归档字段再严格比较，未更改时限或输入。新运行的九份旧摘要与上轮逐项相同，忽略运行编号、任务编号和提交标识。

两版容器内本地管道的分类中位数、CPU 时间和进程峰值内存均较低。适用范围限于固定档案、单一来源和逐条确认。需要标准 ROS 2 订阅时仍选标准消息，并独立保留来源与时钟依据。不能据此认定 Rove 与 ROS 2 整体性能、调度或可靠性已持平。

[Managed session binding](ROOM-BINDING.md) · Use the selected session, sealed revision and active cache together for historical reads.

[Room compatibility v1](ROOM-COMPAT-V1.md) · 离线复核步骤、实际验收范围与未支持项。
