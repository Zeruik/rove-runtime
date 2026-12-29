# RHC1 · Why the same measurement can have different delivery outcomes

Follow-up · [RNX1](ROOM-NODES.md) subsequently verified the Humble definitions and separate native ROS history exchanges. The original offline evidence and its limitations below are preserved.

## Fixed comparison / 事先固定的验收条件

Use the exact Preview 2 indoor archive (six temperatures, three humidity samples). Compare the same C++17 publisher with ordinary Python subscriptions and optional evidence. Project **history only** onto standard Temperature and RelativeHumidity fields. Compare Noetic and ROS 2 Header conventions. A recorded ROS stamp cannot establish reader visibility, time domain, session, freshness, processing or authorization. A raw field import must return unknown for those. No interpolation or prediction.

Reject a mismatched topic, schema, session, frame, stamp, sequence or value, and reject unsupported variance or precision. Require the complete ordered archive when checking a side record. Compare both readers of the same temperature. Preserve the exclusive 8 ms boundary, the unacknowledged second handoff, the lagging reader's six gaps and humidity revocation after the second handoff. No reader outcome from ordinary mode alone. No telemetry, network, device access or new release.

Noetic/Jazzy definitions are checked against existing pinned local files. Humble uses the proposed ROS 2 field shape, subject to separate confirmation. Test local software on Windows and Linux. Do not count an offline field comparison as a ROS process or transport test.

## What survives a round trip / 字段和生命周期

| Aspect | Noetic | Humble and Jazzy | RHC1 and Preview 2 |
|---|---|---|---|
| Temperature | sensor_msgs/Temperature | sensor_msgs/msg/Temperature | mC divided by 1000, °C. Six values 21.0 through 21.5 |
| Relative humidity | sensor_msgs/RelativeHumidity | sensor_msgs/msg/RelativeHumidity | m%RH divided by 100000. 0.45, 0.451, 0.452. Reject percentage input |
| Variance | float64, zero unknown | Same | Unknown only. Refuse nonzero or off-grid values |
| Header | uint32 sequence, secs/nsecs | No sequence, signed sec and nanosec | Nonnegative lab time only. Sequence in source key. Rewritten Noetic sequence rejects correlation. Header alone cannot identify session or clock |
| Subscription | Master and TCPROS, unregister | Discovery and QoS, destroy_subscription | Local descriptors, bounded queues. Reader stop and revocation are separate. No transport equivalence |
| Lifecycle | No managed subscriber states | Optional managed lifecycle | Source completion requires a recorder receipt. Revocation cannot prove callback completion. Late and missing rows remain historical |

Official field sources and prior pinned hashes are in [RRH1](ROOM-FIELDS.md) and [the field test](../tests/room_fields.py). The existing workflows pin [Noetic](../.github/workflows/noetic.yml) and [Jazzy / Humble](../.github/workflows/verify.yml). Humble [Temperature](https://github.com/ros2/common_interfaces/blob/humble/sensor_msgs/msg/Temperature.msg), [RelativeHumidity](https://github.com/ros2/common_interfaces/blob/humble/sensor_msgs/msg/RelativeHumidity.msg), [Header](https://github.com/ros2/common_interfaces/blob/humble/std_msgs/msg/Header.msg) and [Time](https://github.com/ros2/rcl_interfaces/blob/humble/builtin_interfaces/msg/Time.msg) are follow-up references. Only six cached Noetic/Jazzy files were checked. Humble shape is provisional. The earlier temperature and health tests in [the matrix](COMPATIBILITY.md) do not certify this profile. No local ROS installation or existing container runtime was available. No external access, package installation or live ROS test in this milestone.

## Use / 使用

For a trusted checkout, compile examples/room_observe.cpp to room in the repository root as in [the SDK guide](ROOM-SDK.md). Keep the working folder local and free of concurrent writers. Windows users substitute py -3 and room.exe. Use the session ID returned by each invocation. The script is a checkout extension, absent from the frozen ZIP.

    python3 -I -B -S examples/room_delivery.py
    python3 -I -B -S examples/room_ros_history.py jazzy SESSION --archive-only
    python3 -I -B -S examples/room_delivery.py --evidence
    python3 -I -B -S examples/room_ros_history.py noetic SESSION

The CLI projects and checks its own pinned history. In Python, fields(profile, topic, typename, message) checks one external field dictionary without assigning visibility. project(profile, session, raw) returns a local ordered batch. inspect(profile, session, batch=batch) checks an independently supplied batch against that session's fixed archive and complete receipts. No arbitrary path, ROS topic connection or command argument. Quiescent, trusted source required. The side key is neither an authentication mechanism nor a new ROS field. A copied session label with identical data is not independently detectable. The CLI never issues a measurement, mutates recordings or reports a ROS subscriber outcome.

字段层 fieldsOnly 的 visibleNs、readerAtNs 和 timely 始终为 null。local.visibleNs 只来自封口的 RN1 原始归档。local.readers 仅报告选定本机会话中的历史回执。普通归档不推断送达。回执缺失、被截断或与会话不符时，带证据查询拒绝输出。RQS1 中的持久化结果仍有成本和共同回退限制。没有预测、自动重试、控制或实时保证。

## Evidence / 反例与结果

[Two platform records](../evidence/room-ros-history.jsonl) use the anonymous Preview 2 ZIP pinned in [the test](../tests/room_ros_history.py). Each platform compiled the original C++ source and ran separate Python processes in a temporary kit. Place the pinned ZIP in build/obs-preview2/public and the six pinned message files in build/ros-humidity. Run tests/room_ros_history.py and tests/room_stamp.py from the checkout with Python -I -B -S.

Windows and Ubuntu WSL report identical outcomes. Two independent sessions produced the same 389-byte archive. Bare messages left all nine visibility times unknown. A verified history supplied nine source times. Temperature reader ordinary had five handoffs including one unacknowledged, four confirmed, one expired. Reader lagging had six gaps for those same rows. Humidity had two handoffs, only one confirmed, then revocation. Delivery of the third stayed unknown. Each profile rejected 19 mutations including an equal-stamp swap, missing record, foreign session, prediction tag, invented visibility, bad variance and altered value. Six further CLI cases per OS refused output, including truncated counts, marker and archive. Original files were compared before and after read-only queries.

[Independent clock counterexample](../tests/room_stamp.py) · Both operating systems classified the ordinary engine's fourth temperature at 37,999,999 ns as measurement and at 38,000,000 ns as late. Only visibility changed. Capture was 30,000,000 ns, temperature 21.3°C. The existing RVF Temperature field mapper gave identical fields for these two inputs in each ROS generation. Its lab_probe frame is deliberately refused by the room_air profile. Epoch zero and equal stamps across two topics are valid in this synthetic trace. Neither establishes a common session.

温度只差 1 纳秒就跨过 8 毫秒边界，两种 ROS 字段投影均无法区分。采集时间代替可见时间会把过期值判成及时。保留未知是可复验的兼容要求。下一步仅在已有隔离官方环境可用后复核 Humble 原定义、原生序列化、Noetic 重写序号和订阅撤销，不扩大发行范围。
