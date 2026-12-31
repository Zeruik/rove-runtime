# RN1 epoch binding · frozen comparison / RN1 时钟代际绑定及固定对照

[Starting source / 起点](https://github.com/Zeruik/rove-runtime/tree/ae08114c5e51f749cbecc40e7541583de7b34707) · [Independent fixtures / 独立预期](../tests/rn1_epoch_cases.py) · [Native probe / 原生探查](../tests/rn1_epoch_before.cpp)

**Question / 问题** · Can a single trusted local reader restart its simulation clock without adopting a delayed row or an old archive as a new observation? RN1 has one lab label. The [source time guard](RN1-ORDER.md) sees only its own rows. [ROE1](ROOM-ENVELOPE.md) covers one pinned nine-row history. [RSR1](ROOM-RESTART.md) reopens a finished exercise. Neither defines admission of new batch observations across a reader-initiated clock change.<br>
可信本地读端重建仿真时钟后，能否避免将迟到的旧行或旧档案当成新观测？RN1 只标注 lab。已有写端检查看不到读端自行推进的时间。ROE1 限定九行历史，RSR1 重开已结束的练习。本次只研究批次流跨时钟重开和按原时域查历史。

## Fixed workload / 固定工作负载

Use a local C++17 sender and Python reader. Two sessions have independently selected (source, clock, epoch) values (7,11,1) and (7,12,2). Each offers exactly four valid rows. Both clocks start at zero and close after the final row at 12 ms. These are simulated times. No clock conversion, network, device, prediction or processing receipt.<br>
本机 C++17 生成，Python 读取。两个会话独立选定来源、时钟和代号。每次四条合法数据，均从零开始，最后一条在 12 毫秒可见后封存。全为仿真时间。无跨时钟换算、联网、设备、预测或处理回执。

| Batch / 批次 | Capture → visible (ms) / 采集至可见（毫秒） | Age < 8 ms / 年龄严格小于 8 毫秒 |
|---|---|---|
| 41 | 0 → 1 | measurement / 可用 |
| 42 | 2 → 10 | late, keep / 迟到仍保留 |
| 43 | 11 → 12 | measurement / 可用 |
| 44 | 12 → 12 | measurement, last at the tie / 可用，同刻最后一条 |

- First run the [legacy entry](../tests/rn1_epoch_before.py). After row 1 the reader advances to 9 ms. Its writer can still produce a different batch visible at 7 ms. Expect the uncoordinated reader to close. At restart, try the first epoch's first row before the second's. Check whether the same body digest matches both complete histories. The original API checks bytes and makes no origin promise.<br>
  先跑原入口。首行后读端已走到 9 毫秒，写端仍能生成 7 毫秒可见的另一批，预期读端因时间倒退关闭。重开后先送旧首行，再送新首行。核对两份历史能否共用内容摘要。旧接口只核对内容，不承诺来源身份。
- Give **the same information** to a manual reference and the candidate. Use an explicit origin, a same-origin reader floor of 9 ms, strict per-kind numbering, an independent expected count and a separately held selection. Refuse the 7 ms offer before consuming sequence 2. If omitted, the floor cannot be inferred. A real same-epoch visibility regression at the reader must invalidate that session. No implicit retry, relabelling, sorting or clock change.<br>
  显式条件参考和候选都给同一来源键、同代 9 毫秒读端进度、严格类别编号、独立预期条数和另存选择。源端应在消耗序号 2 前拒绝 7 毫秒的输入。缺进度时不能推断。同代可见时间若实际倒退到读端则该会话失效。不自动重试、改标、排序或换钟。
- Require explicit closure or abandonment before the same source can select the next epoch. Reject stale, future, wrong-source and wrong-clock input. Missing origin stays unknown. Never mutate the selected reader on a foreign offer. Reject duplicate and skipped IDs before accounting for the four accepted records. A clock restart cannot authorize a cached old result.<br>
  同一来源显式结束或放弃后才能选择下一代。错源、错钟、过旧或越代均拒绝。无来源证据保留未知。外来记录不能改变当前读端。重复和跳号不计入四条已接收记录。重开不能让旧缓存变为当前值。
- Check the whole history before returning any row. Match a separately retained selection and a scoped closing record. Missing evidence or a missing query time means unknown. Mismatched evidence, wrong order (even with a correct digest), truncation or trailing data means rejection. Select by visibility at the requested instant, never by capture alone. At 8 ms row 1 has expired, at 10 ms row 2 is late, at 12 ms row 4 wins the tie. Before first visibility or after closure return unknown. Return historical classifications only.<br>
  返回任何一行前先核完整档案、独立选择和带代际信息的封存记录。缺证据或查询时间为未知。证据冲突、顺序错误（即使摘要相符）、截断或尾随内容都拒绝。以查询时刻看得见的最后一条为准。8 毫秒首行过期，10 毫秒第二行迟到，12 毫秒选第 4 行。首条可见前或关闭后未知。只返回历史判断。
- Preserve the old 180-byte [CLI recording](../evidence/rn1-order-example.json). Its four rows remain readable, without inventing an epoch. Report equal-content ambiguity, all extra logical bytes and any failures. No claim of authenticity, independent witness, new SDK support, universal ordering, performance or ROS parity.<br>
  保留上轮 180 字节命令行记录，四行仍能读，不补造代号。报告内容相同导致的歧义、额外逻辑字节与所有失败。范围不涉及认证、独立见证、发行包支持、通用排序、性能或 ROS 持平。

```sh
python3 -I -B -S tests/rn1_epoch_before.py
```
