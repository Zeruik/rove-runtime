# RSC1 · When a local subscriber disappears / 订阅进程退出后的恢复

**Only a surviving owner may attach a new reader generation.** The old callback result stays unknown. A later historical read never invokes the callback. A new recording starts a new session. This lab intentionally interrupts a local synthetic consumer. It does not change ordinary SDK defaults.

## Try it / 本地示例

Use Python 3.10+, a C++17 compiler and this checkout. For the unmodified [Preview 2 package](ROOM-SDK.md) instead, add only [room_lifecycle.py](../examples/room_lifecycle.py), [room_resume.py](../examples/room_resume.py), [room_paced.cpp](../examples/room_paced.cpp) and [room_consumer.cpp](../examples/room_consumer.cpp) under examples. Compile inside the trusted checkout or fresh extraction. No other binaries, plugins or services required.

```sh
g++ -std=c++17 -Iinclude examples/room_paced.cpp -o paced
g++ -std=c++17 examples/room_consumer.cpp -o consumer
python3 -I -B -S examples/room_resume.py
python3 -I -B -S examples/room_resume.py --rejoin
python3 -I -B -S examples/room_resume.py --rejoin --evidence
```

Windows PowerShell with MinGW / Windows 用户

```powershell
g++ -std=c++17 -Iinclude examples/room_paced.cpp -o paced.exe
g++ -std=c++17 examples/room_consumer.cpp -o consumer.exe
py -3 -I -B -S examples/room_resume.py
py -3 -I -B -S examples/room_resume.py --rejoin
py -3 -I -B -S examples/room_resume.py --rejoin --evidence
```

Each invocation creates a new session. The default demonstration revokes the temperature slot when its first process exits. The --rejoin flag authorizes one replacement for future samples only. --evidence requests volatile DONE responses and ticket classification. No persistent receipt journal. The 389-byte RN1 recording remains at build/room-resume/SESSION.rn1. Use the original SDK history API on completed recordings. Inspect the result before drawing conclusions about delivery.

每次启动生成独立会话。默认演示在第一个温度进程退出后撤销订阅。显式 --rejoin 仅允许同一存活会话内的新代次接收后续观测。--evidence 增加内存回执，不保存持久处理进度。运行失败时不自动重试。历史只供回看，不能把未确认回调重新提交。

## Lifecycle contract / 生命周期

1. The finite producer follows Preview 2 RGD1 and emits the same RN1 rows. It waits 500 ms **of host time** between sample groups, independent of downstream status. The source timestamps remain the original 10 ms simulation steps. The Python Session owns the archive and two queues of capacity two. Humidity drains separately. Only the temperature callback runs in the replaceable process.
2. One outstanding handoff per process. A fixed handshake binds the trusted pipe to session, temperature kind and generation. Each ENTER acknowledges entry only. The generation-1 consumer deliberately exits with code 37 after entering sequence 2 and before returning a processing receipt. An exit later than or equal to 1 s from before the owner grants the stream fails the fixture. Two independent 500 ms source waits put temperature 3 after this boundary. No source barrier depends on subscriber acknowledgements.
3. Without permission to rejoin, cancel and report the revoked tail 3–6. With permission, detach, wait for the independent humidity reader to observe humidity 2 (following temperature 3), then open a new process and reconnect before 1.5 s. Fail the exercise on a missed window. The old generation ticket is stale. The new generation must see gap 3 with offline count 1, expired 4 and fresh simulated 5 and 6. An unexpected duplicate, hang, bad frame or missing tail fails closed. No replay of 2 or 3 to either callback.
4. The owner retains its session until source receipt and verified history. All three humidity values must arrive. Processing is unknown without receipts. With receipts, 1, 5 and 6 have checked local sum replies. Temperature 2 remains unknown, 3 and 4 have no processing tickets. Never infer execution from the archive. The C++ consumer rejects wrong-session, old-generation and earlier-sequence frames before entering the replacement callback.
5. Trust is limited to this local owner and fixed binaries. The API does not survive owner death or power loss. It cannot authenticate a peer, recover revoked work, guarantee exactly-once delivery or ensure physical display deadlines. See [RSR1](ROOM-RESTART.md) for separate closed-session evidence. The two examples do not share cursors or trace formats. No ROS, networking, prediction or device path is involved.

## Acceptance and cost / 验收与开销

From the source root, run `python3 -I -B -S tests/room_resume.py` with g++ on PATH. The [harness](../tests/room_resume.py) verifies the original SDK ZIP digest, manifest and embedded SBOM, builds the C++ examples separately and compares all three recordings byte-for-byte with the original Preview 2 publisher through the prior RSR1 path. Every original package entry is checked again after testing. No change to the old APIs or package.

[Local Windows and WSL results](../evidence/room-resume.jsonl). The two rejoin modes have identical source data and callback coverage. The revoked arm is a lifecycle control, not an equal-delivery comparison.

| Local mode | Temperature callback entries | Consumer pipe B | Report B | Total logical B |
|---|---|---:|---:|---:|
| Revoke | 1, 2 | 252 | 485 | 2395 |
| Rejoin | 1, 2, 5, 6 | 504 | 528 | 2690 |
| Rejoin with receipts | 1, 2, 5, 6 | 648 | 595 | 2901 |

Totals include the source pipe (491 B), three archive passes (write, SDK history read, full-file hash, 1167 B), callback pipe and JSON stdout. Report length varies with decimal host timestamps. Receipt mode added 144 callback-pipe bytes and 67 report bytes locally. These are application bytes, excluding process launch, framing by the operating system, metadata, compiler, test harness and physical storage costs. Host timestamps start before Session.start and stop at source completion. They are ordering checks, not a CPU or speed benchmark.

温度第 2 条只有进入证据，处理结果未知。重连后第 3 条是离线缺口，第 4 条在模拟时钟下过期，第 5、6 条交给新进程。湿度 3 条均正常交付，9 条原始历史完整。仅订阅进程退出，记录进程与发布源全程存活。结果不涉及真实机器人、硬实时、全量 ROS 兼容或性能领先。

[Scoped hosted run](https://github.com/Zeruik/rove-runtime/actions/runs/52459764420) on 3197f8a · [Windows and Ubuntu results](../evidence/room-resume-ci.jsonl) · [Supplementary SBOM](../evidence/room-resume.cdx.json). Native MSVC and GCC jobs used the exact regenerated Preview 2 package. Both passed the same three arms and refusals. The resume_only workflow intentionally skipped ROS and runtime release checks. Local WSL used Ubuntu-demo with its pre-existing configuration warning.
