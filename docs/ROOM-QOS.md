# Late readers and usable history / 晚订阅与数据有效期

[Run 52481778684](https://github.com/Zeruik/rove-runtime/actions/runs/52481778684) · [Fixture](../tests/room_qos.py) · [Machine records](../evidence/room-qos.jsonl)

## Question / 验证问题

The prior [negative test](../tests/jazzy.py) pairs a best-effort temperature publisher with a reliable reader and checks an incompatible QoS event. The [historical echo](ROOM-NODES.md) establishes delivery with a reader already present. Here every pair is compatible. Which earlier samples actually reach a new reader while the original publisher remains alive?

旧例验证可靠性不匹配，以及已有读者的历史回环。这次发布者先完成五对历史记录的发布，订阅进程才初始化 ROS。两端使用可靠传输，读端固定 KEEP_LAST 深度 8，每一路均等到发布者报告一个匹配读者。首次观察约两秒后才允许发布第六对，随后再观察约两秒。进程间管道仅传递阶段信号。每条只发布一次，未出现的记录只能标为窗口内未观察到，不能倒推出丢包原因。回调只核对内容，不确认下游处理。

## Independent time check / 独立时间对照

Pinned filter.rn1 SHA-256 `1eb7612f074e9ea90b638ce948f6ac80ceef2df8aaaea386f82a13d69e383c5d` contains six pairs, distinct from the 6 + 3 echo. Each lane has separate Temperature and RelativeHumidity topics. Convert m°C to °C and milli-percent RH to fraction by dividing by 1,000 and 100,000 respectively. Check lab frame, kind, unique simulated capture stamp and exact converted value. Sequence numbers below come from this fixed archive lookup. No sequence metadata is added to ROS messages. This identification assumes a single trusted writer and unique stamps per type.

Windows and WSL independently ran `tests/room_parameters_stage.py` with the pinned kit. Both recovered all 12 rows. With a strict simulated age limit below 8 ms at original visibility, pairs 1, 2, 3, 5 and 6 qualify. Pair 4 hits the boundary. At the separate simulated join instant of 81 ms (pair 5 visible), pairs 1–4 have expired and pair 6 is still in the future. This is an offline reference clock. The ROS process never uses wall time to infer age from these stamps. Actual original subscriber visibility and processing remain unknown.

## Reproduction / 复验

In the existing isolated room workflow at `2e9594fcb3696feb18f71bcfb75b008ff066b2ad` enable parameters, atomic_view, managed_history and late_history only. The manual job is limited to main. Confirm the run SHA before comparing. The fixed non-root read-only containers have only loopback. Both ROS 2 distributions use rmw_fastrtps_cpp. See [Humble QoS](https://docs.ros.org/en/humble/Concepts/Intermediate/About-Quality-of-Service-Settings.html) and [Jazzy QoS](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html).

## Results / 两版实测

Each cell lists archive pair IDs. Temperature and humidity had identical per-topic sequences, with no duplicate callbacks observed. Lane names match the JSON. No cross-topic order is assumed.

|Lane|Writer depth and durability|Reader durability|Humble before 6|Jazzy before 6|Additional pair after release, both|
|---|---|---|---|---|---|
|v3|3 volatile|volatile|none|none|6|
|t1|1 transient local|transient local|5|5|6|
|t3|3 transient local|transient local|3, 4, 5|3, 4, 5|6|
|mixed|3 transient local|volatile|none|none|6|

两版在深度 3 且双方 transient local 时都读到了第 3、4、5 对，其中第 3、4 对在模拟加入时已经过期。第 6 对只验证匹配后的交付，仍来自同一份历史。原档保持不变。实际显示或处理回执未知，不自动重试。普通订阅保持默认，预测关闭。

All 13 earlier [summaries](../evidence/room-managed.jsonl) matched excluding revision and run identifiers. This includes Noetic, Humble and Jazzy 6 + 3 echoes and both ROS 2 parameter, event, origin, atomic and lifecycle cases. Noetic has no late-reader test here. One run per distribution, no DDS lifespan policy, process restart, writer loss, bounded realtime, performance or general QoS parity claim. Retain independent archive replay and apply freshness only with known clock evidence.
