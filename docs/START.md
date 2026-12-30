[简体中文](START.zh-CN.md)

# Your first room subscription
TechABJ · zeruik@qq.com · MIT

## 1. Install a portable kit

Download the **[Room SDK preview.2 ZIP](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip)**. Ignore GitHub's generated source archives. This unsigned kit uses a local C++ child and Python reader. No ROS, robot, GPU, service or administrator access needed. Keep existing ROS workspaces separate.

Use Python 3.10+ with sqlite3 and a C++17 g++. On Windows use python.org Python with the py launcher and MinGW-w64 g++ on PATH. On Ubuntu the distribution packages are python3 and g++. Check the following in the download folder.

**Windows PowerShell**
```powershell
py -3 --version
g++ --version
Get-FileHash .\rove-room-sdk-1.0.0-preview.2.zip -Algorithm SHA256
```

**Linux**
```sh
python3 --version
g++ --version
sha256sum rove-room-sdk-1.0.0-preview.2.zip
```

Stop unless the digest matches the following value. Extract into a new writable folder. Open the folder containing VERSION and examples in a terminal.

`7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237`

## 2. Build and subscribe

**Windows PowerShell**
```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_cli.py query
py -3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

**Linux**
```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_cli.py query
python3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

Stop on a compiler error. Each command starts a fresh simulation. Expect configured from query, then complete and six ticks with 12 samples. After two ticks the period and maximum age change to 20 and 8 ms. Read event on each sample before using it. A completed run may include late data. Plain mode creates no history.

```mermaid
flowchart LR
  A["C++ room_profile"] -->|"RN1 · 1 · m°C"| B["Python Node.feed"]
  A -->|"RN1 · 2 · m%RH"| B
  B --> C["samples · event"]
  B -.->|"--history"| D["RPJ1 + room.rn1"]
```

For the [Python lesson](ROOM-KIT.md), observe subscribes to both kinds. Divide temperature by 1000 for °C and humidity by 1000 for %RH. The simulation uses integer nanoseconds for capture and visibility. Neither timestamp proves a physical measurement.

## 3. Compare ROS concepts

The following excerpts explain the [isolated publisher and subscriber](../tests/room_nodes.py). They are not desktop launch commands. The lab publishes on tx, receives an echo on rx and repeats with Temperature and RelativeHumidity. Rove sends two types through a local pipe and needs no ROS graph.

```python
# ROS 1 Noetic
pub = rospy.Publisher(tx, cls, queue_size=4, latch=False)
sub = rospy.Subscriber(rx, cls, cb, queue_size=4)
pub.publish(msg)

# ROS 2 Humble / Jazzy
pub = node.create_publisher(cls, tx, 4)
sub = node.create_subscription(cls, rx, cb, 4)
pub.publish(msg)

# Rove room/1, inside the SDK
reader = rn.Node({1: rn.Intent(), 2: rn.Intent()})
event, = reader.feed((row[name] + "\n").encode("ascii"))
```

The earlier [loopback test](ROOM-NODES.md) used a different nine-row historical fixture, one outstanding message at a time. Each distro returned six temperatures and three humidities. ROS relative humidity is a fraction, so divide m%RH by 100000. Header stamps cannot recover subscriber visibility. Noetic rewrote seq, ROS 2 lacks it. Keep the original source ID.

Noetic service, parameter, lifecycle and QoS parity are unverified here. Humble and Jazzy have separate limited tests for [GetParameters](ROOM-ROS-PARAMETERS.md), [atomic settings](ROOM-ATOMIC.md), [historical events](ROOM-EVENT-ORIGIN.md), [lifecycle](ROOM-MANAGED.md), [depth](ROOM-QOS.md) and [lifespan](ROOM-LIFESPAN.md). A timed-out change may still apply. Do not retry automatically. Event content alone identified 0/4 unique receipts. [Action](ROOM-ROS-ACTION.md) lacks a suitable installed test type. No general service, plugin, discovery or real-time guarantee.

## 4. Keep history and roll back

Windows users replace python3 with py -3. Save session and history.pin separately from the first response. Replace SESSION and PIN below. Only inspect reads without starting a new session.

```sh
python3 -I -B -S examples/room_cli.py run --history --change 20 8
python3 -I -B -S examples/room_cli.py inspect SESSION --pin PIN
python3 -I -B -S examples/room_cli.py restore SESSION --pin PIN
```

Keep [preview.1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) and preview.2 in separate folders. Compile each locally. Close the writer. Copy the entire build/profile-history/SESSION folder into the other kit under the same relative path, refusing any collision. Check the pin with inspect first. Restore transfers settings into a fresh run only. To roll back, reopen the old terminal folder and inspect the untouched original. Never merge histories or overwrite a pin.

**Local compatibility contract.** The [offline checker](../tools/room_trial.py) pins SDK ZIPs and selects the first reader-preferred complete profile common to both reviewed SDKs and the writer offer. The only accepted tuple is below. Unknown SDKs or no exact common tuple stop before transfer. This is a repository-side preflight, not a handshake built into the released ZIPs.

`room/1 · RPE1 · RN1 · RPJ1 · temperature/1 mC · humidity/1 m%RH`

Version API, parameter exchange, wire, journal and schemas independently. An incompatible field, unit, clock meaning or required behavior needs a new affected identifier and explicit opt-in conversion into a copy. Admit additive changes only after old and new readers pass both ways. Rebuild from matched headers. No binary ABI promise. Runtime alpha.5 API 0 and RVR1 recordings are outside this Room profile. Never relabel formats.

**Measured matrix** · [Raw results](../evidence/room-trial.jsonl). Windows Python 3.12.10 and WSL Linux 3.12.3 each compiled both published ZIPs. Each direction 1→2 and 2→1 plus rollback 1→1 read 12 historical rows, restored 20/8 ms and produced 12 new rows. Both originals stayed byte-identical within each run. Each platform rejected eight incompatible offers and a damaged RN9 copy. Clean temporary removal passed. Native Linux hosts, package managers, runtime upgrade, ROS and other SDK families were not retested here.

To reproduce the matrix from this repository, put both original ZIPs at its root. The checker uses a fresh temporary directory under build, no downloads. Use the release digests before running.

```sh
python3 -I -B -S tools/room_trial.py rove-room-sdk-1.0.0-preview.1.zip rove-room-sdk-1.0.0-preview.2.zip
```

## 5. Troubleshoot and uninstall

- compile_profile — check the current folder, executable name and successful build. If g++ or Python is missing, use the official toolchain for your OS first.
- archive_mismatch, wrong pin or stopped — preserve the original. Check the version, session and separately saved pin. A cancelled prefix cannot restore. Unknown replies stay unknown.
- Close the program and back up all data and pins outside the kit. Remove only the dedicated extracted folder and your compiled profile. No global uninstall, startup item or ROS changes are needed.
