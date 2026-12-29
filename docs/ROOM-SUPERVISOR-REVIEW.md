# Recovering an old request / 主管重启后核对历史请求

[Offline example](../examples/room_supervisor_review.py) · [Original owner loss](ROOM-OWNER.md) · [Worker protocol](ROOM-COMMIT-REVIEW.md)

Use the same cached preview.1 ZIP and prerequisites as the worker review. Run from the checkout root with Python 3 and g++.

```powershell
py -3 -I -B -S examples/room_supervisor_review.py
```
```sh
python3 -I -B -S examples/room_supervisor_review.py
```

The launcher generates a closed twelve-row history and copies it to each disposable case. Before dispatch the first supervisor generates two random generation IDs and writes a request including the sealed source identity, the owner and reader generations, reader A, epoch and operation. It saves a separate digest before starting its worker. After the worker exits, the supervisor saves any received reply and exits abruptly with code 81. No live worker survives this cut.

新主管只接收案例目录，另起核对进程。旧主管产生的两个会话标识没有通过启动器传给新主管。核对器先检查固定 RN1 摘要、封存内容、原请求和请求摘要，再用旧身份验证结果正文、提交记录与回执。没有可核对的身份就保留未知。重启路径没有重新派发读取的入口。新主管或新读者即便使用相同操作号，也不能认领历史结果。

The launcher knows the expected cases for assertions. Missing request or digest, shortened seal, source or request and changed generations are in-memory checks. The trusted single-writer files share one volume. The request digest supplies no independent proof against coordinated replacement or rollback. This fixture makes no claim about simultaneous loss, an orphan still writing, physical power loss, ROS concurrency or general recovery. No automatic retries. Temporary copies are removed after verification.

[Windows and WSL results](../evidence/room-supervisor-review.jsonl)

| Original operation | Worker exit | Audit | Original caller | Added logical bytes |
|---|---:|---|---|---:|
| 2 saved reply | 0 | committed | history | 1304 |
| 3 body only | 71 | unknown | unknown | 737 |
| 4 no reply | 72 | committed | unknown | 1030 |

Each total includes 264 B of intent plus 64 B of digest and all saved result files. Source copies, filesystem metadata and pipe traffic are excluded. Source and evidence bytes stayed unchanged on inspection.

首次导入误选同名测试模块，在启动案例前失败。已明确导入 examples.room_owner。WSL 原有配置警告未改动。旧 24 秒超时根因仍未知。本次无原生 ROS 或托管 CI 重跑。
