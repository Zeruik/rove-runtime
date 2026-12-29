# Two local readers across deactivation / 停用时的在途读取

[Native run](https://github.com/Zeruik/rove-runtime/actions/runs/52486417367/job/162373491932) · [Local gate](../tests/room_read_cut.py) · [Native callback](../tests/room_managed.py) · [Results](../evidence/room-read-cut.jsonl)

The existing [serial bridge](ROOM-BINDING.md) checks the source session and a native state snapshot. A directory lease indicates availability only at observation time. A task record describes its own job. Neither proves that a particular read completed. The new fixture adds two trusted reader threads inside the lifecycle worker. There is still one native lifecycle client. No external data endpoint.

## Contract / 交付边界

Each activation selects a verified closed RPJ1 session. A grant identifies reader A or B, activation epoch and session ticket. One admission per reader per epoch. Admission takes an immutable snapshot under a lock. Copy and test barrier occur outside it. The final decision under the same lock orders the result against deactivation. A completed read can survive a later stop. A stop before that decision revokes the result even if copying finished. Stop does not erase a snapshot already held internally. Neither delivery to another process nor downstream processing follows from that decision.

每轮两个读者均已复制同一份 12 条历史。先完成的读者在停用前交回结果。另一读者在最后核验前等待，直到原生停用成功且 GetState 回读 inactive 后才放行。此时返回 revoked 和零条记录。两个新读请求都被拒绝。清理、重配、激活后显式授予新会话读取资格，旧票据不能跨会话读取。授权是可信本地对象，无身份认证保证。

|Round|Completed locally|Withheld|Receipt seen by observer|Reopen|
|---|---|---|---|---|
|1|A, 12 rows|B, 0 rows|A history, B revoked|Initial grants|
|2|B, 12 rows|A, 0 rows|A revoked, B unknown|Both old grants refused|

Epoch 2 deliberately suppresses B's acknowledgement after the read returns. A separate test queue checks local completion. Only the receipt queue informs the observer. The duplicate negative probe uses the consumed grant and cannot enter the copy operation. No automatic retry. Both threads joined in each round. The original observations remain historical with unknown processing. The simulated omission does not measure real transport loss.

## Recheck / 复核

- Windows and WSL ran `tests/room_parameters_stage.py` using the pinned kit, with the two local threads and a software stop. No native ROS claim for these runs.
- Humble and Jazzy ran the same barriers with native ChangeState and GetState at ef4fa2fb877851e0065a3d1d440202688120a3f9. Existing isolated room workflow with parameters, atomic_view, managed_history, late_history and lifespan only. Noetic ran the prior 6 + 3 echo only.
- From repository root use `py -3 -I -B -S tests/room_read_cut_review.py` on Windows or `python3 -I -B -S tests/room_read_cut_review.py` on Linux. Both checked the two new summaries, 17 previous summaries excluding run identifiers, and two lifespan traces with elapsed-time inequalities and callback sequences. SDK revision is exported as sdkRevision as in v1.

限定两种确定性交错，未覆盖同时到达的多个生命周期客户端、无序调度压力、崩溃后持久授权或硬实时。旧串行检查仍独立保留。下一步可单独验证最终判定已完成、回执跨停用延迟到达时的会话归属。
