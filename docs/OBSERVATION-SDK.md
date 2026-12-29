# Rove Observation SDK v1 Preview 1 · 本地观测源码预览

Version 1.0.0-preview.1. Unsigned source kit for trusted classroom simulations. MIT · TechABJ ·
zeruik@qq.com. Requires Python 3.10+ and a C++17 compiler. No installation,
network, ROS or hardware required. Extract to a new user-owned folder.
Keep archives outside the kit. The shared runtime header retains its
development identifier. This kit excludes the D6 display experiment.

## First recording / 首次录制

From the extracted directory on Windows with MinGW:

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room.exe
py -3 -I -B examples/room_observe.py ./room.exe ../lesson.rn1
py -3 -I -B tests/room_contract.py ./room.exe
```

On Linux:

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_observe.cpp -o room
python3 -I -B examples/room_observe.py ./room ../lesson.rn1
python3 -I -B tests/room_contract.py ./room
```

Use a fresh archive name every time. The executable is a trusted local
child. Run only the producer you built. The program prints JSON after
the source finishes. Five temperature observations are timely on the
simulated clock. Sequence 4 is expired at exactly 8 ms. The receipt
counts **all six temperatures and three humidity rows**, including the
expired value. Recording requires permission for every advertised topic.

每次选择新的归档路径。示例只订阅温度，录制包含全部温湿度。
第 4 条温度在模拟时钟上恰满 8 毫秒，读者只收到过期原因。
完整录制回执不能证明每条消息及时。默认普通订阅，无预测或回调线程。

## Minimal API / 最小接口

The complete examples are examples/room_observe.cpp and examples/room_observe.py.
The C++ child advertises Route<1> in mC and Route<2> in thousandths
of percent RH. Multiply the sensor unit by 1000 to encode it. The source
uses nanoseconds from one synthetic epoch and sequences starting at 1
per kind. LIST only discovers topics. RECORD RN1 permits one full stream.
Both commands require LF. The stream must end with a closed state and seal.

For Python code running from the extracted root:

```python
import asyncio
from rove_observation import Session, history

async def lesson(exe, new_path):
    async with Session(exe) as session:
        reader = session.subscribe("air", "/room/humidity", "humidity/1", capacity=2)
        session.start(new_path)
        events = []
        while True:
            event = await reader.read()
            if event["event"] == "end":
                break
            events.append(event)  # this fixture has just three humidity rows
        receipt = await session.finish()
    archive = history(new_path, expected_sha256=receipt["sha256"])
    return events, archive
```

Session is single-use. Inspect session.topics inside the context.
A mismatched schema fails before a subscription is created. All readers
share one asyncio loop. Never block that loop. The recorder holds up to
16 named slots with 1–64 pending rows per slot. Default depth is 4.

|Result|Interpretation / 含义|
|---|---|
|observation|Timely at dequeue in simulated time. Read row.value and row.unit. 及时交付，不代表业务已处理。|
|expired|No live value. source_late or queue_age. read_timed(ms) also checks host offer-to-handoff time. 过期，不是空闲等待超时。|
|gap|Inclusive first–last, aggregate causes such as overflow, paused, closed or offline. 缺号原因是区间汇总，不逐条猜测。|
|callback|Explicit worker only. ok confirms return within budget. A timeout or cancellation can leave execution unknown. 超时不可自动重试。|
|history|Explicit post-seal query. Never changes live counts. 历史补读单列。|
|end|Reader accounted through the source frontier. Await finish() for the full archive receipt. 不代表全部及时。|

## Cancellation and recovery / 取消与补读

Call reader.stop() to detach and wake a waiting read. Rejoin the same
key with the same topic during the session for a new generation and a
gap covering detached and offline rows. stop(revoke=True) permanently
retires this slot in the session. A key does not authenticate a user.
Pause clears queues. Resume accepts new rows only. A new process starts
a fresh session. Leaving before grant wakes readers with source_incomplete.
Exiting early during recording cancels pending work. Treat any unsealed
file or missing receipt as incomplete. Preserve the file and retry with
a new path. A cancelled wait on finish() alone does not cancel the source.
Exit the session to close it.

For a bounded synchronous computation only, create a separate worker
before start with session.isolate("slow", "/room/temp", "temperature/1",
callback, capacity=1, timeout_ms=20). Enter its async context, start the
session and consume the iterator through end alongside ordinary readers.
Callback receives (event, cancellation_event), must return None and
cooperate with cancellation. It has one in-flight slot. The host budget
covers enqueue through confirmation. On timeout inspect worker.unknown_seq.
Further observations are quarantined. worker.cancel() requests cancellation,
not thread termination. Exit waits up to one second and can raise TimeoutError.
Retry await worker.wait_closed() after the computation returns. A permanently
blocked callback may prevent interpreter shutdown.

Only after full completion and worker exit call worker.recover(path).
The recorder rereads and verifies the entire file. Only gaps, expired
and quarantined rows qualify. Failed, uncertain and invalidated callback
attempts are excluded. No automatic retry. Recovery requires a fresh
slot, preflight for all topics and at most 256 KiB of history. Repeated
queries repeat history. See tests/room_contract.py for a runnable example.
Keep short work on ordinary readers. Assigning a thread to each reader
lost most fast samples on burst input in prior tests.

慢回调必须有界并配合取消。退出不保证立即终止线程。出现未知结果时，
先核对应用自己的处理记录。补读只查已核验的历史，不重新执行回调。
不要给全部读者分配线程。旧实测中突发输入发生严重缺失。

## Compatibility / 兼容范围

The v1 surface is Session, history and API_VERSION. Internal modules
may change. H5 and this kit use different live startup protocols. Exchange
only sealed RN1 history. Bare history(path) verifies internal consistency
but cannot authenticate a producer or prove it recorded a complete session.
A trusted expected_sha256 pins the RN1 body, not the process identity.
History omits topic names and lifecycle events. No RVR1 migration, plugin
ABI, ROS wire support, real-time deadline guarantee or device control.
Keep H5 in its own directory. To roll back, return to H5 with a copy of
a verified RN1 archive. Remove only the extracted kit and its compiled
example when finished. Keep user data separately.
