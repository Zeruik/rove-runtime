# room/1 · Local temperature and humidity / 温湿度开发者入口

Local source candidate for one trusted C++ process and one Python client. No sensor, remote connection, prediction, package manager or service required. The API label describes this example only. The header's alpha.6 version does not indicate a release.

## 1 · Build and query / 编译与查询

From a clean source checkout with C++17 and Python 3.10+, or add these six files preserving their paths in a fresh Observation SDK Preview 2 extraction. Do not overwrite an installed executable.

[header](../include/rove/room_profile.hpp) · [producer](../examples/room_profile.cpp) · [client](../examples/room_profile.py) · [events](../examples/room_changes.py) · [history](../examples/room_ledger.py) · [CLI](../examples/room_cli.py)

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

query reads the defaults of its own fresh node. Each run has a new session. For the actual settings used by a run see its snapshots, taken after configuration and during pause. The process closes before the result is returned. To issue individual requests use [RNP1](ROOM-PROFILE.md) with PAIR instead of STEP and [RPE1 STATE](ROOM-CHANGES.md) on the same pipe.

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

Use session and history.pin from the completed history run. Store the digest separately if it must serve as a comparison point. Plain runs skip WATCH and disk history. --events returns the live changes collected during the session. --history includes events and an optional [RPJ1](ROOM-LEDGER.md) journal and RN1 archive in build/profile-history/SESSION. An unchanged pair is skipped. The node retains its bounded eight-entry memory ring in all modes.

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

## 4 · Local acceptance / 本地验收

[Tests](../tests/room_cli.py) · [observations](../evidence/room-cli.jsonl) · [source inventory](../evidence/room-cli.cdx.json). Run python3 -I -B -S tests/room_cli.py with the [pinned ZIP](ROOM-PROFILE.md) cached locally. One launch per mode per OS for the comparison in section 1. All outputs contain the same 12 observations and two late records.

|Mode|Retained file bytes|CLI stdout Windows / WSL B|Wall Windows / WSL ms|
|---|---:|---:|---:|
|Plain|0|2558 / 2557|450.7 / 587.6|
|Events|0|2668 / 2667|466.3 / 387.5|
|History|7466|2763 / 2762|598.2 / 737.0|

History includes 517 B of RN1 data and 6,949 B additional evidence. Earlier temperature-only RPJ1 measured 7,216 B including 297 B of RN1 under a different sequence. Neither payload totals nor single-run times include a comparison of network traffic. Elapsed times include interpreter and child startup, with no speed claim.

实际 Windows 和 WSL 独立解包、编译、运行。旧 Preview 2 读取 12 条双类型归档，旧生产者的 9 条归档摘要保持一致。另将 834792b 阶段两份温度历史的副本交给两端新检查器，修订 13 和 9 各六轮，原内容未变。取消三轮的六条记录与完整六轮温度旧档按轮次区分。共同回退、断电和 ROS 2 服务或多客户端互通未验。后续托管复验见下节。性能分支暂停，原 WSL 超时仍未归因。


## 5 · Independent hosted native checks / 独立托管验收

[Run 52467177369](https://github.com/Zeruik/rove-runtime/actions/runs/52467177369) · [Windows 2025](https://github.com/Zeruik/rove-runtime/actions/runs/52467177369/job/162309907778) · [Ubuntu 24.04](https://github.com/Zeruik/rove-runtime/actions/runs/52467177369/job/162309907410) · [sanitized results](../evidence/room-cli-hosted.jsonl).

Attempt 1 passed. Workflow head 41ee15b20e85014ee009b279251e06be2f159689 checked out **7b6a8dab00571a9bbe56b6436775bd4867b7bbc1** separately and asserted its full SHA on both runners. The [driver](../tests/room_hosted.py) checked the candidate manifest, license notices and overlay SBOM file digests, reproduced the pinned Preview 2 source ZIP, installed the overlay into a fresh directory containing a space, compiled with g++, ran the original example, room/1 CLI and guide snippet and checked the original extracted files again. These are hosted native results, separate from the laptop measurements in section 4.

|Runner|Python|Plain / events / history wall ms, one invocation each|File payload B|
|---|---|---|---|
|Windows 2025|3.12.10|231.81 / 232.51 / 258.62|0 / 0 / 7466|
|Ubuntu 24.04|3.12.3|80.45 / 79.99 / 97.33|0 / 0 / 7466|

两端各读取 12 条，其中 2 条过期。取消三轮的记录拒绝完整恢复，完整配置以 20 / 8 在新会话启动。旧包及原九条归档摘要与本地一致。仅运行 room_cli_only 选项，未运行整套运行时、ROS 或性能作业。单次耗时不支持性能结论。以上验证的是指定源码覆盖层，尚未形成独立发布压缩包，未进行最终标签、自动归档或匿名附件回下载验收。未发版。
