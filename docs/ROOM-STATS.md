# RQS1 · Read-only room statistics / 本机只读统计

One client owns a child over local standard streams. The child calls the original room/1 observe() once at startup. Its C++ producer finishes six paired synthetic ticks before the service accepts a request. All results describe that immutable historical snapshot. A later connection starts another simulation.

现有 Health 只返回相关编号和节点状态，RPE1 WATCH 订阅参数变化。这里由读者主动请求温湿度区间的样本数、迟到数、最小值、最大值与总和。保留迟到值，按 total / count 算均值，再除以 1000 得摄氏度或相对湿度百分数。两个字段的相同序号来自同一采集轮。查询不写历史、不改变配置、不启用预测。

## Try it / 使用

In a clean checkout use the following commands. Alternatively extract [Room SDK](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) into a new folder, add only [room_stats.py](../examples/room_stats.py) under examples and follow the same commands. The published ZIP itself predates RQS1. Windows uses profile.exe and py -3. Use an existing g++ and Python 3.10+.

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_stats.py temperature
python3 -I -B -S examples/room_stats.py humidity --first 2 --last 5
```

在源码根目录编译。每次 CLI 会新开会话。如需比较同一快照，将以下代码保存到根目录，用 python3 -B -S 运行。

```python
import asyncio
from examples.room_stats import connect

async def main():
    async with connect() as service:
        a, ra = await service.begin(1, "temperature")
        b, rb = await service.begin(2, "humidity", 2, 5)
        print(await service.cancel(a) if ra["status"] == "pending" else ra)
        print(await service.finish(b) if rb["status"] == "pending" else rb)

asyncio.run(main())
```

## Protocol and limits / 契约

- One exchange at a time, up to two admitted tickets. The ready frame is ["RQS1",session,0,"ready"]. Each ASCII JSON line contains [version,session,id,operation,...]. begin adds field, first, last and TTL in ms. finish and cancel carry no arguments. The response echoes the active session and ID followed by status and optional state or statistics. ID 1..2147483647, inclusive tick range 1..6, TTL 1..60000 ms. A session token correlates trusted local processes only.
- begin reserves work. finish computes synchronously once. cancel can win only before finish starts. No background worker or interruption of active computation. The service checks elapsed monotonic time on the next exchange and before returning stats. TTL starts at admission. A client timeout separately bounds its wait, normally five seconds. Neither budget constrains physical display or scheduling.
- A repeated begin returns duplicate with the stored state. Changed field, interval or TTL returns conflict. busy consumes a ledger ID. No eviction. After 32 retained IDs new valid requests receive limit. Up to 128 input lines of at most 512 bytes including LF per session. Excess closes the pipe. The consumer must close its context after cancellation of an exchange.
- 完成后重复 finish 或 cancel 只返回 terminal 和旧状态。computed 只说明服务端计算过，不能证明读者已处理。未登记编号返回 unknown。客户端在超时、断管或回复不可信时关闭本次交换通道，保留 unknown 且不自动重试。重启拒绝旧票据，旧进程的结果无法由新会话推断。没有持久去重、跨会话恢复、物理断电或安全认证保证。
- ROS 2 services also correlate a request with a response. The reserve/finish split, local cancellation, expiry, tombstones and immutable fixture here are Rove specific. No ROS discovery, DDS, ROS service type support or verified ROS client interoperability for this feature. Existing Trigger checks cover another interface. [Parity criteria](PARITY-GATES.md).

## Verification / 复验

From a full checkout run python3 -I -B -S tests/room_stats.py. The [test](../tests/room_stats.py) unpacks the pinned source kit, adds only the service, compiles the producer and compares CLI responses to a separate ordinary run on the same deterministic fixture. It finishes two tickets in reverse order. It also holds a computed reply inside the test reader for a client timeout and stops one isolated test service after admission. These injected failures provide no outage frequency estimate.

[Windows and WSL](../evidence/room-stats.jsonl) · 温度 1–6 共 6 条，总和 123000 mC。湿度 2–5 共 4 条，总和 180500 m%RH。各有 1 条迟到。两端均验证取消、队满、相同和冲突编号、过期、重启旧会话拒绝、错误版本和超长行退出。未计网络成本或速度。性能分支保持暂停，旧 WSL 24 秒超时仍未归因。
