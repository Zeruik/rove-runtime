# Observation SDK · optional room receipt lab / 可选回执实验

Unsigned local development build. Work inside the extracted folder. Only use the included synthetic C++17 source. Requires Python 3.10+ and optionally Node 22+. No installer, device, remote connection or desktop integration.

```text
g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room
python3 -I -B -S examples/room_delivery.py
python3 -I -B -S examples/room_delivery.py --evidence
node examples/room_progress.js closed SESSION
```

Windows uses room.exe and py -3 instead of python3. Use the second run's 32 lowercase hex session ID. The Node client starts a fixed local stdio reader. For a long-running owner use live instead of closed. Select closed only after the writer exits. The fixture finishes quickly. For a deterministic pause see tests/room_pause.py. Enter continue to resume. The pause intentionally changes subscriber timing and must stay out of performance comparisons.

默认只保留 389 字节 RN1 归档。显式启用证据后，温度普通读者跳过第 2 条的处理确认，第 4 条到达时已过期。湿度读者收到第 2 条后撤销，慢读者在源结束后报告缺口。历史查询不能补造处理确认。程序只使用编译好的本地示例，不接受控制命令。会话目录仅限可信的本地环境，禁止并发替换文件。

`rove_observation.room_delivery.Evidence(session)` is an async context for the three fixed initial slots. Use after opening Session and before start. Call offer for each reader event, processed only after actual processing, finish once with the original verified receipt. A false admission stops further admission on that slot. The default 16-frame limit includes in-flight work. Inspect the full final status. Startup and teardown may wait on disk. Never retry uncertain work. The older Session API and history reader are unchanged.

`room_delivery.read(id, reader, closed=False)` and the dedicated MCP 2025-11-25 stdio profile return RQS1. Only rove_progress with reader ordinary, lagging or humidity is exposed. A live prefix may be unavailable, incomplete or older than the writer. No uncommitted queue is visible. Closed reads additionally reconcile two bounded cuts against RN1 and all three event and marker pairs. Offered observes submission completion. Joined can contain rejected or unresolved events. Missing evidence stays null. Counters track log frames, while confirmed tracks processing receipts. current stays unknown even with matching files. No independent witness, physical power-loss, deadline or distributed delivery guarantee. See the included example for exact lifecycle. No prediction, ROS, D6 display or runtime release.
