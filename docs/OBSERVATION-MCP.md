# Read-only observation lab / 本地只读 MCP 实验

Local development checkpoint only. No installation, registration, remote
listener, AI provider or device access. This tool does not ship in
Observation SDK v1 Preview 1. It reads sealed synthetic history only.
The production CLI and ordinary subscription API are unchanged.

## Select a single archive / 只选一个合成归档

The operator chooses **room** or **h5** at launch, outside MCP. Put the
matching ordinary file under build/observation-input relative to the
checkout. Use a trusted local directory that cannot change during startup.
Never use a link, remote share or private record. No arbitrary filenames,
directory enumeration, uploads or file access from tool arguments. The
server snapshots once and then answers from memory. No writes to disk.
Run with isolated Python and bytecode disabled. Use a fresh directory
when generating both fixtures from the checkout on Linux:

    mkdir -p build/observation-input
    g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o build/room
    python3 -I -B examples/room_observe.py build/room build/observation-input/room.rn1
    g++ -std=c++17 -O2 -Iinclude examples/node.cpp -o build/node
    python3 -I -B tools/rove_session.py build/node build/observation-input/h5.rn1

On Windows use py -3, .exe names and add -lpsapi when compiling node.
These are operator preparation steps. The MCP process cannot run them.
Only the chosen file is needed to serve. Both are required for the tests.

    python3 -I -B -S tools/observation_mcp.py room

Configure a local stdio client with an absolute interpreter path and
separate arguments -I, -B, -S, the absolute server script path and room
or h5. Do not send a path in a tool call. Restart to switch datasets.
The snapshot must match a pinned whole-file SHA-256 from the
[package checks](../evidence/observation-preview1.jsonl), full RN1 seal,
sequence, monotonic time and per-kind counts. An incomplete, modified or
substituted archive is rejected before any query. This is a two-fixture
allowlist, not authentication of the producer or general archive support.

## MCP 2025-11-25 subset

Based on the official [lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports),
[tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
and [cancellation](https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/cancellation)
specifications. UTF-8 JSON-RPC 2.0, one message per line, 16 KiB maximum
frame including LF. Only tools are advertised. No HTTP, roots, prompts,
resources, sampling, file editing, device commands or model invocation.

Send each line separately and wait for initialization before notifying.
A client unable to use the returned protocol version should disconnect.

```jsonl
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"lesson","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"rove_coverage","arguments":{"kind":"temperature"}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"rove_observations","arguments":{"kind":"temperature","expiredOnly":true}}}
```

Both tools accept exactly temperature or humidity. Coverage compares
archive sequence numbers against the pinned fixture, independently of
paging. The list uses capture interval [fromNs, untilNs), afterSeq,
limit 1–16 and optional expiredOnly. Keep filters fixed while using
nextAfterSeq. Times are simulation ns. Values use mC and m%RH.
A missing sequence in a filtered page does not imply a recording gap.

Response structuredContent matches the JSON in text content. Unknown
methods return -32601, malformed call parameters or unknown tools -32602,
invalid query arguments isError=true. Use unique string or integer IDs.
One worker, four queued calls. Cancel a pending tools/call with
notifications/cancelled and params.requestId. Cancellation is best effort
until the output write commits. Ignore any late reply. Do not cancel
initialize. EOF drains pending calls. Read replies continuously. An open
undrained OS pipe can still block writes.

## Evidence and limits / 证据边界

Run python3 -I -B -S tests/observation_mcp.py from the checkout.
[Results](../evidence/observation-mcp.jsonl) cover Windows and Ubuntu
under WSL. Independent stdio clients compared every temperature and
humidity row with SDK history, paging, time windows, malformed input,
method and parameter failures, late cancellation and EOF. In-flight and
queued cancellation and broken output with a full queue used deterministic
in-process probes. Review caught a lost cancellation window and possible
worker exit before queue drain. The corrected tests passed. No external
MCP host, compatibility suite or ROS node was run.

|Alias|Archive|Query-visible|Expired at visibility, inclusive 8 ms|
|---|---:|---:|---|
|room|9|6 temperatures + 3 humidity|Temperature 4|
|h5|96|60 temperatures + 30 humidity|Temperature 21, 41 and humidity 11, 21|

Six H5 software markers are intentionally not queryable. The old fixture
used here is byte-identical to the H5 test archive. Coverage reports no
missing archived sequences in these two intact files. RN1 does not contain
reader receipts. Reader gaps, callback outcomes, expiry at dequeue and
historical recovery remain unknown. The query cannot infer timeliness,
current freshness or D6 display state. Prediction is off.

启动时由用户选择 room 或 h5，客户端无权更换文件。只读既有快照，
不启动发布进程，不执行命令。只按模拟采集到可见的时间差判定是否达到
8 毫秒期限。归档里没缺号，仍可能有读者漏收。回调、补读、实际显示
和读者过期状态均不得凭归档猜测。本地原型未发布，未接入外部 AI 客户端。
