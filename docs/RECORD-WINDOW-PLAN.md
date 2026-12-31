# Limit a window to one record / 按单份记录限制窗口

**Fixed before the additional reader / 新读端实现前固定** · [Starting source / 起点](https://github.com/Zeruik/rove-runtime/tree/9bef40cde6b4d389cfd3f99adb314621680c180e) · [Independent inputs and ordinary RN1 checks / 独立输入与普通 RN1 核验](../tests/record_window_cases.py)

A plain `kinet.reader-window/1` projection omits the enclosing source query time. Its end is the end of a capture interval. The last possible whole-ms query across the entire format is 9,007,199,254 ms. Neither number tells the receiver when this particular record was selected.<br>
普通窗口未携带原查询时刻。窗口末端表示采集区间的终点，整个格式的整毫秒上限是 9,007,199,254 毫秒。两者均无法说明这份记录实际查询到了何时。

## Independent evidence / 独立依据

Use a separate Rove application token `RQB1:<record-id>:sim-ms:<selection-ms>:<window-sha256>`. It is ASCII with no line ending. A verifier that knows the source selection keeps the expected record ID and the SHA-256 of the exact token separately. The window digest inside the token includes the window's final LF. The ID matches `[a-z][a-z0-9-]{0,31}`. The time is a nonnegative canonical decimal whole millisecond with no leading zeroes. Each digest has 64 lowercase hex digits. No change to the external window or RN1.<br>
另用一个 Rove 应用选择串，语法如上。它只含 ASCII，不带换行。了解原查询的核验方另存预期记录编号和选择串的 SHA-256。串内的窗口摘要覆盖窗口的末尾换行。编号满足上述规则，时间为无多余前导零的非负十进制整毫秒。两份摘要均为 64 位小写十六进制。外部窗口和 RN1 均不改动。

Require the original group, session, reader, source, row clock when present, independent local origin and exact cut T. In addition, enforce `end_ms × 1000000 ≤ T ≤ selection_ms × 1000000 ≤ 9007199254000000`. Reject before indexing or accepting an empty window. Never derive a missing selection from T. Missing input or detached expectations stay unknown. Conflicting or malformed evidence is refused. Both outcomes withhold all rows and local history. The caller must keep the trusted selection separate. Joint substitution of all evidence cannot be detected here.<br>
沿用组、会话、读者、来源、有行时的行时钟、本地独立身份及精确截止点 T，再核验上述不等式。在生成索引或接受空窗前检查。缺输入或独立依据时返回未知，不能从 T 反推查询时刻。冲突或格式错误时拒绝。这两种结果都不返回行和本地档案。可信选择依据必须由调用方另行保管，所有依据同时被替换时此处无法检测。

## Frozen comparisons / 固定对照

1. **One nanosecond / 一纳秒** · Use the [Rove example](../examples/reader-window.json) as a source of two synthetic rows. Their evidence is complete at 14 ms. With a 15 ms source query, accept 14,999,999 and 15,000,000 ns as history. Reject 15,000,001 ns even though it fits the format. Repeat with zero rows. For a distinct 16 ms record accept the exact same 15,000,001 ns projections. The declared reader at 15 ms cannot infer which of two records to use from identical window bytes.<br>
   取自建样例中的两行合成数据，14 毫秒时证据已齐。原查询为 15 毫秒时，前一纳秒及等于上限可回读，后一纳秒拒绝。空窗同理。对另一个原查询为 16 毫秒的记录，同样的两份 15,000,001 纳秒窗口应当可读。仅凭相同的窗口字节不能选择记录。
2. **Uncertainty / 不确定性** · A valid empty window has no row clock proof, index or known exclusion cause. Late knowledge, withdrawal and missing evidence can produce the same bytes. No caller may infer delivery, current usability, processing or retry. Also check a missing selection, substituted record or bytes, mismatched epoch, unsupported version or units and an out-of-range selection.<br>
   合法空窗无行时钟证明、无索引，排除原因未知。迟知、撤回和缺证据可能得到相同字节。不得推断交付、当前可用、处理或重试。另测选择依据缺失、记录或字节被换、代际不符、版本或单位不符和选择越界。
3. **Fairness / 同等信息** · First record the existing projection-only path as a diagnostic with less information. Then give the ordinary RN1 caller and the additional reader the exact same token, detached expectations, window and selection. Compare decisions, original rows, ages, RN1 reference history, seal, logical sizes and both released Room readers. No performance target, upstream software, hardware or ROS test.<br>
   先记录原窗口入口在信息不足时的行为。再将完全相同的选择串、另存依据、窗口和选择条件交给普通 RN1 调用方与新读端。对比状态、原行、引用年龄、RN1 引用档案、封存、逻辑大小及两代 Room 读端。无性能目标，不运行上游软件、硬件或 ROS。
