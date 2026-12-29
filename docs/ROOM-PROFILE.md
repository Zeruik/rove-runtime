# RNP1 · Local observation parameters / 本地观测参数与生命周期

A checkout-only C++17 / Python 3.10+ developer example for six synthetic room temperatures. It reuses the existing TypedRuntime, period validation, lifecycle, single-slot rejecting queue, simulation clock and SamplingJob. The new part is a versioned request loop with a process-scoped session and revision, atomic period and age changes, explicit failures and RN1 output. RSL1 subscriptions, ordinary RN1 consumers, the Preview 2 ZIP and published runtime stay unchanged.

在同一个本地进程里，先查当前版本与配置，再启动采样、暂停、修改参数、继续、关闭。每次 STEP 显式推进一次模拟时间。没有后台定时发送，没有设备、网络、命令执行入口或预测。仅供可信本机单客户端实验。

## Try it / 离线运行

Use a fresh checkout directory or unpack the verified Observation SDK Preview 2 in a new folder and copy these three additional files at the same relative paths. Do not overwrite installed files.

- [C++ profile](../include/rove/room_profile.hpp)
- [C++ process](../examples/room_profile.cpp)
- [Python lesson](../examples/room_profile.py)

Windows PowerShell with an existing MinGW compiler, from the kit root

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_profile.py
```

Linux with an existing compiler

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_profile.py
```

The Python example starts only the fixed local profile executable. The first two samples are at 10 and 20 ms. Pause, update to 20 ms, resume and observe 40, 60, 80 and 100 ms. Sequence 4 is late at the exclusive 8 ms boundary. It is still returned. The clock never advances while paused. Time is synthetic and says nothing about actual callback latency.

## Protocol / 手动操作

Run the executable directly for interactive use. Each response is one JSON line. Read the initial ready object. Use its 32-character lowercase hex session as SID. Always use the revision of the last confirmed snapshot. Only one outstanding request. No shell interpretation.

```text
GET
RNP1 SID 0 SET 10 8
RNP1 SID 1 START
RNP1 SID 2 STEP
RNP1 SID 3 PAUSE
RNP1 SID 4 SET 20 8
RNP1 SID 5 START
RNP1 SID 6 STEP
RNP1 SID 7 CLOSE
GET
```

Each line ends in LF or CRLF, at most 160 bytes before LF including any CR. Single ASCII spaces, unsigned canonical decimal integers, no leading zeros. No arbitrary node, file or topic selector. EOF ends the process. CLOSE leaves a terminal snapshot available for GET. Under binary Windows input close the input pipe to end the session. Protocol errors are returned in status. Truncation or oversize terminates with exit 2, unexpected failure with 3. Treat unconfirmed requests as unknown.

|Request|Precondition and effect / 语义|
|---|---|
|GET|Read status, schema, compiled runtime and API version, session, revision, state, period_ms, max_age_ms, sequence. No payload replay.|
|SET period_ms max_age_ms|Only configured or paused. Both fields validated before mutation. Period 8–60000 ms to preserve visibility order, age 1–60000 ms exclusive. Defaults 100 and 8. The underlying graph supports shorter periods outside this profile.|
|START|Configured or paused to active. First or next step uses current period.|
|STEP|Active, at most six. One graph publish and read. Returns row without LF, event measurement or late, and variance_C2 separately. Append LF when calling RN1 decode.|
|PAUSE|Active to paused. Sequence, settings and elapsed simulation time retained.|
|CLOSE|Any open state to closed. No more mutations. No closure implied by sampling exhaustion.|

Each successful mutation advances revision once, including SET to the same values. After revision 1023 only CLOSE remains available for mutation. Rejected requests do not advance state. Configuration and lifecycle changes are serial within the process, with no persisted commit record. The session is a random correlation label, not authentication. New process means new state, no replay or deduplication across sessions.

|Status|User response / 处理方式|
|---|---|
|syntax, version, revision, arguments, operation|Check exact schema, verb, numbers and spaces.|
|period_ms, max_age_ms|Both old values retained. Correct the pair.|
|inactive, already_active, pause_required|GET before choosing an allowed transition.|
|session, stale_revision|Stop using the old snapshot. Do not resend a prior STEP.|
|exhausted, closed, revision_limit|Finish session. A new run is a separate simulation.|
|refused|Publication rejected. No sampling job progress committed. Internal guard, not observed in the single-slot normal flow.|

配置修改只影响未来记录。序号 4 的模拟可见滞后为 8 ms，其余为 1 ms。年龄上限 8 ms 时第 4 条过期，9 ms 时它在本接口内合格。旧 RN1 行只有值与时间等字段，不含本地参数、会话、方差或处理回执。需要一致分类时必须独立设置相同的读者年龄上限。丢失回复后 GET 仅返回快照，序号已推进也不能证明调用者收到了内容。不得自动重试或把查询结果写成处理确认。

## ROS scope / 兼容边界

|Comparison|Similar behavior|Difference|
|---|---|---|
|ROS 1 Noetic [parameter server](https://wiki.ros.org/Parameter%20Server)|Named configuration values can be inspected|No master, namespace tree, shared persistent registry, XML-RPC or general parameter lookup.|
|ROS 2 Humble / Jazzy [parameters](https://docs.ros.org/en/jazzy/Concepts/Basic/About-Parameters.html)|Node-owned typed settings, validation and all-or-nothing update similar in intent to set_parameters_atomically|Fixed pair only. No ROS services, parameter discovery, descriptors, event topic, YAML overrides or DDS.|
|ROS 2 [managed lifecycle](https://design.ros2.org/articles/node_lifecycle.html)|Explicit activation, deactivation and terminal state|Starts configured. Paused is an application state. No managed-node transition services, cleanup or error processing.|
|Standard Temperature|Temperature and variance are interpretable|RN1 integer m°C plus separate variance. Simulated visible time and revision are not ROS header fields.|

These are conceptual comparisons. Neither ROS 1 nor ROS 2 was available on checked local paths. No interoperability run, network request or ROS installation for this feature. [Earlier ROS round trips](ROOM-NODES.md) do not cover RNP1.

## Evidence / 验收

[Process test](../tests/room_profile.py) · [Windows and WSL results](../evidence/room-profile.jsonl) · [source inventory](../evidence/room-profile.cdx.json). With the original pinned ZIP at build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip run `python3 -I -B -S tests/room_profile.py` or `py -3 -I -B -S tests/room_profile.py` from the source root. Each run extracts into a fresh build/room-profile directory, checks the manifest and SBOM, compiles the profile and original producer separately, and rechecks all original files.

两端均验证 16 个参数及状态拒绝、旧修订、两个跨会话请求、格式错误与截断。独立客户端刻意丢弃一次回复，仅查询状态，随后终止测试子进程并重启。原 Python 读者解析六条温度，原版生产者另生成九条历史，摘要与既有固定档一致。未验证掉电、并发写、恶意输入隔离或分布式保证。运行时版本字段来自编译头文件，不能据此推断 alpha.6 已放行。

[RPE1](ROOM-CHANGES.md) · Optional attached parameter changes and bounded history. Default RNP1 responses unchanged.
