# Rove Room SDK 1.0.0-preview.1 · room/1

TechABJ · zeruik@qq.com · MIT · unsigned source / 未签名源码

Verify the ZIP against the published SHA-256 before extraction. Extract into a new writable folder, open it in a terminal and run the commands below. Use Python 3.10+ and g++ with C++17. No global installation. To upgrade or roll back, use separate folders and keep original history and independent pins. To uninstall, first preserve build/profile-history and pins, then remove only your extracted kit and locally compiled profile.

下载独立的 rove-room-sdk-1.0.0-preview.1.zip，核对 SHA-256 后解压到全新可写目录，在该目录使用已有 Python 3.10+ 和 g++。Windows 用 Get-FileHash，Linux 用 sha256sum。升级与回退请分目录保留各版本、原始历史和独立摘要。卸载前先保留 build/profile-history 及摘要，只清理自己的解压目录和编译产物。仓库自动归档另含研究代码。

One trusted local C++ child and one Python reader simulate indoor conditions. Prediction is off. No device, remote service, runtime release or D6 display. ROS 2 parameter interoperability has not been tested. Shared headers retain development version identifiers. Preview 2 remains independent.

仅限本机单客户端合成温湿度。预测关闭，无设备和远程服务，不含 D6 显示实验，未验证 ROS 2 参数服务互操作。共享头文件保留开发版本号，运行时 alpha.6 仍未发布。旧 Preview 2 可独立使用。

## 1 · Build and query / 编译与查询

Windows PowerShell with MinGW

```powershell
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile.exe
py -3 -I -B -S examples/room_cli.py query
py -3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

Linux

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_cli.py query
python3 -I -B -S examples/room_cli.py run --period 10 --age 9 --change 20 8
```

query reads the defaults of its own fresh node. Each run has a new session. For the actual settings used by a run see its snapshots, taken after configuration and during pause. The process closes before the result is returned.

周期范围 8–60000 ms，年龄上限 1–60000 ms。命令行默认 10 / 8，节点初始值 100 / 8。上例在第二轮后暂停，改成 20 / 8 再继续。采集时刻依次为 10、20、40、60、80、100 ms。每轮温度和相对湿度各一条，单位为 mC 与 m%RH，分别除以 1000 得到 °C 和百分数。第四轮滞后恰好 8 ms，两条均标 late 并保留。模拟可见时间不代表主机时延。

## 2 · Subscribe or archive / 选择成本

Use py -3 instead of python3 on Windows. Each line starts a separate simulation, except read-only inspect.

```sh
python3 -I -B -S examples/room_cli.py run --events --change 20 8
python3 -I -B -S examples/room_cli.py run --history --change 20 8
python3 -I -B -S examples/room_cli.py inspect SESSION --pin DIGEST
python3 -I -B -S examples/room_cli.py restore SESSION --pin DIGEST
python3 -I -B -S examples/room_cli.py run --history --cancel-after 3
```

Use session and history.pin from the completed history run. Store the digest separately if it must serve as a comparison point. Plain runs skip WATCH and disk history. --events returns the live changes collected during the session. --history includes events and an optional RPJ1 journal and RN1 archive in build/profile-history/SESSION. An unchanged pair is skipped. The node retains its bounded eight-entry memory ring in all modes.

inspect 只读旧档。restore 必须提供匹配的摘要，只取旧配置并启动全新六轮，不续接历史或补写回执。若需记录新会话，再显式加 --history。旧温度档可读，恢复配置后新运行使用双类型。STEP 与 PAIR 不得中途互换。配对表示同一模拟采集时刻，不提供跨主题事务交付保证。

--cancel-after 1 through 5 closes between ticks. A cancelled run returns status cancelled. Its sealed archive reports closed_prefix, and restore refuses it. A missing seal or interrupted reply is unknown. Never reissue an uncertain STEP or PAIR. Commands return one JSON document on normal close. Invalid settings, unverified replies or bad history exit 2 with stopped, reason and retry=false. CLI syntax errors use argparse stderr. A forced interruption is not a clean cancellation.

## 3 · Python SDK / Python 调用

From a Python program at the kit root

```python
import asyncio
from examples.room_cli import observe, query

async def main():
    print((await query())["snapshot"]["state"])
    result = await observe(10, 9, change=(20, 8), events=True)
    for event in result["samples"]:
        print(event["seq"], event["value"], event["unit"], event["event"])

asyncio.run(main())
```

observe accepts history=True and cancel_after=3. inspect(session, pin) is synchronous. await restore(session, pin, history=True) creates a new verified record. Use a separate trusted copy, with no extra client writing to the same pipe. No path or executable selectors.

## 4 · Check a clean installation / 验收

After compilation, before creating any history, run python3 -I -B -S tests/room_cli.py verify (Windows uses py -3). This writes test history in the kit. Use a new extraction for another check. Expect 12 samples including two late, two parameter changes and refusal to restore cancelled history. These are simulated timestamps. Verify SHA256SUMS and SBOM.cdx.json against the original files.

编译后在尚无历史的新解压目录运行上述验收，测试将生成本地示例记录。普通和事件模式不落盘。历史模式实测保留 7466 字节，其中 517 字节为 RN1，另有 6949 字节证据。模拟时标不能作为真实性能。query 查询新节点，--events 读取本会话变化。用历史输出中的 session 和 history.pin 替换 SESSION 和 DIGEST。取消后只读已封存前缀。中断结果未知，不自动重试。独立保存摘要，不保证同盘共同回退或断电恢复。

Plain and events retain zero file bytes. The tested history example retains 7466 bytes including 517 RN1 bytes. No speed, power-loss or joint rollback guarantee.
