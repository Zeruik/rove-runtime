# Security and privacy · 安全与隐私

Rove Runtime runs offline with generated environmental readings. It has no device drivers, automatic discovery traffic, remote control listener, shell extension loader or telemetry. This is educational software. Do not connect to actuators or use for safety-critical tasks.

|Boundary / 边界|Threat / 风险|Control and residual risk / 处理与局限|
|---|---|---|
|Local graph|slow reader, duplicate names, invalid values|bounded history, explicit full policy, strict names, finite units, observable counters. Single owner, no hard real time|
|Files & IPC|corrupt, partial, giant or reordered input|fixed widths, counts, bounded processing, CRC and order checks. CRC is not identity. Use trusted local files and isolated processes|
|Restart|lost acknowledgements, duplicate delivery|sequence and time checkpoint, bounded retries, stop on invalid frames. Persist application IDs separately for side effects|
|Local access|process impersonation or accidental data exposure|inherited pipes, no bound ports. Local account, selected executables, mount points, symlinks and mapped drives are trusted. Use ordinary files on a local disk. Windows rejects explicit UNC, device names and alternate data streams. Use a dedicated workspace and synthetic data|
|Visual inspection|malicious markup and tracking|local files only, text rendering, no third-party CDN, no storage or upload. Review paths and pixels before sharing|
|Plugins|arbitrary native code in host|no dynamic loader. Future worker protocol requires explicit capability manifest, source, exact version, digest, verified signature, license, isolation and revocation. Default deny|
|Supply chain|untrusted dependencies or hidden credentials|no downloads in build, no secret-bearing configuration in examples. Audit the source export and binary dependencies separately|

## Deferred network design · 未来网络设计

A future opt-in transport must bind only approved interfaces. Require mutual TLS 1.3 via an audited library, an explicit trust store, short-lived unique identities, least-privilege per-topic read/write/service rules, immediate session invalidation after revocation, deadlines, quotas, replay controls and redacted audit logs. Discovery stays disabled by default. Test invalid, expired, rotated and revoked identities with no plaintext fallback. None of these network features ship in this alpha.

本版仅限合成数据，受信任的本地进程与普通文件。未来任何设备或跨机接入都需单独授权和测试。发现问题请私下联系 TechABJ <zeruik@qq.com>，仅附最小合成复现，勿提交密钥、个人数据或机器路径。
