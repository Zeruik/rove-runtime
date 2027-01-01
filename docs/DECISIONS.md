# Decisions · 架构决策

## ADR 001 · Own the runtime / 内核边界

Accepted for alpha. Keep node registry, scheduling, typed data, wire codec, queue policy, simulated time, observability and replay inside Rove. No ROS dependency, fork or discovery traffic. ROS integration is a separately reviewed adapter. A private format improves isolation at the cost of requiring explicit conversions.

## ADR 002 · C++17 and offline builds / 语言选择

The build host has x86_64 MinGW GCC 16.2 and no Rust toolchain on PATH. Use portable C++17 with a single-job build and no fetched libraries. The public source SDK and binary format have independent evolution rules. Use checked lengths, fixed-width integers, bounded queues, RAII, negative tests and a Linux sanitizer pass where available. Reconsider Rust if memory safety or build measurements justify the extra toolchain.

## ADR 003 · Deterministic local graph / 确定性图

Single owner, explicit ticks, typed immutable samples, bounded per-reader history. No callback under a scheduler lock. Observable queue pressure and explicit cancellation take priority over hidden retries. Simulation time never drives wall-clock benchmark results. No hard real-time or general multithreaded guarantee.

## ADR 004 · No listening port / 进程边界

Inherited pipes provide point-to-point IPC scoped to launched processes without a host-wide listener. Define versioned frames and explicit acknowledgement/retry behavior. Restarting a process cannot by itself guarantee exactly once. Future networking requires separate authentication, revocation, limits, discovery and deployment review.

## ADR 005 · Qualified brand / 有限定的工作名

Use the working name Rove Runtime, with rove-runtime for the repository and executable. Retain an original three-node R motif, green #88DA77, graphite #10151B and cyan #38B8C1. A public search already found unrelated robotics projects using Rove. A name search is not legal clearance.

## ADR 006 · Personal ownership / 个人归属 · 2026-12-27

The owner corrected the initial studio attribution before the first commit. Original work belongs to TechABJ personally. The designated public contact is zeruik@qq.com. Retain third-party provenance, distinguish assisted implementation from personal authorship and never fabricate signatures. Keep the working directory unchanged and private. Remove prior studio branding throughout documentation, packages, visuals and metadata.

The linked GitHub profile has login Zeruik, display name TechABJ and numeric ID 126167075. Check the actual publishing identity and target again before any upload. A display name alone is insufficient. The contact address is explicitly supplied by the owner, independent of the profile's email settings.

## ADR 007 · Native and portable deployment / 部署边界

Freeze an independently verified portable artifact for both platforms first. Add opt-in user installation with explicit version directories, local data separation and a rollback record. No machine-level settings or login components by default. Separate Windows path, link and association semantics from XDG and Linux permissions. No genuine signing identity was supplied. Use integrity lists, state their limits and never impersonate a signer.

## ADR 008 · Graphics and compute / 图形与计算分离

This workload passes small typed messages and plots recorded scalar values. A display upscaler cannot improve serialization, IPC acknowledgement or queue semantics. Keep the core independent of graphics APIs. Measure actual startup, scheduling, memory, fan-out and I/O. Consider vendor acceleration only for a proven visualization bottleneck after testing a software fallback, accuracy, licensing, SDK distribution size and the actual device. Unsupported GPU, hardware and display combinations remain pending.

## ADR 009 · Operational evidence / 持续验收

Adopt the continuous improvement cycle in the construction plan. Keep a failure ledger, independent readers and golden records. A prior release is a rollback anchor. Verification at released interfaces outranks implementation counts. Compare matched conditions and publish negative evidence. A source-compatible API, binary ABI, file format and remote protocol each need separate gates.

## ADR 010 · Simulation model and event boundary / 仿真与事件边界

Use a deterministic, explicitly synthetic temperature exercise for interoperability. Isolate optional adapters from the runtime. Future event readers may consume documented records without linking another project's code. A visualizer and verifier need identical data provenance, explicit units and sequence, and must remain independently deployable.

## ADR 011 · Pinned integration tests / 固定互通测试

Accept the [isolated Jazzy subset](ROS2.md) as runtime evidence for the documented test only. Keep ROS client dependencies outside the core and distributable binaries. Use independently generated reverse values and an incompatible QoS channel. Guard test entry points against non-isolated use. Treat a response arriving after a deadline separately from a negative application response. No inferred ROS 1, ABI or cross-host parity.

## ADR 012 · Advisory predictions / 独立预测流

Investigate [RFC 001](RFC-001.md) as an opt-in consumer extension after the native release. Keep the baseline publisher and recording independent. Use bounded, typed estimates, explicit uncertainty and expiry, matched observations for correction and enforced display-only scope. Never send fewer observations to make a bandwidth chart look better. Retain negative results and keep the feature disabled unless reproducible benefits and fallback behavior justify promotion.

## ADR 013 · Subscriber visibility / 订阅者可见时间

Only observations delivered by issue time are eligible for a causal estimate. Capture timestamps describe the signal and cannot certify availability. An immutable forecast keeps its source, issue, visibility, target, expiry and session. Late observations may update the baseline without changing old estimates. The next exact target resolves once on delivery. A valid receiver tick on a corrupt payload can still retire an expired hint. Retain the capture-only split strictly as a negative test.

## ADR 014 · Removal journal / 卸载日志

Production readers must acquire the owner lock via status. A raw file read is diagnostic only. An isolated test process pauses after staging and again after the native move returns. A missing stage must leave the old journal usable. Cancellation before publication may leave an unidentified part file, which recovery deliberately preserves. Interruption after publication must expose removing, block ordinary verification and permit uninstall retry. Neither pause simulates loss of power or the interval between a rename syscall and directory synchronization.

## ADR 015 · Jazzy IMU lab / 合成惯性消息

ROS 2 Header carries neither a sequence counter nor a clock domain. Preserve the exact sec/nanosec stamp. Use one pre-agreed synthetic clock and one process lifetime per session, assigning local sequence only after a valid observation. The independent peer uses ordered single-flight exchanges and validates all fields. There is no general sequence recovery across reconnects, no automatic clock conversion and no inference of elapsed transport time from synthetic stamps. The receiver rejects unknown clock, unknown frame, malformed, duplicate, future, expired and backward time cases. Rejections preserve the prior sample for diagnostics, with no new publication or refresh of stale data. Separate typed graphs accept observations only. Prediction remains disabled and absent from both ROS topics.

## ADR 016 · Explicit recovery / 明确恢复

An absent current journal under a validated existing owner is ambiguous, including the first-install and final-uninstall crash windows. Stop instead of synthesizing an empty state. Never auto-retry a mutation. The Linux link wrappers target only the test executable and inject ENODATA at lookup and read independently. A successful fixture restoration establishes recovery for known bytes only. It cannot identify the cause of past DrvFS incidents.

## ADR 017 · Teaching fixtures / 教学夹具

Use the same 30 actual synthetic subscriber snapshots for CLI replay and the Jazzy reverse Temperature check. Reserve a new output directory and validate the entire input before republication. The separate IMU export maps one-based sequence to zero-based n at the file boundary only. Neither example consumes hints. Imported measurements, future data and predictions cannot authorize actions. No external runtime becomes an SDK dependency.

## ADR 018 · Preserve planar observations

Use a separate typed two-axis sample for the fixed replay. Preserve both times and reject uncertainty in clock mapping. Never reconstruct missing axes, orientation or covariance from this reduced file. Require the known lesson values, exact metadata, empty flags and ordered zero-based event numbers before any publication. Keep Kinet external. Distinguish verified CLI output from CI-generated rows.

## Separate subscriber hints

Keep the default observation path and ROS messages independent. Reject mismatched hint copies. Settle only delivered forecasts. Withhold the entire view on time rollback until the clock catches up or a fresh session starts. Retain the guarded model as an experiment because its synthetic MAE exceeded velocity alone. See RFC-001.

PPC-2 rejects promotion. The smooth synthetic benefit does not extend to jumps or noise. Preserve exact cadence checks and observation fallback. Do not tune thresholds on these test cells.

Retain paused backlog by default. Only an explicit per-subscription call may discard it while paused. Reject unknown overflow policies and roll back inbox creation when reader-list growth fails. [Trade-offs and failure evidence](RESUME.md).

Require two explicit steps for dropping display history. Mark a subscription at creation and request discard while paused. A raw subscription ID alone could otherwise clear an archive. Ordinary pending copies remain protected. Do not infer data purpose from a topic name.

Keep the Noetic simulation in a dedicated manual job. Preserve the publisher sequence and peer session separately from the private worker cursor. Refuse stale timestamps across the planned restart. Empty represents only a successful health query and must fail when unavailable.

Restore only known routes after confirming an empty replacement Master at a quiescent boundary. Keep the original publisher and acknowledged time watermark. Stop on ambiguous registration or endpoint mismatch. Do not assume atomic rollback.

Recover once only before the first write. Stop on uncertain acknowledgement. Keep notification demand separate from authorization and authoritative acquisition. PPC-3 remains experimental and the PPC-2 stop stands.

PPC-3 counts all decisions including outages during cooldown. Preserve both trials. No default prediction, no ABI or ROS changes. Area saved dashboard bytes but lost availability. New hypotheses require fresh preregistration.

Separate latest-value freshness from prior sequence metadata. Owner-only time advancement, ticket revocation and one matching offer per source. PPC-4 met the measured accuracy gates but failed 12 per-cell byte budgets on each system. Keep hints off by default. Preserve PPC-2 and PPC-3 results.

Keep RDN1 separate from RVF1. Charge every frame including settlement and close. Reject inconsistent capture and impossible freshness even with valid CRC. Default local hint consent off. The offline inspector accepts either policy solely for diagnostic replay. Preserve PPC-3 and PPC-4 cost failures.

Alpha.5 keeps the frozen RDN1 protocol and 936-byte ceiling. Publish staged synthetic room recordings only after successful write, sync and close. Prefer no replacement over automatic repair of an existing destination. Linux DrvFS returned EINVAL on renameat2 with RENAME_NOREPLACE, so this example requires hard links on Linux. The earlier PPC stops stand.

N3 · Separate per-reader observation delivery from optional hints. Close and clear on budget exhaustion, with ordinary copies only under separate local authorization. Keep the original failed [fixed gate](DISPLAY-ACCEPTANCE.md). No RDN1 format change, no new ROS path. One probe per connected stretch and limited optional bytes only bound cost. This policy has no demonstrated bandwidth advantage.

N4 · Preserve both the [early wakeup](CONTINUOUS-ABORT.md) and [corrected results](CONTINUOUS.md). Recheck the steady clock after sleeps. Keep the mailbox experimental. No cross-platform or two-reader savings claim. The correction changed instrumentation only. No timer resolution change, priority boost, prediction default or notification ABI change.

N5 · Keep producer wait selection experimental and owned by the producer. An unavailable timer falls back to standard waiting without granting data access. Keep the raw source, per-reader dispatch and return times. [RFC 005](RFC-005.md) separates future receipts from measurements and optional speculation. No wire format change.

N6 · Prefer independent current state plus an explicitly authorized original pair when explaining one missed adjacent change. Charge every receipt and copy. Multiple changes may evict a pair and must report overflow. Keep this local experiment out of the published protocol until lifetime, end-to-end presentation and cross-process semantics are qualified.

N7 · Keep changed receipts separate from one-shot historical replies. A local grant and a specific request are both required in demand mode. Clear on the next pulse, revoke or expiry. [Results](DEMAND.md) do not establish network savings.

D1 · Keep grant issuance and all channel calls under one trusted owner. Keep authoritative recording on the ordinary bus. Separate latest receipts, requested history and optional one-step hints. [Costs and limits](DELIVERY.md) rule out claiming a traffic improvement. No new dependency or default forecast.

D2 · Keep the owner bus authoritative. Each slow worker gets a separate bounded inbox with explicit busy refusal, revocation and a non-accumulating query budget. No archive bypass. [Measured costs](WORKER.md) include failed requests.

D3 · Keep [event wake](WAKE.md) opt-in. A shared generation across one worker’s inboxes conveys readiness only. Revoke authority separately before stopping. Keep D2 polling, default-off prediction and all negative trials.

D4 · Use a separate software renderer clock per slow topic. Distinguish receipt, paint, expiry observation and clear completion. Keep poll default. All strict clears failed. Preserve this evidence.

D5 · Separate availability from observable contents. Time-bracket reads of the raw parent surface, not access-filtered queries. Keep entire clock envelopes and early withdrawals. [Results](VISIBILITY-GUARD.md) do not justify changing defaults.

D6 · [Supervisor contract](SUPERVISOR.md). Separate in-age, latest, local grant, observed blank and unknown. No observation can be refreshed by reauthorization. A fixed replay schedule only supports source diagnostics.

[H1](HANDOFF.md) · Validate the entire optional transcript before exposing historical copies. Join residuals against archive sequence +1. Require separate fallback permission. Same-time cancellation wins in snapshots.

[H2](RFC-006.md) · One credit per immutable sample. Advance on local receipt identity only. At the cancellation timestamp account refusal separately from delivery. Keep optional history grants independent.

[H3](RFC-007.md) · Bind RCP1 to the whole RVR1 archive and owner source. Sync before delivery and before confirming. On reopen validate and sync before exposing results. Preserve ambiguity across process loss.

[H4](H4-ACCEPTANCE.md) · Snapshot upload and RSX1 echo are opt-in at the RQP1 layer. Verify the pinned bytes before any credit. Preserve legacy pull. Historical queries have no implicit grant. Keep SDK packaging independent of runtime release tooling.

H4 Preview 1 · Release the portable source subset separately. Exclude D6, display retirement workers, binaries, installation services and ROS adapters. GitHub automatic archives contain the complete development tree. Runtime D6 failures and previous tags stay intact.

[RN1](NODE-V1.md) · RN1 adds history framing after raw replay ambiguity. Local hints are opt-in. D6 strict 0/68 and runtime alpha.6 remain held.

[RN1 completion](NODE-V1.md) · RN1 local completion requires a producer seal, clean exit and closed archive. Recheck permission between events. Unknown outcomes need explicit handling. D6 still isolated.

[RWI1](WINDOW.md) · RWI1 defaults to full verification, requires independently pinned catalog for partial reads, and binds per-chunk journals to the consumer. H4 stays unchanged.

[RCS1](RCS1.md) · Keep a global consumer-bound RCP1 log and report key changes on pinned legacy import. No implicit merge of per-block logs. D6 remains held.

[Local SDK scan](HISTORY-SCAN.md) · Explicit whole-snapshot transfer on the continuous cursor for long reads. No automatic threshold from a single scan. H4 and alpha.5 remain frozen. D6 still fails.

[H5](HISTORY-SCAN.md) · H5 ships only local simulation and history source. Bounded by default, whole by request, predictions off. No D6 or runtime alpha.6 release.

[RGD1](RFC-008.md) · RGD1 is scoped to one trusted synthetic recorder, local filtering after recording, explicit hints and separate remote completion. H5 unchanged and D6 still held.

[RFM1](RFC-009.md) · Reserve the complete RGD1 recorder for one owner. Report gaps before survivors and reject stale handles. Rejoin within a session only. History cannot change timely counts. Fix concurrent launch/close and cancellation before dispatch.

[Local SDK](RFC-010.md) · Keep ordinary reads on the loop. Isolate bounded blocking work only by request. Time out from offer through completion, quarantine unknown work, never equate token signalling with thread exit. All-worker burst coverage failed.

[RFC 011](RFC-011.md) · Reject prewarming as a fix for burst loss. Keep the direct path for short reads. Opt in to post-seal recovery, excluding uncertain callbacks. Cap all-topic archive size before admission.

[Observation v1](OBSERVATION-ACCEPTANCE.md) · Preserve direct subscription as the default. Explicit isolated callbacks and history only. Reject unterminated grants, wake readers on exit before start, and optionally pin replay to a receipt. All-worker burst failures remain.

[RRH1](ROOM-FIELDS.md) · Map humidity as a fraction, require explicit simulation context, reject nonrepresentable variance and precision. Ordinary subscriptions only. Preserve D6 failures.

[MCP stdio](OBSERVATION-MCP.md) · Choose one digest-pinned snapshot before initialize. Separate archive coverage and simulated age from unknown reader delivery and recovery. No paths or commands in tool calls.

[Independent MCP client](OBSERVATION-MCP.md#independent-client) · Require a mutually supported version, full LF frames and matching fixture digest. Separate suppressed replies from proof of cancellation. Unknown reader outcomes remain unknown.

[Offline MCP kit](MCP-KIT.md) · Ship only fixed regenerated RN1 fixtures and exclude the recorder CLI. Verify the old H5 reader separately by pinned package hash. Keep unknown reader outcomes distinct from source expiry.

[MCP companion](OBSERVATION-MCP.md#sdk-companion) · Keep the lab optional and separate. Pin whole-file identity and RN1 body receipt independently. Neither proves reader delivery. Do not infer recovery from complete archive coverage.

[RDR1](READER-RECEIPTS.md) · Preserve ordinary SDK reads and RN1 bytes. Track handoff, processing and history separately. Missing confirmation permits no automatic replay. Keep verbose diagnostics opt-in.

[RDJ1](RECEIPT-RESTART.md) · Separate sender evidence, reader receipt and processing marker. Ignore unmarked bytes and reject inconsistent committed data. Matched prefix rollback remains indistinguishable without another witness.

[RDW1](RECEIPT-WITNESS.md) · Keep same-disk consistency, checkpoint agreement and current progress separate. A retained digest cannot identify the prior branch of a shorter journal. Unknown outcomes never authorize replay.

[Evidence v1](EVIDENCE-ACCEPTANCE.md) · Keep ordinary operation write-free by default. Export into a fresh directory only. Reject invalid selected journals. Archive-only reading is explicit. No checkpoint authorizes automatic retries.

[RLP1](LIVE-PROGRESS.md) · Provisional views never claim verified history. Keep individual last ack separate from count and unknown outcomes. Reject torn marks and retained-prefix regression. Ordinary remains the default.

[RLA1](ASYNC-EVIDENCE.md) · Charge in-flight frames to the slot quota. Stop admitting on first refusal. Never retry uncertain writes. A join timeout leaves an owned writer and cannot prove completion.

[RLC1](RECOVERY-COUNTS.md) · Keep two bounded cuts outside the offer path. Reconcile open with legacy unsealed. Require archive and journal agreement for final counts. No inference of freshness from local files.

[Room SDK](ROOM-SDK-ACCEPTANCE.md) · RQS1 · Keep history and receipt profiles separate. Bind one session before starting stdio. Missing counters remain unknown even with valid processing receipts. No replay.

Preview 2 · Package the unchanged ordinary SDK with opt-in room evidence. Require native CI peers separately from Windows-to-WSL interop. No runtime tag.

[Room ROS history](ROOM-ROS-HISTORY.md) · RHC1 · Keep ROS visibility and processing unknown. Correlate local facts by exact scoped archive and reader evidence only. Never join on header time alone.

[Room exchange](ROOM-NODES.md) · RNX1 · Only one outstanding observation per closed lab, with local order and topic correlation. ROS callbacks leave original history and receipt state unchanged.

[Room exchange](ROOM-NODES.md) · RNX1 · Noetic rewrote both sentinel sequences. Preserve application identity separately. The replay path must leave original delivery, expiry and unknown facts untouched.

[Room overlap](ROOM-OVERLAP.md) · RNX2 · Require an independent source key and a dedicated generation lane. Do not guess ownership from field equality, header sequence or arrival order.

[Room overlap](ROOM-OVERLAP.md) · RNX2 · Treat cancellation as an irreversible unknown outcome for that admission. A fresh lane cannot claim an old callback. Preserve full ambiguity before consulting source evidence.

[Shared observations](ROOM-ENVELOPE.md) · ROE1 · Keep source identity inside each replay packet. No position-based join to a separate ROS stream. Trust the local writers only.

[Shared results](ROOM-ENVELOPE.md) · Keep the fields-only fallback unknown. Reconnection renews one replay generation. ROS 2 counts graph publishers via Node, never as a delivery receipt.

[RCT1](ROOM-TIME.md) · No simulation-to-host clock inference. A late historical settlement cannot revive a hint. Preserve ordinary RN1 without evidence by default.

[RCP1](ROOM-PAIR.md) · Retain ordinary measurements. All estimates duplicated matched persistence, with extra storage and a 2.1 °C step miss.

[RHA1](ROOM-HINT.md) · Pin prior evidence and audit only. Keep ordinary selected, distinguish clock bounds from model confidence, never infer processing.

[RSL1](ROOM-LIFECYCLE.md) · Bind receipt to session, reader, kind, generation and sequence. Detach is resumable, revoke terminal. Never promote history to processing.

[RSR1](ROOM-RESTART.md) · Keep page position separate from processing. Pin the closed trace externally and leave missing or incompatible outcomes unknown. No retry.

[RSC1](ROOM-RESUME.md) · Revoke after callback exit unless rejoin explicitly authorized. Never redeliver interrupted work or use history as live evidence.

[RRC1](ROOM-CUTS.md) · Preserve prior recording, withhold incomplete current archive. A verified final row can coexist with an unknown original write acknowledgement.

[ROC1](ROOM-OWNER.md) · Source spool survives separately. Rebuild history only, preserve uncertain commits and never repeat unknown callbacks. [Parity](PARITY-GATES.md) requires per-metric evidence.

[ROC1 tracing](ROOM-IPC.md) · Keep 24 s deadline and original unknown. Phase starts only bound a stall. No subscriber queue in cold recovery.

[RBQ1](ROOM-BURST.md) · Keep Node default. Ordinary stays opt-in. Reject overflow and abort unknown callbacks without retries.

[RWH1](ROOM-HANDOFF.md) · Keep ordinary defaults and stop tuning this branch. Unconfirmed prefixes remain unknown with no retry.

[RNP1](ROOM-PROFILE.md) · Pair period and age under session and revision guards. Snapshot does not restore missed responses. No automatic retries.

[RPE1](ROOM-CHANGES.md) · Distinct parameter index and node revision. A snapshot can rebase after loss but cannot prove prior receipt or replace missing history.

[RPJ1](ROOM-LEDGER.md) · A sealed local history is never a current state claim. Use a separate session for deliberate settings reuse. No automatic retry or simultaneous writer.

[room/1](ROOM-CLI.md) · Lock STEP or PAIR per session. Classify completeness by ticks, never by number of rows. Keep history opt-in.

[room/1](ROOM-CLI.md) · Keep workflow SHA distinct from tested source. A hosted overlay pass cannot substitute for final package, tag and anonymous asset checks.

[Room SDK 1.0.0-preview.1](ROOM-KIT.md) · Separate local source supplement. Plain and events retain 0 file bytes, history 7,466 B including 517 B RN1. No ROS parameter claim, runtime update, prediction or change to D6. Keep the WSL 24 s timeout unresolved.

[RQS1](ROOM-STATS.md) · Ticket identity includes the snapshot session. Keep busy IDs until close, refuse stale tickets and abandon uncertain exchanges without automatic retries. No change to public kits or runtime.

[RAJ1](ROOM-JOB.md) · Keep cancellation intent separate from acknowledged cancellation and computed results separate from consumer receipts. Inspect incomplete outcomes without re-executing. SQLite is an optional local Python prerequisite for this example only.

[Room workflow](ROOM-FLOW.md) · Reuse the verified RPJ1 replay in both historical statistics and segmented tasks. Distinguish a source session from every new service connection. Never silently substitute fresh simulation on archive failure.

[RLD1](ROOM-DIRECTORY.md) · Observe only registered owner handles. A lease is bounded evidence of a report. Do not infer process health or retarget an edge on restart. Keep the directory opt-in and in memory.

[Two-room application](ROOM-APP.md) · Keep one RLD1 owner per source. Explicit history captures the bounded sequence after close. Archive withdrawal invalidates a directory edge without deleting historical evidence. A computed result still leaves consumption unknown.

[Room review](ROOM-REVIEW.md) · Keep the 9-row historical ROS fixture separate from the two 12-row local sources. RNX1 does not exercise RLD1, RQS1 or RAJ1 as native ROS interfaces. Do not promote narrow timings or historical callbacks to parity.

[ROS 2 GetParameters](ROOM-ROS-PARAMETERS.md) · Expose four fixed historical names only in the isolated test. Preserve NOT_SET positions and duplicate names. Client cancellation does not establish remote cancellation. Never retry unknown results automatically.

[Historical ParameterEvent](ROOM-ROS-EVENTS.md) · Do not deduplicate across sessions by content. A missing event clock or session stays unknown. Keep replay off the live parameter topic.

[Event provenance](ROOM-EVENT-ORIGIN.md) · Local pins and their co-staged export reference cannot authenticate publishers or prove a reconnect. Keep ordinary historical messages independent and do not assign callbacks by arrival order.

[Action inventory](ROOM-ROS-ACTION.md) · Keep RAJ1 separate. Never reinterpret transform lookup as archive statistics. An inventory pass cannot establish Action compatibility.

[Room CSV](ROOM-CSV.md) · Use a built-in bounded table profile with a separate expected archive digest. Keep raw simulator visibility distinct from subscriber evidence. No automatic plugin installation.

[Read-only preview](ROOM-PREVIEW.md) · Known requirements fail on unknown-only placeholders. Preview validates full bytes in memory. Conversion repeats validation and never relies on a stale report.

[Room SDK 1.0.0-preview.2](ROOM-KIT-2.md) · Reuse the pinned Room 1 core and add local source modules only. No mandatory history, live ROS, Action, automatic retries, prediction or D6 promotion. Side-by-side rollback covers sealed history only.

[Atomic parameter lab](ROOM-ATOMIC.md) · Do not infer rollback from local cancellation, infer receipt from later reads or retry unknown updates. The archived Action inventory remains deferred.

[Managed history](ROOM-MANAGED.md) · Use label-based transitions on a disposable synthetic reader only. Withhold rows outside active, drop cache on cleanup, and keep receipt unknown.

[Late room readers](ROOM-QOS.md) · Separate matched delivery from age eligibility. Never infer original visibility or downstream completion from retained samples.

[Writer lifespan](ROOM-LIFESPAN.md) · Treat late callback, simulated eligibility and independent replay separately. Topic graph counts alone cannot prove delivery.

[Room choices](ROOM-CHOICES.md) · Classify historical receipt unknown separately from the measured local ACK. No transport ranking from the two ingestion paths.

[Managed session binding](ROOM-BINDING.md) · Keep the closed source separate from reader availability. Check session and seal even with identical RN1 bytes.

[Room compatibility v1](ROOM-COMPAT-V1.md) · Version the offline review independently. Never equate an evidence check with a new native ROS execution.

[Two local readers](ROOM-READ-CUT.md) · Order read completion and stop under one lock. Never infer a missing acknowledgement from local completion.

[Late receipts](ROOM-LATE-ACK.md) · Keep close-time unknown immutable. Annotate only the matching historical grant and never retry unknown.

[Operation IDs](ROOM-OPERATIONS.md) · An explicit new operation ID is required for a fresh read. Identical archived rows do not identify receipts.

[Cancellation order](ROOM-CANCEL-ORDER.md) · Keep cancellation intent visible at v2 and distinguish v3 internal commitment from observer evidence. Unknown is never retried.

[Bounded model](ROOM-MODEL.md) · An operation reservation alone cannot establish completion. Require matching terminal evidence before accepting its first local receipt.

[Receipt review](ROOM-RECEIPT-REVIEW.md) · Keep sealed source, gate commit and caller knowledge separate. A withheld reply stays unknown even for twelve internally committed rows. No automatic retry.

[Worker exit](ROOM-COMMIT-REVIEW.md) · Check exact expected identity and source, result, commit and caller receipt separately. Keep unknown if evidence is incomplete. No automatic replay or power-loss guarantee.

[Supervisor restart](ROOM-SUPERVISOR-REVIEW.md) · Persist the intended old identity before dispatch. Replacement sessions may inspect only. Never infer old intent from results or convert an absent reply to confirmation.

[Late commit](ROOM-LATE-REVIEW.md) · Late commit updates the historical audit only. The replacement cannot inherit the original caller receipt or dispatch the request.

[Audit review](ROOM-AUDIT-REVIEW.md) · Compare two bounded views, require explicit reselection on change and keep caller evidence separate. Exclusive hard-link publication applies only to this example. Joint rollback remains undetectable.

[Package scope](ROOM-PACKAGE-SCOPE.md) · Keep the experimental receipt fix scoped to its checkout. Published SDK ZIPs never shipped this operation book. Do not relabel the unchanged suite.

[Receipt rules v1](ROOM-RECEIPTS-V1.md) · Factor byte verification into a standard-library module with a sibling RN1 reader. Keep OperationBook as a separate comparison and file selection with the host.

[Cancellation v1](ROOM-RECEIPTS-V1.md) · Bind one distinct cancellation ID to the selected read. Only a separate matching cancellation acknowledgement confirms the caller outcome. A late cancellation does not confirm row delivery.

[Receipt checkpoint](ROOM-RECEIPT-CHECKPOINT.md) · Keep cancellation evidence separate from RN1. Roll back to the unchanged old reader without importing or deleting sidecars. No release.

[Receipt view](ROOM-RECEIPT-VIEW.md) · Keep cancellation confirmation separate from evidence of history delivery. No query dispatch.

[Portable rollback](ROOM-PORTABLE-SWITCH.md) · Select portable paths explicitly and leave original binaries and data separate. Incomplete staging refusal belongs to the test harness.

## Composite v1 / source-only opt-in

Keep the bounded synthetic graph outside installed headers. Require a caller-unique session and reject stale topology, source generation, input revision or task version. Invalidate the whole pair conservatively. This may discard useful work. Keep a separate registry/DAG reference. A failing equal-deadline case required direct task expiry before downstream invalidation on a still-valid view. Explicit fallback keeps the ordinary path separate. [Scope and rollback](COMPOSITE.md).

## Capability v1 / selection is advisory

Use a separate opt-in source header in rove::capability::v1. Filter explicit domain and trait sets, require exact schema, unit, adapter and major versions with a minimum minor, then compare declared time and headroom. No name inference. A node revision covers all its offers. This rejects some unaffected bindings on edit but prevents stale reuse after withdrawal and replacement. Graph input revisions remain independent. Local permission flags carry no authentication. Successful selection conveys no reservation, task completion, observation freshness or delivery. [Contract, fallback and costs](CAPABILITY.md).

## Result v1 / retain history independently of an attempt

Use an opt-in bounded local store. Allocate result serials only on successful computation. Keep reader permission and expiry separate from the shared record. Contract compatibility for discovery alone cannot justify reuse. Keep immutable inputs and recheck validity on demand. Supersede the retained prefix only in the fixed all-input model, and refuse capacity overflow instead of evicting history. The equal-retention lazy reference remains a viable choice. [Costs and limitations](DERIVED-RESULT.md).

## Mean contract v1 / contradictions precede missing evidence

A mismatched expected ID can be rejected even when the requested record is absent. Without a contradiction, absent evidence cannot establish current validity. Recheck the actual Store and Directory in the serialized caller. Explicit history can only yield a historical decision. Keep the arithmetic check separate from provenance and runtime permission. [Failure, limits and comparison](MEAN-CONTRACT.md).

## Resource policy v1 / advice expires independently of work

The caller must discard previous advice on update or lease expiry. Only new, continuous synthetic evidence can reopen headroom after a stop. Preserve foreground capacity first and round spare capacity down to whole lanes. The two-lane external cap caused extra switching relative to one fixed lane. Do not enable automatically or infer actual savings. [Policy and evidence](RESOURCE-POLICY.md).

## Room SDK onboarding after c79bf80

[Room trial](START.md) · Pin two released source kits and intersect entire reviewed profiles offline. Never infer SDK compatibility from shared runtime header versions. Preserve session directories and independent pins. Restore creates a new session. No ABI guarantee.

## Room starter · native verification after 5d3e9b2

[Room starter matrix](ROOM-TRIAL-MATRIX.md) · Check release digest before extraction. Keep SDK profile selection offline. Separate a clean kit on a provisioned native runner from OS provisioning. Keep the nine-row isolated standard-message echo separate from the twelve-row Room session. New releases need independent pins and two-way checks. No change to public kits, source API or runtime defaults.

## First result · after b85b2b3

[Native lesson](FIRST-RESULT.md) · Keep the optional result exercise in examples, outside the Room kits and ordinary builds. Never translate a version change into a current result without new evidence. Raw subscription success and permission to reuse a result answer different questions.

## Demand trial · after 671942b

Preserve the native concepts first in 671942b. Treat the Debian check as external evidence for the first lesson only. Freeze the [demand plan](DEMAND-TRIAL.md) before measurement and allow the conventional cache the same sharing, permissions and history. Keep the default unchanged.

## After 18385e2 · First-run and evidence checks

Keep checks of [published trial data](../tests/demand_archive.py) separate from executing workloads. Compare service counts before interpreting times and keep zero CPU readings and all adverse pairs. Record native Debian separately from Ubuntu CI and WSL. The [Bash acceptance](../tests/room_bash_trial.py) must reject changes to its reviewed tutorial commands or release ZIPs before execution. A history copy cannot replace a prior session. Restoring settings requires a matching pin and complete history. This frozen local profile does not negotiate online.

## After 4ec77c2 · Do not promote write-first history

The [experiment](DEMAND-INIT.md) gives the ordinary lazy cache and prefix store exactly the same candidate. Reserve the four records in both layouts. Keep the candidate in isolated, hash-checked build copies only. Faster idle loops do not compensate for worse request tails or remove the need to protect unwritten storage. Retain all observed pairs and original release gates. No native runtime or SDK change.

## After 4ac28c0 · Leave the tail regression unattributed

The [full-pair diagnostic](DEMAND-TAIL.md) reproduced the old executables. The first placement failed static checks before any timing. After correcting the link alignment in private copies, no P99 contrast exceeded the predeclared screen with a consistent sign. Keep both the older 8/8 adverse pairs per policy and the new uncertainty. Keep the ordinary path and initial clear. Do not treat constant-clock zeros as latency, subtract loop-level instrumentation costs from a percentile or promote a layout chosen from these samples.

## After d2c7441 · Compare whole Room declarations / 逐行核对 Room 声明

Accept an exact JSON array or Python tuple as one complete candidate in the [offline checker](ROOM-OFFER.md). Keep the canonical tuple and reader preference. Never mix alternatives, infer an SDK from its units, or treat a match as proof of content or processing. Stop on an unknown version. Keep receipts unknown until separately evidenced. Leave the two ZIPs and their readers unchanged.<br>
离线检查器接受完整且精确的 JSON 数组或 Python 元组，返回原规范元组，保留读端偏好。不得跨行拼接、按单位推断 SDK，或由声明匹配推断内容和处理成功。未知版本停止，缺少独立凭据时回执保持未知。两个发布包及其读端均保持原样。

## After 03a172b · Narrow the example writer, preserve both kits / 限定示例写端，保留两代原包

In the [batch example](FIRST-BATCH.md) enforce RN1 capture and visibility order before spending a sequence. The shared public C++ route can produce a pair the Python reader refuses. Do not relax the reader, modify the generic runtime's timestamp policy, alter the frozen kit sources or claim a new wire version. A descriptor declares an available observation. Only the source experiment has a compute directory, which has no batch unit.<br>
[批次示例](FIRST-BATCH.md)在消耗序号前核对采集和可见时序。共用的 C++ 路径能生成 Python 拒绝的消息对。保留原读端、通用运行时时序策略、已冻结的开发包和原传输版本。这里的声明只说明可提供哪种观测。实验计算目录仅在源码中，尚无批次单位。

## After 8681a3d · Version the optional writer / 给可选写端单独标版本

Keep RN1, both released kits and the general timestamp policy unchanged. [rn1-order/1](RN1-ORDER.md) checks each kind's capture separately and visibility across the whole stream before calling the route. Missing time stays unknown. A well-ordered late row belongs in the record. The reader decides freshness. A serialization failure after the route may have spent an ID closes the session without retry. The extra formatting check only runs on this explicit path.<br>
保留 RN1、两代原包及通用时序策略。可选写端先按类别检查采集顺序，再在整条流内检查可见时间。时间缺失保留未知，合法的迟到行仍入档，是否可用由读者判断。如果序号可能已被消耗而编码出错，就结束会话且不重试。额外编码检查仅在显式选用时运行。

## After ae08114 · Keep history scoped / 限定历史身份

[Decision and example / 选择与示例](RN1-EPOCH.md) · Keep RN1 bytes unchanged. Only opt-in peers exchange RNE1 scope and matching reader progress. Require an independently retained selector to attribute history to an epoch. A digest alone cannot separate byte-identical simulations. Report missing evidence as unknown and conflicting evidence as rejected. Never promote historical eligibility to current use, a processing receipt or a retry.<br>
RN1 字节保持原样，仅显式选用的两端交换 RNE1 身份和对应读端进度。按代查询须有另存的选择串，内容摘要无法区分相同字节的两次仿真。缺证据保留未知，证据相冲突则拒绝。历史当时可用不代表当前可用或已经处理，也不触发重试。

## After 4170a3f · Index the row number / 为原行号建立索引

Keep the external historical projection intact. An [RN1 reference](READER-WINDOW.md) carries only the source row number as a batch ID, visible at the exact selected cut. Changing the source value can leave that index identical. Require the separately held window digest. Preserve legitimate empty results, missing evidence and contradictory inputs as distinct outcomes. No implicit downgrade, replay or prediction.<br>
保留完整的外部历史投影。RN1 批次号只引用原行号，引用在选定时刻才可见。原值改变后索引仍可能一样，所以需要独立保留窗口摘要。空窗、缺证据、冲突输入分别处理。不自动降级、重放或预测。

## After 5aeea0e · Keep the two clock limits separate / 分清两种时钟上限

For [whole-millisecond source histories](READER-WINDOW.md), reject any cut beyond 9,007,199,254,000,000 relative ns before accepting rows or an empty result. Retain sub-ms precision below that ceiling. The original query time is absent from the projection and remains a producer check. RN1 and RNE1 keep their wider native range. Neither an empty window nor an inner batch digest identifies its original history.<br>
整毫秒来源的窗口超过 9,007,199,254,000,000 相对纳秒时，无论有行还是空窗都拒绝。上限内保留亚毫秒精度。原查询时刻不在窗口中，仍需上游核验。RN1、RNE1 保持原有较宽范围。空窗和内层批次摘要均不足以识别原历史。

## After 9bef40c · A record can end earlier / 单份记录可更早截止

Use [RQB1](RECORD-WINDOW.md) only with a trusted source selection and independently held record ID and token digest. Check the whole-ms query against the exact ns cut before indexing or accepting emptiness. Keep the existing projection-only entry separate. A joint replacement of token and digest remains undetectable. A valid empty result still supplies no cause or proof of downstream processing.<br>
仅在有可信来源选择、独立保管的记录编号和选择串摘要时使用 RQB1。生成索引或接受空窗之前，对照原整毫秒查询与精确纳秒截止点。原有窗口入口保持独立。选择串与摘要共同被换仍无法识别。合法空窗不能说明原因或证明下游处理。

## After 80102e6 · Share only exact selections / 仅复用精确匹配的选择串

[Bound the session / 限定会话](BINDING-CACHE.md) · A lookup can supply one RQB1 token, never the verifier’s independent ID or digest. Expiry and revocation retain the generation floor. An unavailable grant yields unknown. Conflicting evidence after a hit is refused. The optional source module holds no projection, result or retry queue. Keep normal reads and prediction defaults unchanged.<br>
查找只提供一份 RQB1 选择串，不能替核验方提供独立编号或摘要。到期和撤销后仍保留代际上界。登记不可用则未知，命中后依据冲突则拒绝。可选源码模块不保管窗口、结果或重试队列。普通读取和预测默认设置不变。

## RTI1 · Recheck before reuse / 复用前重新核验

[Source lesson / 源码示例](../examples/result_history/README.md). Keep current use distinct from explicit historical reads. Preserve the original 120-byte RTS1 row. A three-entry view keeps withdrawn IDs. An optional independently retained minimum generation rejects older declarations after restart. A lower bound does not identify the latest generation. Never derive it from the table being checked.<br>
当前资格和历史读取分开。单条仍为 120 字节，三槽表保留撤销编号。重启后可另给独立代际下限，拒绝更早的声明。下限无法证明什么是最新状态，不能从待审表本身取得。
