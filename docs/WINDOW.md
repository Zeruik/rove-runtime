# RWI1 · bounded RVR1 history / 有界历史接续

Before execution: reuse the 4096-row sdk_reconnect fixture and H4 snapshot
producer on both platforms. Fixed 64-frame chunks. Read the same first eight
original measurements with one journal and with a second journal interrupted
before confirming 5. Require exactly one explicit repeat, equal original
sequence, stamp, value and variance, independent progress, and unchanged archive.
Include catalog construction, catalog reads, original archive reads,
uploads, echoes, credits, replies, journal reads and writes. Report setup
and child process times separately. Full mode must reject distant corruption.
Window mode must disclose that distant corruption may remain undetected.
No aggregation of failed grants as savings. Measure H4 unchanged, then full
verification with bounded IPC, then explicitly scoped window verification.

## Entry / 使用

Source checkout, Python 3.10+, trusted local synthetic RVR1 temperature files
and the C++ room-pull built from the [H4 kit](LOCAL-SDK.md). No installation,
device, prediction model or network. For example, in a Linux checkout with
a compiled producer in the working directory, set PIN to the expected
64-character SHA-256 from the recording owner and use new output paths:

```sh
python3 -I -B tools/rove_window.py lab.rvr lab "$PIN" read ./room-pull a.rcp 0 1 --consumer classA --create --limit 8
python3 -I -B tools/rove_window.py lab.rvr lab "$PIN" build lab.rwi
python3 -I -B tools/rove_window.py lab.rvr lab "$PIN" read ./room-pull a.rcp 0 2 --consumer classA --limit 8 --window lab.rwi "$INDEX_PIN"
```

For Windows use `py -3 -I -B`, `.\room-pull.exe` and PowerShell variables.
Keep INDEX_PIN from a successful trusted build separately from replaceable
data. Never derive that pin from an incoming directory. Without it use the
first command, omitting --create on subsequent grants and increasing the
generation. Use a different journal per consumer and zero-based chunk.
Only grant another chunk deliberately. There is no cross-chunk checkpoint.
The CLI confirms after flushing history to stdout. To wait for application
processing before confirmation, use the SDK:

```python
from pathlib import Path
from tools.rove_window import Window

with Window(Path("lab.rvr"), Path("b.rcp"), "lab", archive_sha, 1,
            consumer="classB", create=True) as reader:
    reader.connect(Path("room-pull"), 1)
    item = reader.next()
    print(item.sample, flush=True)  # original sequence 65
    receipt = reader.confirm(item)
    assert receipt == reader.receipt(65)
```

On restart check reader.status()["unknown"] before issuing a higher
generation. If present, reconcile with the application before explicitly
passing retry_unknown=True or --retry-unknown. A repeat may duplicate work.
The journal assumes a trusted local owner and is not rollback-resistant.
Confirmed and total are counts within this chunk. Base is the number of
preceding frames. Unknown and public receipt sequence use original numbers.

默认每次按独立提供的 SHA-256 核验全档。目录必须由可信构建产生，摘要另存。
只有明确传入 --window 和可信目录摘要才启用局部核验。缺少可信摘要时去掉
--window，继续全档核验。每位消费者、每个从零编号的块各用一个新日志。
重启沿用同一日志，提高代次，不再传 --create。先核实未知处理结果，
再决定是否 --retry-unknown。CLI 刷新输出后确认，业务处理后才确认请用 SDK。
只返回历史测量，不生成实时通知、预测、纠正或控制指令。

## Integrity boundary

RWI1 fixes 64 frames per chunk. The catalog is magic, SHA-256 of source
label, original archive SHA-256, exact 16-byte RVR1 header and ordered
SHA-256 digests of raw chunks. The original pin must identify the expected
source's recording independently. A source label alone is not authentication.
For a full grant the owner checks the entire pinned snapshot and parses every
frame. It regenerates the directory in memory and ignores external indexes.
For a window grant the owner checks the entire pinned directory, identity,
file length, header and requested chunk bytes. Only those bytes are attested
for this read. Same-length edits elsewhere are invisible until accessed or
fully rechecked. An untrusted or missing catalog never authorizes a grant.
Rebuild from the original pin to a new file. Use immutable regular files.

The original is never rewritten. The bounded IPC copy uses H4 local 1..N
sequence and fresh CRCs, leaving timestamp, value and variance unchanged.
The unmodified C++ producer parses the bounded packet and echoes it before
credits. It cannot attest to unselected rows. Python restores original
numbers on delivery and receipts. Journal binding includes catalog, chunk
and consumer. Existing H4 journals remain separate and must use H4. This
does not migrate a whole-archive cursor. Neither sink acknowledgments nor
historical rows count as timely live delivery.

## Evidence / 实测

Create build/window and run `python -I -B tests/window.py KIT_DIRECTORY`
with the compiled H4 kit. [Measurements](../evidence/window.jsonl) come from
Windows and Ubuntu-demo under WSL. A uses a fresh process. B uses two
processes, confirms through 4, exits with 5 pending, refuses implicit retry,
then explicitly replays 5 and ends at 8. Both platforms agree on all bytes.

| Local application I/O | A, 8 unique | B, 8 unique with retry |
|---|---:|---:|
| H4 full upload and echo | 591608 | 1182284 |
| RWI1 full verification, bounded IPC | 204536 | 408140 |
| RWI1 window, existing pinned catalog | 13132 | 25332 |
| Window including one catalog build per scenario | 211888 | 224088 |

Each build reads 196624 B and writes 2132 B. Each RWI1 grant uploads
3088 B and checks 3092 B back. All arms include source reads, catalog I/O
where applicable, journal reads and writes, credits and replies. In-memory
packet size is not counted twice. Test report output is listed separately
as report_B, as are process wall and in-client setup times. Excludes test
fixture creation, optional rebuild check, failure probes, OS overhead and
internal memory copies. No failed grant scored as a saving. No network
comparison. One fixed order, no speed inference. Windows normal wall time
was about 361 ms H4, 572 ms full and 615 ms window before catalog build.
The H4 arm additionally imports its own extracted package during setup.

A same-size mutation at the end was rejected by full mode and chunk 63,
but chunk 0 still succeeded in window mode. The tests also reject changed
catalogs, wrong source, wrong pin, consumer mismatch, truncated input and
wrong journal chunk. Verified original 65 then 66 across window to full,
and a one-row final chunk. Review found that an earlier prototype omitted
consumer binding and exposed local sequence in receipt keys. Both fixed
before the recorded comparison. No automatic upgrade from these prototype logs.

首次建目录加读取比默认全档核验多 7352 B。重复窗口仅证明本块完整，末块
损坏时首块仍能通过，不能按全档同等保证计为节省。Windows 本次启动未见
优势。样本仅覆盖前八条、跨块边界及故障探针，不代表完整顺序扫描性能。
