# Local history and ROS receipts / 会话证据与消息归属

For the [two-session replay](ROOM-ROS-EVENTS.md), start with the ordinary ParameterEvent reader. Choose [local history review](../tests/room_event_origin.py) only when the question is which changes were archived. It cannot identify which session delivered a particular callback.

|Question|ROS message alone|With local RPJ1-events/1 export|
|---|---|---|
|Which fields changed?|Name and integer values|Same ROS messages|
|Which source?|Historical label /lab/room|Two distinct locally pinned sessions under that label|
|Which revisions were recorded?|Unknown|Each has index 1 at revision 1 and index 2 at revision 6|
|Which session produced receipt 1?|Unknown|Unknown|
|Original visibility, freshness, processing, reconnect or replay?|Unknown|Unknown|

### Why the ambiguity remains / 反例

按接收内容记作 A、B、A、B。A 代表周期改到 10 ms，B 代表周期与最大年龄改到 20 和 9 ms。即使暂且假定每一条历史变更恰好被读到一次，仅按内容配对也有 2 × 2 = 4 种可能。枚举不使用发送顺序或会话内时序。若允许漏收和重放，第一份历史重复两遍也会产生同一内容序列。这里没有实测断开重连，不能由顺序、相同内容或接收总数推断它发生过。

The trusted staging process checks each archive with its own pin and reopens the first after the second closes. It exports compact JSON with version, source, session, pin, index, revision and projected changes. A separate 32-byte SHA-256 reference checks consistency with that export. Both are staged together. Joint replacement or rollback is undetectable. The reference supplies neither authentication nor an independent witness. No ROS fields, DDS topics or publishers are added for evidence.

### Reproduction / 复验

Follow [the historical event guide](ROOM-ROS-EVENTS.md). Windows and WSL run the offline fixture. In the existing isolated parameters=true lab the observer finishes receiving standard messages before reviewing those same samples with and without evidence. The comparison job requires both local files. Ordinary subscription has no such requirement.

- Missing evidence or reference leaves the record count unknown. A truncated export or wrong reference fails the consistency check. Duplicate session, reused pin and a current-state claim are refused at export.
- A missing callback fails the count comparison. Replacing the final B with another A fails multiset comparison. Reversing the sequence does not remove ambiguity. These are local fault injections on copied inputs. They do not measure ROS packet loss.
- The fixed four-item comparison enumerates 24 permutations. It is a test oracle only. No automatic retries, resubmissions, live parameter changes or promotion to current state.

### Results / 实测

[Run 52475512447](https://github.com/Zeruik/rove-runtime/actions/runs/52475512447/job/162337164830) tested dfb60ad on attempt 1. Offline staging passed on Windows and WSL. ROS results come only from the isolated hosted containers.

|[Evidence](../evidence/room-origin.jsonl)|[Messages](../evidence/room-origin-standard.jsonl)|Received bodies reserialized locally|Optional local files|Combined logical size|Receipts with known session|
|---|---|---:|---:|---:|---:|
|Humble|4/4|624 B|407 + 32 B|1063 B|0/4|
|Jazzy|4/4|624 B|407 + 32 B|1063 B|0/4|

每套收到的消息重序列化为 116、196、116、196 B。本地可选文件额外占 439 B。合计只统计这两类逻辑数据，未包含原档案、实验夹具、查询、DDS 开销、磁盘分配与读取次数。没有测量网络流量或加速。

[GetParameters](../evidence/room-origin-query.jsonl) retained two results for three callbacks per ROS 2 distribution. The second reply was deliberately held past the 50 ms wait. Local cancellation left the server running and the result unknown. The third independent query did not acknowledge the second. [Historical observations](../evidence/room-origin-nodes.jsonl) retained 6 + 3 per distribution including Noetic. No original subscriber visibility was inferred.
