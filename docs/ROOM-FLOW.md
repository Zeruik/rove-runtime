# One room archive from observation to result / 贯通同一份温湿度归档

Use a fresh checkout or add [room_flow.py](../examples/room_flow.py), [room_stats.py](../examples/room_stats.py) and [room_job.py](../examples/room_job.py) from the same commit to examples in a fresh [Room SDK extraction](ROOM-KIT.md). This is a source integration candidate. The published ZIP remains unchanged. Use C++17, Python 3.10+ and Python's sqlite3 for jobs. In PowerShell use profile.exe and py -3. Run at kit root.

## 1 · Observe / 查询、采集、选择是否留档

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_flow.py query
python3 -I -B -S examples/room_flow.py run
python3 -I -B -S examples/room_flow.py run --age 1 --change 20 9 --history
```

Each launch starts a distinct local synthetic node. query shows fresh defaults. run reports its own parameter snapshots. The last command records six temperature and humidity pairs and the parameter changes. Save session as SESSION and history.pin as PIN separately. The example changes max age after two ticks. Equality with the deadline counts as late. Without --history, --events returns changes without retaining files.

普通观测、参数事件和留档分开选择。后续请把 SESSION 和 PIN 替换成最后一次留档输出中的两个值。query 不能查询已关闭的历史节点。inspect 读取封存状态。restore 只取旧配置，启动新会话，不能用来续做未知任务。

## 2 · Ask / 指定档案与区间

```sh
python3 -I -B -S examples/room_flow.py inspect SESSION --pin PIN
python3 -I -B -S examples/room_flow.py stats SESSION PIN humidity --first 2 --last 5
```

The service validates the pinned ledger and RN1, then uses the original per-tick classifications. Expect four humidity readings, total 180500 m%RH, one late. All rows are historical. Divide total by count and by 1000 for percent RH. source.session identifies the archive. The response session identifies the current service connection. Reopening the same source creates a new ticket namespace. The original [RQS1](ROOM-STATS.md) connect() without source still simulates a fresh node.

区间统计从已核验的封存记录中读取，不重新生成观测。每次连接最多两个待处理请求、32 个已登记编号。请求票据不能当作任务编号。只有完整六轮双类型归档可以统计。摘要不匹配、取消的前缀或损坏档案均拒绝，不回退到新模拟。

## 3 · Work / 发起任务、取消与重开查询

```sh
python3 -I -B -S examples/room_flow.py start SESSION PIN 1 --pace-ms 1500
python3 -I -B -S examples/room_flow.py cancel SESSION PIN 1
python3 -I -B -S examples/room_flow.py status SESSION PIN 1
python3 -I -B -S examples/room_flow.py start SESSION PIN 2
python3 -I -B -S examples/room_flow.py status SESSION PIN 2
```

Use another terminal for cancel while the first task is still running. Wait for its terminal record before explicitly starting a different task. Full-archive job 2 should report six samples per field and totals 123000 mC and 270750 m%RH. Reopen status from a new process. The database retains the latest checkpoint for up to 16 goals with one active worker per kit. See [RAJ1](ROOM-JOB.md) for transaction boundaries.

cancel_requested 只表示收到取消意图。cancelled 才表示工作进程已确认。computed 表示有已提交且重验一致的结果，receipt 仍为 unknown。中断后用 status 查看已提交段数，未知任务不自动重试。不要为了重试而更改编号、清除数据库或重建归档。跨副本回退及断电恢复未验证。

## 4 · Python SDK / 同一来源

Save at kit root and run with python3 -B -S. This explicitly creates one new archive and one new task.

```python
import asyncio
from examples import room_flow as room

async def main():
    record = await room.observe(10, 1, change=(20, 9), history=True)
    key = record["session"], record["history"]["pin"]
    print(key)
    answer = await room.stats(*key, "humidity", 2, 5)
    print(answer)
    if answer["status"] == "result":
        print(await asyncio.to_thread(room.start, *key, 1, feedback=print))
        print(room.status(*key, 1))

asyncio.run(main())
```

## 5 · Evidence / 成本与反例

From the checkout run python3 -I -B -S tests/room_flow.py. The [integration test](../tests/room_flow.py) compares two sealed histories with identical 517 B RN1 files. Their first two age limits differ, 1 versus 9 ms. Both finish at 9 ms. Reusing the final setting or a fresh default simulation would silently change the number of late readings. Each field actually has two late readings in the first archive and zero in the second. The reader restores the historical labels without treating replay as live delivery.

[Windows and WSL](../evidence/room-flow.jsonl) · 本例普通与事件模式无历史文件。第一份历史共 7459 字节，含 517 字节 RN1。统计查询未创建任务库。三个任务后的数据库为 12288 字节，另一次 16 个任务时为 24576 字节。这里只计留存文件内容，不涵盖进程内存、临时日志或实际磁盘写入量。中断由测试回调在第三段提交后抛出异常，另有 RAJ1 独立进程退出证据。未做 ROS 互通、性能对标、大规模或硬实时验收。预测关闭。
