# Bounded room history model / 有限事件核对

[Reference and runner](../tests/room_read_model.py) · [Implementation](../tests/room_read_cut.py) · [Before](../evidence/room-model-before.jsonl) · [After](../evidence/room-model.jsonl) · [Run](https://github.com/Zeruik/rove-runtime/actions/runs/52489841757)

## Counterexample / 反例

At b633996 a reserved operation key alone let the observer accept a history receipt while the gate was idle. A two-event counterexample cancelled operation 2, suppressed its true reply and presented a history reply. The gate stayed cancelled but the observer reported success. The reverse mismatch was also possible. Five actual failures are preserved. A false receipt here was injected directly into the trusted local example. No spontaneous production or network fault was observed.

修复限定在本地 OperationBook。首份回执在同一把锁下核对会话、读者、激活期、操作编号及该操作在 Gate 中的实际终态。尚未提交时拒绝确认，状态矛盾时返回冲突。回执不会创建提交记录。无回执时不得从内部终态推断客户端已知。旧的跨会话历史注记仍由单独的 ReceiptBook 示例处理。

## Independent rules / 独立规则

The oracle state is (generation, two internal outcomes, two observed outcomes). Each slot starts idle and unknown. Gate admission, copying and finalization are grouped into one modeled read. Each prefix compares outcome, observer state, admission count, exact returned tuples and unchanged input. The oracle never reads implementation state to choose its next state.

|Event|Expected effect|
|---|---|
|read2, read3|First admission commits history. Duplicate IDs return no rows.|
|cancel2|Confirm cancellation at the copy checkpoint. No rows.|
|request2|Record intent only. The read may commit in this schedule.|
|history2, history3, cancelled2|Only matching terminal evidence may update the corresponding unknown slot.|
|drop|No reply and no automatic work.|
|reopen|New activation, sealed source and observer. Reset current slots.|
|old2|Prior ticket cannot affect the new observer.|

Enumerate every length 1–4 string from those ten events, with at most one reopen and old2 only after reopen. One trusted reader A, IDs 2 and 3, 12 immutable synthetic tuples. No solver or randomized search. These 7,380 traces include prefixes and equivalent states. This is bounded differential testing. It cannot establish arbitrary interleavings, restarts, remote receipts, independent authentication, or formal correctness. The prior threaded cancellation and late-receipt tests remain separate.

## Recheck / 复核

Use Python 3 with `-I -B -S tests/room_read_model.py` for the small standalone synthetic example. Windows and WSL also ran `tests/room_parameters_stage.py` against the two staged SDK histories. Native job 162384949684 at 20b8858 ran the pure checker during Linux staging and inside the isolated Humble and Jazzy fixtures. The model runs before native transitions, without ROS calls. Noetic exercised only the old echo. In the JSONL export platform is named distro, linux denotes staging and sdkRevision preserves the separate SDK revision. No new package.
