# Room notifications / 室温通知实验

Rove Runtime 0.1.0-alpha.5 for Windows and Linux. [Wire contract](RFC-004.md) · [SDK](../include/rove/notice.hpp) · [Example](../examples/notify.cpp). No installation, network, ROS or hardware required. Uses C++17 and optionally Python 3.12 for tests. The frozen alpha.4 downloads do not contain this example.

## Packaged commands / 预编译版

For alpha.5 use bin/rove-notify from a fresh extracted package. Launch without arguments first. Add --velocity to allow hints in the synthetic display. Use --at 5 for loss, --at 8 for the unexpected step, --at 19 for cancellation and --at 20 for the final measurement. Selection affects only the text view. Saving always includes the complete 20-sample trace. Run in a separate empty writable directory for --save. A program started inside a managed version directory must save elsewhere to avoid changing the installed tree.

在解压目录运行以下命令。使用 --save 时先切换到可写的空目录，再用程序完整路径启动。不要把录制文件写进受管理的程序目录。默认关闭推测。--at 只筛选文字，不裁剪原始记录。

```powershell
.\bin\rove-notify.exe
.\bin\rove-notify.exe --velocity --at 5
.\bin\rove-notify.exe --velocity --at 8
.\bin\rove-notify.exe --velocity --at 19
.\bin\rove-notify.exe --velocity --at 20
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

Use an empty working directory for each save. The fixed filename room.rvr is created exclusively, never overwritten. An existing file or permission failure stops output. To replay with a separate runtime, use `rove-runtime replay --input room.rvr --json`. The binary --record and --events outputs are for byte-preserving consumers only. --inspect checks one finite trace through EOF offline. Its printed hints grant no permission to display or act.

保存时使用新的工作目录。已有 room.rvr 会拒绝覆盖。短写会继续写入，失败时请检查暂存文件与正式文件。--events 和 --record 输出二进制，请勿直接打印到终端。默认不允许预测，不会启动外部动作。

## Read the trace / 看懂追踪

|Source|What happened|显示含义|
|---|---|---|
|1–4|20.125, 20.250, 20.375, 20.500 °C. The first two settled velocity hints have zero error.|匀速变化时，保持法每步误差 0.125°C，恒速外推在差值不变时精确。|
|5|Observation retained. Optional display disconnected. Hint from 4 invalidated.|显示端未收到第 5 条，不能用归档真值假装确认。|
|6–7|Refresh then extrapolate 21°C for 8.|重连先取得新观测，再从相邻样本外推。|
|8|Actual 23°C, signed residual +2°C. Further hints disabled.|突变无法预知。预算足够校正，额外通知被抑制。|
|9–18|Flat 23°C. Hold is exact while unchanged.|读数稳定时保持即可。|
|19–20|Revocation then another recorded measurement.|撤销显示权限不影响归档。|

A constant next difference d gives absolute hold error |d|. If the previous difference is also d, velocity is exact. When the difference changes from a to b, velocity error is |b−a|. At sample 8 hold errs by 2.125°C and velocity by 2°C. Neither rule can see the surprise. These are limited arithmetic cases, not evidence of a general prediction benefit. [PPC-3](PPC3-RESULTS.md) and [PPC-4](PPC4-RESULTS.md) remain stopped. This new budget is an admission test for a different protocol and workload, not a rescore of those trials.

## SDK and costs / 接口与代价

Use display::Panel for trusted local grants and opaque tickets. Use rove::notice::v1::Stream for each logical byte stream. The constructor takes a local ceiling and an independent allow_hints boolean defaulting to false. encode only serializes. Validate with consume before sending and again on reception. Check room before offering optional notifications or hints. Each hint reserves settlement plus close. Treat a rejected frame as terminal. Require complete() and exact EOF. A receiver publishing before EOF would need its own rollback rules. The demonstration buffers at most 13 frames and 20 measurements and prints verified events only after completion. No sockets or remote subscriptions. RDN1 carries no measurements or bearer credentials. Source, units and local access policy must be bound out of band. A frame CRC cannot establish authorization.

|Run|RVR1 B|RDN1 B|Combined B|
|---|---:|---:|---:|
|Hold|976|432|1408|
|Velocity|976|936|1912|
|Either, cap 144 or 145|976|144|1120|

All control bytes count. Caps below 144 are rejected. The 936-byte trace uses one intent, three notices, four hints, three corrections, one invalidation and one close. The missing sample-8 notice is a real consequence of reserving the settlement and close. This channel adds traffic. The numbers exclude OS pipe overhead. No IPC latency assertion.

### Verification / 可复验记录

[Independent byte checks](../tests/notice.py) · [Results](../evidence/notice.json). Windows x64 and Ubuntu WSL x86-64 each ran six two-process pipe pairs, a closed reader, save protection, explicit lease expiry and 32 malformed streams. A Linux ASan/UBSan build produced matching results. Four initially accepted CRC-valid cases are now rejected. They contradicted a known capture timestamp, regressed a capture, or made freshness impossible at target with or without known source time. These checks cannot validate absent source data. A broken pipe after --save left all 976 bytes intact. The CLI is finite and synchronous, not a continuous recorder.

Cross-replay used existing local alpha.4 builds. Windows velocity recording read by Linux and Linux minimal-budget recording read by Windows each delivered 20, dropped 0, rejected 0. Both SHA-256 values were `abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21`. No legacy reader received RDN1.

### Ordinary in-process pub/sub / 原通道对照

Run `python3 -I -B tools/ordinary_check.py` from a checkout with af41bc0 available. The [Windows](../evidence/ordinary-win.json) and [WSL](../evidence/ordinary-wsl.json) comparisons use the same workload and compiler flags per system. The old and current runtime.hpp and benchmark binaries were byte-identical within each platform. Three alternating pairs each used 10,000 warmups then 200,000 measured publications to two depth-one readers with one sample in flight. Verified 4.8 million measured deliveries, no losses, sequence gaps or rejects. Median of three column values shown. Timed latency spans publish through second take. Throughput includes generation and validation.

|System|Header|p50 / p95 / p99 ns|Publishes/s|
|---|---|---|---:|
|Windows|af41bc0|200 / 200 / 200|2,296,064|
|Windows|current|200 / 300 / 300|2,014,042|
|WSL|af41bc0|56 / 82 / 95|9,026,780|
|WSL|current|56 / 81 / 87|9,629,003|

Windows showed slower point estimates even for identical executables. Timer granularity and scheduling limit interpretation. No universal non-regression claim. This evidence covers the ordinary path with the optional component absent. It does not measure concurrent display overhead, transport latency or native Linux hardware performance. No alpha.4 assets changed.
