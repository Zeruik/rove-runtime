# RLD1 · Explicit local directory / 显式本地目录

[RGD1](RFC-008.md) describes one producer's finite topic stream. RLD1 adds a separate application-owned view of a synthetic paired node, a sealed dataset and an answering [RQS1](ROOM-STATS.md) child. Only the service depends on the historical dataset. A new live sample never refreshes the historical source. No process list, socket, network discovery, ROS graph bridge or host agent.

## Run / 使用

Use a fresh checkout or add [room_directory.py](../examples/room_directory.py) and the matching [room_stats.py](../examples/room_stats.py) to examples in a fresh [Room SDK](ROOM-KIT.md). Existing toolchain only. On Windows use profile.exe and py -3.

```sh
g++ -std=c++17 -O2 -Iinclude examples/room_profile.cpp -o profile
python3 -I -B -S examples/room_cli.py run --history
python3 -I -B -S examples/room_directory.py SESSION PIN
```

用上一步的 session 与 history.pin 替换 SESSION 和 PIN。示例只启动自己的合成进程，核验封存档，执行一次湿度区间查询并采集一对独立的模拟样本。图中的 room 是新会话，温湿度是该节点的两个接口。archive 是数据来源，不是运行进程。stats 读指定历史，不跟随新的实时样本。没有授权外部查询、自动控制或重试。示例会关闭自己启动的进程。图读取本身不发请求。

Three JSON snapshots are printed. Use nodes for interface versions and last reports. edges records the exact dependency generation. First expect room active, archive verified and stats answered. Next room is withdrawn while the history service is still registered. Last all three are withdrawn. An expired registration or validation failure may interrupt the demonstration. Treat missing or failed snapshots as unknown.

```text
room (RNP1 + RPE1)    /room/temp mC     /room/humidity m%RH

stats (RQS1)  ──reads──>  archive (RPJ1 + RN1, session + pin)
```

## Integration contract / 集成边界

- Create Directory(ttl_ms=5000) in one owner event loop. Start empty. Register only explicit roles. The low-level register method accepts trusted declarations. The example adapters register_archive, register_stats and register_pair require verified history, an actual answer or paired RN1 rows plus a matching RPE1 revision. They derive fixed labels from the existing contracts. They do not enumerate dynamic endpoints.
- Keep the returned handle. withdraw(handle) declares removal. withdraw(handle, confirmed=False) records uncertainty. Owner ID, role, generation and session distinguish registrations. Reusing the same role and session is refused even after expiry. Up to three current entries and 32 lifetime registrations, no eviction. A new directory starts a new scope. IDs do not authenticate anyone.
- snapshot() returns a detached view. The default five-second lease uses owner monotonic time only. Equality expires it. There is no implicit renewal. A clock rollback observed by the owner makes the directory unusable. Discard it and register explicitly in a fresh scope. Directory state is in memory only.
- within_lease reflects validated or declared status at the snapshot instant. A paused, exhausted, withdrawn, expired or unknown entry is ineligible. Only return codes already delivered by the event loop for child handles owned by this example are consulted. A hung worker, an exit not yet reported or a file changed after validation can remain undetected within that interval. An existing graph is historical evidence and must not be reused as a liveness check.
- 统计连接只绑定登记时的归档代次。归档过期、注销或更换后，统计项变为 dependency_unknown。即使替代档案的 RN1 字节完全相同也不能改绑。重新连接并显式登记新会话。退出状态未知不能证明处理成功。目录仅诊断，不拦截应用自行发出的查询或改变普通订阅。预测保持关闭。

## Reproduction / 复验

Run python3 -I -B -S tests/room_directory.py from a checkout. [Test](../tests/room_directory.py) · [Local evidence](../evidence/room-directory.jsonl).

Windows 和 WSL 上分别启动真实 C++ 和 Python 子进程。强制结束测试采集进程后，状态为 unknown，原统计连接仍返回六条温度之和 123000 mC。更换归档后旧依赖失效。两种子进程重启均拒绝旧句柄。另验空图、版本错误、重复、正常注销、容量、实际等待过期与注入时钟回拨。两份历史原样保留，未创建任务库。普通入口未修改。没有吞吐、实时、ROS 2 互操作、安全认证或全规模结论。
