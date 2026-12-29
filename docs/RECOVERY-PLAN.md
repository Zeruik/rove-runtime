# N6 · Slow consumer recovery preregistration / 慢端恢复预注册

Base 7df1b97. Scope is a headless local SDK experiment, on synthetic indoor data only. Retain [N4](CONTINUOUS.md), [N5](TIMER.md) and all prior failures. No device, control, production ABI or release change.

## Three policies, one workload

Use the N5 ordinary trace, two independent readers and the same unmodified upstream recorder. All modes request the N5 native producer wait. A timer fallback invalidates a timing comparison. All local grants are distinct per reader and close at 1950 ms. No hints, compression, archive lookups or retry. Each platform runs three rotations, one fresh process per mode. Windows runs ABC, BCA, CAB. Ubuntu under WSL runs BAC, ACB, CBA. Keep every launch, including misses. Do not trim, rerun for scores or pool platforms. This small functional comparison cannot establish speed superiority.

* A uses the existing latest-only mailbox. The evaluator may infer missing ticks, but a missing receipt never counts as an explanation.
* B keeps the latest measurement plus up to three overwritten RVF1 observations in order, dropping the oldest historical item. Report lost coverage explicitly.
* C keeps the latest measurement plus one pair of original RVF1 observations around an adjacent ≥1°C jump. If a newer jump displaces evidence, report the loss. No jump inference across a source gap. B and C require an explicit history grant. A new bounded local receipt records the missed decision range independently of retained history. No historical item may become the current reading.

## Frozen gates

Generate exactly 20 measurements every 100 ms (20+i/8°C for i ≤7, then 23°C, variance 0.04). Do not dispatch before +8 ms. Both readers miss input #5. The stressed reader alone sleeps after #6 until 1160 ms, then loses input #13–16. All arms charge 976 B RVR1 (N5 SHA-256), 864 B fast and 672 B slow RVF1 ingress including overwritten sends. Separately charge every emitted diagnostic record at its actual fixed local size and every supplemental history frame at 48 B even though already charged on ingress. Report capacity and mailbox size, maximum occupancy, app totals, CPU, peak memory and latency. Internal locks, test JSON and scheduler wakeups are outside the application count.

* Live gate unchanged. Each reader must qualify 19/19 slots, using a delivered sample no older than 350 ms and within 0.25°C at the +20 ms deadline. The #8 step requires #8 itself. Missing, unavailable or late callbacks fail. Record locked read time and return separately. Use the stricter return time for the recovery decision and show the N5 locked score. No retrospective credit.
* Recovery gate, scored separately for every run. After the actual pause, return the latest fresh authorized observation at first read within 20 ms of resumption, report all missed ticks, identify the missed #8 event with consecutive original #7 and #8 measurements, and distinguish unrecoverable history. Require the full 7–10 missed range and #11 current on the intended trace. If timing perturbs that pattern, retain the trial and mark the fixed recovery case unmet. Expire #12 at #16, explicitly report no usable value, return #17 by deadline after reconnect, and deny all reads after revoke. A stalled callback cannot be required to run during suspension. Mark failure at the next read.
* Isolation requires both readers' authorized fields and histories never cross, no synthetic repair of absent inputs, no stale exposure, no unreported overflow on B/C, and all 20 original observations intact including #20. Count fast reader failures separately. Test malformed sequence, lease, clock rollback, cancellation, rapid multiple jumps, missing input, grant denial and overload without changing the timed trace. Report p50/p95/p99 nearest rank and missing recoveries. An explicit failure is still a live failure. No traffic savings claim.

历史恢复、当前显示、按时交付分别验收。任何未经授权的补读、过期值、跨会话污染或静默容量损失均不放行。固定场景要求恢复第 11 条观测，明确缺失第 7–10 次判断，并由第 7、8 条相邻观测证明突变。历史证据不能补记第 8 次及时率。断流未知段不得表示为平稳。仅在实验程序中比较机制，不更新发布包。
