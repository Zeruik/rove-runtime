# Internal receipt v1 checkpoint / 内部回执候选冻结点

[Windows evidence and file hashes](../evidence/room-receipt-checkpoint.jsonl) · [Reproduction](../tests/room_receipt_checkpoint.py) · [Format definitions](ROOM-RECEIPTS-V1.md) · [Released scope](ROOM-PACKAGE-SCOPE.md)

The original rules at 19e06f89dc0be8076285738cb3cc478776fa3467 are included in the full module at b253a0d40133e5911422a6d6a73510935e6a0f26. Use only that latter file. VERSION is 1. The new cancellation records use cancel-request/1, cancel-decision/1 and cancel-ack/1. Direct result/1, commit/1 and receipt/1 keep their prior meaning. No released Room kit includes this candidate.

## Private directory / 独立目录

Create an empty directory with a rove_observation subdirectory. Copy exactly these import files without editing installed kits. Verify all three SHA-256 values against the linked evidence. Keep the original licenses and notices with each source copy.

| File under rove_observation | Source |
|---|---|
| `__init__.py` | Room SDK 1.0.0-preview.1 or .2, same relative path |
| rove_node.py | Same ZIP, byte-identical reader in both |
| rove_receipts_v1.py | tools/rove_receipts_v1.py at b253a0d |

在新目录运行下列命令。导入只依赖这三个文件与 Python 标准库，不修改全局环境。验收外层还需仓库测试代码、g++ 和[两个已缓存的原版包](ROOM-AUDIT-REVIEW.md)。本次实际使用 Windows Python 3.12.10。

```powershell
py -3 -I -B -S -c "import sys; sys.path.insert(0,'.'); from rove_observation import rove_receipts_v1 as sdk; print(sdk.VERSION)"
```

Run `py -3 -I -B -S tests/room_receipt_checkpoint.py` from the checkout root for one isolated integration check. It builds the synthetic fixture once, checks both kit digests, exercises their common reader before adding the candidate and starts fresh interpreters for the negative evidence and cancellation reviews.

## Migration / 迁移与回退

- Preserve sealed RN1 bytes. Keep request IDs and evidence separately. Never concatenate cancellation bytes with RN1. The unchanged reader consumed 12 rows and rejected all 9 standalone cancellation files before emitting any row. This checks history parsing only.
- 原五条误报输入按保存的终态投影重放，三条无终态，两条冲突。四种取消状态和独立编号见实测记录。仅请求或缺回执不能推断已确认。错误版本拒绝，不自动重试。
- For rollback use the unchanged original reader on the original archive. Preserve new sidecars as opaque evidence. Old readers cannot explain their outcomes. No automatic downgrade or conversion.
- 本轮只验 Windows 独立目录，未重跑 WSL、原生 ROS 或托管 CI。未生成发布包。下一门槛包括固定快照选择、正式包及原生双平台干净安装与回退、精确提交 CI、许可和隐私复核、SBOM、发布校验和匿名下载。没有验证任意并发、断电或同盘共同回退。
