# Room recovery packaging decision / 恢复能力与发行范围

**Hold at source e82e2df7e6df929db880a1b1cdd52343b7861ee7.** The five erroneous receipts concerned the local experimental OperationBook. The reviewed SDK ZIPs never shipped that class. This result does not establish a defect in those SDKs.

**只保留开发检查点。** 发布包可提供旧归档输入，单独解包不能运行本轮恢复审计。未创建新版本、标签或发行附件。以下核对仅针对命名 ZIP，GitHub 自动源码归档另计。

| Asset / 附件 | ZIP entries / 文件数 | Scope / 范围 |
|---|---:|---|
| [Observation SDK v1 preview.2](https://github.com/Zeruik/rove-runtime/releases/tag/sdk-observation-v1-preview.2) | 32 | Old observation reader / 原观测读取器 |
| [Room 1.0.0-preview.1](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.1) | 18 | Profile and history / 配置与历史 |
| [Room 1.0.0-preview.2](https://github.com/Zeruik/rove-runtime/releases/tag/room-sdk-v1.0.0-preview.2) | 26 | Room application / 双源应用 |

[Inventory and hashes](../evidence/room-package-scope.jsonl). Cached ZIP digests matched GitHub release metadata. Each was extracted separately with [unpack](../tests/observation_package.py). Manifest and SBOM file hashes agreed. Check for [OperationBook](../tests/room_read_cut.py) and [audit_view](../examples/room_supervisor_review.py) definitions and the commit, supervisor, late and audit review scripts. All were absent. [Room packaging](../tools/room_suite.py) still emits preview.2 with an explicit file list. No fresh anonymous download was performed.

[Old suite evidence](../evidence/room-suite.jsonl) at ad03605 recorded twelve rows through the old reader, nine legacy rows and rollback on Windows and Linux. [Checkout review](ROOM-AUDIT-REVIEW.md) at e82e2df recorded both Room kits, three unconfirmed and two conflicting replies and unchanged synthetic originals on Windows and WSL. These records were checked offline. No hosted run was listed for e82e2df at review time. The existing room application workflow exercises the old suite and does not launch this checkout review. No new native ROS evidence.

原有限模型只覆盖一名读者、两个操作编号、最多一次重开和四个事件。进程试验使用固定顺序。不能推断任意并发、掉电或同盘共同回退可靠性。迟到提交只更新旧操作审计，丢失回执保持未知，禁止自动重试。保留历史失败与运行时拒发决定。

## Before a standalone preview / 独立发行前

1. Isolate reusable code from tests, repository-relative imports, cached ZIP assumptions and temporary fixtures. Document immutable request selection and unavailable hard links. 把用户入口与故障注入分离，提供脱离项目树的只读安装样例。
2. Pin a distinct package version and test the exact extracted payload on clean Windows and native Linux. Check old readers, the five rejects, original bytes and the two ordered handoffs. 记录精确提交与工作流，旧 ROS 记录只作历史参考。
3. Review the new source tree, automatic source archives, attachments, licenses, SBOM, privacy and checksums. Verify anonymous retrieval before claiming availability. 新包未满足上述门槛，旧版保持原样。
