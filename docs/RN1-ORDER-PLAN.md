# RN1 source order v1 · fixed checks / RN1 源端时序 v1 固定判据

Base [8681a3d](https://github.com/Zeruik/rove-runtime/tree/8681a3d92c6ad35792627351b7461ffd40d7b8ec). One serialized, offline writer uses the existing lab clock and RN1 message kinds. All times are synthetic nanoseconds. No change to the Room profile, RN1 bytes, RGD1 lifecycle, SDK packages or ordinary subscriptions.<br>
基于上述提交。只考察同一写端串行产生的一条离线 RN1 流，所有类别使用同一个仿真时钟，单位为纳秒。Room 配置、RN1 格式、RGD1 生命周期、已发包和普通订阅均保持原样。

## Before implementation / 实现前

The general runtime permits equal captures. The Python RN1 reader requires strictly increasing captures **within each kind** and nondecreasing visibility **across all kinds**, including kinds without subscriptions. The existing lesson guards one batch route. The Room profile has a separate, bounded sample schedule.<br>
通用运行时允许相等的采集时间。Python RN1 读端要求**同类采集时间严格递增**，**整条流可见时间不倒退**，包括未订阅的类别。原入门示例只保护单条批次路径。Room 配置另有受限的采样计划。

[Probe / 探查程序](../tests/rn1_order_before.cpp) · [Literal expectations / 固定预期](../tests/rn1_order_cases.py)

1. Combine visible times 105 (batch), 108 (unsubscribed field), 106 (batch). A batch-only reader must accept the first two rows and reject the third. A matching history digest must not legalize the regression.<br>
   将两条批次记录与一条未订阅的记录交错排列，依次在 105、108、106 可见。只订阅批次的读端应接受前两行，拒绝第三行。即使摘要相符，历史读取也应拒绝逆序。
2. The new source must decline the third offer **before** issuing a sequence. Another kind may have an older capture. Equal visibility is legal. An independent valid batch at 102/108 must still receive sequence 2.<br>
   新写端应在分配序号前拒绝第三次输入。不同类别可有更早的采集时间，可见时间允许相同。另一条合法批次在 102 采集、108 可见，应仍取序号 2。
3. Missing times mean unknown. Negative or out-of-domain times, visibility before capture, invalid values, equal or regressing captures within a kind and falling visibility yield no row. Refusals must preserve both clocks and numbering. Zero is a known time. Accept the maximum signed 64-bit nanosecond. Closing the writer bars later offers.<br>
   时间缺失判未知。负值或越界时间、先可见后采集、非法值、同类采集相等或倒退以及全流可见倒退均不出行。拒绝不推进时钟或序号。零是已知时刻，接受有符号 64 位纳秒上限。写端关闭后不再出行。
4. Preserve valid late rows. At a reader limit of 8 ms, age 7,999,999 ns is eligible at visibility. Ages 8,000,000 and 8,000,001 ns are late. Eligibility belongs to the reader. History never becomes a live value, a delivery acknowledgement or proof of processing. No retry.<br>
   保留合法的迟到行。读端采用 8 毫秒严格上限，年龄差 1 纳秒才到期时仍可用，刚好到期和超出 1 纳秒均迟到。资格由读端判定。历史不能当作当前值、交付确认或处理证据。不自动重试。
5. Reconstruct the previous 172-byte history from its [recorded rows](../evidence/first-batch-debian.json), check its pinned SHA-256, and read it with **both original ZIPs**. Preserve the [ordinary RN1 workload](../evidence/rn1.jsonl) byte for byte, 60 + 30 + 6 rows, 3,640 raw bytes, 90 eligible and 6 late. A sealed RN1 history adds 81 bytes to that body. Check per-row identity as well as totals.<br>
   从上轮留存的行重建 172 字节旧档，核对固定摘要并用两份原包回读。普通负载三类分别 60、30、6 行，保留原始 3,640 字节，90 条到达时可用、6 条迟到。RN1 历史头尾另占 81 字节。逐行核对身份和总数。

Use the [pinned ZIPs / 固定原包](START.md#sha256) and a trusted local C++17 compiler. Reproduce the original failure only with the following command. No change to previous evidence, performance experiment, paper or releases.<br>
使用固定原包及本地可信 C++17 编译器。以下命令只复现原有问题。保留旧证据、性能实验、论文和发行状态。

```sh
python3 -I -B -S tests/rn1_order.py baseline "ZIP_FOLDER"
```
