# ROC1 · Supervisor loss / 主管进程退出后恢复历史

Local research overlay for the unchanged Observation SDK Preview 2. No ROS, prediction, device, service or network. A C++ temperature and humidity publisher continues after the Python process responsible for routing, recording and calling the subscriber exits abruptly. The launcher survives and keeps an independent stream copy on the same volume. Loss of that launcher is outside this proof.

本轮把记录、分发和回调放在被中断的主管进程。另一个存活进程保留本次原始源流。重启后的新进程只能检查或另建历史，不能重放回调。主管退出前的旧档、半写文件、回执和失败目录全部保留。若同时失去源流，不能用相同内容的上一次归档填空。

## Local use / 本地复验

From a checkout, or copy [room_owner.py](../examples/room_owner.py) and [room_paced.cpp](../examples/room_paced.cpp) into a fresh Preview 2 examples directory. Use Python 3.10+ and C++17. In PowerShell use `py -3` for `python3` and output room.exe and paced.exe. Compile only in a fresh working copy.

```sh
g++ -std=c++17 -Iinclude examples/room_observe.cpp -o room
g++ -std=c++17 -Iinclude examples/room_paced.cpp -o paced
python3 -I -B -S examples/room_owner.py simulate --cut callback --receipts
# Replace SESSION with the returned 32 lowercase hex characters.
python3 -I -B -S examples/room_owner.py inspect SESSION
python3 -I -B -S examples/room_owner.py recover SESSION
python3 -I -B -S examples/room_owner.py inspect SESSION
```

默认 simulate 不记录处理回执。--receipts 显式开启。每次新建 build/owner-recovery/SESSION。仅对已停止的会话串行检查。inspect 只读，recover 核对会话、源流结构与 CRC、固定档案摘要、旧 SDK 的历史解析、原始前缀和回执。完整提交直接读取 live.rn1。其他合格状态只新增 recovered.rn1，保留原状态。已有恢复副本须逐字节一致。对未知结果不补写、不自动重试。若恢复本身中断留下 recovery.part，保留目录，拒绝覆盖。测试专用 probe 只供独立核对，不能用于恢复判断。

## Results / 双平台结果

[21 attempts including the timeout](../evidence/room-owner.jsonl) · [harness](../tests/room_owner.py) · [overlay inventory](../evidence/room-owner.cdx.json) · [earlier recorder cuts](ROOM-CUTS.md).

Each platform completed two normal controls and eight deliberate exits. Windows completed all ten on the first pass. Linux under WSL on a shared drive completed eight before a 24 s timeout on the first renamed recovery. A subsequent read-only process saw nine rows, eight confirmations, no commit and no recovered file. Cause unknown. That session remains unchanged. Two **new** sessions completed renamed and committed with the original timeout. No uninterrupted Linux suite pass claimed.

|Cut / 中断点|Complete live rows|Confirmed with receipts|Original state|Historical rows after successful recovery|
|---|---:|---:|---|---:|
|normal|9|8|committed|9|
|torn row 3|2|2|truncated|9|
|intent before callback 3|3|2|prefix|9|
|callback 3 before receipt|3|2|prefix|9|
|receipt 3|3|3|prefix|9|
|sealed temporary|9|8|uncommitted|9|
|renamed before marker|9|8|renamed_unknown|9|
|after marker|9|8|committed|9|

The normal and callback cuts also ran without receipts, with zero processing confirmations. Probe 3 was absent at intent and present at callback, yet both have the same two confirmations. Unknown means no positive processing evidence, including never attempted rows. Row 6 exceeded the synthetic 8 ms visibility budget and was skipped. The expiry flag is separate. Each successful session used two fresh recover processes and a second live grant refusal. No repeated callback in probe files. Early exits preceded the next 1 s source group. Host times are elapsed ns from source request, not sensor timestamps.

每端另测 8 个隔离副本。错会话、源缺失、源截断、旧代回执、原记录损坏和恢复副本损坏均拒绝且未改文件。删除第 3 条回执后仅确认 1、2，移除探针不改变 3 条确认。完整历史与旧档均为 389 B，SHA-256 为 `820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f`。相同内容不能证明同一会话。

Normal retained file payload totals 1,522 B without receipts or 2,290 B with them, including prior, spool (529 B), claim, probe and commit. Callback cut with receipts grows from 1,331 to 1,720 B on recovery. Pipe counts cover the paced source exchange (491 B) and owner input (92 or 313 B), excluding the separate prior fixture, CLI, filesystem metadata and rereads. No savings claim. Single-use trusted sessions, bounded nine rows, at most 24 retained files under 4 KiB per successful fixture. No simultaneous writers, independent rollback witness, physical power loss, distributed exactly-once, live takeover or timing guarantee.

Run `python3 -I -B -S tests/room_owner.py` with the original ZIP cached at `build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip`. The harness pins its hash, unpacks a new copy, compiles C++ separately, verifies package bytes again and keeps all sessions under build/roc1. Windows used MinGW and Linux used Ubuntu under WSL. No hosted jobs or release.

[Follow-up diagnostics](ROOM-IPC.md) · Optional --trace, injected stalls and retained timeout.
