# RLA1 · Bounded asynchronous evidence / 有界异步回执

## Pre-run design and acceptance

Use the same fixed nine-row synthetic RLP1 stream, three slots and intentional acknowledgement loss, gap, expiry and revocation in every mode. Default ordinary operation records no evidence. No predictions or devices. No dropping accepted work to improve timings.

- Single local writer thread, separate fixed admission quota per slot including the active packet. Keep file I/O outside the admission lock. Enqueue a bounded immutable frame. Record accepted, rejected, committed, pending and unresolved separately. No acknowledgement before both file syncs return.
- On first capacity rejection seal admission for that slot. Count all further rejections, drain accepted work, report an incomplete stream. A storage fault stops that slot and leaves uncommitted admissions unknown. Do not retry. No automatic fallback or acknowledgement synthesis.
- Shutdown stops admission. Timeout reports the in-flight window and leaves the writer owned until joined. Do not terminate the writer or call a timeout success. An active reader cancellation is a distinct ordered event. A journal without that event cannot prove cancellation.
- Hold storage deliberately while ordinary observation readers finish. Check queue saturation, independent slots, cancellation, timeout, split-write fault and cold restart. Validate final joins with the frozen SDK, optional evidence package and read-only MCP on fixed room data. A complete archive does not prove processing.
- Four cyclic rotations of ordinary, snapshot, append and async per OS. Retain all runs, values, failure counts, bytes, process CPU, elapsed to source readers finishing and through final drain and verification. One warm-up-free block per rotation. Small descriptive runs only. No statistical or network claims. No claim of protection from common rollback or power loss.

## 用法 / Use

From this checkout run `py -3 -I -B -S examples/room_live.py` for ordinary operation. Add `--mode snapshot`, `--mode append` or `--mode async` for diagnostics. Replace py -3 with python3 in Ubuntu. Async output shows admission and the latest writer counters. After process exit check persistence.complete, reader stop/failure, timeouts, archiveStored and each final field. Progress inspection uses the existing `--inspect SESSION --reader ordinary`. No caller-supplied file, command or network endpoint. All inputs are ordinary synthetic observations. Prediction stays off.

默认普通订阅不创建日志。只有显式选择异步模式才启动一个本地写入线程。每个读者默认最多 16 条在途数据，包含正在写入的一条，单帧上限 2048 B。三个读者合计最多 48 个未完成帧，编码载荷上限 98304 B，另有对象、线程和文件缓冲区。每个日志沿用 RLP1 的 128 条观测和 131072 B 文件总上限。单写线程共享存储，一个慢写会推迟其他读者的证据提交。独立额度隔离的是接纳数量，不提供提交时限。

- `AsyncEvidence(scope, root, capacity=16)` uses the three fixed lab slots. Only a trusted owner chooses a fresh root. offer returns admission. Serialization, validation and a short condition lock run on the caller. The worker does file operations outside that lock. No hard scheduling or wait-free guarantee.
- For each slot, attempted = accepted + rejected. Accepted = committed + pending + unknown. Committed counts all event frames including receipts and end records. Confirmed counts only explicit processed receipts after both sync calls return. lastAck is never a cumulative watermark. A later acknowledgement cannot repair the missing temperature 2 acknowledgement.
- At the first rejection the slot stops taking events. This preserves an ordered prefix. No old record is evicted to make space. An I/O failure leaves the remainder unknown, including a frame that might already be visible. After join, unresolved(name) returns the exact uncertain admissions in memory for owner inspection only. The demo does not archive those bytes. Rejected inputs stay with the caller. No replay or retry. Counts, failure and timeout status must be retained separately by the caller. The cold log alone cannot reconstruct rejected attempts or lost volatile admissions.
- close stops admission and waits outside the event loop via asyncio.to_thread in the demo. A timeout leaves the thread alive. The demo reports it on stderr and waits for outstanding work without resubmission. A permanently blocked OS write can still prevent process shutdown. A clean close with a revoked slot confirms the revocation event only. Check the final archive separately. Terminal output, final archive creation and post-run validation still take time.
- The live and cold views differ. A cold observer sees validated marker bytes, with no way to prove the previous sync returned. A matched rollback can escape detection. Neither the journal nor a copy on the same disk is an independent witness. No claim about physical power loss, independent durable custody or distributed delivery.

## Results / 结果

[Raw runs and failures](../evidence/async-progress.jsonl) · Four runs per mode per environment, in cyclic order. Medians in milliseconds. Source measures through consumer drain from the start of monitoring setup. Drained includes closing the log writers. Total wraps the demo through verification and archival writes, without CLI printing or interpreter startup. Ordinary and snapshot do not write an archive. CPU covers the whole process including the writer. The Windows process clock returned coarse values, so a zero median is below useful resolution. These overlapping metrics must not be summed.

|Environment|Mode|Source|Drained|Total|CPU|Files B|
|---|---|---:|---:|---:|---:|---:|
|Windows|ordinary|1.938|1.940|2.164|< resolution|0|
|Windows|snapshot|3.144|3.156|3.424|< resolution|0|
|Windows|append|67.809|68.411|170.136|54.688|5446|
|Windows|async|6.592|60.263|140.304|70.312|5427–5443|
|WSL Ubuntu|ordinary|0.415|0.416|0.535|0.532|0|
|WSL Ubuntu|snapshot|1.345|1.351|1.482|1.475|0|
|WSL Ubuntu|append|102.664|107.067|174.920|20.913|5446–5448|
|WSL Ubuntu|async|2.103|110.670|172.592|23.600|5423–5429|

Each successful persistent run stored the same 389 B RN1 archive plus all 17 event frames, three headers and their marks. Variable decimal elapsed times change file sizes. An additional copy of the log pairs costs the file column less 389 B. No savings claim. The short WSL runs showed higher asynchronous drain time and CPU, with very similar overall time. Ordinary operation remained cheaper. Four samples do not establish a general performance ranking.

### Failure probes

- 在写线程打开首个日志时暂停。三个读者仍完成相同的合成流程。容量 16 时普通温度 11 条事件全部待提交，零确认。关闭等待超时后释放写线程，最后全部提交。容量 4 时接纳 4 条，拒绝 7 条，最终只有 1 个处理确认，日志未封口。湿度撤销和慢端缺口仍可核验。
- 容量 2 的单独窗口实验在第一个处理确认正文同步后暂停。正在写入和排队各占一格，下一条被拒绝。冷读忽略 139 B 未标记正文。标记写完后确认数才变为 1。关闭后的追加和重复确认均被拒绝。
- 模拟 I/O 错误时温度已接纳 11 条，提交 1 条，10 条未知，处理确认 0。Windows 和 WSL 分别保留 2257 / 2255 B 内存帧直到拥有者释放。实际日志文件 2567 / 2564 B 含未标记尾部，另有归档 389 B。其他两个读者正常结束或撤销。
- 异常退出仅发生在测试自身子进程。退出码 73，重启后两端都忽略 145 B 尾部，已确认 0，待确认 1。正常重启为 4 次确认，温度第 2 条仍未知，第 4 条仍过期。历史读回不计入实时或处理成功。

## Reproduction

Run `py -3 -I -B -S tests/async_progress.py` and `py -3 -I -B -S tests/async_window.py` on Windows, or substitute python3 on Linux. The comparison uses pinned local copies of the original SDK, Evidence v1 and MCP lab ZIPs from the [previous acceptance](EVIDENCE-ACCEPTANCE.md). The same frozen SDK readers feed all modes. The final async archive and three journals are independently read by the previous API. The two room kinds match the fixed, in-memory MCP queries. MCP has no live receipt access. No remote tests, hardware, external host or ROS qualification. D6 remains held.
