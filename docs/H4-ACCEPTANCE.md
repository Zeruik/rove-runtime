# H4 local integration / 本地整合验收

[Developer entry](LOCAL-SDK.md) · [Measurements](../evidence/local-sdk.jsonl).
Local unsigned source kit. No public SDK release, alpha.6 substitution,
online subscription, ROS, hardware or hard deadline claim.

## Scope

Windows and WSL independently built the same 92,989-byte source ZIP
(SHA-256 67a5f37f8fde5ac742dda918e082b7c5add0dd98e1dfb10f7c83cce4d191c930).
Each extracted the other host's copy to a new directory with spaces and
Chinese characters. All 17 entries passed the text scan. The manifest and
CycloneDX file inventory matched. MIT sources only, no compiler, Python
runtime or binaries redistributed. The compiler and interpreter are external
prerequisites. No signature or external SBOM schema certification.

The C++17 example compiled against only the extracted headers. CLI commands
ran in fresh isolated Python processes. The old lesson used the extracted
headers to record, publish, subscribe and replay 30/30 through the original
runtime, last value 21.75 °C. The separate SDK consumed the existing
30-frame teaching recording byte-for-byte, including zero variance. The
legacy example confirmed 20/20 without uploading. These are correctness
checks, with no claim of unchanged throughput.

For RQP1 snapshot mode, the caller supplies the expected digest independently.
The same verified bytes are used for receipt binding and child input. RSX1
plus the validated RVR1 echo must match in full before any credit. Truncated
or corrupt uploads returned no echo. Changing a disposable file after opening
did not change the pinned data. A valid-CRC different variance in a test
child response resulted in 0 credits, no pending item and no confirmation.
The new OPEN generation was consumed. No authentication of arbitrary processes.

The default example produced only RVR1. A separate opt-in history showed
invalidation at 308 ms, distinct hint at 800 ms, correction and observation
at 808 ms, and cancellation at 1908 ms. A missing hint grant or torn
notification failed without partial stdout. Normal consumption after the
notification failure still confirmed 20/20. H1's after-cancel refusal,
the D6 failure and forecast default are unchanged.

## Cost boundaries

Each row measures new CLI processes. Wall time includes startup and stdout.
One run per host. Logical bytes include archive reads, full upload and
echo, RQP1 credits and replies, journal reads and writes. JSON stdout is
reported separately. Excludes OS framing, binary loading and filesystem
amplification. stderr and the rejected digest probe are separate trace rows.

|Case|Logical B|stdout B Win / WSL|Wall ms Win / WSL|
|---|---:|---:|---:|
|20 samples|7064|8524 / 8483|353.8 / 567.5|
|Stop at 7 and resume|10908|8901 / 8859|678.6 / 495.5|
|30-sample lesson|10504|12646 / 12585|391.4 / 320.4|
|20 after notification error|7064|8524 / 8483|332.3 / 282.1|

20 samples cost 976 read + 976 upload + 980 echo + 480 requests +
1440 replies + 2212 journal. This adds 1956 B to H3. A successful historical
query separately reads 976 + 864 + 288 = 2128 B. One normal run and one
such query therefore consume 9192 logical B before JSON. Generating the
optional fixture from scratch also transfers 2128 B from children and writes
2128 B to files. No resource or bandwidth advantage demonstrated.

## Recovery and limits

The CLI rejected a wrong digest before touching the existing journal.
A separate SDK client abandoned receipt 1, reopened with an explicit higher
grant, rejected implicit retry and the old receipt, then confirmed the
matching retry. For the portable switch, the original H3 CLI confirmed
1–6, the new CLI 7–13, then the original H3 CLI resumed through 20 after
removing the temporary kit copy. The compiled endpoint remained separately
available. External records and progress survived. No OS installer,
cross-OS concurrent writer, power-loss or exactly-once certification.

Reproduce from the project directory with the already verified H1 lesson
archive and a new working directory. The switch check takes the H3 CLI from
790c7d4 beside its original rove_pull.py and rove_reader.py and the trusted
H2 pull executable. Never run these tests against user data.

```sh
python3 tools/sdk_bundle.py kit.zip
python3 -I -B tests/local_sdk.py kit.zip lesson-data/temperature.rvr new-run
python3 -I -B tests/local_sdk_peer.py new-run
python3 -I -B tests/sdk_switch.py new-run kit.zip old/rove_progress.py old/pull
```

中文摘要：在两平台分别构建、交换源码包，隔离编译并实测普通消费、教学旧档案、
历史授权拒绝和进度回退。回传完整档案增加成本，没有流量优势。仅为本地候选，
尚需独立平台 CI、指定 ROS 接口回归、正式包生命周期与发布资产核验。
