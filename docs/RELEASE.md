# Release gate · 发布检查表

Only checked items with reproducible evidence can ship. The checked list below records the first release. Every subsequent candidate needs fresh evidence. 每次候选版本重新执行，旧勾选不代表新版通过。

- [x] Original work credited to TechABJ personally, authorized public contact zeruik@qq.com. No previous studio name, namespace, private project path, unrelated identity or fabricated signature.
- [x] Confirm GitHub login, profile display name and numeric ID. Confirm fresh target or this project's known remote and exact revision. Never force push. Block on ambiguity. This project started with no remote. Use a new standalone rove-runtime repository only. Never alter, repurpose or rename any other project. A future rename requires matching local root, remote identity and commit ancestry.
- [x] Repeat repository, package index and trademark checks. Document collisions, unresolved territories and lack of clearance. No package registration in this alpha.
- [x] Inspect source list, license, notices, dependency versions, SBOM, private files, credentials, screenshots and commit metadata. Keep local instructions local.
- [x] Match CLI, SDK, installer metadata, screenshots, release notes, version file and tag. Validate old vectors and fail-closed unknown versions.
- [x] Rebuild from a clean staged export on Windows and Linux. Run CLI, SDK, recovery, malformed input, simulated data, independent review and performance with documented workload.
- [x] Check README links, screenshots, offline installation, rollback, uninstallation and checksums. Identify unsupported integrations and platforms.
- [x] Publish only reviewed files, verify remote commit, tag, release and artifact hashes independently. Record any pending steps separately.

## 0.1.0-alpha.1 · Candidate evidence

Pre-publication checks apply to the candidate. The final remote gate is verified after publication against the hosted tag, repository ID and asset hashes. No local checklist can pre-certify an upload. Both launchers are unsigned. Do not describe SHA-256 integrity checks as code signing. See [validation](VALIDATION.md).

Remote evidence · [v0.1.0-alpha.1](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.1), repository ID 1513782751, hosted release ID 499579082. The tag matched the tested commit 8aa4f8688347f49dcf10f5167b99da9c68aac054. The unauthenticated downloads of the Linux and Windows packages, source archive and SHA256SUMS.txt matched all local bytes.

## 0.1.0-alpha.2 · Candidate gates

The [hosted run](https://github.com/Zeruik/rove-runtime/actions/runs/52195279192) corrected two MSVC build defects. Preserve the [first failure](VALIDATION.md), verify both complete archives with the actual previous package, run the optional setup UI only on isolated targets and compare all hosted hashes after upload. Unsigned alpha only. No changes to the original tag. The first-release checklist above is historical.

## Published 0.1.0-alpha.2 · 2026-12-28 UTC

Release [500185868](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.2) points to cc98fccfa8e634e42400f0d2483677a02436996c in repository 1513782751. Source and platform-specific payloads were compared. All four GitHub assets were downloaded anonymously and matched local bytes. Unsigned prerelease. The release notes retain the WSL shared-drive test failure and distinguish desktop isolation from an actual sign-in.

|Asset|Bytes|SHA-256|
|---|---:|---|
|Windows x86_64 ZIP|2592844|9e9dea1ac2516e830678e39f305c246e8fa19633b169405139bd8c60628e9ee7|
|Linux x86_64 tar.gz|700453|be2e228cd3a4aa62f73817c2a6009007ad912cd4589bf84e20e3c0de57fc7c26|
|Source ZIP|649013|e5d5ecd5bc835c6c815d5ee0d4437158a60ef30cfab079e937edddbd6dfe6541|
|SHA256SUMS.txt|329|7b76bb5af163fd5853e55bcb4910de1354ff5c50303c442713a14abff76267bb|

## 0.1.0-alpha.3 · Publication gate

Require exact CI head and tag equality, isolated archive lifecycles from pinned alpha.2, original recording preservation, independent privacy review of tracked files, visuals and archive contents, dependency notices and SBOM. Check both automatic GitHub source formats against the tag and verify hosted asset hashes before announcing. CI logs and release notes remain separate from the immutable source tree. Historical screenshots are labeled. No binary or tag signature is claimed.

## 0.1.0-alpha.4 · Candidate gates

Require an exact tested commit, both complete alpha.3 upgrade paths, SDK compilation against installed headers, isolated Jazzy display and archive verification, full manifest and licensing checks. Compare both GitHub source archives against the reviewed tree and all hosted assets against local SHA-256. Unsigned. Keep historical evidence and frozen tags intact. Record final results outside this immutable tree.

## 0.1.0-alpha.5 · Candidate gates / 候选门槛

- Verify account and repository identity, exact commit and tag, native and ROS 2 CI, and the isolated Noetic job independently. The adapter labs ship as source only.
- Audit the entire tagged tree, screenshots, metadata, licenses, SBOM, compressed packages and both GitHub automatic source formats. Compare every public attachment to its reviewed SHA-256 digest via anonymous download. No signature is claimed.
- Independently install Windows and Linux packages, upgrade from alpha.4, exercise the installed SDK and rove-notify, check byte caps, interruption recovery and old-format replay, roll back, uninstall and preserve recordings.
- Keep the 2°C step miss, the earlier PPC failures and the Windows timing variation in the evidence. Record results against the exact tested commit outside this immutable checklist. Keep older releases unchanged.

逐项核验账号、候选提交、标签、隔离 CI、隐私与许可、双平台实包升级回退、原始记录保护及匿名下载摘要。保留历次负结果。未完成验收前不声明正式发布。

## Alpha.6 development candidate · held

Require exact source and binary hashes, SBOM, both lifecycle runs, CI and independent review. [D4](DISPLAY-LEASE.md) strict clear gate failed. No tag or release. Keep alpha.5 assets frozen.

Observation SDK v1 preview requires pinned H5 and observation ZIP tests, cross-read, explicit gap and unknown accounting, both exact-SHA workflows, tree and hosted archive checks. Publish only as a separate unsigned source prerelease. D6 remains held.

Observation SDK 1.0.0-preview.2 · Pin the source ZIP, validate the unchanged preview 1 core and older receipt reader, run native stdio acceptance and fault probes on both hosted OS images. Verify both workflows on the same SHA, both generated source formats and all anonymous downloads. No runtime release.

[Room SDK 1.0.0-preview.2](ROOM-KIT-2.md) · Require identical deterministic ZIP, bilingual guide, file SBOM, pin and archive verification, isolated native builds on both hosted platforms, kit migration and prior reader checks. Verify candidate attachments anonymously, compare both automatic tag trees and recheck every published attachment. Keep the runtime and all earlier releases frozen.
