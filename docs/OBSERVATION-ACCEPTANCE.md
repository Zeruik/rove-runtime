# Local observation v1 / 本地观测候选验收

[Guide](OBSERVATION-SDK.md) · [Preview results](../evidence/observation-preview1.jsonl) · [Earlier local checkpoint](../evidence/observation-v1.jsonl) ·
[Dispatch limits](RFC-011.md)

Independent source preview. Unsigned source ZIP SHA-256
`55f9820509c91dfe27dd14aa1ed3873bd2cb000157d22a8527f82d683d4cfebc`.
Rebuild into a fresh path from the checkout. Use the existing locally
verified H5 ZIP. Both package hashes are pinned in the acceptance runner.

    python3 -I -B tools/observation_bundle.py build/obs.zip
    python3 -I -B tests/observation_package.py build/obs.zip H5.zip

Windows MinGW and Ubuntu under WSL produced identical source archives.
17 entries per ZIP checked locally for unexpected paths, credentials
and contact data. Manifest and file SBOM verified. Only original source
and documentation included with MIT and NOTICE. External compilers and
interpreters excluded. Unsigned. Public checks are recorded separately.

|Local test|Windows and WSL|
|---|---|
|Isolated source extraction, independent compilation and CLI|Passed using relative paths|
|Ordinary direct readers|5/6 timely temperature, 3/3 humidity in simulation time|
|Boundary age|Temperature 4 expired at exactly 8 ms, retained in archive|
|Slow test only|First callback entered and timed out. Unknown 1, overflow 4, closed 1, 5 recovered as history, zero live successes|
|H5 and v1 reading both files|96 old and 9 new RN1 rows identical field by field|
|Truncation|Both reject. H5 can emit provisional rows before failing. v1 history returns no partial list|
|Cancel before grant, revoke, early exit, existing file|Rejected or woke pending reader as specified|
|Remove temporary v1 installation and reopen via H5|Both archive hashes preserved, 9 new rows reopened|

Initial Windows MinGW linker failed with a Chinese absolute output path.
Changing to the extracted directory and compiling with relative paths
worked in a directory containing Chinese and spaces. Absolute path
support remains unverified on other toolchains. A pre-start reader
could wait indefinitely on session exit. Existing-file failure originally
surfaced only as source_incomplete. Both were corrected and checked.
The sample producer now rejects missing LF, embedded NUL and overlong
grants. An archive's own digest alone does not prove session identity.

No compatibility claim for live H5 startup, ROS interfaces, distributed
delivery or physical displays. Earlier all-thread burst loss and D6
failures stand. Final CI, public source archive and anonymous download checks belong
to the release record outside this immutable source tree.

仅作为独立学习用源码候选。普通读者默认无回调线程。慢端补读不计及时。
两个旧新程序只验证了 RN1 历史交换。未改旧发行。公开校验结果以对应预发行记录为准。
