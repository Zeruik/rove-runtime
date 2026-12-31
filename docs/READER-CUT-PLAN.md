# Relative clock limits / 相对时钟界限

[Starting source / 起点](https://github.com/Zeruik/rove-runtime/tree/5aeea0ef4e097a3db0724ecd34b203e73c839729) · [Rove input / 自建输入](../examples/reader-window.json) · [Check / 复验](../tests/reader_cut.py)

**Before changing either reader / 修改两种读法之前** · Give the same synthetic bytes, independently specified selection, digest, clock and local origin to the optional adapter and an ordinary RN1 caller with explicit checks. Use only the reader projection. Neither consumer has the source selection time or a full history. Each test copy has its own matching digest, except when a missing selection is the subject of the test.<br>
给可选适配器和显式核验的普通 RN1 调用方相同的自建合成字节、另定的选择条件、摘要、时钟与本地身份。只传读者窗口，双方都看不到来源原查询时间和完整历史。每份测试副本都配有匹配的摘要，专测缺失依据时除外。

- **Bounds / 上限** · A source selection uses whole simulated milliseconds. It must fit in a safe integer after conversion to ns. Let M = 9,007,199,254,740,991 and H = 9,007,199,254,000,000 ns. An exact cut need not be millisecond-aligned. It must be no later than the source selection and therefore no later than H. Even with a matching digest, refuse H+1, M−1, M, M+1 and M+2 for populated and empty windows. Also refuse a late fact in a claimed row, a wrong unit or type, and an unrepresentable time. An absent expected cutoff stays unknown.<br>
  来源按仿真整毫秒查询，换成纳秒后必须仍可精确表示。记安全整数上限为 M，整毫秒可达上界为 H。窗口可细到纳秒，但不得晚于原查询，故不能超过 H。有行与空窗均应拒绝上述五种超界截止点，即使摘要相符。声称可用的行有迟到证据、单位或类型不符、时间无法表示时也拒绝。缺少预期截止点则未知。
- **Same service / 同等服务** · Position the two original captures 8 and 6 ms before H. Make all evidence available by H−1. At H−1 both references qualify historically. At H only the second qualifies. Preserve both rows and the exact release time in both cases. Also test a capture exactly at H. An empty success has no index, verified row clock or known cause. No delivery or processing by another application follows.<br>
  将自建样例的两次采集设在 H 前 8 和 6 毫秒，两行证据都在 H−1 时齐备。H−1 时两条引用均合格，H 时仅第二条合格，两次都必须保留两行及精确开放时间。另测恰在 H 采集的单行。合法空窗无索引，无已核验行时钟，原因未知。不能推断其他应用收件或处理。
- **Independent paths / 独立路径** · Compare the whole projection, local age, RN1 bytes, RNE1 seal and CLI result. Check C++17 framing, then use each pinned Room preview in an isolated process to read the inner RN1 history. Separately test plain RN1 and RNE1 at M, M+1, 2⁶³−1 and 2⁶³ ns. Only the last is out of range in that separate format. No performance, live clock or transport claim.<br>
  对比原行、引用年龄、RN1 字节、RNE1 封存与命令行输出。核对 C++17 成帧，再用锁定的两代 Room 预览包在独立进程读取内层 RN1 档案。另以原生 RN1 和 RNE1 测上述四个纳秒值，只有最后一个超出这套独立格式的范围。不作性能、在线时钟或传输结论。
