# Dependency review · 依赖与许可

**Rove Runtime 0.1.0-alpha.6** · [CycloneDX inventory](../SBOM.cdx.json) · [MIT license](../LICENSE) · [Notices](../NOTICE). Original review 2026-12-27. Alpha.5 adds rove-notify, built with the existing C++ toolchain and operating system file APIs. No package manager resolution, external crate, browser CDN, vendored middleware or runtime download. The inventory covers the direct dependencies of the two tested builds, with platform alternatives and optional tooling identified in descriptions. It is not an inventory of every OS component or a vulnerability certification.

|Scope / 范围|Observed version and linkage|Terms and evidence / 许可与证据|
|---|---|---|
|Original SDK, CLI, docs, UI, diagrams and synthetic data|0.1.0-alpha.6, individual credit TechABJ|MIT. Third-party notices are excluded from the original copyright claim|
|Windows compiler libraries|MSYS2 MinGW-w64 x86_64 GCC 16.2.0-3, statically linked in portable build|[libstdc++](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html), [GPL v3](../licenses/GPL-3.0.txt) with [GCC Runtime Library Exception 3.1](../licenses/GCC-exception-3.1.txt). Standard GCC compilation, independent program, no GCC plugin|
|Windows CRT and thread support|MinGW-w64 CRT, winpthreads 14.0.0.r302.gd7f3c5201-1|Unmodified [MinGW runtime notices](../licenses/MinGW-runtime.txt) including multiple terms, [winpthreads notices](../licenses/winpthreads.txt) including MIT and BSD terms. Keep both with binaries|
|Windows OS|Windows 11 x64 build 26300|Portable PE import table checked with objdump. KERNEL32.dll and msvcrt.dll are supplied by the OS. No OS DLL is distributed|
|Linux toolchain|Ubuntu GCC 13.3.0, libstdc++6 and libgcc-s1 14.2.0-4ubuntu2~24.04.1|Dynamic system dependencies, GCC runtime terms. Tested on Ubuntu 24.04.5, x86_64 WSL 2|
|Linux OS|libc6 2.39-0ubuntu8.9, libc, libm and system loader|Host-provided [glibc](https://www.gnu.org/software/libc/) libraries. No bundled Linux system DLLs or shared objects|
|Optional tools|CPython 3.12.10 on Windows, 3.12.3 on Linux, CMake 3.28.3 for Linux alternate build, Microsoft Edge 158.0.4370.61 for local viewer checks|Only standard library Python imports. [Python terms](https://docs.python.org/3/license.html). Build and verification tools supplied by the developer, not redistributed|

The license files in this tree are byte-preserving copies of the installed compiler packages' runtime notices. Check the source manifest for their digests. Rebuilds using a different toolchain must inspect their own runtime linkage and applicable notices before redistribution. The Python supervisor and browser UI are optional, and the command-line simulation works without either.

## Research only / 仅调研，未引入

- ROS 1 [roscpp](https://github.com/ros/ros_comm/blob/noetic-devel/clients/roscpp/package.xml), [nodelet](https://github.com/ros/nodelet_core/blob/noetic-devel/nodelet/package.xml), Jazzy [pluginlib](https://github.com/ros/pluginlib/blob/jazzy/pluginlib/package.xml) and [rviz_common](https://github.com/ros2/rviz/blob/jazzy/rviz_common/package.xml) declare BSD terms. Check each file before reuse.
- Jazzy [rcl](https://github.com/ros2/rcl/blob/jazzy/rcl/package.xml), [rmw](https://github.com/ros2/rmw/blob/jazzy/rmw/package.xml), [sensor_msgs](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/package.xml), [nav2_core](https://github.com/ros-navigation/navigation2/blob/jazzy/nav2_core/package.xml) and [ros1_bridge](https://github.com/ros2/ros1_bridge/blob/master/package.xml) declare Apache-2.0.
- [rmw_zenoh_cpp](https://github.com/ros2/rmw_zenoh/blob/jazzy/rmw_zenoh_cpp/package.xml) carries Apache and BSD files. [Zenoh](https://github.com/eclipse-zenoh/zenoh/blob/main/Cargo.toml) declares EPL-2.0 OR Apache-2.0, [Fast DDS](https://github.com/eProsima/Fast-DDS/blob/master/LICENSE) Apache-2.0 and [Cyclone DDS](https://github.com/eclipse-cyclonedds/cyclonedds/blob/master/LICENSE) EPL-2.0 or EDL-1.0. Branch references are research leads, not dependency pins.
- 未来若引入外部实现，先固定来源、版本、摘要、签名和文件级许可，隔离审查构建脚本，核实生成物条款并更新 NOTICE、SBOM 和测试。未经审查的插件一律不加载。

## Optional installation components / 可选安装工具

The Linux manager calls the SHA256 function in the system libcrypto.so.3. Ubuntu libssl3t64 3.0.13-0ubuntu3.15 declares Apache-2.0. The desktop helper can invoke the installed GIO 2.80.0-6ubuntu3.8 command or xdg-open. Neither command nor OpenSSL is bundled. Windows uses BCrypt, COMCTL32, GDI32, KERNEL32, msvcrt, OLE32, SHELL32 and USER32 system DLLs across the setup tools. See the [component inventory](../SBOM.cdx.json). The optional [Jazzy and Humble test environment](ROS2.md) supplies ROS software separately. No generated ROS type or ROS binary is distributed.

The optional [Noetic lab](NOETIC.md) uses an isolated CI image with separate terms and no redistribution. The package contains Rove adapter sources. The pinned ROS images remain external to the native application and the shipped component inventory. No Noetic runtime, ROS library or image is bundled. 旧版 ROS 仅在隔离的兼容性实验中使用，通知和回放不依赖 ROS。

Alpha.6 adds two native C++ clients. PE imports for both were KERNEL32 and msvcrt. Linux ELF NEEDED for both showed libstdc++.so.6, libgcc_s.so.1 and libc.so.6. Existing compiler runtime and winpthreads notices apply. No new external service or library.
