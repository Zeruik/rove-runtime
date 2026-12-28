# Platform acceptance · 平台验收矩阵

The portable alpha runs without a GPU, service, device, login item, system-wide registration or remote listener. Each row is specific to the tested build. A native x86_64 result says nothing about ARM64.

|Target|Evidence|Open gates|
|---|---|---|
|Windows 11 x64 26300 · MinGW-w64 16.2|CLI, SDK, private pipes, files, portable launch/removal as a non-elevated user, Chinese and spaces, Edge viewer, manager paths over 260 characters, isolated native setup controls and redirected links|The GUI caps selected paths at 240 characters. Multiple physical DPI settings, real login and machine restart remain untested|
|Windows Server 2025 x64 · MSVC|[Hosted native job](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156/job/161148742019), CMake, CLI, file and IPC checks|Distinct from a consumer Windows 10 or 11 desktop|
|Windows 10 x64 / Windows ARM64|Untested|Native toolchain, processor features, shell, DPI, file and IPC behavior|
|Ubuntu 24.04 x86_64 · WSL 2|GCC 13.3, CMake, SDK, CLI, archive launch, unprivileged offline namespace, integrity and data retention|Shared mounts differ from a native filesystem. GIO tested with an isolated receiver. No graphical desktop validation inferred|
|Ubuntu 24.04 x86_64 · hosted VM|[Native build and tests](https://github.com/Zeruik/rove-runtime/actions/runs/52115710156/job/161148742272)|Headless verification only|
|Debian / Fedora / openEuler / UOS / Kylin|Untested|Measure libc, C++ ABI, default file modes, desktop tooling, package system, headless and graphical entry points separately|
|Linux ARM64, macOS, mobile|Untested|No support claim. Desktop browser frame widths do not certify mobile devices|

## Installation rules / 安装规则

- Windows uses native Unicode file APIs. Keep per-user programs, configuration, cache and user-owned projects separate. Use [known folders](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid) for opt-in shell locations and [Shell Links](https://learn.microsoft.com/en-us/windows/win32/shell/links) for shortcuts. Do not assume the desktop path or a drive letter. [Long paths](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation) depend on both app capability and host policy. Never change the host policy for this project.
- Application menu, desktop entry, startup at login, protocol and file associations are separate decisions. Leave startup off. Do not overwrite another application's handler or a user's default. See [Windows file registration](https://learn.microsoft.com/en-us/windows/win32/shell/fa-file-types) and [default apps](https://learn.microsoft.com/en-us/windows/apps/develop/windows-integration/default-apps-platform).
- Linux uses [XDG](https://specifications.freedesktop.org/basedir/latest/) data, configuration, cache and state directories. Avoid editing shell startup files or requiring system package privileges. Inspect [desktop entries](https://specifications.freedesktop.org/desktop-entry/latest/), [autostart](https://specifications.freedesktop.org/autostart/latest/) and [MIME ownership](https://specifications.freedesktop.org/mime-apps/latest/) separately before enabling them. CLI and headless operation must survive a missing graphical session.
- Start with tar.gz for per-folder portability. Evaluate deb/rpm when a native distro matrix and post-install behavior are proven. Evaluate AppImage separately for FUSE availability, deployment size, runtime ownership and updates. No universal binary claim.
- Use verified immutable version directories, a same-filesystem atomic activation file and a recoverable previous installation. Keep original recording bytes. Stop on digest failure or unrecognized ownership. Remove only unchanged managed files with a known manifest. Never infer a user's consent to delete project data.

安装、更新、卸载、可选关联和系统启动项须逐项验收。用户数据与程序分离，默认保留。Windows 和 Linux 命令、路径、锁、包管理及图形会话分别处理。没有实际操作证据的项目保留待验。
