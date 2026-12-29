# Late receipts across activation / 重新激活后的旧回执

[Run 52487260888](https://github.com/Zeruik/rove-runtime/actions/runs/52487260888) · [Source](../tests/room_read_cut.py) · [Evidence](../evidence/room-late-ack.jsonl)

The [two-reader trial](ROOM-READ-CUT.md) keeps its original receipt path. Two additional observer books consume the same trusted callbacks in different orders. The fixture holds two first-round receipt copies in a queue through deactivation, cleanup, reconfiguration and explicit new grants. Each book has two closed entries, up to two late annotations and two second-round entries. One request per reader per activation permits the full grant (reader, epoch, sealed session ticket) to identify a request. More requests would require a separate operation ID.

两个会话的 RN1 内容相同。A 首轮读完，B 首轮撤销。两个延迟观察者关闭首轮时各自仍有两项未知。匹配的迟到回执仅注记首轮历史，原关闭快照不变。第二轮 B 已读完但未发出回执，A 因停用撤销。

|Old receipts delivered|Second-round A / B at delivery|Final A / B|
|---|---|---|
|While active, A held and B receipt suppressed|unknown / unknown|revoked / unknown|
|After stop and A's new revocation receipt|revoked / unknown|revoked / unknown|

Per observer, six incomplete or mixed-key probes were unmatched. Two duplicate and two conflicting old receipts did not replace the accepted annotations. No request re-execution. The observer operates serially. This is a controlled delay of local evidence, with two trusted threads and a single lifecycle client. No network loss measurement, authentication, persistence, general ROS concurrency or crash recovery guarantee.

Windows and WSL ran the synthetic SDK fixture and the offline comparison. Humble and Jazzy used the existing isolated room workflow at c62928b0d2f6dcda6bf1a4d33311d820af1da260 with parameters, atomic_view, managed_history, late_history and lifespan enabled. Noetic retained only the historical echo. Recheck with `python3 -I -B -S tests/room_late_ack_review.py` or Windows `py -3 -I -B -S tests/room_late_ack_review.py`. All 21 prior behaviors matched after excluding run identifiers and comparing lifespan windows and sequences separately from exact timings. All archived source data remains historical.
