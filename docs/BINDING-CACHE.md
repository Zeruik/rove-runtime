# Reuse an offline selection / 离线复用同一份选择依据

**Keep ordinary reads as the default.** In the most repetitive fixed trace, reuse saved 111 B on requests against the compact full-evidence control. Replies cost 210 B more. The complete exchange grew by **99 B**.<br>
**普通读取仍是默认路径。** 在预先固定、复用次数最多的一组中，相比每次都带齐依据的紧凑对照，复用使请求少了 111 B，回复多了 210 B。整个交接共**增加 99 B**。

[Original record check / 原记录核验](RECORD-WINDOW.md) · [Frozen plan / 预先固定的方案](BINDING-CACHE-PLAN.md) · [Implementation / 实现](../tools/binding_cache.py) · [Measured cases / 实测序列](../evidence/binding-cache-debian.json)

## Try one window / 动手读一份窗口

Run from the trusted source root on Linux with Python 3.10+ and the standard library. The [synthetic file](../examples/reader-window.json) is read only. The token and the verifier’s expected ID and digest are fixed teaching constants. In use the verifier must keep its own expectations separately. Never derive those expectations from the incoming window or a cache entry.<br>
在可信 Linux 源码根目录使用 Python 3.10 以上版本及标准库运行。只读[合成文件](../examples/reader-window.json)。示例固定了选择串及核验方预期的编号和摘要。实际使用时核验方须独立保管预期值，不能从收到的窗口或缓存项反推。

```sh
python3 -I -B -S - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from tools.binding_cache import BindingCache

raw = Path("examples/reader-window.json").read_bytes()
token = "RQB1:item-a:sim-ms:14:105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca"
expected = dict(scope=("paper", "box", "review", "light"),
                clock=("paper-us", "us", 6), at_ns=14_000_000, record_id="item-a",
                binding_pin="5898a233fbbd8efdb631fce9ab1fb8652aa3a4279183ede088f8d68210c96e9a")
table = BindingCache(session=41, capacity=1)
key = (41, 1, 1)
print(table.bind(key, 1, until=9, binding=token, **expected))

def inspect(step):
    lookup, answer = table.read(key, step, raw, origin=(32, 8, step), **expected)
    print(lookup, answer.report["state"], answer.report["reason"], answer.index is not None)

inspect(2)
inspect(3)
print(table.revoke(key, 4))
inspect(5)
PY
```

Expected output / 预期输出

```text
bound
hit history exact_cut True
hit history exact_cut True
revoked
revoked unknown missing_record_evidence False
```

The two successful reads use different local RN1 origins. The final boolean indicates whether an index was built. Revocation removes the selection from the table. A later call returns no rows or index, even with identical window bytes. Prior copies already held by a reader remain historical.<br>
两次成功读取各自使用新的本地 RN1 身份。最后一列表示是否生成索引。撤销会移除登记的选择串。此后即使传入完全相同的窗口，也得不到行或索引。读者已保留的副本仍是历史记录。

## When a lookup is allowed / 何时可引用

- **Key / 键** · One trusted caller serializes operations. Use a positive 31-bit table session, a one-based slot (three by default, up to eight) and a positive 31-bit generation. Use a new session on restart. The caller owns session uniqueness and assigns a fresh local RN1 origin per read. The table cannot detect reuse of the entire identity after memory loss.<br>
  可信调用方串行操作。键含正 31 位表会话号、从 1 开始的槽号（默认三槽，最多八槽）及正 31 位代际。重启须换表会话。调用方负责会话唯一性，并为每次读取分配新的本地 RN1 身份。内存丢失后整套身份被复用，表本身无法发现。
- **Scope / 范围** · Bind the group, source session, reader, source, external clock name, tick unit, epoch and exact ns cut. On every read send those fields, the independently expected ID and pin, the local origin and the full window. Each token selects one exact projection. Changing the cut or window needs its own approved selection. The original [RQB1 reader](../tools/record_window.py) checks the token and all incoming bytes again on every hit.<br>
  登记限定组、来源会话、读者、来源、外部时钟名、刻度单位、时钟代际和精确纳秒截止点。每次读取仍传这些字段、独立预期编号与摘要、本地身份和完整窗口。一串只对应一份精确投影。更改窗口或截止点须另有获准依据。每次命中都由[原 RQB1 读端](../tools/record_window.py)重新核验选择串与输入字节。
- **Time / 时间** · Session steps are nondecreasing integers from 0 to 2⁵³−1. A valid key in this session advances the table clock. At `step >= until` the entry expires before lookup. Steps are independent of the observation clock. No timer runs during inactivity. Use a higher generation after revocation or expiry. A collision cannot replace a live entry.<br>
  会话步骤是 0 到 2⁵³−1 的非递减整数。本会话内结构有效的键推进表时钟。`step >= until` 时先失效再查找。步骤独立于观测时钟，空闲期间没有定时器。撤销或到期后须提高该槽代际，冲突不能替换有效项。

| Lookup / 查找 | Record result / 记录结果 |
|---|---|
| Missing evidence, stale key, changed scope or clock rollback / 缺依据、键失效、范围改变或时钟回退 | `unknown` · No fallback, no automatic retry / 不降级，不自动重试 |
| Hit with ID, pin or content conflict / 命中后编号、摘要或内容冲突 | `rejected` · No partial result / 不返回部分结果 |
| Valid, no supported rows / 合格但无可支持的行 | `empty` · Cause remains unknown / 无法判断原因 |
| Valid with rows / 合格且有行 | `history` · Reference only, no current state or processing receipt / 仅历史引用，无当前状态或处理回执 |

A hit resolves metadata only. A digest does not authenticate a producer. Replacing a token and the independent expectation together still went undetected on a new grant. Revocation is local and in memory. No persistent anti-rollback, physical deadline or distributed agreement was tested.<br>
命中仅表示找到元数据。摘要不能认证来源。新登记时同时替换选择串及独立预期值，仍未被识别。撤销仅在本地内存生效，未验证持久防回退、物理期限或分布式一致性。

## Compare the complete exchange / 比较完整交接

[Pre-implementation commit / 事前固定提交](https://github.com/Zeruik/rove-runtime/commit/ad954359dd9168f85c7bf15613e291666571b967) · [Ordinary controls / 普通对照](../evidence/binding-baseline.json) · [Event trace / 逐笔结果](../evidence/binding-cache-debian.json) · [Reconciliation / 复核](../evidence/binding-regression.json)

Each round reads two populated windows and one legitimate empty window. The ordinary client has the same authorization decisions locally at zero setup cost. It withholds unavailable selections and otherwise sends a full token, either 86 B ASCII or 47 B packed losslessly in this fixture. Both modes retain the separate 6 B ID and 64 B pin. The previous **64 → 156 B** comparison counted selection evidence alone. Totals here include actual request and reply frames, original windows, complete reports, RN1 archives, seals and all registration, revocation and diagnostic bytes.<br>
每轮读取两份有行窗口和一份合法空窗。普通对照在本地掌握相同的授权决定，不计登记成本。不可用时不提供选择串，可用时逐次完整发送，本例为 86 B 文本或 47 B 无损紧凑表示。两者都保留独立的 6 B 编号和 64 B 摘要。此前的 **64 → 156 B** 仅计选择依据。下表计入实际序列化的请求与回复、原窗口、完整报告、RN1 档案、封存及全部登记、撤销和诊断字节。

| Reads per window / 每窗读取 | Text / 文本 B | Packed / 紧凑 B | Cache / 缓存 B | Cache − packed / 缓存减紧凑 B |
|---|---:|---:|---:|---:|
| 1 | 6,320 | 6,203 | 6,974 | +771 |
| 2 | 12,640 | 12,406 | 13,081 | +675 |
| 4 | 25,294 | 24,826 | 25,309 | +483 |
| 8 | 50,602 | 49,666 | 49,765 | +99 |
| 4, rebind every round / 每轮重登 | 25,301 | 24,833 | 27,944 | +3,111 |

At eight reads per window there were 24 lookups, 21 after the first use of a grant. The cache avoided 1,128 B of packed read tokens. Keys and steps increased read headers by 210 B. Registration and revocation requests cost 807 B. Lookup diagnostics cost 144 B and control replies another 66 B. Against text, the cache saved 837 B only at eight reads in these fixed series. Peak token content was 258 B across three slots, excluding selectors, slot state and Python object memory.<br>
每窗读取八次时共命中 24 次，其中 21 次是同一登记的再次引用。省去 1,128 B 紧凑读取选择串，键与步骤使读取头增加 210 B，登记和撤销请求占 807 B。查找诊断增加 144 B，管理回复增加 66 B。与文本相比，固定序列中仅每窗八次这一组少了 837 B。三槽选择串内容峰值合计 258 B，未计选择条件、槽状态和 Python 对象内存。

The separate interruption trace returned **4 history, 1 empty, 3 rejected, 11 unknown**. Of eight hits, three failed independent checks. One grant expired, two were revoked and five control requests failed. The totals were 26,435 B text, 26,123 B packed and 28,030 B cached. No savings claim uses these failures. All 76 reads across the six traces matched the frozen report, archive and seal bytes. The cache also sent 58 control exchanges. The 12 additional boundary probes are outside these byte totals.<br>
另测中断序列，得到 **4 次历史、1 次空窗、3 次拒绝、11 次未知**。八次命中里有三次未通过独立核验。一项登记到期、两项撤销、五次管理请求被拒。文本、紧凑与缓存分别为 26,435 B、26,123 B、28,030 B。不以失败声称节省。六组共 76 次读取的报告、档案与封存均与事前结果逐字节一致。缓存另有 58 次管理交接。另列的 12 个边界检查不计入字节对照。

## Reproduce and roll back / 复验与回退

```sh
python3 -I -B -S tests/binding_cases.py | cmp - evidence/binding-baseline.json
python3 -I -B -S tests/binding_reuse.py
```

The second command checks the frozen input hash and every result. Without original packages, `kits` is null. To repeat the package checks, set `ROOM_KITS` to an existing trusted directory with both [original Room SDK ZIPs](START.md). Keep their names and bytes unchanged. The package test needs a writable checkout. The two prior checks also require g++.<br>
第二条命令核对冻结输入摘要及逐次结果。没有原包时，`kits` 为 null。复核旧包时将 `ROOM_KITS` 设为已有的可信目录，里面放两代 [Room SDK 原始 ZIP](START.zh-CN.md)，保留文件名和字节。包测试需要可写的源码目录，另两项旧回归还需 g++。

```sh
python3 -I -B -S tests/binding_reuse.py --kits "$ROOM_KITS"
python3 -I -B -S tests/record_window.py --kits "$ROOM_KITS"
python3 -I -B -S tests/reader_cut.py --kits "$ROOM_KITS"
```

The first clean package check failed before reading a kit. The existing temporary-directory helper expected `build/` to exist. The new test now prepares that directory when `--kits` is given. On a fresh copy it completed with identical byte totals, decisions and SDK responses. Only the test file hash changed in the report.<br>
首次在干净目录核验旧包时，工具假定 `build/` 已存在，在读取原包前就失败了。新测试入口仅在指定 `--kits` 时准备目录。修正后的干净副本运行成功，字节总量、判定和 SDK 回复保持一致，报告中仅测试文件摘要改变。

On Debian 13 x86-64 with Python 3.12.16 and g++ 14.2.0, Room SDK 1.0.0-preview.1 and preview.2 each read the three populated source cases as RN1 history. The 22 earlier record cases and 25 cutoff cases reproduced their archived output byte for byte. These SDKs read the inner index only. The cache is opt-in source code. No SDK package, wire protocol, subscription or prediction default changed. No new Windows, ROS, network or timing measurement.<br>
在 Debian 13 x86-64、Python 3.12.16 和 g++ 14.2.0 下，两代 Room SDK 1.0.0-preview.1 和 preview.2 均把三份有行样例的 RN1 索引读作历史。原 22 项记录检查和 25 项截止点检查逐字节复现。旧 SDK 只读内层索引。缓存是可选源码，未改 SDK 包、线上协议、订阅或预测默认值。本轮没有新的 Windows、ROS、网络或时延实测。

To stop using the experiment, discard the table. Start a separate ordinary read only with a freshly authorized full selection. Never retry an unknown read through a weaker interface.<br>
停止试用时丢弃表即可。另起普通读取前须独立取得当前授权的完整选择依据。未知请求不得从约束更弱的入口重试。
