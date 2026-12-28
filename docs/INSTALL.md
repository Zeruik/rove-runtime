# Install, verify and remove · 安装、校验与卸载

Rove Runtime 0.1.0-alpha.4 runs from a folder. No service, registry edit, PATH change, login, package manager, device access or open port. Use a local disk and a trusted toolchain. Keep the folder structure when moving the viewer.

## Portable archive / 便携包

1. Download the Windows x86_64 ZIP or Linux x86_64 tar.gz and the companion SHA-256 list from [the release page](https://github.com/Zeruik/rove-runtime/releases). Validate the archive hash against that list. A checksum detects changes but cannot establish publisher identity by itself.
2. Extract into a **new empty folder**. A Windows machine needs the standard system runtime. The Linux build was tested with Ubuntu 24.04.5 system libraries, including glibc 2.39. Build from source on a different distribution if its loader or C++ ABI is incompatible.
3. From the extracted root, run `bin/rove-runtime version` (on Windows `.\bin\rove-runtime.exe version`). Expect `0.1.0-alpha.4`. The included `SHA256SUMS` covers shipped files except itself. Verify with `python -I -B tools/verify.py` using Python 3.10+.
4. Open `site/index.html` from disk and select English if desired. Files are validated before display. The page uses no external assets. The slider represents sample index. For inspection the player limits display intervals to 16–2,000 ms. Use timestamps for analysis. Dense curves use local extrema for display while stepping retains every validated sample.

便携包只需解压。请先核对发布清单里的摘要，选择全新目录，保持子目录结构。Windows 使用系统运行库，Linux 便携包在 Ubuntu 24.04.5 上验证。若出现加载器或 ABI 错误，请在目标系统用源码编译。网页按样本序号定位，动画间隔为便于观察而限幅，分析以仿真时间戳为准。

```powershell
Get-FileHash -Algorithm SHA256 .\rove-runtime-0.1.0-alpha.4-windows-x86_64.zip
# After extraction
py -3 -I -B tools/verify.py
.\bin\rove-runtime.exe demo --count 4
```

```sh
sha256sum rove-runtime-0.1.0-alpha.4-linux-x86_64.tar.gz
# After extraction
python3 -I -B tools/verify.py
./bin/rove-runtime demo --count 4
```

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
cmake --install build/cmake --prefix install/0.1.0-alpha.4
./install/0.1.0-alpha.4/bin/rove-runtime version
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
