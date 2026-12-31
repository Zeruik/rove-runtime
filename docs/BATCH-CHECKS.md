# From a batch marker to a reader decision / 从批次编号到读端判断

Source baseline [03a172b](https://github.com/Zeruik/rove-runtime/tree/03a172b4026f2ce3a6e75daa02dc3d65cfd4687a). This exercise uses the two original Room ZIPs named in the [starter matrix](ROOM-TRIAL-MATRIX.md). It covers their shared RN1 components. The Room profile, CLI and journal keep their original field lists.<br>
基于上方原提交，使用入门矩阵列出的两份 Room 原包。这里只验证共用的 RN1 组件。Room 特定配置、命令行和日志的字段范围不变。

## Entry mismatch / 入口不一致

Both pinned C++ headers emitted these two pairs in a first probe. The matching Python readers accepted each first row and refused each second row. Values are batch IDs and times here are synthetic ns.<br>
首次探查中，两份原包的 C++ 头文件都输出了下列两对数据。各自的 Python 读端在独立会话接受首行、拒绝次行。值为批次编号，时间为仿真纳秒。

```text
RN1 lab 3 1 100 105 41
RN1 lab 3 2 100 106 42

RN1 lab 3 1 100 105 41
RN1 lab 3 2 101 104 42
```

The first pair reuses a capture time. The second moves visibility backward. A batch reader needs strictly increasing captures and nondecreasing visibility. Preserve both original kit behaviors. Check these two constraints before calling the C++ route in the new source example only. Do not consume a sequence on refusal. A subsequent, distinct batch at capture 101, visible 105 still qualifies for sequence 2. A visibility before capture stays rejected by the original route.<br>
第一对重复采集时刻，第二对可见时刻倒退。单个批次读端要求采集时间严格递增、可见时间不倒退。保留原包行为，只在新源码示例调用 C++ 路径前检查两项条件。拒绝不消耗序号，另一批在 101 采集、105 可见仍可取序号 2。可见早于采集仍由原路径拒绝。

## Acceptance / 验收

- One local RGD1 descriptor for `/lab/batch`, kind 3, `batch/1`, unit `batch`, count 3. A wrong schema gets no recording grant. No new network endpoint or protocol.<br>
  同机仅声明上述一种能力，模式错误时不给录制许可。不新增网络或协议。
- Fixed software batches 41, 42, 43, captured at 0, 10, 20 ms, visible at 1, 18, 22 ms. Reader age must be strictly below 8 ms. Expect current, late and current at arrival. Check again at 8 ms with no new arrival. Explicitly withhold the last value after closure at 23 ms, even though its age is only 3 ms.<br>
  以上三批在可见时应分别为当前、迟到、当前。在 8 毫秒无新消息时再查，第一批到期。23 毫秒来源关闭时，最后一批仅过去 3 毫秒也停止作当前值使用。
- Confirm the source declaration, lifecycle, ordered bytes, counts, footer and process exit separately. Read all three as history only. Processing remains unknown, with no retry. A missing footer or a different but well-formed recording must not satisfy the original selection.<br>
  分别核对声明、生命周期、原始帧顺序、数量、尾标及退出结果。三条均只作历史。下游处理未知，不重试。尾标缺失或换成另一份格式完整的档案均不能通过原选择。
- Compile against each verified kit and use isolated Python processes for each generation. Read 1→2→1 and 2→1→2 without modifying originals. Keep timing, ROS, runtime releases and the trial of the formal compute directory outside this scope.<br>
  用两代已核验原包分别编译，独立 Python 进程双向交接和回退，原档不变。范围不含性能、ROS、运行时发版和实验计算能力目录。

## Additional reader choice / 补充读者选择

The first 8 ms build passed both kit checks. Keep that original exercise. For a second run change only the reader limit to 9 ms. At 8 ms the first marker is still current. At 18 ms the second marker now also qualifies. The third marker, closure, missing processing evidence and every archive byte must stay identical. This tests two different reader policies. It does not improve an 8 ms delivery score.<br>
最初 8 毫秒版本已通过双包检查，保留它的判据。第二次运行只把读者上限改为 9 毫秒。预期第一条在第 8 毫秒仍有效，第二条在第 18 毫秒也符合条件。第三条、关闭状态、处理未知以及所有归档字节均须保持一致。两种读者策略分别判读，不能用宽限后的结果改写 8 毫秒的成绩。

## Debian run / Debian 实测

[One-command lesson / 单命令入门](FIRST-BATCH.md) · [Independent test / 独立测试](../tests/first_batch.py) · [Raw decisions and bytes / 原始判定和帧](../evidence/first-batch-debian.json)

Native Debian 13 x86-64, Python 3.12.16, g++ 14.2.0, C++17 with `-O2 -Wall -Wextra -Wpedantic -Werror`. Both pinned unsigned ZIPs passed their manifests, MIT notices and SBOM checks (16 and 24 components). Each C++ build used the extracted kit's headers. A separate Python process imported the published reader from the matching ZIP. The example uses the repository's RGD1 client. No new Windows, WSL, ROS or hosted run.<br>
原生 Debian 13 x86-64 上使用上述工具链。两份已固定摘要的未签名 ZIP 通过文件清单、MIT 声明及物料清单核对，分别有 16、24 项。每次 C++ 编译使用对应原包头文件，独立 Python 进程直接从原 ZIP 导入读端。示例另用仓库的 RGD1 客户端。本轮未新跑 Windows、WSL、ROS 或托管 CI。

| Check / 检查 | Observed / 实测 |
|---|---|
| Timing / 时序 | Both stock senders emitted both invalid pairs. Both stock readers refused the second rows. The [lesson wrapper](../examples/batch_route.hpp) refused before publication. A new valid sample still took sequence 2. / 两个原写端都能发出两组异常输入，原读端均拒绝次行。示例在发布前拦截，另一条合法新样本仍取序号 2。 |
| Age / 年龄 | Strictly below 8 ms, 2/3 eligible on arrival. Strictly below 9 ms, 3/3 eligible. At 23 ms both withhold current use. No downstream receipt. / 到达时，严格小于 8 毫秒有 2/3 可用，小于 9 毫秒有 3/3 可用。第 23 毫秒均停止作当前值使用，无下游处理回执。 |
| Version / 版本 | The source graph declined `batch/2` twice before granting or opening a file. / 源码节点图面对两个版本的生产端均在授权和建档前拒绝 `batch/2`。 |
| Review / 审阅 | Absent receipt, wrong count, incomplete footer and a different intact archive all refused. Neither published reader accepted an unsealed file as complete. / 缺回执、计数不符、尾标缺失、错换完整档均被拒绝。两个发布读端均未把缺尾标的档案当作完整结果。 |
| Handoffs / 交接 | Six successful read-only opens across both directions. The same three historical rows, 172 bytes and SHA-256 in both versions and both age settings. / 双向共六次只读打开成功，均为三条历史。两版、两种年龄上限的归档均为 172 字节，摘要相同。 |

The new clock guard applies only to one route in this source example. It cannot order independent sources or repair old data. The digest identifies the RN1 bytes. Identical bytes from separate sessions do not identify a particular session, authenticate a writer or prove downstream processing. No automatic retry, hardware, prediction or performance comparison.<br>
新时序检查只覆盖源码示例的一条路径，不能为多个独立来源排序或修复旧数据。摘要对应 RN1 字节。不同会话可能产生相同内容，不能据此认定会话身份、认证写端或证明下游处理。无自动重试、硬件、预测或性能对照。
