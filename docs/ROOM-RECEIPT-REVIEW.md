# Who knows the outcome? / 谁能确认读取结果？

[Offline example](../examples/room_receipt_review.py) · [Windows and WSL output](../evidence/room-receipt-review.jsonl) · [Original failures and model](ROOM-MODEL.md) · [Native run](https://github.com/Zeruik/rove-runtime/actions/runs/52489841757)

## Reproduce / 复验

Use a checkout with Python 3, g++ (C++17) and the two unchanged local Room ZIPs. For each N in 1 and 2 place the corresponding ZIP at
`build/room-kit-1.0.0-preview.N/rove-room-sdk-1.0.0-preview.N.zip`.
The example checks the two SHA-256 values in the output, file manifests and SBOM entries before compilation. No downloads or ROS installation are needed.

在仓库根目录运行下列一条命令。只用预先准备的两个官方源码包及新建临时目录，不读用户归档。两个包分别使用自己的 Python 入口。第一版编译 C++ 合成温湿度源并封存两个会话，第二版读取副本。每份含六对温湿度，同一归档摘要无法区分两个会话。核对两次独立封存的身份及四份目录的内容后删除临时副本。

```powershell
py -3 -I -B -S examples/room_receipt_review.py
```

```sh
python3 -I -B -S examples/room_receipt_review.py
```

## Interpret / 判读

The closed archive is input only. Room preview.1 writes two sessions. Both kits agree on each inspection. The checkout supplies the local Gate and observer, separate from those published kits. The review drives the original five failing inputs directly without invoking the enumerator. Three idle receipts return unconfirmed. Two contradictory terminal replies return conflict. The observer stays unknown in all five.

| B, second activation / 第二次激活 | Gate audit rows / 内部历史条数 | Caller read / 读回执 | Caller cancel / 取消回执 |
|---|---:|---|---|
| 2 cancellation confirmed first | 0 | cancelled | cancelled |
| 3 committed first | 12 | history | terminal |
| 4 both replies withheld | 12 | unknown | unknown |

操作 4 只在审计端看到已提交。调用方不能据此报告成功，也不重试。读者 A 第一次激活的操作 2 到 5 最终为 history、unknown、cancelled、history。迟到的旧会话回执只进入原历史。停用后阻塞中的读者不获得数据。历史可读不表示当前有效或原观测已处理。

## Scope / 边界

The previous offline compatibility guide also runs. Saved Humble and Jazzy summaries from 20b8858 supply the lifecycle comparison. Three of fourteen selected queries per distribution allowed history. Twenty-seven earlier summaries agree after the existing timing normalization. No native execution in this review. The first harness drafts counted only one of three model summaries and compared Python tuples directly to JSON arrays. Excluding the three model entries and serializing version pairs resolved those harness errors without changing any expected result.

本次只做本机合成复验。既有模型只覆盖一名读者、两个操作编号、最多一次切换和最多四个事件。另有两名读者的固定线程顺序。没有证明任意并发、主管崩溃或断电恢复，也未验 ROS Action。预测关闭，旧版本及 D6 门槛保持。
