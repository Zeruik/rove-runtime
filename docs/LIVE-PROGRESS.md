# RLP1 · 订阅中的本地回执进度 / Live receipt progress

## Acceptance plan before execution

One trusted synthetic Room source, six temperature and three humidity records. Same reader capacities, deliberate loss of temperature acknowledgement 2, humidity revocation before acknowledgement 2, lagging reader held until closure. Compare ordinary operation, explicitly enabled immutable in-memory snapshot and explicitly enabled synchronous RDJ1 append. No model or device. A pinned body expectation is known before the session, but no archive bytes are read ahead.

1. Observe progress before first work, between delivery and confirmation and before source completion. Snapshot and independent log queries must agree on every reported transition. No query can dispatch work. Never infer processing from handoff, last acknowledgement or missing history.
2. Revocation freezes the last confirmed sequence. Reject duplicate, wrong-session, wrong-generation, invalid sequence or post-cancel confirmation. Report incomplete tails conservatively. Detect regression relative to an independently retained cursor. Without a cursor, matched file rollback stays undetectable.
3. Bound each reader by both sequence and byte budgets. A full journal stops admitting evidence and surfaces failure. No overwriting earlier facts. Test split writes and reading while the writer is paused. Preserve ordinary source output, original archive, expired and missing sequences.
4. Reconcile only after full RN1 verification. Check the frozen SDK and fixed read-only MCP fixture separately. Use Windows and WSL. Measure bytes for snapshots, final logs, archival output and retained copies separately. Include diagnostic elapsed time for this run only. No rate, deadline or independent custody claim.

The snapshot is volatile. A synchronous append can delay a shared event loop. The intended first use is a short teaching session. No change to released code or default operation.

## 用法 / Run locally

```text
py -3 -I -B -S examples/room_live.py
py -3 -I -B -S examples/room_live.py --mode snapshot
py -3 -I -B -S examples/room_live.py --mode append --reader humidity
py -3 -I -B -S examples/room_live.py --inspect SESSION --reader humidity
```

Linux 用 python3 替换 py -3。在项目根目录运行。SESSION 是追加模式输出的 32 位小写十六进制会话编号。第一行默认普通订阅，不落盘。快照模式逐行输出不可变的进度，进程结束后不保留。追加模式为三个读者分别建立日志，目录固定在 build/room-live/SESSION。--reader 仅筛选进度输出，末行是整次运行摘要。--inspect 可由另一进程只读查询一次。示例很短，验收时在处理第一条前暂停读者，等待独立查询结束。未提供任意路径、命令、网络服务或设备接口。

## Contract

- One trusted writer per initial reader. Pass (expected RN1 body digest, session, reader, kind) to tools.live_progress.Progress. For the fixed synthetic lesson only the expected digest is pinned. The writer does not read the archive ahead. Use push([elapsed_ns, event]) for actual ordered RFM1 handoffs and explicit RDR1 confirmations. Call close in finally. read returns the last immutable View. No callback is run by reading progress.
- through includes gaps and expiry. last_ack is the last individually acknowledged sequence, never a cumulative watermark. confirmed counts explicit receipts. unknown_processing is delivered minus confirmed. pending is the sole sequence still eligible for an immediate ack, or zero. A later handoff can close eligibility without resolving an unknown. Revocation closes eligibility and freezes last_ack. Only generation 1 and clean revocation are supported. A reconnect starts a new session. There is no implicit resume, transfer of confirmations or retry.
- In append mode each RDJ1 frame is synced before its mark. poll reads marks first, then data, and validates the bounded prefix. It counts trailing data without promoting it. A torn marker or inconsistent committed data rejects the read. A visible mark does not establish that the writer's sync returned. Pass a retained Prefix as previous to reject a shorter or changed mark chain. Without an independently retained reference, joint rollback can look like a legitimate earlier stop. current stays unknown and retry stays false.
- An end or revoked view remains provisional. After source completion call Prefix.finish(raw) for full RN1 and RDR1 reconciliation using the existing evidence API. This requires a terminal reader and no unmarked tail. Archive-only rows after revocation remain unknown. An interrupted run may have no archive. Snapshot alone cannot reconstruct individual outcomes. No sender or historical recovery is inferred. Historical reads stay separate.
- Maximum 128 source sequences per reader including gaps, 2048 bytes per event, 131072 combined journal bytes per reader. The writer rejects invalid input and stops on capacity or I/O failure. The example surfaces errors and may terminate the run. It has no automatic rollover or silent fallback. Synchronous fsync and terminal output can block other readers. Polling scans the bounded prefix. The snapshot itself retains only counters and identifiers.

## 实测 / Measured

[Raw results](../evidence/live-progress.jsonl). Each trace row is revision, through, delivered, confirmed, last_ack, unknown_processing, expired, gaps, phase, source seal visible. The final boolean is a test probe only. It does not prove that a reader processed the data. The two modes agreed across 20 sampled states per platform, including the three initial views. An independent process read revision 1 before the first ack and before archive completion. During separate split-write injection, the confirmed counts were 0, 0, 1 before the ack data, after data sync and after mark sync. Fourteen invalid cases were rejected on each platform.

普通温度读者收到 5 条，确认 4 条，最后确认序号 6。第 2 条仍未知，第 4 条过期。湿度第 2 条交付后撤销，最后确认停在第 1 条，第 3 条不能推断送达。慢端 6 条都是缺口。Windows 写入的一次湿度会话由 Windows 和 WSL 命令行分别重读，均为修订 4、送达 2、确认 1、状态 revoked。

|Platform|Ordinary ms|Snapshot ms|Append ms|Three snapshot JSON views|Journal files|RN1 stored with append|
|---|---:|---:|---:|---:|---:|---:|
|Windows|0.617|1.830|32.837|1126 B|5055 B|389 B|
|Ubuntu WSL|0.320|0.986|96.434|1123 B|5057 B|389 B|

Single descriptive timing per mode, without the diagnostic observer. Timed from before monitoring setup through draining and closing the journals, excluding interpreter startup, final archive write, final verification and printing. JSON size is a serialization sample, not resident memory. Snapshot and ordinary keep the same 389 B archive in memory. Append stored 5444/5446 B including RN1. An independent copy of all journal pairs would add 5055/5057 B before custody overhead. This differs from the [earlier post-run export](EVIDENCE-ACCEPTANCE.md) in cancellation timing, history and witness files. No savings or cross-platform speed claim. No physical power-loss or independent durable witness test.

## Reproduction and boundaries

Run `py -3 -I -B -S tests/live_progress.py` with the existing pinned Observation SDK, MCP lab and Evidence v1 ZIPs at the paths in the test. The test reads the frozen SDK's actual Fanout, compares each reader's sealed journal with the frozen evidence API, and checks the nine synthetic archive rows against the original SDK and fixed in-memory MCP queries. MCP continues to report reader outcomes as unknown and does not accept a live session. No external host, ROS, device or release claim. Prediction remains disabled.
