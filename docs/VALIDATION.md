# Validation ledger · 测试与缺陷记录

Scope 0.1.0-alpha.1 · software-only tests, 2026-12-27. Test counts are supporting details. The main evidence is the behavior at public entry points. No test contacts a device.

|Exercise|Observed result / 结果|
|---|---|
|Independent SDK consumer|Four writes with depth two retained sequence 3 at 750 ms and sequence 4 at 1 s. Two drops on both builds|
|Public CLI|demo, graph, replay, help, version, about, benchmark and worker run in real processes. Depth two and slow consumption reproduce deterministic losses and rejections|
|Independent reader|[Black-box oracle](../tests/conformance.py) uses Python struct and zlib with no production codec imports. Both systems passed 214 checks across 102 normal harness launches plus a split-write worker|
|Native suite|[601 checks](../tests/runtime.cpp) include queue fan-out, state transitions, simulated time, invalid names, all 384 one-bit corruptions, all shortened prefixes of a two-frame recording and lexical reserved paths|
|Recording compatibility|Actual Windows → Linux and Linux → Windows replay. A six-frame file has SHA-256 d16a0fdda8a396a48eb2ae9e552be216035cd78f19037dfd234112c03780c314. The exact 100,000-frame limit succeeds and one trailing byte is rejected. No data is emitted from an invalid recording|
|IPC|[Adapter and process checks](../tests/adapters.py) include lost ACK, restart, wrong ACK, exhausted retry budget, cancellation and an actual worker health response. Offline ROS fields only. Both systems passed 132 checks|
|Faults|[Process tests](../tests/faults.py) close stdout mid-run and observe exit 2 without recording on both systems. Idle workers remain usable. Linux additionally handled SIGINT with exit 130 and a stalled dedicated child with the watchdog|
|Offline viewer|Edge 158 headless, GPU disabled, real local files. 19 checks each at 320, 390, 768 and 1440 CSS px, including viewport assertions, seek, pause, select, speed, English/Chinese, invalid file, recovery, single sample and no external fetch. [Narrow capture](images/replay-narrow.png)|
|Performance|See [40-trial report](RESULTS.md). Synthetic values and private processes only|

## Reproduce / 复现

Run the [build helper](INSTALL.md) with --test, then use the native binary path below. The browser test requires a locally installed, trusted Edge or Chromium executable, uses a temporary profile and makes no changes to the user's existing profile.

```powershell
py -3 -I -B tools/sample.py --exe build/windows/rove-runtime.exe
py -3 -I -B tests/viewer.py --browser "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
py -3 -I -B tools/report.py
```

```sh
python3 -I -B tools/sample.py --exe build/linux-native/rove-runtime
python3 -I -B tools/report.py
```

## Failures kept for regression / 已修复问题与证据

- MinGW already supplied NOMINMAX. Strict compilation rejected the duplicate. Guarded the definition and retained warnings-as-errors.
- The Windows CRT returned EINVAL after the test reader exited. Treat that result as broken pipe only if the dedicated worker has actually exited. Both platforms resumed after sample 11 and confirmed all 32 despite an injected lost ACK at 5.
- Independent review found that negative retry budgets could spin, incomplete checkpoints could regress time and special Windows paths could select devices. Validate arguments before execution, require sequence plus time and reject explicit network or device names lexically. Tests never open such endpoints.
- A first attempt to catch failed output with exceptions caused abnormal termination on Linux and a timeout on Windows. Untie error reporting, check flush results and verify no new file on broken output.
- The initial watchdog could expire between requests. It now runs against active I/O only. A real idle gap beyond its timeout and subsequent health request pass.
- Linux process peak accounting inherited a launcher's earlier peak. Read the current program's VmHWM instead. The benchmark table exporter failed on a legacy Windows console with a micro symbol. Restrict console output to ASCII and preserve UTF-8 documents.
- An initial narrow screenshot used a requested window size without verifying inner width. The browser imposed a larger layout width. Fixed-size frame tests now assert the actual width and check for overflow.
- The existing WSL distribution reports a configuration warning at startup. No host settings were changed. Tests ran successfully in the specified Linux project directory.

测试局限包括共享主机、虚拟化、未完整模拟断电和实际签名环境。既有 Windows 与 WSL 的外部配置均保持原样。

## Clean export and installation / 干净导出与安装

Both native builds from a fresh Git index export matched the binaries from the original tree byte for byte. This verifies repeatability for the two tested toolchains on this machine, not reproducibility on arbitrary hosts.

|Artifact|SHA-256|
|---|---|
|Windows x86_64 executable|f11e821b75d40511178d24671b096839f60185c39c71c9ca3fa3ee3f1c2a4076|
|Linux x86_64 executable|236c02d4d0208b026be46ad1f284e06aae8a9ce66e0365c27baf5c7e97cfbde4|

- Windows ran without elevation. WSL 2 ran the archive acceptance under a separate network namespace, UID/GID 65534, no supplementary groups and no-new-privileges. Both used temporary project folders containing Chinese characters and spaces. Two parallel extractions of the same version launched independently. Altering a packaged guide made verification fail. Reopening both applications read the 180-sample recording. Removing only the extracted files preserved the separate recording and a user-owned marker.
- A first non-root WSL 2 attempt could not chmod a file on the shared mount. The test now checks the tar executable bit and sets local permission only where needed. No mount settings were modified. See [portable checks](../tests/portable.py).
- A clean alternate Linux CMake build passed all three CTest entries. Installation to a private, versioned prefix launched successfully and a freshly compiled consumer used the installed headers. GCC AddressSanitizer and UndefinedBehaviorSanitizer passed the 601-check native suite.
- The published measurement set preceded the final broken-output error handling fix. The hot publish, codec, queue and ACK paths were unchanged. No later rerun was substituted into those measurements.

未验证旧版到新版的实际迁移、机器重启、系统级安装、自启、关联注册或签名。当前测试覆盖同版双目录、程序重启和保留用户数据的便携卸载。

## Post-release checks / 发布后复验

The [cross-platform workflow](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156) passed on independent GitHub-hosted Windows Server 2025 x64 and Ubuntu 24.04 x86_64. The [isolated ROS 2 result](ROS2.md) covers the exact client, distribution, service subset and negative channel listed there. The original tag remains unchanged.

## Second alpha · Candidate history

The [first hosted MSVC build](https://github.com/Zeruik/rove-runtime/actions/runs/52194873027/job/161402879665) exposed a Windows SDK macro collision with a font identifier and a missing explicit tolerance capture in a covariance validator. Both compiled with MinGW. Rename the identifier and specify the lambda capture. Keep the failed build for comparison. The native IMU tests are local simulations only. No live IMU bridge is claimed.

The initial MinGW candidate passed a production setup launch in an isolated desktop, redirected UI interaction including version rollback, and native archive lifecycle checks against the actual published alpha.1 ZIP. Its manager verified retained user edits and resumed interrupted upgrade and uninstall. No global shell defaults were changed. Repeat acceptance for a changed archive.

The [corrected run](https://github.com/Zeruik/rove-runtime/actions/runs/52195279192) passed on Windows Server 2025 and Ubuntu 24.04. The pinned Jazzy peer delivered 1,000 temperatures in each direction, 100 health queries and a negative QoS event with zero unexpected deliveries. See [longer trials](PAIRED.md). Ordinary subscriber tests check identical observations across the synthetic display modes. This is no guarantee of zero CPU cost when an extra display is active.

The local Windows GUI smoke test ran on a private desktop with the production executable. The installation field was cleared before capture. The separate redirected build tested user choices, cancellation, damaged input, preservation, upgrade, rollback and removal with disposable shell folders. The initial desktop viewer pass returned 19 checks for 1440, 768 and 390 CSS pixels but the 320 frame did not report completion under load. A single-frame 320-pixel run with a longer virtual interval returned all 19. These are browser viewport tests. No real mobile device, user login, startup registration or system reboot was exercised.

## Post-release interruption probe · 发布后中断复测

An additional WSL DrvFS run raised FileNotFoundError while polling the uninstall journal. The original isolated retry passed 64 checks. The root cause remains unresolved. A missing lookup no longer triggers interruption or aborts the probe. Linux now requires the matching version pair, empty pending field, removing marker and valid journal checksum. Windows keeps the size trigger to avoid contending with replacement. Both require the interrupted journal afterwards and fail if the window was missed.

With the revised probe the isolated DrvFS case passed 64 checks, the unprivileged network-isolated Linux tmpfs run passed 621 with both real archives and runtime relaunch, and Windows passed 617 with fixtures only. These results do not establish shared-drive atomicity. Next inject failures immediately before and after journal replacement. Production binaries and the alpha.2 tag are unchanged.

共享盘首次轮询失败原因仍待定位。新版探针不会将文件暂时缺失视为中断成功。共享盘专项、Linux 真实包和 Windows 测试包分别通过 64、621 和 617 项检查。后续在日志替换前后注入故障，验证恢复结果。

## Reproduce the post-release journal probes / 复测日志边界

Use a private build directory in a disposable project checkout. The test-only executable reads a barrier from stdin. Never package it. The Python harness creates synthetic installations below build and signals only its own child. Run without elevated privileges. Windows uses the CMake targets from the Windows CI job, with BUILD_TESTING and ROVE_BUILD_SETUP enabled.

```powershell
python -I -B tests/journal.py build/ci/Release/rove-manage.exe build/ci/Release/journal-test.exe
```

On Linux after the setup-enabled native build, run the following on each test filesystem. The observer runs separately so timing anomalies remain visible. A clean run does not prove atomicity. Retain stdout and failures alongside mount type and OS version.

```sh
g++ -std=c++17 -O1 -DROVE_WRAP_STAT -Wl,--wrap=fstatat,--wrap=read tests/journal.cpp -l:libcrypto.so.3 -o build/journal
python3 -I -B tests/journal.py build/linux-native/rove-manage build/journal
python3 -I -B tests/observe.py build/linux-native/rove-manage build/journal
```

The missing-stage case removes a disposable staged file before the move guard. It tests a real absent path, without emulating disk exhaustion or a failed flush. The observer inspects a path while the owner lock is held. Regular clients should use status and retry a busy result after the writer finishes.

### Alpha.3 reporting regression

[Initial run 52203734341](https://github.com/Zeruik/rove-runtime/actions/runs/52203734341) rejected the unchanged alpha.2 trial archive because the validator assumed that every historical measurement matched the current executable. Validate each row against a single supported archive version and keep new imports pinned to the current release. The site labels its historical table. No trial values were replaced. 首轮报告校验失败已保留，旧数据仍归属 alpha.2。

## SDK lesson · JSON to Jazzy

[First attempt](https://github.com/Zeruik/rove-runtime/actions/runs/52206846845) passed Windows and the native Linux lesson, then aborted in the Jazzy Temperature conversion with PyFloat_Check. The CLI emits whole-valued JSON numbers such as zero variance without a decimal point. Python decoded those as integers. Convert both temperature and variance to float at the ROS boundary after the fixture hash and field checks. Preserve the original RVR1 bytes. The separate local safety probe refused FIFO, symbolic link and hard link targets without changing the original fixture.

首次 ROS 序列化因零方差被 JSON 解码为整数而失败。仅在 ROS 消息赋值时转换为浮点，固定夹具和原始记录保持不变。
