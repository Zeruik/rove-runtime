# ROS 2 · Read-only GetParameters / 温湿度归档参数查询

## Scope / 范围

A fixed Rove session is captured with the original [Room SDK](ROOM-KIT.md) in a fresh directory. The C++17 profile changes from 10 / 8 ms to 20 / 9 ms after two pairs. The Python reader opens its sealed RPJ1 history with the returned pin. The [staging check](../tests/room_parameters_stage.py) exports only a small historical snapshot to a read-only lab mount. The original node has already closed. There is no live proxy, write service, ROS 1 parameter bridge or background synchronization.

[Two rclpy processes](../tests/room_parameters.py) use standard rcl_interfaces/srv/GetParameters at /rove_room_history/get_parameters in each pinned ROS 2 environment. The server declares four actual read-only parameters, disables automatic parameter services and supplies its own bounded get callback. The client uses create_client and call_async. A test-only pipe sequences a delayed reply. Parameter values travel through the ROS service. This is a fixed lab adapter with exactly three requests. It does not expose a general service to external clients.

|Name|ROS value type|Observed source value|Meaning|
|---|---|---:|---|
|room.period_ms|INTEGER (2)|20|final sampling period in ms|
|room.max_age_ms|INTEGER (2)|9|final strict age threshold in ms|
|room.samples|INTEGER (2)|12|two fields at six ticks|
|room.scope|STRING (4)|closed_history|historical snapshot|
|room.missing|NOT_SET (0)|no value|unknown name, never numeric zero|

参数名中的毫秒是适配约定。ParameterValue 的整数类型没有单位字段。最终配置不能倒推前两轮的有效期，采集时间不能代替可见时间。12 条参数样例与 9 条旧回环样例相互独立。

## Contract review / 接口核对

[Source blob IDs](../evidence/room-parameter-refs.jsonl) record upstream branch texts reviewed, separately from the installed packages in the [pinned image workflow](../.github/workflows/room.yml). No upstream source was executed or vendored.

|Official sources|Humble|Jazzy|
|---|---|---|
|Ordered GetParameters response|[srv](https://github.com/ros2/rcl_interfaces/blob/humble/rcl_interfaces/srv/GetParameters.srv)|[srv](https://github.com/ros2/rcl_interfaces/blob/jazzy/rcl_interfaces/srv/GetParameters.srv)|
|Native parameter callbacks|[rclpy](https://github.com/ros2/rclpy/blob/humble/rclpy/rclpy/parameter_service.py)|[rclpy](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/parameter_service.py)|
|Client pending requests|[client](https://github.com/ros2/rclpy/blob/humble/rclpy/rclpy/client.py)|[client](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/client.py)|

The service definition requires one value per requested name in order. Both reviewed default rclpy callbacks have an exception path for undeclared or uninitialized parameters that returns an empty list. Our explicit allowlist returns NOT_SET at that position. This is a deliberate mapping and a source review of the built-in callback. The experiment does not call the built-in server or test parameter writes, event streams, parameter discovery or lifecycle parity.

## Reproduce / 复验

From a trusted checkout use python3 -I -B -S tests/room_parameters_stage.py (Windows uses py -3). This requires Python 3.10+ and g++ with C++17. The offline check verifies the source ZIP, compiler output via its CLI, history pin, type and range checks, ordered fields, unknown name handling and refusal to start the ROS lab on the host. The C++ program and all generated records are synthetic. No local ROS installation is required.

仅限已授权的公开项目工作流 Isolated room history，选择 parameters=true，shared=false，overlap=false。每套容器保留原始 RNX1，Humble 和 Jazzy 另行启动只读查询。要求同一提交三个 RNX1 摘要与基准一致、两个 GetParameters 摘要均有证据、任务正常退出。只有 RNX1 成功不能视为参数查询成功。无合适环境则停在离线检查。未测写入、跨发行版桥接、硬实时或性能。


## Results / 实测

[Run 52473997726, attempt 1](https://github.com/Zeruik/rove-runtime/actions/runs/52473997726/job/162332190778) tested [9893f2c](https://github.com/Zeruik/rove-runtime/commit/9893f2cf2f4269998770b2a1c166481af17c2898). The Windows and WSL offline checks both read PAIR, six ticks, 12 samples, 20 / 9 ms and current=false. Only the hosted containers exercised ROS.

|[Service evidence](../evidence/room-parameters.jsonl)|Server callbacks|Client results|Local cancellation|Automatic retries|Snapshot changed|
|---|---:|---:|---|---:|---|
|Humble|3|2|yes|0|no|
|Jazzy|3|2|yes|0|no|

1. 首次请求依序返回最大年龄 9、周期 20、未知名称、重复的最大年龄 9、历史范围 closed_history。缺失项保留位置。
2. 第二次请求查询样本数。服务端进入回调后，测试屏障刻意阻止应答。客户端等待窗口为 50 ms，随后移除待处理项并取消本地 future。解除屏障后服务端仍继续处理。客户端保留该请求结果未知。50 ms 是设定的等待预算，不能用于估算自然延迟。
3. 第三次独立请求查询周期与样本数，返回 20 和 12。第二次的 future 仍为已取消。新结果不能补签先前的回执。

The delayed request stays unknown to the client even though the controlled server continued. Removing a pending request and cancelling a local future do not establish server cancellation. Do not resubmit automatically.

[Historical regression](../evidence/room-parameter-nodes.jsonl) matched the [original fields](../evidence/room-nodes.jsonl) excluding job, revision and run. Noetic, Humble and Jazzy each returned six temperatures and three humidity samples, all nine visibility times unknown, with eight files unchanged. Noetic exercised only this historical path. No change to runtime defaults or releases.
