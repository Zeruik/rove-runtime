# Two synthetic rooms / 双来源本地应用

[Application](../examples/room_app.py) · [Recorded report](../evidence/room-app.txt) · [Local results](../evidence/room-app.jsonl) · [Independent checks](../tests/room_app.py)

## Start here / 从零开始

Use a clean trusted checkout, Python 3.10+ and an existing C++17 compiler. Jobs use the Python sqlite3 module. No package manager, device, remote endpoint or ROS installation. The original Room SDK ZIP alone predates this example. For an isolated installation, extract the [Room kit](ROOM-KIT.md) in a fresh writable directory and copy room_app.py, room_directory.py, room_flow.py, room_job.py and room_stats.py from examples at the same source revision into its examples folder.

Windows PowerShell

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_app.py
py -3 -I -B -S examples/room_app.py --history --jobs
```

Linux

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_app.py
python3 -I -B -S examples/room_app.py --history --jobs
```

每次调用都会创建两个新会话。默认命令仅在内存中采集和登记，不写归档或任务库。仅加 --history 时封存归档并执行统计。再加 --jobs 会明确提交两个任务，A 完整计算，B 在第二段请求取消。选用 --json 可获取详细图快照和统计。报告写标准输出，任务进度和查询键写标准错误。Python 调用可用 from examples.room_app import demo, render，然后在异步入口 print(render(await demo(history=True, jobs=True)))。

## Read the report / 看懂状态

```text
A  RNP1 + RPE1 -> RN1 -> RPJ1 A <- RQS1 A     RAJ1 (A,1) -> computed
B  RNP1 + RPE1 -> RN1 -> RPJ1 B <- RQS1 B     RAJ1 (B,1) -> cancelled
```

Each source is a separate owned C++ child with an explicit [RLD1](ROOM-DIRECTORY.md) directory. Both first pairs are checked before either advances. Each source closes before its bounded in-memory history is written. A crash during capture may leave no archive. Each [read-only service](ROOM-STATS.md) answers against its own validated source session and pin. The historical job depends on the sealed archive directly. Withdrawing A from its directory affects the diagnostic edge only. The file remains available for explicit offline review.

两份原始数据的字节相同。A 要求年龄严格小于 1 ms，B 要求小于 9 ms。合成可见延迟为 1 或 8 ms，因此 A 全部 12 条迟到，B 无迟到。历史统计保留迟到样本。另对 A 发一个 1 ms 期限的查询，等 30 ms 才取结果，已过期。该反例测试服务端期限。客户端等待超时、断管、租约失效三者独立。读者等待超时仍为未知，不自动重试。此演示未注入客户端断管或物理断电。

The first-pair and service graphs capture past checkpoints. The five-second lease cannot detect hangs immediately. A service exit is explicitly withdrawn on clean close while its lease is valid. After withdrawing A's archive the application checks B again. Neither directory is a network discovery mechanism or authentication system.

## Reopen / 独立回读

Use the session and pin printed for the selected room, never the RQS1 connection ID. Windows uses py -3. Each lookup line in the progress log identifies a planned goal before submission, without proving admission. If interrupted, use only the read-only commands below. Do not rerun the demonstration to infer the earlier outcome.

```sh
python3 -I -B -S examples/room_flow.py inspect SESSION --pin PIN
python3 -I -B -S examples/room_flow.py status SESSION PIN 1
```

[RAJ1](ROOM-JOB.md) 使用一个工作进程和每套目录共 16 个任务的容量。每次完整演示占两个名额。使用独立进程读取终态，取消请求只有在工作进程确认后才算取消。computed 说明结果可重读，receipt 仍为 unknown。任务库已满时保留原目录和摘要，避免通过清理数据库重提未知任务。

## Scope / 实测范围

Run python3 -I -B -S tests/room_app.py from a full checkout. The test uses a fresh pinned kit with the five source additions. On Windows and WSL the ordinary path produced 24 samples with no history or job files. Service-only runs created no job database. The complete run retained 5718 and 5760 bytes of source records including 513 bytes of RN1 each. A fresh database retained 12288 bytes for two goals. File sizes exclude temporary journals, standard streams, allocation overhead and memory. These figures describe this fixed fixture only. The recorded Windows report omits random identifiers and local lookup pins. No ROS 2 interoperability, speed, hard timing or security claim. Prediction stays disabled.
