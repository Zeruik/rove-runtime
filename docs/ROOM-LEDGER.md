# RPJ1 · Parameter and observation history / 本地配置与温度记录

**A cold inspection reports closed history only.** It does not contact or change a running node. A new node starts at revision 0 with defaults 100 / 8 ms. An explicit restore demo uses a selected closed session and its expected seal digest to set the desired pair once in a fresh simulation. It never resumes prior callbacks or copies a prior cursor.

[Local module](../examples/room_ledger.py) · [profile](ROOM-PROFILE.md) · [change contract](ROOM-CHANGES.md) · [tests](../tests/room_ledger.py) · [results](../evidence/room-ledger.jsonl) · [inventory](../evidence/room-ledger.cdx.json)

## Local workflow / 本地操作

Follow the RPE1 build instructions in a fresh checkout or isolated Preview 2 copy. Add examples/room_ledger.py alongside room_changes.py and room_profile.py. Use the same trusted profile executable. In Windows PowerShell replace python3 with py -3.

```sh
python3 -I -B -S examples/room_ledger.py record
python3 -I -B -S examples/room_ledger.py inspect SESSION
python3 -I -B -S examples/room_ledger.py inspect SESSION --pin DIGEST
python3 -I -B -S examples/room_ledger.py restore-demo SESSION --pin DIGEST
```

用首次 record 的最后一行中的 session、pin 替换 SESSION、DIGEST。保留最初拿到的摘要供后续核对。只读 inspect 不启动 C++ 节点或生成确认文件。未提供摘要时只能核对目录自洽性。若摘要也来自同一份可回退的目录，无法证明它最新。仅 restore-demo 显式启动另一次合成实验。它不变更原目录。仅接受固定根目录 build/profile-history 下的 32 位小写十六进制会话名。每次新建目录，不清除旧证据。

|阶段 / Stage|事实 / Evidence|
|---|---|
|Start|The C++ process returns a fresh RNP1 session, defaults 100 / 8 and revision 0.|
|Live|Set 10 / 8, start, step and pause. Change 1 at revision 1 is attached to the live reply.|
|Observer stopped|STOP detaches notifications. Two paused updates at revisions 5 and 6 change the pair to 11 / 9 and 12 / 9. STATE and READ recover indices 2 and 3 as history.|
|Resume|WATCH matches the verified snapshot. Resume and collect five more rows. CLOSE at revision 13, parameter head 3.|
|Read only|Independent Python process checks the chain and old RN1 reader. Historical capture times in ms are 10, 22, 34, 46, 58, 70.|
|Explicit restore|Another process opens a new session. New change 1 sets 12 / 9. Six new rows at 12, 24, 36, 48, 60, 72 ms. CLOSE at revision 9. No old receipt or event counts as a new one.|

To inspect **current** state use RPE1 STATE in the owning client and compare session, revision, head and values. Different session means separate histories even if values coincide. A later revision alone does not prove continuity. Equal revisions with differing values are a conflict. Loss of the owner connection leaves current state unknown. No second writer or concurrent client is needed.

## Storage and refusal / 记录与拒绝

One exclusive directory per session. The RPJ1 single-writer profile accepts changed SET pairs, START, PAUSE, STEP and CLOSE, at most 32 revisions and six rows. Identical SET operations are valid in RNP1 but excluded here. Each canonical JSON record binds the prior digest to the operation, delivery type, RNP1 snapshot and RPE1 events. The first digest includes version, fixed node and session. A grouped history entry starts at the next expected revision and covers contiguous changed SET revisions. Eight events is the upstream readback bound. This fixed example groups two. Files are limited to 2,048 bytes each, including grouped records. Larger groups may fail before the upstream limit. At most 32 record files plus the archive and seal per completed session. Session count across invocations is not capped.

Replay validates lifecycle, increasing revisions, old/new pairs, simulation timestamps, exact temperature values and age classification. The archive is standard RN1 without parameter extensions. The separate seal binds its digest, session, revision, head and final record digest. Each write uses exclusive creation, flush and fsync. Existing evidence is never repaired in place. A partial session is not a restoration source. Trusted local storage only. No independent witness, signature, protection against coordinated rollback, power-loss validation, guaranteed atomic multi-file commit or independent multi-client support.

- Missing, truncated, foreign, swapped or overlapping records, bad version, inconsistent pair or seal and incomplete sessions fail closed. During a write a reader may see incomplete evidence. No automatic retry.
- Nine unobserved changes exceed RPE1 history. The writer records evicted and stops. No guessed intermediate state.
- A deliberately discarded response followed by child termination leaves unknown_reply. If the writer also disappears before writing the stop reason, missing closure remains incomplete. Unknown work is never reissued.
- The RPJ1 journal contains synthetic temperatures and configuration only. The original Preview 2 temperature/humidity archive is checked separately, with no new humidity configuration claim.

## Local verification / 本机验证

Run `python3 -I -B -S tests/room_ledger.py` from the source checkout with the pinned ZIP cached as described in RNP1. Windows and Ubuntu under WSL each used a separate kit, C++ build and Python processes. After adding overlapping-file rejection, the Windows observer tests used a fresh copy of the verified build and the final Python sources. Nine damaged copies per platform were refused without changes. Old readers consumed both six-row archives and the original nine-row archive. Both operating systems produced the same original six-row digest. A completed first session used 7,216 file payload bytes, including 297 B RN1 and 6,919 B extra. This excludes filesystem allocation and rereads.

仅本地合成实验。当前没有可用 ROS 环境，不声称 ROS 2 参数服务、参数事件主题、多客户端或实机互操作。普通路径未启用额外日志，预测关闭。原 24 秒超时仍未归因，性能实验继续暂停。未发布新版。

[room/1](ROOM-CLI.md) · PAIR extension replays two RN1 rows per tick. Older STEP records remain readable.
