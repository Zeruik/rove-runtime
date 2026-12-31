# Room offline profile round trip / Room 离线配置声明往返

[Source before the change / 改动前源码](https://github.com/Zeruik/rove-runtime/blob/d2c74411aebda2b1966d43bd1b0b97aa65f83d52/tools/room_trial.py) · [Fixed reports / 固定报告](../evidence/room-trial-native.jsonl) · [Independent reference / 独立参考](../tests/room_offer.py)

## One gap / 单一缺口

The repository checker returns a six-string tuple and writes it to JSON as an array. Passing that field from its own report back as a single alternative fails at d2c7441. Python's tuple and list compare unequal even with identical strings. The two published Room kits omit this checker. Their readers and archives have a separate acceptance test.<br>
仓库检查器返回六个字符串组成的元组，写进 JSON 后成为数组。在 d2c7441，将报告中同一字段读回后作为一个候选传入，元组和列表的比较导致拒绝。两代 Room 已发布包均不含该检查器。包内读取和归档另行验收。

## Acceptance fixed before implementation / 实现前固定的判定

Use only Room SDK 1.0.0-preview.1 (1) and 1.0.0-preview.2 (2). All four directions 1→1, 1→2, 2→1 and 2→2 use this sole reviewed profile, in order.<br>
仅接受 Room SDK 的上述两个版本。自读、升级和降级四种方向一律逐项核对下列唯一已审组合，次序固定。

```json
["room/1","RPE1","RN1","RPJ1","temperature/1 mC","humidity/1 m%RH"]
```

| Input / 输入 | Expected result / 应有结果 |
|---|---|
| A complete tuple or a decoded array inside the Python offers / Python 候选集合内的完整元组或解码数组 | Same canonical tuple for all four directions / 四个方向均返回同一规范元组 |
| Three recorded report arrays, an unknown alternative followed by a valid one, duplicate valid alternatives / 三条存档声明、未知后接完整声明、重复完整声明 | Accept one intact reviewed row / 只选择一条完整匹配项 |
| Any one field, order, unit or case changed, two complementary partial matches, no full offer, malformed row or unknown SDK / 任一字段、位置、单位或大小写变化、两行互补、缺完整项、行形状错误或 SDK 未知 | Refuse. Never join fields across rows or silently downgrade / 拒绝，禁止跨行拼接或静默降级 |
| Repository CLI, one UTF-8 JSON profile, up to 1,024 bytes including whitespace / 仓库命令行，单条 UTF-8 JSON 数组，含空白至多 1,024 字节 | Matched declaration exits 0. Invalid input, unknown SDK or mismatch exits 2 with a reason. Never transfer, restore or retry. Receipt stays unknown / 匹配退出 0，错误退出 2 并说明原因。无传输、恢复或重试，回执仍未知 |
| Existing two-ZIP command / 原双包命令 | Check both unmodified ZIPs, inventories and MIT notices. Compile once per kit. Compare both ordinary and recorded counts, the 1→2, 2→1 and 1→1 history reads, new sessions, settings and originals with the frozen reports / 两份原包核验摘要、清单和 MIT 声明，各编译一次，按原报告核对普通与录制数量、三个历史回读方向、新会话、设置与原档 |
| Bad session pin or altered RN9 copy / 错配会话摘要或 RN9 损坏副本 | Stop with unknown receipt, no automatic retry, original unchanged / 停止、回执未知、不自动重试、原档不变 |

The reference uses independent literals and explicit field positions. It imports no profile, version list or decision from the implementation. Preserve the old failure and apply the same reference after the change. Verification uses only trusted local synthetic observations. A successful comparison checks a declaration only. It cannot authenticate a writer, determine a package's identity, validate an archive, establish live freshness or prove processing. The existing archive pin and content checks still apply.<br>
参考程序自行列出版本、字段与顺序，不引用待测实现的版本表或判定。保留原失败，修复后沿用同一判据。只用本地可信合成观测。声明匹配不能证明写者身份、软件包来源、归档内容、实时性或处理结果。原有会话摘要与内容检查必须保留。

No online handshake, new wire format, SDK repack, ROS check, benchmark or release. Preserve ordinary subscriptions, disabled prediction and all earlier findings.<br>
不做在线握手，不改传输格式，不重打 SDK，不跑 ROS 或性能对照，不发版。普通订阅、预测关闭及既有结果保持不变。
