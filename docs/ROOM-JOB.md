# RAJ1 · Segmented historical statistics / 分段历史统计

A local subset of the [ROS 2 action pattern](https://design.ros2.org/articles/actions.html) for a single trusted kit. It implements explicit admission, progress, cooperative cancellation, status and stored results. No action server, ROS types, DDS discovery, native ROS compatibility, control interface or network transport. The existing SamplingJob produces samples, [RQS1](ROOM-STATS.md) evaluates a short question on finish, and [RPJ1](ROOM-LEDGER.md) seals the original records. RAJ1 reads a complete RPJ1 pair archive after the producer exits. The job owns no sensor or live subscription.

## Try it / 运行

In a clean checkout with Python 3.10+ including sqlite3 and g++ use the following commands. Or extract the [pinned Room SDK](ROOM-KIT.md) and copy [room_stats.py](../examples/room_stats.py) and [room_job.py](../examples/room_job.py) into examples. These two files are additions to the public ZIP. On Windows use profile.exe and py -3. No new packages or service installation.

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_cli.py run --history --change 20 8
python3 -I -B -S examples/room_job.py start SESSION PIN 1 --pace-ms 1500
```

Replace SESSION and PIN with session and history.pin from the JSON. Keep a separate copy of that pin. In a second terminal at the same root use the same values.

```sh
python3 -I -B -S examples/room_job.py status SESSION PIN 1
python3 -I -B -S examples/room_job.py cancel SESSION PIN 1
python3 -I -B -S examples/room_job.py status SESSION PIN 1
```

示例把每段间隔设为 1500 ms，便于观察。默认无等待。取消是可选步骤，若想查看完整结果，可另行明确发起编号 2 的新任务。进度只表示该时点已提交的段数。即使进度 6/6，只有独立的 computed 终态才提供结果。取消请求先记为 cancel_requested，工作进程观察到并提交 cancelled 后才算取消。结果已提交时，后来的取消返回原终态。退出码 0 表示命令返回了记录，须检查 state。未确认的请求不要重发。退出码 2 表示拒绝或未知。终端中断后用 status 查原编号。

Python callers can import run and inspect from examples.room_job. run(session,pin,goal,feedback=print) invokes the callback synchronously after each committed progress record. A slow callback delays the worker. inspect(session,pin,goal) uses read-only SQLite access. inspect(session,pin,goal,cancel=True) requests cancellation. Exceptions or missing output leave the outcome unknown until inspected. No automatic restart or retry.

## Evidence boundary / 证据边界

- Local IDs 1 through 2147483647 belong to a single source session. A changed pin is refused. A new source can reuse a number. One worker per kit holds a separate SQLite write transaction for its lifetime. Another start returns busy. Status and cancellation use the short transactions in build/room-jobs/jobs.sqlite. The lease uses worker.sqlite. Use one local filesystem and OS at a time. Cross-OS simultaneous access and network mounts are outside scope.
- A maximum of 16 admitted goals share the kit. No automatic eviction. Use another clean kit for new experiments when full. Preserve the original kit, history, pins and database for inspection. Never discard them to replay an uncertain job.
- Stored progress is a single latest checkpoint per goal. The worker scans six pairs, accumulating integer statistics and retaining late samples. Before publishing it checks the pinned archive again and compares against an independent batch calculation. Readback checks the stored digest, identity and completed result against the archive. An incomplete checkpoint has outcome unknown whether live or abandoned. Inspection never resumes work or changes the archive. A missing, damaged or inaccessible database cannot prove prior completion. Common rollback, lost databases, physical power interruption and untrusted writers are outside these guarantees.
- 只读查询不构成结果交付确认。receipt 保持 unknown，服务端算完不代表用户已收到或处理。无持久的跨副本去重，不能根据损失的证据判定从未执行。无实时、性能或 ROS 互通结论。

## Reproduce / 复验

Run python3 -I -B -S tests/room_job.py from the full checkout. The [driver](../tests/room_job.py) uses temporary installations, real child processes, and a test-only barrier after committed feedback. It stops its own synthetic worker outside a write transaction. This deliberately small fixture verifies lifecycle semantics. No sustained throughput or large-archive measurement.

[Windows and WSL observations](../evidence/room-job.jsonl) · Two segments before confirmed cancellation. Cuts after three and six segments remained unknown. A cut after requesting cancellation at one segment left cancellation unconfirmed. A separate worker exited after result commit without emitting it. Readback found the statistics with receipt unknown. Corrupting a disposable result caused refusal. All original fixture bytes were preserved. The first Windows driver attempt had a quoting error before interruption tests and was excluded. Replaced that test barrier literal and bounded the worker wait.

两个平台在 16 条任务记录时数据库文件占 24,576 字节，锁文件 0 字节。单份 RN1 样例 517 字节。数据库包括两份来源的多条记录，不能把大小比值当作每个任务的放大倍数。未计 SQLite 临时日志、目录、外部工具及文件系统分配。普通订阅不创建该数据库。此前 WSL 24 秒超时仍未归因。
