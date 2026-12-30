# Room read-only consumer / 只读消费端

[CLI](../examples/room_receipt_view.py) · [Test](../tests/room_receipt_view.py) · [Results](../evidence/room-receipt-view.jsonl)

Place the CLI beside the [frozen three-file package](ROOM-RECEIPT-CHECKPOINT.md), keeping the rove_observation directory. From a trusted local synthetic snapshot directory, pass the original supervisor intent digest and cancellation ID obtained before dispatch. Never derive the expected digest from the results being reviewed.

将脚本放在 rove_observation 文件夹旁。进入独立选定的合成记录目录，使用派发前保存的请求摘要和取消编号。下例中的摘要需替换为原始值。

```sh
python3 -I -B -S ../consumer/room_receipt_view.py --intent-sha256 ORIGINAL_DIGEST --cancel-id 104
```

Windows uses `py -3` in place of python3. Fixed inputs are intent, room.rn1 and request, with decision, body, commit, ack (cancellation) and receipt (history) when present. See [formats](ROOM-RECEIPTS-V1.md). The reader compares two bounded samples. Exit 2 means invalid selection, unreadable evidence or reselect. Exit 0 means a report is available. Inspect each field separately.

- result=committed 确认旧操作已有提交证据。
- cancellation=too-late 和 reason=confirmed 仅确认取消已晚。
- delivery=unknown 表示缺少可核对的历史交付回执。取消回执放错位置时另报 invalid-receipt。即使确认收到历史，也不能推断业务处理完成。

Reproduce with `python3 -I -B -S tests/room_receipt_view.py` from the checkout using the cached Room preview.1 ZIP and g++. Windows and WSL each ran one synthetic read, two unchanged queries and a wrong-receipt copy. No positive delivery test in this checkpoint. No automatic retry, GUI, package upgrade, native Linux CI, ROS or device validation. Two samples cannot detect joint rollback. The WSL configuration warning was left untouched. This internal CLI is absent from released ZIPs.
