# RLC1 · Recovered counters / 重启时的计数

## Pre-run contract

Fixed room fixture and original three RLA1 slots. Use two explicit observation points after all reader offers and after the joined writer and archive close. Keep the submission path free of metadata I/O. Compare a bounded, two-record local journal to a single separately retained snapshot of the same final cut. Record file and transfer sizes, write time, unknowns and refusals. The independent holder is a local test supervisor, isolated from injected file changes only.

Before the final cut, only historical counts observed at the earlier cut can be reported. Missing evidence never means zero rejections. An observed terminal receipt is not evidence that every admission was processed. Require a matching session, scope, archive and exact per-reader journal bytes before exposing a joined cut. Reject malformed counters and mismatches. Unknown work must never be dispatched.

Test a held writer, queue saturation, revocation, actual child process exits, lost evidence, stale and inconsistent snapshots, partial frames, matched file rollback and reader isolation. Reconcile the original SDK, offline evidence API and MCP room queries. No network, hardware, action, uncontrolled path, remote witness or power failure claims. Keep prediction disabled and ordinary mode unchanged.

## 本地操作 / Local use

Run from the checkout with Python 3.12 on Windows. Replace `py -3` with `python3` on Linux. Copy only the generated 32-character session ID into the second command.

```text
py -3 -I -B -S examples/room_live.py --mode async --counts
py -3 -I -B -S examples/room_live.py --inspect SESSION --counts
py -3 -I -B -S tests/recovery_counts.py
```

默认普通订阅不写证据。显式选择异步和计数后，每个合成会话只创建一份 counts 文件，最多两条，每条上限 2048 B。第一条是三位读者结束提交时的快照，可能在真正写入前就已经过时。第二条只在后台写线程退出、权威档案落盘、三个读者的事件和提交标记复核后追加。每次写入均调用 flush 和 fsync。计数写盘和核验增加收尾等待，读者提交路径不等待计数文件。单写者、静止目录、同机可信输入。不要在写入过程中用冷读结果替代实时进度。

`offered` and `joined` are historical samples. For each reader, accepted = committed + pending + unknown. Rejected offers are separate. These are journal events, including acknowledgements and terminal events. Only confirmed counts processing receipts. A zero storage unknown count cannot resolve missing processing acknowledgements. A joined writer can have incomplete evidence. No counter recovers event payloads. An absent cut has null facts. The reader never dispatches work, and always returns current unknown and retry false.

`tools.recovery_counts.inspect(root, scope, retained)` accepts optional independently held bytes from the owner's cut sink. A prefix alone never qualifies as a final record. A stale reference, conflicting final records, an invalid reference or mismatched journal withholds joined counts. A separately retained final can replace missing or damaged local counters only after matching the archive and all six journal files. A valid local pair without an external copy describes only that saved cut. Session binding and checksums catch accidental mismatch. They cannot establish authorship, latest progress or common rollback. The lab holder kept bytes in memory and timed a sibling file on the same volume. No independent durable store or physical power-loss verification.

## Results / 实测

[Windows and WSL records](../evidence/recovery-counts.jsonl) · frozen packages as in [RLA1](ASYNC-EVIDENCE.md). The test needs those three locally staged ZIPs. The example uses the checkout alone. Both CLI cold reads returned matched_cut. The Windows and WSL processes used the same project volume. One observation per case per platform, no performance ranking.

| Scenario | Ordinary accepted / rejected / committed / storage unknown / processing confirmed | Counts B | Extra final snapshot B | Total session B Windows / WSL excluding copy |
|---|---|---:|---:|---:|
| Normal | 11 / 0 / 11 / 0 / 4 | 547 | 305 | 5976 / 5975 |
| Held writer, quota 4 | 4 / 7 / 4 / 0 / 1 | 550 | 307 | 4247 / 4257 |
| Injected storage error | 11 / 0 / 1 / 10 / 0 | 555 | 313 | 3512 / 3512 |

Total includes the unchanged 389 B archive, events, markers and counts. Smaller failure logs reflect incomplete evidence. The two normal sync calls together took 2.295 ms on Windows and 17.421 ms on WSL. Creating, syncing and closing the separate final copy took 1.690 and 6.438 ms respectively. The sync timers exclude opening, verification and closing. Snapshot size is the final payload only, with no pre-join evidence. A separate copy adds cost. Prior higher async CPU and WSL drain time remain unresolved.

- 写线程阻塞在第一个日志打开之前，三个读者仍完成与普通基线相同的合成读数。湿度撤销保留最后一次确认序号 1。首次队满验收发现在线 open 与旧日志 unsealed 名称不同，修复等价映射后仍判未结束。该受控阻塞证明读者不必等候存储，未证明所有负载的延迟不变。
- 独立子进程在首次落盘前退出 71，冷读没有计数，拒绝次数未知。首次落盘后退出 72，冷读能核实当时排队 4、拒绝 7、处理确认 0，最终结果仍未知。两次都没有完成归档。没有自动重提。
- 删除、回退到首条、截断、损坏、重复末条均不能单凭本地日志恢复最终计数。单独保留的末条在其他文件一致时可恢复。跨会话、矛盾快照、无效计数、截断提交标记均未被认作成功。文件与见证一起回退时无法检测。
- 原 SDK 读回全部 9 条，旧证据接口逐读者确认数一致。只读 MCP 固定样本的文件摘要与两种读数一致。MCP 不读取现场回执。预测仍关闭，D6 与旧发行不变，无对外发布。
