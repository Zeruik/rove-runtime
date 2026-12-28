# Rove Runtime · Offline install manager / 离线版本管理

**0.1.0-alpha.4 · Windows x64 and Linux x86_64**

The portable archive works without installation. This optional command keeps multiple verified program versions in a user-selected local folder. It does not download packages, start installed code, register shell handlers, create login tasks or edit PATH.

便携包可直接使用。需要本地升级与回退时，可选择一个自己可写的独立目录。命令只管理程序文件，所有操作均离线。配置、项目、缓存和记录请选择其他目录。请保留一份外部管理器用于卸载。

## Run / 使用

Check the downloaded archive against a trusted, independently obtained release digest before extraction. Review the source if you build it yourself. A package can contain a valid hash list for malicious files. Neither the included list nor the saved local hash proves who published it.

先从可信渠道核对压缩包摘要，解压后保持发布目录原样。清单用于检查完整性，无法替代发布者签名。只使用可信的本地目录和管理器。不要以管理员或 root 身份安装。

Run from the unpacked **new** release, with the older release extracted separately. Replace the example folder names with your own. Starting with just the new release works too. Skip the update and rollback commands until another release is available.

在解压后的**新版**目录运行下面的示例。已有旧版包时，可以先安装旧版体验更新和回退。首次直接安装新版，请把第一条安装命令的来源改为 `.`，省略更新及回退。示例中最后一条命令会卸载。

### Windows · PowerShell

```powershell
$manager = '.\bin\rove-manage.exe'
$root = Join-Path $env:LOCALAPPDATA 'Programs\Rove Runtime'
$old = Join-Path (Split-Path -Parent (Get-Location).Path) 'rove-runtime-0.1.0-alpha.1-windows-x86_64'
& $manager install --source $old --root $root
& $manager update --source . --root $root
& $manager status --root $root
& $manager verify --root $root
& $manager rollback --root $root
& $manager verify --root $root
& $manager uninstall --root $root
```

### Linux · shell

```sh
manager=./bin/rove-manage
root="${XDG_DATA_HOME:-$HOME/.local/share}/rove-runtime/program"
old="$(dirname "$PWD")/rove-runtime-0.1.0-alpha.1-linux-x86_64"
"$manager" install --source "$old" --root "$root"
"$manager" update --source . --root "$root"
"$manager" status --root "$root"
"$manager" verify --root "$root"
"$manager" rollback --root "$root"
"$manager" verify --root "$root"
"$manager" uninstall --root "$root"
```

Check the exit status after each command. On failure, stop and inspect `error`. After a successful `verify`, run the indicated `versions/<current>/bin/rove-runtime` (add `.exe` on Windows). The offline inspector is `versions/<current>/site/index.html`. The CLI leaves the system browser, launchers and application defaults alone.

每一步都应检查退出码。验证通过后，在根目录下进入 `versions/<current>`，运行其中的 `bin/rove-runtime` 或 Windows 的 `bin/rove-runtime.exe`。浏览器可以打开 `site/index.html`。不要把数据存入版本目录，添加文件会让严格验证失败。

## Contract / 命令约定

Every command emits one ASCII JSON object. Exit 0 indicates success. On failure the exit status is nonzero and `error` is a short code. No path or OS exception is echoed. Empty version strings indicate no selected version or that failure occurred before metadata could be read.

|Command|Effect / 行为|
|---|---|
|`install --source PACKAGE --root ROOT`|Accept a missing or empty root. A non-empty foreign root is refused. 只接受空目录、新目录或同一安装的中断恢复。|
|`update --source PACKAGE --root ROOT`|Check the active version and require a strictly newer release. Identical previously stored versions may be reactivated. 核对当前版，新包必须更高。同版本不同内容会被拒绝。|
|`status --root ROOT`|Read version state without creating a root. A missing installation returns an empty current version. 读取元数据，不验证程序内容。|
|`verify --root ROOT`|Check the active tree, original manifest digest and each file. Additional files inside the version also fail. 验证当前版，不检查所有历史版本。|
|`rollback --root ROOT`|Verify the previous version before swapping the two slots. Repeat to switch back. A damaged current version need not be launched. 回退只切换程序，不迁移用户数据。|
|`uninstall --root ROOT`|Remove only listed, byte-identical files and empty managed directories. Use a manager outside the installation and close running programs. 保留用户改动和新增文件，用外部管理器卸载。|

```json
{"ok":true,"current":"0.1.0-alpha.4","previous":"0.1.0-alpha.1","error":"","preserved":0,"pending":"","removing":false,"contact":"TechABJ <zeruik@qq.com>"}
```

`preserved` counts retained items or opaque subtrees encountered during cleanup. It excludes independent files outside the managed area. If a manifest changed, the entire affected version is retained. If the state itself is invalid the command stops. Avoid changing metadata in `.rove/`. A user who controls this directory can rewrite the trust anchors. Assume a private local location and no hostile concurrent writers or remounted paths.

`preserved` 表示卸载时跳过的条目或整棵子目录，不是用户文件总数。清单被改动时保留整个版本。状态损坏时停止。状态和清单都是本机文件，不能抵御能改写其内容的同权限攻击者。仅在自己控制的本地文件系统中使用。

## Recovery / 恢复

1. The manager locks `.rove/owner` and validates a bounded, canonical state file. Each new version stages in `versions/<release>` while `.rove/current` still selects the old image. No package script is run. Only a verified image is activated, by replacing the small state file in the same directory. A fresh install has no active version until this commit.
2. If `pending` is nonempty, retry the same install or update from the identical package. Already written files must match. A different source or edited partial file is refused. If `removing` is true, stop launching the app and repeat `uninstall` from an outside manager. A busy lock, an in-use Windows executable or a changed manifest must never trigger a forced deletion.
3. For a damaged active version, try `rollback`, which independently verifies its destination. For invalid ownership, a missing or corrupt state, unsafe links or an unresolvable interrupted publication, leave that folder intact, inspect retained data and install a known-good package in a fresh folder. A crash can leave private `part-*` files. The manager cannot safely discard unknown bytes.
4. The tracked maximum is 64 versions. No automatic pruning occurs. Keep the downloaded trusted releases for recovery. Use a new, separate root for another channel or architecture.

中断后运行 `status`。若 `pending` 非空，用原包重试原命令。若 `removing` 为真，关闭程序并用外部管理器再次卸载。旧版会在新版通过检查前保持可用。若所有权、指针或链接状态无法确认，请保留原目录，在新的空目录安装可信包，先检查遗留数据。管理器不会自动清理旧版本或未经确认的临时文件。回退只保证可验证的程序切换，不保证断电、恶意并发或存储故障下的完整事务。

## Format and build / 格式与构建

Extract the OS-specific portable package without adding or editing files. The required `SHA256SUMS` is sorted by ASCII path, with lowercase hex digests, two spaces, slash-separated names and LF endings. The manifest excludes itself. The manager checks executable format, component spelling, case collisions, links, unexpected files and the original local manifest anchor. Reject traversal, devices, UNC paths and ambiguous names. The caller must select local storage. Linux does not infer whether a mounted filesystem is remote.

- Version grammar is `major.minor.patch` with optional `-alpha.N`, `-beta.N` or `-rc.N`. Each integer has at most eight decimal digits without leading zeroes. Earliest accepted package is 0.1.0-alpha.1.
- File limits are 2,048 entries, 16 MiB per file, 64 MiB total and a 512 KiB manifest. The supported release names use up to 16 components and 240 ASCII bytes.
- Linux requires a filesystem with directory synchronization, advisory locks and atomic same-volume rename. If exclusive rename is unavailable, first publication uses an exclusive hard link and then removes the temporary name. Interrupting precisely between these operations may leave two hard links. Verification then refuses the ambiguity. Use the fresh-root recovery above. Windows uses non-reparse directory handles and wide paths. File manager and browser path limits can differ.
- C++17, Windows system BCrypt or Linux OpenSSL 3 `libcrypto.so.3` provide SHA-256. Linux links the one-shot SHA256 ABI without development headers. No OpenSSL library is bundled in the archive.

From the project root, use an existing project-local build folder. These examples test synthetic upgrade packages. Add `--old` with the reviewed original archive and `--new` with the reviewed candidate archive plus `--runtime` with the matching trusted runtime build to exercise release bytes and launch both versions.

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror setup/manager.cpp -municode -static -lbcrypt -o build/rove-manage.exe
py -3.12 -I -B tests/manager.py --exe build/rove-manage.exe
```

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror setup/manager.cpp -l:libcrypto.so.3 -o build/rove-manage
python3 -I -B tests/manager.py --exe build/rove-manage
```

测试仅在项目 `build/manager-*` 临时目录写入，包含非法路径、版本排序、内容损坏、链接、Unicode 与长路径、进程中断、回退和保留用户文件。没有提供实际压缩包时，测试采用明确标识的合成包，不验证新版运行时本身。

### Missing state or unavailable storage · alpha.3 新增

An existing valid owner with no current journal returns journal_missing. On Linux ENODATA during path lookup (fstatat) or file read returns storage_no_data. The CLI exits unsuccessfully. Stop and check that the original volume and folder are accessible. Run status again explicitly, then verify before using or changing the installation. If status reports removing, retry uninstall only if removal is still intended. For persistent errors preserve the folder and install in a new empty location. Do not substitute an old journal or delete the owner lock. This also applies when a crash strands an owner before the first commit or after journal removal.

若已有有效的所有权文件但安装日志缺失，管理器返回 journal_missing。Linux 查找或读取时遇到 ENODATA 会报告 storage_no_data。先确认原磁盘和目录可读，再手动执行 status 和 verify。若处于 removing 且仍要卸载，才继续卸载。若问题持续，请保留原目录，选择新的空目录安装。禁止手工替换日志或删除锁文件。这些改动未打入已发布的 alpha.2。
