# RNX1 · Isolated room history exchange

## Acceptance fixed before execution / 预先固定条件

Use the [published SDK](ROOM-SDK.md) ZIP digest and the same nine-row synthetic room archive, with receipts in a separate directory. Only the fixed CI environment may open ROS participants. No external interface, device, arbitrary command, subscriber-controlled path, ROS control service or prediction. Run in digest-pinned Linux containers, as UID 65534 with read-only inputs, no capabilities and only loopback. Use one independent echo process. No retries. Deadline failures are recorded as failures. Never compare this test to real-time transport performance.

Require exactly six Temperature and three RelativeHumidity messages in each direction, one outstanding at a time, no unmatched callback, both standard types and Header, exact capture stamps, frame, unknown variance, units and values. Verify Noetic publisher sequence rewriting separately from application sequence. Correlate by a locally retained source key and one outstanding request in this closed fixture only. Destroy subscriptions and require graph disconnect. Never infer remote callback quiescence or handling from disconnect. Compare the verified source archive and all receipt bytes before and after. ROS callbacks do not update the original local delivery state. Preserve unknown ROS visibility, one expired temperature, the unacknowledged second temperature, six slow-reader gaps and humidity revocation.

The [definition list](../evidence/room-ros-definitions.json) records Git blob IDs and SHA-256 for eleven data-only upstream definitions. Humble and Jazzy share the same Header, Temperature and RelativeHumidity blobs. Their Time comments differ, with the same int32 sec and uint32 nanosec fields. Noetic Header has uint32 seq and time stamp. No downloaded source is executed.

## Results / 实际结果

[Run 52453734703](https://github.com/Zeruik/rove-runtime/actions/runs/52453734703/job/162265800647) · [tested revision](https://github.com/Zeruik/rove-runtime/commit/854d59d935918e9371ef27281f3c3554424f4816) · [three RNX1 summaries](../evidence/room-nodes.jsonl) · [Windows and WSL offline preflight](../evidence/room-ros-preflight.jsonl)

| Linux amd64 official ROS image | Standard messages, outbound / echo callbacks | Sequence actually seen | Cancellation observation |
|---|---|---|---|
| Noetic, rospy, TCPROS | 6 / 6 Temperature, 3 / 3 RelativeHumidity | Both publishers replaced the deliberate 9000 + sequence sentinel with their own counters | unregister, publisher connection counts reached zero |
| Humble, rclpy, rmw_fastrtps_cpp | 6 / 6 Temperature, 3 / 3 RelativeHumidity | No Header.seq | destroy_subscription returned true, matched counts reached zero |
| Jazzy, rclpy, rmw_fastrtps_cpp | 6 / 6 Temperature, 3 / 3 RelativeHumidity | No Header.seq | destroy_subscription returned true, matched counts reached zero |

On each image a Python history reader published into native ROS and a second Python process received and reconstructed each reply. Only one sample was outstanding. The caller kept the RHC1 key locally. It was never an extra ROS field. The Noetic per-topic counters happened to match the ordered fixture starting at 1. That coincidence does not establish original sequence identity after reconnect. Equal temperature and humidity stamps cannot disambiguate topics. Both legs checked the generated message type, frame room_air, capture, temperature in degrees Celsius, humidity fraction and zero variance meaning unknown. Volatile ROS 2 subscriptions used depth 4 with default QoS, ROS 1 queue size 4 with no latching. These are historical test topics under /room_history/out and /room_history/back. There is no live forwarding into the ordinary SDK.

Both subscriptions were removed on both sides after the last echo. No extra callback was queued at that check. Mid-callback cancellation, post-cancel races, retransmission, interleaving multiple publishers, reconnect, adversarial inputs and arbitrary QoS combinations remain untested in this exchange. No claim of ROS 1 to ROS 2 translation. The two roles share our adapter code. This tests actual native transport, not an unrelated third-party application.

The eight files were compared byte for byte before and after each exchange. Callback presence shows receipt during replay. The nine original ROS visibility times remain unknown. The SDK record still has one expired temperature and an unknown processing result on its second temperature, six lagging-reader gaps and an unknown final humidity handoff after revocation. [The one-nanosecond example](ROOM-ROS-HISTORY.md) also passed in the staging job. Never assign capture time to a subscriber's visibility or copy an echo into the original journal.

三套环境分别完成真实标准消息往返，每套两进程、每方向九条。温度 21.3°C 在采集后恰好 8 毫秒可见，原始记录仍判过期。历史回环不算实时交付。湿度第二条送达后撤销，第三条在原读者侧仍未知。Noetic 的序号会被发布器重写，ROS 2 没有该字段。这里只依赖封闭样例的单条在途顺序，并未证明重连、多发布者或在途取消的通用语义。未变更旧版、预测默认值或 D6 门槛。

## Reproduce / 复验

The [manual lab](../.github/workflows/room.yml) is restricted to the public project main branch. It builds the pinned Preview 2 kit, compiles its C++17 publisher, starts the Python reader once and stages eight read-only files. Only the offline adapter and required Python modules enter the isolated mount. The original ROS images are pinned by digest in the workflow. The SDK build and local receipt verification run outside the legacy container. No ROS package is installed locally. An isolation check rejects ordinary desktop invocation before importing ROS.

For offline preflight, place only the data files listed in the definition manifest under build/rhc-defs, named by concatenating ref and basename, for example humbleHeader.msg and noetic-develTemperature.msg. Run tests/room_ros_preflight.py with Python 3.12 -I -B -S. It checks file and blob digests, expected types, source package pin, native C++ simulation and read-only history on the host. It also requires that node startup be refused on the host. Git blob IDs identify exact checked texts. The separate container image pins identify generated ROS runtime implementations, with no assertion that comment bytes in installed packages match the upstream snapshots.

## Fixed-fixture regression / 固定样例回归

[Attempt 1](https://github.com/Zeruik/rove-runtime/actions/runs/52472992147/job/162328919486) at 45bc79b68089852e9005727b39725f51b9ca90e2 used the unchanged default RNX1 case with both optional modes off. All three [summaries](../evidence/room-nodes-regression.jsonl) matched the original results after dropping the run, job and revision fields. See the [independent checks](ROOM-REVIEW.md). Only this bounded historical contract was rechecked.
