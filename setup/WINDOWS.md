# Rove Runtime · Windows setup / Windows 安装

**0.1.0-alpha.6** · TechABJ · zeruik@qq.com

## Start with the extracted package / 从解压包开始

1. Obtain the Windows x86_64 archive from the verified project release. Compare its SHA-256 digest with the published checksum. Only run a trusted package. The installer is unsigned. An integrity list cannot establish the publisher's identity.
2. Extract the whole archive to a local folder. Keep this copy outside the destination and open **RoveSetup.exe** from it. The setup window uses the current account, requests no elevation and performs no download. A portable run from the extracted package is still available.
3. Choose **Install** and an empty or new folder. The suggestion is the per-user local application folder under `Programs/Rove Runtime`. A local secondary drive is also supported. Chinese characters and spaces are accepted. The GUI limits each path it opens to 240 characters. Use a short root for versioned files. Network shares, device names, path traversal and reparse points are rejected. The ordinary folder picker selects an existing directory. Type the full path to create a new one.
4. Review the destination and optional choices. **Go back** cancels before applying anything. **Confirm** starts the local manager. Wait until it finishes. Setup keeps the window open during writes. If interrupted, reopen the external setup, check the status and retry the interrupted action.
5. Choose **Verify**. Find the current version using **Check status**. Inside `versions/<active-version>/`, open `site/index.html` for the offline viewer or run `bin/rove-notify.exe --velocity --at 8` to inspect the synthetic temperature step. Save recordings outside the managed tree.

先核对发布包 SHA-256，再完整解压。安装器未签名，必须确认获取来源。请保留独立的解压目录，从那里打开 **RoveSetup.exe**。选择 **安装**，输入本地磁盘上的空目录或新目录。可使用中文、空格和非系统盘。路径过长、网络共享、设备名称与重解析点会被拒绝。浏览按钮选择已有目录，新目录可直接输入绝对路径。

确认前可点 **返回修改** 取消。执行后请等待文件操作结束。若出现中断，请重新打开外部解压包内的安装器，先点 **查看状态**，再重试中断的操作。完成后执行 **校验**。已启用版本的 `site/index.html` 为离线查看器，`bin/rove-runtime.exe` 为命令行程序。可用 `bin/rove-notify.exe --velocity --at 8` 查看室温突变，记录须保存在安装目录外。

## Maintenance / 维护

|Action|Effect / 结果|
|---|---|
|Check status / 查看状态|Read current and previous versions. Report an interrupted change or removal. 不启动已安装程序。|
|Update / 更新|Open the newer extracted package, select the same root and confirm. 使用新版解压包，选择原安装根目录。|
|Roll back / 回滚|Activate the verified previous version where available. 无旧版时明确报错。|
|Verify / 校验|Check managed content. Inspect errors before retrying. 校验失败时保留原文件并核对来源。|
|Remove shortcuts / 移除快捷方式|Remove unchanged, owned links only. Keep the installation and personal files. 可独立撤回全部受管快捷方式。|
|Uninstall / 卸载|Close Rove, use the external setup and confirm removal. Modified and unrelated files stay in place. 请使用外部安装包并先关闭程序。更改过的文件及个人资料保留。|

## Optional links / 可选快捷方式

Desktop, Start menu and opening the viewer at Windows sign-in are three independent choices, all off initially. They target the active version's local HTML viewer using the user's existing HTML handler. Login opens the viewer only. No background service, scheduled task, driver, system setting, default application or registry association is installed.

Explicit choices create per-user `Rove Runtime.lnk` files in Windows known folders. Setup first verifies the active version. Receipts in `.rove-windows` bind each link's exact bytes, installation path spelling and location to a SHA-256 digest. Keep the same root spelling for maintenance. Updates and rollback retarget previously authorized, unchanged links even when the boxes are clear. Use **Remove shortcuts** to revoke them. Existing unrelated links, edited files, extra file streams, hard links and redirected locations are preserved or skipped. A warning means some integration work needs inspection. Check the installation status separately. If the user moved or edited a link, its receipt may remain. Setup does not recursively delete the root.

桌面、开始菜单、登录时打开离线查看器是三个独立选择，默认全部关闭。选中后使用现有 HTML 打开方式，不设置后台服务或文件默认应用。已授权且内容未改动的快捷方式随更新和回滚调整。取消已有集成请使用 **移除快捷方式**。维护时请保持安装路径拼写一致。若遇同名文件、用户修改、重定向路径或校验失败，安装器保留原项并提示复核。

**.rvr** registration is deferred until a dedicated read-only open handler can be verified. Open the local viewer and use its file selector. 本版不注册 .rvr 或协议处理程序。请在离线查看器中手动选择录制文件。

## Native build / 原生构建

Windows 10 version 1703 or later APIs, Unicode C++17, Win32, COM, Shell Link and Windows CNG. The tested desktop build uses MinGW-w64 GCC 16.2 on Windows 11 x64. The resource contains the project icon and per-user execution level. For MSVC, build as a Windows subsystem target with `/utf-8`, resource include path at the source root and the same system libraries. Test each platform before claiming support.

```powershell
New-Item -ItemType Directory -Force build/windows-setup-local | Out-Null
windres -I . setup/windows.rc -O coff -o build/windows-setup-local/setup-res.o
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -municode -mwindows -static -s '-Wl,--no-insert-timestamp' setup/windows.cpp build/windows-setup-local/setup-res.o -lole32 -luuid -lshell32 -lcomctl32 -lgdi32 -luser32 -lbcrypt -o build/windows-setup-local/RoveSetup.exe
```

Place `RoveSetup.exe` in the package root and `rove-runtime.exe`, `rove-manage.exe`, `rove-preview.exe` `rove-notify.exe`, `rove-worker.exe` and `rove-delivery.exe` in `bin/`. Include all seven executables in the package checksum list. Setup invokes only the package-local manager via a full Unicode path, explicit argument quoting, a restricted handle list and no command shell. Manager diagnostics are bounded, parsed as data and never executed.

## Isolated tests / 隔离验收

```powershell
g++ -std=c++17 -O2 -DROVE_SETUP_TEST=1 -municode -mwindows -static -s '-Wl,--no-insert-timestamp' setup/windows.cpp build/windows-setup-local/setup-res.o -lole32 -luuid -lshell32 -lcomctl32 -lgdi32 -luser32 -lbcrypt -o build/windows-setup-local/setup-test.exe
py -3 -I -B tests/windows_setup.py --setup build/windows-setup-local/setup-test.exe --manager bin/rove-manage.exe --runtime bin/rove-runtime.exe
py -3 -I -B tests/windows_setup.py --setup build/windows-setup-local/RoveSetup.exe --production-smoke
```

Supply the paths of trusted local binaries. Append `--previous` with the verified extracted alpha.4 folder to test an actual upgrade and rollback. The sandbox executable refuses destinations outside its dedicated test directory, disables browsing, and uses three isolated folders for its native shell links. The test interacts with actual offscreen controls, checks both languages, cancellation, data preservation, tamper rejection, startup defaults, removal, conflicts and a fresh runtime launch. Never ship a test build.

The separate production probe uses an unactivated Windows desktop object. It checks the default choices, clears the path before capturing the release window, toggles language and closes. It never starts the manager. These tests do not establish real Windows logon behavior, redirected enterprise desktop support, Windows 10, ARM64, or an actual reboot.

隔离测试使用真实窗口和管理程序，但三类快捷方式都在临时目录内。正式版启动探针只验证默认选项、语言和关闭，并在截图前清空目录。没有更改真实桌面、开始菜单、登录启动或注册表。真实登录与重启、企业重定向桌面、Windows 10 和 ARM64 仍待验。

Use the new external manager for alpha.6 updates and rollback. 请使用新包内的外部管理器进行更新和回退。
