# RQS1 · Local SDK acceptance / 本地验收

[User guide](ROOM-SDK.md) · [raw results](../evidence/room-sdk.jsonl) · [RLC1 recovery](RECOVERY-COUNTS.md) · [RLA1 comparison](ASYNC-EVIDENCE.md)

## Preview 2 / 预览 2

[Final local ZIP runs](../evidence/room-preview2.jsonl) · 164912 bytes · SHA-256 `a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367`. Both operating systems independently regenerated this ZIP and verified the original core, fixed archive, normal and opt-in modes, live pause, revocation, interruption, cold query, quota, storage failure and truncated counters. Same sample count and timer boundaries as below. Windows owner wall medians were 48.21 / 148.71 ms (ordinary / evidence), CPU 15.625 / 62.5 ms. WSL wall medians were 28.16 / 207.98 ms, CPU 4.30 / 22.39 ms. Windows CPU quantization includes a zero sample. Additional work costs time. Local WSL used a Windows Node client. Hosted checks and anonymous downloads must be recorded against the final tag separately.

最终包默认不写回执，两平台均保留全部 9 条原始数据。队满拒绝 7 条、模拟写失败 10 条未知、暂停后仍只有 1 条处理确认。未接入设备。以下开发阶段数据独立保留，不得用它们替代最终包验收。

## Earlier development build / 早期开发包

The development ZIP is 162262 bytes. SHA-256 `daab7fa35a4c3b31dd53c1dfe9f5f9d0fbe502d4a28085cc62dd579d8baa641f`. Windows and Ubuntu on WSL rebuilt identical bytes, independently unpacked the kit and compiled the synthetic C++17 room publisher. Both used the same host volume. Windows Node 22.23.2 queried Windows Python 3.12.10 and WSL Python 3.12.3 via local stdio. No Linux-native Node, third-party desktop host, external witness or network test.

From an existing maintainer checkout with the pinned SDK preview and earlier evidence kit under build, run these on Windows. Use python3 on Linux. The cross-OS test harness expects Windows Node interop and the existing Ubuntu-demo distribution. The extracted SDK itself does not require those previous ZIPs. Each test uses disposable directories and an independently compiled source example.

```text
py -3 -I -B -S tools/room_bundle.py
py -3 -I -B -S tests/room_sdk.py
py -3 -I -B -S tests/room_faults.py
```

## 固定输入和成本

每个平台用全新进程依次运行关、开、开、关、关、开。两种模式的温湿度归档均与原 MCP room 固定文件的完整 SHA-256 一致。旧 SDK 实读 9 条，旧证据层独立核对三个读者的处理确认与终止状态。没有向普通模式加入计数或回执文件。表中每格取三次中位数，原始记录保留首次冷启动和所有慢样本。Windows 普通模式首次耗时 214.59 ms。

| Platform / mode | Reader finish ms | Full run ms | Python owner CPU ms | Session files B |
|---|---:|---:|---:|---:|
| Windows ordinary | 44.04 | 44.07 | 15.625 | 389 |
| Windows evidence | 56.32 | 155.64 | 31.250 | 5976 |
| WSL ordinary | 37.79 | 37.81 | 3.685 | 389 |
| WSL evidence | 53.21 | 218.72 | 20.579 | 5993 |

Timers start inside the Python coroutine before opening the SDK session. Reader finish includes launching C++, checking completion and draining the lagging reader. Full run adds close and verification. CPU excludes the C++ child, other processes, interpreter startup and separate Node queries. Windows CPU resolution was coarse. File totals include the archive, three journal pairs and both cuts when enabled. These are logical file sizes. No filesystem block, transport or general throughput inference. A held writer permits reader completion but real enabled samples cost more CPU and time. Startup, drain and context exit can still wait on storage.

## Failure and compatibility boundaries

- The ordinary temperature reader handed out five observations. Four processing confirmations, one unknown acknowledgement and one expired sample are distinct. The lagging reader reports six missing sequences. Revoked humidity stops at last acknowledgement 1. History cannot promote either to timely receipt.
- The dedicated read-only MCP profile rejects extra fields and invalid slots. The server accepts a pinned session at startup only. The history tool remains unchanged. Independent Node calls checked all three readers and clean EOF. During a deliberate pause after the first confirmation, the live prefix had one confirmation. On resuming it still had one at close. This altered workload is excluded from the table. No reason is assigned to every missed row from the confirmation count.
- A child exited with status 74 at the same pause. Reopening in a new process found the first processing receipt and no final cut. A truncated final cut retained the earlier sample only. Read-only probes left the input bytes unchanged in the verified cases.
- 同一实包独立故障验收阻塞首个日志，三个读者都完成原始输入。容量 4 时接纳 4、拒绝 7、处理确认 1，保留未结束状态。模拟回执正文写入后标记缺失，已提交 1、未知 10、处理确认 0。Windows / WSL 分别留下 145 / 146 字节未标记尾部。没有自动重试。
- 首条计数创建前失败，冷读只能看到 missing。末条少一个换行，冷读显示 invalid。两者都能看到日志里的四个处理确认，但没有最终拒绝计数，不能推成零。首次创建失败与根本没生成在本地没有可识别差异。
- 复用 10adba9 的进程退出 71 / 72 证据。首条落盘前拒绝次数未知，之后能证明当时待提交 4、拒绝 7。新实验增加了独立 C++ 源和 MCP 冷读。独立保留的末条可补本地计数丢失，但归档与见证共同回退仍不可知。没有断电实验。

The source allowlist preserves the previous SDK core files byte for byte. The tests compare the original license, inventory every file against the manifest and CycloneDX file hashes, and run the repository text checks on extracted contents. The Node library contains the required standard-library framing subset only. No installed runtime, secrets, binaries or external dependencies bundled. Local unsigned development candidate only. No new publication, ROS certification, prediction enablement or change to D6.
