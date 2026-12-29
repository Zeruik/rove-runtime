# Late history commit / 主管先退出，旧读取者随后提交

[Source](../examples/room_late_review.py) · [Results](../evidence/room-late-review.jsonl) · [Original identity contract and setup](ROOM-SUPERVISOR-REVIEW.md)

Run from the checkout with the same cached Room preview.1 ZIP, Python 3 and g++.

```powershell
py -3 -I -B -S examples/room_late_review.py
```
```sh
python3 -I -B -S examples/room_late_review.py
```

The test launcher owns the processes separately. The old supervisor saves the request and dispatches its key exactly once through a local pipe. The reader pauses inside Gate after taking a snapshot and before recording a terminal result. The launcher joins the supervisor (exit 81), checks that the reader is alive and no output exists, then orders the remaining steps with events. The reader writes body and commit exclusively and exits 72 without sending a receipt. The replacement has no dispatch channel. The harness supplies no key to it.

| Old operation | Order after supervisor exit | Audit | Original caller |
|---|---|---|---|
| 2 | Inspect, release reader, inspect again from same replacement | unknown → committed | unknown → unknown |
| 3 | Release reader, join, start replacement and inspect | committed | unknown |

两端均从固定的 517 字节历史归档读取六对合成温湿度。每案另存请求和摘要 328 字节、正文和提交记录 702 字节，共 1,030 字节，不含源副本、文件系统开销和进程通信。核对前后原始文件和既存证据逐字节相同。新主管或新读取者的身份代入旧记录，结果始终未知。缺失身份、摘要及截短输入沿用内存检查。未重发请求，未补造回执。

Only these two orders were tested. The launcher survives. No OS orphan adoption, concurrent takeover writes, inspection during partial writes, external witness, power loss or ROS run was tested. Coordinated rollback of matching same-volume files remains undetectable. The older WSL timeout remains unexplained. The existing WSL configuration warning required no changes.
