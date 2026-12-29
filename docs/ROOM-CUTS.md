# RRC1 · Source, recorder and subscriber interruption / 记录器中断与源连续性

**A completed source does not guarantee a complete recording.** Preserve the previous verified history. Never fill a hole from a prior session or call a subscriber again to obtain a missing acknowledgement.

## Reproduce / 复验

This source-only lab intentionally exits selected child processes. Use a trusted local checkout with Python 3.10+ and C++17. For a fresh [Preview 2 SDK](ROOM-SDK.md) extraction, copy only [room_paced.cpp](../examples/room_paced.cpp), [room_cuts.py](../examples/room_cuts.py), [room_cut_worker.py](../examples/room_cut_worker.py) and [room_scan.py](../examples/room_scan.py) into examples. No installation or external service.

```sh
g++ -std=c++17 -Iinclude examples/room_paced.cpp -o paced
python3 -I -B -S examples/room_cuts.py
python3 -I -B -S examples/room_cuts.py --case writer-rename --evidence
python3 -I -B -S examples/room_cuts.py --case both-after --evidence
```

Windows PowerShell with MinGW

```powershell
g++ -std=c++17 -Iinclude examples/room_paced.cpp -o paced.exe
py -3 -I -B -S examples/room_cuts.py
py -3 -I -B -S examples/room_cuts.py --case writer-before
py -3 -I -B -S examples/room_cuts.py --case both-before --evidence
```

Each invocation uses its own temporary directory under build/room-cuts and discards the synthetic files after verification. The JSON on stdout is the result. The prior archive is an independently generated copy of the fixed fixture, verified before use and again in a new process. No pre-existing user archive is accessed. The default normal run has no injected exit or optional processing replies. The fault options explicitly authorize one new generation of the failed roles, for future rows only. A failed window exits nonzero and never triggers an automatic retry.

每次实验仅使用项目内独立临时目录。默认普通模式不注入故障，也不要求处理确认。指定故障时只替换中断的进程，绝不重做早先未确认的回调。临时档案在验证后清理，不用于保存用户数据。输出中的 sourceRows 表示源流完整性，priorRows 和 currentRows 表示两个不同会话的历史可读性，currentRows 为 null 时严禁当成完整记录。

## Contract / 状态判定

The existing paced C++ producer never waits for downstream receipts. A surviving Python owner checks descriptors, state, exact source body digest, trailer CRC and EOF. It dispatches to two separate processes via bounded, fixed records. There is at most one outstanding request per role, nine source rows, 128 bytes per worker frame and no work backlog beyond the fixed lab stream. The owner awaits handoffs sequentially. A slow reader can delay dispatch. This is not a performance isolation claim.

Arrays follow source order T1, H1, T2, T3, H2, T4, T5, H3, T6. Temperature and humidity sequence spaces are separate. The target is T2 (third row). Affected workers exit before one second from the owner grant. Each replacement starts only after the old workers exit. A standby has no data route until T3 and H2 have passed. Rejoin must occur before 1.5 seconds. T4 then reaches the exclusive 8 ms simulated age threshold. The recorder still stores expired measurements. The subscriber withholds T4. Host pacing and simulated times are separate. Unexpected exit, delay or protocol mismatch fails the lab.

| Case | T2 file after independent scan | T2 write reply | T2 callback with evidence | Current RN1 |
|---|---|---|---|---|
| normal | committed | ack | confirmed | 9 |
| subscriber-before / subscriber-after | committed | ack | entered_unknown | 9 |
| writer-torn | truncated | unknown | confirmed | unavailable |
| writer-before | uncommitted | unknown | confirmed | unavailable |
| writer-rename | committed | unknown | confirmed | unavailable |
| writer-after | committed | ack | confirmed | unavailable |
| both-before | uncommitted | unknown | entered_unknown | unavailable |
| both-after | committed | ack | entered_unknown | unavailable |

* Before means the subscriber exits before T2 is handed to the recorder, or the recorder exits after syncing its complete temporary file but before rename. In both-before the subscriber exits first. Torn leaves a deliberately short, synced temporary file. Rename exits after publishing a complete row but before sending STORED. After exits follow a checked STORED reply. In both-after the writer exits first.
* **states** describes files only. Every record contains the owner session, writer epoch and source ordinal. A different process compares exact bytes against the trusted prior fixture and checks epoch transitions. A row is committed here only in the sense of a verified final filename after close. File sync and same-folder rename do not prove physical persistence. No authentication, rollback defense, independent storage witness or whole-machine crash test.
* **writeAck** describes replies the surviving owner received. The worker writes with exclusive creation and confirms only after rename. A complete row without a reply stays unknown to that channel. The owner compacts only nine acknowledged current rows into the exact RN1 format. It never uses prior bytes as input to compaction. Source and prior remain nine rows even when only six or seven final row files are readable in the interrupted recording.
* **subscription** marks callback entry, missing rows, expiry and optional confirmed local conversion. There is no DONE for interrupted work. A gap affects only the interrupted role. The optional reply is checked in the current process and never becomes a durable replay instruction. A second invocation is a new experiment, not continuation of an earlier live session.

## Validation and cost / 验收与成本

From a source checkout run `python3 -I -B -S tests/room_cuts.py`. The [test harness](../tests/room_cuts.py) verifies the pinned SDK ZIP, original manifest and embedded SBOM, runs the unchanged ordinary SDK producer and independently verifies its 389-byte archive. A fresh scanner rejects truncated prior history, a copied whole archive without its own fragments, a damaged final row, a foreign owner, a wrong generation and an oversized fragment. The original package entries are checked again after testing. [Supplementary file SBOM](../evidence/room-cuts.cdx.json).

[Initial outcomes](../evidence/room-cuts-initial.jsonl) · The first Windows handshake failed because the new reader reversed topic and kind. After correction, sequential replacement after H2 missed the 1.5 s bound in the first Windows both-before run. No timestamp was emitted on failure. WSL completed that design. Concurrent standby preparation moved earlier without changing the cutoff or gap. Do not infer guaranteed deadlines from successful runs.

[Final local results](../evidence/room-cuts.jsonl) · Windows and Ubuntu-demo WSL on one host. The latter retained an existing WSL configuration warning. Each completed 12 runs and six file rejections.

| Scenario | Windows ordinary / evidence B | WSL ordinary / evidence B | Stored B in each mode |
|---|---:|---:|---:|
| Normal | 8004 / 8387 | 8003 / 8386 | 1464 |
| Both before | 5402 / 5642 | 5401 / 5641 | 919 |
| Both after | 5442 / 5682 | 5441 / 5681 | 919 |

Logical total includes all three protocol pipes, scanner output, JSON stdout and file reads and writes. File accounting includes creation of the independent prior, fragments, compacted file when available, scanner reads, compaction input and RN1 rereads. It excludes process launch arguments, OS buffers, allocation and directory metadata. Decimal timing fields and platform line endings affect bytes. Scanner limits are 12 files and 512 B per file. The fixed writer creates at most 11 files, with an additional 2048 B total acceptance limit. Per-run counts exclude build inputs and test setup. No fair saving can be inferred from a smaller incomplete session.

原始源完整、文件提交、写入回执与订阅处理是四个独立事实。中断方漏掉温度 3、湿度 2，未中断方继续工作。温度 4 在模拟时钟中过期，仍应记录。记录器只要出现缺口就拒绝生成完整新档案。文件已改名但缺写入回执时，文件可核对，回执仍未知。旧档未被替换，未进行断电、外网、设备或控制测试。保留此前 [RSC1](ROOM-RESUME.md) 证据和 D6 拒发结论。

[Hosted run 52460844830](https://github.com/Zeruik/rove-runtime/actions/runs/52460844830) · [24 hosted records](../evidence/room-cuts-ci.jsonl) on 3097095. Windows MSVC and Ubuntu GCC each passed all twelve arms and six negative checks. All file states, replies, subscriber outcomes, archive counts and protocol byte counts matched their local counterparts. The cuts_only job skips unrelated runtime and ROS checks. No release.
