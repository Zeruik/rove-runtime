[English](START.md) · [版本与验证范围](ROOM-TRIAL-MATRIX.md)

# 第一次订阅室内温湿度
TechABJ · zeruik@qq.com · MIT

**手边是仓库源码？** 可先[用一条命令试读软件批次](FIRST-BATCH.md)，比较两种读者时效要求下的同一份数据。如果下载的是 Room SDK 独立 ZIP，请继续本页。两个目录的入口不同。

## 1. 从空目录开始

先跑一个离线房间示例。C++ 产生合成温湿度，Python 订阅读取。运行时无需管理员权限、ROS、WSL、GPU、机器人或后台服务。保留原 ROS 工作区，在本机另建一个可写的空文件夹。普通模式不写历史，预测关闭。

### 准备工具链

已有 Python 3.10 或更新版本、标准库 sqlite3 和支持 C++17 的 g++，可跳到版本检查。下面的工具安装仅供有权限的自有电脑使用，系统包管理可能需要管理员批准。无需 pip。托管验证使用预装工具，尚未验证全新系统安装器界面。

### Windows

**Windows 11 x64**

1. 从 [Python 官网](https://www.python.org/downloads/windows/) 获取 Python Install Manager，确认发布者为 Python Software Foundation。新开 PowerShell，按[官方说明](https://docs.python.org/3/using/windows.html)运行 `py install 3.14`。旧版 py 启动器若已能运行合适的 Python，跳过安装。
2. 只从 [MSYS2 官网](https://www.msys2.org/) 选择 x86_64 安装包，对照官网 SHA256 后安装，记下根目录。打开 **MSYS2 UCRT64** 终端，逐行执行下列命令。若更新提示关闭，请重新打开 UCRT64，再执行第一行直至更新完成。

```sh
pacman -Suy
pacman -S --needed mingw-w64-ucrt-x86_64-gcc
```

回到 Windows 文件资源管理器，打开刚建的空文件夹，在地址栏输入 `powershell` 并回车。下方前两行只为当前窗口加入编译器路径。已能使用 g++ 可跳过这两行，自定义安装位置则修改 `$msys`。

```powershell
$msys = Join-Path $env:SystemDrive "msys64"
$env:Path = (Join-Path $msys "ucrt64\bin") + ";" + $env:Path
py -3 -I -B -S -c "import sys,sqlite3; print(sys.version,sqlite3.sqlite_version); assert sys.version_info >= (3,10)"
g++ --version
```

### Linux

**Ubuntu 24.04 LTS / Debian 13 x86-64** · 在空文件夹打开 Bash 终端。先用下面两条命令只读检查已有工具。

```sh
python3 -I -B -S -c "import sys,sqlite3; print(sys.version,sqlite3.sqlite_version); assert sys.version_info >= (3,10)"
g++ --version
```

如果命令都成功，跳过安装。缺少工具时，只在自己管理的电脑上使用对应发行版的官方源。获得授权后，先执行 `sudo apt update`，再执行 `sudo apt install python3 g++`。完成后重新检查版本。Debian 实测使用已有工具，未测试系统包安装。

### SHA256

**选择发布资产并校验**

两条版本检查都成功后，将下表的 **preview.2** 保存到这个空文件夹，不改文件名。只有回退练习才需要 preview.1。选择指定 ZIP，跳过 GitHub 自动生成的 Source code。两包均未签名。SHA256 仅用来核对发布文件的字节。

| Room 源码包 | 字节 | SHA256 |
|---|---:|---|
| [1.0.0-preview.1](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip) | 87139 | `b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a` |
| [1.0.0-preview.2](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip) | 141354 | `7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237` |

以下命令核对成功后进入新建的 `Room2`。遇错误请停止。练习旧版时回到解压前的目录，只把第一行的 2 改为 1。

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

确认最后一行是 `1.0.0-preview.2`（旧版为 `1.0.0-preview.1`）。后续命令都在含有 `VERSION` 和 `examples` 的目录里执行。

## 2. 编译与订阅

只执行自己平台对应的命令。PowerShell 请逐行运行，遇到第一个错误就停，避免编译失败后误用旧程序。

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

每条查询或运行命令各自启动新仿真。查询应显示 `configured`，运行应显示 `complete`，六组共 12 条样本。第二组后周期改为 20 毫秒，有效期改为 8 毫秒。分别找到两条通道的 `seq: 4`。从采集到可见刚好过去 8 毫秒，达到期限就失效，所以两条都标为 `late`，另十条标为 `measurement`。例如，第 4 条温度记录的 `value=20600` 毫摄氏度，即 20.6 °C。采集和可见时刻为仿真时间 60,000,000 和 68,000,000 纳秒。整次运行完成并不保证每条都及时。普通模式不写历史。

```mermaid
flowchart LR
  A["C++ room_profile"] -->|"RN1 · 1 · m°C"| B["Python Node.feed"]
  A -->|"RN1 · 2 · m%RH"| B
  B --> C["samples · event"]
  B -.->|"--history"| D["RPJ1 + room.rn1"]
```

[Python 示例](ROOM-KIT.md)中的 observe 订阅两类数据。温度除以 1000 得摄氏度，湿度除以 1000 得相对湿度百分数。采集和可见时刻使用仿真纳秒，均不能证明实际传感器读数。

## 3. 对照 ROS 接口

以下节选说明[隔离实验的发布和订阅](../tests/room_nodes.py)，不能直接在桌面启动。实验向 tx 发布，在 rx 收到回声，分别使用 Temperature 和 RelativeHumidity。Rove 通过本地管道传递两种类型，无需 ROS 图。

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

此前的[隔离回环](ROOM-NODES.md)使用另一份九条历史夹具，每次仅一条在途。三个版本分别回传六条温度、三条湿度。ROS 相对湿度是比例值，m%RH 要除以 100000。消息头不能还原订阅者可见时间。Noetic 重写 seq，ROS 2 没有这个字段。请独立保留来源标识。

本例未验证 Noetic 的服务、参数、生命周期或 QoS 等价性。Humble 与 Jazzy 另有[参数查询](ROOM-ROS-PARAMETERS.md)、[原子配置](ROOM-ATOMIC.md)、[历史事件](ROOM-EVENT-ORIGIN.md)、[生命周期](ROOM-MANAGED.md)、[深度](ROOM-QOS.md)和[有效期](ROOM-LIFESPAN.md)的有限验证。超时修改仍可能生效，禁止自动重试。仅凭事件内容可唯一配对的回执为 0/4。[Action](ROOM-ROS-ACTION.md) 缺合适的预装测试类型。通用服务、插件、发现与实时能力均无全面保证。

## 4. 保留历史与回退

每次运行默认不留档。要练习只读查询，先用 `--history` 单独生成一份合成档案。把输出中的 session 和 history.pin 另存于包外。这里 pin 对应本次会话，与上方 ZIP 的校验值不同。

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

`inspect` 只读取已关闭会话。应看到 `current: false`、`samples: 12` 和 `values: [20, 8]`。历史不能证明当前可读或已处理。只有想新开会话时才执行 `python3 -I -B -S examples/room_cli.py restore SESSION --pin PIN`（Windows 用 `py -3`），将 SESSION 和 PIN 换为上面另存的值。

[预览 1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) 和预览 2 分目录解压，各自编译。写端关闭后把 build/profile-history/SESSION 整个目录复制到另一个版本的同一相对位置，遇同名即停。先用 inspect 核对摘要。restore 只把设置带入新运行。回滚时切回旧目录，重新核对原档。不要合并历史或覆盖摘要。

### 练习升级与切回旧版

这项练习可选。将 `Room1` 与 `Room2` 放在同一个父目录，分别完成第 1、2 节。在 **Room1** 里打开 Bash 终端，执行本节上方的历史记录命令，确认已完成。保持这个终端开启。下面会用到刚生成的 `sid` 和 `pin`。只用自己生成、已关闭的合成会话，另留备份。

**Linux Bash** · 把整个会话复制到**新目录**，用预览 2 检查。任一步报错都先停下。若重复复制到同一位置，应看到 `FileExistsError`。保留已有目录，不要覆盖。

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

只有副本通过检查后，才用旧设置启动预览 2。括号里的命令结束后，终端仍在 Room1。最后一行用预览 1 重新检查**原档**。应先看到新的会话编号，且 `settingsFrom` 等于旧编号，再看到原来的 12 条历史记录和 `current: false`。

```bash
(cd "$other" && python3 -I -B -S examples/room_cli.py restore "$sid" --pin "$pin") &&
  python3 -I -B -S examples/room_cli.py inspect "$sid" --pin "$pin"
```

验证 2 → 1 时，在 **Room2** 另开终端，按第 4 节的命令生成它自己的历史，将第一行改为 `other=../Room1`。不同会话的摘要不能混用。PowerShell 用户沿用相同目录结构和上方手工复制步骤。请勿在 PowerShell 中运行 Bash 命令。

**原生 Debian 13 核验** · [结果与边界](ROOM-TRIAL-MATRIX.md#debian) · [机器可读摘要](../evidence/room-trial-debian.jsonl)。上方五段 Linux 操作命令已用两个发布包执行。另测了取消后留下的四条记录，能查看历史，但不能用来恢复设置。会话不完整或摘要有误时均未自动重试。

**本地兼容契约。** [离线检查器](../tools/room_trial.py)固定 SDK 包摘要，依读端偏好选择两代已审 SDK 与写端声明共同具备的完整组合。目前只接受下列组合。未知 SDK 或没有共同组合时传输前停止。检查器位于本仓库，已发布的 ZIP 没有内置这项握手。

`room/1 · RPE1 · RN1 · RPJ1 · temperature/1 mC · humidity/1 m%RH`

**复制前可选检查。** 在仓库根目录，用写端与读端的完整版本号[核对 JSON 声明](ROOM-OFFER.md)。这一步只读声明，压缩包摘要与会话摘要仍须分别核实。若检查停止，保留原档，不自动重试。

API、参数交换、传输帧、日志和数据结构独立编号。字段、单位、时钟含义或必需行为不兼容时升级对应标识，获明确选择后只转换副本。增量变更必须经新旧读端双向验证才纳入。使用配套头文件重编译，不承诺二进制 ABI。运行时 alpha.5 API 0 和 RVR1 录制不在本组合内。禁止直接改格式标识。

**首轮本地记录（5d3e9b2）** · [原始记录](../evidence/room-trial.jsonl)。Windows Python 3.12.10 和 WSL Linux 3.12.3 均从两份公开 ZIP 编译。1→2、2→1 和回滚 1→1 每条路径读取 12 条历史，恢复 20/8 毫秒设置并产生 12 条新记录。每次试验的两份原档逐字节保持一致。各平台拒绝八种不兼容声明和一份损坏的 RN9 副本。临时安装目录成功清理。该首轮未复验独立 Linux 主机、系统包管理器、运行时升级、ROS 或其他 SDK 系列。

从本仓库复验时，将两份原始 ZIP 放在仓库根目录并核对发布摘要。检查器在 build 下用独立临时目录运行，无下载。

```sh
python3 -I -B -S tools/room_trial.py rove-room-sdk-1.0.0-preview.1.zip rove-room-sdk-1.0.0-preview.2.zip
```

## 5. 故障排查与卸载

- 找不到 `py` 或 `g++` 时，先重新打开终端并复查第 1 节。出现 `sqlite3` 导入错误时，检查所选 Python 的标准库。不要下载零散 DLL。
- `SHA256 mismatch` 或 `FAILED` 时不要解压。重核版本、文件名和发布地址。目录已存在时换一个新的空父目录，保留原目录。
- 复制时若只看到来源报告，请停下。确认两版目录并列放置，且目标版已编译出 `profile`。收到**两份**相同报告后再恢复。
- `pin_mismatch` 表示会话与另存摘要不匹配。预期退出码 2、`retry: false`。不要绕过核验、覆盖或自动重试。
- compile_profile 表示应检查当前目录、程序名和编译结果。缺 g++ 或 Python 时先安装对应平台的官方工具链。
- archive_mismatch、摘要错误或 stopped 时保留原档，检查版本、会话与另存的摘要。取消前缀不能恢复。未知回执保持未知。
- 关闭程序，将数据和摘要备份到包目录外。仅移除专用解压目录与自行编译的 profile。无需全局卸载、清理自启项或更改 ROS。
