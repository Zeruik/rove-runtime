# Linux desktop integration · Linux 桌面集成

Rove Runtime can open its local simulation inspector from an application menu. The native program and installation manager also work on headless systems. Desktop integration is optional. All three entry types start disabled.

Rove Runtime 可以从应用菜单打开本地仿真查看器。原生程序和安装管理器可以独立运行在无桌面环境中。应用菜单、桌面快捷方式和登录启动均需单独启用，默认关闭。

## First registration · 首次登记

Use an ordinary Linux account, an already verified Linux package and a managed installation. Start in the extracted package directory. The example uses an existing installation under `$HOME/Applications/Rove Runtime`. Replace it with your actual absolute installation path.

使用普通 Linux 账户、已核验的 Linux 软件包和已经通过安装管理器安装的程序。先进入解压后的软件包目录，把示例中的安装目录改为实际绝对路径。

```sh
ROOT="$HOME/Applications/Rove Runtime"
./bin/rove-manage verify --root "$ROOT"
python3 -I -B setup/linux.py enable --root "$ROOT" --menu
python3 -I -B setup/linux.py status
```

Continue only if verification succeeds. Opening the menu entry runs the same check as `open` below. Merely registering an entry opens nothing. Pick an existing desktop directory yourself if you want a shortcut. The desktop environment may ask you to trust it. This tool leaves that decision to you.

仅在程序校验通过后继续。注册不会打开任何窗口。点击菜单会执行下方 `open` 的核验和启动流程。如需快捷方式，请明确指定已有的桌面目录。如桌面环境要求信任启动器，由用户自行决定。

```sh
python3 -I -B setup/linux.py open
python3 -I -B setup/linux.py enable --root "$ROOT" --desktop "$HOME/Desktop"
python3 -I -B setup/linux.py enable --root "$ROOT" --autostart
python3 -I -B setup/linux.py disable --autostart
python3 -I -B setup/linux.py disable --desktop
python3 -I -B setup/linux.py disable --menu
```

These are independent examples. Substitute the actual directory for `$HOME/Desktop`. Run the `--autostart` example only if you want the inspector to open at future graphical logins. It never starts a daemon or a simulation. Desktop environments can ignore, delay or disable these entries.

以上命令按需单独使用。请将 `$HOME/Desktop` 换成真实桌面目录。只有希望以后登录图形会话时自动打开查看器，才运行带 `--autostart` 的启用命令。它不会启动常驻服务或仿真。具体桌面环境可能延迟或忽略启动项。

## Requirements · 依赖

- Linux, Python 3.10 or newer using only the standard library, and the matching trusted native `bin/rove-manage` with its system libraries. The helper records the active Python executable path. A stable installed interpreter is preferable to a temporary virtual environment.
- A graphical session with `DISPLAY` or `WAYLAND_DISPLAY` and a local HTML handler for opening the viewer. The helper prefers `/usr/bin/gio open` and falls back to `/usr/bin/xdg-open` if GIO is absent. No browser is installed, selected or configured.
- Private local storage with ordinary Linux permissions, file locks, hard links, directory synchronization and executable files. Use absolute paths without symbolic links, control characters or parent traversal. Unsafe ownership and writable ancestors are rejected. A protected user-owned mount forms its own permission boundary.

使用 Python 3.10 及以上版本的标准库和同包原生管理器及其系统库。工具会记录 Python 路径，建议使用长期保留的解释器。打开查看器需要图形会话和可打开本地 HTML 的程序。请使用权限安全、支持文件锁和硬链接且允许执行文件的本地目录。路径须为绝对路径，不接受符号链接、控制字符和上级目录跳转。工具不会调整系统权限。

## Files and version selection · 文件与版本选择

|Location / 位置|Use / 用途|
|---|---|
|`$XDG_DATA_HOME/applications`|Optional menu entry / 可选应用菜单|
|`$XDG_DATA_HOME/rove-runtime/desktop-v1`|Private copies of the Python helper, manager and icon / 私有启动脚本、管理器和图标副本|
|`$XDG_CONFIG_HOME/autostart`|Optional login entry / 可选登录启动|
|`$XDG_STATE_HOME/rove-runtime/desktop-v1.json`|Registration ID, selected paths and SHA-256 digests / 登记编号、路径和校验值|
|Explicit desktop folder / 指定桌面目录|Optional executable desktop shortcut / 可选快捷方式|

The file name is `io.github.Zeruik.RoveRuntime.desktop`. Unset or empty XDG variables default respectively to `$HOME/.local/share`, `$HOME/.config` and `$HOME/.local/state`. Keep the same XDG settings when managing the registration. Existing entries are preserved. No cache, shell profile, MIME association or system service is configured. The manifest contains local paths. Keep it private.

文件名为 `io.github.Zeruik.RoveRuntime.desktop`。未设置或为空的 XDG 变量使用上列默认目录。管理登记时请沿用原来的环境变量。工具保留同名既有文件，不配置缓存、终端启动文件、文件关联或系统服务。登记清单含本地路径，请勿公开。

One registration follows one installation root. The first `enable` copies the trusted manager from the extracted package. A first-time `--manager ABSOLUTE_PATH` override runs the specified executable, so supply only a verified local manager. Each launch checks recorded hashes and asks that copy to verify the current version before dispatching `versions/<current>/site/index.html` as a file URI. Update and rollback use the native manager. The icon, helper and verification binary remain pinned. Disable all entries and register again to refresh them or move to another root.

同一份登记只能绑定一个安装目录。首次启用会复制解压包中的可信管理器。首次登记的可选参数 `--manager` 会执行所指定的程序，必须使用已核验的本地管理器。每次启动先核对登记文件，再由固定的管理器副本验证当前版本，最后分派本地页面。升级和回滚由原生管理器负责。要更新图标、脚本或校验程序，或切换安装目录，请先取消全部登记，再重新启用。

## Removal and recovery · 移除与恢复

Run this command before uninstalling the program or relocating the XDG directories.

卸载程序或迁移 XDG 目录前请先执行以下命令。

```sh
python3 -I -B setup/linux.py disable --all
```

A successful `status` with an empty `entries` list means no registration was found. A failed command returns a nonzero exit code. If setup stopped midway, retry `disable --all` using the trusted package. When a managed file has changed, move your changed copy aside and retry. The helper checks the selected files before removal. It leaves personal files, unrelated versions and empty directories in place. It does not infer ownership from file names alone. Local hashes detect accidental changes. Users able to replace both the helper and its state remain outside this trust boundary.

`status` 成功且 `entries` 为空表示未找到登记。命令失败会返回非零退出码。若登记中断，请从可信软件包重新执行 `disable --all`。遇到已修改的登记文件，请先把自己的副本移开再重试。工具在删除前核对所选文件的归属及内容，保留个人文件、其他版本和空目录。哈希可发现意外改动，无法防范能同时替换脚本和状态的同账户操作者。

## Evidence and limits · 证据与边界

Run `python3 -I -B tests/linux_setup.py` from a trusted source tree as a non-root user in an isolated test environment. It creates a temporary home and private XDG paths inside `build/linux-setup-sandbox`. The default suite uses a manager test double. To also exercise the native manager, append `--manager PATH --package OLD_DIRECTORY --package NEW_DIRECTORY` using trusted local directories under `build`. The test output separates the manager versions from the synthetic failures. GIO dispatch is marked unavailable when GIO is absent.

用普通用户在隔离环境中执行上述测试。默认使用测试替身，可另传本项目构建目录内的真实管理器和两份测试包。测试在项目内临时目录模拟 HOME 和 XDG。GIO 缺失时会明确报告无法验证分派。

On Ubuntu 24.04 x86_64 in WSL 2, GIO parsed a menu entry and sent the correct local page to an isolated test receiver through installation, a synthetic update and rollback. The test covered interruption, malformed metadata, changed content, path escaping, conflicting entries and retained private data. It did not run a graphical desktop, a browser, a real login or the `xdg-open` fallback. Use the viewer's file picker for recordings. An optional `.rvr` Open With handler is deferred until a safe viewer handoff can be tested.

Ubuntu 24.04 x86_64 的 WSL 2 隔离测试中，GIO 在安装、模拟升级和回滚后都把正确页面发送给了测试接收器。已测中断、清单异常、文件篡改、路径转义、同名冲突和数据保留。尚未验证真实图形桌面、浏览器、登录会话和 `xdg-open` 后备路径。请在查看器里选择仿真记录文件。待验证安全的文件交接方式后，再评估 `.rvr` 的“打开方式”选项。

[XDG Base Directory](https://specifications.freedesktop.org/basedir/latest/) · [Desktop Entry](https://specifications.freedesktop.org/desktop-entry/latest/) · [Autostart](https://specifications.freedesktop.org/autostart/latest/)
