# H4 and RCS1 scan / 扫描验收

One cold process per arm on the fixed 4096-row RVR1 archive. No cache
flush. Serialize H4 then RCS1 for 8 rows, reverse order for 4096.
Verify every original field and durable receipt before counting.
Separate full open, snapshot setup including new C++ peers, journal appends,
process wall and CPU, Python peak, archive and pipe bytes.
No index or partial verification. Reuse prior independent multi-reader,
restart, catalog and migration evidence. Avoid repeated performance runs.

## Measured comparison / 实测

[Raw runs](../evidence/history-scan.jsonl) · [Candidate guide](LOCAL-CANDIDATE.md) ·
[Packaged handoff](../evidence/local-candidate.jsonl).
Same 196624-byte synthetic RVR1 source as [RCS1](RCS1.md). Both arms fully
checked the archive at each open. Each process checked every delivered
sequence, capture time, value and variance against the fixed formula and
confirmed each row separately. All arms delivered exactly the requested
prefix, 8/8 or 4096/4096, zero mismatches or unknown receipts. These are
historical samples with no live latency or timing claim.

| Host and size | Method | Wall ms | Open ms | Peer setup ms | Journal ms | Python CPU ms | Peer CPU ms | Python peak MB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Windows 8 | H4 | 405.55 | 58.03 | 55.16 | 18.11 | 218.75 | 15.62 | 28.32 |
| Windows 8 | RCS1 | 453.02 | 21.17 | 65.99 | 17.19 | 234.38 | 15.62 | 28.26 |
| Windows 4096 | H4 | 6760.26 | 22.94 | 32.72 | 3752.04 | 3703.12 | 78.12 | 28.44 |
| Windows 4096 | RCS1 | 10052.66 | 18.70 | 2764.04 | 4067.20 | 4062.50 | 1312.50 | 28.48 |
| WSL 8 | H4 | 559.67 | 39.89 | 22.89 | 34.24 | 107.32 | 3.84 | 26.18 |
| WSL 8 | RCS1 | 493.47 | 16.74 | 13.13 | 31.65 | 100.69 | 1.88 | 25.96 |
| WSL 4096 | H4 | 13782.22 | 23.61 | 8.85 | 11851.45 | 1847.79 | 108.35 | 26.07 |
| WSL 4096 | RCS1 | 14871.22 | 15.62 | 682.78 | 12186.80 | 1959.36 | 197.34 | 26.13 |

Each arm used a new Python process and journal. Wall includes imports,
startup and report collection. Caches were not flushed. Open includes full
read, digest, parse and initial journal header. H4 Snapshot also parses on
creation. Peer setup includes launch, snapshot upload and echo, and RCS1
rebasing, excluding previous peer shutdown. Journal includes grant, pending
and confirmation appends with fsync. Timers exclude validation probes and
do not sum to wall time. Python peak excludes C++ children. Child CPU uses
GetProcessTimes on Windows and RUSAGE_CHILDREN on WSL. Windows CPU ticks
are coarse. Single serialized pair per workload on the same laptop, WSL
Ubuntu-demo on the shared volume. No reliable speed ranking beyond these runs.

| Path | Archive | Upload | Echo | Credits + replies | Journal | Logical B |
|---|---:|---:|---:|---:|---:|---:|
| H4 8 | 196624 | 196624 | 196628 | 768 | 964 | 591608 |
| RCS1 8 | 196624 | 3088 | 3092 | 768 | 964 | 204536 |
| H4 4096 | 196624 | 196624 | 196628 | 393216 | 426116 | 1409208 |
| RCS1 4096 | 196624 | 197632 | 197888 | 393216 | 426116 | 1411476 |

At 4096 rows, each extra snapshot costs 16 B of header plus 20 B of echo
framing. 63 extra launches add 2268 B. Test report bytes are separate.
Neither mode needs a catalog. [Prior catalog evidence](WINDOW.md) counts
198756 B per build and a weaker guarantee for scoped access. The small
read saving does not extend to a full scan. Local logical I/O excludes
memory copies and physical filesystem overhead. No network benchmark.

## H5 Preview 1 / 独立实包验收

The dedicated unsigned H5 ZIP has SHA-256
`fa42a2cdda1f7beab7709a47d1ce2ce67277b4342005b5687a03cff57f003f38`.
[Windows and WSL package and handoff evidence](../evidence/h5-preview.jsonl).
Each extraction built both producers independently, exercised SDK and CLI,
removed the portable program directory and retained all eight external data
files byte for byte. H4 rollback reached 131. The developer preview excludes
D6. Runtime alpha.6 remains blocked. The timings above remain scoped to
the measured H4 and bounded paths. No new timing run is implied.

H5 独立源码包已在 Windows 与 WSL 解包编译、运行并移除。外部八个文件
保持原样，旧 H4 回退确认到 131。以下旧候选摘要只用于保留历史记录。

## Earlier development candidate / 先前本地候选

Build with python tools/local_bundle.py NEW.zip. Both Windows and WSL
produced 26 files and SHA-256
`f0a33311b53bde6f6d97191ab81344cc1aa8716af9c7f74326b8d631829e2246`.
In build/scan run tests/local_candidate.py with the ZIP and trusted digest
from the repository root, then tests/local_handoff.py with the same arguments
and an extracted H4 kit containing its compiled peer. Both tests use isolated
temporary directories. tests/history_scan.py accepts that H4 kit and a new
JSONL path. The scan compared the released H4 API to the checkout's bounded
RCS1 path. The subsequent --whole option was functionally tested on the
same journal across grants. Do not relabel H4 timing as candidate timing.

First extraction failed because the H4 entry needed SCHEMA. The second
caught a conflict between the window and history argument order. The final
launcher preserves standalone command order and maps both kit commands to
ARCHIVE PIN SOURCE. Disconnected status now reports no active transfer.
Both platforms verified checksums, SBOM hashes, independent C++ builds, RN1
default and optional hints, historical replay, H4 demo, RWI1 block 1 and
bounded → whole → bounded confirmations at 65, 129 and 131.

Handoff used the frozen H4 peer and recorded a pending fifth sample. The
candidate refused implicit retry. After explicit retry Alice confirmed 5–130
with three peers while Bob independently confirmed 1–130 with one. Equal
original rows on overlap. Migration cost 199024 B, Alice 240632 B and Bob
616008 B. H4 resumed with the migrated identity at 131. The original archive
and journal were unchanged. Prior [reconnect comparison](RCS1.md) includes
both sessions. Neither test asserts exactly-once execution.

全档扫描两端均逐条核对并确认 4096 条，错误为零。分块多 2268 B，耗时和 CPU
均增加。短读可以节省本地逻辑字节，不能据此宣称网络优势。候选入口支持
显式 --whole 与分块共用同一日志。候选双端实包通过本地交接，但未发布。
未重跑指定 ROS 工作流，未做公开回下载。D6 保持失败隔离，预测默认关闭。
