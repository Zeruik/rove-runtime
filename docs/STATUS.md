# State · 进度

2026-12-27 UTC · 0.1.0-alpha.1 released · R1 Jazzy subset passed · R2 installation and speed experiments underway

## Evidence / 已验证

- Native Windows x64 and native Ubuntu x86_64 in WSL 2 built and ran the SDK, CLI and private workers. The headers and file protocol are independent of ROS. Latest tested suites include 601 native checks, 214 independent black-box checks and 132 adapter checks on each platform. See [validation](VALIDATION.md).
- Both platforms generated the same 6-sample and 180-sample recordings. Real viewer screenshots and interactions were checked at 320, 390, 768 and 1440 CSS pixels in Microsoft Edge. A browser viewport is not a mobile hardware test.
- Five trials on four paths on each platform produced 40 summaries. [Measured results](RESULTS.md) include high tail variation, CPU, memory and failure boundaries. No matched ROS baseline.
- The individual owner is TechABJ. Connected account and authenticated publishing identity both resolve to GitHub login Zeruik and numeric ID 126167075. The project began with no remote. The repository ID is 1513782751. Verify the target again before every release.

- [Public independent CI](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156) ran the native suites on Windows Server 2025 with MSVC and Ubuntu 24.04 x86_64. [Jazzy](ROS2.md) delivered 1,000 temperatures in each direction and verified 100 positive health replies. The incompatible QoS channel produced one event with zero unwanted deliveries.
- Source and privacy checks, clean rebuild, portable install/relaunch/removal and hash review completed locally. [Public prerelease](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.1) verified at 8aa4f8688347f49dcf10f5167b99da9c68aac054. Downloaded all four hosted assets anonymously and confirmed exact local bytes. The tag is immutable. Main now contains experimental isolated integration tests.
## Open / 待办

1. Run the next installation, compatibility, CI and optimization cycles from the [construction plan](MASTER-PLAN.md). Verify failure, interruption, rollback, removal and retained user data before advertising an installer. Keep optional integrations off.
2. No live ROS 1, independent physical Linux host, macOS, ARM64, Windows 10, mobile, GPU-specific optimization, hardware actuation or production network validation. The local Linux path uses Ubuntu 24.04 on WSL 2. Live ROS 2 simulation ran only on the pinned CI image. Separate integration tests from local field mapping.
3. Collect matched intra-process results, exercise recovery and negative semantics in the real ROS environment, then extend synthetic sensor coverage and audit independent record export.

已纳入持续改进要求。先完成独立版本的可复现交付，再改进安装、低拷贝、调度、背压和真实互通。每次以最新用户要求、状态文件、决策记录、施工书和 Git 状态为准。

4. [Prediction–Publication–Correction](RFC-001.md) is an experimental track. Use the existing runtime baseline, hold-last controls, periodic and nonperiodic synthetic data, and a visible, optional preview only. Quantify mistakes and resource cost before adoption.
