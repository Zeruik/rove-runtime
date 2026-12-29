# RCT1 · Synthetic room time evidence / 观测时间证据

## Fixed comparison before execution

Use the same pinned 389-byte RN1 room archive, nine records, one trusted replay owner, per-kind sequence, no device or network. Compare plain replay, evidence without hints and explicit display-only hold hints. No evidence or hints by default. Require identical raw replay in all modes. Include the complete original plus opt-in side file and separate write/read totals. Five alternating local repetitions in each environment. Report process CPU and elapsed time including validation and readback. No network, storage durability or speed claim.

Map source sim_ns to reader simulation by +2 ms with ±0.2 ms uncertainty over [0,60 ms). Reader availability is a separate scripted event 0.25 ms after nominal mapped source visibility. Decide at scheduled capture +2 ms in reader-relative time, with exclusive 8 ms maximum source age. Target the next scheduled same-kind capture (10/20 ms cadence) with the current observation held constant, expiry 2 ms beyond nominal target. No hints beyond the fixed schedule. Record correction only after next visibility, even when too late for display. Report coverage over all seven transitions, including unavailable ones. Withhold the second temperature processing acknowledgement and cancel second humidity before admission. Never infer acknowledgement from availability or retry an unknown.

Reject missing, untrusted, stale or mismatched maps, ambiguous visibility and age boundaries, cancelled and unknown visibility, generation changes and clock rollback. Compare ignoring uncertainty at a 1 ns boundary. Keep actual host observation timestamps independent of both simulated clocks. Retain D6 failures and previous releases.

## Replay contract / 重放契约

[Implementation](../tools/room_time.py) · [fixed comparison](../tests/room_time.py) · [second reader](../tests/room_time_reader.py) · [30 measurements transcribed from stdout](../evidence/room-time.jsonl).

Run from the source root with Python 3.10+ and an existing build directory. Use `python -I -B -S tests/room_time.py` then `python -I -B -S tests/room_time_reader.py`. No dependency installation. In Python, `rows, side = replay(raw, session, scope)` takes the pinned RN1 bytes and two distinct 32-character lowercase hex IDs. Pass `evidence=True` to add a sidecar, then also `hints=True` to opt into the synthetic display experiment. The second reader checks that specific hinted fixture only.

* Source recording, replay, publisher 1, generation 1, type, sequence and the RN1 digest travel in each ROE1 packet. Trusted lab only. The owner must supply the correct session and fresh scope. No authentication or durable anti-replay.
* Capture and original visibility are independent simulated ticks. For a source tick t use [t + offset − error, t + offset + error]. Reader simulation uses the same ns unit with a distinct origin. Trust and the bound are supplied assumptions, never measured synchronization. The decision occurs at t + 4 ms on that reader clock. Require mapped latest visibility ≤ reader availability ≤ issue and issue < earliest mapped capture + 8 ms. No extrapolation across map epochs. A clock rollback latches failure. The map must also cover the target. No mapping from simulation to host or to another project.
* The final report contains retrospective packets and eventual visibility. Do not feed this report as a live stream. At issue the simulated reader lacks temperature 4. Only later is its reader availability known at 40.25 ms. The original source visibility of 38 ms already reaches the exclusive age limit. The raw archive and ordinary history interface stay independent.
* Relative host ticks measure actual Python packet decoding completion and acknowledgement of local classification only. They cannot establish the original subscriber's visibility, rendering, external processing or a common clock across runs. Temperature 2 lacks that acknowledgement. Humidity 2 is cancelled. Neither is retried. No independent witness. Lookup expiry and revocation are software checks, with no D6 screen guarantee.
* A hint previews the next scheduled value. Its model confidence is unknown. The clock bound is not a confidence interval for a predicted value. Settlement belongs to the historical report and cannot update the authoritative recording. The diagnostic is limited to the scripted cadence, one owner and ordered replay. No autonomous scheduling or ROS extension.

## Findings / 结果

All modes returned 9/9 rows through the ordinary reader. Evidence classified seven eligible, one cancelled and one unknown at issue. Four of the five hints were temperature holds with later residual +100 m°C each, including one resolved after expiry. The only humidity hint has unknown residual following cancellation. Three of seven scheduled transitions had a result before expiry. No accuracy advantage over simple hold is established. At 3,199,999 ns a reader timestamp one ns below the visibility upper bound cannot establish ordering. At 9,800,000 ns the age bound blocks a hint which a zero-error assumption would allow. The independent hinted-fixture consumer rejected eight mutations on both platforms. A first harness error took the length of a generator and was corrected before measurement.

| Environment | Mode | Stored B | Logical read + write B | Wall ms | Process CPU ms |
|---|---|---:|---:|---:|---:|
| Windows | 0 ordinary | 389 | 1167 | 1.871 | unresolved |
| Windows | 1 evidence | 4937 | 10263 | 12.269 | unresolved |
| Windows | 2 evidence + hints | 5805 | 11999 | 12.977 | unresolved |
| WSL | 0 ordinary | 389 | 1167 | 26.945 | 1.389 |
| WSL | 1 evidence | 4936 | 10261 | 72.739 | 2.167 |
| WSL | 2 evidence + hints | 5805 | 11999 | 33.588 | 2.033 |

Five-run medians. Each run writes the archive, reads it for replay and reads it again independently. The sidecar is written and read once. Decimal host ticks vary in length. Includes in-process validation, file sizes and readback, excludes process startup, folder setup/cleanup, separate mutation test, physical persistence and wire overhead. Windows process CPU mostly read zero with one 15.625 ms step. WSL used Ubuntu-demo on the shared working drive with an existing configuration warning after the Ubuntu-24.04 disk could not mount. No environment changes. High variability and small samples preclude ranking modes by speed. No native Linux hardware claim.

普通、附证据、附证据及提示三组均完整回读 9 条。模拟采集、源可见、读端可见与主机处理确认分开记录。提示覆盖 5/7，只有 3/7 在提示失效前获得可核对结果。温度第 4 条事后证实过期，湿度第 2 条撤销，温度第 2 条没有处理确认。不猜测未知结果，不自动重提。证据明显增加存储和读写成本。该实验不涉及外部设备或其他项目，默认关闭，原显示失败和版本边界保留。
