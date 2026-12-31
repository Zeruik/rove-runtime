# Which rows could this reader use? / 这个读者当时能用哪些行？

An optional [Rove reader](../tools/reader_window.py) accepts a single `kinet.reader-window/1` projection from a trusted offline exercise. You can check its scope and inspect the rows as history. A reader may have enough evidence for a row at a time when the local reference is already too old to use.<br>
可选的 [Rove 读端](../tools/reader_window.py)接收一次可信离线演练给出的指定读者窗口，核对范围，再回查历史行。即使该读者当时已有充分证据，本地引用也可能已经过期。

## Try it / 试用

Run at the root of a trusted source checkout on Linux with Python 3.10+ and its standard library. The [two-row input](../examples/reader-window.json) was written independently for Rove. It illustrates the projected format only. It contains no upstream full history, program or recorded receipt from a real system.<br>
在可信 Linux 源码根目录运行，只需 Python 3.10 或更高版本及标准库。[两行输入](../examples/reader-window.json)由 Rove 独立编写，只演示投影格式，不含上游整页历史、接收程序或真实系统回执。

```sh
python3 -I -B -S tools/reader_window.py \
  --scope paper box review light --clock paper-us us 6 \
  --local 9 2 1 --at-ns 14000000 \
  --sha256 105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca \
  < examples/reader-window.json
```

The result is `history`. Look at `rows[].observation` for the preserved values and `reference_age` for the local test. The simulated cutoff is 14 ms. The age limit is strictly less than 8 ms.<br>
输出为 `history`。在 `rows[].observation` 查看保留的原值，在 `reference_age` 查看本地判断。仿真截止时刻为 14 毫秒，引用年龄必须严格小于 8 毫秒才合格。

| Source row / 原序号 | Capture → visible / 采集至来源可见 | Evidence known / 证据齐备 | RN1 reference / 本地引用 | Age at cut / 当时年龄 |
|---|---|---|---|---|
| 1 · 318 lx | 6 → 7 ms | 14 ms | 1 | 8 ms · `expired_then` 已过期 |
| 4 · 321 lx | 8 → 9 ms | 14 ms | 2 | 6 ms · `eligible_then` 当时合格 |

Changing only `--at-ns` to `14000001` returns `rejected / cutoff`. To ask about a different instant, obtain a separately verified projection for that instant. Do not filter a later file back in time.<br>
只将 `--at-ns` 改为 `14000001` 会得到 `rejected / cutoff`。查询其他时刻须另取该时刻独立核验的窗口。不能从更晚的文件倒推早先资格。

## What to supply / 需要提供什么

- **Input / 输入** · The trusted producer must verify the original history, request, calculation receipt and exact cutoff, then emit its restricted window. Retain the expected SHA-256 of those window bytes separately. Only the digest above applies to this example. Recomputing an expectation from untrusted input defeats the comparison. The reader accepts canonical, sorted ASCII JSON with a single final LF, at most 65,536 bytes and 64 rows. It takes no paths or commands.<br>
  可信上游先核验原历史、请求、计算回执及指定截止时刻，再输出受限窗口。另存该窗口字节的预期 SHA-256。上面的摘要只适用于本例。不能从待审输入自行计算预期值。读端只从标准输入接收键有序、无多余空白、末尾单个 LF 的规范 ASCII JSON，最多 65,536 字节、64 行，不接受路径或命令。
- **Scope / 范围** · `--scope` specifies group, session, reader and source. The supported labels and units are `light/lx`, `mass/g` and `surface/mCel`. `--clock` specifies the external clock name, original tick unit (`ns` or `us`) and epoch. `--at-ns` is the exact simulated reference time. `--local` is a separate caller-assigned RNE1 source, clock and epoch. Use a fresh local identity for each selection. This stateless reader cannot detect reuse across invocations.<br>
  依次指定组、会话、读者和来源。可识别照度、质量、表面温度及上述对应单位。时钟参数依次为外部时钟名、原刻度单位及代号。截止时刻采用仿真参考纳秒。另由调用方分配本地 RNE1 来源、时钟和代号。每次独立选择应使用新的本地身份，无状态读端无法发现跨次复用。
- **Time / 时间** · Preserve source capture and visibility in ms. Check the mapped lower and upper bounds of reader receipt, processing and readiness in ns. Require visibility by the first receipt bound, readiness by confirmation and both confirmation and mapping knowledge by the cutoff. The combined evidence time must equal the later of those last two facts. A missing proof in an asserted eligible row invalidates the projection.<br>
  原样保留毫秒采集和来源可见时刻，核对读者收件、处理及就绪映射区间的纳秒上下界。来源须在最早收件前或同时可见，就绪上界不得晚于确认，确认及映射获知都不得晚于截止。合并证据时刻须为这两项的较晚值。声称合格的行缺少必要依据时整窗拒绝。

| State / 状态 | Exit / 退出码 | Interpretation / 解释 |
|---|---|---|
| `history` | 0 | Preserved historical rows only. / 仅返回历史行。 |
| `empty` | 0 | Valid window with no supported rows. No row clock, index or exclusion reason can be inferred. / 合法空窗，无合格行，不能推断行时钟、生成索引或猜测排除原因。 |
| `unknown` | 3 | No input bytes, expected cutoff or separately retained digest. / 缺输入字节、预期时刻或独立摘要。 |
| `rejected` | 2 | Scope, version, digest, timing, shape or representability conflict. No partial rows. / 范围、版本、摘要、时间、结构或可表达性冲突，不返回部分行。 |

The CLI returns `rove.reader-references/1`. `current=false`, `downstream_delivery_ns=null` and `retry=false` hold throughout. No processing or delivery to another application is inferred. Invalid command syntax exits 2 with usage help. Discard interrupted output.<br>
命令行输出上述报告。当前值始终为否，下游交付未知，不自动重试，也不推断其他程序已处理。参数语法错误时显示用法并退出 2。输出中断须丢弃该次输出。

## Which cuts can the source cover? / 来源能覆盖哪些截止点？

The `kinet.reader-window/1` profile uses relative simulation time within a selected clock epoch. A source selects history at a whole millisecond. A reader can ask about an earlier, exact nanosecond. Never round the reader’s request to a millisecond.<br>
本接口在选定的时钟代际内使用相对仿真时间。来源按整毫秒选取历史，读者可以查询此前某个精确的纳秒。不能把读者的查询时刻取整到毫秒。

| Quantity / 时间量 | Inclusive maximum / 上限含等号 | Use / 用途 |
|---|---:|---|
| Safe integer M / 安全整数 M | `9007199254740991` | Local ticks or late facts in the source history. / 来源历史中的本地刻度或迟到事实。 |
| Whole source ms / 来源整毫秒 | `9007199254` | Largest whole millisecond convertible to safe ns. / 换成纳秒后仍可精确表示的最大整毫秒。 |
| Window cut H / 窗口截止点 H | `9007199254000000` ns | Last possible cut for this profile. / 该格式可达的最晚截止点。 |
| Plain RN1 or RNE1 / 原生 RN1 或 RNE1 | `9223372036854775807` ns | Separate native clock range. / 独立的原生时钟范围。 |

The producer must verify `end_ms × 1000000 ≤ at_ns ≤ selection.at × 1000000 ≤ H`. The projection omits `selection.at`. This entry checks the interval end and global ceiling. With separate evidence of the actual source query, use the [record-specific reader](RECORD-WINDOW.md) to enforce its earlier limit as well.<br>
上游须核实上述完整关系。窗口没有原查询的 `selection.at`，此入口检查区间末端与全局上限。若另存了原查询依据，可用[按记录核验的读端](RECORD-WINDOW.md)进一步检查该记录可能更早的上限。

- **H−1 and H / H−1 与 H** · Both cuts are legal when supported. In the example below the first reference ages from 7,999,999 to 8,000,000 ns. It expires exactly at H. Both original rows remain in history.<br>
  在依据充分时，这两个截止点都合法。下例首条引用的年龄从 7,999,999 变为 8,000,000 纳秒，恰在 H 过期。历史始终保留两条原行。
- **H+1 through M / H+1 至 M** · Even a verified empty window must return `rejected / archive_cutoff`. No source query in whole milliseconds can cover those final 740,991 ns.<br>
  即便是摘要匹配的空窗，也须按归档范围拒绝。没有可表示的整毫秒查询能覆盖末尾这 740,991 纳秒。
- **Beyond M / 超过 M** · The JSON reader returns `rejected / integer_range` for M+1 and M+2. Unsupported CLI syntax exits 2. Keep the original input. Never clamp, round, wrap, change the unit, import Unix nanoseconds or silently start another epoch.<br>
  JSON 读端按整数范围拒绝 M+1 与 M+2。命令行语法不受支持则退出 2。保留原件，不截断、不舍入、不回绕、不换单位、不导入绝对 Unix 纳秒，也不自动换代。

### Try one nanosecond / 动手试一纳秒

Use the same checkout and Python as above. The input builder and its separately fixed test digests are for Rove’s own synthetic examples. Each trial has its own local identity.<br>
使用上文同一份源码与 Python。以下生成器与另存的固定摘要只用于 Rove 自建合成样例。每次选择分配独立的本地身份。

```sh
python3 -I -B -S - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path("tests").resolve()))
from reader_cut import H, REQUEST, high_example, ref
from tools.reader_window import receive
tests = json.loads(Path("evidence/reader-cut-debian.json").read_bytes())["windows"]["decisions"]
for i, (name, at) in enumerate([("H-1", H-1), ("H", H), ("H+1", H+1)], 1):
    data = ref.encoded(dict(high_example(), at_ns=at))
    args = dict(REQUEST, origin=(10, 2, i), at_ns=at, pin=tests[name]["input_sha256"])
    report = receive(data, **args).report
    ages = [r["reference_age"] for r in report["rows"]] if report["state"] == "history" else None
    print(name, report["state"], report["reason"], ages)
PY
```

```text
H-1 history exact_cut ['eligible_then', 'eligible_then']
H history exact_cut ['expired_then', 'eligible_then']
H+1 rejected archive_cutoff None
```

The last line shows `None` because a rejected report has no rows field or index. Check `state` before using any rows. In particular, `empty` cannot tell you whether evidence arrived late, was withdrawn or was missing. Even a verified digest cannot recover that distinction.<br>
最后一行打印 `None`，因为拒绝报告没有行字段或索引。使用任何行之前先读 `state`。合法空窗也无法区分迟知、撤回或缺少证据，核对摘要同样无法还原原因。

## What RN1 stores / RN1 存什么

Use `from tools.reader_window import receive` in a trusted checkout. Pass the window bytes and the keyword arguments `scope=("paper","box","review","light")`, `clock=("paper-us","us",6)`, `origin=(9,2,1)`, `at_ns=14000000` and `pin` set to the independently retained window digest. Read `.report`. Only `history` also returns `.index`, an in-memory [RNE1 recording](RN1-EPOCH.md). The CLI writes no archive.<br>
在可信源码中按上述方式导入函数，传入窗口字节和列出的关键字参数，`pin` 取另存的窗口摘要。读取 `.report`。只有历史结果另含 `.index`，即内存中的 [RNE1 记录](RN1-EPOCH.md)。命令行不写档案。

RN1 batch IDs carry original row numbers. Local sequence numbers start at 1. The reference retains the source capture in ns and only becomes visible at the selected cut. That release time says nothing about when Rove received the bytes. The original value, unit, visibility, evidence times and external clock remain in the report. Source sequence gaps are preserved. Duplicate or decreasing sequences and equal or decreasing captures are refused because this RN1 profile needs ordered captures.<br>
RN1 批次号只承载原行号，本地序号从 1 起。引用精确换算原采集纳秒，只在指定截止时刻开放。这个时刻不能证明 Rove 何时收到字节。原值、单位、来源可见、证据时间与外部时钟仍在报告中。保留原序号间隙。重复或倒退的序号、相等或倒退的采集时刻均不适用于本 RN1 子集，整窗拒绝。

**Keep both digests / 保留两个摘要** · Changing 321 lx to 322 lx while keeping row IDs and times fixed leaves the reference archive and seal identical. The window digest changes. Retain the scoped window and its approved digest together with the local selection and seal digest. A local seal alone cannot identify the values. No archive repair, clock conversion, source authentication or independent verification of upstream completeness occurs here.<br>
将 321 lx 改为 322 lx 而保持序号和时间不变，引用档案与封存完全相同，窗口摘要不同。保留原窗口及核定摘要，同时保留本地选择与封存摘要。单凭本地封存无法判定原值。本入口不修复档案、不推算跨钟映射、不认证来源，也不能独立证明上游完整性。

## Reproduce the comparison / 复验对照

[Fixed checks / 判据](READER-WINDOW-PLAN.md) · [Ordinary caller / 普通调用方](../tests/reader_window_reference.py) · [C++ writer / C++ 写端](../tests/reader_window_native.cpp) · [Debian results / Debian 实证](../evidence/reader-window-debian.json)

```sh
python3 -I -B -S tests/reader_window.py
```

On native Debian 13 x86-64 with Python 3.12.16 and g++ 14.2.0, explicit checks on ordinary RN1 and the adapter agreed on the synthetic exercise. The C++17 writer produced the same reference frames. For the 808-byte example the CLI report was 1,226 bytes. The in-memory RN1 history used 143 bytes and its seal 89 bytes. The two 64-character digest strings are already in the CLI report. These are logical sizes, with no timing, RAM or network advantage implied.<br>
在上述原生 Debian 环境，普通 RN1 加显式检查与适配器对自建样例判定一致。C++17 写端生成的引用帧也一致。808 字节输入对应 1,226 字节命令行报告，内存中的 RN1 档为 143 字节，封存为 89 字节。报告已含两个 64 字符摘要。这些仅为逻辑大小，不推断耗时、内存或网络优势。

The public check uses only Rove source and synthetic examples. No external program, full exchange or private archive ships here. Windows, WSL, other clocks in live systems and ROS were not tested in this exercise. Ordinary subscriptions and SDKs are unchanged. Stop using the optional reader to return to the existing path. Prediction stays off.<br>
公开复验只使用 Rove 源码及自建合成样例，不附外部程序、完整交换资料或私有档案。本轮未验证 Windows、WSL、在线系统时钟或 ROS。原订阅及 SDK 保持不变，停用可选读端即可回到原路径。预测默认关闭。

### Upper-bound regression / 上界回归

[Fixed criteria / 固定判据](READER-CUT-PLAN.md) · [Before / 原误收](../evidence/reader-cut-before.json) · [After / 修正后](../evidence/reader-cut-debian.json) · [Local test / 本地测试](../tests/reader_cut.py)

The first command needs only the current sources, Python and an existing C++17 `g++`. For the second, replace `KIT_DIR` with the directory containing both unchanged Room SDK preview ZIPs from [the installation guide](START.md). The test checks [the two file digests](../tools/room_trial.py) and the internal manifests before importing the original Python readers in separate processes. Neither command downloads anything.<br>
第一条只需当前源码、Python 与已有的 C++17 编译器 `g++`。第二条把 `KIT_DIR` 换成[安装指南](START.zh-CN.md)中两代 Room SDK 预览版原 ZIP 所在目录。脚本先核对两份文件摘要与包内清单，再在独立进程导入各自的 Python 读端。两条命令均不下载文件。

```sh
python3 -I -B -S tests/reader_cut.py
python3 -I -B -S tests/reader_cut.py --kits KIT_DIR
```

To reproduce the original six wrong acceptances, put only the new `tests/reader_cut.py` and `docs/READER-CUT-PLAN.md` at the same paths in a separate clean [5aeea0e checkout](https://github.com/Zeruik/rove-runtime/tree/5aeea0ef4e097a3db0724ecd34b203e73c839729). Run `python3 -I -B -S tests/reader_cut.py --before` there. That option requires the two original reader hashes. The ordinary comparison now checks whether any whole millisecond could cover the cut using integer quotient and remainder. The adapter checks H directly.<br>
如需复现原来的六次误收，在单独的干净起点源码副本中仅按原路径加入上述两个新文件，然后在该副本根目录执行 `--before` 命令。该模式要求两种原读法的源码摘要均匹配。修正后的普通对照用整除和余数检查是否存在可覆盖该时刻的整毫秒，适配器直接检查 H。

On Debian 13 x86-64, the revised paths agreed on 25 public probes. Three returned history, two were valid empty windows, one lacked a selected cut and 19 were refused. For H the input was 1,019 bytes, the CLI report 1,437 bytes and the separate in-memory RN1 archive and seal 177 and 97 bytes. Both Room previews read the RN1 references. Neither kit implements this window decoder. Identical inner histories can refer to different clock epochs. Retain the external selection and local origin separately. No performance or ROS comparison was made.<br>
原生 Debian 13 x86-64 上，两条修正路径对 25 个公开用例判断一致。3 个返回历史，2 个合法空窗，1 个缺预期截止点，19 个拒绝。H 例的输入为 1,019 字节，命令行报告 1,437 字节，另有 177 字节内存档案和 97 字节封存。两代 Room 预览包均可回读 RN1 引用，均未包含这个窗口解码器。同样的内层档案可能对应不同时钟代际，需另存外部选择与本地身份。本次没有性能或 ROS 对比。
