# State · 进度

0.1.0-alpha.5 · candidate tree / 候选源码。Release status and final checks are recorded on [GitHub](https://github.com/Zeruik/rove-runtime/releases).

## Evidence / 已验证

- Native Windows x64 and native Ubuntu x86_64 in WSL 2 built and ran the SDK, CLI and private workers. The headers and file protocol are independent of ROS. Original suites included 601 native checks, 214 independent black-box checks and 132 adapter checks on each platform. See [validation](VALIDATION.md).
- Both platforms generated the same 6-sample and 180-sample recordings. Real viewer screenshots and interactions were checked at 320, 390, 768 and 1440 CSS pixels in Microsoft Edge. A browser viewport is not a mobile hardware test.
- Five trials on four paths on each platform produced 40 summaries. [Measured results](RESULTS.md) include high tail variation, CPU, memory and failure boundaries. A separate [Jazzy local comparison](PAIRED.md) is limited to a single VM and execution path.
- The individual owner is TechABJ. Connected account and authenticated publishing identity both resolve to GitHub login Zeruik and numeric ID 126167075. The project began with no remote. The repository ID is 1513782751. Verify the target again before every release.

- [Public independent CI](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156) ran the native suites on Windows Server 2025 with MSVC and Ubuntu 24.04 x86_64. [Jazzy](ROS2.md) delivered 1,000 temperatures in each direction and verified 100 positive health replies. The incompatible QoS channel produced one event with zero unwanted deliveries.
- Source and privacy checks, clean rebuild, portable install/relaunch/removal and hash review completed locally. [Public prerelease](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.1) verified at 8aa4f8688347f49dcf10f5167b99da9c68aac054. Downloaded all four hosted assets anonymously and confirmed exact local bytes. The tag is immutable. Main now contains experimental isolated integration tests.
## Open / 待办

1. Continue installation, compatibility, CI and optimization cycles from the [construction plan](MASTER-PLAN.md). Verify failure, interruption, rollback, removal and retained user data before advertising an installer. Keep optional integrations off.
2. No live ROS 1, independent physical Linux host, macOS, ARM64, Windows 10, mobile, GPU-specific optimization, hardware actuation or production network validation. The local Linux path uses Ubuntu 24.04 on WSL 2. Live ROS 2 simulation ran only on the pinned CI image. Separate integration tests from local field mapping.
3. Extend the first matched intra-process experiment, exercise recovery and negative semantics in the real ROS environment, then extend synthetic sensor coverage and audit independent record export.

已纳入持续改进要求。先完成独立版本的可复现交付，再改进安装、低拷贝、调度、背压和真实互通。每次以最新用户要求、状态文件、决策记录、施工书和 Git 状态为准。

4. [Prediction–Publication–Correction](RFC-001.md) is an experimental track. Use the existing runtime baseline, hold-last controls, periodic and nonperiodic synthetic data, and a visible, optional preview only. Quantify mistakes and resource cost before adoption.

### 0.1.0-alpha.2 working evidence / 在研

- Current native SDK tests passed on both local hosts including typed messages, constrained small-value snapshots, allocation failure and fair batches. The C++ application builds on both platforms. The Linux setup target built through CMake.
- The versioned archive now separates [alpha.1](../evidence/alpha1/medians.md) from [alpha.2](../evidence/medians.md). The first pinned [same-message test](PAIRED.md) ran 6 million validated deliveries. Extend the trial duration before interpreting it more broadly.
- A real Windows setup window opened on a separate invisible desktop. The production check verified options, language and close without system changes. Installation lifecycle tests used redirected shell locations. The initial Linux GIO check used an isolated MIME receiver. See the release notes for archive-specific acceptance.
- Prediction prototype review history follows. The first review reproduced retention of stale hints after clock regressions, invalid time bounds and invalid input. Re-run all independent timing properties and controlled quality comparisons. No prediction is enabled by default.

## Resumed validation / 中断恢复

The interrupted queue run left executables but no completed rows. A fresh serial run produced [144 verified rows](QUEUES.md) on Windows and WSL 2. Batch retrieval was slower for some workloads. No default switch. The first review found stale estimates after receiver clock rollback, narrowed time uncertainty, an invalid policy, a repeated source ID and malformed payloads that skipped expiry. The terminal reason and monotonic receiver watermark now survive until explicit resolution or reset. Session IDs change on reset. The [causal timeline test](../tests/visibility.cpp) reproduced 4 °C and 0 °C in the legal and deliberately leaky controls on Windows. The optional preview is separate from RVF, RVR and the ROS topic paths. See [RFC 001](RFC-001.md).

The [corrected Windows and Linux run](https://github.com/Zeruik/rove-runtime/actions/runs/52195279192) passed. Both local compilers passed the 880 independent preview checks, visibility counterexample, native IMU validation and ordinary CLI/pipe regressions. The [measured preview study](PREVIEW.md) reports all scenarios, including counterexamples, extra processing and unchanged authoritative bytes. Continue with tuning on held-out simulations, delayed-observation fallback, real isolated IMU interoperability and update channel verification. The current release gate still excludes signing, real login and machine restarts, host-wide shell integration, physical hardware and multi-host comparisons.


## 2026-12-28 · Release and recovery

[Alpha.2](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.2) is public. The [final run](https://github.com/Zeruik/rove-runtime/actions/runs/52197081418) passed. Both platforms launched the portable archives, detected corruption and kept the 180-sample recording. The Windows production smoke test used a private desktop. The Linux GIO integration test used the real old and new packages and an isolated receiver. No real login, end-user desktop registration or system reboot occurred.

The first extra WSL shared-drive run missed a journal lookup during an uninstall interruption probe. The unmodified targeted retry passed, as did the full unprivileged tmpfs suite. Do not infer filesystem atomicity from the retry. Preserve the failure and use an explicit positive commit boundary when testing interruption. Further work includes fault injection around journal publication and testing other filesystems, distribution packages and IMU interoperability. The current bridge handles Temperature and positive Trigger only.

## After alpha.2 · 卸载恢复与 IMU 互通实验

Separate journal test binaries stop before and after the removal state move. Windows MinGW, unprivileged WSL DrvFS and Linux tmpfs each passed 114 fixture assertions covering cancellation, missing staging file, process death after commit, concurrent status lock refusal, snapshot checks and retry with retained data. The Windows probe initially expected LF only, corrected for CRLF. The tmpfs staging command initially targeted a file for two inputs, corrected to a directory. The original DrvFS lookup anomaly remains unexplained. No power loss or continuous reader stress was tested.

At the first checkpoint Jazzy IMU simulation was pending isolated CI. Neither the test hooks nor the ROS peer are shipped in alpha.2. No changes to the preview default or ordinary ROS subscriptions.

[First CI attempt](https://github.com/Zeruik/rove-runtime/actions/runs/52200326812) passed both journal tests but rejected the first outgoing IMU sample. The independent Python fixture left the unavailable quaternion at the ROS identity default (w=1). Set w=0 explicitly for unavailable orientation and retain exact equality. A second run is required.

The optional POSIX observer initially missed the new snapshot on DrvFS. With error counting, one buffered read attempt returned ENODATA (errno 61) among two old and two new snapshots. The tmpfs comparison saw no such error. Splitting open, fstat and read in [observe.py](../tests/observe.py) then saw 8 old and 6 new snapshots on DrvFS and 21 old and 18 new on tmpfs over three replacements each, with no missing, partial or reversed samples. The changed timing prevents attributing the transient error to a specific syscall or equating it with the earlier missing file. Keep the probe diagnostic and fail on anomalies. Readers should use the locked status command.

[Corrected run at 7e4215b](https://github.com/Zeruik/rove-runtime/actions/runs/52200968079) passed Windows and Ubuntu. Journal fixtures passed 114 checks each, alongside 617 Windows and 606 Linux manager checks. Isolated Jazzy validated 1,000 synthetic IMU samples each way, 1,000 Temperature samples each way, 100 positive health requests and zero erroneous deliveries in the incompatible QoS control. See [scope](COMPATIBILITY.md) and [paired results](PAIRED.md). This is main branch evidence only. The shared-drive cause, reconnect behavior, real ROS 1, hardware, full candidate packaging and new release review remain open.

## Journal guard and IMU restart · main only

Run 52200968079 was for 7e4215b795c6ccc58fe31f4312fb8d560a4e2e01. The later f9b5675 changed evidence, documentation and the manifest only. Match any new candidate to its own exact CI head SHA and both jobs before promotion.

Locally the updated manager passed real archive lifecycle tests (alpha.1 and alpha.2 with runtime relaunch, Windows 615 checks and unprivileged Linux tmpfs 617). Missing current, explicit retry, rollback and interruption probes passed on Windows (187) and Linux (229 including separate injected fstatat and read ENODATA). These controlled faults did not reproduce the real shared-drive incident. The original cause remains unknown. No new distribution was built. ROS 1 remains unverified. The workflow now skips the paired benchmark by default. Validate the new restart probe from the exact workflow logs before making any claim.

## Alpha.3 release scope

[Baseline a9158cf](https://github.com/Zeruik/rove-runtime/actions/runs/52202533522) passed Windows and Ubuntu. Jazzy exchanged 1,000 synthetic IMU samples each way, detected endpoint departure, then accepted four in the next session with one skipped capture and three deliberately rejected frames. Two valid samples followed the rejected frames. These results concern controlled scenarios only. Use the release page for final SHA, candidate package evidence and checksums. The original missing-file and ENODATA events remain separate and unexplained.

## Post-alpha.3 SDK lesson

[Alpha.3](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.3) remains frozen at a5f8e3f. The [release CI](https://github.com/Zeruik/rove-runtime/actions/runs/52204052703) passed. The separate SDK lesson compiled against headers installed from the pinned Windows and Linux alpha.3 archives. Both produced identical 30-observation RVR1 bytes. Repeated record, missing input and a damaged copy were rejected. Uninstall retained the original. These examples live on main.

The first Kinet import flagged a gap because the Rove sequence begins at one. Mapping to zero-based packet numbers removed that flag. A read-only system bind failed in the first isolated lab attempt. The successful run used a disposable offline filesystem containing only the required interpreter, libraries, public application and synthetic inputs. See [scope](COMPATIBILITY.md). ROS 1, shared-drive incident causes and physical devices remain unverified. No new release or benchmark.

Independent review flagged unsafe special-file reads and late validation of arbitrary reverse samples. The example now checks bounded regular files and rejects links in its trusted working directory. POSIX tests cover FIFO, file and directory links. The isolated peer requires the exact RVR1 fixture hash and all fields before starting ROS. Concurrent directory replacement is outside the classroom trust model.

## Kinet 0.2.2 · Fixed recording

[SDK CI](https://github.com/Zeruik/rove-runtime/actions/runs/52207189858) at efb9bd1 verified the 30 SDK samples after the JSON float correction. The earlier interrupted session could not be recovered.

The Kinet 0.2.2 external CLI produced nine events and three aligned ticks. The new Rove client read the replay on Windows and Linux. A Windows text-mode probe initially accepted trailing bytes after Ctrl-Z. Binary mode corrected it. Both clients rejected all 15 malformed inputs without subscriber output. See [commands and digests](LESSON.md). No isolated Noetic runtime was present. The original DrvFS incidents are unresolved. The alpha.3 release is unchanged.

## PPC subscriber trial

[Protocol, counterexamples and 24 runs](RFC-001.md#subscriber-experiment-v1--订阅侧实验). Windows and WSL installed SDK checks passed. Review reproduced the causal flaw by inspection. Regression now requires empty rollback views and no undelivered settlement. The manual workflow adds a pinned Humble temperature check alongside Jazzy. Check results per commit before claiming compatibility. ROS 1 remains unverified. The original shared-drive incident remains unexplained. No release change.

Windows and WSL local checks swept 1–1000 ns capture jitter and two consecutive missing samples. One exact pair restored eligibility. CI keeps a 1 ns boundary case and the gap. In [run 52221406549](https://github.com/Zeruik/rove-runtime/actions/runs/52221406549) Windows and Jazzy passed. Humble rclpy 3.3.22 failed before any sample because Subscription lacks get_publisher_count. Use node.count_publishers for Humble startup only on the isolated input topic. Discovery alone cannot establish delivery. Require all reverse replies, service responses and the incompatible QoS event. Jazzy retains its matched endpoint check.

[PPC-2 results](PPC-RESULTS.md) include the complete second execution. No release candidate. [9ea3cf8 CI](https://github.com/Zeruik/rove-runtime/actions/runs/52221659176) passed Windows and Ubuntu with Jazzy IMU and Jazzy/Humble temperature after the discovery fix. This evidence applies to that prior commit. PPC-2 changes tests and documentation only. ROS 1 remains unverified.

[Slow subscriber recovery](RESUME.md) reproduced orphan registration and silent eviction on both frozen SDK installs. Source rollback, policy rejection and explicit paused discard passed Windows and WSL. The original shared-drive incident remains unexplained. No new package or tag. PPC-2 stop and ROS 1 unverified status stand. Additional Windows fault injection found orphan nodes and topics. Both index failures now roll back on Windows and WSL.

Alpha.4 candidate limits discard to explicitly registered displays. Ordinary subscriptions are protected even if paused. See [release gates](RELEASE.md). The PPC stop remains in effect. ROS 1 runtime and real hardware remain unverified.

[Noetic lab](NOETIC.md) ran after the frozen alpha.4 release. Run 52225033058 passed two sessions. The first Empty failure check accepted any service exception. Follow-up hardens the refusal check, log directory setup and timeout. No ROS 2 rerun or release.

[Noetic Master run 52226091663](NOETIC.md) passed on 918cd2d. A surviving bridge restored four lost registrations between sessions. The second peer verified ten valid samples each way, both health services and stale rejection. Offline conflicts are separately tested. No change to ROS 2, PPC defaults or release assets.

Noetic worker fault CI 52226654602 completed. Ten confirmed in session one. Session two had five confirmed, one ambiguous and four outbound samples withheld. PPC-3 preregistered before execution.

PPC-3 closed at research. Independent scoring caught a cooldown defect. Full corrected 180-cell matrix verified on Windows and WSL. Nine file pairs replayed on both. No package or release. [Evidence](PPC3-RESULTS.md).

[P3.5 and PPC-4](PPC4-RESULTS.md) verified locally on Windows and Ubuntu WSL. Fixed the freshness boundary found in independent review. 288 rows independently reconstructed. 12 local byte failures per platform. No rollout or new package. Network and production authentication are outside this study.

[RDN1](NOTIFY.md) source preview verified on Windows and WSL, including local alpha.4 cross-replay, closed reader and malformed trace regressions. Four previously accepted time inconsistencies now rejected. Linux sanitizer run matched. No release. Windows ordinary benchmark point estimates worsened despite identical executable hashes.

[Alpha.5 notification recovery](NOTIFY.md) · Windows and WSL injection results agree. The previous Linux direct writer stranded 128 bytes. The candidate can retry without replacing an existing destination. Initial DrvFS no-replace rename failed with EINVAL. The earlier unrelated uninstall incident remains unexplained. Pending gates for any release are audited packages, bidirectional migration, exact CI and hosted archive comparisons.

[N3 · Display gate](DISPLAY-ACCEPTANCE.md) · Withhold 4969d6d. Its 19/11/7/0 results stand. Revised Windows and WSL builds replay 19/19 in ordinary, hold, velocity and explicitly authorized fallback. Refusal remains 0/19. No net savings or continuous deadline result. Independent storage fault tests passed on both. Require same-head CI, old/new package migration and public archive checks before distribution.

Alpha.5 was released at 14e57a3. Both CI runs, 52234542328 and 52234546735, passed. All four hosted assets matched. [N4](CONTINUOUS.md) retains the aborted Windows attempt and the instrumented trials. Windows ordinary reached 17/19, WSL ordinary 19/19. Both stalled readers missed #8. No release from N4.

[N5](TIMER.md) · Windows normal 181/228 to 228/228 with a local waitable timer, WSL 228/228 for both. Slow consumer missed every #8. No default timer change, no release or new ROS claim. Prior ROS CI applies to the earlier tag only.

[N6](RECOVERY.md) · Windows and Ubuntu under WSL completed 18 trials. Change pairs passed recovery 6/6 and live dual-reader delivery 0/6. No release, no hard deadline guarantee. Existing alpha.5 assets and prior negative results remain frozen.

[N7](DEMAND.md) · Windows and WSL each completed three CD pairs. Requested delivery 3792 B versus 3848 B eager. Recovery 6/6 per policy. Slow live display still 13/19 every time. No new release.

D1 · [Source-only SDK and CLI](DELIVERY.md). Win and WSL local unsigned SDK subsets were archived, extracted under space-containing paths, checked byte for byte and exercised with a separately compiled reader and --trace. Eight paired-study rows reconciled. Fast 76/76, slow 50/76 live, 19 of 24 overwrites recovered, two stale refusals, 12136 vs 6112 B. No new ROS mappings, binary ABI or release. Full portable installer lifecycle and release SBOM remain pending.

D2 · [Worker SDK and CLI](WORKER.md). Windows and WSL, 16 rows. Fast 76/76, slow 50/76. Higher Windows tail latency and WSL CPU observed. Half/full requests recovered 7/8 samples respectively. Standalone examples and contention tests passed. Source only, no new release.

D3 · [WorkerSignal and CLI](WAKE.md). Windows and WSL P/E/E/P. WSL CPU gate met. Windows E2 slow 49/76, one extra stale refusal, Windows total p99 worse. No change to defaults. Full release gates pending.

D4 · [Unsigned alpha.6 development candidate](DISPLAY-LEASE.md). Both systems retained all observations. All 215 strict clears late. Not eligible for release. Verify lifecycle against the frozen alpha.5 archive using the new external manager.

D5 · D4 bcb185b native packages passed Win and WSL upgrade from alpha.5, rollback, uninstall, cross-replay and isolated SDK checks. Local evidence dist/d4/local-acceptance.json. D4 remains held. [D5 source](VISIBILITY-GUARD.md) deadline path blank observed during all 12 post-expiry stalls but 0/108 strict removals timely. Early withdrawal loses coverage. No new package or release.

D6 · [28 frozen supervisor trials and four repair runs](SUPERVISOR.md). Seven superseded paints removed in the targeted replays. Strict retirements still 0/68. Keep alpha.6 held and alpha.5 frozen. No package or ROS regression claim.

[H1](HANDOFF.md) · Windows and WSL alpha.5 C++ writers, Python paired replay and reciprocal reads. After-cancel snapshots 18/19, decline 0/19. No saving or release. D6 remains standalone.

[H2](RFC-006.md) · Windows and WSL C++ producer + Python reader. 20 confirmations, interruption after 7 repeated 7 on regrant. Optional history remains separate. No packaging, new ROS or CI claims. D6 still held.

[H3](RFC-007.md) · Both hosts confirmed all 20 after consumer restart. Unknown 7 requires explicit retry. Reopen sync barrier added after injected fsync failure. No power-loss, package or ROS claim. D6 held.

[H4](H4-ACCEPTANCE.md) · Local unsigned source kit only. Windows and WSL independently built and cross-tested. 20/20 and lesson 30/30. 7064 logical B for 20. No public release. D6 remains held.

[H4 Preview 1](LOCAL-SDK.md) · Independent unsigned source kit. Exact package and switch results in [local evidence](../evidence/h4-preview.jsonl). See the SDK prerelease for final CI and asset status. Runtime alpha.6 remains held.

[RN1](NODE-V1.md) · H4 preview published. RN1 Windows + WSL 90/96 simulated timely each, assisted 50997 vs ordinary 24427 B. Next verify producer completion and isolate receiver resources.

[RN1 completion](NODE-V1.md) · Windows + WSL sealed sessions, 90/96 timely. Fixed same-batch revocation leak. H4 two independent journals cost 591608 vs 1182284 B for eight unique rows. No release or new ROS CI.

[RWI1](WINDOW.md) · RWI1 Win/WSL verified. Full-archive checking with bounded IPC cost 204536 B for eight rows. Window-only grants cannot detect distant damage. No runtime release.

[RCS1](RCS1.md) · Concurrent readers crossed 64 and 128 on Windows and WSL. Pinned H4 migration preserved unknown 5. H4 resumed at 66. No release or new ROS CI.

[Local SDK scan](HISTORY-SCAN.md) · Full scan 4096/4096 on Windows and WSL, bounded slower and +2268 B. Integrated local SDK handoff to H4 at 131, no new release or ROS CI.

[H5](HISTORY-SCAN.md) · H5 Preview 1 local checks passed on Windows and WSL. Exact tag, CI and public checks belong to the independent SDK release record.

[RGD1](RFC-008.md) · H5 preview published. RGD1 discovery verified locally on Windows and WSL, 96 identical rows, 90 timely, +361 B. No new release.

[RFM1](RFC-009.md) · Windows and WSL verified 96 archived, 90 timely ordinary and eager, slow 12/60, rejoin 53/60 plus 5 history. Local only. No new ROS run or release. D6 remains held.

[Local SDK](RFC-010.md) · Windows / WSL staged SDK, identical 14-file manifests, old RGD1 and RFM1 regressions matched. See [evidence](../evidence/reader-isolation.jsonl). No release, no ROS run, D6 held.

[RFC 011](RFC-011.md) · 60 Windows/WSL runs. Bounded fast comparisons 24/24, slow 0 live, 59 history plus one unknown per trial. Warm all-worker burst still failed. Local source only.

[Observation v1](OBSERVATION-ACCEPTANCE.md) · Local observation SDK v1 only. Windows and WSL compiled both source packages, compared 96 and 9 history rows and retained both archives after rollback. No tag or upload. D6 held.

Observation SDK v1 preview gate added to Windows and Ubuntu CI. See the release record for external checks. No alpha.6 runtime release.

[RRH1](ROOM-FIELDS.md) · Observation SDK v1 Preview 1 published at a2879af. [CLI inventory](ENTRY-POINTS.md). RRH1 verified offline on Windows and WSL with six pinned definitions. No new release.

[MCP stdio](OBSERVATION-MCP.md) · Windows and WSL matched SDK history for two pinned synthetic RN1 snapshots. Local stdio prototype only. No registration, release or external MCP host verification.

[Independent MCP client](OBSERVATION-MCP.md#independent-client) · Node 22.23.2 on Windows queried native and WSL Python servers. Eight normal exits. No installed external MCP host tested. Development checkout only.

[Offline MCP kit](OBSERVATION-MCP.md#offline-kit) · ZIP rebuilt identically on Windows and WSL. Frozen H5 reader agreed on 105 records. No desktop host, publication or change to D6.

[MCP companion](OBSERVATION-MCP.md#sdk-companion) · 105 SDK rows, 99 exposed, four EOF sessions and eight final replies. Windows Node only. Local integration checkpoint, no new release. D6 remains held.

[RDR1](READER-RECEIPTS.md) · Windows and WSL frozen SDK, 18 invalid cases rejected each. 389 B archive plus 4393/4399 B diagnostic events. In-memory only, no publication or D6 change.

[RDJ1](RECEIPT-RESTART.md) · Seven cases per OS including five abnormal reader exits. Normal stored bytes 5640/5644 plus 1887 pipe bytes. No power-loss or live reconnect claim. D6 held, prediction off.

[RDW1](RECEIPT-WITNESS.md) · 20 deterministic classifications on each Windows and WSL, seven RDJ1 regressions each. In-memory supervisor models only file rollback. No independent durable authority, no release.

[Evidence v1](EVIDENCE-ACCEPTANCE.md) · Windows/WSL standalone CLI, pinned SDK and MCP passed locally. 6424/6422 B stored. Post-run only. No publication, external authority or D6 change.

[Live progress](LIVE-PROGRESS.md) · Windows/WSL cold queries before ack, 20 matching sampled states per platform and 14 rejections. Synchronous append delayed the loop. Local only, no release.

[RLA1](ASYNC-EVIDENCE.md) · Four rotations per OS. Reader completion earlier than sync append, CPU higher, WSL drain slower. Nonterminal prefixes, pending windows and failures retained. No new release.

[RLC1](RECOVERY-COUNTS.md) · Windows / WSL local probes recovered seven refusals only after the first cut. Ten uncertain events after storage failure. No retry or release. Shared-volume rollback remains unknowable.

[Room SDK](ROOM-SDK-ACCEPTANCE.md) · RQS1 · Identical local kits, Windows and WSL C++/Python, Windows Node for both. Higher CPU and wall time. No Linux-native Node test or public release.

Preview 2 · [Local package results](../evidence/room-preview2.jsonl) · Frozen SDK and evidence compatibility passed. Hosted verification tracked outside the tag. D6 remains held.

[Room ROS history](ROOM-ROS-HISTORY.md) · RHC1 · Equal ROS temperature fields straddle the exclusive 8 ms local deadline by 1 ns. Windows and WSL confirmed the mismatch. No live ROS test, no release.

[Room exchange](ROOM-NODES.md) · RNX1 · Offline preflight passed using eleven pinned definitions and frozen Preview 2. Node evidence pending.

[Room exchange](ROOM-NODES.md) · RNX1 · 854d59d / 52453734703 passed all three loopback steps. Two processes per distro, nine rows each way. No SDK or runtime publication.

[Room overlap](ROOM-OVERLAP.md) · RNX2 · Windows and WSL offline identity checks passed on all nine rows for each mapping. Isolated ROS runs pending.

[Room overlap](ROOM-OVERLAP.md) · RNX2 · All three isolated runs at 0703b15 matched 17 historical records with one cancelled outcome unknown per distro. Dedicated topics plus source keys required in this model.

[Shared observations](ROOM-ENVELOPE.md) · ROE1 · Windows and WSL local two-process publishers passed. Larger carrier payloads. See the completed run below.

[Shared results](ROOM-ENVELOPE.md) · b05ac3c passed all three isolated shared profiles after the dc030ca Humble failure. 17 historical matches and one cancelled unknown per profile. +1404 serialized bytes.

[RCT1](ROOM-TIME.md) · Windows and WSL each replayed 9/9. Five hints across seven transitions, three settled before expiry. Added storage, Windows CPU unresolved.

[RCP1](ROOM-PAIR.md) · Paired Windows and WSL outputs identical. Both arms 28/42 measured, 26 hold previews, 15 timely comparisons, no timely humidity checks.

[RHA1](ROOM-HINT.md) · Windows and WSL contract tests passed. Seven explicit budgets abstain. Independent verifier refused 18 mutations. No release.

[RSL1](ROOM-LIFECYCLE.md) · Unchanged Preview 2 ZIP overlay on Windows and WSL. 8 ordinary, 1 expired, 9 history. Two exercise tickets unknown. Ten trace mutations refused per platform.

[RSR1](ROOM-RESTART.md) · Scoped CI 52459067562 at c4ef0eb passed Windows and Ubuntu. Nine historical rows, five verified prior confirmations with evidence. 6908 vs 11835 logical B.

[RSC1](ROOM-RESUME.md) · Scoped native CI 52459764420 on 3197f8a. Gap 3, expiry 4, generation two took 5 and 6. Source history intact. Receipts added 211 logical bytes.

[RRC1](ROOM-CUTS.md) · Scoped CI 52460844830 at 3097095. Windows and Ubuntu each passed 12 arms and 6 bad file checks. Initial Windows serial replacement deadline miss retained.

[ROC1](ROOM-OWNER.md) · Windows 10 completed, WSL 8 then a 24 s recovery timeout, two fresh sessions completed. Eight negative copies per platform. Root cause unknown. [Parity gaps](PARITY-GATES.md). Local only.

[ROC1 / RIP1](ROOM-IPC.md) · Original WSL timeout unresolved. Windows and WSL each classified 14,400 events across both paths. RN1 p99 and throughput did not reach local reference point estimates. No ROS comparison.

[RBQ1](ROOM-BURST.md) · Windows and WSL verified 64,800. Service median fell but depth-nine delivery p99 increased on both. No ROS measurement. Original ROC1 timeout open.

[RWH1](ROOM-HANDOFF.md) · 25,920 verified responses. Immediate dispatch improved sparse delivery, regressed slow p99 and ACK p99 on both platforms. ROC1 timeout still unknown.

[RNP1](ROOM-PROFILE.md) · Windows and WSL Preview 2 overlays passed local process checks, six temperature rows and original nine-row archive. No ROS runtime, no release. RWH1 paused, ROC1 unresolved.

[RPE1](ROOM-CHANGES.md) · Windows and WSL Preview 2 passed. Eight retained of eleven, stale session refused, optional explicit restore to new head 1. ROC1 timeout open, performance branch paused.

[RPJ1](ROOM-LEDGER.md) · Windows and WSL cold inspection and explicit new-session restore passed. 7216 B including 297 B RN1. Nine damaged copies per platform rejected, eviction and unknown remain terminal. ROC1 unresolved and RWH1 paused.

[room/1](ROOM-CLI.md) · Windows and WSL verified 12 paired rows per run. No retained files in plain or events modes. History 7466 B including 517 B RN1. Cancelled three ticks refused for restore. ROC1 unresolved and RWH1 paused.

[room/1](ROOM-CLI.md) · Hosted 52467177369 attempt 1 passed Windows 2025 and Ubuntu 24.04. Workflow 41ee15b checked out source 7b6a8da explicitly. No packaged release or ROS parameter test.

[Room SDK 1.0.0-preview.1](ROOM-KIT.md) · Windows and WSL built identical 87,139 B source ZIPs. Both passed independent Preview 2 readback, guide and cancellation checks. See [local results](../evidence/room-kit.jsonl). Hosted ZIP and anonymous gates pending at this checkpoint. Run python3 -I -B -S tools/room_kit.py and python3 -I -B -S tests/room_kit.py from a clean checkout with g++.

[Room SDK 1.0.0-preview.1 published](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) · This supersedes the pending package gates above. [Attempt 1](https://github.com/Zeruik/rove-runtime/actions/runs/52468122256) tested tag commit 6f962d6109e7ed78f68468edb1bf2e6521ea4f30 on Windows 2025 and Ubuntu 24.04. Both produced the identical 87,139 B ZIP in [local results](../evidence/room-kit.jsonl), independently read 12 history rows in Preview 2, and preserved the old archive. Anonymous checks compared all six candidate files at 19d6ae0399f46cd0071aaed0fcf249a4adf3bff9 before publication and all six release downloads afterwards. Both automatic tag archives matched all 561 tracked files. Unsigned, local synthetic source only. No ROS parameter or runtime promotion.

[RQS1](ROOM-STATS.md) · Local Windows and WSL passed. Both lost-service and withheld-result cases remained unknown. Hosted check pending. No ROS 2 installation found locally.

[RQS1 hosted verification](https://github.com/Zeruik/rove-runtime/actions/runs/52469098213) · Attempt 1 for dddb83a830342fb9e7d48e04121d5f8f32c28197 passed Windows 2025 job 162316171412 and Ubuntu 24.04 job 162316171796. This resolves the pending hosted check above. Both reproduced the original Room SDK ZIP and matched the [local results](../evidence/room-stats.jsonl) after adding the separate example. The Windows guide snippet also cancelled the temperature ticket and returned humidity total 180500. Scope limited to the offline service and source audit. No ROS tests or new release.

[RAJ1](ROOM-JOB.md) · Windows and WSL verified after correcting an initial test driver quoting failure. The fixture retains 16 jobs in 24576 B. Both three and six segment interruptions are unknown. Hosted check pending.

[RAJ1 hosted acceptance](https://github.com/Zeruik/rove-runtime/actions/runs/52469990795) · Attempt 1 at 52e824369c1b078d5eeb3b65010e316ce9273070 passed on Windows 2025 (162319066145) and Ubuntu 24.04 (162319066483). Both reproduced the pinned Room SDK and matched the [local records](../evidence/room-job.jsonl) with the source additions. This resolves the pending hosted check above. The separate Windows paced CLI walkthrough observed progress, cancel_requested and finally cancelled before segment one. Only the offline job and source audit ran. No ROS action check, release or speed claim.

[Room workflow](ROOM-FLOW.md) · Local Windows and WSL passed. Identical raw RN1 bytes produced different late counts under different parameter histories. No job database until explicit start. Hosted checks pending.

[Room workflow hosted verification](https://github.com/Zeruik/rove-runtime/actions/runs/52470807381) · Attempt 1 at 870a94d172829889dac187b2c785171506cd4253 passed Ubuntu 24.04 job 162321766800 and Windows 2025 job 162321767269. This resolves the previous hosted check. The original RQS1 and RAJ1 checks and common-source workflow passed on both runners. The 517 B RN1 counterexample yielded two and zero late records per field respectively on both. Separate Windows execution of the Python guide returned humidity sum 180500 and seven progress reports, followed by a matching stored result and unknown receipt. Source only, no release or ROS test.

[RLD1](ROOM-DIRECTORY.md) · Windows and WSL passed the source overlay. Real child exits became unknown. Archive replacement invalidated the earlier dependency. Hosted run pending.

[RLD1 hosted result](https://github.com/Zeruik/rove-runtime/actions/runs/52471772657) · Attempt 1 tested 675a2ceb8905717a29c53dc7099bbc742b41eae7. Windows 2025 job 162324930601 and Ubuntu 24.04 job 162324931028 passed the scoped source audit and directory checks. Both matched the [local observations](../evidence/room-directory.jsonl), resolving the pending check. This is a local developer example. No ROS discovery, performance comparison or new release.

[Two-room application](ROOM-APP.md) · Windows and WSL passed. A and B yielded 12 and zero late observations. Only the opt-in task demo created a 12288 B database for two goals. Hosted check pending.

[Two-room hosted result](https://github.com/Zeruik/rove-runtime/actions/runs/52472662617) · Attempt 1 tested 4c625f80651af9e1c263516a9f7973f4b65d9254. Windows 2025 job 162327822504 and Ubuntu 24.04 job 162327822933 matched the [local results](../evidence/room-app.jsonl). The scoped audit and application workflow passed, resolving the pending check. No ROS test or new release. See the [sanitized Windows report](../evidence/room-app.txt).

[Room review](ROOM-REVIEW.md) · At 45bc79b, run 52472992147 job 162328919486 passed the unchanged default Noetic, Humble and Jazzy history tests. Summary fields matched 854d59d excluding run metadata. Separate Windows and WSL cold reads retained 50 files, both unknown receipts and crossed-pin refusal. No release or runtime change.

[ROS 2 GetParameters](ROOM-ROS-PARAMETERS.md) · 9893f2c passed isolated run 52473997726. Humble and Jazzy each returned two typed results for three callbacks. One deliberately delayed result remained unknown per client. All three RNX1 summaries matched baseline. No release.

[Historical ParameterEvent](ROOM-ROS-EVENTS.md) · At cabd459 run 52474819508, Humble and Jazzy each received 4/4 projected changes with only two distinct bodies. Query and RNX1 baseline summaries matched. Windows and WSL checked local history offline.

[Event provenance](ROOM-EVENT-ORIGIN.md) · dfb60ad passed isolated run 52475512447. Both ROS 2 projections retained 4/4, with 624 B reserialized and 439 B optional local files. No receipt session resolved. Query and RNX1 summaries unchanged.

[Action inventory](ROOM-ROS-ACTION.md) · 1e3a158 run 52476128434 passed room regressions. Humble and Jazzy each indexed only tf2_msgs/action/LookupTransform. No Action goals sent. No new dependencies or release.

[Room CSV](ROOM-CSV.md) · bc49d38 passed local Windows and WSL plus hosted Windows and Ubuntu run 52476955985. Preview 2 read 9 and 12 rows after exact restoration. CSV grew from 389 to 1439 B and 537 to 1938 B. Seventeen invalid inputs refused. Action remains deferred.

[Read-only preview](ROOM-PREVIEW.md) · 945b25b passed local Windows and WSL and hosted Windows and Ubuntu run 52477734152. All four prior archive summaries matched. Fifteen paired refusals. No release.

[Room SDK 1.0.0-preview.2](ROOM-KIT-2.md) · Windows and WSL passed the extracted 141354 B kit with SHA-256 7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237. The first Windows driver imported its namesake test instead of the application. Isolated driver loading now asserts the actual module path. Both systems read 12 rows in Observation Preview 2, preserved the prior 9 and exchanged 517 B histories between Room versions with 1918 B CSV. Hosted and anonymous gates pending.

[Room SDK 1.0.0-preview.2 published](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2) · Supersedes the pending checks above. [Native CI](https://github.com/Zeruik/rove-runtime/actions/runs/52478870295) tested ad036056f207bc14ee7c17c81d5b133f6e17f29a, the exact tag commit. Both [extracted kits](../evidence/room-suite.jsonl) matched local Windows and WSL. Six files on the separate asset branch at 61deec5d7f5e7b8600a033f4e62595640d0671d0 matched anonymously. The commit and tag ZIP and tar.gz each matched all 613 tracked files. All six draft and published asset digests matched. Anonymous downloads from release 502062916 matched the local bytes. Local-only, unsigned, no runtime promotion or new ROS tests. WSL emitted its existing configuration warning but exited successfully.

[Atomic parameter lab](ROOM-ATOMIC.md) · Run 52479856206 at 34d4360 passed both native ROS 2 filter checks and all nine legacy summaries. One rejection, one success and one missing response despite application per distribution. No release.

[Managed history](ROOM-MANAGED.md) · Run 52480725665 at 3989a65 passed 14 state checks per ROS 2 distribution, 9 accepted and 4 refused changes. All 11 prior summaries matched. Windows and WSL verified the archive offline. No release.

[Late room readers](ROOM-QOS.md) · Run 52481778684 at 2e9594f passed both late-reader fixtures and matched 13 earlier summaries. No release.

[Writer lifespan](ROOM-LIFESPAN.md) · 52482526826 failed on Humble writer count API. 52482969577 at 5c587ae passed both isolated ROS 2 cases with 15 unchanged prior results. No release.

[Room choices](ROOM-CHOICES.md) · 52483881121 failed warm-up on history envelope comparison. 52484252552 at 03df7e4 passed 48 classifications and retained nine summaries. No release.

[Managed session binding](ROOM-BINDING.md) · Run 52485097177 at 55c6482 passed both distributions. Each returned history 3 times, withheld data 23 times. Fifteen earlier summaries and two lifespan outcomes preserved.

[Room compatibility v1](ROOM-COMPAT-V1.md) · Offline v1 verified 19 pinned summaries and rejected five mutations on Windows and WSL. Existing run 52485097177 retained. No new native run or release.

[Two local readers](ROOM-READ-CUT.md) · Run 52486417367 at ef4fa2f passed two local-reader schedules under Humble and Jazzy. Windows and WSL verified the local fixture and 19 prior behaviors. No release.

[Late receipts](ROOM-LATE-ACK.md) · Run 52487260888 at c62928b passed both late orders in Humble and Jazzy. Windows and WSL checked the local trial and 21 prior behaviors. No release.

[Operation IDs](ROOM-OPERATIONS.md) · Run 52488104452 at d641e0d passed four sequential operation IDs on Humble and Jazzy. Windows and WSL checked the local schedule and all 23 prior behaviors. No release.

[Cancellation order](ROOM-CANCEL-ORDER.md) · Run 52488930790 at 4d4e016 passed two fixed cancellation orders and missing receipts on Humble and Jazzy. Windows and WSL verified the local test and 25 prior behaviors. No release.

[Bounded model](ROOM-MODEL.md) · 20b8858 / 52489841757 fixed premature operation receipts. Five negative records retained, 7,380 bounded traces agreed on Windows, WSL and isolated CI. All 27 prior behaviors retained.

[Receipt review](ROOM-RECEIPT-REVIEW.md) · Windows and WSL independently replayed five original failures against the fixed observer. Room preview.1 and .2 agreed on two closed archives. Saved native evidence only.

[Worker exit](ROOM-COMMIT-REVIEW.md) · Windows and WSL verified three worker exits. Body alone unknown, marker without receipt committed with caller unknown, normal history confirmed. 337/558/760 additional bytes. No native rerun.

[Supervisor restart](ROOM-SUPERVISOR-REVIEW.md) · Three old supervisor exits on Windows and WSL. Recovered committed/confirmed, unknown/unknown and committed/unknown. Same-volume evidence only, no native CI rerun.

[Late commit](ROOM-LATE-REVIEW.md) · Windows and WSL agreed on both late commits. Old caller unknown throughout. 1030 additional logical bytes per case. No native CI rerun.

[Audit review](ROOM-AUDIT-REVIEW.md) · Windows and WSL agree on partial body, partial staged commit, change during review, explicit fresh selection and truncated copy. Prior five rejections, both late orders and twelve old rows checked. No new native run.

[Package scope](ROOM-PACKAGE-SCOPE.md) · Three cached public ZIPs matched release digests, manifests and SBOM hashes. None includes the experimental OperationBook or audit_view. No new SDK, hosted run or download claim.

[Receipt rules v1](ROOM-RECEIPTS-V1.md) · Windows and WSL imported the v1 candidate beside a temporary preview.1 reader. Twelve rows, five refused bad receipts and a confirmed history. No release or native rerun.

[Cancellation v1](ROOM-RECEIPTS-V1.md) · Windows and WSL verified four persisted cancellation outcomes with the preview.1 reader. 275/511/1288/416 bytes plus prior intent and pin. No hosted or native ROS rerun.

[Receipt checkpoint](ROOM-RECEIPT-CHECKPOINT.md) · Windows Python 3.12.10 isolated three-file import passed. Both Room kits share identical reader bytes. Twelve rows read, nine cancellation files refused as RN1, five false outcomes rejected and four cancellation states confirmed against expectations. No new WSL or CI run.

[Receipt view](ROOM-RECEIPT-VIEW.md) · Windows and WSL showed committed, too-late and unknown delivery together. Repeated query preserved bytes and a substituted cancellation reply was rejected.

[Portable rollback](ROOM-PORTABLE-SWITCH.md) · Windows and WSL retained identical 12-row output across incomplete staging, candidate use and explicit rollback. Original preview.2 and evidence intact.

## Composite v1 — source checkpoint after fef5550

[Guide](COMPOSITE.md) and [failure and measurements](../evidence/composite-v1.jsonl). Windows GNU and Linux under WSL matched the map registry/DAG at 35 checkpoints after fixing tied deadlines. Both existing native checks reported 670. WSL CMake composite CTest passed. Windows CMake, hosted CI, ROS, package migration and comparative timing were not verified here. No runtime or SDK release. Next gate is capability negotiation and equal-service resource measurement. Preserve D6 refusal, paused performance and Action work, and default-off prediction.

## Capability v1 — optional local declarations

[Guide](CAPABILITY.md) · [Raw results](../evidence/capability-v1.jsonl). Windows GCC 16.2 and WSL Linux GCC 13.3 agreed with the separate registry on 10 matches and 20 refusals each. Windows also compiled and ran the guide snippet independently. Noisy paired label checks added a median 68.48 ns on Windows and 1.37 ns on WSL in the all-pass flat fixture. No end-to-end gains established. No new ROS, hosted or package qualification claimed. Next risk is concurrent demand for the same unreserved capacity. D6 and runtime alpha.6 remain held, Action and prior performance work paused, prediction off. No release.

## Derived Result v1 / source checkpoint after 8c70620

[Guide](DERIVED-RESULT.md) · [Raw evidence](../evidence/derived-result-v1.jsonl). Windows and WSL returned the same 29 events and four historical reads. Each policy computed four times and reused three times. The prefix reduced comparisons but added invalidation writes, with a slower Windows cycle. Test compilation initially failed on implicit optional conversion, fixed in the test. No new ROS or hosted qualification. Next research gate is selective invalidation under partially shared dependencies. Preserve D6 and runtime alpha.6 refusal, performance and Action pauses, prediction off and all released assets.

## Mean contract v1 / opt-in source after 0284cf1

[Scope](MEAN-CONTRACT.md) · [Evidence](../evidence/mean-contract-v1.jsonl). Windows and Linux under WSL each matched explicit decisions on 25 scenarios and 243 arithmetic combinations. Paired median extra cost over observation alone was 22.99 and 7.63 ns per call respectively. The failed identity regression is retained. No hosted CI or ROS qualification claimed. No release. Preserve D6 refusal and earlier performance negatives, prediction off and Action on hold.

## Resource policy v1 / opt-in checkpoint after 7e42574

[Guide](RESOURCE-POLICY.md) · [Evidence](../evidence/resource-policy-v1.jsonl). Windows and WSL each matched the strong policy on 53 events, including 17 unknowns. Fixed and adaptive paths allowed background budgets on the same 12 events. Candidate added two mode changes and 8 B of state. Original invalid delayed-sample fixture retained alongside corrected evidence. No actual energy or device measurement, hosted CI qualification or release. Earlier D6, Action, prediction and performance limits unchanged.

## Room SDK onboarding after c79bf80

[Room trial](START.md) · [Evidence](../evidence/room-trial.jsonl). Windows and WSL extracted and compiled both published ZIPs, read 12 rows in each direction and after rollback, restored settings in fresh sessions, refused eight incompatible profiles and a damaged copy and cleaned temporary kits. No new ROS or hosted run. D6 and alpha.6 held. No new release.

## Room starter · native verification after 5d3e9b2

[246cc48](https://github.com/Zeruik/rove-runtime/commit/246cc48768ac3a941d233a10ba308d35535dda54) · [Results](ROOM-TRIAL-MATRIX.md) · [Records](../evidence/room-trial-native.jsonl). Published ZIPs on local Windows and byte-matched kits on hosted Windows Server 2025 and Ubuntu 24.04 passed. Both wrong pins stopped. Restores kept both originals. A separate native ROS run matched the three previous RNX1 summaries. The evidence and index follow-up is documentation only. No new release, no online handshake, no fresh OS tool installation. Action pending, prediction off, D6 and runtime alpha.6 held.

## First result · after b85b2b3

[First result](FIRST-RESULT.md) · [Windows trace and WSL limitation](../evidence/first-result.jsonl). Two readers each took three ordinary samples. One mean, separate access windows, prior result superseded on same-value update. Local WSL mount failed before compile. Independent Linux acceptance pending. No new CI or release.

## Demand trial · after 671942b

[Native lesson](FIRST-RESULT.md) · External Debian 13 report on fc8f71b matches the Windows trace after LF normalization. The prior WSL mount failure remains open. [Paired demand trial](DEMAND-RESULTS.md) · Windows only, 20 fresh processes. Equal calculations and reuse. Full single-reader prefix was slower in both rounds. CPU quantization precludes a general claim. No runtime, ROS or release changes.

## After 18385e2 · Native Debian evidence

[Two released Room ZIPs](ROOM-TRIAL-MATRIX.md#debian) · Debian 13 x86-64, installed tools. Both directions preserved 12 historical rows and opened 12 fresh samples with settings only. Sequence 4 on both channels was late. Copy collisions, incomplete settings restore and a mismatched pin stopped. Both temporary kit copies were removed.

[Archive review](DEMAND-RESULTS.md) · All 20 original Debian outputs match their public summaries. The same service counts hold on Windows. Prefix wall time was higher in 9/10 Debian and 6/10 Windows pairs. No benchmark rerun. The incoming manifest omitted the Debian archive and had the previous report digest. Rebuilt the manifest after reviewing the files. WSL mount failure and the strict display gate remain open. No new ROS, Windows or hosted run, change of defaults or release.

## After 4ec77c2 · Debian history initialization

[Plan](DEMAND-INIT-PLAN.md) · [Results and offline review](DEMAND-INIT.md) · Native Debian 13 only. Linked direct allocation and mutex counters stayed at zero in four diagnostic loops. The original clear covers four 160-byte records. Both layouts passed the same slot, result, contract and lesson checks. All 160 measured processes exited cleanly, with 7,864,320 requested records per configuration. Only 3/10 cells met the paired criteria. Full-pair p99 rose in 8/8 rounds for each policy. Keep round six's 93.044 ms lazy write-first outlier. No causal attribution. No change to shipped code, normal subscription or prediction. No Windows, WSL, ROS, hosted CI or release in this stage.

## After 4ac28c0 · Native Debian clock and placement controls

[Preflight](../evidence/demand-tail-preflight.json) · [Fixed plan](DEMAND-TAIL-PLAN.md) · [All results](DEMAND-TAIL.md). The initial 32 and 48 byte link shifts yielded 0 and 64. Stopped before timing and preserved that failure. After checking all clock call positions, 16 same-program controls and 48 diagnostic processes retained equal service. The old 4.5 and 3 ns median changes were smaller than the observed 5 and 4 ns self-differences. Neither policy resolved the original scale. No attribution, no candidate, no release. Only local synthetic Debian, no current Windows, WSL, ROS or hosted CI result.

## After d2c7441 · Repository-only Room preflight / Room 仓库离线预检

[Before / 原失败](../evidence/room-offer-before.json) · [After / 修复后](../evidence/room-offer-debian.json) · [Reproduce / 复验](ROOM-OFFER.md)

The same 90 offline decisions went from 20 false refusals to zero mismatches. The four declaration directions cover two SDK versions with the same profile. On Debian 13, both pinned ZIPs compiled and three explicit restore paths preserved every original and created distinct sessions. A supplemental check caught and removed an extra iterator read. A local inventory check initially imported the same-named test module and stopped before comparing kit bytes. Using the verified tool modules confirmed both in-memory ZIPs match the published bytes. No new hosted CI, Windows, WSL or ROS run, no release.<br>
同一 90 项离线判读从误拒 20 项降到零差异。四个声明方向对应两个共用同一声明的 SDK 版本。Debian 13 上两个固定摘要的包均编译成功，三条显式恢复路径原档不变，新建独立会话。补充检查修复了多读一个候选的问题。另一次清单核对初次误导入同名测试模块，在字节比较前停止。确认工具路径后，两份内存构建结果与发布包逐字节一致。本轮未新跑托管 CI、Windows、WSL 或 ROS，未发版。

## After 03a172b · Local batch lesson / 本地批次入门

[Debian evidence / Debian 实证](../evidence/first-batch-debian.json) · GNU/Linux Debian 13 x86-64. With identical observations, age <8 ms qualified 2/3 at arrival and age <9 ms qualified 3/3. Both readers withheld current use after closure. Two clock mismatches reproduced with both SDKs. The source lesson refuses them without spending an ID. Three historical rows survived each of six opens with no byte changes. No downstream receipt, retry, new Windows, ROS, hosted CI, performance result or release.<br>
相同观测在 8 毫秒严格上限下到达时可用 2/3，在 9 毫秒上限下为 3/3，来源关闭后都停止作为当前值。两版均复现两种时序不一致。源码示例在消耗序号前拦截。六次打开各读出三条历史，字节不变。没有下游回执或重试。本轮未新测 Windows、ROS、托管 CI 或性能，未发版。

## After 8681a3d · RN1 writer compatibility / RN1 写端兼容

[Original / 原反例](../evidence/rn1-order-before.json) · [Guarded / 加检查后](../evidence/rn1-order-debian.json) · [CLI / 命令行](../evidence/rn1-order-example.json). On Debian 13 both Room previews refused 105 → 108 → 106 ns even with a matching digest. The optional writer rejects the reversal before allocating a sequence. A later batch still receives sequence 2. The first candidate also exposed a grouped-timestamp failure. The corrected writer withholds the malformed row and ends the session. Both kits retained 90 eligible and 6 late rows in 3,640 raw bytes, read the reconstructed 172-byte prior archive and rebuilt byte-identically. No new platform, ROS, performance or release claim.<br>
Debian 13 上两版均拒绝上述倒退时序，即使摘要匹配也一样。可选写端在消耗序号前拒绝倒退，新批次仍取序号 2。初版另暴露数字分组导致的时标异常，修正后阻止输出并结束会话。两版普通数据各 3,640 字节，90 条可用、6 条迟到，均能读回重建的 172 字节旧档，重建原包字节不变。未扩展平台、ROS、性能或发行结论。

## After ae08114 · RN1 after a clock restart / RN1 换钟回读

[Before / 反例](../evidence/rn1-epoch-before.json) · [Debian 13 x86-64 / 实测](../evidence/rn1-epoch-debian.json) · [Extra failures / 追加失败](../evidence/rn1-epoch-gaps.json) · [Guide / 指南](RN1-EPOCH.md). A fresh reader accepted the old first row. RNE1 rejected it before the new first row arrived. With equal evidence, ordinary explicit checks and RNE1 agreed on 14 receive decisions and 32 historical queries. Each four-row archive stayed at 204 bytes plus 161 bytes of selection and closure evidence. The earlier 180-byte file still reads as four history rows. Missing time and missing archive now stay unknown. No new Room SDK, Windows, ROS or timing result.<br>
原读端重开后接收了旧首行，RNE1 在新首行到达前即拒绝了旧行。证据相同的普通显式检查与 RNE1 在 14 次接收及 32 次历史查询中一致。每份四行档案仍为 204 字节，另有 161 字节选择与封存证据。原 180 字节档仍读出四行历史。缺时间和缺档案均修正为未知。本轮没有新的 Room SDK、Windows、ROS 或性能验证结论。

## After 4170a3f · Exact-cut import / 按指定时刻接收

[Offline check / 离线复验](../evidence/reader-window-debian.json) · On Debian 13 x86-64, ordinary RN1 with explicit caller checks and the optional reader preserved the same two original rows. At 14 ms, the 8 ms reference had expired and the 6 ms reference qualified historically. A one-nanosecond late mapping in a claimed eligible row was refused. Changing a scalar left the local seal unchanged. The 808-byte example yielded a 1,226-byte CLI report and a separate 143-byte history with an 89-byte seal. No new SDK or platform claim.<br>
原生 Debian 上的普通显式检查与可选读端均保留自建样例的两条原行。14 毫秒时，年龄 8 毫秒的引用过期，6 毫秒的引用在当时合格。声称合格但映射晚 1 纳秒的输入被拒绝。仅改原值时本地封存不变。808 字节输入得到 1,226 字节报告，另有 143 字节内存档案和 89 字节封存。未扩大发行包或平台支持范围。

## After 5aeea0e · One ns past the source range / 超出来源范围一纳秒

[Before / 反例](../evidence/reader-cut-before.json) · [Debian results / 实证](../evidence/reader-cut-debian.json) · [Guide / 指南](READER-WINDOW.md). Both readers previously admitted six impossible cuts across populated and empty windows. Only those six CLI outcomes changed among 25 fixed probes. The prior 48 checks retained their recorded outcomes. Both pinned Room SDK Python readers accepted native RN1 history through 2⁶³−1 ns and refused 2⁶³. These are offline source checks on Debian 13 x86-64. No new SDK, Windows, ROS or performance result.<br>
两种读法此前对有行与空窗共误收六例。在 25 个固定用例中仅这六个命令行结果改变。原 48 项检查结果与留档一致。两代锁定的 Room SDK Python 读端均接受 2⁶³−1 纳秒的原生 RN1 历史，拒绝 2⁶³。仅限 Debian 13 x86-64 离线源码复验，没有新 SDK、Windows、ROS 或性能结论。

## After 9bef40c · Read one selected record / 指定记录回读

[Frozen inputs / 固定输入](../evidence/record-window-before.json) · [Results / 结果](../evidence/record-window-debian.json) · [Prior checks / 原回归](../evidence/record-window-regression.json). The ordinary caller and the optional record reader agreed on 22 offline cases. The same window at 15,000,001 ns failed a 15 ms bound and passed a 16 ms bound. The initial byte comparison of the prior 48 checks failed on two historical source hashes. All outcomes matched and the two hashes matched the 9bef40c source. The prior 25 cut checks reproduced byte for byte. No new release, ROS or Windows verification.<br>
普通调用方与可选读端在 22 个离线用例中结论一致。同一份 15,000,001 纳秒窗口超过 15 毫秒上限，符合 16 毫秒上限。原 48 项检查首次整文件比对因历史报告中的两个源码摘要不同而失败。所有判定一致，实跑摘要与 9bef40c 源码一致。另 25 项边界检查逐字节复现。未发新版，未新增 ROS 或 Windows 验证。

## After 80102e6 · Scoped metadata / 限定范围的元数据

[Plan / 方案](BINDING-CACHE-PLAN.md) · [Guide / 教程](BINDING-CACHE.md) · [Ledger / 逐笔记录](../evidence/binding-cache-debian.json) · [Regression / 回归](../evidence/binding-regression.json). On Debian 13 x86-64, all 76 read results matched both ordinary controls. With 24 reads, text cost 50,602 B, compact full evidence 49,666 B and reuse 49,765 B. The fresh package test first failed on a missing build directory. The test now prepares it. Both pinned Room SDKs read the inner histories and the prior 22 and 25 checks reproduced byte for byte. No new release, Windows, ROS or timing claim.<br>
在 Debian 13 x86-64 上，76 次读取与两种普通对照结果一致。24 次读取的文本、紧凑全量及复用分别为 50,602、49,666 和 49,765 B。首次干净目录包测试因缺少构建目录失败，现已由测试入口准备。两代锁定的 Room SDK 均能读回内层历史，原 22 项和 25 项检查逐字节复现。未发布新版，没有新增 Windows、ROS 或计时结论。

## RTI1 · Offline source lesson / 离线源码示例

[Guide / 指南](../examples/result_history/README.md) · [Debian output / Debian 输出](../evidence/result-history.json). The C++17 reader reproduced 154 earlier replies across 27 groups. Partial evidence caused three false revalidations in the first prototype. Review caught four more when the epoch or calculation version was missing. All seven have regression checks. View 3 and its matching declaration were refused with minimum 4, but passed if the minimum also rolled back to 3. A full view takes 388 B plus a 20 B logical head and optional 8 B minimum. No runtime or ROS change.<br>
新入口保持原 27 组共 154 条响应。原型曾在缺少部分依据时出现三次误收。复核又发现四例，涉及缺少选择代或计算版本。七例均已修复并加入回归。第 3 代正文和声明在下限 4 时被拒绝，下限也退到 3 时则误收。满表 388 字节，另计 20 字节声明和可选 8 字节下限。不改变运行时或 ROS 接口。
