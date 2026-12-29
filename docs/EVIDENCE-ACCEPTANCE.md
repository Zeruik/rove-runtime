# Observation Evidence v1 · 本地候选验收 / Offline acceptance

[Usage and migration](OBSERVATION-EVIDENCE.md) · [Measured results](../evidence/evidence-package.jsonl)

Unsigned development ZIP `build/evidence-kit/rove-observation-evidence-v1-dev.zip`, 61681 B. SHA-256 `64630fcddb385d8b4c8f670205f91ecee24f9b4a3a4f4a2e364a8490d2e9a4ff`. The original package survived the interrupted connection unchanged. No result was recovered from the interrupted command. Only the subsequent completed runs count here.

|Platform|RN1|Stored including archive|Extra full journal copies|Three same-disk stamps included|
|---|---:|---:|---:|---:|
|Windows Python 3.12.10|389 B|6424 B|5517 B|216 B|
|Ubuntu WSL Python 3.12.3|389 B|6422 B|5515 B|216 B|

Logical file bytes only. The replica column sums the journal data and marks for all three readers. External custody, metadata, output, I/O and sync overhead are excluded. The API test reuses an in-memory reference for comparison. No independent service was deployed. Earlier 4393/4399 B RDR1 and 5640/5644 B RDJ1 results remain separate workloads. No bandwidth or latency conclusion.

两平台均从独立中文空格目录运行源码包。默认普通订阅没有写证据，保存后新进程重读与原输出一致。普通温度第 2 条已送达但处理未知，慢端第 2 条为缺口加历史补读，湿度撤销后第 3 条仍未知。无自动重试。两个 CLI 非法输入和 11 项接口或文件异常均被拒绝。没有新建用户目录外服务或修改宿主配置。

The original Observation SDK Preview 1 ZIP ran the same graph adapter and decoded 9 room and 96 H5 records. H5 exposes only 90 temperature and humidity rows to the archive view. The frozen local MCP server consumed in-memory JSON-RPC requests for both room kinds. It rejected a path argument and retained unknown reader outcomes. No new MCP tools or arbitrary file support. No desktop host, external network, ROS, physical device or hard deadline validation here.

The offline verifier checked ZIP manifests, file-level SBOMs, matching MIT licenses, TechABJ attribution, text privacy rules and unchanged source files. The first manual import inventory omitted two bundled fallback module names. Resolving them against tools/rove_graph.py and tools/rove_node.py confirmed only bundled modules and Python standard library imports. No third-party runtime installation.

## Reproduce

From a checkout use `py -3 -I -B -S tools/evidence_bundle.py` to create or compare the ZIP. Run `py -3 -I -B -S tests/evidence_cli.py` and `py -3 -I -B -S tests/evidence_package.py`. Use python3 under Linux. The latter needs pinned build/obs-release/final.zip and build/mcp-kit/rove-history-mcp-lab.zip. The prior [20 witness](RECEIPT-WITNESS.md) and [7 restart](RECEIPT-RESTART.md) cases per OS were hash-checked as existing evidence, not re-executed.

同盘摘要不能证明最新进度，独立摘要无法区分较短历史的分支。共同回退、独立持久保管、断电恢复与实时进程中断期间的导出仍无保证。该候选仅在订阅结束后导出。预测默认关闭。无新发行或远端 CI，D6 仍未通过。
