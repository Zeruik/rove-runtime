# Rove Local SDK · 本地源码候选

Unsigned development build by TechABJ · zeruik@qq.com · MIT.
Python 3.10+ and C++17 required separately. Use only trusted local software
simulation and immutable inputs. No hardware, drivers, ROS adapters or
D6 supervisor. The shared runtime header retains its alpha.6 development
string. That runtime remains blocked. No live display timing guarantee.

## Start / 启动

Check SHA256SUMS against an independently trusted ZIP. Extract into a fresh
directory. The quick commands below use disposable synthetic files in that
directory. Move any data you wish to retain outside it before removing the
kit. For continuing work invoke run.py and both producers by absolute path
from a separate data directory. From the extracted kit on Linux with GCC:

```sh
g++ -std=c++17 -O2 -Iinclude examples/node.cpp -o node
g++ -std=c++17 -O2 -Iinclude examples/pull.cpp -o room-pull
python3 -I -B run.py lab ./node day.rn1
python3 -I -B run.py timeline --history < day.rn1
python3 -I -B run.py h4 demo ./room-pull room
```

Windows cmd.exe with MinGW:

```
g++ -std=c++17 -O2 -Iinclude examples/node.cpp -o node.exe -lpsapi
g++ -std=c++17 -O2 -Iinclude examples/pull.cpp -o room-pull.exe
py -3 -I -B run.py lab node.exe day.rn1
py -3 -I -B run.py timeline --history < day.rn1
py -3 -I -B run.py h4 demo room-pull.exe room
```

RN1 lab records temperature, humidity and batch markers. Require successful
exit and a final complete receipt for counts 60, 30, 6. Six rows are late
by design. Predictions default off. Optional --assist adds historical
simulation hints, never observations. Replay is provisional until successful
digest verification at EOF. RN1 is separate from RVR1 temperature history.

## Temperature history / 温度历史

Replace PIN with the 64-character SHA-256 from your trusted recording owner.
For the local demo use the printed digest. Choose fresh journal paths.

```
python run.py history room/room.rvr PIN lab alice a.rcp read room-pull 1 --create --limit 8
python run.py history room/room.rvr PIN lab alice a.rcp status
python run.py history room/room.rvr PIN lab alice a.rcp read room-pull 2 --whole
python run.py window room/room.rvr PIN lab build lab.rwi
python run.py window room/room.rvr PIN lab read room-pull b.rcp 0 1 --consumer bob --create
```

Substitute py -3 and room-pull.exe on Windows or python3 on Linux.
History always checks the full archive. Default transfer bounds the child
snapshot to blocks of 64. For long scans --whole uploads the entire snapshot
once, including any already confirmed prefix. Switch between grants with the
same journal and higher generation. It never changes the integrity scope.
The default read limit is 64 rows even with --whole. Use --limit 4096 for
a 4096-row scan. No universal performance advantage. Window reads are
independent per chunk. Explicit --window INDEX TRUSTED_INDEX_SHA checks only
the selected chunk, file size and header against a previously fully verified
catalog. Distant corruption may be invisible. Keep pins independently.

```python
from pathlib import Path
from rove_sdk import Continuous

with Continuous(Path("room/room.rvr"), pin, "lab", "carol", Path("c.rcp"),
                create=True, whole=True) as reader:
    reader.connect(Path("room-pull"), 1)
    while (item := reader.next()) is not None:
        print(item.sample, flush=True)
        reader.confirm(item)
```

The CLI confirms on stdout flush. Use the API for explicit confirmation.
An unknown receipt requires reconciliation before --retry-unknown. Repetition
is possible. To import a frozen whole H4 journal, use history ARCHIVE PIN
SOURCE CONSUMER NEW_LOG migrate OLD_LOG OLD_LOG_SHA. Preserve the migration
report and map old_identity/N to new_identity/N. The destination filesystem
must support hard links. To return to H4 after advancing, close the new reader
and use the migrated journal and h4_source with a higher generation. Keep the
old copy frozen. Do not merge per-chunk journals. Keep your data outside the
kit and remove only the extracted kit when finished.

解压至新目录。上述示例在包内生成一次性合成文件，移除程序前请先另存需要保留的文件。按上方命令编译，使用可信的独立摘要。lab 成功需
正常退出和最终完整回执，96 条中固定 6 条模拟迟到。预测默认关闭，历史不计
实时。history 每次完整核验。短读默认分块，长扫描可用 --whole，一次传完整档，
仍需指定读取条数。重开沿用日志并提高代次。window 的显式局部模式无法发现
远处损坏。未知回执先对账再决定是否重试。迁移保留旧原件和身份映射，回退
使用已推进的新日志及报告中的 h4_source。只移除解压的程序目录。
