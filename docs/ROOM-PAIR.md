# RCP1 · Does a hold preview improve the observation path? / 普通观测与可选提示

**Keep ordinary RN1 replay.** The receiver obtained the same 28/42 target observations before expiry with or without previews. All 26 estimates equalled causal persistence. The optional channel adds a labelled preview and an audit trail. It did not improve the measured value, delivery, or processing acknowledgement.

[Fixed plan](ROOM-PAIR-PLAN.md) (Git blob 7820b5c79e6b9eb8a922a4edc418dbe78a2af14f) · [test](../tests/room_pair.py) · [paired rows](../evidence/room-pair.jsonl). Source lab only. Run from the source root with an existing build folder using `python -I -B -S tests/room_pair.py`. No installed runtime or ROS required. Six fixed scenarios, no parameter fitting or post-hoc budget. Windows and Ubuntu-demo under WSL produced identical JSON lines. An existing WSL configuration warning obscured the first line in the initial text extraction. Only that platform was recaptured to verify all six. These are deterministic cases, not independent statistical samples or native Linux timing results.

## Same receiver constraints / 同条件比较

The old RN1 reader verifies each archive to the end. Each pair uses identical raw bytes, map and scripted availability. The step and noise variants are separate synthetic RN1 files with new digests. They never pass through the original fixed archive pin as if they were the original. A test adapter feeds a single disclosed line to RCT1 Clock with a fixed local replay label. It does not implement ROE1 identity verification. The unmodified RCT1 replay independently reproduced the reference hint payloads.

A plain reader checks availability using direct interval arithmetic. A separate opt-in branch checks target delivery from the configured bounds and invokes the RCT1 hold rule on each eligible source. Both require a visible target and usable map strictly before the cutoff, known order and age below 8 ms. Exact map arrival at cutoff fails the strict test. There were no exact-cutoff target arrivals in the six main trials. The old measurement is stale by the next target's upper time bound and the new one has yet to appear there in all 42 slots. Only the optional **preview** can be shown at that point. The ordinary measured field stays unavailable until a valid observation arrives. Expiry lookup returns no preview. These are independent simulated lookups, without continuous display guarantees. Missing confirmation leaves processing unknown, including when the row was visible. No automatic retries.

| Scenario | Measured by cutoff, both /7 | Preview /7 | Abstain /7 | Corrected before expiry | Late history | Cancelled | Unresolved | Unknown classification /9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Reference | 5 | 5 | 2 | 3 | 1 | 1 | 0 | 2 |
| Step | 5 | 5 | 2 | 3 | 1 | 1 | 0 | 2 |
| Noise | 5 | 5 | 2 | 3 | 1 | 1 | 0 | 2 |
| Late map | 4 | 2 | 5 | 1 | 1 | 0 | 0 | 2 |
| Unknown time | 4 | 4 | 3 | 2 | 0 | 1 | 1 | 3 |
| No acknowledgement | 5 | 5 | 2 | 3 | 1 | 1 | 0 | 9 |
| Total | 28 | 26 | 16 | 15 | 5 | 5 | 1 | 20 |

All 54 original rows per arm remained independently readable. The five late settlements were expired at correction. Cancellation and unknown visibility have no timely correction. A correction here means a simulated value comparison only. The no-ack case still has three such comparisons and zero confirmed classifications. The ledger uses scripted acknowledgement flags, not host receipts. The archive oracle sees values that the reader may never see. It scores only after freezing each decision. The two cases with and without all acknowledgements produce identical estimates.

## Error and cost / 误差与代价

| Scenario | Offline temperature MAE °C (count) | Offline humidity MAE percentage points (count) | Ordinary / optional stored B | Ordinary / optional logical write + read B |
|---|---:|---:|---:|---:|
| Reference | 0.100 (4) | 0.100 (1) | 1709 / 4123 | 3418 / 8246 |
| Step | 0.600 (4) | 3.100 (1) | 1704 / 4119 | 3408 / 8238 |
| Noise | 0.5625 (4) | 0.400 (1) | 1705 / 4120 | 3410 / 8240 |
| Late map | 0.100 (2) | unavailable (0) | 1714 / 3646 | 3428 / 7292 |
| Unknown time | 0.100 (3) | 0.100 (1) | 1702 / 3773 | 3404 / 7546 |
| No acknowledgement | 0.100 (4) | 0.100 (1) | 1708 / 4122 | 3416 / 8244 |

Every issued humidity preview targeted the cancelled second humidity measurement. Its errors are offline only, with **zero** timely humidity checks. Temperature 2 produced the same 21.1 °C estimate before a 21.2 °C reference or 23.2 °C step. This 2.1 °C miss was corrected before expiry. Counting a timely correction does not make the preview accurate. All matched shadow errors equal the hold errors. Ordinary mode generates no prediction and has no prediction MAE.

Each file was written and read back once. JSONL stored sizes are [raw 389 B, scenario, receiver ledger, extra trail]. The ordinary comparator includes the same research ledger. Plain SDK use need not store that ledger. The extra trail includes issued and refused decisions plus settlement metadata. Comparison output, filesystem allocation, CPU and network are outside this file accounting. Different encoding and no host stamps make these costs distinct from [RCT1](ROOM-TIME.md). No savings or throughput inference.

**推荐继续默认普通观测。** 42 个目标中两组各有 28 个按时可见，额外提示 26 条，16 次放弃。15 条在期限前可校正，5 条只能历史核对，5 条取消，1 条可见时间未知。所有湿度提示都无法在读端及时核对。误差与保持最近可用值完全相同。额外证据仅供可选诊断，不覆盖实测，不代表真实时钟校准、设备控制或屏幕清空。D6 失败及旧 SDK、ROS 接口不变。
