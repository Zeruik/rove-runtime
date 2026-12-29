# Room CSV / 温湿度历史表格

[Built-in adapter](../tools/room_csv.py) · [Independent checks](../tests/room_csv_check.py) · [Room SDK](ROOM-KIT.md)

Use this source-tree tool to inspect a small synthetic RN1 history in a table and reconstruct the exact archive for a legacy reader. The earlier IMU CSV example handles a different record. The ROS field projection converts units, while ROE1 carries separate publisher and replay identity. This table preserves the original RN1 integers. It cannot reconstruct information outside the archive.

## Try it / 使用

From the source root, run `py -3 -I -B -S tools/room_csv.py describe` on Windows or `python3 -I -B -S tools/room_csv.py describe` on Linux. Run `tests/room_kit.py` with the same interpreter flags and g++ to create both temporary synthetic archives and verify the entire round trip. The original SDK ZIP files do not include the new adapter.

For a trusted lab archive already held as bytes called `raw`, use an expected SHA-256 hex digest called `pin` kept separately from the CSV. From Python at the repository root use the following example.

```python
from tools.room_csv import capabilities, convert

profile = "room-csv/1"
assert capabilities()["profile"] == profile
table = convert(raw, profile=profile, operation="export", pin=pin)
restored = convert(table, profile=profile, operation="restore", pin=pin)
assert restored == raw
```

CLI arguments are `room-csv/1 export SHA256` or `room-csv/1 restore SHA256`. Supply bytes over binary stdin and capture binary stdout. Text pipelines may alter line endings. Validation errors exit 2 with JSON on stderr, retry=false and empty stdout. Keep the original until verification completes. The adapter accepts no paths, module names, commands or download targets.

## Profile / 契约

A narrow [RFC 4180](https://www.rfc-editor.org/rfc/rfc4180) CSV profile with ASCII, header, commas and final CRLF. Use only the canonical exported spelling, column order and row order. Limits are 1–64 records and 16 KiB each way. Generic spreadsheet edits, quoting changes and rounded timestamps can prevent restoration. Import columns as text.

|Fields|Meaning|
|---|---|
|profile, archive_sha256, source|room-csv/1, complete RN1 digest, lab|
|clock, capture_ns, recorded_visible_ns|sim_ns, synthetic acquisition and recorded simulated visibility|
|kind, unit, value|temperature in mC or relative_humidity in m%RH, signed integer within RN1 limits|
|sequence|Per-kind RN1 number starting at 1|
|subscriber_visible_ns, processing|Both always unknown|

温度整数除以 1000 得摄氏度，湿度整数除以 1000 得相对湿度百分数，除以 100000 才得到 ROS 的比例值。此处不执行换算。模拟可见时间不证明原始订阅者已收到或处理。归档摘要不代表会话身份，也不能验证发布者。相同历史可能在不同会话中出现。

Only the built-in profile and two operations are supported. No dynamic plugin loading, live subscription, prediction, inferred receipt or ROS Action. Restoration checks the RN1 seal, ordering, ranges, canonical CSV and full expected archive digest before returning bytes. Never take the expected digest from an unverified table.

## Results / 实证

[Hosted Windows and Ubuntu](https://github.com/Zeruik/rove-runtime/actions/runs/52476955985) on bc49d38 and separate local Windows and WSL runs produced identical [archive and CSV digests](../evidence/room-csv.jsonl). This was the offline room_cli_only workflow. No ROS jobs ran.

|Fixture|RN1|CSV|Independent Preview 2 history read|
|---|---:|---:|---|
|Original 6 temperatures + 3 humidity|389 B|1439 B|9/9|
|Room guide 6 paired ticks|537 B|1938 B|12/12|

The guide archive differs from the 517 B CLI verification fixture. Sizes cover file contents alone. The 17 refusals on the nine-row fixture include wrong profile, source, clock, type, unit, sequence, receipt, digest, partial input and oversized input. Both archives round-tripped byte for byte. The independent reader compared every field using Python DictReader and the original Preview 2 reader in a separate process. The CSV takes more space in both cases.

[Read-only preview](ROOM-PREVIEW.md) · Inspect required facts and preview an entire archive before explicitly converting it.
