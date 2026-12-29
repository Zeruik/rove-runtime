# Install, verify and remove · 安装、校验与卸载

Rove Runtime 0.1.0-alpha.6 runs from a folder. No service, registry edit, PATH change, login, package manager, device access or open port. Use a local disk and a trusted toolchain. Keep the folder structure when moving the viewer.

## Portable archive / 便携包

1. Check the exact version listed on the release page. Alpha.4 and earlier do not include rove-notify. Download the Windows x86_64 ZIP or Linux x86_64 tar.gz and the companion SHA-256 list from [the release page](https://github.com/Zeruik/rove-runtime/releases). Validate the archive hash against that list. A checksum detects changes but cannot establish publisher identity by itself.
2. Extract into a **new empty folder**. A Windows machine needs the standard system runtime. The Linux target is Ubuntu 24.04 x86_64 with glibc 2.39. Build from source on a different distribution if its loader or C++ ABI is incompatible.
3. From the extracted root, run `bin/rove-runtime version` (on Windows `.\bin\rove-runtime.exe version`). Expect `0.1.0-alpha.6`. The included `SHA256SUMS` covers shipped files except itself. Verify with `python -I -B tools/verify.py` using Python 3.10+.
4. Open `site/index.html` from disk and select English if desired. Files are validated before display. The page uses no external assets. The slider represents sample index. For inspection the player limits display intervals to 16–2,000 ms. Use timestamps for analysis. Dense curves use local extrema for display while stepping retains every validated sample.

便携包只需解压。请先核对发布清单里的摘要，选择全新目录，保持子目录结构。Windows 使用系统运行库，Linux 便携包目标为 Ubuntu 24.04 x86_64。若出现加载器或 ABI 错误，请在目标系统用源码编译。网页按样本序号定位，动画间隔为便于观察而限幅，分析以仿真时间戳为准。

```powershell
Get-FileHash -Algorithm SHA256 .\rove-runtime-0.1.0-alpha.6-windows-x86_64.zip
# After extraction
py -3 -I -B tools/verify.py
.\bin\rove-notify.exe --version
```

```sh
sha256sum rove-runtime-0.1.0-alpha.6-linux-x86_64.tar.gz
# After extraction
python3 -I -B tools/verify.py
./bin/rove-notify --version
```

## Inspect a notification / 查看通知

From the extracted alpha.5 root use `bin/rove-notify --velocity --at 8` on Linux or `.\bin\rove-notify.exe --velocity --at 8` in PowerShell. The default without --velocity uses measured values only. The [room trace](NOTIFY.md) is finite. At sample 8 the explicit velocity estimate misses by 2°C. The offline viewer shows recorded observations only.

For managed installations, run the executable by its path from a separate, user-owned working directory. Use `--save` there. The demo creates an exclusive temporary file, syncs it and publishes room.rvr without replacing an existing recording. If interrupted, preserve any partial files. Check storage space and use an empty directory for a fresh run. This reruns the deterministic lesson and does not resume a partially recorded session. Linux needs same-directory hard links. If a staging link remains after publication, do not edit it. It may refer to the same data as room.rvr.

从解压目录启动 rove-notify。默认只使用观测，附加 `--velocity --at 8` 可查看突变时的 2°C 校正。管理器安装后，请在程序目录之外的新数据目录中用完整路径启动程序，附加 `--save` 保存。程序先写独占临时文件，同步后再生成 room.rvr，拒绝覆盖。中断后保留残留文件，核对空间，再到空目录重新执行合成示例。Linux 保存需要同目录硬链接支持。若发布后残留临时链接，请勿修改，它可能与 room.rvr 指向同一份数据。

## Build / 构建

Use MinGW-w64 GCC and windres on Windows, GCC on Linux and CPython 3.10+ for the one-command path. The helper emits a release-style build in the local build folder, serially. It uses the compiler already on the search path. Inspect the selected compiler first. Do not fetch an unrelated package named rove.

```powershell
py -3 -I -B tools/build.py --test
.\build\windows\rove-runtime.exe about
```

```sh
python3 -I -B tools/build.py --test
./build/linux-native/rove-runtime about
```

An alternate CMake build requires CMake 3.16+ and a C++17 compiler. The following single-configuration path was tested on Linux. Keep the install prefix private. The SDK is header-only.

```sh
cmake -S . -B build/cmake -DCMAKE_BUILD_TYPE=Release
cmake --build build/cmake --parallel 1
ctest --test-dir build/cmake --output-on-failure
cmake --install build/cmake --prefix install/0.1.0-alpha.6
./install/0.1.0-alpha.6/bin/rove-runtime version
```

Windows 用 MinGW-w64 GCC 和 windres，Linux 用 GCC。推荐脚本无需安装 CMake，也可以使用上面的 CMake 方式构建与安装到私有目录。其他工具链尚未验证。构建和运行均无需管理员权限。

## Recovery / 恢复与卸载

- A file already exists. Choose another name. A partial or invalid file fails validation and never replaces the active browser trace. Preserve the original when investigating a failure.
- A child failed. Keep the **last acknowledged sequence and simulated time together**. Resume with both fields. The supervisor retries transport failures twice. Invalid confirmations stop the session.
- To upgrade, extract a second version alongside the first and validate a copy of the recording. To roll back, switch to the old folder and original recording. No automatic data conversion.
- To remove, stop your own Rove processes, close the viewer and move any recordings you want to keep. Remove only the version-specific extracted or installed folder. For source builds, remove only local build outputs. No global uninstall step exists.

文件已存在时请换名。恢复检查点必须同时包含序号与仿真时间。升级时用新目录验证旧记录副本，保留旧版和原始记录以便回滚。退出程序、备份需要的记录后，仅删除该版本的便携目录或私有安装目录。不要删除其他项目或共享目录。

## Versioned installation / 按用户安装

Build with --with-setup or configure CMake with -DROVE_BUILD_SETUP=ON. Use a complete verified portable archive for managed installation. Never run the manager from inside the tree being removed. Keep projects and recordings outside that tree. Use [Windows setup](../setup/WINDOWS.md), [command-line management](../setup/MANAGER.md) or [optional Linux launchers](../setup/LINUX.md). See [platform limits](PLATFORMS.md). The Linux manager requires system libcrypto.so.3. Only explicitly selected desktop integrations are applied.

通过完整便携包中的 RoveSetup.exe 或 bin/rove-manage 安装。程序、工程和数据分开放置。保留外部便携包以便卸载。升级前先验摘要，失败时按管理器文档重试或回退。登录启动默认关闭，不注册文件关联。

Alpha.6 is an unsigned local candidate. Use its external manager for upgrades and rollback from alpha.5. [Display trace](DISPLAY-LEASE.md) includes both new clients. 完整包使用新版外部管理器，保留旧版安装和用户数据。
