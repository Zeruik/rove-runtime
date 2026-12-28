<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/rove-dark.svg">
  <img src="brand/rove-light.svg" width="430" alt="Rove Runtime · TechABJ">
</picture>

[简体中文](README.zh-CN.md) · [SDK](docs/SDK.md) · [Hands-on SDK lesson](docs/LESSON.md) · [Compatibility](docs/COMPATIBILITY.md) · [Measured results](docs/RESULTS.md) · [Releases](https://github.com/Zeruik/rove-runtime/releases)

# A local robotics middleware for simulation

**0.1.0-alpha.4** · C++17 · Windows x64 and Ubuntu x86_64 under WSL 2

[Run the room notification demo](docs/NOTIFY.md) · Source preview. Inspect a display gap, correction and cancellation while keeping every observation.

[Bounded display SDK and PPC-4](docs/PPC4-RESULTS.md) · C++17 source preview. Selective prediction failed the local byte budget and stays off.

[PPC-3 experiment](docs/PPC3-RESULTS.md) · Source only. No alternative met all accuracy, availability and traffic gates. Prediction remains off by default.

Watch a slow reader fall behind, find the missing samples and replay the original stream. Rove Runtime gives a virtual sensor, a bounded message queue and a monitor an independent native runtime. It runs offline without a daemon, network listener, ROS installation or device connection.

**New in alpha.4** · [Slow reader recovery](docs/SDK.md#resuming-a-slow-display--恢复慢订阅) requires both subscribe_display and an explicit discard_paused call. Ordinary subscriptions reject this operation. Keep every archive and unacknowledged input on an ordinary subscription. Failed registrations now roll back. [Reproduce the queue tests](docs/RESUME.md).

**Prediction stays off.** [The first experiment](docs/RFC-001.md) helped on a triangle. [The preregistered follow-up](docs/PPC-RESULTS.md) found higher velocity errors in 24 of 54 comparisons, including steps and noise. No device, execution authority or general ROS performance claim.

**Retained from alpha.3** · An existing installation with a missing journal stops safely. Check storage access, then run status and verify. If the error persists, keep the folder and install elsewhere. [Recovery guide](setup/MANAGER.md). The isolated [Jazzy IMU lab](docs/COMPATIBILITY.md) exercises process restart, skipped captures, clock offsets and duplicate rejection. Predictions remain opt-in and separate. The [Noetic simulation](docs/NOETIC.md) is a later source-only experiment.

The viewer and installer screenshots below were captured on alpha.2. Performance tables retain their original measurement versions. Windows and Linux packages are unsigned. Verify the downloaded archive against SHA256SUMS.txt before extraction.

![The offline viewer at sample 112 of an actual 180-sample simulated greenhouse recording](docs/images/replay-en.png)

The screenshot shows **24.28 °C at 112 seconds** in a deterministic teaching model. Open [site/index.html](site/index.html) locally from the extracted project, then choose **English**. Drag the timeline, step one frame or open an RVR1 recording. The viewer checks the entire input before replacing the current trace. No server or upload is needed.

## First run

For a portable release, verify the archive against the published SHA-256 list, extract into a new folder and run the commands below from that folder. A source checkout needs the [build step](#build-from-source) first. Use a fresh recording filename. Existing files are protected.

**Windows PowerShell**

```powershell
.\bin\rove-runtime.exe about
.\bin\rove-runtime.exe demo --scene greenhouse --record room.rvr
.\bin\rove-runtime.exe replay --input room.rvr
.\bin\rove-runtime.exe graph --count 6 --depth 2 --every 3 --pace-ms 150
```

**Linux**

```sh
./bin/rove-runtime about
./bin/rove-runtime demo --scene greenhouse --record room.rvr
./bin/rove-runtime replay --input room.rvr
./bin/rove-runtime graph --count 6 --depth 2 --every 3 --pace-ms 150
```

The graph should end with `produced=6  delivered=3  dropped=3  rejected=0  high_water=2`. Add `--policy reject` to preserve the older queued samples and refuse three new writes. Add `--json` for newline-delimited events. In the viewer, **Open .rvr** loads your own recording.

## Synthetic display experiment

Run `bin/rove-preview --model trend --scene step --count 180 --trace`. The default hold mode uses the last delivered observation. Trend and seasonal estimates are opt-in. Observation, estimate and correction are separate fields. The oracle is for retrospective scoring only. No estimate enters RVR or a ROS topic. [Measured costs and failures](docs/PREVIEW.md) · [Visibility counterexample](docs/RFC-001.md) · [Queue measurements](docs/QUEUES.md)

## Per-user installation and rollback

On Windows, extract and open **RoveSetup.exe**. Choose a new or empty local folder, including a non-system drive. Desktop, Start menu and sign-in launch are opt-in. Linux provides `bin/rove-manage` with optional user-level desktop integration. Both archives can also run directly. These builds are unsigned. [Verify the download and review installation and rollback](docs/INSTALL.md).

![Actual native Windows setup window with an empty destination field](docs/images/setup-en.png)

## Build from source

Use a trusted GCC-compatible C++17 compiler and Python 3.10+ for the helper. On Windows use x64 MinGW-w64 with windres. Python is optional for the native CLI. No dependency manager, elevation or system-wide install is required.

```powershell
py -3 -I -B tools/build.py --test
.\build\windows\rove-runtime.exe demo --count 4
py -3 -I -B tools/link.py --exe build/windows/rove-runtime.exe --count 32 --lose-ack 5 --restart-at 12
```

```sh
python3 -I -B tools/build.py --test
./build/linux-native/rove-runtime demo --count 4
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
|ROS 1 Noetic|[After alpha.4](docs/NOETIC.md), 20 synthetic Temperature messages each way, Trigger and Empty, planned peer restart. Offline mapping only in the release|
|ROS 2 Jazzy|Offline field mapping in alpha.1. [Independent Jazzy test](docs/ROS2.md) after release verified 1,000 synthetic temperatures each way and 100 positive Trigger calls|
|ROS wire, native plugins, source or ABI compatibility|Unverified and unsupported. No untrusted plugins are loaded|
|Hardware, hard real time, macOS, mobile, multi-host networking|Outside this alpha|

[Compatibility matrix and live test plan](docs/COMPATIBILITY.md) · [Security](docs/SECURITY.md) · [Project decisions](docs/DECISIONS.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## Ownership

An independent personal project by **TechABJ** · [zeruik@qq.com](mailto:zeruik@qq.com). [MIT](LICENSE) for original work. [Notices](NOTICE) · [Dependency review](docs/DEPENDENCIES.md) · [SBOM](SBOM.cdx.json).

Rove Runtime is unaffiliated with ÉTS Capra's Rove robot and Path Robotics' Rove system. Use the qualified project name and the `rove-runtime` executable. [Name screening and artwork](docs/BRAND.md).
