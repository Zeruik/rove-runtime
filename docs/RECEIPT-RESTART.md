# RDJ1 · 读者进程退出后的证据 / Evidence after exit

Local research checkpoint, optional. No runtime or released SDK changes. Run from the checkout with `py -3 -I -B -S tests/receipt_restart.py` or `python3 -I -B -S tests/receipt_restart.py`. A disposable directory under build holds one fixed synthetic RN1 archive, scope, sender copy, events and marks per case. Only the test's own child exits abnormally. No network, models, callbacks to devices or command interface.

[Measured cases](../evidence/receipt-restart.jsonl) · [Original reader contract](READER-RECEIPTS.md)

## 各方能证明什么 / Evidence boundaries

- RN1 归档含温度 6 条和湿度 3 条，正文摘要独立固定。测试只将温度订阅事件发往子进程。已记录不能证明已发送。
- The source uses the existing in-memory Room and ordinary Fanout. It batches the finite RFM1 events, writes and flushes one local pipe, then syncs a sender copy before closing stdin. A pipe write establishes no processing. If that copy is absent, send remains unknown even with an independent reader acknowledgement. Inconsistent sender evidence fails reconciliation.
- 读者在管道 EOF 后解析整批。交付证据从逐条读者事件提交开始。已读入字节不等于逐条交付。RFM1 的 at 是上游模拟时钟，子进程的 receive_ns 和 ack_ns 是本地取样时间，均不能替代持久化完成时间或跨进程实时性证明。
- Each single-use writer exclusively creates events and marks. It validates an RDR1 prefix, writes a canonical JSON line, flushes and fsyncs, then writes a 36-byte end offset plus frame digest marker and repeats the barrier. The header binds RN1 body, session, reader and kind. Generation 1 only. First write failure closes the writer. Reopening an existing log for writes is rejected. Uniqueness is scoped to that directory. No global deduplication.
- 冷启动只读核验所有完整标记和状态转换。索引不足一条、断在标记中间、已提交正文截断或摘要损坏均拒绝。超出最后标记的正文只报告字节数。没有完整标记就不从正文猜测处理结果。完整标记在重启时可见也不能证明退出前同步调用已返回。
- A new inspector cannot dispatch work. Recovery never replays a callback. Explicit history uses a separate read-only process for expired sequence 4 after normal end. The original expiry remains unchanged. Neither an incomplete session nor a missing acknowledgement authorizes retries.

## 第 2 条温度 / Temperature sequence 2

Both Windows and Ubuntu WSL observed the same classifications. Every row below had both archive and pipe-write evidence. Abnormal exits used os._exit in the reader. The parent, inspector and optional history reader are separate processes.

|Exit point / 退出点|Exit|Delivery|Processing|Terminal|
|---|---:|---|---|---|
|Normal / 正常|0|delivered|confirmed|end|
|Before item handoff / 交付前|71|unknown|unknown|unsealed|
|After receipt / 接收已提交|72|delivered|unknown|unsealed|
|After list append / 已做本地计算|73|delivered|unknown|unsealed|
|Ack data synced, marker absent / 确认无标记|74|delivered|unknown|unsealed|
|Ack marker synced / 确认已提交|75|delivered|confirmed|unsealed|
|Revoked before ack / 撤销|0|delivered|unknown|revoked|

退出 74 遗留的 141 / 142 字节没有计入确认。退出 75 只确认到第 2 条，不能推断后续成功。独立进程显式读取第 4 条历史值 21300 mC，采集 30 ms、可见 38 ms，恰好达到原 8 ms 过期边界。没有重新投递。取消后确认、重复确认即使具备完整标记也被拒绝。相同观测换新会话时，旧会话标记及旧事件均不适用。

## Costs and failed guarantees / 成本与限制

Normal run, logical bytes only. The event and marker files include the header. Test probes, inspector stdout, interpreter I/O, filesystem metadata, reads and sync amplification are excluded. These totals describe stored files and source-to-reader pipe payload separately. They are not disk traffic or throughput.

|Platform|RN1|Scope|Sent copy|Events|Marks|Total stored|Pipe|
|---|---:|---:|---:|---:|---:|---:|---:|
|Windows|389|113|1887|2783|468|5640|1887|
|WSL Ubuntu|389|113|1887|2787|468|5644|1887|

原 RDR1 三读者诊断快照额外 4393 / 4399 字节，归档仅 389 字节。本轮单温度读者加发送副本、会话和持久记录，额外存储 5251 / 5255 字节。工作量不同，不能声称节省。此原型逐条重新核验前缀，开销随记录数平方增长，限小型可信样例。未测尾延迟分布。

A missing whole end marker leaves an unsealed prefix. Losing the last ACK marker as well leaves processing unknown even when its bytes remain. Removing both files back to a matching earlier prefix can be indistinguishable from a genuine early stop. There is no independent high-water witness, adversarial integrity, power-loss guarantee, directory sync guarantee, distributed exactly-once processing or live reconnection. WSL used the shared project volume. No physical power interruption or native Linux disk test was performed.

[RDW1 · 共同回退反例 / matched rollback](RECEIPT-WITNESS.md) compares a retained reference with local-only progress.
