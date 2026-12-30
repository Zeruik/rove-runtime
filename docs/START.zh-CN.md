[English](START.md)

# 第一次订阅室内温湿度
TechABJ · zeruik@qq.com · MIT

## 1. 解压便携源码包

下载 **[Room SDK 预览 2 独立 ZIP](https://github.com/Zeruik/rove-runtime/releases/download/room-sdk-v1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip)**。不要选 GitHub 自动生成的源码归档。这个未签名包使用本地 C++ 子进程与 Python 读端。无需 ROS、机器人、显卡、后台服务或管理员权限。请与原有 ROS 工作区分开。

需要含 sqlite3 的 Python 3.10+ 与支持 C++17 的 g++。Windows 使用带 py 启动器的 python.org Python，并让终端能找到 MinGW-w64 g++。Ubuntu 对应发行包为 python3 和 g++。在下载目录检查：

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

摘要必须与下方一致，否则停止。解压到全新可写目录，在含 VERSION 和 examples 的目录中打开终端。

`7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237`

## 2. 编译与订阅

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

编译出错就停止。每条查询或运行命令各自启动新仿真。查询应显示 configured，运行应显示 complete，六轮共 12 条样本。第二轮后周期和最大年龄改为 20 和 8 毫秒。使用前请逐条查看 event，运行完成也可能含迟到数据。普通模式不写历史。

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

Windows 将 python3 换为 py -3。单独保管首次返回的 session 和 history.pin，替换下方 SESSION 和 PIN。仅 inspect 只读旧档且不启动新会话。

```sh
python3 -I -B -S examples/room_cli.py run --history --change 20 8
python3 -I -B -S examples/room_cli.py inspect SESSION --pin PIN
python3 -I -B -S examples/room_cli.py restore SESSION --pin PIN
```

[预览 1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) 和预览 2 分目录解压，各自编译。写端关闭后把 build/profile-history/SESSION 整个目录复制到另一个版本的同一相对位置，遇同名即停。先用 inspect 核对摘要。restore 只把设置带入新运行。回滚时切回旧目录，重新核对原档。不要合并历史或覆盖摘要。

**本地兼容契约。** [离线检查器](../tools/room_trial.py)固定 SDK 包摘要，依读端偏好选择两代已审 SDK 与写端声明共同具备的完整组合。目前只接受下列组合。未知 SDK 或没有共同组合时传输前停止。检查器位于本仓库，已发布的 ZIP 没有内置这项握手。

`room/1 · RPE1 · RN1 · RPJ1 · temperature/1 mC · humidity/1 m%RH`

API、参数交换、传输帧、日志和数据结构独立编号。字段、单位、时钟含义或必需行为不兼容时升级对应标识，获明确选择后只转换副本。增量变更必须经新旧读端双向验证才纳入。使用配套头文件重编译，不承诺二进制 ABI。运行时 alpha.5 API 0 和 RVR1 录制不在本组合内。禁止直接改格式标识。

**实测矩阵** · [原始记录](../evidence/room-trial.jsonl)。Windows Python 3.12.10 和 WSL Linux 3.12.3 均从两份公开 ZIP 编译。1→2、2→1 和回滚 1→1 每条路径读取 12 条历史，恢复 20/8 毫秒设置并产生 12 条新记录。每次试验的两份原档逐字节保持一致。各平台拒绝八种不兼容声明和一份损坏的 RN9 副本。临时安装目录成功清理。本次未复验独立 Linux 主机、系统包管理器、运行时升级、ROS 或其他 SDK 系列。

从本仓库复验时，将两份原始 ZIP 放在仓库根目录并核对发布摘要。检查器在 build 下用独立临时目录运行，无下载。

```sh
python3 -I -B -S tools/room_trial.py rove-room-sdk-1.0.0-preview.1.zip rove-room-sdk-1.0.0-preview.2.zip
```

## 5. 故障排查与卸载

- compile_profile 表示应检查当前目录、程序名和编译结果。缺 g++ 或 Python 时先安装对应平台的官方工具链。
- archive_mismatch、摘要错误或 stopped 时保留原档，检查版本、会话与另存的摘要。取消前缀不能恢复。未知回执保持未知。
- 关闭程序，将数据和摘要备份到包目录外。仅移除专用解压目录与自行编译的 profile。无需全局卸载、清理自启项或更改 ROS。
