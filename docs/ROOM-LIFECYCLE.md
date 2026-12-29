# RSL1 · Ordinary room subscription lifecycle / 普通观测订阅生命周期

Source overlay for the [unchanged Observation SDK Preview 2](ROOM-SDK.md). One trusted C++17 synthetic room producer, one Python asyncio owner, fixed temperature and humidity topics, optional in-memory processing tickets. No ROS, hint, MCP, device or network dependency. No new release.

## Try it / 本地运行

From the repository root use Python 3.10+ and a C++17 compiler. Alternatively unpack the original [Preview 2 SDK ZIP](https://github.com/Zeruik/rove-runtime/releases/tag/sdk-observation-v1-preview.2) into a fresh directory and copy only the following five additions from this revision, preserving paths. No existing files are replaced.

* [Python subscription and CLI](../examples/room_lifecycle.py)
* [Header-only C++ reader](../include/rove/room_lifecycle.hpp) and [C++ trace verifier](../examples/room_receipt.cpp)
* [Async lifecycle checks](../tests/room_lifecycle.py) and [trace checks](../tests/room_trace.py)

Linux / 在解压目录或源码根目录执行

```sh
g++ -std=c++17 -Iinclude examples/room_observe.cpp -o room
g++ -std=c++17 -Iinclude examples/room_receipt.cpp -o verify
python3 -I -B -S examples/room_lifecycle.py
python3 -I -B -S examples/room_lifecycle.py --exercise --receipts
python3 -I -B -S examples/room_lifecycle.py --exercise --receipts --trace | ./verify
python3 -I -B -S tests/room_lifecycle.py
python3 -I -B -S tests/room_trace.py
```

Windows PowerShell / MinGW

```powershell
g++ -std=c++17 -Iinclude examples/room_observe.cpp -o room.exe
g++ -std=c++17 -Iinclude examples/room_receipt.cpp -o verify.exe
py -3 -I -B -S examples/room_lifecycle.py
py -3 -I -B -S examples/room_lifecycle.py --exercise --receipts
py -3 -I -B -S examples/room_lifecycle.py --exercise --receipts --trace | .\verify.exe
py -3 -I -B -S tests/room_lifecycle.py
py -3 -I -B -S tests/room_trace.py
```

Each example opens a new local producer session. Keep only trusted binaries in the working directory. The default prints JSON and retains the original RN1 recording under `build/room-lifecycle/<session>.rn1`. No receipt file. The exercise should end with temperature closed, humidity cancelled, two unknown tickets and a fully readable nine-row archive. If the source fails, abandon that session. Never automatically repeat uncertain work. The C++ verifier consumes the **completed** diagnostic trace, not the live transport.

默认只订阅并保留原始归档。显式使用 --receipts 才分配处理回执表。--exercise 演示断开、重连和撤销。每次启动均为独立会话。原始档案不含读者确认，重放只返回历史。未确认的结果保留未知，不自动重做。旧包不自带上述五个新增文件。

## API and semantics / 接口语义

Inside an open SDK Session, before start, construct `Subscription(owner, "temperature", 1, receipts=True, capacity=6)`. Use kind 2 and name humidity for the other route. Call `owner.start(path)` once. Drain readers concurrently on the same event loop. For each `e = await sub.read()` handle gap ranges and expired records separately. Only after local application processing of an observation call `sub.confirm(e["ticket"])`. The example counts appending a value to a list as processing and intentionally withholds two confirmations during the exercise. Inspect `sub.results()` for a copy. Await owner.finish() and verify the source receipt before using history. The fixed source produces at most six temperature and three humidity records. Queue capacity is 1–64, overflow is explicit, one waiter per reader.

| Operation | Result |
|---|---|
| Ordinary read | Observation, explicit gap, expired or verified end. No ticket by default. |
| detach then reconnect | Seal pending tickets unknown. Wait for an outstanding read to exit. Rejoin the same slot in the active owner with generation +1. Resume after the previous cursor, expose missing ranges, never replay handed-out work. |
| cancel | Revoke the active slot permanently, wake its waiter, seal pending unknown. Repeated cancellation returns duplicate. A cancelled waiter task invalidates the reader. |
| end | Close only at accounted tail. Unconfirmed stays unknown. Neither closed nor cancelled slots reconnect. Leaving an owner with an undrained slot makes that slot unknown. |
| history | Separate full archive verification and read. A cancelled reader does not gain replay rights. The trusted recording owner may inspect the archive. No ticket, callback, live delivery or new acknowledgement. |

A ticket consists of session UUID hex, reader, kind, generation and sequence. No identity is inferred from timestamps. Within an active generation the first pending confirmation returns confirmed, a repeat returns duplicate. Wrong owner, stale generation, inactive and not_delivered cannot advance the ledger. Session labels are trusted local correlation only. No persisted deduplication across process restart, distributed exactly-once, independent authentication or crash durability. The new Python adapter uses the Preview 2 identity helper. It depends on that version's internal owner implementation.

The C++ API `rove::room::v1::Reader` is an independent state checker. Call consume for each lifecycle event and confirm for a processing ticket. The trace maps kind 1 to temperature and 2 to humidity, one slot each. RSL1 header contains session and receipt flag. Each row repeats session, kind, generation, event and sequence or cursor. Gaps expand to one row per missing sequence. The END line carries the known body digest. The verifier checks terminal states, scope, continuity, outcomes and EOF. It does not authenticate the writer, prove that work occurred or recompute archive contents from an event trace. Python separately verifies the full recording. No clock re-mapping or shared ROS-topic correlation was tested. Previous [ROS scope](ROOM-ENVELOPE.md) and D6 rejection stand.

## Local acceptance / 本地验收

Original ZIP SHA-256 `a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367`. Separate extractions on Windows and WSL Ubuntu-demo on one host drive. Both compiled the original publisher and new verifier locally. All 32 original entries matched the ZIP after testing. [Results](../evidence/room-lifecycle.jsonl).

* Ordinary mode handed out five temperature and three humidity observations. Temperature 4 expired. History contained all nine. No receipt ledger.
* Exercise detached after temperature 2 and resumed with temperature 3. Humidity 2 was handed out before cancellation. Those two pending results stayed unknown. Temperature 4 stayed expired. The two verified exercise traces ended with two unknown tickets. A slow reader with a single slot separately reported a gap. Independent sessions with identical archive bytes refused each other's tickets.
* Each platform rejected ten trace mutations including foreign session, re-labelled stale, inactive and duplicate acknowledgements, wrong generation, discontinuity, premature close, truncation, extra tail and bad version. Normalized diagnostic text measured 654 B ordinary and 1135 B exercise. These are different scenarios, not a performance comparison. RN1 remained 389 B in each.
* WSL reported its existing configuration warning. No native Linux CI, packaging release, physical device or ROS regression run for this source-only overlay. Candidate evaluation still needs hosted builds and full release checks.

两平台旧包各自编译运行通过。普通交付 8 条，温度第 4 条过期，历史 9 条。练习模式中温度第 2 条断开、湿度第 2 条撤销，结果均未知。重连仅指同一会话内的新读者代次，进程重开使用新会话。没有持久去重、真实身份认证或硬实时保证。
