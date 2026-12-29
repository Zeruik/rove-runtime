# D6 · Supervisor loss and display authority

Pre-registration. Reuse D5 Linux ordinary / owner first recorded software
surface paints as a deterministic diagnostic replay. Preserve the capture
stamps, sequences, values, and first invalid nanosecond (capture + 45000001).
Keep all 47 paints in the denominator. D5's 76 archived, 76 fast and 50 slow
are provenance only. No new sensor data or new pub/sub benchmark.

On Windows and WSL, compare a remote-only surface and a receiver with local
expiry. Run once per policy for healthy, 160 ms supervisor pause, abrupt exit,
clock rollback, forward jump, clock uncertainty, and explicit revocation.
Use a single-threaded child supervisor and an independent parent latch with
a raw observer. Both receive the same trace. First two paints trigger faults.
Reopen all cases on a fresh process and generation at 300 ms, without extending
any deadline. Reject old generation, retained pre-restart capture and history.
Skip superseded inputs rather than playing them as new observations.

Bracket writes and reads. Record actual observed stale and empty states during
the pause separately from unknown authority. Report all retirements, worst
overshoot, available topic-time and unknown intervals. Count IPC and refusals.
Strict retirement must finish by the original deadline. Missing samples are
unknown, never evidence of a clear. No release on incomplete or late outcomes.
No physical output assurance. No change to D4, D5 or default behavior.

## D6 findings · release held / 暂缓发布

[Original plan, harness and evidence](https://github.com/Zeruik/rove-runtime/tree/3c65b47)
are frozen. Windows supplied 14 complete rows. The interrupted WSL run
supplied three, followed by the eleven missing combinations only. The old
process exit status is unavailable. Reconcile the files without rerunning:

```sh
python -I -B tests/supervision_ledger.py
python -I -B tests/supervision_repair.py
```

One run per cell. Each line below aggregates seven cases × 47 inputs.
A retirement is a removal or a replacement whose completion exceeds the
deadline. Ordinary fresh-to-fresh replacements are excluded. Each row had
ten early removals on interruption (two per exit, backward, forward,
uncertain and revoke case). None were successful expiry timers. All other
retirements began late, with zero ambiguous durations. Peak lateness uses
the end of the write bracket. IPC counts both generations including clock
sync and control, excluding OS framing. No archive was retransmitted.

|Host / policy|Paints / 329|Early / all retirements|Late|Peak ms|Pause stale / blank topic reads|IPC B|
|---|---:|---:|---:|---:|---:|---:|
|Windows owner|289|10/109|99|124.291|16 / 0|15794|
|Windows deadline|291|10/110|100|6.101|2 / 14|15863|
|WSL owner|291|10/110|100|115.750|108 / 0|15238|
|WSL deadline|291|10/110|100|0.334|0 / 108|15238|

Software latch occupancy in topic-ms per 18,200 (two topics × 1,300 ms ×
seven). Count from write completion until the next write begins. In-age
time ends at the earlier of local authority loss or first invalid ns.
It includes superseded frames and cannot prove the supervisor was alive.
Residual means still in age but after loss was detected. Brackets remain
unclassified. The last columns use elapsed ms, independent of occupancy.

|Host / policy|In age with grant|Expired|Blank|Residual|Brackets|Unknown ms|Revoked ms|Max read gap ms|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Windows owner|7447.125|371.317|10381.245|0.167|0.146|1035.098|604.154|25.827|
|Windows deadline|7402.547|100.353|10696.695|0.241|0.163|1030.913|606.583|28.507|
|WSL owner|7526.719|253.511|10419.533|0.115|0.121|1037.173|612.370|2.833|
|WSL deadline|7523.973|16.881|10658.826|0.112|0.208|1037.456|612.568|2.764|

Pause reads count only raw snapshots fully inside the sleep after both
initial deadlines. Offset margins from eight exchanges per endpoint were
below 0.053 ms, assuming the offset stays within the endpoint envelope.
The crashed generation lacks a closing exchange. No continuous drift
bound or physical screen observation. Exit code 7 was injected. Unknown
starts on EOF or clock fault receipt, not at the unobserved time of death.
The mapped clock tests injected ±100 ms shift or ±75 ms uncertainty without
changing OS time. Revocation and normal closure are recorded separately
from unknown. Silence alone does not cancel a grant. All 28 trials reopened
on a prestarted second process at or after 300 ms and rejected three local
probes each (old generation, retained capture, history). No new observation
was produced by reauthorization.

### Failure and targeted repair / 恢复缺陷与复验

The initial implementation violated the preregistered skip rule. Temperature
9 was ready at 200.270670 ms before all four resumptions. Windows owner
still painted 8, the other three painted 7 and 8. All seven writes count
as failures despite being within age. The repair checks for a newer due
input per topic at dispatch and again at admission using this **known replay
schedule**. This is a diagnostic fixture with no live network guarantee.
The grant also tracks monotonic reference and interval endpoints across
mapping checks, retains the upper bound for reopening and reports a frame
admission transition to unknown. No such admission transition occurred in
the original files. The old implementation accepted (99,99,99) after
opening at 100 and permitted reopening at 150 after validating 200.

[Separate repair rows](../evidence/d6-repair.jsonl) in table order.
Only the four failed pause paths were exercised again with changed code.
Each painted 42/47 and resumed temperature 1 → 9. All 68 retirements
were late. No earlier result is replaced.

|Host / policy|Peak late ms|Pause stale / blank reads|In-age topic-ms|IPC B|
|---|---:|---:|---:|---:|
|Windows owner|117.857|14 / 0|1138.847|2326|
|Windows deadline|14.559|0 / 14|1134.371|2326|
|WSL owner|115.746|110 / 0|1153.319|2232|
|WSL deadline|0.245|0 / 108|1154.320|2232|

For a new local synthetic run use `python -I -B tools/supervision.py pause --policy deadline`.
The optional `--live` flag on the repair test runs two local synthetic
process trials. It never connects to a device.

原 28 组完整保留。接收端自行到期可以缩短过期残留，但 Windows 暂停期间仍有两次读到过期值。
WSL 没有采到过期值，写入时间仍表明迟到。异常退出从管道断开被发现时开始计未知，
不能倒推实际退出或清屏时间。主动撤销与未知分开计时。28 组均使用预热的第二进程，
84 次本地旧代、旧采集或历史探针均拒绝。四组暂停原有 7 次重绘过时输入，修复后
按已到达的夹具时刻仅取同主题最新值，四组均恢复到温度 9，但严格清除仍为 0/68。
已知回放时间表无法代表任意在线流。下一步应使用接收端实际已到达的批次和独立序号水位，
验证网络未知后续输入的情况。本试验仅为软件诊断，不保证物理画面或硬实时。
普通发布订阅未变，预测默认关闭。D4、D5 和此次失败均保留，alpha.6 不发布。
