# RRH1 · Relative humidity mapping / 相对湿度字段对照

Scope: offline field comparison against upstream definitions with the
ordinary local [Observation SDK](OBSERVATION-SDK.md). No ROS installation
or node was used for this experiment. Earlier [separate bridge results](COMPATIBILITY.md)
do not establish live RelativeHumidity interoperability.

|Contract|ROS 1 Noetic|ROS 2 Jazzy|Rove local v1 and RRH1|
|---|---|---|---|
|Humidity|sensor_msgs/RelativeHumidity, float64 fraction 0–1|sensor_msgs/msg/RelativeHumidity, same fraction|humidity/1 integer m%RH 0–100000. Divide by 100000. Reject inbound values off that grid.|
|Temperature|sensor_msgs/Temperature in °C|sensor_msgs/msg/Temperature in °C|temperature/1 integer mC. Divide by 1000. Existing RVF mappings use °C directly. No new temperature bridge here.|
|Variance|0 means unknown|0 means unknown|RN1 has no variance. Emit 0.0, decode as unknown. Reject nonzero variance rather than discard it.|
|Header|uint32 seq, time stamp, frame_id|Time stamp, frame_id without seq|RRH1 side record pins the simulated clock, original session, sequence, capture, visible and handoff. Frame room_air is a declared fixture convention.|
|Time|rospy secs and nsecs|signed sec and nanosec|Map capture only. Accept nonnegative representable values. Zero is the lab epoch. A live ROS clock can be uninitialized at zero. No wall clock substitution.|
|Lifecycle|No managed state machine in rospy Subscriber|Optional managed nodes have Unconfigured, Inactive, Active and Finalized plus transition states|Configured recorder, active, paused/resumed or closed. Remote close alone cannot seal a session. No automatic managed-node mapping.|
|Unsubscribe|rospy unregister()|rclpy Node.destroy_subscription() returns a boolean|stop() detaches, stop(revoke=True) retires the slot. Rejoining is local. Neither ROS call proves a callback has finished.|
|Delivery|Transport and callback queue configuration|QoS including history, reliability, deadline and lifespan|Bounded FIFO and explicit gaps. Exclusive 8 ms simulated age. No QoS equivalence. Delayed history is never a live sample.|

## Reproduce from the checkout / 本地复验

Use a fresh archive for each command. On Windows use py -3 and room.exe.
The dedicated Preview 1 ZIP remains unchanged. This extension is local source.

    g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room
    python3 -I -B tools/room_fields.py ./room one.rn1 --ros 1
    python3 -I -B tools/room_fields.py ./room two.rn1 --ros 2
    python3 -I -B tests/room_fields.py ./room

For the official definition check, pass the directory containing the six
unmodified files as a final test argument. Prefix each basename with
noetic or jazzy, for example noeticRelativeHumidity.msg. SHA-256 pins
and independent type/field assertions are in tests/room_fields.py.
No downloaded code runs. Without that directory the test reports zero
upstream files checked. Definitions are not bundled.

[Windows and WSL results](../evidence/room-fields.jsonl) match the original
nine-row archive. Three humidity rows map to 0.45, 0.451 and 0.452.
The original times are 0, 20 and 40 ms with 1 ms visibility delay.
RRH1 is a trusted local field pair, not a ROS wire format. project()
requires the room reader binding. import_fields() checks one pair.
verify_stream() also requires the original handoffs and rejects mismatched
values, clock regression, omissions and reordered rows. No authentication,
automatic retry or live freshness beyond the recorded handoff. Unknown
variance, unrepresentable precision and missing metadata cannot be
promoted to known measurements. Future live tests must separately check
ROS 1 publisher sequence rewriting, ROS 2 side-record correlation, clock
initialization and cancellation in isolated official environments.

45% 相对湿度在 Rove 里为 45000，在 ROS 中为 0.45。误填 45.0、时间
倒退、缺序、异常单位和不可无损表达的精度均拒绝。未接入 ROS 运行时，
也未把历史、提示或过期值送入普通观测。预测保持关闭。

## Upstream references

- Noetic [humidity](https://github.com/ros/common_msgs/blob/noetic-devel/sensor_msgs/msg/RelativeHumidity.msg), [temperature](https://github.com/ros/common_msgs/blob/noetic-devel/sensor_msgs/msg/Temperature.msg), [header](https://github.com/ros/std_msgs/blob/noetic-devel/msg/Header.msg), [subscriber](https://github.com/ros/ros_comm/blob/noetic-devel/clients/rospy/src/rospy/topics.py)
- Jazzy [humidity](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/RelativeHumidity.msg), [temperature](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/Temperature.msg), [header](https://github.com/ros2/common_interfaces/blob/jazzy/std_msgs/msg/Header.msg), [time](https://github.com/ros2/rcl_interfaces/blob/jazzy/builtin_interfaces/msg/Time.msg), [subscriptions](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/node.py)
- ROS 2 [managed nodes](https://design.ros2.org/articles/node_lifecycle.html), [QoS](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html)
