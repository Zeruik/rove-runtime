# Rove · Observation Evidence v1 / 观测交付证据

离线源码候选，未签名。Python 3.10+ 标准库，解压到可信可写目录。示例只生成室内温湿度合成数据。不需要硬件、模型、联网或修改全局配置。默认普通订阅，预测关闭。

Unsigned development kit. Use Python 3.10+ from the extracted root. No runtime installation or desktop host. This is a post-run export of trusted reader observations. It cannot capture a crash that happens before export. Ordinary subscription works without the evidence layer.

## Try it / 运行

```text
py -3 -I -B -S examples/room_evidence.py
py -3 -I -B -S examples/room_evidence.py --save --reader ordinary --seq 2
py -3 -I -B -S examples/room_evidence.py --inspect SESSION --reader lagging --seq 2
py -3 -I -B -S examples/room_evidence.py --inspect SESSION --reader humidity --seq 3
py -3 -I -B -S tests/evidence_flow.py
```

把 SESSION 替换为第二行返回的 32 位小写会话编号。Linux 将 py -3 换成 python3。首次普通运行不落盘。--save 保存全部读者，筛选仅影响输出。目录为 build/room-evidence/SESSION。--inspect 只读，不启动新发布者。去掉 --reader 和 --seq 看全部读者。不接受文件路径。归档、回执或清单不完整时停止查询，保留目录，不重试。

Replace SESSION with the 32 lowercase hexadecimal characters printed by the save run. On Linux replace py -3 with python3. The first command writes no evidence. Saving always includes all readers even if output is filtered. Inspect is read-only. Preserve the entire session folder for inspection. A failed export may leave a partial folder. Never resume it or regenerate a missing receipt.

|Reader / 读者|Sequence / 序号|Expected observation / 预期结果|
|---|---|---|
|ordinary|2|21100 mC delivered, processing unknown / 已送达，处理确认故意丢失|
|ordinary|4|38 ms visible minus 30 ms capture reaches expiry / 已过期，未交付数值|
|lagging|2|gap plus reported history / 仅补读，实时缺口仍在|
|humidity|3|recorded, revoked reader outcome unknown / 已归档，撤销后的交付未知|

Six temperatures and three humidity samples use independent sequences. The delayed reader loses four rows to overflow and two on closure, with no per-item attribution. Five temperatures reach the ordinary reader, four are acknowledged. Humidity stops after two. Divide mC and m%RH by 1000 for °C and %RH. The observation object is always archive history. Never interpret it as a live value. Capture, visible and at use simulated nanoseconds. Local elapsed times are separate. No timing guarantees.

## Python contract / 接口

```python
from tools.observation_evidence import Scope, load
from examples.room_evidence import BASE, BODY, READERS

def inspect_temperature(session):
    scope = Scope(BODY, session, READERS)
    return load(BASE / session, scope, "ordinary", seq=2)
```

- Scope(body, session, readers) pins the RN1 body digest, session and ordered unique (name, kind) pairs. Kinds 1 and 2 only, 1–16 initial readers, generation 1. Supply expectations independently. Never substitute the whole-file hash for the body receipt.
- save(root, raw, scope, logs) validates every RDR1 packet before creating a fresh folder. It writes unchanged RN1 bytes, numbered RDJ1 journals, 72-byte RDW1 local stamps and a final canonical manifest. Reuse fails. A manifest is not a durable transaction across files. Only inspect closed, quiescent sessions.
- load(root, scope, reader, seq=None) validates the archive and selected slot. seq is a keyword. Invalid or missing journal data fails that query without silently falling back to archive-only. Other intact slots remain independently readable. Missing progress leaves same_disk missing. A partial unmarked journal tail is counted and ignored.
- query(raw, scope, reader) gives an explicit archive-only view. No delivery, send, processing or history receipt is inferred. For existing RDJ1 supply snapshot=Snapshot.read(folder). Only query accepts optional sent= with independent RFM1 pipe-write evidence. The in-process example has no pipe evidence.
- Both read APIs accept independent= for a separately retained RDW1 digest or replica= for a separately retained Snapshot. To create a digest use checkpoint(snapshot, raw, scope.binding(reader)). A second path on the same disk is not independent custody. The example does not obtain either external reference.
- RDR1 logs are ordered [elapsed_ns, event] lists by reader. Keep the original RFM1 events. After actual processing append a matching RDR1 processed event before the next read. After end, only a gap or expiry is eligible for explicit RDR1 history evidence. See examples/room_receipts.py. Never infer an acknowledgement from a later item.

## Interpretation and migration / 判读与迁移

local.delivery = delivered / expired / gap / unknown. local.processing = confirmed / not_invoked / unknown. local.history = reported / unknown. local.send = pipe_write / unknown. A local confirmation describes what the journal says. No receipt proves an external effect. A gap stays a gap after history. terminal = end / revoked / unsealed. No attempt is made to retry an unknown result.

见证字段独立于本地事实。same_disk 为 equal 只表示本地相符。独立摘要只能发现比参考记录短，完整副本才能进一步区分旧前缀和不同分支。缺失或过时的见证无法证明完整性或最新进度。文件一起回退可能与正常提前停止完全相同。即使 at_checkpoint 为 matching_committed_events，current 仍为 unknown，retry 始终为 false。

Without separate trusted custody and freshness, a matching checkpoint cannot certify current progress. A stale digest can cover an older prefix only. A full copy costs the sum of events and marks again for every retained reader, plus custody overhead. No independent durable service, power-loss protection, physical control or exactly-once guarantee is provided. Validation rechecks prefixes and is intended for small local sessions.

v1 严格匹配清单版本和格式。旧 RN1 用 query 只看归档。已有 RDR1 原始事件可经 save 导出到新目录。旧 RDJ1 用 query 加 snapshot 读取。保留旧材料，拒绝未知版本和跨会话确认。退回旧 SDK 时仅打开 archive.rn1。MCP 仍只读两份固定夹具，不接收会话路径，也不能证明读者状态。

Version 1 rejects unknown manifests and cross-session events. Never upgrade in place. Keep old inputs and export to a new directory. Roll back by reading archive.rn1 with SDK v1 history. MCP remains restricted to its two pinned fixtures. There is no integration with external desktop hosts or live ROS nodes in this kit.
