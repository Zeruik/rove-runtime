# Check a Room profile before copying history / 复制历史前核对 Room 声明

[First subscription](START.md) · [首次订阅](START.zh-CN.md) · [Version matrix / 版本矩阵](ROOM-TRIAL-MATRIX.md) · [Checker / 检查器](../tools/room_trial.py)

**Can this reader interpret the writer’s declared formats and units?** Compare the whole profile before moving a closed session. This optional check runs in a source checkout with Python 3.10+ and its standard library. The two Room SDK ZIPs do not include it. Ordinary subscriptions need no extra step.<br>
**读端认识写端声明的格式和单位吗？** 复制已关闭的会话前，可以先核对整组声明。在仓库根目录用 Python 3.10 以上版本和标准库运行。两代 Room SDK 压缩包都不含该检查器。普通订阅无需增加步骤。

## Try one declaration / 试一条声明

Pass the writer SDK version first and reader second. The fields are the Room API, parameter exchange, observation frame, history journal, temperature schema and unit, then humidity schema and unit. Use a single UTF-8 JSON array on standard input, at most 1,024 bytes including whitespace. Close the input after the array.<br>
先写写端版本，再写读端版本。六项依次为 Room 接口、参数交换、观测帧、历史日志、温度结构及单位、湿度结构及单位。标准输入只接收一个 UTF-8 JSON 数组，包含空白在内最多 1,024 字节。输入数组后结束输入。

**Bash · Debian 13 verified / 已在 Debian 13 验证**

```bash
printf '%s\n' '["room/1","RPE1","RN1","RPJ1","temperature/1 mC","humidity/1 m%RH"]' |
  python3 -I -B -S tools/room_trial.py --check-profile 1.0.0-preview.1 1.0.0-preview.2
```

**PowerShell · command example, not run in this check / 命令示例，本轮未实测**

```powershell
'["room/1","RPE1","RN1","RPJ1","temperature/1 mC","humidity/1 m%RH"]' | py -3 -I -B -S tools/room_trial.py --check-profile 1.0.0-preview.1 1.0.0-preview.2
```

`status=match` (exit 0) means the **declared** combination is reviewed. Both success and refusal leave `current=false`, `transfer=false`, `unconfirmed=unknown` and `retry=false`. The command opens no session and transfers no data. Verify the ZIP hashes and use `inspect` with the original pin on a separate copy before explicitly restoring settings. A match cannot verify the actual contents, a receipt or the time a reader first saw a sample.<br>
`status=match`（退出 0）只说明**声明**符合已审组合。通过与拒绝都保留 `current=false`、`transfer=false`、`unconfirmed=unknown`、`retry=false`。命令不打开会话，也不传输数据。仍须核验软件包摘要，对独立副本用原会话摘要执行 `inspect`，再明确选择是否恢复设置。匹配不能证明实际内容、处理回执或记录何时对读端可见。

## Use a recorded profile / 回读已有声明

Extract only the first [archived report](../evidence/room-trial-native.jsonl)’s `record.profile` field. Here we check the reverse direction. The caller supplies the two versions independently. The array itself carries neither SDK identity nor a session pin.<br>
只提取[历史报告](../evidence/room-trial-native.jsonl)首行的 `record.profile`，这次检查反向兼容。两个版本由调用方独立指定，数组本身没有 SDK 身份或会话摘要。

```bash
python3 -I -B -S -c 'import json,pathlib; row=pathlib.Path("evidence/room-trial-native.jsonl").read_bytes().splitlines()[0]; print(json.dumps(json.loads(row)["record"]["profile"]))' |
  python3 -I -B -S tools/room_trial.py --check-profile 1.0.0-preview.2 1.0.0-preview.1
```

Change the header **in the example only** to see a refusal.<br>
**仅在示例声明里**改动帧版本，观察拒绝结果。

```bash
printf '%s\n' '["room/1","RPE1","RN9","RPJ1","temperature/1 mC","humidity/1 m%RH"]' |
  python3 -I -B -S tools/room_trial.py --check-profile 1.0.0-preview.1 1.0.0-preview.2
```

| Reason on exit 2 / 退出 2 的原因 | Next step / 处理方式 |
|---|---|
| `no_common_profile` | RN9, a different unit or a changed field. Keep the original and use a reviewed reader. Never relabel data. / RN9、单位或字段不匹配。保留原档并选择已验证读端，切勿修改格式标签。 |
| `unknown_sdk` | Only Room SDK 1.0.0-preview.1 and 1.0.0-preview.2 are listed. / 仅列入上述两个完整 Room SDK 版本号。 |
| `invalid_arguments` | Supply exactly the two version strings after the flag. / 选项后仅填两个版本号。 |
| `invalid_profile` | Check UTF-8, JSON and the six strings. Pass the array alone. / 检查编码、JSON 和六个字符串，只传数组。 |
| `profile_too_large` | Check whether a whole report was piped. Never truncate to force a match. / 检查是否误传整份报告，禁止截短数据来通过检查。 |

## Evidence and reproduction / 实测与复验

[Fixed criteria / 预先固定的判据](ROOM-OFFER-PLAN.md) · [Reference commit / 参考提交](https://github.com/Zeruik/rove-runtime/commit/0915da7134633d79c25e9bec3e62c1dbeedea7ad) · [Before / 原失败](../evidence/room-offer-before.json) · [After / 改动后](../evidence/room-offer-debian.json) · [Independent checks / 独立对照](../tests/room_offer.py)

The old Python helper accepted a tuple but rejected the same strings decoded from its own JSON report. Pass Python alternatives as `[row]`, with each row a complete tuple or list. The helper returns the original canonical tuple and never assembles a profile from several rows. A plain list of six strings is valid CLI input. The Python helper needs the outer collection as well.<br>
原 Python 函数接受元组，却会误拒自身报告反序列化出的同值数组。调用 Python 函数时，用 `[row]` 传入候选集合，每行是一个完整元组或列表。函数返回原规范元组，禁止跨行拼接。命令行接收单个六字符串数组，Python 接口需要再包一层候选集合。

| Check / 检查 | Observed / 实测 |
|---|---|
| Same 90 decisions / 同一组 90 项判读 | Before, 4 accepted and 86 rejected, including 20 false refusals. After, 24 accepted and 66 correctly refused. / 原先通过 4、拒绝 86，其中误拒 20。修复后通过 24、正确拒绝 66。 |
| Breakdown / 误拒构成 | Three stored arrays × four version pairs account for 12. Mixed and duplicate alternatives account for the other 8. The stored arrays have identical contents. / 三份存档声明与四个版本组合形成 12 项，混合候选和重复候选另 8 项。三份存档中的数组内容相同。 |
| CLI / 命令行 | 13 matches including the 1,024-byte boundary, 14 refusals, then four rechecks of a fresh report. / 匹配 13 项，含 1,024 字节边界，拒绝 14 项，另用新报告复核四个方向。 |
| Published ZIPs / 已发布包 | Both original ZIPs and file inventories passed, with 16 and 24 SBOM entries. Each gave 12 ordinary samples without history and 12 with history. / 两个原包和清单均通过，物料清单分别为 16、24 项。各自普通订阅 12 条且无历史目录，另启历史模式各 12 条。 |
| Actual reopen / 实际重开 | 1→2, 2→1 and 1→1 each read 12 historical rows, restored 20/8 ms settings into a distinct 12-sample session and left original files intact. 2→2 was checked for the declaration only, with no separate restore test. / 三个方向各读历史 12 条，在新会话复用 20/8 毫秒设置并产生 12 条，原档不变。2→2 仅核对声明，未单独测试恢复。 |
| Refusal / 拒绝 | Both mismatched pins returned `pin_mismatch`. A damaged disposable RN9 copy returned `archive_mismatch`. All stopped with unknown receipts and no retry. / 两次会话摘要错配和一份损坏的 RN9 副本均按各自原因停止，回执未知，无重试。 |

Run the first command for the checks without a compiler. The second also needs the two original ZIPs in `ZIP_FOLDER` and a local C++17 g++ compiler. It compiles one example per kit in temporary folders. Neither command downloads anything. To reproduce the original failures run `python3 -I -B -S tests/room_offer.py --before` **only at the reference commit**.<br>
第一条无需编译器。第二条还需要把两个原包放入 `ZIP_FOLDER` 并准备支持 C++17 的本地 g++，在临时目录中每版各编译一次。两条命令都不下载软件。复现原失败时，**只在参考提交上**运行 `python3 -I -B -S tests/room_offer.py --before`。

```bash
python3 -I -B -S tests/room_offer.py
python3 -I -B -S tests/room_offer.py --kits "ZIP_FOLDER"
```

One additional regression surfaced in review. The first implementation consumed two alternatives even when the first was preferred. The final helper stops at the first preferred match, as the original tuple path did. This check is separate from the 90 decisions.<br>
复核还发现一次回退。第一稿在首项已经最优时仍读取了第二项。最终实现恢复了原元组路径的立即停止行为。下面的检查独立于那 90 项判读。

```bash
python3 -I -B -S - <<'PY'
import sys
sys.path.insert(0, "tools")
import room_trial as room
for decoded in (room.ROOM, list(room.ROOM)):
    offers = iter([decoded, None])
    chosen = room.negotiate("1.0.0-preview.1", "1.0.0-preview.2", offers)
    assert chosen == room.ROOM and type(chosen) is tuple
    assert next(offers) is None
print("OK")
PY
```

This run used local synthetic records on native Debian 13 x86-64, Python 3.12.16, g++ 14.2.0 and SQLite 3.55.0. It reused cached published ZIPs after verifying both hashes. There was no new Windows, WSL, ROS or hosted CI run, online handshake, performance test or release. Ordinary subscriptions and disabled prediction are unchanged.<br>
本轮仅用原生 Debian 13 x86-64 上的本地合成记录，使用 Python 3.12.16、g++ 14.2.0 和 SQLite 3.55.0。核对摘要后复用已缓存的两个发布包。本轮未新跑 Windows、WSL、ROS、托管 CI、在线握手或性能试验，未发版。普通订阅及预测默认关闭保持不变。
