# RDW1 · 确认进度的证据边界 / Checkpoint comparison

本地可选诊断，配合 [RDJ1](RECEIPT-RESTART.md)。独立性是外部前提，代码不能从文件名、哈希或存放目录推断可信度。核验不写回，不补投。所有输出均为 current=unknown、retry=false。

**反例**　同一会话的读者在收到第 2 条、尚未提交处理确认时，日志有 3 条事件。此时保存正文、标记和同盘进度。继续写至正常结束的 12 条事件，再取回原来的三个文件。它们与真正只执行到第 3 个事件时逐字节相同。即使同盘摘要一致，也不能判定是否丢过后续确认，更不能凭此重试。

## What a reference can establish

|Evidence supplied|Local pair restored to the old prefix|Limit|
|---|---|---|
|No reference|Consistent, unsealed, freshness unknown|Even a local end record cannot certify latest progress|
|Same-disk stamp restored with files|Equal|Shares the rollback boundary|
|Same-disk stamp happened to survive|Shorter than reference|A discrepancy is visible, provenance is unknown|
|Separately retained final stamp|Shorter than reference|Cannot distinguish a prefix from a different shorter branch|
|Separately retained full journal copy|Older prefix, or conflict for a different branch|Can compare history, cannot establish that a later checkpoint never existed|
|Stale references restored together|Matching committed events at that checkpoint|Latest progress still unknown|

A matching digest is meaningful only relative to the supplied checkpoint. If a reference is missing, invalid, stale, inconsistent or untrusted, do not promote local observations to a claim of completeness. An independent replica retained under the same failure domain as the original has the same limitations as a local stamp. A copy alone is not an independent authority.

## Implementation

`tools.receipt_witness.Snapshot.read` is for quiescent, single-writer files after close. RDJ1 validates the same captured bytes used for comparison, including RN1 body, reader, session and kind. There is no atomic two-file capture under concurrent mutation. `checkpoint` refuses uncommitted tails. The 72-byte stamp encodes RDW1, a binding digest, a big-endian event count and a digest of committed marks. Those marks contain the validated header and event frame offsets and digests. A full copy includes the journal data and marks, excluding the original RN1 and sender. The caller must supply the expected scope and verified archive separately.

`assess` keeps same_disk, independent and replica comparisons separate. A digest for an older prefix can establish a matching prefix only. Additional events remain unwitnessed. Local truncation fails before comparison. A matching committed prefix plus trailing bytes remains unknown. Conflicting independent inputs yield unresolved. A partial log can match a checkpoint without reaching end. This API reports no per-item success and has no dispatch or repair action.

## Reproduction / 复验

Run `py -3 -I -B -S tests/receipt_witness.py` from the checkout or use `python3 -I -B -S tests/receipt_witness.py` under Ubuntu WSL. [Case results](../evidence/receipt-witness.jsonl). The parent retains bytes in memory outside the restored test directory and passes references to each fresh read-only inspector over stdin. This models only the injected file replacement. The parent shares the machine, is not durable and is not an external trusted service. Fixed session and ticks make this fixture deterministic. They are not timing measurements.

Windows and WSL each returned the same 20 classifications. Original RDJ1 exit tests also passed seven cases each after extracting the immutable decoder. An initial Windows test directory collision stopped the first run. Distinct source and inspector directories fixed the harness.

本轮合成档案 389 B，摘要 72 B，完整日志副本 3179 B，均未计保管、传送和原始数据成本。保留前轮 RDJ1 正常总存储 5640 / 5644 B 与管道 1887 B，RDR1 三读者额外日志 4393 / 4399 B。场景与时钟编码不同，不作性能或节省结论。无独立持久见证、真实断电、外部网络、设备控制或硬实时验证。预测保持关闭。
