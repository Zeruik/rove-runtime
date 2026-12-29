# Independent room checks / 双来源应用与旧节点复验

[能力差异矩阵](PARITY-GATES.md) · [双语演示](ROOM-APP.md) · [实际报告](../evidence/room-app.txt)

Use a clean trusted checkout containing this guide. The application was tested at 4c625f8. The later 45bc79b changed only status documentation and the manifest, and ran the ROS regression. This guide adds no runtime code. Use the existing g++ C++17 toolchain and Python 3.10+ with sqlite3. No local ROS installation, network service, device or package download is required for sections 1–3.

## 1 · Repeat the local checks / 独立目录验收

在仓库根目录运行。脚本在 build 下的临时目录解包经过校验的旧 Room SDK，另加开发中的五个示例文件，独立编译并启动真实进程。缺少缓存时从仓库本身重建固定 ZIP。原始预览不包含这些新接口。

|Check / 检查|Windows PowerShell|Linux 或 WSL|
|---|---|---|
|[Integrated two-room report](../tests/room_app.py)|`py -3 -I -B -S tests/room_app.py`|`python3 -I -B -S tests/room_app.py`|
|[Owned exits and old handles](../tests/room_directory.py)|`py -3 -I -B -S tests/room_directory.py`|`python3 -I -B -S tests/room_directory.py`|
|[Service timeout and restart](../tests/room_stats.py)|`py -3 -I -B -S tests/room_stats.py`|`python3 -I -B -S tests/room_stats.py`|
|[Interrupted segmented jobs](../tests/room_job.py)|`py -3 -I -B -S tests/room_job.py`|`python3 -I -B -S tests/room_job.py`|

Run the integrated check first. The other rows are targeted follow-ups with different fixtures. Compare with [app](../evidence/room-app.jsonl), [directory](../evidence/room-directory.jsonl), [service](../evidence/room-stats.jsonl) and [job](../evidence/room-job.jsonl) separately. Do not add their row counts or file sizes.

- 普通模式共 24 条，无额外历史或任务库。仅服务模式不创建任务库。两份原始记录相同，A、B 使用严格小于 1、9 ms 的期限，分别有 12、0 条迟到。A 归档注销后 A 显示 dependency_unknown，B 仍能独立查询 123000 mC 的总和。
- The app deliberately lets one 1 ms request expire. The separate service test holds a computed response until the caller times out. Only the latter demonstrates an unknown client outcome. Do not infer a second execution or retry.
- 目录验收会终止自己启动的合成子进程。退出状态为 unknown，新会话拒绝旧句柄。目录是本机应用声明的依赖关系。五秒租约不能即时识别卡死。任务测试在写事务之外中断，不能推断断电行为。

## 2 · Reopen the same history / 旧资料只读复核

To keep an example for inspection, follow [the application guide](ROOM-APP.md) once with --history --jobs in a new extraction. Preserve both session IDs and pins from stderr. For existing records skip generation. Stop writers before changing OS. Work from the kit root. Use py -3 on Windows. Replace the uppercase labels with values from the local report, never the service ID or a public placeholder.

```sh
python3 -I -B -S examples/room_flow.py inspect SESSION_A --pin PIN_A
python3 -I -B -S examples/room_flow.py status SESSION_A PIN_A 1
python3 -I -B -S examples/room_flow.py status SESSION_B PIN_B 1
python3 -I -B -S examples/room_flow.py status SESSION_A PIN_B 1
```

最后一行是刻意的反例，预期退出码 2、pin_mismatch、retry=false。正常 A 为 computed 且 done=6，B 为 cancelled 且 done=2，无结果。两者 receipt 均为 unknown。不得用新的 start、restore 或再次采集代替历史核验。若状态不确定，保留原文件并停止。

[同一份现存目录的复验记录](../evidence/room-reopen-review.jsonl) · The two OS readers operated sequentially. All 50 files in that particular extraction matched before and after each check. This count depends on the extraction. Only the nine-row ROS fixture in section 3 uses the older RNX1 history.

### Optional independent legacy reader / 使用原版读者复核

For a local rerun identical to this review, use an existing unmodified copy of the two named ZIPs, the clean application extraction at build/room-app-demo, and its original progress.txt containing only the synthetic run's stderr. Save the following as a temporary script under build and launch it from the checkout root with python3 -I -B -S. The checks require the recorded source overlay and pins. If either package is unavailable, skip this optional step and report it as unverified. Do not fetch substitute files or point it at personal data.

```python
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import json, subprocess, sys, tempfile
from importlib.util import spec_from_file_location, module_from_spec

kit = Path("build/room-app-demo").resolve()
old = Path("build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip")
base = Path("build/room-kit-1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip")
assert sha256(old.read_bytes()).hexdigest()=="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
assert sha256(base.read_bytes()).hexdigest()=="b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a"
with ZipFile(base) as z:
    assert all((kit/n).read_bytes()==z.read(n) for n in z.namelist())
for n in ("room_directory","room_stats","room_flow","room_job","room_app"):
    name="examples/"+n+".py"
    assert (kit/name).read_bytes()==Path(name).read_bytes()
def files():
    return {p:sha256(p.read_bytes()).digest() for p in kit.rglob("*") if p.is_file()}
before=files()
pairs=[l.split()[3:5] for l in (kit/"progress.txt").read_text().splitlines() if l.startswith("lookup ")]
assert len(pairs)==2 and pairs[0][0]!=pairs[1][0] and pairs[0][1]!=pairs[1][1]
def read_cli(*args,expected=0):
    p=subprocess.run([sys.executable,"-I","-B","-S","examples/room_flow.py",*args],
                     cwd=kit,capture_output=True,timeout=15)
    assert p.returncode==expected,p.returncode
    return json.loads(p.stdout)
with tempfile.TemporaryDirectory(dir="build") as folder:
    path=Path(folder)/"rove_node.py"
    with ZipFile(old) as z:
        path.write_bytes(z.read("rove_observation/rove_node.py"))
    spec=spec_from_file_location("old_reader",path)
    module=module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    raw=[]
    for i,(sid,pin) in enumerate(pairs):
        data=(kit/"build/profile-history"/sid/"room.rn1").read_bytes()
        raw.append(data)
        rows=list(module.history(data.splitlines(True)))
        assert len(rows)==12 and all(r["event"]=="history" for r in rows)
        assert [r["kind"] for r in rows]==[1,2]*6
        assert [r["seq"] for r in rows]==[n for n in range(1,7) for _ in range(2)]
        meta=read_cli("inspect",sid,"--pin",pin)
        assert meta["status"]=="complete" and meta["values"]==[10,(1,9)[i]]
        late=sum(r["visible"]-r["capture"]>=meta["values"][1]*1000000 for r in rows)
        assert late==(12,0)[i]
        result=read_cli("status",sid,pin,"1")
        assert result["outcome"]==("computed","cancelled")[i] and result["receipt"]=="unknown"
        assert ("result" in result)==(i==0) and result["done"]==(6,2)[i]
        if i==0:
            for k,name in enumerate(("temperature","humidity"),1):
                assert result["result"][name]["total"]==sum(r["value"] for r in rows if r["kind"]==k)
        bad=read_cli("status",sid,pairs[1-i][1],"1",expected=2)
        assert bad["reason"]=="pin_mismatch" and not bad["retry"]
        print(chr(65+i),len(data),len(rows),late,result["outcome"],result["receipt"],bad["reason"])
    assert raw[0]==raw[1] and files()==before
    print("unchanged",len(before),"files")
```

## 3 · Compare ROS summaries offline / 离线核对旧节点摘要

Run the following from the checkout root with assertions enabled. This compares recorded outcomes only. It cannot independently prove transport. Compare the [old job](https://github.com/Zeruik/rove-runtime/actions/runs/52453734703/job/162265800647) and [new job](https://github.com/Zeruik/rove-runtime/actions/runs/52472992147/job/162328919486) for the native callbacks.

```python
import json
from pathlib import Path

def cases(name):
    rows = [json.loads(s) for s in Path("evidence",name).read_text().splitlines()]
    assert len(rows)==3 and {r["distro"] for r in rows}=={"noetic","humble","jazzy"}
    return {r["distro"]:{k:v for k,v in r.items() if k not in ("run","job","revision")} for r in rows}

baseline = cases("room-nodes.jsonl")
current = cases("room-nodes-regression.jsonl")
assert current == baseline
for distro,r in current.items():
    assert r["forward"] == r["returned"] == [6,3]
    assert r["unknownVisibility"]==9 and r["disconnected"] and not r["retry"]
    print(distro, r["headerSequence"], r["shaFilesUnchanged"])
```

## 4 · Existing hosted native scope / 既有隔离回环

仅限项目授权维护者使用已有 [Isolated room history](../.github/workflows/room.yml)。先核对目标 SHA、固定官方镜像与 [原始测试约束](ROOM-NODES.md)。此次 main 为 45bc79b68089852e9005727b39725f51b9ca90e2，shared 和 overlap 均为 false。后续 main 若已变化，另记实际 SHA。不得以新运行冒充旧提交。无已授权环境时停在离线复核。

The existing job builds the pinned Preview 2 fixture, then runs the same isolated history exchange separately inside the official digest-pinned Noetic, Humble and Jazzy images. Each uses non-root, read-only inputs, loopback within network isolation and two test processes. Look for three RNX1 lines and a successful exit per step. Reject missing rows, changed files, false visibility or inferred processing. Historical delivery does not clear earlier gaps. Shared topics, custom carriers, services, actions, ROS graph discovery and performance are outside this run.
