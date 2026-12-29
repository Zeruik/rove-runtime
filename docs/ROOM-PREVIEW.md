# Check before converting / 先检查再转换

[Source](../tools/room_csv.py) · [Format](ROOM-CSV.md) · [Acceptance](../tests/room_csv_check.py)

For a trusted synthetic RN1 history, choose the built-in room-csv/1 explicitly. Ordinary subscriptions never enter this path. No plugin search, installation, external command, network or file selection. Use Python 3.10+ from the checkout root. The published ZIP files remain unchanged.

## Three decisions / 三步选择

1. Inspect `capabilities()` or run `python3 -I -B -S tools/room_csv.py describe` (Windows uses `py -3`). Choose export for RN1 to CSV and restore for CSV to RN1. Exact version only. The field lists describe this bounded lab profile.
2. Declare up to 16 required facts. Call `select(profile, operation, required)` to check the contract alone. A successful selection cannot establish data validity. Call `preview` with the entire input and separately retained original RN1 SHA-256. It runs the full conversion in memory and returns only a report. It incurs validation and conversion cost even if you choose to stop.
3. Only after reviewing the report, call `convert` explicitly with the same requirements and input. It validates again. Preserve the original separately and verify the returned digest before use.

|Manifest group|Meaning|When required|
|---|---|---|
|known|archive_sha256, lab source, sim_ns clock, kind, unit, sequence, capture_ns, recorded_visible_ns, integer value|Check every row|
|unknownOnly|subscriber_visible_ns, processing|Reject even when the explicit unknown placeholder is valid|
|unavailable|session, publisher, generation, utc_ns, variance, deadline_ns, prediction|Reject without guessing|
|Other names or versions|Outside the contract|Reject without fallback|

输入必须是已封存的 RN1 合成归档或本配置导出的规范 CSV。模拟可见时间仅来自记录。缺少时间来源、单位或来源标识时停止。实际订阅可见时间和处理结果只允许显式 unknown。要求这些事实已知时，即使输入表格本身合法也拒绝转换。摘要不能证明发布者身份或恢复不同会话。

## Python example / Python 示例

```python
from hashlib import sha256
from tools import room_csv

def check_export(raw, pin):
    request = dict(profile="room-csv/1", operation="export", pin=pin,
                   required=("unit", "capture_ns", "recorded_visible_ns"))
    report = room_csv.preview(raw, **request)
    if not report["eligible"]:
        return report, None
    output = room_csv.convert(raw, **request)
    if sha256(output).hexdigest() != report["outputSha256"]:
        raise ValueError("unexpected output")
    return report, output
```

For preview alone, stop at the report. The CLI takes binary stdin. Use `tools/room_csv.py preview room-csv/1 restore SHA256 clock unit` with the interpreter above and replace SHA256 with the original digest. Omit only the preview word for explicit conversion. Never redirect output over the input file. Use binary streams to preserve CRLF.

- Preview success returns room-preview/1 JSON with firstRecorded, counts, outputBytes and outputSha256. Limits are 16 KiB each way and 1–64 rows.
- Preview refusal returns JSON on stdout and exit 2. selected is null. fields provides header or first affected CSV record hints where available. Row 2 is the first data row. The error code remains authoritative. No raw invalid fields are echoed. For example, missing_clock_2 identifies a blank first clock, while unknown_only_processing rejects a requirement even on a valid archive.
- Conversion refusal returns JSON on stderr and no data on stdout. The consumer must check exit status. No automatic retry or inferred receipt.

## Evidence / 证据

Run `python3 -I -B -S tests/room_kit.py` with g++ in the trusted checkout. [Windows and Ubuntu run 52477734152](https://github.com/Zeruik/rove-runtime/actions/runs/52477734152) used 945b25b and room_cli_only. Separate Windows and WSL runs also passed. [New summaries](../evidence/room-preview.jsonl) match [prior archive and CSV summaries](../evidence/room-csv.jsonl) excluding run metadata. Preview 2 read 9 and 12 historical rows. Both directions matched projected size and digest. CSV still takes 1439 B for 389 B and 1938 B for 537 B.

九条样例上的 15 个预览拒绝案例与真实转换逐一比对，包括 10 个输入变体、4 个字段要求和 1 个版本不匹配。此前的 17 个转换拒绝案例也保留，覆盖面有重合。未验证通用插件 ABI、实时互通或性能提升。
