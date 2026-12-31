# One clock for one RN1 stream / 一条 RN1 流共用一个时钟

[First batch / 批次入门](FIRST-BATCH.md) · [C++17 header / 头文件](../src/experimental/rove/rn1_order.hpp) · [Runnable source / 可运行示例](../examples/rn1_order.cpp)

**Source experiment · `rn1-order/1` / 源码实验**. Use one writer when a local simulator interleaves several kinds of observations. Both published Room previews still read the original RN1 format. Neither ZIP includes this guard. Ordinary subscriptions and the Room CLI are unchanged. Prediction stays off.<br>
本地仿真把多类观测交错输出时，用同一个写端检查时序。两代 Room 预览包仍读取原有 RN1 格式。两个 ZIP 都不含新检查，普通订阅和 Room 命令行保持原样，预测默认关闭。

## Why a batch can break another reader / 为什么单独看批次会判断错

A batch is visible at 105 ns. Another field becomes visible at 108 ns. The next batch says 106 ns. Looking only at batches, 105 → 106 is fine. The reader checks **every row** before selecting its subscriptions, so 108 → 106 closes the session. A valid archive digest cannot fix this ordering error.<br>
批次先在 105 纳秒可见，另一类消息在 108 纳秒可见，下一批却标为 106 纳秒。只看批次，105 → 106 没有问题。读端在筛选订阅前会检查**每一行**，所以 108 → 106 会导致会话关闭。即使归档摘要正确，也不能消除这个时序错误。

## Try it / 动手试

From a clean source checkout on Linux, use a trusted C++17 g++ and Python 3.10+. Start in the repository root. Use a fresh output directory each time. Stop if a command fails and keep the files for inspection. The recorder creates a new file exclusively.<br>
在 Linux 的干净源码目录中，准备可信的 C++17 编译器 g++ 和 Python 3.10 以上版本。从仓库根目录执行。每次使用新的输出目录，任一步报错就停下并保留文件。录制器只创建新文件，不覆盖原档。

```sh
mkdir -p build
mkdir build/order-v1
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental examples/rn1_order.cpp -o build/order-v1/source
build/order-v1/source > build/order-v1/rows.txt 2> build/order-v1/issues.txt
cat build/order-v1/issues.txt
cat build/order-v1/rows.txt
python3 -I -B -S tools/rove_node.py --record build/order-v1/demo.rn1 < build/order-v1/rows.txt > build/order-v1/events.jsonl
python3 -I -B -S tools/rove_node.py --history < build/order-v1/demo.rn1 > build/order-v1/history.jsonl
cat build/order-v1/events.jsonl
cat build/order-v1/history.jsonl
```

The first two lines below are diagnostics on stderr. Only the last four lines go to the RN1 reader on stdout. Do not merge the streams.<br>
下方前两行诊断写入标准错误，后四行才是送给 RN1 读端的标准输出。请把两路分开。

```text
rn1-order/1 visibility_order
rn1-order/1 unknown_time
RN1 lab 3 1 100 105 41
RN1 lab 1 1 100 108 20000
RN1 lab 3 2 103 108 44
RN1 lab 3 3 104 8000104 45
```

- **42 and 43 / 第 42 和 43 批** · Batch 42 would rewind visibility. Batch 43 has no visible time. Both are withheld. Batch 44 is a new observation with batch sequence 2. The other field has its own sequence.<br>
  第 42 批会使可见时钟倒退，第 43 批缺可见时间，两条均不输出。第 44 批是一条新观测，仍取批次序号 2。另一类别独立编号。
- **45 / 第 45 批** · Its age at visibility is exactly 8 ms. The default reader marks it `late` and keeps it in history. The extra `notify` for the other field is a local notification. Four recorded observations produce four historical rows.<br>
  可见时年龄恰好 8 毫秒。默认读端判为迟到并保留历史。另一类别产生的额外 `notify` 只是本地通知。四条原始观测回读为四条历史。

## Call the writer / 调用写端

```cpp
#include <rove/rn1_order.hpp>

rove::rn1_order::v1::Source writer;
auto offer = writer.offer<3>(100, 105, 41);  // capture_ns, visible_ns, batch
```

One noncopyable `Source` owns its routes. Use `offer<1>` for mC, `offer<2>` for m%RH and `offer<3>` for an integer batch ID. Use integer simulation nanoseconds, 0 through 2⁶³−1. Pass `std::nullopt` for a missing timestamp. Zero is a real timestamp in this model. Write each accepted row once, with LF, in call order. Keep the diagnostic separately. On a write failure, stop using the session and preserve the unknown outcome.<br>
每个不可复制的 `Source` 独占自己的路径。类型 1 为毫摄氏度，类型 2 为千分之一相对湿度百分点，类型 3 为整数批次号。仿真时间使用 0 至 2⁶³−1 的整数纳秒。缺失时传 `std::nullopt`，零是已知时间。按调用次序逐条写出并加换行符 LF，诊断单独保存。下游写入失败就停止使用该会话，保留结果未知。

| `offer.status` | Meaning and response / 含义和处理 |
|---|---|
| `emitted` | A row is available in memory. The reader still decides freshness. Downstream delivery and processing are unknown. / 已生成内存行。时效由读者决定，交付和处理仍未知。 |
| `unknown_time` · `invalid_time` | Missing clock, or outside 0 ≤ capture ≤ visible ≤ 2⁶³−1. Do not infer a time. / 缺时标或时间超出约束，不推测补值。 |
| `capture_order` · `visibility_order` | Capture must strictly increase within its kind. Visibility can tie across the stream but cannot decrease. / 同类采集时间必须严格递增，全流可见时间可以相同、不能倒退。 |
| `invalid_value` · `sequence_limit` | Value outside the kind's schema or no representable next sequence. Do not wrap. / 值超出类别范围或下一个序号不可表示，禁止绕回。 |
| `encoding_error` · `source_unknown` | Noncanonical output or an internal exception. The route may already have advanced. No row leaves the guard. The session closes. / 编码异常或内部抛错，原路径可能已消耗序号。检查器不返回数据行，关闭会话。 |
| `closed` | Terminal, including after explicit `close()`. Start a separate writer and reader only for a new session. / 已结束，显式关闭后也如此。新会话单独创建写端和读端。 |

Invalid input advances neither clock nor sequence. No status triggers a retry. An RN1 stream carries only admitted rows. To account for rejected offers, retain the source diagnostics as well. The guard does not reorder events, repair archives, coordinate multiple writers or track an independent reader clock advanced outside this row stream. It does not cover RGD1 lifecycle transitions. Roll back at a session boundary by using the original route and reader again. Save the archives unchanged.<br>
输入校验失败不推进时钟或序号，任何状态都不会触发自动重试。RN1 流只含已接受的行。要统计拒绝情况，请另存源端诊断。本检查不重排事件、不修复档案、不协调多个写端，也不知道读端在本流之外主动推进的时钟。RGD1 生命周期转换另行处理。回退时结束当前会话，新会话使用原路径和原读端，保留旧档不变。

## Compatibility evidence / 兼容证据

[Fixed checks / 冻结判据](RN1-ORDER-PLAN.md) · [Original failure / 原始失败](../evidence/rn1-order-before.json) · [Both kits / 两代实测](../evidence/rn1-order-debian.json) · [CLI and format fault / 命令行及格式故障](../evidence/rn1-order-example.json)

To verify the guard using both [original unsigned ZIPs / 两份原始未签名包](START.md#sha256), replace `ZIP_FOLDER` with their directory. The checker verifies SHA-256, licenses and SBOM entries, compiles against each kit's headers and starts its Python reader in a separate process.<br>
将 `ZIP_FOLDER` 换成存放两个原包的目录。检查器先核对摘要、许可和物料清单，再用各自头文件编译，并在独立进程中导入对应 Python 读端。

```sh
python3 -I -B -S tests/rn1_order.py candidate "ZIP_FOLDER"
```

- **Debian 13 x86-64 · g++ 14.2.0 · Python 3.12.16**. Both previews accepted the guarded stream. The earlier 172-byte history was reconstructed from the saved ASCII rows and checked against the original digest before both readers returned three history rows. The earlier temporary files were not retained.<br>
  在上述环境中，两版都接受了通过检查的流。上轮临时文件未保留，本轮从当时留存的 ASCII 行重建 172 字节旧档，先核对原摘要，再由两代读端各回读三条历史。
- **Ordinary load / 普通负载** · Each kit read the same 3,640 bytes, 90 eligible rows and six late. All 96 remained in the 3,721-byte sealed history. The separate four-row CLI example produced 99 bytes of data and 180 bytes of history. Both SDK source builds matched the released ZIPs byte for byte.<br>
  两版各读取相同的 3,640 字节，90 条到达时可用、6 条迟到。带头尾的 3,721 字节历史保留全部 96 条。另一个四行命令行示例的数据为 99 字节，历史为 180 字节。两版从源码重建的包分别与发行 ZIP 逐字节一致。
- **Additional failure / 追加反例** · The first guard passed the fixed time cases but let a grouped timestamp `8,000,100` through. Both readers rejected it. A test-only C++ formatting facet reproduces this without changing host settings. The guard now checks the serialized decimal fields. A mismatch returns `encoding_error`. The next offer returns `closed`. This adds work on the optional path. No speed claim.<br>
  初版通过固定时序用例，却放行了带千位分隔符的时间，两代读端均拒绝。测试仅在子进程内模拟数字分组，无需改系统设置。现在写端额外核对整行十进制字段，异常时报告编码错误，下一次调用报告已关闭。可选路径因此增加开销，未测加速。

The tests do not exhaust the sequence space or force arbitrary allocation failures. No new Windows, WSL, ROS, hosted CI, hardware or real-time validation. This is a source contract, with no new negotiated wire format or SDK release.<br>
未耗尽序号空间，也未注入任意分配故障。本轮未新测 Windows、WSL、ROS、托管 CI、硬件或实时性。此版本号只标识源码契约，没有新的在线协商、传输格式或 SDK 发行。

## When a reader advances independently / 读端主动推进时钟

Use the separate [RNE1 source example](RN1-EPOCH.md) to report the reader's progress, start a new epoch and ask which batch was visible before closure. The ordered writer described here still operates on its own rows alone.<br>
读端可通过独立的 [RNE1 源码示例](RN1-EPOCH.md)反馈进度、显式进入新一代并回查关闭前可见的批次。本页原写端仍仅检查自身写出的行。
