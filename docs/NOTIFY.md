# Room notifications / 室温通知实验

Rove Runtime · Windows and Linux · Display-copy source profile. [Wire contract](RFC-004.md) · [SDK](../include/rove/notice.hpp) · [Example](../examples/notify.cpp). No installation, network, ROS or hardware required. Uses C++17 and optionally Python 3.12 for tests. The frozen alpha.4 downloads do not contain this example.

**Check the executable first.** The [4969d6d baseline](https://github.com/Zeruik/rove-runtime/tree/4969d6d) lacks `--display` and `--fallback`. Check `rove-notify --help` for both options. If absent, build from the updated source below. Comparing version labels alone cannot identify this change.

**先检查命令行。** 旧提交 4969d6d 不含独立显示副本和显式回退。运行 `rove-notify --help`，缺少 `--display` 或 `--fallback` 时请按下文从新源码构建。以下显示策略只适用于更新后的程序。

## Commands / 启动

For a matching portable build, use bin/rove-notify from a fresh extracted package. Launch without arguments first. Add --velocity to allow hints in the synthetic display. Use --at 5 for loss, --at 8 for the unexpected step, --at 19 for cancellation and --at 20 for the final measurement. Selection affects only the text view. Saving always includes the complete 20-sample trace. Run in a separate empty writable directory for --save. A program started inside a managed version directory must save elsewhere to avoid changing the installed tree.

在解压目录运行以下命令。使用 --save 时先切换到可写的空目录，再用程序完整路径启动。不要把录制文件写进受管理的程序目录。默认关闭推测。--at 只筛选文字，不裁剪原始记录。

```powershell
.\bin\rove-notify.exe
.\bin\rove-notify.exe --velocity --at 5
.\bin\rove-notify.exe --velocity --at 8
.\bin\rove-notify.exe --velocity --at 19
.\bin\rove-notify.exe --velocity --at 20
.\bin\rove-notify.exe --budget 144 --at 1
.\bin\rove-notify.exe --budget 144 --fallback --at 1
```

```sh
./bin/rove-notify
./bin/rove-notify --velocity --at 8
./bin/rove-notify --velocity --events | ./bin/rove-notify --inspect
```

## Recovery / 写入失败后的恢复

--save creates an exclusive sibling staging file, loops on short writes, syncs and closes before publishing room.rvr without replacement. Windows uses MoveFileEx with write-through. Linux requires same-directory hard links. Unsupported filesystems fail closed. If interrupted before publication, retry in the same trusted folder. If the final name exists, verify it with replay before deciding what to retain. An abrupt exit may leave a room.rvr.*.part file. Never edit it in place, as it may reference the completed file. No automatic promotion, deletion of unrelated leftovers, resumption of partial observations, or guarantee against power loss. This recovery path regenerates only the fixed synthetic example.

失败后检查 room.rvr。若不存在，可以重跑同一合成示例。若已存在，先回放核对，程序不会覆盖。意外中止可能保留 .part 文件，切勿原地编辑，它可能与正式记录共享内容。不保证断电恢复。此设计只覆盖 rove-notify 的固定合成演示，不能推定到所有录制器。

[Fault evidence](../evidence/notify-storage.json). A real 128-byte Linux process file limit left a 128-byte final file with the earlier direct writer. Retrying failed. The candidate left no final file and a fresh invocation wrote 976 bytes after removing that child-only limit. The initial no-replace rename failed with EINVAL on the WSL shared drive. A same-directory hard link succeeded. This does not explain the unrelated historical uninstall anomaly. Separate test-only builds injected 61-byte writes, simulated interruption of writes, sync and close failures, and real process exits at three boundaries. Both platforms also checked two competing publishers. The simulation cannot certify physical disk fault behavior.

To reproduce with GCC from source, build examples/notify.cpp with -std=c++17 -O2 -Iinclude -DROVE_SAVE_TEST=1, then run python3 -I -B tests/save_fault.py with the test binary path. Never distribute the test executable. Release binaries contain no injection switch.

## Build from source / 从源码启动

From the source root, Windows PowerShell with MinGW GCC. 从源码根目录启动。第一条运行命令只显示观测与通知，第二条显式开启恒速提示并保存完整记录。

```powershell
g++ -std=c++17 -O2 -static -Iinclude examples/notify.cpp -o rove-notify.exe
.\rove-notify.exe
.\rove-notify.exe --velocity --save
.\rove-notify.exe --velocity --budget 144
py -3 -I -B tests/notice.py .\rove-notify.exe
```

Linux with GCC. The third invocation connects two processes through a binary anonymous pipe. Windows users can run the Python test for the same pipe without PowerShell text conversion.

```sh
g++ -std=c++17 -O2 -Iinclude examples/notify.cpp -o rove-notify
./rove-notify
./rove-notify --velocity --save
./rove-notify --velocity --events | ./rove-notify --inspect
python3 -I -B tests/notice.py ./rove-notify
```

Use an empty working directory for each save. The fixed filename room.rvr is created exclusively, never overwritten. An existing file or permission failure stops output. To replay with a separate runtime, use `rove-runtime replay --input room.rvr --json`. The binary --record, --display and --events outputs are for byte-preserving consumers only. --inspect checks one finite trace through EOF offline. Its printed hints grant no permission to display or act.

保存时使用新的工作目录。已有 room.rvr 会拒绝覆盖。短写会继续写入，失败时请检查暂存文件与正式文件。--events、--display 和 --record 输出二进制，请勿直接打印到终端。默认不允许预测，不会启动外部动作。

## Read the display / 区分观测与显示

The recorder gets every sample. The optional display receives only the original RVF1 frames selected for it. The local model can see a newer sample than the display. A reference to that source in a hint never delivers the source reading. Display age is counted from the capture of its last delivered measurement. All times below refer to the simulated room.

记录器始终获得 20 条观测。模型可使用显示端尚未收到的可见输入。提示中的来源序号不等于交付测量。显示值的年龄从上一次交付的测量采集时间算起。以下是默认通知预算 936 字节的预期行为。

|Sample|Expected behavior|显示含义|
|---|---|---|
|1–4|Deliver 1 and 3. With velocity enabled, source 2 predicts 20.375°C for 3 and the residual is zero.|第 2 条只给模型提供可见输入。预测不是第 3 条实测。|
|5|The archive has 20.625°C. At 508 ms, sample 3 is 208 ms old. Keep its 20.375°C. No pending hint needs invalidation in this profile.|显示失联，仍显示第 3 条新鲜观测，不得用档案中的第 5 条补齐。|
|6–7|Refresh at 6 with 20.75°C. An optional hint uses the next visible sample 7 to estimate 21°C for 8.|第 6 条重连刷新。第 7 条是模型来源，未单独推给显示端。|
|8|Actual 23°C. Settle any hint with +2°C residual, stop hints and deliver the jump measurement.|校正保留误差。第 8 条跳变观测通过独立测量通道送达。|
|9–18|Temperature stays at 23°C. Refresh at 12 and 16 when age exceeds 350 ms.|数值未变仍须刷新。第 12 和第 16 条各距上次采集 408 ms 才可见。|
|19–20|Close after 19. The archive still records 20. No display copy of 20.|授权撤销后仍保留最后一条原始观测。|

A constant next difference d gives one-step hold error |d|, provided the reader has the immediate predecessor. If the previous difference is also d, velocity is exact. At the jump, holding the **source** at 7 would err by 2.125°C. Holding the last **display copy** at 6 would err by 2.25°C before the refresh. The velocity hint misses by 2°C. No rule can know the step in advance. [PPC-3](PPC3-RESULTS.md) and [PPC-4](PPC4-RESULTS.md) remain stopped. These arithmetic cases do not supersede their evidence.

## Separate outputs / 三种独立输出

Choose one binary output per run. The deterministic example lets a test compare all three by repeating the invocation with the same options. Do not pipe binary data through a text decoder. Use the default text view with `--at` to inspect a sample.

|Option|Format|Scope / 范围|
|---|---|---|
|`--record`|RVR1|16-byte header and all 20 original 48-byte RVF1 frames. 完整回放档案。|
|`--events`|RDN1 v1.0|72-byte control frames. Only this format goes to `--inspect`. 不含测量帧。|
|`--display`|RVF1|Selected original 48-byte measurement frames with original sequence and timestamp, no recording header. 仅显示副本，不改序号，不可作为 RVR1 文件打开。|

The following Linux example counts bytes on the separate display output. Expected counts are 288, 0 and 864. These finite outputs do not establish continuous transport or IPC throughput.

```sh
./bin/rove-notify --display | wc -c
./bin/rove-notify --budget 144 --display | wc -c
./bin/rove-notify --budget 144 --fallback --display | wc -c
```

`--display`、`--events` 和 `--record` 互斥。使用相同策略参数分别运行可复现固定样例。默认预算应送达第 1、3、6、8、12、16 条原始观测。144 字节只够发送意图和关闭帧。第 1 条需要通知时即关闭，不向显示端送值。显式加 `--fallback` 才转为普通观测，独立传送第 1 至 19 条中的 18 条，第 5 条仍然失联。关闭的 RDN1 流不会重开，模型不补缺。

## Admission and byte accounting / 准入与字节核算

The [synthetic room session](../include/rove/room.hpp) keeps a separate state per display reader. Only `Decision::send` authorizes a new display copy. `Decision::shown` can carry a still-fresh older reading or be empty. Use `display::Panel` for trusted local grants and opaque tickets and `rove::notice::v1::Stream` per control pipe. The local ceiling and hint consent are independent. Hints default off. Validate with `consume` before sending and again on receipt. A rejected frame is terminal. Require `complete()` and exact EOF. CRC cannot establish authorization or truth. See the [wire contract and sender policy](RFC-004.md).

The sender refreshes on first contact, reconnect, a deviation of at least 0.25°C from the displayed reading, a jump of at least 1°C between consecutive visible inputs, or a displayed reading older than 350 ms. A hint needs room for its settlement, at least one required refresh and close. Permit at most one pair per connected segment and at most floor(budget / 432) pairs in total. If a required update cannot fit, close the control stream before clearing the display. Ordinary measurements can resume only with explicit `--fallback`. This uses the separate RVF1 path and still respects loss and revocation.

首次、重连、相对显示值的偏差达到 0.25°C、相邻可见输入跳变达到 1°C，或显示值超过 350 ms 时都要刷新。每个连接段至多一对提示和结算，整次最多 floor(预算 / 432) 对，发出提示前须留足结算、至少一次强制刷新和关闭帧的空间。

以下为固定样例的**计划字节数**。默认保持模式与普通订阅总量相等，恒速提示增加 288 字节。最低预算拒绝显示时缺少服务，不能把少发的数据计为同等功能下的节省。

|Profile|Archive B|Display RVF1 B|RDN1 B|Total B|
|---|---:|---:|---:|---:|
|Ordinary reference, 18 deliveries|976|864|0|1840|
|Hold, cap 936|976|288|576|1840|
|Velocity, cap 936|976|288|864|2128|
|Cap 144, display declined|976|0|144|1120|
|Cap 144, explicit ordinary fallback|976|864|144|1984|

These totals count the three logical payloads once each, excluding text, OS pipe overhead and repeated invocations. The 936-byte cap applies to RDN1 alone. Hold matches the ordinary total, velocity adds 288 bytes and fallback adds 144 bytes. Declining the display removes service. **No net saving at equivalent service.** Check the [display acceptance record](DISPLAY-ACCEPTANCE.md) for the evidence and its scope.

## Historical baseline / 原始结果保留

At [4969d6d](https://github.com/Zeruik/rove-runtime/tree/4969d6d), the earlier exercise charged only archive and control bytes. It recorded 976 + 432 = 1408 bytes for hold, 976 + 936 = 1912 for velocity, and 976 + 144 = 1120 at the minimum. The velocity trace invalidated the hint from 4 on the display gap at 5, then reported a 2°C residual and **suppressed the jump notice at 8**. That missing notification and omitted display-byte accounting remain historical limitations. The new sender schedule keeps the protocol version and changes the event sequence. Do not compare the two totals as if both counted the same work.

The [supplemental comparison](../evidence/display-first.txt) reconstructed 4969d6d with 48 bytes per display copy. On [Windows](../evidence/display-first-win.jsonl) and [WSL](../evidence/display-first-wsl.jsonl), ordinary delivery met 19/19 decisions at 1,840 bytes. Hold met 11/19 at 1,600 bytes. Velocity met 7/19 at 2,056 bytes and missed the required jump. The floor met 0/19 at 1,120 bytes. These failures explain the refresh and refusal rules.

旧版未计独立显示副本，且提示挤占预算，导致第 8 条突变通知缺失。补计显示副本后，旧版保持与恒速模式分别只有 11/19 和 7/19 个决策点符合要求，最低预算为 0/19。保留[原始说明](https://github.com/Zeruik/rove-runtime/blob/4969d6d/docs/NOTIFY.md)及失败记录。新策略在第 5 条仅持有仍新鲜的观测，不能沿用旧版提示失效的解释。

### Verification / 可复验记录

[Baseline byte checks](https://github.com/Zeruik/rove-runtime/blob/4969d6d/tests/notice.py) · [Baseline results](https://github.com/Zeruik/rove-runtime/blob/4969d6d/evidence/notice.json). Windows x64 and Ubuntu WSL x86-64 each ran six two-process pipe pairs, a closed reader, save protection, explicit lease expiry and 32 malformed streams. A Linux ASan/UBSan build produced matching results. Four initially accepted CRC-valid cases are now rejected. They contradicted a known capture timestamp, regressed a capture, or made freshness impossible at target with or without known source time. These checks cannot validate absent source data. A broken pipe after --save left all 976 bytes intact. The CLI is finite and synchronous, not a continuous recorder.

Cross-replay used existing local alpha.4 builds. Windows velocity recording read by Linux and Linux minimal-budget recording read by Windows each delivered 20, dropped 0, rejected 0. Both SHA-256 values were `abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21`. No legacy reader received RDN1.

### Ordinary in-process pub/sub / 原通道对照

Run `python3 -I -B tools/ordinary_check.py` from a checkout with af41bc0 available. The [Windows](../evidence/ordinary-win.json) and [WSL](../evidence/ordinary-wsl.json) comparisons use the same workload and compiler flags per system. The two runtime.hpp files and benchmark binaries compared in that earlier test were byte-identical within each platform. Three alternating pairs each used 10,000 warmups then 200,000 measured publications to two depth-one readers with one sample in flight. Verified 4.8 million measured deliveries, no losses, sequence gaps or rejects. Median of three column values shown. Timed latency spans publish through second take. Throughput includes generation and validation.

|System|Header|p50 / p95 / p99 ns|Publishes/s|
|---|---|---|---:|
|Windows|af41bc0|200 / 200 / 200|2,296,064|
|Windows|Original trial|200 / 300 / 300|2,014,042|
|WSL|af41bc0|56 / 82 / 95|9,026,780|
|WSL|Original trial|56 / 81 / 87|9,629,003|

Windows showed slower point estimates even for identical executables. Timer granularity and scheduling limit interpretation. No universal non-regression claim. This evidence covers the ordinary path with the optional component absent. It does not measure concurrent display overhead, transport latency or native Linux hardware performance. No alpha.4 assets changed.
