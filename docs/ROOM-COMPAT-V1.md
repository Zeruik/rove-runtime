# Room compatibility example v1 / 本地兼容示例与验收清单

TechABJ · zeruik@qq.com · MIT · Source checkpoint only

## Offline / 离线复核

From the repository root, use the existing Python 3 interpreter. For a standalone copy preserve these four files and their relative paths, with the JSONL bytes unchanged (LF).

- [examples/room_compat_review.py](../examples/room_compat_review.py)
- [evidence/room-binding.jsonl](../evidence/room-binding.jsonl)
- docs/ROOM-COMPAT-V1.md
- [LICENSE](../LICENSE)

Windows PowerShell

```powershell
py -3 -I -B -S examples/room_compat_review.py
```

Linux / WSL

```sh
python3 -I -B -S examples/room_compat_review.py
```

Expected first line / 首行应为

```text
Room compatibility v1 | offline only | 19 summaries | 5 rejected mutations
```

Exit zero requires a pinned SHA-256, run and job identity, the exact distribution and case set, cross-record checks and five rejected counterexamples in memory. These cover truncation, missing Noetic baseline, promoting an unknown response to success, leaking rows after deactivation and inventing a callback after writer exit. The first development mutation hit the selected-state check before the withheld-data check. The final case targets cached_active directly.

只读固定文件，不接收路径或其他参数。仅依赖 Python 标准库，无 ROS、网络、命令执行或设备接口。非零退出时保留原文件，检查换行、版本和错误项，不修改固定摘要来获取通过。脚本与证据一起被替换时，内置摘要无法提供独立认证。以下链接指向完整仓库中的扩展资料。

## Checklist / 对照表

|Check|Verified scope / 已验范围|Limit / 边界|
|---|---|---|
|[Temperature + RelativeHumidity](ROOM-NODES.md)|Noetic、Humble、Jazzy 各往返 6 + 3，八份文件未变|一次一条在途，9 条原始可见时间未知。Noetic 仅覆盖该项|
|[GetParameters](ROOM-ROS-PARAMETERS.md)|关闭会话的查询，三次回调、两次答复|取消本地 future 后服务端仍可继续，不能补签未知答复|
|[SetParametersAtomically](ROOM-ATOMIC.md)|仅临时合成历史筛选节点。非法组合拒绝，有效组合接受，最后一次超时后读回 1、1|未修改原档或线上配置。未知不重试|
|[ParameterEvent](ROOM-EVENT-ORIGIN.md)|专用历史主题收到四条，两个独立会话。624 B 加可选 439 B|相同内容不能唯一关联任何单条回执，时间未知|
|[GetState + ChangeState](ROOM-BINDING.md)|14 个状态快照。每版 26 次读取检查中 3 次取得历史、13 次不可用、6 次不匹配、4 次未知|原生服务配私有本地检查管道。RPJ1 已关闭，修订 12、事件末序号 2。active 不证明实时可读或任务完成|
|[Reliable KEEP_LAST](ROOM-QOS.md)|读端深度 8，双方 transient local，写深度 1 或 3 分别收到第 5 或第 3–5 对|volatile 读端在窗口内未见旧记录。缺失原因未知|
|[Lifespan](ROOM-LIFESPAN.md)|深度 4。存活写端 60 秒收到 4、5，0.5 秒未见历史。主动退出后均未见历史|模拟 81 ms 加入时第 4 对已过 8 ms 应用期限，第 5 对仍有效。两类时钟分开|

## Native provenance / 原生复验条件

[Run 52485097177](https://github.com/Zeruik/rove-runtime/actions/runs/52485097177/job/162368996970) used [source 55c6482](https://github.com/Zeruik/rove-runtime/tree/55c64820f1dd6f7847c05b9a74ecd52a9abe9854) and the [isolated workflow](../.github/workflows/room.yml). The offline record has three echoes and eight further summaries per ROS 2 distribution. The SDK fixture is pinned Room SDK 1.0.0-preview.1, separate from the observation kit and subsequent releases. Six paired filter samples and the 6 + 3 echo are distinct fixtures.

Only authorized maintainers in the existing disconnected room lab may repeat the native example. Confirm main SHA and preinstalled types first. Use parameters, atomic_view, managed_history, late_history and lifespan only. Keep image digests, non-root read-only isolation, localhost and the existing resource limits. Stop on missing dependencies or unknown outcomes. Preserve new logs separately, without overwriting v1. Main may advance. Offline review does not launch or certify a new ROS run.

[Action](ROOM-ROS-ACTION.md) remains blocked by missing suitable types. Dynamic discovery equivalence, live synchronization, concurrent transitions, physical systems, hard deadlines and [performance parity](ROOM-CHOICES.md) are outside this example. Prior failures remain recorded, including the Humble count API mismatch. Ordinary observation remains default. Prediction stays off. No runtime or SDK release.

下一步先定义并发读取与停用请求交错时的证据边界，区分已返回历史、已拒绝和结果未知。没有新的隔离证据前保持串行限制。
