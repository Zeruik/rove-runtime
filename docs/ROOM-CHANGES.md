# RPE1 · Room parameter changes / 参数订阅与回读

[Base profile](ROOM-PROFILE.md) · [C++ storage](../include/rove/room_profile.hpp) · [protocol](../examples/room_profile.cpp) · [Python observer](../examples/room_changes.py) · [acceptance](../tests/room_changes.py) · [results](../evidence/room-changes.jsonl) · [inventory](../evidence/room-changes.cdx.json)

**Scope.** Single local client, one request in flight, trusted synthetic room only. Subscription means a change accompanies the successful SET response on the same pipe. There is no background sender, independent fan-out, disk journal or connection to other hosts. Normal RNP1 readers get the original response shape until WATCH. A fixed eight-change memory ring is maintained even when notifications are off. Prediction stays off.

## Run / 本地运行

Use the three files and build command in the [RNP1 guide](ROOM-PROFILE.md) plus examples/room_changes.py. In an isolated copy of Preview 2, add the files from this checkout together. Use a fresh directory so the existing installation is untouched. Python 3.10+, C++17.

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_changes.py
py -3 -I -B -S examples/room_changes.py --restore
```

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_changes.py
python3 -I -B -S examples/room_changes.py --restore
```

示例先订阅并将周期与年龄上限改成 10 和 8 毫秒。停止通知后再改成 20 和 9，随后回读并核对历史。新进程默认回到 100 和 8。仅指定 --restore 时，存活的 Python 客户端把已核验的一对参数作为新会话的一次新设置提交。它不自动重发未确认请求，不恢复历史、采样位置或启动态。客户端也退出后没有持久恢复凭据。

## One line per request / 交互协议

Run profile directly. Substitute SID from its ready response. RNP1 and RPE1 share the same line limits, session and outer RNP1 JSON. No unsolicited lines.

```text
RPE1 SID WATCH
RNP1 SID 0 SET 10 8
RPE1 SID STOP
RNP1 SID 1 SET 20 9
RPE1 SID STATE
RPE1 SID READ 2
RPE1 SID WATCH
RNP1 SID 2 START
RNP1 SID 3 STEP
```

|Request|Effect|
|---|---|
|WATCH|Take a current snapshot and attach subsequent live changes. No implicit history delivery.|
|STOP|Detach. The STOP response confirms watching=false. Subsequent legacy replies omit the extension.|
|STATE|Query the current snapshot with event range, without changing the subscription.|
|READ n|Return exactly one retained change with delivery=history and the **current** snapshot. Index starts at 1. No cursor advancement on the server.|
|GET|Original profile query. Includes the range only while subscribed.|

身份由外层 session、parameters.source 固定值 /lab/room、parameters.schema 固定值 RPE1 与 change.index 组成。revision 是整个节点的修订号。head 只在周期或年龄上限确实变化时递增。相同值的 SET 仍遵循旧协议推进 revision，启动、暂停、采样和关闭也不产生改参事件。两个字段同时改变只产生一条记录。所有校验在提交之前。参数对顺序为 [period_ms, max_age_ms]。change.revision 是发生变化时的修订，外层 revision 是本次查询看到的最新修订。没有把改参时间伪装成传感器采集时间。

### Reader rules / 读者规则

1. Keep a verified Snapshot. On the same session request STATE and READ every missing index. With no changes head=0 and oldest=1. STOP does not discard history. Read-only queries still work after CLOSE until EOF.
2. Validate exact source and schema, session, retained interval, increasing revisions, consecutive indices, the previous and next pair, and unchanged snapshot across reads. Only commit the cursor when the final pair matches STATE. Missing, duplicate, reordered, conflicting or changed snapshots must not advance it. This assumes trusted local data and does not authenticate the sender.
3. A READ before oldest reports evicted. A future index reports ahead. Zero and malformed indices report arguments. If evicted, report the loss and explicitly adopt a fresh baseline for future changes only. A current pair cannot reconstruct missing intermediate changes.
4. A lost SET response stays unknown. A later verified history record shows node state changed, without proving who received the original response. Reconnect to a new session with a fresh cursor. Never replay unknown SET or STEP. Reapply only independently confirmed desired settings by deliberate choice. Do not send old session requests as new ones.

## Verification and limits / 复验与边界

Run `python3 -I -B -S tests/room_changes.py` (Windows `py -3`) with the [pinned Preview 2 ZIP](ROOM-PROFILE.md) already cached locally. On both Windows and Ubuntu under WSL, the harness compiled an isolated overlay and ran the old profile test, unchanged RN1 reader and original nine-row producer. The old archive digest remained 820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f. Both demo modes ran. The test additionally discarded a response, stopped the child abruptly, checked a foreign cursor and explicitly applied 38 / 9 in the fresh session as change 1.

每端 11 次变化后只保留第 4–11 条。第 3 条已淘汰，持有第 3 条快照的读者可核验后续八条。九个独立读端反例覆盖少一条、多一条、前后值冲突、错误序号及修订、来源不符、快照变化与错误会话。故障采用本地副本修改和主动丢弃回执，未验证断电、磁盘持久化、多写者或外部网络。

**ROS 2 comparison.** Like [node parameters](https://docs.ros.org/en/jazzy/Concepts/Basic/About-Parameters.html), the values belong to one node and a pair can be validated as a unit. [ParameterEvent](https://docs.ros.org/en/jazzy/p/rcl_interfaces/msg/ParameterEvent.html) describes a timestamp, node and new, changed and deleted parameters. RPE1 covers changes to two predefined integers and supplies bounded history and before/after values. It implements neither ROS parameter services nor /parameter_events, ROS stamps, DDS QoS or general creation and deletion. No local Noetic, Humble or Jazzy executable was available on checked paths. Their actual interoperability remains untested here. No performance, parity or release claim.

[RPJ1](ROOM-LEDGER.md) · Optional independent local history and explicit cold restore.
