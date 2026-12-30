<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

# Robotics middleware for local simulation<br>面向本地仿真的机器人中间件

Publish synthetic room data in C++ and read it in Python. No ROS installation or hardware required.<br>
用 C++ 发布合成温湿度，用 Python 订阅。无需安装 ROS 或连接硬件。

**[Start here](docs/START.md)** · [Windows](docs/START.md#windows) · [Linux](docs/START.md#linux)<br>
**[从零开始](docs/START.zh-CN.md)** · [Windows](docs/START.zh-CN.md#windows) · [Linux](docs/START.zh-CN.md#linux)

[Download / 下载 Room SDK Preview 2](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2) · [SHA256](docs/START.md#sha256)

## Key features / 核心特性

- **Subscribe / 订阅** · Six pairs of temperature and humidity readings. 六轮温湿度，共 12 条记录。
- **Inspect / 查档** · Read saved data without starting a new session. 只读旧档，不启动新会话。
- **Roll back / 回退** · Keep both kits and original files separate. 两版独立安装，保留原档。

The Room SDK is a separate source kit. Prediction and experimental features are off by default. Only selected ROS interfaces have been tested.<br>
Room SDK 是独立源码包。预测和实验功能默认关闭，仅验证了部分 ROS 接口。

[Versions and tests / 版本与实测](docs/ROOM-TRIAL-MATRIX.md) · [ROS compatibility / 兼容范围](docs/COMPATIBILITY.md)

[Runtime alpha.5 / 运行时预览](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.5) · alpha.6 on hold / 暂缓发布<br>
[English guide](docs/START.md) · [完整中文版](README.zh-CN.md)

<details>
<summary>More SDKs and research / 其他 SDK 与研究记录</summary>

[Room SDK 1.0.0-preview.2](docs/ROOM-KIT-2.md) · Standalone local source kit, two synthetic rooms, read-only statistics, cancellable jobs and CSV preview.

[Local temperature and humidity SDK / CLI](docs/ROOM-CLI.md) · Source candidate with optional history and explicit restart.

[Recorder interruption lab](docs/ROOM-CUTS.md) · Verify prior history and distinguish recording gaps from callback loss.

[Subscriber interruption and rejoin](docs/ROOM-RESUME.md) · Fixed local C++ and Python example with a surviving recorder.

[Restart and inspect history](docs/ROOM-RESTART.md) · Read-only pages and optional closed-session receipts.

[Ordinary subscription lifecycle](docs/ROOM-LIFECYCLE.md) · C++17 and Python source overlay for Preview 2.

[Read-only hint audit](docs/ROOM-HINT.md) · Source lab only. Ordinary observations stay selected.

[Observation SDK v1 Preview 2](docs/ROOM-SDK.md) · [Package checks](docs/ROOM-SDK-ACCEPTANCE.md) · C++17 publisher, Python subscriber and optional read-only Node MCP client. Ordinary subscriptions write no receipts.

[Observation SDK v1 source preview](docs/OBSERVATION-SDK.md) · [Package verification](docs/OBSERVATION-ACCEPTANCE.md) · Ordinary local subscriptions by default. History is separate from live delivery.

[Delivery v1 SDK and CLI](docs/DELIVERY.md) · [Threaded slow reader](docs/WORKER.md) · [Batch wakeups](docs/WAKE.md) · [Independent visibility study · source only](docs/VISIBILITY-GUARD.md) · [Supervisor failure and recovery · source only](docs/SUPERVISOR.md) · [Python archive and notification reader](docs/HANDOFF.md) · [C++ to Python local pull](docs/RFC-006.md) · [Persistent receipts](docs/RFC-007.md) · [H4](docs/LOCAL-SDK.md) · [H5 local SDK preview](docs/LOCAL-CANDIDATE.md) · [Full scan and limits](docs/HISTORY-SCAN.md)

[简体中文](README.zh-CN.md) · [SDK](docs/SDK.md) · [Hands-on SDK lesson](docs/LESSON.md) · [Compatibility](docs/COMPATIBILITY.md) · [Measured results](docs/RESULTS.md) · [Releases](https://github.com/Zeruik/rove-runtime/releases)

</details>

## Runtime alpha.5

**[H4 Preview 1 local recording SDK](docs/LOCAL-SDK.md)** · Independent, unsigned C++17 and Python sources. Use the dedicated `rove-local-sdk-h4-preview.1.zip` attachment. GitHub's automatic source archives contain the full development repository.

Runtime **0.1.0-alpha.6** remains held. The [D6 display study](docs/SUPERVISOR.md) failed strict expiry. H4 excludes that supervisor and its display retirement path. The published runtime remains alpha.5.

Watch what happens when a simulated room warms up and a display misses a reading. The recorder keeps all 20 measurements. The display loses sample 5, reconnects at 6 and gives up its subscription at 19. Everything runs locally without a device, ROS installation, network listener or background service.

**New in alpha.5** · [Run the room trace](docs/NOTIFY.md) with `bin/rove-notify`. [RDN1](docs/RFC-004.md) carries subscription intent, notifications and optional hints on a separate, bounded pipe. The [C++17 display SDK](include/rove/display.hpp) checks field grants, cancellation and expiry. Keep archives and unacknowledged observations on ordinary subscriptions. [Slow display recovery](docs/RESUME.md) remains opt-in.

**Prediction stays off.** The explicit `--velocity` demonstration predicts 21°C just before a jump to 23°C. It reports the 2°C residual and stops issuing hints. [Earlier velocity tests](docs/PPC-RESULTS.md) worsened 24 of 54 comparisons. No [PPC-3](docs/PPC3-RESULTS.md) alternative met every gate. [PPC-4](docs/PPC4-RESULTS.md) exceeded the local byte budget in 12 of 36 cases per platform. No prediction enters the measurement archive, ROS topics or external actions.

**Storage and recovery** · The notification demo stages a new recording, syncs its contents and refuses to replace an existing room.rvr. An established installation with a missing journal stops. Check storage access, then run status and verify. If the problem persists, preserve the folder and install elsewhere. [Recovery guide](setup/MANAGER.md).

The viewer and installer screenshots below were captured on alpha.2. Performance tables retain their original measurement versions. Windows and Linux packages are unsigned. Verify the downloaded archive against SHA256SUMS.txt before extraction.

![The offline viewer at sample 112 of an actual 180-sample simulated greenhouse recording](docs/images/replay-en.png)

The screenshot shows **24.28 °C at 112 seconds** in a deterministic teaching model. Open [site/index.html](site/index.html) locally from the extracted project, then choose **English**. Drag the timeline, step one frame or open an RVR1 recording. The viewer checks the entire input before replacing the current trace. No server or upload is needed.

## First run

Use the verified alpha.5 portable archive from its release page. Check the version before running these commands. Alpha.4 and earlier omit rove-notify. From source, [build first](#build-from-source). Run from the extracted root. The example creates a sibling data folder. Pick an unused folder name. Leave the package and installed version directories unchanged.

**Windows PowerShell**

```powershell
.\bin\rove-runtime.exe about
.\bin\rove-notify.exe
$bin = (Resolve-Path .\bin).Path
$data = New-Item -ItemType Directory ..\rove-room-data -ErrorAction Stop
Push-Location -LiteralPath $data.FullName
& "$bin\rove-notify.exe" --velocity --save
& "$bin\rove-runtime.exe" replay --input room.rvr
Pop-Location
.\bin\rove-runtime.exe graph --count 6 --depth 2 --every 3 --pace-ms 150
```

**Linux**

```sh
./bin/rove-runtime about
./bin/rove-notify
bin="$PWD/bin"
mkdir ../rove-room-data && (
  cd ../rove-room-data &&
  "$bin/rove-notify" --velocity --save &&
  "$bin/rove-runtime" replay --input room.rvr
)
./bin/rove-runtime graph --count 6 --depth 2 --every 3 --pace-ms 150
```

To inspect one event, run `bin/rove-notify --velocity --at 8`. Try 5 for a gap, 19 for cancellation or 20 for the last measurement. Use a new working directory for each save. Open room.rvr in the viewer for measurements only. To inspect a minimal notification budget, run `bin/rove-notify --budget 144`. Only intent and close fit.

The graph should end with `produced=6  delivered=3  dropped=3  rejected=0  high_water=2`. Add `--policy reject` to preserve the older queued samples and refuse three new writes. Add `--json` for newline-delimited events. In the viewer, **Open .rvr** loads your own recording.

### Compare display delivery in the updated source

Check `rove-notify --help` for **both** `--display` and `--fallback`. They are absent from [4969d6d](https://github.com/Zeruik/rove-runtime/tree/4969d6d). Use the [source build](#build-from-source) if needed. These examples use the executable from its own folder. On Windows replace `./rove-notify` with `.\rove-notify.exe`.

```sh
./rove-notify --at 5
./rove-notify --velocity --at 8
./rove-notify --budget 144 --at 1
./rove-notify --budget 144 --fallback --at 1
```

At 5 the display should still show measurement 3. At 8 the updated policy reserves room for the +2°C correction and sends the actual 23°C reading. With only 144 notification bytes, the stream closes at 1. The display clears unless you explicitly authorize ordinary delivery with `--fallback`. No fallback can restore a missing sample or override cancellation.

Use one binary output at a time. `--record` writes all 20 measurements as RVR1. `--events` writes RDN1 notices and control events. `--display` writes selected original RVF1 frames. The [budget calculation](docs/NOTIFY.md) includes all three. Hold and ordinary delivery both total 1,840 bytes. Velocity totals 2,128 bytes. There is **no net saving** in this finite example. [Acceptance record](docs/DISPLAY-ACCEPTANCE.md).

## Synthetic display experiment

Run `bin/rove-preview --model trend --scene step --count 180 --trace`. The default hold mode uses the last delivered observation. Trend and seasonal estimates are opt-in. Observation, estimate and correction are separate fields. The oracle is for retrospective scoring only. No estimate enters RVR or a ROS topic. [Measured costs and failures](docs/PREVIEW.md) · [Visibility counterexample](docs/RFC-001.md) · [Queue measurements](docs/QUEUES.md)

## Per-user installation and rollback

On Windows, extract and open **RoveSetup.exe**. Choose a new or empty local folder, including a non-system drive. Desktop, Start menu and sign-in launch are opt-in. Linux provides `bin/rove-manage` with optional user-level desktop integration. Both archives can also run directly. These builds are unsigned. [Verify the download and review installation and rollback](docs/INSTALL.md).

![Actual native Windows setup window with an empty destination field](docs/images/setup-en.png)

## Build from source

Use a trusted GCC-compatible C++17 compiler and Python 3.10+ for the helper. On Windows use x64 MinGW-w64 with windres. Python is optional for the native CLI. No dependency manager, elevation or system-wide install is required.

```powershell
py -3 -I -B tools/build.py --test
.\build\windows\rove-notify.exe
py -3 -I -B tools/link.py --exe build/windows/rove-runtime.exe --count 32 --lose-ack 5 --restart-at 12
```

```sh
python3 -I -B tools/build.py --test
./build/linux-native/rove-notify
python3 -I -B tools/link.py --exe build/linux-native/rove-runtime --count 32 --lose-ack 5 --restart-at 12
```

The last command creates a private worker, discards one acknowledgement and stops that worker before sample 12. The replacement resumes from the confirmed checkpoint. Look for `confirmed=32` and `restarts=1` in JSON. See [installation, source builds, removal and rollback](docs/INSTALL.md).

## What runs

![Native architecture and supported boundaries](brand/architecture.svg)

- A single-owner graph with namespaced nodes, discovery, lifecycle, round-robin reads, typed immutable temperature messages and bounded per-reader queues.
- A read-only health service, validated tick parameters and a cancellable simulation job. Two local scenes, a simple room and a virtual greenhouse.
- Private two-process communication using a Python supervisor, a native worker, checksummed 48-byte frames, acknowledgement checks and bounded retries. A crash can still duplicate an unconfirmed sample.
- A terminal graph, recorded input, deterministic data replay and a bilingual browser viewer. [Try the C++ example](examples/room.cpp) or inspect the [wire contract](docs/PROTOCOL.md).

![Input, fan-out, queue and replay data flow](brand/flow.svg)

## What the measurements show

Five trials per path on a shared i7-12700H laptop. Values below are medians of trial summaries. Local timing spans publish through take. Pipe timing is a complete Python ↔ native round trip. Rates include checks. The Windows timer is coarse at these scales.

|Platform|Path|p50 / p95 / p99 µs|Messages/s|
|---|---|---:|---:|
|Windows 11|Local|0.100 / 0.100 / 0.200|8,843,547|
|Windows 11|Pipe graph|18.700 / 46.100 / 72.700|41,337|
|Ubuntu on WSL 2|Local|0.038 / 0.040 / 0.040|15,100,527|
|Ubuntu on WSL 2|Pipe graph|32.184 / 47.373 / 70.146|28,218|

WSL 2 pipe graph p99 ranged from 68.412 to 79.315 µs across trials. Read the [full report with CPU, memory, controls and reliability](docs/RESULTS.md) and [40 trial summaries](evidence/trials.jsonl) before drawing conclusions. A [separate same-message Jazzy comparison](docs/PAIRED.md) is restricted to one-process dispatch in an isolated Linux VM.

## Compatibility and limits

|Target|Current evidence|
|---|---|
|SDK v0 · RVF 1.0 · RVR1|Native builds, cross-platform recordings and black-box tests|
|RDN1 v1.0|Local display traces only. [Pipe and storage checks](docs/NOTIFY.md). No ROS mapping|
|ROS 1 Noetic|[Isolated experiments](docs/NOETIC.md) with 20 synthetic temperatures each way, Trigger and Empty. Separate Master restart and worker failure tests. Stop on uncertain acknowledgement|
|ROS 2 Humble|[Isolated smoke test](docs/ROS2.md) of 30 temperatures each way and Trigger|
|ROS 2 Jazzy|[Separate lab tests](docs/COMPATIBILITY.md) of Temperature, Trigger and Imu. Synthetic restart, timestamp and sequence checks|
|ROS wire, native plugins, source or ABI compatibility|Unverified and unsupported. No untrusted plugins are loaded|
|Hardware, hard real time, macOS, mobile, multi-host networking|Outside this alpha|

The ROS results are versioned source experiments in separate environments. Packages include adapter source only. No ROS runtime is bundled. Noetic is end-of-life and must stay in its isolated lab.

[Compatibility matrix and live test plan](docs/COMPATIBILITY.md) · [Security](docs/SECURITY.md) · [Project decisions](docs/DECISIONS.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## Ownership

An independent personal project by **TechABJ** · [zeruik@qq.com](mailto:zeruik@qq.com). [MIT](LICENSE) for original work. [Notices](NOTICE) · [Dependency review](docs/DEPENDENCIES.md) · [SBOM](SBOM.cdx.json).

Rove Runtime is unaffiliated with ÉTS Capra's Rove robot and Path Robotics' Rove system. Use the qualified project name and the `rove-runtime` executable. [Name screening and artwork](docs/BRAND.md).
