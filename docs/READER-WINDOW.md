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
