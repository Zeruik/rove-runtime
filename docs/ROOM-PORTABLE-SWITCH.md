# Portable reader rollback / 便携消费端回退

[Reproduction](../tests/room_portable_switch.py) · [Results](../evidence/room-portable-switch.jsonl) · [CLI](ROOM-RECEIPT-VIEW.md)

Run from the checkout with Python 3, g++ and the two [cached Room preview ZIPs](ROOM-AUDIT-REVIEW.md). The test builds a synthetic archive once per platform and uses temporary folders containing spaces and Chinese characters. No downloads or global installation.

```powershell
py -3 -I -B -S tests/room_portable_switch.py
```
```sh
python3 -I -B -S tests/room_portable_switch.py
```

1. Extract the pinned Room preview.2 intact. Select its rove_observation/rove_node.py with --history and feed the preview.1 room.rn1 on stdin. Keep all evidence outside the application folders.
2. In a separate empty directory copy preview.2's rove_observation folder, LICENSE and NOTICE. Add the [pinned module](ROOM-RECEIPT-CHECKPOINT.md) inside rove_observation and room_receipt_view.py beside the folder. Verify the expected file set and hashes before choosing this directory. The test deliberately withholds the module first and checks that the original command still works.
3. Run the candidate in a fresh interpreter with the selected evidence directory as working directory. For this fixture operation 3 and cancellation 103 are cancelled. Delivery is unknown. To roll back, invoke the original preview.2 history command again. Preserve the separate receipt files for compatible readers.

在 Windows 和 WSL 上分别验证完整旧包、拒绝缺件目录、切换至完整候选、按原路径回退。每次用新进程读取同一份合成数据。十二条历史输出逐字节一致，旧包、归档和证据均未改动。旧版只读 RN1，不能解释新回执。

选择和校验逻辑位于验收脚本。候选由固定源码并排组装，未生成新发行包。未验证自动更新、系统安装器、图形界面、原生 Linux CI 或 ROS。WSL 既有配置警告保留，未更改系统。
