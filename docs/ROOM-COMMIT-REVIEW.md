# Room history after worker exit / 读取进程退出后的提交核对

[Example](../examples/room_commit_review.py) · [Windows and WSL](../evidence/room-commit-review.jsonl) · [Prior receipt review](ROOM-RECEIPT-REVIEW.md)

From the checkout root with Python 3, g++ and the pinned Room preview.1 ZIP at
`build/room-kit-1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip`, run one command.

```powershell
py -3 -I -B -S examples/room_commit_review.py
```
```sh
python3 -I -B -S examples/room_commit_review.py
```

旧包编译 C++ 合成源并封存六对温湿度记录。父进程保存可信会话、封存摘要、读者 A、激活期 1 和每次不同的操作编号。每行使用独立的一次性读取进程和一个新建的只读核对进程。两端各跑三行。原始 517 字节 RN1 与同目录文件逐字节不变。

| ID | Last durable file observed after exit / 最后落盘 | Exit | Audit / 提交 | Caller / 回执 | Additional logical bytes |
|---|---|---:|---|---|---:|
| 2 | parent saved received reply | 0 | committed | history | 760 |
| 3 | complete body only | 71 | unknown | unknown | 337 |
| 4 | worker saved commit, exited before sending | 72 | committed | unknown | 558 |

The local Gate completed an in-memory history read in all three cases. Exclusive writes flush and fsync each file. A body alone cannot show durable commitment. A commit binds the result digest and ordered pending/history versions to the expected key. A separate caller record binds the same key and commit digest. Only the normal case transmits a receipt through a local pipe. A fresh process verifies exact canonical bytes against the pinned source without calling Gate or dispatching work. Wrong operation, wrong session and shortened body/marker are checked in memory. No automatic retry. Counts exclude source seals, build files, pipe traffic and filesystem overhead.

退出码 71 和 72 来自测试读取进程主动异常退出。父进程保持运行并提供原始操作身份。临时副本验后清理。此例没有验证主管进程本身丢失身份后的恢复、同盘共同回退、独立可信存储、目录掉电持久性或并发写者。新进程只核对历史，不证明订阅及时、业务处理完成或跨会话去重。未新增 ROS 运行或 CI 结论。WSL 启动时已有配置警告，未修改系统设置。
