# Rove local SDK H4 · 本地开发包

**H4 Preview 1 · unsigned portable source kit.** TechABJ · zeruik@qq.com · MIT.
Use only trusted local synthetic temperature records and a producer you build.
The bundled header keeps the alpha.6 development string for compatibility.
That runtime candidate remains held. No display supervisor, network service,
ROS dependency, device or control interface is included.

The optional room example uses display.hpp for in-memory subscription decisions.
It includes no D6 supervisor, screen clearing, display_lease.hpp, drivers or
ROS adapter. Its historical events carry simulation times only. The upstream
runtime and its full-repository ROS regression tests have separate scope.

## Start / 启动

Download `rove-local-sdk-h4-preview.1.zip`. Check the SHA-256 against the published checksum before extraction. GitHub automatic source archives contain the complete research tree, including failed experiments. To rebuild the dedicated kit from that tree use `python tools/sdk_bundle.py kit.zip` and extract the
new ZIP into its own folder. In the extracted folder use Python 3.10+ and
GCC with C++17. No installation, global PATH changes or third-party Python
packages required. Build the producer in the new folder.

```sh
g++ -std=c++17 -O1 -Wall -Wextra -Werror -Iinclude examples/pull.cpp -o room-pull
python -I -B run.py demo ./room-pull lab
```

On Linux substitute python3. With Windows MinGW use .\room-pull.exe.
The demo prints a SHA-256 digest. For the supplied synthetic example only,
the following commands use its known value. On Windows PowerShell set
`$hash = 'abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21'`
and omit the first line in the block below.

```sh
hash=abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21
python -I -B run.py inspect lab/room.rvr --sha256 $hash
python -I -B run.py consume lab/room.rvr --sha256 $hash --source room --journal lab/work.rcp --producer ./room-pull --generation 1 --create --limit 7
python -I -B run.py status lab/room.rvr --sha256 $hash --source room --journal lab/work.rcp --receipt 7
python -I -B run.py consume lab/room.rvr --sha256 $hash --source room --journal lab/work.rcp --producer ./room-pull --generation 2
```

Each invocation is a separate process. A measurement line is pending work.
Only the receipt line confirms local processing. On interruption query status.
Unknown means the application may already have processed that key. Reconcile
first. Only for repeatable work add --retry-unknown with a higher generation.
No automatic retry, log reset, exactly-once or power-loss guarantee. Preserve
damaged logs. Use a private directory and a separate journal per consumer.
Concurrent cross-OS writes and rollback to an intact older file are unsupported.

## Import / 应用接入

Save this script beside run.py and execute it with Python. Supply a fresh
journal name for the first run. For a different RVR1 temperature recording,
obtain its expected hash from a trusted source and use a different journal.

```python
from rove_sdk import Snapshot

data = Snapshot.open("lab/room.rvr", "abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21")
with data.progress("classroom", "lab/example.rcp", create=True) as reader:
    reader.connect("./room-pull", 1, snapshot=True)
    while (item := reader.next()) is not None:
        print(item.sample.sequence, item.sample.celsius)
        reader.confirm(item)
```

Windows users pass "./room-pull.exe". In snapshot mode Python pins the
entire file in memory and checks the digest before opening the journal.
The example child takes one RVR1 header and its declared RVF1 frames from
stdin, validates them with the C++ recording reader, then returns RSX1
and the full archive. The owner compares every returned byte before issuing
any RQP1 credit. This echoes data and does not authenticate a hostile child.
Choose a trusted executable. Never pass a program path from a recording.
The ordinary SDK legacy pull method remains available for trusted producers
already holding the matching archive. The demo's legacy mode is fixed at 20
samples. The snapshot mode accepts 1–100,000 v1 temperature frames.

## Optional history / 独立历史

```sh
python -I -B run.py demo ./room-pull history --policy gap
python -I -B run.py history history/room.rvr --sha256 $hash --generation 1 --events history/events.rdn --copies history/copies.rvf --allow-hints --at-ns 308000000
```

History needs explicit RDN1 and RVF1 inputs, expected generation and an
independent authorization. Hints require opt-in. Query 308000000 for an
invalidation, 800000000 for the distinct estimate and 808000000 for the
+2 °C correction and measured copy 8. At 1908000000 the copy is cancelled.
A historical query never advances a journal or reauthorizes a live display.
The full transcript is available to applications with archive access.
None of these local APIs can enforce permissions against the file owner.

Inputs and outputs are application bytes. Consumption reports archive
read, snapshot upload and echo, request and reply bytes, journal reads
and writes. JSON output, OS framing, filesystem amplification and startup
costs are separate. Status and history count each independent read again.
This profile trades bytes for cross-language verification.

中文说明：这是 H4 Preview 1 未签名的独立便携源码包。解压后在新目录编译，按示例创建合成室温档案。
先核对可信摘要，再创建消费日志。第 7 条后退出，第二个进程用更高代号继续，勿重复
传入 --create。回执未知时先核实应用处理情况，仅对允许重复的工作显式重试。
普通消费无需通知文件。预测默认关闭，历史须单独授权，失效与校正均不能替代测量。
本包没有实体设备或显示控制能力。需要移除时仅移除独立源码及自行编译的程序，
保留外部档案和日志。可在另一目录并排解压，重新选择旧工具前先确认格式兼容。

## Windows 与 Linux 开发步骤

1. 选择专用附件 `rove-local-sdk-h4-preview.1.zip`。用 PowerShell 的
   `Get-FileHash .\rove-local-sdk-h4-preview.1.zip` 或 Linux 的
   `sha256sum rove-local-sdk-h4-preview.1.zip` 对照发布页校验值。自动生成的
   Source code 包包含完整研发树和失败实验，不作为 SDK 安装包。
2. 解压到新的普通用户目录。准备 Python 3.10 或更高版本及支持 C++17 的 GCC。
   在解压根目录执行上方编译命令。Windows 使用 MinGW 和 `.\room-pull.exe`，
   Linux 使用 `python3` 和 `./room-pull`。无需修改系统环境或管理员权限。
3. 运行 demo 后保存档案摘要。inspect 检查完整记录，consume 从新日志开始，
   status 查询指定回执。第二次启动沿用原档案、摘要、来源和日志，指定更高代号。
   确认未知时先按稳定标识核对应用结果，不能接受重复则停止。
4. 历史查询单独传入事件和测量副本。只有允许提示时才传 --allow-hints。
   308 毫秒为失效，808 毫秒看见实测与纠错，1908 毫秒撤权。仅软件历史。
5. 将项目、档案和日志存放在解压目录外。升级请并排解压，先备份资料，
   验证后切换。回退时使用兼容的旧工具。卸载只移除包文件与自行构建的程序，
   保留录制档案、消费日志和个人代码。无注册表写入、后台服务或自动更新。

日志适用于可信本地单写者。无法检测完整旧日志被整体回滚，不支持多系统同时写入。
进程退出验证不覆盖物理断电，无法保证外部应用副作用只执行一次。
