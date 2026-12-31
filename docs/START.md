[简体中文](START.zh-CN.md) · [Versions and test scope](ROOM-TRIAL-MATRIX.md)

# Your first room subscription
TechABJ · zeruik@qq.com · MIT

**Using the repository source?** [Try one batch in a single command](FIRST-BATCH.md) to compare two reader age limits on identical data. If you downloaded a Room SDK ZIP, continue here instead. The two folders have different entry points.

## 1. Start in an empty folder

Start with an offline room example. C++ generates synthetic temperature and humidity. Python subscribes. Running the kit needs no administrator access, ROS, WSL, GPU, robot or background service. Create an empty writable local folder outside your ROS workspace. Ordinary mode records no history. Prediction stays off.

### Prepare the tools

Skip to the version checks if you have Python 3.10 or newer with sqlite3 and a C++17 g++. Install tools only on a machine you manage with permission. System package changes may require administrator approval. No pip packages are needed. Hosted checks use preinstalled tools. A clean OS installer walkthrough remains untested.

### Windows

**Windows 11 x64**

1. Get Python Install Manager from [python.org](https://www.python.org/downloads/windows/). Check that the publisher is Python Software Foundation. In a new PowerShell, run `py install 3.14` per the [Windows guide](https://docs.python.org/3/using/windows.html). Skip installation if your existing py launcher selects a suitable Python.
2. Choose the x86_64 installer from [MSYS2](https://www.msys2.org/). Verify its published SHA256 before installation and note the install folder. Open **MSYS2 UCRT64**. Run the following lines separately. If the update asks you to exit, reopen UCRT64 and repeat the first line until up to date.

```sh
pacman -Suy
pacman -S --needed mingw-w64-ucrt-x86_64-gcc
```

Open your empty folder in File Explorer, type `powershell` in the address bar and press Enter. The first two lines below add the compiler for this window only. Skip them if g++ is already available or adjust `$msys` for a custom location.

```powershell
$msys = Join-Path $env:SystemDrive "msys64"
$env:Path = (Join-Path $msys "ucrt64\bin") + ";" + $env:Path
py -3 -I -B -S -c "import sys,sqlite3; print(sys.version,sqlite3.sqlite_version); assert sys.version_info >= (3,10)"
g++ --version
```

### Linux

**Ubuntu 24.04 LTS / Debian 13 x86-64** · Open a Bash terminal in the empty folder. Start with these read-only checks.

```sh
python3 -I -B -S -c "import sys,sqlite3; print(sys.version,sqlite3.sqlite_version); assert sys.version_info >= (3,10)"
g++ --version
```

If the commands work, skip installation. If a tool is missing, use your distribution’s official repositories on a machine you manage. With permission, run `sudo apt update`, then `sudo apt install python3 g++`. Repeat the checks. The Debian trial used existing tools. It did not test installing OS packages.

### SHA256

**Select and verify the release asset**

Once both version checks succeed, save **preview.2** below into the empty folder with its original filename. Only the rollback exercise needs preview.1. Choose the linked ZIP and skip the generated GitHub source archives. Both kits are unsigned. SHA256 checks the release bytes only.

| Room source kit | Bytes | SHA256 |
|---|---:|---|
| [1.0.0-preview.1](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip) | 87139 | `b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a` |
| [1.0.0-preview.2](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip) | 141354 | `7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237` |

The commands enter a new `Room2` folder after verification. Stop on error. To try the older kit, return to the parent folder and change only the first line from 2 to 1.

**Windows PowerShell**
```powershell
$n = 2
& {
$pin = @{1="b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a"; 2="7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237"}
$zip = "rove-room-sdk-1.0.0-preview.$n.zip"
$dest = "Room$n"
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256 -ErrorAction Stop).Hash -ne $pin[$n]) { throw "SHA256 mismatch" }
if (Test-Path -LiteralPath $dest) { throw "Folder already exists" }
Expand-Archive -LiteralPath $zip -DestinationPath $dest -ErrorAction Stop
Set-Location -LiteralPath $dest
Get-Content VERSION
}
```

**Linux Bash**
```bash
n=2
zip_sha=(unused b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a 7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237)
zip="rove-room-sdk-1.0.0-preview.$n.zip"
printf '%s  %s\n' "${zip_sha[$n]}" "$zip" | sha256sum -c - &&
  mkdir "Room$n" && python3 -I -B -S -m zipfile -e "$zip" "Room$n" &&
  cd "Room$n" && cat VERSION
```

Check for `1.0.0-preview.2` on the last line (`1.0.0-preview.1` for the older kit). Continue inside the directory containing `VERSION` and `examples`.

## 2. Build and subscribe

Run only your platform’s commands. In PowerShell run one line at a time and stop on the first error. This prevents a failed build from being confused with an older executable.

**Windows PowerShell**
```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_cli.py query
py -3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

**Linux**
```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile &&
  python3 -I -B -S examples/room_cli.py query &&
  python3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

Each CLI invocation starts a fresh simulation. Expect `configured` from `query`, then `complete` and 12 samples in six pairs. After two pairs the period becomes 20 ms and the maximum age becomes 8 ms. Look for `seq: 4` on both channels. Visibility lags capture by exactly 8 ms. The deadline is exclusive, so both events are `late`. The other ten are `measurement`. For example, temperature sample 4 has `value=20600` m°C, or 20.6 °C. Its timestamps are 60,000,000 and 68,000,000 simulated nanoseconds. A complete run can include late samples. Ordinary mode writes no history.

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

By default the run leaves no archive. Create one synthetic session with `--history` for the read-only exercise. Save session and history.pin outside the kit. The pin describes this session and differs from the ZIP digest above.

**Windows PowerShell**
```powershell
$r = py -3 -I -B -S examples/room_cli.py run --history --change 20 8 | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $r.status -ne "complete") { throw "Session incomplete" }
$r.session
$r.history.pin
py -3 -I -B -S examples/room_cli.py inspect $r.session --pin $r.history.pin
```

**Linux Bash**
```bash
r=$(python3 -I -B -S examples/room_cli.py run --history --change 20 8) &&
  sid=$(python3 -I -S -c 'import json,sys; r=json.load(sys.stdin); sys.exit("Session incomplete") if r["status"] != "complete" else print(r["session"])' <<< "$r") &&
  pin=$(python3 -I -S -c 'import json,sys; print(json.load(sys.stdin)["history"]["pin"])' <<< "$r") &&
  printf '%s\n' "$sid" "$pin" &&
  python3 -I -B -S examples/room_cli.py inspect "$sid" --pin "$pin"
```

`inspect` reads a closed session. Expect `current: false`, `samples: 12` and `values: [20, 8]`. History cannot establish current availability or processing. Only to start another session, run `python3 -I -B -S examples/room_cli.py restore SESSION --pin PIN` (Windows uses `py -3`). Substitute both saved values.

Keep [preview.1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) and preview.2 in separate folders. Compile each locally. Close the writer. Copy the entire build/profile-history/SESSION folder into the other kit under the same relative path, refusing any collision. Check the pin with inspect first. Restore transfers settings into a fresh run only. To roll back, reopen the old terminal folder and inspect the untouched original. Never merge histories or overwrite a pin.

### Try an upgrade and switch back

For this optional exercise, start with sibling folders `Room1` and `Room2`. Complete steps 1–2 in each. Open a Bash terminal in **Room1** and run the history block above there. Check that it completed and keep this terminal open. The commands below use the `sid` and `pin` you just obtained. Use only your own closed synthetic session. Keep a separate backup.

**Linux Bash** · Copy the whole session into a **new** directory and inspect it in preview.2. Stop on any error. A second copy to the same location must fail with `FileExistsError`. Leave the existing directory alone.

```bash
other=../Room2
(
  python3 -I -B -S examples/room_cli.py inspect "$sid" --pin "$pin" &&
  test -f "$other/profile" && test -f "$other/examples/room_cli.py" &&
  python3 -I -B -S -c 'import shutil,sys; shutil.copytree(*sys.argv[1:])' \
    "build/profile-history/$sid" "$other/build/profile-history/$sid" &&
  cd "$other" && python3 -I -B -S examples/room_cli.py inspect "$sid" --pin "$pin"
)
```

Only after the copy passes inspection, start preview.2 with the old settings. The parenthesized command leaves your terminal in Room1. The last line reopens the **original** with preview.1. Expect a different session ID with `settingsFrom` equal to the old ID, then the original 12 historical rows with `current: false`.

```bash
(cd "$other" && python3 -I -B -S examples/room_cli.py restore "$sid" --pin "$pin") &&
  python3 -I -B -S examples/room_cli.py inspect "$sid" --pin "$pin"
```

For 2 → 1, open another terminal in **Room2**, create its own history with the step 4 block and set `other=../Room1` instead. Never reuse the first session’s pin for a different session. In PowerShell use the same folder layout and the manual copy instructions above. The Bash commands do not run in PowerShell.

**Native Debian 13 check** · [Results and limitations](ROOM-TRIAL-MATRIX.md#debian) · [Machine-readable summary](../evidence/room-trial-debian.jsonl). The five Linux blocks above ran against both ZIPs. A cancelled four-sample prefix could be inspected but could not restore settings. Neither an incomplete session nor a wrong pin started an automatic retry.

**Local compatibility contract.** The [offline checker](../tools/room_trial.py) pins SDK ZIPs and selects the first reader-preferred complete profile common to both reviewed SDKs and the writer offer. The only accepted tuple is below. Unknown SDKs or no exact common tuple stop before transfer. This is a repository-side preflight, not a handshake built into the released ZIPs.

`room/1 · RPE1 · RN1 · RPJ1 · temperature/1 mC · humidity/1 m%RH`

**Optional check before copying.** From the repository root, [check the JSON profile](ROOM-OFFER.md) against the exact writer and reader versions. This reads a declaration only. Verify the ZIP and the individual session pin separately. If the check stops, keep the original and do not retry automatically.

Version API, parameter exchange, wire, journal and schemas independently. An incompatible field, unit, clock meaning or required behavior needs a new affected identifier and explicit opt-in conversion into a copy. Admit additive changes only after old and new readers pass both ways. Rebuild from matched headers. No binary ABI promise. Runtime alpha.5 API 0 and RVR1 recordings are outside this Room profile. Never relabel formats.

**Initial local trial (5d3e9b2)** · [Raw results](../evidence/room-trial.jsonl). Windows Python 3.12.10 and WSL Linux 3.12.3 each compiled both published ZIPs. Each direction 1→2 and 2→1 plus rollback 1→1 read 12 historical rows, restored 20/8 ms and produced 12 new rows. Both originals stayed byte-identical within each run. Each platform rejected eight incompatible offers and a damaged RN9 copy. Clean temporary removal passed. That initial trial did not cover native Linux hosts, package managers, runtime upgrades, ROS or other SDK families.

To reproduce the matrix from this repository, put both original ZIPs at its root. The checker uses a fresh temporary directory under build, no downloads. Use the release digests before running.

```sh
python3 -I -B -S tools/room_trial.py rove-room-sdk-1.0.0-preview.1.zip rove-room-sdk-1.0.0-preview.2.zip
```

## 5. Troubleshoot and uninstall

- Missing `py` or `g++` means recheck step 1 in a new terminal. For an `sqlite3` import error, check the selected Python standard library. Avoid individual DLL downloads.
- On `SHA256 mismatch` or `FAILED`, skip extraction. Check the release URL, filename and version. If the target exists, choose a fresh parent and leave the original intact.
- If you see only the source report during the copy step, stop. Check that both kits are siblings and the destination has a compiled `profile`. Expect **two** matching reports before restoring.
- `pin_mismatch` means the session and saved digest disagree. Expect exit 2 and `retry: false`. Do not bypass verification, overwrite data or retry automatically.
- compile_profile — check the current folder, executable name and successful build. If g++ or Python is missing, use the official toolchain for your OS first.
- archive_mismatch, wrong pin or stopped — preserve the original. Check the version, session and separately saved pin. A cancelled prefix cannot restore. Unknown replies stay unknown.
- Close the program and back up all data and pins outside the kit. Remove only the dedicated extracted folder and your compiled profile. No global uninstall, startup item or ROS changes are needed.
