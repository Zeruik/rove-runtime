# Python archive handoff · Python 离线交接

Source SDK for Python 3.10+ using the standard library. Tested on Windows
3.12.10 and WSL Linux 3.12.3. No installation, ROS, hardware, live display
or prediction required. The old alpha.5 binary supplies the C++ writer.
The Python reader is new source and is absent from that package.

## Run / 运行

From the project root pass the trusted, extracted alpha.5 rove-notify path
to the fixture generator. Use a new directory. On Windows substitute
`python` and the path to `rove-notify.exe`. Binary stdout goes directly
to Python, avoiding text conversions.

```sh
python3 -I -B tests/handoff.py ./bin/rove-notify build/room-demo
python3 -I -B tools/rove_reader.py build/room-demo/room.rvr
python3 -I -B tools/rove_reader.py build/room-demo/room.rvr --events build/room-demo/hold.rdn --display build/room-demo/room.rvf --generation 1 --at-ns 808000000
python3 -I -B tests/handoff_peer.py build/room-demo
```

In an application put [rove_reader.py](../tools/rove_reader.py) next to
your script. Read trusted, bounded local byte strings. Keep archive
processing independent of the optional subscription.

```python
from pathlib import Path
from rove_reader import recording, replay

folder = Path("build/room-demo")
archive = (folder / "room.rvr").read_bytes()
observations = recording(archive)
print(len(observations), observations[-1].celsius)  # 20, 23.0
try:
    timeline = replay(archive, (folder / "hold.rdn").read_bytes(),
                      (folder / "room.rvf").read_bytes(), generation=1)
except ValueError as error:
    print("Display unavailable", error)
else:
    print(timeline.at(808_000_000))   # available, measurement 8, no hint
    print(timeline.at(1_908_000_000)) # cancelled, None, None
```

To inspect optional hints use velocity.rdn and explicitly set
`allow_hints=True` or `--allow-hints`. At 800 ms the measured display
copy is #6 (20.75 °C), the separate hint from #7 is 21 °C. At 808 ms
correction +2 °C settles the hint. Only the independent notice and matching
copy #8 supply the new reading of 23 °C. An invalidation also ends a hint.
In the SDK, events and copies contain the complete historical transcript.
Use `at(ns)` for a snapshot. It processes all equal-time events in order.
Times refer to simulation history. No live clock, readiness or real-time
guarantee can be inferred.

## Contract / 边界

- RVR1 accepts 1–100,000 contiguous temperature frames with nondecreasing
  capture times. No prefix on failure. The archive remains independently
  readable after a notification error. Use `ordinary(archive, display)`
  only with separately authorized ordinary copies. No notice authorizes fallback.
- The paired [RDN1](RFC-004.md) profile requires field 0, an explicitly
  expected generation and a local byte ceiling (936 by default, maximum
  7,200,000). One complete stream including close. Each notice needs a
  byte-identical original RVF1 frame in order. Unknown versions, wrong CRC,
  truncation, extra data, invalid settlement or mixed generation fail the join.
  CLI errors exit 2 with no partial JSON. Use regular local files.
- Joining adds checks unavailable to the standalone stream. Capture must be
  in the subscription window. A 95 ms freshness budget cannot cover a hint
  issued at 208 ms for 300 ms using a 200 ms sample. The residual must equal
  the next archived temperature minus the estimate. Matching bytes cannot
  prove common provenance, receipt time or authorization. CRC is not authentication.
- Measurement age includes the freshness endpoint. Hint and lease expiry
  exclude it. A missing notice cannot be filled by the archive. An empty
  or cancelled stream cannot authorize a fallback. The SDK performs a bounded
  offline join and uses a linear scan per query.

## Measured handoff / 实测交接

[Raw measurements, hashes and cross-reads](../evidence/handoff.json).
Both native writers were extracted from checksum-checked alpha.5 packages.
Seven fixture files matched byte for byte. Each Python interpreter consumed
the other OS's files. Processes regenerate the same deterministic simulation
for each binary output mode. These are application payload costs for one
logical transfer, excluding tool startup, file metadata and OS framing.

|Mode|RVR1 B|RDN1 B|RVF1 copies × 48 B|Total B|
|---|---:|---:|---:|---:|
|Archive only|976|0|0|976|
|Ordinary|976|0|18|1840|
|Hold|976|576|6|1840|
|Velocity|976|864|6|2128|
|Decline|976|144|0|1120|
|Decline + explicit ordinary fallback|976|144|18|1984|

Ordinary uses the same separately authorized copy bytes as the fallback,
without charging a refused subscription. Decline supplies no display service.
At the original capture +8 ms ticks with 350 ms maximum age and 0.25 °C
maximum error, ordinary, hold and velocity each qualified on steps 1–18.
All were unavailable on step 19 after same-time cancellation (18/19).
Decline qualified on 0/19. Ordinary uses the fixture's explicit local
visibility and cancellation schedule. Its RVF1 bytes do not encode either.
The [earlier 19/19](NOTIFY.md) samples before cancellation remain unchanged.
Archive #20 is preserved. No net byte benefit.

Each host rejected the 34 existing malformed streams plus paired counterexamples.
One decode per mode and a separate traced Python allocation sample are
recorded for context only. Windows process CPU deltas rounded to zero.
No throughput, latency ranking, process RSS or network comparison follows.
The unchanged D6 diagnostic still fails strict retirement. Alpha.6 remains held.

中文说明：按上方命令生成纯合成室温样例。普通读取只需要档案。配对读取必须另给
通知、显示副本、预期代号与查询时刻。预测默认关闭，提示、纠错和失效不会生成测量。
过期或撤权返回空值，损坏时拒绝整条可选流，原档案仍可单独读取。低预算拒绝与显式
回退的控制字节完全相同，不能据此推断回退授权。第 19 步先处理再撤权，本查询在同一
时刻所有事件完成后取样，故为 18/19，保留原先撤权前 19/19 的证据。保持策略与普通
路径同为 1840 字节，恒速提示增加 288 字节。仅测软件离线交接，不代表实时显示或硬件支持。
