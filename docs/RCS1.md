# RCS1 · Continuous history / 连续历史

Fixed before execution. Same RWI1 4096-row source and released H4 C++ producer.
Reader A consumes 1..130. B stops with 5 unknown, explicitly retries 5 and
continues to 130. Both cross 64/65 and 128/129. Compare H4 and bounded
transfers under full verification per open with per-row durable journals.
Count archives, catalogs, journals and pipes. Report setup, Python CPU and
peak, wall including children. Time directory build and old journal migration
separately. Never score rejections or partial verification as savings.

## Use / 使用

From this checkout with Python 3.10+ and an independently compiled
[H4](LOCAL-SDK.md) room-pull binary. Use only trusted, immutable local
synthetic files. Obtain PIN independently from the archive owner.
Example in a Linux shell (in PowerShell substitute py -3 and .\room-pull.exe):

```sh
python3 -I -B tools/rove_continuous.py lab.rvr "$PIN" lab alice alice.rcp read ./room-pull 1 --create --limit 130
python3 -I -B tools/rove_continuous.py lab.rvr "$PIN" lab alice alice.rcp status
python3 -I -B tools/rove_continuous.py lab.rvr "$PIN" lab alice alice.rcp read ./room-pull 2 --limit 1
```

The CLI confirms after flushing each row to stdout. For acknowledgment after
application processing, use the SDK. Reopen on failure with a higher generation.
If status reports unknown, reconcile by receipt key first. Only explicitly
authorize a retry with --retry-unknown or retry_unknown=True. Repetition is
possible. No external actions or live subscriptions are part of this reader.

```python
from pathlib import Path
from tools.rove_continuous import Continuous

with Continuous(Path("lab.rvr"), pin, "lab", "bob", Path("bob.rcp"), create=True) as r:
    r.connect(Path("room-pull"), 1)
    for _ in range(130):
        item = r.next()
        if item is None:
            break
        print(item.sample, flush=True)
        r.confirm(item)
    status = r.status()
```

Every open loads and parses the full pinned RVR1 snapshot. Memory use scales
with archive size (maximum 100000 frames). The read path does not need an
index. On demand each C++ child gets only the unconfirmed suffix up to the
next 64-frame boundary, rebased privately for H4 and echoed before credit.
Global sequence, original frame digest, source and consumer stay bound to
one RCP1 journal. A new consumer needs a separate journal. Never share
one logical consumer across copies. The producer path is resolved on initial
grant. Keep executable and directories trusted and unchanged. This adapter
depends on current H4 Python internals. No stable ABI is promised.

## H4 handoff and rollback / 迁移与回退

Stop the old writer. Keep an independent pin of the frozen original **whole
H4 journal** and select its intended consumer explicitly. Per-block RWI1
journals are not whole-source checkpoints. Do not merge them by concatenation.

```sh
python3 -I -B tools/rove_continuous.py lab.rvr "$PIN" lab alice migrated.rcp migrate old.rcp "$OLD_JOURNAL_SHA"
```

Keep the successful migration report. The old label is lab in this example.
The locked source and journal are validated. Only the new copy's source
binding and CRC chain change. The copy is synchronized, reopened and linked
without replacement. Local hard-link support is required. A failure leaves
the old log available. Inspect any existing target before proceeding.
Map old_identity/N to new_identity/N in application receipts. The sequence
and original generations stay unchanged, including pending grants. Neither
name proves the legacy consumer's identity. Assignment is the owner's decision.
To roll back after advancing, close RCS1 and open the **migrated** journal in
H4 with the returned h4_source and a higher generation. Resuming the frozen
original would replay later work. No power-loss or exactly-once guarantee.

每次打开先用独立摘要完整核验原档。内存随档案增长，只有子进程传输分块。
每个读者一份全局日志。CLI 刷新标准输出后确认，业务完成后才确认请用 SDK。
先停旧写端，固定旧 H4 整档日志摘要，再明确指定读者迁移到新文件。保留迁移
报告，按相同原序号映射新旧回执键。未知状态先对账，明确允许才可重试。
回退时让 H4 使用迁移报告中的 h4_source 和已推进的新日志，不能恢复旧副本
冒充最新进度。不要拼接旧 RWI1 分块日志。历史读数不计及时，不启用预测。

## Results / 结果

Create build/rcs and run `python -I -B tests/rcs.py H4_KIT_DIRECTORY`.
[Raw measurements](../evidence/rcs.jsonl) cover Windows and Ubuntu-demo WSL
on one host. Both clients ran concurrently after B's initial interruption.
A and B each confirmed all 130 exact samples. Only B repeated 5, explicitly.
A crossed two boundaries using three child processes. Failures were separate
from cost comparisons. Same logical bytes on both platforms:

| History workload | H4 (bytes) | RCS1 (bytes) |
|---|---:|---:|
| A, 1–130 | 616008 | 241296 |
| B, initial 1–5 | 590956 | 203884 |
| B, retry 5–130 | 615728 | 240632 |
| B, both sessions | 1206684 | 444516 |

Counts include all original reads, journal reads and writes, uploads, echoes,
credits and replies. Test JSON is separate (report_B). No catalog cost on
either full path. Optional RWI1 build and rebuild each read 196624 B and
wrote 2132 B, with matching digest. Wrong pins, truncated catalog and short
archive were rejected on scoped reads. Altering the last byte failed full
open and block 63, yet scoped block 0 opened. Keep that weaker scope explicit.

Migration cost 199024 B including verification of the new log. The full
handoff exercise cost 1608556 B from H4 1–5 through migration, explicit RCS1
retry 5–65 and actual H4 rollback at 66, excluding diagnostic probes. Original
archive and journal unchanged. Injecting a failed launch before 65 left
64 confirmed and 65 not delivered. SDK recovered 65, CLI confirmed 66.
Independent review prompted absolute executable resolution and the explicit
old/new receipt key mapping.

| A, H4 → RCS1 | Wall ms | Python CPU ms | Python peak MB |
|---|---:|---:|---:|
| Windows | 590 → 580 | 313 → 328 | 27.19 → 27.52 |
| WSL | 648 → 601 | 126 → 132 | 26.49 → 26.37 |

Wall includes process startup, child work and report collection. Python CPU
and peak exclude C++ children. One fixed order with concurrent readers,
different imports and coarse Windows CPU accounting. No speed, memory or
network claim. A full 4096-row scan remains unmeasured. Repeated child
startup and framing could outweigh transfer savings on long scans.

同等全档核验和交付下，前 130 条的本地逻辑字节减少，但两端 A 的 Python CPU
均增加。不能推断网络、速度或全档扫描收益。D6 严格到期失败仍隔离。
