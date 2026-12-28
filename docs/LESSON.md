# Subscribe, save and replay / 订阅、录制与回放

Alpha.4 includes these examples. The frozen alpha.3 download supplies compatible headers and CLI. Use a trusted writable directory separate from the installed program. Only synthetic inputs are used. No devices, network, prediction or control interface is required.

alpha.4 已包含示例。已发布的 alpha.3 包含兼容的头文件和命令行程序。使用独立、可信、可写的空目录。全程只使用合成数据，无需设备、网络或预测。

## Install from alpha.4 / 从主分支安装

From a verified source checkout, use CMake 3.16+ and a C++17 compiler. Choose a fresh prefix. On Windows use an x64 developer shell. The examples and sources install under bin and share/rove-runtime/examples.

从已校验的源码根目录开始，使用 CMake 3.16 以上和 C++17 编译器，选用全新安装目录。Windows 使用 x64 开发者终端。程序安装在 bin，源码位于 share/rove-runtime/examples。

```sh
cmake -S . -B build/class -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build build/class --config Release --parallel 1
cmake --install build/class --config Release --prefix build/sdk
mkdir class-run
cd class-run
../build/sdk/bin/lesson record
../build/sdk/bin/lesson replay
../build/sdk/bin/rove-runtime replay --input lesson-data/temperature.rvr --json
```

For an existing alpha.3 installation instead, copy lesson.cpp and imu_csv.cpp from alpha.4 into an empty work folder. Set SDK to the unpacked root or the verified active versions/0.1.0-alpha.3 directory. In a GCC shell use the following. PowerShell users can substitute a quoted include path and run .\\lesson.exe.

已有 alpha.3 时，可仅将alpha.4 examples 下两个新 cpp 文件复制到空工作目录。SDK 指向解压根目录或验证通过的活动版本目录。以下为 GCC 示例，PowerShell 可将 -I 后的路径替换为带引号的实际 include 路径。

```sh
g++ -std=c++17 -I "$SDK/include" lesson.cpp -o lesson
g++ -std=c++17 -I "$SDK/include" imu_csv.cpp -o imu_csv
./lesson record
./lesson replay
"$SDK/bin/rove-runtime" replay --input lesson-data/temperature.rvr --json
```

The recorder drains a depth-one reject queue after each publication and stores the subscriber snapshots. Its 30 consecutive readings have a one-second period and a 250 ms offset. Replay validates all RVR1 bytes before publication. The CLI lists each reading. The example prints a summary.

订阅者逐条取走深度为一的队列消息，再将快照写入 RVR1。共 30 条，周期 1 秒，偏移 250 毫秒。回放先验证整个文件，再发布。命令行可查看逐条数据。

```text
record delivered=30 first_ns=1250000000 last_ns=30250000000 last_C=21.75
replay delivered=30 first_ns=1250000000 last_ns=30250000000 last_C=21.75
```

SHA-256 · 1456 bytes · 5eec10e9e0a44c155dafd8523025a9a6a8d7ac167755bc901681a09db1789fb6

|Diagnostic|Next action / 处理|
|---|---|
|lesson_exists|Choose another empty working directory. Keep existing data. 更换空目录，保留现有数据。|
|record_unavailable|Use a regular file in a trusted directory without links or concurrent writers. 在可信目录中使用普通文件，避免链接和并发写入。|
|directory_unavailable or record_write|Check space and permissions. Preserve partial output. 检查空间与权限，保留未完成文件。|
|wire_crc or truncated_or_failed_read|Stop. Compare with a known-good copy. 停止读取，核对备份，勿在原件上修复。|

## Optional Kinet 0.2.1 / 可选平面 IMU 互通

Use a separate offline sandbox with Python 3.11+ and the [public Kinet release](https://github.com/Zeruik/Kinet/releases/tag/v0.2.1). Verify its published checksums. Kinet is separately licensed and not bundled. This POSIX example writes in a new directory. Avoid legacy PowerShell UTF-16 redirection.

在独立离线环境中使用已校验的 Kinet 0.2.1 和 Python 3.11 以上。该程序独立许可，未随附。下列命令适用于新建的 POSIX 工作目录。旧版 PowerShell 重定向可能产生 UTF-16。

```sh
set -C
./imu_csv > lesson-imu.csv
python3 -I -S -B kinet-0.2.1.pyz record --input lesson-imu.csv -o imu.json
python3 -I -S -B kinet-0.2.1.pyz inspect imu.json
python3 -I -S -B kinet-0.2.1.pyz replay imu.json --stream imu --seq A --speed 0
python3 -I -S -B kinet-0.2.1.pyz align imu.json --hz 20 -o frames.jsonl
```

Nine world-aligned, gravity-free samples at 80 Hz. Export only planar acceleration in m/s², with n = sequence − 1 and synthetic arrival 1 ms after capture. At 0, 50 and 100 ms the latest visible indices are null, 3 and 7. No attitude, angular velocity or covariance round trip is implied. Do not apply this fixture to uncalibrated sensor data.

合成坐标轴与世界坐标一致，无重力项。仅导出平面加速度，编号减一，模拟接收延迟 1 毫秒。三个时刻的可见编号分别为空、3 和 7。未验证姿态、角速度及协方差往返，不能套用至未经标定的传感器。

## Isolated ROS 2 / 隔离验证

The manual CI workflow uses the recording as the first 30 reverse Temperature samples in an isolated Jazzy container. The adapter checks the values independently. Use the 30-sample setting with benchmarks off. This requires a separate ROS environment. The SDK itself does not speak DDS.

手动 CI 使用隔离的 Jazzy 容器，将录制文件前 30 条作为反向温度消息，由适配器独立核验。选择 30 条，关闭跑分。SDK 本身不直接提供 DDS。

## Kinet 0.2.2 → Rove · 固定样本读回

Use the main-branch imu_csv executable. In a fresh POSIX directory with the two independently verified programs, run the commands below. The [public Kinet 0.2.2 application](https://github.com/Zeruik/Kinet/releases/tag/v0.2.2) is separately licensed. Do not use private or live data. The final command assumes ROVE points to the Rove source root.

使用主分支新编译的 imu_csv，勿使用冻结发行包中的旧文件。在全新目录运行，ROVE 指向 Rove 源码根目录。Kinet 独立许可，不随本项目分发。下列命令只用于指定的合成夹具。

```sh
set -eC
./imu_csv > nine.csv
python3 -I -S -B kinet-0.2.2.pyz record --input nine.csv -o nine.json
python3 -I -S -B kinet-0.2.2.pyz inspect nine.json > inspect.json
python3 -I -S -B kinet-0.2.2.pyz replay nine.json --seq A --stream imu --speed 0 > nine.jsonl
python3 -I -S -B kinet-0.2.2.pyz align nine.json --hz 20 -o ticks.jsonl
./imu_csv --replay < nine.jsonl > delivered.jsonl
sha256sum nine.json nine.jsonl delivered.jsonl
python3 -I -B "$ROVE/tests/kinet_replay.py" ./imu_csv --stdin --proof inspect.json ticks.jsonl < nine.jsonl
```

|Item / 项目|SHA-256|
|---|---|
|kinet-0.2.2.pyz|1782d730d24c20ccd88581f901a01649438ec6a060b7b73e9c94d3544db5e260|
|nine.json · source_id|0fc43950120e8336bc9b68f65e3e01b8d9b991ae2bfd877d2dfbbb28c6d2d3aa|
|nine.jsonl and delivered.jsonl · LF|d96f21135cdcf628926ab97bbddf916f8cb2f3fc03645d0f8ab1f739ffd82233|

The reader expects precisely nine compact lines in the field order emitted by this version, including a final newline. It validates the entire input before publishing. The typed planar subscriber keeps capture and arrival times, maps n to n+1 locally, then maps back on output. Input can be LF or CRLF. Output is LF. Run without --stdin to test only a locally generated fixture. The digest identifies content, not the identity of the sender.

此读取器只接受九行、字段顺序固定、末行带换行的紧凑 JSONL。先完整校验再发布。平面订阅者保留采集与接收时刻，内部序号加一，导出时还原。输入可为 LF 或 CRLF，输出统一 LF。省略 --stdin 只测试离线生成的夹具。摘要校验内容，不能证明来源身份。重复和缺口返回 sequence，时钟偏差返回 clock_skew 或对应字段错误。拒绝时不输出部分数据。
