# Contributing · 贡献规范

Start with a minimal synthetic example. State your OS, architecture, compiler, exact version, command, expected result and observation. Remove personal paths, tokens, device addresses and private recordings. Report sensitive issues privately to [TechABJ](mailto:zeruik@qq.com).

1. Keep the runtime independent, offline and bounded. Do not add device commands, network discovery or implicit downloads to the default path.
2. Make one focused change. Preserve original notices, identify all external code and generated artifacts, and explain license compatibility. No unreviewed plugin or dependency.
3. Run the native, CLI, fault, field and recording tests described in [validation](docs/VALIDATION.md). Add a regression test for each fix. Test both platforms or identify the unavailable one.
4. For timing changes include reproducible paired runs and tail variation. For protocol changes retain old samples, document rejection or migration and test rollback. Never silently reinterpret a saved recording.
5. Use accurate attribution and a release-safe email. Do not invent sign-offs. Contributions to original MIT-covered code must be authorized for distribution under its existing terms.

请提供最小合成复现、实际环境与失败证据。移除私密信息，保留第三方许可证和真实署名。默认离线、无设备控制。兼容修改需带旧数据回归、迁移与回滚方案。性能结论需提供同口径测量，无法验证的环境请明示。
