# RNE1 · Read a batch after a clock restart / 换钟后回读批次

**Opt-in source example / 可选源码示例** · Two offline simulations emit the same four RN1 rows. Their numbers, times, values and file digests match. Which simulation did the reader select, and what could it see at 10 ms?<br>
两次离线仿真产生完全相同的四条 RN1 记录，序号、时间、值和文件摘要都一样。读端选的是哪一次仿真？当时走到 10 毫秒能看到什么？

## Try it / 动手试用

From a trusted source checkout on Linux, use an existing C++17 `g++` and Python 3.10+ with its standard library. Pick an unused positive source ID. These commands use `7`. The first compiles the [fixed producer](../examples/rn1_epoch.cpp), exchanges simulated times with the [reader](../examples/rn1_epoch.py) over private pipes and creates `build/rn1-epoch/7/`. The second runs a fresh, read-only Python process.<br>
在可信 Linux 源码根目录使用已有的 C++17 编译器 `g++` 和 Python 3.10 以上版本及其标准库。选一个未使用的正整数来源编号。下例用 `7`。第一条指令编译固定写端，通过本机私有管道与读端交换仿真时间，创建上述目录。第二条指令启动新的 Python 进程，只读查询。

```sh
python3 -I -B -S examples/rn1_epoch.py record 7
python3 -I -B -S examples/rn1_epoch.py read 7:12:2:39b28f61406990ed410920953e4aa0f2fb90e64b53d64e6ea55a6f409d53a67b 10
```

Keep each `sessions[].selector` from the successful recording separately. The example uses the second one. If `already_exists` appears, preserve that run and use a fresh ID for a separate exercise. Copy its own selector. Never reconstruct a missing selector from the files under review.<br>
录制成功后，另存每一代输出的 `sessions[].selector`。上例使用第二个。遇到 `already_exists` 请保留旧目录，另选新编号做独立练习，复制新输出中的选择串。不能从待审档案推造丢失的选择依据。

Change only the final argument in `read`. It is the time in milliseconds on the selected simulation clock. Each answer has `current=false`, `processing=unknown` and `retry=false`. A history lookup succeeds even if the value was already too old to use.<br>
只改 `read` 最后的数字即可切换查询时刻，单位是所选仿真时钟的毫秒。所有回读都不算当前值，处理回执未知，不自动重试。查到历史时，该值在当时也可能已过期。

| ms / 毫秒 | Result / 结果 | Why / 原因 |
|---|---|---|
| 8 | `41 · expired_then` | Batch 42 was captured at 2 but becomes visible at 10. / 批次 42 在 2 毫秒采集，到 10 毫秒才可见。 |
| 10 | `42 · expired_then` | Age equals the strict 8 ms limit. / 年龄恰好达到 8 毫秒上限，已不可用。 |
| 12 | `44 · eligible_then` | 43 and 44 tie. Keep the last visible row in file order. / 两条同时可见，按档案顺序取最后一条。 |
| 13 | `unknown · outside_recording` | The recording ended at 12. / 记录只到 12 毫秒。 |

Exit `0` means recorded or historical. Exit `2` means invalid input or a refusal. Exit `3` means unknown. A missing file is unknown. An empty, truncated, reordered or extended archive is rejected before any row is disclosed.<br>
退出码 `0` 表示录制完成或查到历史，`2` 表示输入无效或明确拒绝，`3` 表示未知。文件缺失为未知。空档、截断、乱序或额外尾部会在返回任何行前被拒绝。

## One reader, one selected clock / 一个读端，一次选定一个时钟

1. **Select / 选择** · Pass the same trusted `(source, clock, epoch)` to [C++ Source](../src/experimental/rove/rn1_epoch.hpp) and [Python Reader.open](../tools/rn1_epoch.py). Each ID is 1 through 2³¹−1. Declare 1–64 expected rows up front. The demo changes `(7,11,1)` to `(7,12,2)`. Use a new writer per epoch. After closure the same reader accepts only the same source and the next epoch. The simulation clock can restart at zero. No arithmetic spans clocks.<br>
   把可信的（来源、时钟、代号）交给两端。三项各取 1 至 2³¹−1，提前约定 1 至 64 条。每代新建写端。关闭后，同一个读端只允许原来源显式进入下一代。本例同时更换时钟，新钟可从零开始，不跨钟计算。
2. **Advance / 推进** · The local wrapper is `RNE1 S C G ` followed by one ordinary RN1 line. After the first row the reader advances to 9 ms and reports this floor to the matching writer. The 7 ms offer fails before it can use sequence 2. Batch 42 therefore keeps sequence 2. A writer cannot infer an unreported advance. A visibility regression reaching the reader closes that epoch.<br>
   本地外层按来源、时钟、代号加前缀，后接一行普通 RN1。首行后，读端把主动推进到的 9 毫秒反馈给对应写端。7 毫秒的输入在分配序号前被拒绝，批次 42 仍用序号 2。未反馈的进度无法推断。若同代可见时间倒退到达读端，则结束该代。
3. **Distinguish / 区分** · API times are simulation nanoseconds. `current(key, at)` needs the confirmed reader tick. `advance(key, None)` suspends admission and current lookup until explicit, nondecreasing progress is restored. Bare RN1 lacks origin here and stays unknown. Stale, foreign, duplicate and skipped rows are rejected. Well-ordered late rows stay in history.<br>
   接口时间均为仿真纳秒。查询当前值必须给出已确认的读端时刻。报告时间缺失后暂停接收和当前值查询，直到显式恢复不倒退的进度。裸 RN1 在此缺少来源证据，保留未知。过代、错源、重复、跳号均拒绝。顺序合法的迟到行仍保留。
4. **Close and review / 封存与回读** · `finish(key)` requires the exact count and a known clock to seal. An incomplete finish or `abandon(key)` ends the epoch without a seal. Keep the original `.rn1` file and a separate `.seal` line containing `RNE1 S C G H count end_ns sha256(archive)` with LF. The selector combines the key and the SHA-256 of that line including LF. `review` checks all rows, the footer and the bound evidence before selecting by visibility. Use the ordinary [history reader](../tools/observation_entry.py) for old unbound files. Roll back at a session boundary by returning to the [ordinary RN1 path](RN1-ORDER.md). Keep the side files for future scoped queries.<br>
   条数相符且时间明确才可封存。未收齐就结束或主动放弃，都会关闭该代且不给封存记录。保留原 RN1 档和单独的封存行，行内记录来源、时钟、代号、条数、结束时刻和全档摘要。选择串包含来源三元组和该行含换行符的摘要。先核对全档、尾部和关联证据，再按可见时间选行。没有代际证据的旧档仍用普通历史读端。回退时在会话边界切回原 RN1 路径，另存关联材料。

## Checks and limits / 复验与局限

[Fixed plan / 固定方案](RN1-EPOCH-PLAN.md) · [Before / 原问题](../evidence/rn1-epoch-before.json) · [Manual reference / 普通接口显式检查](../tests/rn1_epoch_plain.py) · [Results / 原始结果](../evidence/rn1-epoch-debian.json) · [Additional failures / 追加失败](../evidence/rn1-epoch-gaps.json)

```sh
python3 -I -B -S tests/rn1_epoch.py
```

- **Before / 原行为** · Without a scope, a fresh reader took the previous first row as a measurement and rejected the intended row as a duplicate. Without reader feedback, the old writer could emit the 7 ms row and close the reader. The original API promises content checks only.<br>
  缺少代际信息时，新读端接纳了旧首行，随后把真正的新首行判为重复。写端不知道读端进度时，可发出 7 毫秒的行并使读端关闭。原接口只承诺核对内容。
- **Equal inputs / 同信息对照** · On native Debian 13 x86-64, g++ 14.2.0 and Python 3.12.16, the [test](../tests/rn1_epoch.py) matched ordinary RN1 with explicit caller checks and the [independent expectations](../tests/rn1_epoch_cases.py) on all 14 receive decisions and 32 history queries. The eight retained rows include two late rows. The four rows of the retained 180-byte old recording still read as history. Its digest stayed unchanged. The portable test reconstructs that fixture from the previous evidence. No rerun of the two released kits or the 96-row test.<br>
  在上述原生 Linux 环境，普通 RN1 加调用方显式检查、可选实现与独立预期在 14 次接收判定和 32 次历史查询中完全一致。保留的八行中两行迟到。留存的 180 字节旧档四行仍能读，摘要未变。可复验脚本从上轮证据重建该夹具。本轮未重跑两代发行包或 96 条测试。
- **Cost / 成本** · Per four-row epoch with source 7, 123 bytes of raw lines became 171 framed bytes, plus 15 feedback bytes. The RN1 archive stayed at 204 bytes. A 90-byte seal and a 71-byte selector bring retained content to 365 bytes. Across both epochs the source ID and diagnostics added 2 and 56 bytes. Logical counts exclude JSON rendering, rereads, temporary builds, filesystem and transport overhead.<br>
  来源 7 每代四行正文 123 字节，加前缀后 171 字节，另有 15 字节反馈。RN1 档仍为 204 字节，加封存 90 字节和另存选择串 71 字节，共保留 365 字节。两代合计另有 2 字节来源编号输入和 56 字节诊断。只计逻辑字节，未计 JSON 展示、重复读取、临时编译、文件系统和传输开销。
- **Limits / 局限** · The initial candidate exposed a cached current value after time became unknown and called an absent archive invalid. Both are now unknown. Identical copies remain indistinguishable. Supplying A's identical bytes with B's valid selector and seal still yields B's history. This relies on a trusted selection and a private, stable directory. No authentication, proof of physical provenance, detection of joint rollback, concurrent file replacement guarantee or global protection against ID reuse.<br>
  初版在时间未知后仍把缓存值标为当前，还把缺失的归档判为损坏，两处已改为未知。完全相同的副本仍无法区分。用 A 的相同字节配 B 的有效选择串及封存行，仍会得到 B 的历史。这里依赖可信选择及稳定私有目录，无法认证来源、证明文件物理出处、检测共同回退、保证并发换档安全或全局防止编号复用。

No new Windows, WSL, ROS, hosted CI, timing or device validation. The default subscriber, released SDKs and prediction settings are unchanged. Prediction stays off.<br>
本轮未新测 Windows、WSL、ROS、托管 CI、性能或设备。默认订阅路径、发行包和预测设置均未改动，预测默认关闭。
