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

## Independent client

Use the checkout and the fixed snapshots prepared above. Node.js 22 and
Python 3.10+ must already be installed. The example starts only the fixed
local server via the system Python launcher. No npm dependencies, shell
arguments, account, model, remote connection or global settings required.
Use trusted local interpreters. These commands read history and print JSON.

    node examples/observation_client.js room temperature
    node examples/observation_client.js h5 humidity

Select room or h5, then temperature or humidity. The output contains
coverage, number of pages and rows. The example asks for seven per page.
The [independent test](../tests/stdio_peer.js) uses four per page and
derives the expected traces directly from the fixture definitions.
It does not import Python implementation code or open the source archives.
Run node tests/stdio_peer.js to test the native server. The optional
--wsl test harness uses only the existing Ubuntu-demo WSL distribution
from a Windows host. It does not install or configure it.

[Observed sessions](../evidence/stdio-peer.jsonl) used Node 22.23.2 on
Windows for both servers. No native Linux Node client was available.
The Windows and WSL Python servers each returned the two expected
read-only tools. Every field of all 99 accessible rows matched the
independent reference. Coverage, unknown outcomes, empty last page,
text versus structured output, bad arguments and unsupported resources
were checked. The [SDK comparison](../evidence/observation-mcp.jsonl)
agrees on counts, fixture hashes and visibility expiry. Six H5 batch
markers remain out of scope. A WSL startup diagnostic stayed on stderr.

|Fixture|Temperature pages / rows|Humidity pages / rows|Visible at or beyond 8 ms|
|---|---|---|---|
|room|2 / 6|1 / 3|Temperature 4|
|h5|15 / 60|8 / 30|Temperature 21, 41 and humidity 11, 21|

Each server had four clean EOF exits with code zero, including draining
an outstanding request in each fixture session. Negotiating 2025-11-25
worked. Offering 2025-06-18 received a counteroffer of 2025-11-25.
The older-only client disconnected before initialized. A client supporting
both continued at the newer version. No 2025-06-18 support is claimed.

Eight cancelled calls produced no response before the subsequent FIFO
barrier or EOF. This demonstrates suppression only. A previously committed
reply may win the race. If all replies win the race the check reports
inconclusive. The separate Python probe holds an in-flight call and a
queued call during cancellation. An unterminated client reply is rejected.
The watchdog is a failure guard, not evidence of process-tree cleanup
on a hard hang. No power interruption test or third-party MCP host,
official SDK, model integration or general conformance certification.
D6 is excluded and no new tools are advertised.

本地示例只需 Node 和 Python。客户端不能指定路径或命令。两次查询分别
查看新版温度和旧版湿度。读者漏收、补读及实际回调状态仍为未知。
本轮只验证独立协议客户端，不代表已接入第三方桌面客户端或已公开发行。

## Offline kit

[Standalone bilingual instructions](MCP-KIT.md) · [Local evidence](../evidence/mcp-kit.jsonl)

From this checkout run `py -3 -I -B -S tools/mcp_bundle.py`. The builder generates both synthetic fixtures and checks their original hashes. Output `build/mcp-kit/rove-history-mcp-lab.zip` is unsigned, 55165 bytes, SHA-256 `8ecc93919291963bf9bcd9ba1cd8c509a2a3a62c9de4712ee9cef3805fbe05af`. Different existing output is never replaced. Only the RN1 library prefix is included. The command-line recorder is omitted.

For maintainer acceptance run `py -3 -I -B -S tests/mcp_bundle.py` with the frozen H5 preview ZIP already in build/h5p1. Windows additionally needs Node 22 and the existing Ubuntu-demo WSL environment. Inside Ubuntu replace py -3 with python3. The standalone kit itself needs neither that ZIP nor WSL. The verifier rebuilds in memory, checks the file inventory, SBOM hashes, text privacy rules and manifest, then extracts under a fresh Unicode path. It compares complete decoded history with the original H5 reader and confirms the kit stays unchanged.

Windows Python 3.12.10 and WSL Python 3.12.3 agreed on all 9 + 96 records. Windows Node 22.23.2 saw 99 queryable temperature and humidity rows per server, four clean EOFs per server and four suppressed replies per server. WSL emitted a diagnostic on stderr. No native Linux Node client, desktop host, public download, CI or hardware claim. D6 remains separate. Prediction remains off.

## SDK companion

[MCP 离线查询](MCP-KIT.md) 可选配 Observation SDK v1 Preview 1。分目录解压，两个包均无需改动。普通订阅、录制与回放不依赖 Node 或 MCP。仅查询包内 room、h5 两份合成快照。不能查询任意 SDK 录制，也没有读者回执。源端过期不等于读者过期。

**摘要不可互换。** MCP 的 fileSha256 覆盖整个文件。Observation SDK 的 expected_sha256 只认 RN1 正文摘要，不包含头和 END 行。用独立可信的固定值核对两者。从待验文件本身读出的 END 不能证明来源。两份归档传错摘要都返回 receipt_mismatch。

Keep the optional kit separate from the SDK. Match MCP fileSha256 to a trusted whole-file pin. Pass only a trusted body receipt to SDK history. The following example assumes the extracted SDK is on the import path and the working directory is the lab root.

```python
from rove_observation import history
rows = history("build/observation-input/room.rn1",
               expected_sha256="5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa")
assert len(rows) == 9
```

[Integration results](../evidence/mcp-companion.jsonl) · From the checkout run `py -3 -I -B -S tests/mcp_companion.py` with the pinned lab, Observation Preview 1 (build/obs-release/final.zip) and H5 ZIPs. Use python3 in Ubuntu WSL for the archive comparison. The Windows run also uses Windows Node and the existing Ubuntu-demo WSL environment. The test starts the packaged client against both Python servers, compares all 99 exposed observations to frozen SDK decoders and ends stdin with two requests in the final write per session. All eight replies arrived in four clean sessions. This does not establish when the server observed EOF or guarantee delivery after abnormal termination.

Both Python environments checked the three package manifests and file SBOMs. The lab passed local text privacy checks and matched the SDK MIT license. All extracted files remained unchanged. No native Linux Node, desktop integration, older MCP protocol, release CI or public download verified for the lab. No new distribution.
