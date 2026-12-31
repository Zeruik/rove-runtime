# Was this record queried that late? / 这份记录查到那么晚了吗？

Two synthetic records can yield the same window bytes. A request at **15,000,001 ns** exceeds the first record’s **15 ms** query by one nanosecond. A second record queried at **16 ms** can cover it. The format-wide ceiling alone accepts both.<br>
两份合成记录可以给出完全相同的窗口。读者要查 **15,000,001 纳秒**，比第一份记录的原查询时刻 **15 毫秒** 晚了一纳秒。另一份记录查到 **16 毫秒**，可以覆盖这个时刻。只查格式的全局上限会放行两份窗口。

Use the optional [record reader](../tools/record_window.py) when you have separate evidence of the source query. The [original reader](READER-WINDOW.md) still checks the projection and its global limits. It cannot check a source time absent from the projection. Do not fall back to it to bypass missing evidence.<br>
有独立的原查询依据时，可选用[按记录核验的读端](../tools/record_window.py)。[原读端](READER-WINDOW.md)仍检查窗口及全局范围，无法检查窗口中没有的原查询时刻。缺少依据时不要退回原入口绕过核验。

## Read one record / 读取一份记录

From a trusted source checkout on Linux with Python 3.10+ and its standard library, run this [Rove example](../examples/reader-window.json). The example has two historical rows. Its capture span ends at 9 ms, the original source query is at 14 ms and the selected cut is 14,000,000 ns.<br>
在可信 Linux 源码根目录使用 Python 3.10 以上版本及标准库运行[自建样例](../examples/reader-window.json)。两条历史行的采集区间截至 9 毫秒，来源原查询时刻为 14 毫秒，读者指定的截止时刻为 14,000,000 纳秒。

```sh
python3 -I -B -S tools/record_window.py \
  --scope paper box review light --clock paper-us us 6 \
  --local 24 5 1 --at-ns 14000000 --record page-a \
  --binding RQB1:page-a:sim-ms:14:105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca \
  --binding-sha256 fd6291084e1f7018593bda9e19f4c0f74abcf54b57e611ced6f5eb41f952095c \
  < examples/reader-window.json
```

Expect `history` with `record.id=page-a` and `record.selection_at_ms=14`. Both observations remain in the report. Their local references were respectively expired and eligible then. Remove the entire `--binding-sha256` argument and its value to see `unknown`. Changing only `--record` to `page-b` gives `rejected / record_mismatch`.<br>
预期返回历史，记录编号为 `page-a`，原查询时刻为 14 毫秒。报告保留两条原观测，本地引用当时分别已过期和合格。去掉 `--binding-sha256` 参数及其值会返回未知。只将 `--record` 改为 `page-b` 会因记录编号不符被拒绝。

| State / 状态 | Exit / 退出码 | What the reader can conclude / 能确认的范围 |
|---|---:|---|
| `history` | 0 | Read the original rows and inspect each age. The in-memory RN1 index holds row numbers. / 读原行并逐条看年龄，内存 RN1 索引只存行号引用。 |
| `empty` | 0 | No eligible rows here. No verified row clock or exclusion cause. / 该窗口无合格行，行时钟未经核验，具体原因未知。 |
| `unknown` | 3 | Expected evidence or input is missing. / 缺少独立依据或输入。 |
| `rejected` | 2 | An asserted bound, identity, digest, format or time conflicts. / 明示的上限、身份、摘要、格式或时间冲突。 |

Only `history` returns an index. Unknown and rejected replies contain no rows. The CLI prints one `rove.record-references/1` report and writes no files. A usage error exits 2 with help. All reports keep `current=false`, `downstream_delivery_ns=null` and `retry=false`.<br>
只有历史状态返回索引。未知与拒绝均不返回行。命令行输出一份上述版本的报告，不写文件。参数语法错误时显示用法并退出 2。所有报告都不把历史算作当前值，不推断下游交付时刻，不自动重试。

## Keep the evidence separate / 独立保管依据

1. **Source verifier / 来源核验方** · Select an immutable record ID. Read the actual whole-millisecond `selection.at` from its verified source record. Verify the exact window and cut independently. Form `RQB1:<record-id>:sim-ms:<selection-ms>:<window-sha256>` in ASCII with no trailing newline. The inner digest covers the entire canonical window **including** its final LF.<br>
   为记录选定不变的编号。从已核验原记录读取实际的整毫秒查询时刻 `selection.at`，独立核对窗口及截止点。按上式生成 ASCII 选择串，串尾不换行。串内摘要覆盖完整规范窗口，**包含**窗口末尾的换行。
2. **Caller / 调用方** · Keep the expected ID and SHA-256 of that exact token independently. Supply them as `--record` and `--binding-sha256`. Pass the token as `--binding`. Retain the expected scope and cut. Choose a fresh local origin. Do not calculate the trusted digest from a token just received.<br>
   另存预期编号和该选择串的 SHA-256，分别传给 `--record` 和 `--binding-sha256`。选择串传给 `--binding`。保留预期范围与截止点，每次选择新的本地身份。不能根据刚收到的选择串现算可信摘要。
3. **Reader / 读端** · Check `end_ms × 1000000 ≤ at_ns ≤ selection_ms × 1000000 ≤ 9007199254000000`. The cut may be finer than a millisecond. Keep the original clock, epoch and units. Never infer the upper bound from the capture span, the requested cut or a later record.<br>
   检查上述整数关系，截止点可细到纳秒。保留原始时钟、代际和单位。不能从采集区间、请求时刻或更晚的记录反推上限。

**Trust limit / 信任边界** · Substituting the time alone failed the digest check. Replacing both the token and its separately held digest for the same ID made both paths accept the later time. The digest checks consistency. It cannot authenticate the verifier, detect joint replacement or reconstruct an omitted source history. Three synthetic causes of an empty result produced identical reports.<br>
只改查询时刻会导致摘要核验失败。同一编号的选择串和另存摘要被一起替换时，两条路径都接受了更晚的查询时刻。摘要只能核对一致性，不能认证核验方、识别共同替换或还原未提供的原始历史。迟知、撤回和缺回执三种合成情形给出了相同的空窗报告。

## Compare two records / 对照两份记录

The Python API receives one byte string plus the expected scope, clock, local origin, exact cut, record ID, token and token digest. This short exercise gets those inputs from the [frozen synthetic cases](../tests/record_window_cases.py). The last column shows whether an in-memory index exists.<br>
Python 接口接收窗口字节和预期范围、时钟、本地身份、精确截止点、记录编号、选择串及其摘要。这里从[预先固定的合成用例](../tests/record_window_cases.py)取输入，末列表示有无内存索引。

```sh
python3 -I -B -S - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path("tests").resolve()))
from record_window_cases import cases
from tools.record_window import receive
trials = cases()
for label in ("before", "equal", "after", "other_record", "empty_equal", "empty_after", "missing_binding"):
    raw, expected, _ = trials[label]
    report, index = receive(raw, **expected)
    print(label, report["state"], report["reason"], index is not None)
PY
```

```text
before history exact_cut True
equal history exact_cut True
after rejected record_cutoff False
other_record history exact_cut True
empty_equal empty no_supported_rows False
empty_after rejected record_cutoff False
missing_binding unknown missing_record_evidence False
```

## Evidence and costs / 证据与成本

[Fixed plan / 固定判据](RECORD-WINDOW-PLAN.md) · [Ordinary caller / 普通对照](../evidence/record-window-before.json) · [Independent checks / 实测](../evidence/record-window-debian.json) · [Regression / 回归](../evidence/record-window-regression.json)

On native Debian 13 x86-64, the ordinary caller and the new reader agreed on all 22 cases with the same evidence. Four produced history, four valid empty results, four unknown and ten refusals. Both Room SDK previews read all four inner RN1 archives. The kits do not check RQB1. The new entry leaves their formats unchanged.<br>
在原生 Debian 13 x86-64 上，证据相同时普通调用方和新读端对 22 例判断一致。4 例返回历史，4 例合法空窗，4 例未知，10 例拒绝。两版 Room SDK 均读回 4 份内层 RN1 档案。旧包不核验 RQB1，原格式未改动。

For the 808-byte lesson the token, expected ID and detached digest used 86 + 6 + 64 bytes, versus 64 bytes for the projection digest alone. At the same local origin the CLI report grew from 1,227 to 1,357 bytes. These logical sizes exclude argument names, quoting and filesystem overhead. There is no speed or network claim.<br>
对这份 808 字节的入门样例，选择串、预期编号和独立摘要分别占 86、6、64 字节。原入口只需 64 字节窗口摘要。在相同本地身份下，命令行报告由 1,227 增至 1,357 字节。逻辑大小不含参数名、引号和文件系统开销，不推断速度或网络收益。

For full checks use an existing C++17 `g++`. The second command also reads both pinned local Room ZIPs from [the installation guide](START.md). Replace `KIT_DIR` with their directory. Neither test downloads anything. Windows, ROS and live sources were not tested here.<br>
完整核验使用已有的 C++17 编译器 `g++`。第二条命令还会读取[安装指南](START.zh-CN.md)中两份固定的本地 Room ZIP，将 `KIT_DIR` 换成所在目录。两项测试均不下载文件。本次未验 Windows、ROS 或在线来源。

```sh
python3 -I -B -S tests/record_window.py
python3 -I -B -S tests/record_window.py --kits KIT_DIR
```

## Read it again / 再读同一份窗口

[Optional scoped reuse / 可选的限定范围复用](BINDING-CACHE.md) keeps only the selection and its scope for a bounded session. Each read still needs independent evidence. Even at eight reads per window this cost 99 B more than a lossless compact full selection in the fixed offline comparison. Ordinary reads remain the default.<br>
可在限定会话内只保留选择串和范围。每次读取仍需独立依据。在固定离线对照中，即便每窗读取八次，复用仍比逐次发送完整紧凑选择依据多 99 B。普通读取保持默认。
