# Rove Room SDK 1.0.0-preview.2

TechABJ · zeruik@qq.com · MIT · unsigned source / 未签名源码

Run two synthetic indoor observation sources locally, ask for statistics and reopen a completed or cancelled job. Only the standalone rove-room-sdk-1.0.0-preview.2.zip is the kit. GitHub's automatic source archives contain the entire research tree. This preview includes no runtime installer, ROS nodes or device drivers. Shared headers retain development identifiers. Runtime alpha.6 remains held after the strict display deadline failure.

仅限本机可信合成温湿度数据。使用独立 ZIP，核对 SHA-256 后解压到全新可写目录。从该目录运行下列命令。需要现有 Python 3.10+（含 sqlite3）和支持 C++17 的 g++。无需全局安装、联网或付费服务。预测默认关闭。不含运行时安装器、设备驱动或 D6 显示实验。

## 1 · Install side by side / 分目录安装

Compare Get-FileHash on Windows or sha256sum on Linux with the release digest. Extract into a fresh writable folder. Open a terminal there. Use an existing C++17 g++ and Python 3.10+ with sqlite3.

Windows PowerShell

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_app.py
py -3 -I -B -S examples/room_app.py --history --jobs --json
py -3 -I -B -S tools/room_csv.py describe
```

Linux

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_app.py
python3 -I -B -S examples/room_app.py --history --jobs --json
python3 -I -B -S tools/room_csv.py describe
```

## 2 · Interpret the report / 读懂结果

The first run produces 12 readings per source without creating history or job files. Add --history alone for a sealed record and read-only statistics. Add --jobs to compute A and cooperatively cancel B after two segments. Feedback and lookup hints go to stderr. Preserve each session and pin separately. Run the following commands with SESSION and PIN replaced by the pair for the same source. Windows users substitute py -3 for python3.

```sh
python3 -I -B -S examples/room_flow.py inspect SESSION --pin PIN
python3 -I -B -S examples/room_flow.py stats SESSION PIN temperature
python3 -I -B -S examples/room_flow.py status SESSION PIN 1
```

A and B have identical RN1 bytes. Their age limits differ, so A counts 12 late readings and B counts zero. A's expired request and withdrawn dependency are explicit. B remains available until its own exit. The five-second local directory lease cannot detect an immediate stall. A stored result does not establish delivery. Missing replies stay unknown. Never resubmit an uncertain job. A kit holds 16 goals and one worker at a time. This demo uses two goals per job run.

普通模式不创建历史和任务文件。仅加 --history 即可保存历史并查询统计。再加 --jobs 会运行两个任务，A 完成，B 在第二段后取消。输出中的 session 与 pin 必须成对保留。A 与 B 的观测字节相同，时效标准不同，迟到数分别为 12 和 0。目录只列出显式登记的本地节点。任务结果可以重读，处理回执仍未知。发生异常时保留原档，不自动重试。

## 3 · Check a table / 表格往返

Use a trusted synthetic room.rn1 under build/profile-history/SESSION and an independently retained SHA-256 of those RN1 bytes. The session pin covers a separate history seal. From the extracted root pass bytes and the RN1 digest to this function.

```python
from tools.room_csv import preview, convert

def roundtrip(raw, digest):
    opts = dict(profile="room-csv/1", pin=digest, required=("unit", "clock"))
    report = preview(raw, operation="export", **opts)
    if not report["eligible"]:
        raise ValueError(report["error"])
    table = convert(raw, operation="export", **opts)
    assert convert(table, operation="restore", **opts) == raw
    return table
```

CSV retains mC, m%RH and simulated nanoseconds. Subscriber visibility and processing remain unknown. It cannot carry session identity. The preview performs full conversion in memory. Limits are 64 rows and 16 KiB per direction. CSV grew from 389 to 1439 B and 537 to 1938 B in two earlier fixtures. The two-source example previously used 5718 and 5760 B for histories including RN1 plus 12288 B for the initial job database. These are file lengths, excluding temporary files. No performance claim.

表格保留原始整数单位和模拟时间。独立保管 RN1 文件摘要，不要把历史 pin 当成文件摘要。CSV 不能恢复会话或实际回执。升级和回退请并排解压。退出后完整备份 build 与独立摘要，仅在副本上回读。卸载只移除已备份的独立目录。不要混用新旧任务数据库或让多个系统同时写入。

Keep versions in separate folders. Stop the application and back up build plus independent pins before removing an extracted kit. Read copies of closed histories. Never share writable job databases between versions or operating systems. No power-loss guarantee.

## Research boundaries / 兼容边界

Separate isolated research verified only historical 6 + 3 room messages on Noetic, Humble and Jazzy plus read-only GetParameters and dedicated historical ParameterEvent on Humble and Jazzy. One deliberately delayed query remained unknown. Four events had zero uniquely attributable receipt sessions. The optional provenance check cost 439 B beyond 624 B of reserialized messages. Native ROS Action lacks an appropriate installed arithmetic type. No live sync, dynamic discovery, hard real-time or ROS parity claim.

独立实验仅验证指定历史消息、只读查询和专用历史事件。四条事件均无法唯一关联回执。原生 Action 仍待验。本包只提供本地合成应用。
