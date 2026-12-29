# Historical parameter events / 历史参数事件

[GetParameters](ROOM-ROS-PARAMETERS.md) answers which values were recorded at close. This companion test asks whether an observer can tell which session made a change. The original local subscription and runtime defaults are unchanged.

## Contract / 约定

The official [Humble](https://github.com/ros2/rcl_interfaces/blob/humble/rcl_interfaces/msg/ParameterEvent.msg) and [Jazzy](https://github.com/ros2/rcl_interfaces/blob/jazzy/rcl_interfaces/msg/ParameterEvent.msg) definitions reviewed had the same Git blob ace2544bbf259a3899349a7fa3abfb913f959a02. We use rcl_interfaces/msg/ParameterEvent directly with a dedicated historical topic /rove_room_history/parameter_events. A lab adapter projects closed records in one publisher process. A second rclpy process subscribes with depth eight. Automatic parameter services are disabled. No changes are sent to a ROS node. This does not test live /parameter_events, built-in event generation or a live ROS restart.

|RPJ1 in each independent run|Projection observed by the reader|Limit|
|---|---|---|
|Existing settings 100 / 8 ms|No event|Initial values require local context|
|Index 1, revision 1|changed room.period_ms = 10|Unchanged age omitted|
|Index 2, revision 6|changed room.period_ms = 20 and room.max_age_ms = 9 together|Revision counts other lifecycle steps too|
|/lab/room|node = /lab/room|Shared historical source label, no publisher authentication|
|Session and pin|Retained locally|No native version, pin or session fields|
|No mapped event clock|stamp = (0,0) by lab convention|No age, expiry deadline or original visibility inference|

两个独立 C++ 进程分别产生 6 对合成温湿度观测，均正常关闭。按各自的 pin 检查历史，再重读第一份归档。历史中的 live 是原观察方式。这里一律按历史回读处理。9 ms 是最终样本年龄上限，不能套用于配置事件。零时间戳只在此专用主题中代表未知。未知时不更新当前状态，不重试，也不推断处理成功。

## Reproduce / 复验

Run `py -3 -I -B -S tests/room_parameters_stage.py` on Windows or `python3 -I -B -S tests/room_parameters_stage.py` on Linux with the [same offline prerequisites](ROOM-ROS-PARAMETERS.md). [Staging](../tests/room_parameters_stage.py) rejects gaps, reversal, duplicate index, wrong revision and broken previous values. It checks distinct sessions and pins, then equal projections. No ROS execution on the host.

In the existing isolated room workflow choose parameters=true, shared=false, overlap=false. [The observer](../tests/room_events.py) compares typed changes in order and reserializes received messages locally. The expected sequence comes from the fixed lab trace. A ten-second publisher discovery bound and fourteen-second receipt window fail closed. Missing observations remain unknown. A short post-run poll checks for extra samples within that window only. No transport cost or throughput is inferred.

## Results / 结果

[Isolated run 52474819508](https://github.com/Zeruik/rove-runtime/actions/runs/52474819508/job/162334902963) tested cabd459 on the first attempt. Windows and WSL independently checked the source archives offline. ROS traffic was exercised only in the hosted containers.

|ROS version|[History, temperature + humidity](../evidence/room-events-nodes.jsonl)|[Query results / callbacks](../evidence/room-events-query.jsonl)|[Events received / staged](../evidence/room-events.jsonl)|Distinct reserialized bodies|
|---|---|---|---|---|
|Noetic|6 + 3|outside scope|outside scope|—|
|Humble|6 + 3|2 / 3|4 / 4|2|
|Jazzy|6 + 3|2 / 3|4 / 4|2|

两版均收到全部四条历史事件。第二个会话的消息逐条与第一个会话重序列化结果相同。仅按内容去重会丢掉第二轮两条真实变更。单凭消息无法判断重启或重放。localRevisions 来自固定本地测试契约。需要追溯时应回读各自的 RPJ1 归档。不能按到达顺序补造会话身份。

Both query summaries retained the deliberately timed-out result as unknown after local cancellation. No event timeout was injected. The original nine historical observations per distribution still have unknown visibility times.

[Event provenance](ROOM-EVENT-ORIGIN.md) · Compare the same standard receipts with optional local provenance.
