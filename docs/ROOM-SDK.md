# Rove Observation SDK v1 Preview 2 · 可选交付回执

1.0.0-preview.2 · MIT · TechABJ · zeruik@qq.com · Unsigned source preview. Work inside the extracted folder. Only use the included synthetic C++17 source. Requires Python 3.10+ and optionally Node 22+. No installer, device, remote connection or desktop integration.

```text
g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room
python3 -I -B -S examples/room_delivery.py
python3 -I -B -S examples/room_delivery.py --evidence
node examples/room_progress.js closed SESSION
```

Windows PowerShell with MinGW / Windows 用户请在全新解压的目录中运行

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room.exe
py -3 -I -B -S examples/room_delivery.py
$result = py -3 -I -B -S examples/room_delivery.py --evidence | ConvertFrom-Json
node examples/room_progress.js closed $result.session
```

Linux / Linux 用户将上方第一组命令的 SESSION 换成启用证据后返回的 session。 Use the second run's 32 lowercase hex session ID. The Node client starts a fixed local stdio reader. For a long-running owner use live instead of closed. Select closed only after the writer exits. The fixture finishes quickly. For a deterministic pause see tests/room_pause.py. Enter continue to resume. The pause intentionally changes subscriber timing and must stay out of performance comparisons.

默认只保留 389 字节 RN1 归档。显式启用证据后，温度普通读者跳过第 2 条的处理确认，第 4 条到达时已过期。湿度读者收到第 2 条后撤销，慢读者在源结束后报告缺口。历史查询不能补造处理确认。程序只使用编译好的本地示例，不接受控制命令。会话目录仅限可信的本地环境，禁止并发替换文件。

`rove_observation.room_delivery.Evidence(session)` is an async context for the three fixed initial slots. Use after opening Session and before start. Call offer for each reader event, processed only after actual processing, finish once with the original verified receipt. A false admission stops further admission on that slot. The default 16-frame limit includes in-flight work. Inspect the full final status. Startup and teardown may wait on disk. Never retry uncertain work. The older Session API and history reader are unchanged.

`room_delivery.read(id, reader, closed=False)` and the dedicated MCP 2025-11-25 stdio profile return RQS1. Only rove_progress with reader ordinary, lagging or humidity is exposed. A live prefix may be unavailable, incomplete or older than the writer. No uncommitted queue is visible. Closed reads additionally reconcile two bounded cuts against RN1 and all three event and marker pairs. Offered observes submission completion. Joined can contain rejected or unresolved events. Missing evidence stays null. Counters track log frames, while confirmed tracks processing receipts. current stays unknown even with matching files. No independent witness, physical power-loss, deadline or distributed delivery guarantee. See the included example for exact lifecycle. No prediction, ROS, D6 display or runtime release.


## Live verification / 运行中查询

In terminal A run `python3 -I -B -S tests/room_pause.py` and leave it waiting after it prints the session ID. In terminal B in the same folder run `node examples/room_progress.js live SESSION`. The ordinary prefix should show one confirmation. Enter `continue` in A, wait for exit and run `node examples/room_progress.js closed SESSION` in B. A deliberate pause can cause gaps. This demonstration never retries missed events. On Windows substitute `py -3` for python3.

终端 A 运行 `py -3 -I -B -S tests/room_pause.py`，保留输出的会话编号。终端 B 在同一目录运行 `node examples/room_progress.js live SESSION`，替换编号后核对 ordinary.prefix.confirmed 为 1。回到 A 输入 continue 并等进程退出。B 再用 closed 查询同一编号。暂停期间可能失去后续记录，不能把补读当及时送达。

The dedicated stdio server is `python3 -I -B -S examples/room_progress.py live SESSION`. Its only tool accepts a reader name. Use the included Node client without changing global settings. The SDK itself assumes trusted local programs. No path or command arguments are accepted by the MCP tool. No desktop host claim.

## Files and rollback / 数据与回退

The default example writes build/room-sdk/SESSION.rn1. With evidence it writes build/room-sdk/SESSION/archive.rn1 and three slot directories plus counts. Preserve the entire folder before switching builds. Never merge sessions. Reopen the archive using Preview 1 history as documented in SDK.md. Older clients cannot infer receipt counts from it. Check SHA256SUMS and SBOM.cdx.json before compiling. Extract side by side and retain data separately before removing either source folder.

默认仅写归档，启用证据会增加等待、CPU 和磁盘开销。普通温度示例应有 4 次确认、1 条处理未知、1 条过期。残缺或缺失计数不能解释成零。没有自动补投。切换版本前备份整个 build/room-sdk 目录，旧版可读原始 RN1，不会恢复新回执。只在可信用户目录中解压，禁止并发替换、重定向或混用会话。未签名，校验和用于检测文件变化。
