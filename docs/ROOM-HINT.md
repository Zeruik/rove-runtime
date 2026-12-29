# RHA1 · Read-only observation hint review / 观测提示只读审计

**Use ordinary subscriptions.** The optional audit evaluates a past candidate without enabling it. No installed SDK or runtime changes. No model downloads, live clock, external input path, device, network or commands inside the interface.

**生产建议保持普通观测，默认关闭提示。** 以下入口只读取仓库中固定的合成温湿度对照证据。它不推送提示，不修改原始测量，不从可见性推断处理成功，也不会重试未知结果。

## Run / 本地使用

From a source checkout with Python 3.10+, run in the repository root. Windows can replace python3 with py -3 on both sides of the pipe. No third-party packages. The short summary is for people. Omit it for a single JSON line.

```text
python3 -I -B -S tools/room_hint.py --summary
python3 -I -B -S tools/room_hint.py --model hold-v1 --summary
python3 -I -B -S tools/room_hint.py --model hold-v1 --extra-bytes 2415 --max-mc 2100 --max-mrh 3100 --verified-pct 50 --summary
python3 -I -B -S tools/room_hint.py --model hold-v1 | python3 -I -B -S tests/room_hint_verify.py
python3 -I -B -S tests/room_hint_contract.py
```

`disabled` means no candidate requested. Historical checks remain visible. `abstain` means the request failed one or more checks. Both are valid reports with exit 0. Bad options, an unknown model or unreadable/unpinned evidence return exit 2 and no valid report. The independent verifier reads up to 32,769 bytes on stdin, rejects reports over 32,768 bytes, and exits nonzero on mismatch. A verified report means the stated budget and outcome agree with this fixture. It cannot prove who chose the budget. Compare the echoed values with your own policy. Never treat exit 0 as authorization.

默认输出 disabled。显式指定 hold-v1 输出 abstain，表示拒绝提示。管道核验成功只说明报告与固定证据一致。读者仍需核对报告中的预算是否符合自己的策略。证据缺失或版本不符时保留普通路径，禁止根据审计结果触发外部动作。

## Contract / 版本契约

[Python API](../tools/room_hint.py) · `audit(model="hold-v1", budget=Budget(extra_bytes=2048))` in tools.room_hint. The fixed [RCP1 results](../evidence/room-pair.jsonl) and [schedule](ROOM-PAIR-PLAN.md) together define this offline scope. Source digest pins the exact LF file. No new forecast experiment. Time fields are reconstructed from the fixed schedule, not measured on a host. The audit separates three things.

1. **Before issue.** The source key is (pinned source digest, case, zero-based source row). A Window contains no target value, residual or future acknowledgement. Capture and source_visible are simulated source ns. Other times are simulated reader ns. Mapping adds 2,000,000 ns with ±200,000 ns uncertainty. Require an available map, known reader visibility no earlier than the latest mapped source visibility, visibility by issue, and age strictly below 8 ms against earliest mapped capture. Target is the nominal next sample in reader time. Its whole uncertainty interval must start after issue and finish before exclusive expiry at target +2 ms. Reject cancelled or ambiguous sources. A time_eligible entry only indicates the clock test passed. Do not count it as an issued hint. Window.check assumes the fixed owner and schedule, without dynamic clock calibration.
2. **After replay.** Historical candidate errors include cancelled or late targets using the offline oracle. Ordinary measurements are counted separately. The baseline last-visible-v1 independently reconstructs the source value from the fixed schedule and waveforms. Require identical available slots and strictly smaller absolute error sum for each unit. Never pool humidity with temperature. A verified comparison means a visible correction before expiry. Unknown processing remains unknown. The report has no execution or retry field that can be enabled. A new budget changes eligibility diagnostics only, never historical costs, denominators or outcomes.
3. **Admission.** Exact model, evidence and time domain are mandatory. Missing independent calibration of prediction intervals blocks review even if clock bounds are known. Zero verified cases always blocks that unit. Unknown model versions fail closed. Even a future clean assessment may only return review_only here. The ordinary channel stays selected.

| CLI budget | Default | Failure reason |
|---|---:|---|
| --extra-bytes | 2048 | extra_bytes when the largest paired storage increment exceeds the cap |
| --clock-ns | 200000 | clock_budget when the mapping half-width exceeds the cap |
| --max-mc | 250 | mC/error above 0.250 °C worst absolute error |
| --max-mrh | 500 | m%RH/error above 0.500 percentage points |
| --verified-pct | 100 | /coverage below the minimum across all scheduled slots per unit |

These illustrative review limits were selected after RCP1. They are neither learned nor preregistered quality guarantees. No budget can waive no_calibrated_interval or /no_gain. Integer values only, from 0 through 10⁹, percentage through 100. The cap covers historical extra application storage per case. It excludes the new audit report, memory, physical I/O and network.

## Decision and extension / 结论与扩展

| Historical unit | Issued / slots | Verified / slots | Worst | Absolute sum, candidate / baseline |
|---|---:|---:|---:|---:|
| m°C | 21/30 | 15/30 | 2100 | 5950 / 5950 |
| milli percentage points RH | 5/12 | 0/12 | 3100 | 3800 / 3800 |

Peak extra storage was 2415 B. The relaxed example still blocks on unknown calibration, both equal baselines and no timely humidity comparisons. The 28/42 timely ordinary observations and 20 unknown classifications across 54 rows have different denominators. All humidity errors are retrospective. This profile offers no demonstrated advantage.

New candidates require a reviewed versioned descriptor, fixed input provenance and clock assumptions, independent calibration with its bound and validity domain, a matched causal baseline and a fresh independent verifier. Register a distinct profile and evidence pin in source. Change schema for altered semantics or fields. RHA1 rejects unreviewed identifiers and loads no model code. No generic ingress or cross-owner identity assurance.

Windows and WSL Ubuntu-demo passed [contract tests](../tests/room_hint_contract.py) for the default, seven budgets, clock boundaries and 18 inconsistent reports. The [separate Python verifier](../tests/room_hint_verify.py) imports no Rove modules. Windows also verified WSL stdout. This is local source evidence only. No native Linux CI, ROS or desktop-host revalidation in this change. Existing D6 rejection and old releases stand.

下一项工作优先验证普通订阅在取消、重连与时钟代次变更时如何拒绝旧回执，同时保留历史可读性。新预测模型须单独提供校准和因果基线，不能通过降低预算要求替代证据。
