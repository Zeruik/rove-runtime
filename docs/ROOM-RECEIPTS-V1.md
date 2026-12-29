# Internal Room receipt rules v1 / 回执核验内部候选

[Module](../tools/rove_receipts_v1.py) · [Integration check](../tests/room_receipt_candidate.py) · [Results](../evidence/room-receipts-v1.jsonl) · [Published package boundary](ROOM-PACKAGE-SCOPE.md)

No published kit contains this module. It has no test imports, file access or dispatch API. The host supplies a trusted request selection and a stable byte snapshot. The historical example now delegates its result/1 check to verify_rows. OperationBook remains a separate experimental reference and the two-pass file selection remains outside the module.

模块为内部候选。只读核对当前选定的一个操作，不维护跨调用去重表。调用方须独立保存请求身份与归档摘要，不能从待查结果中反推身份。对读取期间变化的证据仍须重新选择。未知不重试，旧会话不能认领新操作。

## Local use / 本地使用

For a temporary copy of Room preview.1 place rove_receipts_v1.py beside rove_observation/rove_node.py. Use bytes from a trusted closed synthetic history. In the checkout the module is under tools. The isolated consumer imports only the copied SDK and standard library.

```python
from rove_observation import rove_receipts_v1 as receipts

key = (session, (seal_digest, owner_generation, reader_generation), "A", 1, 2)
review = receipts.verify(key, archive_sha256, rn1_bytes, body, commit, receipt)
print(review.audit, review.caller, review.reason)
```

Session and generation IDs are 32 lowercase hex digits. The seal and archive use 64 lowercase hex digits. The original single-seal key is also accepted for the worker example. Readers A and B use positive integer epochs and operation IDs. verify consumes the complete RN1 iterator before comparing the projected rows, result, commit and optional receipt. Limits are 64 rows and 8192 bytes per blob. verify_rows is for internal callers that have already validated and projected the source.

observe(expected, recorded, versions, reply_key, status) 只接受可信状态快照。版本从 1 连续递增，pending 后可有 requested，终态为 history 或 cancelled。单独的取消请求不算取消。丢回执时审计可有结论，调用方保持 unknown。原 verify 继续核对直接 pending 到 history 的既有提交。带取消请求的记录使用下方独立入口。

## Reproduce / 复验

Use the [cached preview.1 ZIP](ROOM-COMMIT-REVIEW.md), Python 3 and g++ at the checkout root. Run `py -3 -I -B -S tests/room_receipt_candidate.py` on Windows or `python3 -I -B -S tests/room_receipt_candidate.py` on Linux.

测试外层使用旧包生成封存的十二条合成温湿度记录，独立子进程产生已提交结果。隔离消费进程只加载临时目录里的旧版 Python 包副本及新增模块。核对五个原始反例、错误编号与会话、截断记录、缺失回执和确定取消。Windows 与 WSL 均通过。未构建发行包，未测试原生 ROS 或托管 CI。尚需解决正式打包、用户选择固定版本和独立安装验收。

## Persisted cancellation / 持久取消记录

[Isolated exercise](../tests/room_cancel_candidate.py) · [Raw results](../evidence/room-cancel-v1.jsonl)

One cancellation per selected local read. Keep the expected key, cancel ID and archive digest separately from the results. The cancel ID is a positive integer below 2^63 distinct from the read ID. Use the original compact ASCII JSON encoding without whitespace or newline and lowercase SHA-256 hex over exact bytes. The stored records are ordered arrays.

- `["cancel-request/1", key, cancel_id, archive_pin]` records intent only.
- `["cancel-decision/1", request_digest, versions, commit_digest_or_null]` requires pending, requested and terminal at consecutive revisions 1 to 3. A cancelled read has no body or commit. A history decision requires the exact result/1 body and commit/1 with the three revisions.
- `["cancel-ack/1", decision_digest, answer]` confirms cancelled or too-late for that cancellation. It provides no receipt for delivery of the actual rows.

```python
view = receipts.verify_cancel(key, cancel_id, archive_sha256, rn1_bytes,
                              request, decision, ack, body=body, commit=commit)
print(view.audit, view.caller, view.reason)
```

调用方提供已核验的固定快照，缺失可选文件传空字节。仅请求时终态未知。错误版本、缺少必要证据、操作不匹配或内容截断均不能确认取消。若独立决定仍有效而仅回执丢失或损坏，保留审计结论，调用方未知。不得根据旧结果自动重发。模块不写盘，示例由单个可信写入者独占创建文件，刷新并同步，原调用端单独保存收到的回执。

| Read / cancel ID | Audit | Cancellation caller | Reason | Evidence bytes |
|---|---|---|---|---:|
| 2 / 102 | unknown | unknown | requested | 275 |
| 3 / 103 | cancelled | cancelled | confirmed | 511 |
| 4 / 104 | committed | too-late | confirmed | 1288 |
| 5 / 105 | cancelled | unknown | missing | 416 |

Bytes count request, decision, acknowledgement and any result body and commit. Add 328 bytes per case for the earlier read intent and pin. Archive, pipe traffic and filesystem overhead excluded. One writer exits after request (73), another after the cancellation decision (74). A new read-only interpreter checks the four cases against twelve preview.1 rows, with missing, truncated, wrong-version and mismatched evidence injected in memory. Only fixed local orders were tested. No joint rollback protection, physical power-loss or native ROS CI claim.

在同一旧包准备条件下，Windows 运行 `py -3 -I -B -S tests/room_cancel_candidate.py`，Linux 运行 `python3 -I -B -S tests/room_cancel_candidate.py`。WSL 既有配置警告未改动。正式打包前仍需固定快照选择、独立安装与旧包迁移、精确提交双平台 CI、许可与隐私复核、SBOM 和下载校验。当前不发版。
