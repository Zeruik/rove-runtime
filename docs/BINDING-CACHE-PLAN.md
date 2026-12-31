# Reuse only an exact binding / 只复用精确匹配的选择串

[Starting tree / 起点](https://github.com/Zeruik/rove-runtime/tree/80102e6b1f108f2cf620bf3149d1b1c11b515875) · [Fixed traces and two ordinary encodings / 固定序列与两种普通编码](../tests/binding_cases.py)

**Scope / 范围** · This is a trusted offline byte comparison. Keep RQB1 and the projection unchanged. Every read still supplies its entire window, expected record ID, independently held token digest, group, source session, reader, source, clock, tick unit, epoch, exact cut and fresh local RN1 origin. Never reconstruct evidence from a received window. Never cache the answer, window, historical rows or seal. Do not apply an old token to a new projection.<br>
仅对照可信离线字节。RQB1 和窗口不变。每次读取仍提供完整窗口、预期记录编号、独立保管的选择串摘要、组、来源会话、读者、来源、时钟、刻度单位、代际、精确截止点与新的本地 RN1 身份。不从收到的窗口重建依据，不缓存答案、窗口、历史行或封存，不把旧串套在新窗口上。

## Fixed before implementing the cache / 实现缓存前固定

- **Authority / 授权范围** · One serial in-memory table per trusted session. Use three slots here, at most eight in the optional interface. Keys contain session, slot and strictly increasing per-slot generation. A grant binds a scope, external clock, exact cut and RQB1 token with its independently supplied ID and digest. Caller-assigned logical steps advance monotonically. The exclusive expiry step is separate from simulation time. Revoke explicitly or expire before reuse. Keep a generation floor after removal. Never evict a live entry on collision.<br>
  每个可信会话一个串行内存表，此处用三槽，可选接口最多八槽。键含会话、槽号与每槽递增代际。登记限定范围、外部时钟、精确截止点与另给编号和摘要的 RQB1 选择串。调用方按单调步骤推进，截止步骤本身失效，与仿真时间无关。复用前须明确撤销或到期。移除后仍保留已用代际上界，发生冲突不挤掉有效项。
- **Outcomes / 判定** · An absent, expired, revoked or out-of-scope grant supplies no token. Return unknown without fallback or automatic resend. An explicit ID, digest or payload conflict on a resolved grant is refused. Recheck every resolved read with the original record reader. A lookup hit alone proves no delivery. A fresh table after restart needs a distinct session and explicit registration. No durable revocation or proof against joint replacement.<br>
  缺少、过期、已撤销或范围不符的登记均不提供选择串，保留未知，不降级、不自动补发。命中后明确的编号、摘要或内容冲突则拒绝。每次命中都重新走原记录读端。命中不证明交付。重开表须换会话并显式登记。撤销未持久化，不能识别所有依据共同被换。
- **Loads / 负载** · Three distinct projections from Rove’s own synthetic fixtures. Read each once, twice, four times and eight times with fixed round-robin order. A separate four-round churn trace reinstalls each binding every round. Another trace exercises failures and recovery. Compare only traces with the same accepted and refused service. Exclude the failure trace from savings claims. Preserve all series even when there is no crossover.<br>
  使用 Rove 自建样例的三份不同窗口，固定轮询顺序，每份分别读 1、2、4、8 次。另有四轮频繁重登，每轮都重新登记各项。再单测失效和恢复。只比较交付及拒绝完全一致的服务。故障序列不用于宣称节省。即使未出现收益也保留所有序列。
- **Controls / 对照** · The ordinary caller already knows its grants locally and pays no registration, cancellation or acknowledgement bytes. It sends the full approved token on each authorized read, in original ASCII or a lossless compact representation. The compact form uses an ID-length byte, exact ID, eight-byte big-endian query time and the 32 original digest bytes. The frame type fixes RQB1 and sim-ms. It must round-trip byte for byte before checking. No hashing of the received payload to invent a pin. Both controls receive the same independent evidence and authority decisions as the candidate.<br>
  普通调用方在本地掌握授权，按零登记、撤销及确认字节计。每次获准读取均发送完整的原始文本或无损紧凑表示。紧凑形式含一字节编号长度、原编号、八字节大端查询时刻和原窗口的 32 字节摘要。帧类型固定 RQB1 与仿真毫秒，核验前须无损还原。不得从输入现算可信依据。普通对照和候选所用独立依据及授权决定一致。
- **Accounting / 计量** · Encode each request header as a compact ASCII JSON array and LF. Count the exact raw metadata and window after it. Replies include the length header, full canonical report, RN1 archive and seal. Cached reads pay for key, step and a separate diagnostic. Every cache grant, refusal, revoke and reply counts. Compare all report bytes, archive and seal plus the independent ordinary row and age checks. Record resolved lookups, misses, expired and revoked slots and peak retained token bytes. Exclude test code, process startup, in-memory object overhead and transport layers. No timing, RAM or network claim.<br>
  每次请求头使用紧凑 ASCII JSON 数组并换行，计入随后原样的元数据与窗口。回复含长度头、完整规范报告、RN1 档案及封存。缓存读取另计键、步骤和诊断。所有缓存登记、拒绝、撤销和回复都计入。比较每份完整报告字节、档案、封存，另用普通路径独立核验原行及年龄。记录命中、未命中、到期、撤销及峰值选择串字节。不含测试程序、进程启动、内存对象开销及传输层。不作速度、内存或网络结论。

### Byte layout / 字节布局

The fixed test harness uses these arrays followed by LF, then the stated bodies. Names in the table are placeholders. Lists preserve their order, all strings are ASCII and no optional whitespace is emitted. Fields contain the scope, clock, exact cut, expected ID and pin in that order. Read replies append the report (one JSON line), archive and seal. This is a comparison format only.<br>
固定测试将下列数组加换行并拼接所列正文。表中名称代表相应数据。列表保持顺序，字符串均为 ASCII，不加可选空白。fields 依次为范围、时钟、精确截止点、预期编号与摘要。读取回复后接单行 JSON 报告、档案和封存。此布局仅供对照。

| Step / 步骤 | Header / 头部 | Body / 正文 |
|---|---|---|
| Full or packed / 全量文本或紧凑 | `["F" or "P",fields,origin,token_B,window_B]` | Token and window / 选择串与窗口 |
| Bind / 登记 | `["B",key,step,until,fields,token_B]` | Full ASCII token / 完整文本选择串 |
| Read / 引用 | `["C",key,step,fields,origin,window_B]` | Window / 窗口 |
| Revoke / 撤销 | `["X",key,step]` | None / 无 |
| Control reply / 管理回复 | `[diagnosis]` | None / 无 |
| Ordinary reply / 普通回复 | `[archive_B,seal_B]` | All result bytes / 完整结果 |
| Cached reply / 缓存回复 | `[archive_B,seal_B,diagnosis]` | All result bytes / 完整结果 |
