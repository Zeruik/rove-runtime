# Rove History MCP Lab · 离线观测查询

本地开发候选，未签名。解压到可信、独立、可写目录，在根目录运行。保留 build 子目录中的两份合成归档。无需联网、模型、安装包或修改宿主配置。仅验证独立协议客户端。未验证 Codex、Claude 或任何桌面宿主。

Unsigned development sources. Extract to a fresh trusted writable folder and keep the included build directory. Run from its root. Use an existing Python 3.11+ with standard library and optionally Node.js 22. No downloads, desktop setup or model calls. Independent clients only. No runtime release, live subscription, prediction, display guarantee or device access.

## 先试一条查询 / First query

```text
node examples/observation_client.js room temperature
node examples/observation_client.js h5 humidity
```

Node starts one local Python process, validates its archive hash, reads all pages and closes stdin. Look for coverage, pages and rows. Windows uses py.exe -3. Linux uses python3. The Node client was tested on Windows. Without Node, run the Python suite below.

|固定归档 / alias|温度 / temperature mC|湿度 / humidity m%RH|过期序号 / expired at source visibility|
|---|---:|---:|---|
|room|6|3|temperature 4|
|h5|60|30|temperature 21, 41 · humidity 11, 21|

数值除以 1000 得摄氏度或相对湿度百分数。每个类型独立编号。h5 另含 6 条软件批次标记，参与完整性验证，不提供查询。服务启动时固定选择 room 或 h5，校验整个 RN1 及预期摘要，失败即退出。切换归档必须重启。请求不能指定文件或命令。

Divide by 1000 for °C or %RH. Each kind has its own sequence. Six additional H5 batch markers are verified but hidden. Startup verifies the selected synthetic RN1 file against a pinned digest and loads one snapshot. Restart to switch aliases. Requests cannot select paths or run commands. No network listener.

## 复验 / Offline checks

```text
py -3 -I -B -S tests/observation_mcp.py
node tests/stdio_peer.js
```

Linux 将 py -3 换为 python3。Python 测试会在 build 中创建临时损坏副本并清理。检查退出码和 unchanged。Node 独立测试检查 cleanEOF 为 4。若取消竞速全部由响应先完成，结果不确定，测试返回失败。Python 另有受控的队列、处理中和迟到取消测试。

On Linux replace py -3 with python3. Python checks both snapshots, invalid temporary copies, deterministic cancellation and simulated broken output. Node checks four sessions including version mismatch and end of input. A cancellation race with no observed suppression is inconclusive and fails the test. SHA256SUMS covers all other files. Compare the ZIP digest against a separately trusted value before executing. Internal hashes alone cannot establish authorship.

## 接入约定 / stdio contract

启动 / Start one server with **py -3 -I -B -S tools/observation_mcp.py room**. Use UTF-8 JSON-RPC 2.0, one object per LF line, at most 16384 request bytes including LF. Match replies by unique id. Wait for the initialization result before sending notifications/initialized. Only 2025-11-25 is implemented. When offered 2025-06-18 the server proposes 2025-11-25. Close stdin if unsupported.

```jsonl
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"lab","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"rove_coverage","arguments":{"kind":"temperature"}}}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"rove_observations","arguments":{"kind":"temperature","limit":2}}}
```

- 两个工具均要求 kind 为 temperature 或 humidity。rove_coverage 仅接受 kind，返回全档统计。缺失序号相对固定夹具计算。缺档或摘要不符会拒绝启动。
- rove_observations 按采集时间筛选，fromNs 含起点，untilNs 不含终点。limit 默认 16，范围 1–16。保持筛选条件不变，把 nextAfterSeq 填入下一次 afterSeq，遇 null 结束。上例第一页返回 1、2，下一次 afterSeq 为 2。
- Both require kind. Coverage accepts no other fields. For observations use optional integer 0 ≤ fromNs < untilNs ≤ 9007199254740991, integer afterSeq in 0…9007199254740991 (exclusive cursor), boolean expiredOnly and integer limit 1…16. Keep filters fixed through pagination. Stop at null. Read structuredContent only on success.
- sim_ns 是模拟时间。visibleNs − captureNs ≥ 8000000 即源端可见时已过期。status 恒为 history。即使 missingSequences 为空，读者是否收到、过期、回调成功或补读均未知。没有回执就不能推断及时交付。
- Expiry uses simulated source visibility age ≥ 8 ms. No reader receipts exist. readerGaps, readerExpiry, callbackOutcome and historicalRecovery remain unknown, including when archive coverage is complete.
- 只支持上述版本。参数越界返回 isError，调用结构或工具名错误返回 -32602，未初始化 -32002。一个工作线程，最多四个等待请求，队满 -32000。收到取消后可能仍收到已提交的响应。关闭输入后继续读到 EOF，断管不能推断查询成功。
- Cancel via notifications/cancelled with params.requestId equal to the outstanding call id. Suppression is best effort. A late reply may already be committed. Drain stdout after closing stdin and check exit status. A broken pipe leaves unconfirmed results unknown. No forced shutdown or power-loss guarantee.
