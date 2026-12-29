# RSR1 · Reopen room history / 跨进程续读

**Ordinary recording stays the default.** The owner closes the synthetic C++ producer. New Python processes can page through verified RN1 history and optionally inspect prior processing tickets. A page never invokes a live handler. Start a new producer explicitly for a new session. This source overlay does not resume a live subscription across process death.

## Run locally / 本地使用

Use the source checkout or add [room_restart.py](../examples/room_restart.py) alongside **this revision's five [RSL1 files](ROOM-LIFECYCLE.md)** in a fresh Preview 2 extraction. The updated room_lifecycle.py adds internal pipe accounting. No original ZIP entries change. Compile room and verify following the RSL1 instructions. Only use your own compiled fixtures in a trusted working folder.

Windows PowerShell

```powershell
$plain = py -3 -I -B -S examples/room_restart.py record | ConvertFrom-Json
py -3 -I -B -S examples/room_restart.py read $plain.cursor
$run = py -3 -I -B -S examples/room_restart.py record --evidence | ConvertFrom-Json
$page = py -3 -I -B -S examples/room_restart.py read $run.cursor | ConvertFrom-Json
$page.records
py -3 -I -B -S examples/room_restart.py read $page.next
py -3 -I -B -S examples/room_restart.py trace $run.cursor | .\verify.exe
```

Linux · replace CURSOR with the exact record output and NEXT with each returned next value. Stop at null.

```sh
python3 -I -B -S examples/room_restart.py record
python3 -I -B -S examples/room_restart.py record --evidence
python3 -I -B -S examples/room_restart.py read CURSOR
python3 -I -B -S examples/room_restart.py read NEXT
python3 -I -B -S examples/room_restart.py trace CURSOR | ./verify
```

每次 record 都生成新会话。默认只保留 389 B 归档。需要核对旧处理结果时，从一开始显式使用 --evidence，单独保存返回的 cursor。read 每次只读 3 条历史，按 next 继续，null 表示结束。重复读取同一页不触发处理。trace 仅导出已核对的旧回执流供 C++ 检查。不要用检查失败或缺失的回执自动重做。禁止在不可信、并发替换文件的目录中使用。

## Contract

* The fixed local root is build/room-lifecycle. RSR1:SESSION:DIGEST:OFFSET admits one lowercase 32-hex owner ID, a lowercase SHA-256 pin or a dash for ordinary history, and offsets 0, 3 or 6. The continuation is a caller-held page selector. It is neither an authorization token nor a current progress witness. Old offsets deliberately reread history. A different valid cursor explicitly selects that other session.
* The writer uses queues of six, detaches temperature after sequence 2 and reconnects with generation 2. Humidity cancels after sequence 2. It seals receipts only after the owner verifies the source completion, reads back the archive and checks the exact exercise and ticket ledger. The optional trace is flushed and file-synced in a private pending name before a same-folder rename. There is no per-observation persistent progress. Interrupted work may leave only a partial archive or pending file. No directory durability, hostile writer, independent witness or physical power-loss guarantee.
* Read requires exactly the 389 B fixed room archive, valid framing, body digest and whole-file digest. RN1 has no session identifier. Identical valid archive copies cannot establish the writer. The optional trace must additionally match the held digest, session on every event and exact per-reader lifecycle including generation, duplicate, stale and inactive outcomes. This only supports the specified exercise. The C++ checker independently checks transitions and termination, not data provenance.
* Off, missing or rejected evidence yields unknown processing and no generation for all archived rows. A bad archive or malformed selector fails with exit 2. A matched trace retains five original confirmations. The other four records are temperature 2 detached, humidity 2 cancelled, temperature 4 expired and humidity 3 never handed out. Only the first two have unknown **tickets**. None may become a new confirmation by reading history. Missing files, stale pins and mismatched sessions cannot reconstruct outcomes. Joint rollback of an old cursor and matching files cannot be detected. No cross-session deduplication, authentication or automatic retry.

## Evidence / 验收证据

[Harness](../tests/room_restart.py) · [local results](../evidence/room-restart.jsonl) · [hosted results](../evidence/room-restart-ci.jsonl) · [Windows and Ubuntu CI](https://github.com/Zeruik/rove-runtime/actions/runs/52459067562) at c4ef0eb · [supplementary file SBOM](../evidence/room-restart.cdx.json).

From the source tree run `python3 -I -B -S tests/room_restart.py` with g++ available. Windows local MinGW uses py -3. Local Windows and WSL used the previously downloaded original ZIP. Hosted Windows MSVC and Ubuntu GCC reproduced the same pinned ZIP from source. All verified its SHA-256, manifest, embedded file SBOM and original entries after tests. The optional restart_only workflow skips other runtime and ROS tests. Existing ROS limits and D6 rejection stand.

Each run exercised one ordinary and two independent opt-in sessions with identical input data. Each session used a new writer and three separate page-reader processes. A separate fault child exited with code 37 between file sync and rename. Fresh readback found missing evidence, ignored the pending file and refused trace export. Seven wrong or damaged sidecars were rejected, two missing cases remained unknown and five invalid reads failed. The first Windows harness caught inconsistent exit code 1 on malformed input, corrected to 2 before the reported runs.

| Per nine rows, logical B | Ordinary | Evidence |
|---|---:|---:|
| Stored archive plus optional trace | 389 | 1524 |
| Write and all file reads | 3890 | 8430 |
| Original producer pipe, both directions | 491 | 491 |
| Four JSON stdout responses | 2404 | 2602 |
| Three input cursors | 123 | 312 |
| Total, storage already counted in writes | 6908 | 11835 |

Writer reads the archive three times including the old lesson. Each reader checks framing and full digest in two passes and reads the optional trace once. Separate optional C++ verification adds a 104 B selector, 1913 B file reads, one 1135 B trace stream and 44 B Linux or 45 B Windows reply. No command names, interpreter or executable loading, filesystem metadata, allocation, test setup or fault runs in totals. Single workflow elapsed samples include process startup. No CPU, network or general speed claim.

两端本地实测及托管 Windows、Ubuntu 的上述逻辑字节一致。旧包原文件保持不变。两条交付后未确认，另外两条没有交付回执，因此 9 条历史中有 5 条可核对处理成功，4 条不能确认。历史位置与处理进度严格分开。此为实验源码，无付费依赖、无设备操作、未发布新包。
