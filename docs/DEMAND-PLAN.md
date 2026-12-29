# N7 · Evidence on request / 按需补读预注册

Freeze before trials. Base fd71829. Retain all [N6 gates and failure data](RECOVERY-PLAN.md). Same 20 temperatures, 976-byte independent archive, two readers, 100 ms schedule, earliest +8 ms, deadline +20 ms, freshness 350 ms, error ≤0.25°C. Keep the #5 gap, pause after #6 until 1160 ms, #13–16 outage, revoke at 1950 ms. Require #8 itself by deadline. Report each reader's 19 slots separately. No retrospective credit. No predictions, external actions, devices or network.

Compare the existing C eager pair to D with identical history rights and a local contract requesting the last change pair only on a skipped range with a change. D never includes history in current-state delivery. Require matching immutable grant and receipt tick, single use before the next pulse or lease expiry, bounded two original frames per reader. Count every request (route plus tick), response status including denial, each delivered historical frame, existing receipts and all ingress, even overwritten. Separate no-request, replay, late request, malformed scope and cancellation tests. Report actual object sizes.

Three adjacent pairs per host, CD DC CD Windows and DC CD DC Ubuntu WSL, serial fresh processes using N5 native waits. Keep all misses. Recovery requires #11 live within 20 ms of actual wake, skipped #7–10 explicit, #7 and #8 evidence obtained within the same 20 ms wake budget, #16 unavailable, #17 on time. Report wake-to-current, wake-to-evidence, request duration, #8 lag and live return p50/p95/p99. No fallback to archive. No traffic advantage claim if both readers cannot meet the live contract. Small descriptive experiment only.

实时、恢复、证据请求分别评分。拒绝必须明确返回且不泄漏任何帧。保留未达标结果，不变更发行包。
