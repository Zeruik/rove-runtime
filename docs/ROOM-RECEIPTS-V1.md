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

observe(expected, recorded, versions, reply_key, status) 只接受可信状态快照。版本从 1 连续递增，pending 后可有 requested，终态为 history 或 cancelled。单独的取消请求不算取消。丢回执时审计可有结论，调用方保持 unknown。持久化只验证直接 pending 到 history 的既有提交格式，未定义取消落盘或通用并发恢复。

## Reproduce / 复验

Use the [cached preview.1 ZIP](ROOM-COMMIT-REVIEW.md), Python 3 and g++ at the checkout root. Run `py -3 -I -B -S tests/room_receipt_candidate.py` on Windows or `python3 -I -B -S tests/room_receipt_candidate.py` on Linux.

测试外层使用旧包生成封存的十二条合成温湿度记录，独立子进程产生已提交结果。隔离消费进程只加载临时目录里的旧版 Python 包副本及新增模块。核对五个原始反例、错误编号与会话、截断记录、缺失回执和确定取消。Windows 与 WSL 均通过。未构建发行包，未测试原生 ROS 或托管 CI。尚需解决正式打包、用户选择固定版本和独立安装验收。
