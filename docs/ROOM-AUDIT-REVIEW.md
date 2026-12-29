# Reviewing an interrupted history read / 中断读取的审计验收

[Runnable review](../examples/room_audit_review.py) · [Recorded output](../evidence/room-audit-review.jsonl) · [Original failures](../evidence/room-model-before.jsonl)

## Offline setup / 离线准备

Use the repository root, Python 3, g++ with C++17, and a writable build directory on a local filesystem supporting hard links. Use the unchanged Room SDK ZIPs from [preview.1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) and [preview.2](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2). The example validates package hashes, manifests and SBOM entries. No automatic downloads. Place the ZIPs here.

在仓库根目录准备两个原版包。程序只在 build 下临时解包，编译合成温湿度示例，独立核对后清理。需要支持同目录硬链接的本地文件系统，缺少支持时实验失败，不退回覆盖写入。

```text
build/room-kit-1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip
build/room-kit-1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip
```

Windows PowerShell

```powershell
py -3 -I -B -S examples/room_audit_review.py
```

Linux / WSL

```sh
python3 -I -B -S examples/room_audit_review.py
```

## How to read the report / 如何判读

1. **oldRows**. Preview.1 seals twelve rows. Preview.2 inspects a byte-identical copy. 两版入口均需确认历史已关闭，归档保持不变。
2. **rejected**. The [bounded model](ROOM-MODEL.md) found five bad receipts. Replay their inputs without expanding the enumeration. 三条缺终态的回执返回 unconfirmed，两条与终态矛盾的回执返回 conflict。原模型限一名读者、两个编号、最多一次重开和四个事件。
3. **orders**. The [worker](ROOM-COMMIT-REVIEW.md) and [supervisor](ROOM-SUPERVISOR-REVIEW.md) experiments separate body, commit, receipt and expected request. Recheck both [late orders](ROOM-LATE-REVIEW.md) with the revised observer. 主管先退出。旧读者提交前审计未知，提交后可核验旧操作。另一顺序先提交再审阅。每案另存 1,030 字节，原调用方始终未知。
4. **views**. A separate writer pauses at fixed barriers for operation 4. Only the review fixture publishes a flushed and closed staged marker by creating the final hard link exclusively. The old direct writer stays available. 暂存标记不参与判定。发布点仅指最终文件名出现，整套多文件没有事务保证。

| Observation / 观察点 | Audit / 审计 | Caller / 调用方 |
|---|---|---|
| Partial body / 半份正文 | unknown | unknown |
| Partial staged marker / 半份暂存标记 | unknown | unknown |
| Publication between samples / 核对期间发布 | reselect | unknown |
| Explicit fresh selection / 明确重新选择 | committed | unknown |
| Marker one byte short on copy / 副本标记少一字节 | unknown | unknown |

A review samples seven bounded files twice, comparing exact bytes. Changes discard the selection. A separate test step explicitly selects again. A stable result still requires the pinned source, expected request, matching body and commit. Caller confirmation additionally requires the original receipt. No redispatch. This adds a second read pass. No performance claim.

检查期间只读。新会话不能认领原结果，不能根据正文或提交替调用方确认。两次取样无法发现中间变化后恢复原样、同盘共同回退或第二次采样后的变化。仅覆盖可信单写者和固定进程顺序，未验证物理掉电、任意并发、独立见证或 ROS 互操作。旧 WSL 超时原因仍未知。

The finite schedules are regression evidence only. No general concurrency proof, independent rollback protection, physical power-loss test or new native ROS run. Before any runtime integration, specify how a user selects an immutable generation and how unsupported filesystems report capability limits.
