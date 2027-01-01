# Which result can I use? / 哪个结果现在能用？

[Source / 源码](../examples/first_result.cpp) · [Observed output / 运行记录](../evidence/first-result.jsonl) · [Back to Rove / 返回首页](../README.md)

**Source experiment / 源码实验** · The program uses ordinary C++ delivery, the capability directory, the derived result store and the mean contract together. It runs entirely in memory with fixed synthetic inputs. It accepts no data paths, connects to no service and starts no tasks outside the example.<br>
程序将普通 C++ 交付、能力目录、派生结果存储和均值契约连在一起。它只用固定合成输入，在内存中运行。不接收文件路径，不连接服务，不启动外部任务。

## Run from the repository root / 在仓库根目录运行

Use a trusted C++17 g++ and a fresh build directory. The source lives on the development branch. The Room SDK ZIPs and released runtime omit this lesson. No installation or ROS environment is required if you already have the compiler.<br>
使用可信的 C++17 g++ 和新建构建目录。示例在仓库开发源码中，已发布运行时和 Room SDK 压缩包均不包含它。已有编译器时无需安装其他软件或配置 ROS。

**Windows PowerShell / Windows 命令行**

```powershell
New-Item -ItemType Directory -Path build/first-result -ErrorAction Stop
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental examples/first_result.cpp -o build/first-result/first-result.exe
if ($LASTEXITCODE -ne 0) { throw "Build failed / 编译失败" }
.\build\first-result\first-result.exe
```

**Linux shell · Debian 13 / Linux 终端 · Debian 13**

```sh
mkdir -p build && mkdir build/first-result &&
  g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental examples/first_result.cpp -o build/first-result/first-result &&
  ./build/first-result/first-result
```

Windows g++ 16.2.0 and an [independent native Debian 13 x86-64 run / 原生 Debian 13 独立验证](../evidence/first-result-debian.jsonl) produced identical eight-line output after LF normalization. The Debian tester used g++ 14.2.0-19 on [the pinned revision / 固定提交](https://github.com/Zeruik/rove-runtime/tree/fc8f71b1edc41d6ff8e9aa67982556f1a4dbb818). Compilation and execution each exited 0 with empty stderr. A second reviewer checked nine pinned files, exit codes, output and artifact hashes. We received the external report and independently reconstructed the stdout digest from the archived Windows lines.<br>
Windows g++ 16.2.0 与独立原生 Debian 13 x86-64 运行的八行输出按 LF 统一后逐字节一致。Debian 使用固定提交和 g++ 14.2.0-19，编译和运行均退出 0，标准错误均为空。第二位复核者核对了九份锁定文件、退出码、输出和产物摘要。本仓库记录外部验证报告，并从已存 Windows 输出独立重建标准输出摘要。

**Stdout / 标准输出** · 389 bytes / 字节 · LF including final newline / 末行含换行 · SHA256 `39c1aee8de14105865399281e46e80ad6e4f3486dc4973c1e90e3ab6b2f2c1ca`

The earlier Ubuntu 24.04 WSL disk mount failure remains unresolved. Debian ran separately. This checks deterministic synthetic output only. It establishes no hardware, ROS, timing or performance guarantee. The Linux capability in the fixture is synthetic.<br>
此前 Ubuntu 24.04 WSL 的磁盘挂载失败仍未解决。Debian 独立运行。本次仅核验确定性合成输出，未验证硬件、ROS、时延或性能。夹具中的 Linux 能力声明也是模拟条件。

## Read the trace / 读懂输出

The ordinary path delivers each accepted input to both active readers, draining each queue immediately. Each reader takes three samples. The optional store ingests the same input versions once. The simulation advances only on explicit calls. The 2 ms duration and 64 KiB requirement are declared inputs, not measured performance.<br>
普通路径每次发布成功后，两个活跃读者立即从各自队列取出消息，各收到三条。可选存储按同一组输入版本各接收一次。仿真时钟由示例显式推进。2 毫秒耗时和 64 KiB 需求是声明值，未测量实际性能。

| Time / 时刻 | What to check / 核对内容 |
|---|---|
| 0 ms | Observations are 21 °C and 22 °C. A 63 KiB request fails before computation. The next request explicitly allows 64 KiB.<br>两条观测为 21 °C 和 22 °C。63 KiB 预算在计算前被拒绝。下一次独立请求明确允许 64 KiB。 |
| 2 ms | A and B share result 1 at 21.5 °C after one calculation. Removing the capability binding yields unknown. Changing the output by 0.001 °C yields reject.<br>A 和 B 共享一次计算的结果 1，均值为 21.5 °C。拿掉能力绑定得到未知。将输出改动 0.001 °C 则被拒绝。 |
| 6 ms | A’s permission ends exactly here. B can still use result 1. The inputs expire later at 20 ms.<br>A 的权限恰在此刻到期。B 仍可使用结果 1。输入本身到 20 毫秒才过期。 |
| 7 ms | The right source reports 22 °C again at sequence 2. Result 1 is superseded. B may inspect it only as history. No new calculation starts.<br>右侧来源以序号 2 再次报告 22 °C。结果 1 已被替代，B 只能把它当作历史查看。没有启动新计算。 |

Exit code 0 means all checks passed. A failed check reports its step and exits with code 1. Inspect the input versions and permits before issuing any new request. A missing receipt stays unknown.<br>
退出码 0 表示检查通过。失败时程序报告步骤并以 1 退出。再次请求前先核对输入版本和读者权限。缺失的回执仍为未知。

## Follow the code / 跟读源码

1. [Observation / 观测](../include/rove/runtime.hpp) · `publish` and `take` move typed samples. Queue acceptance records no completed computation.<br>
   通过这两个接口传递有类型的样本。进入队列不能证明计算完成。
2. [Demand and matching / 需求与匹配](../src/experimental/rove/capability.hpp) · `Directory::select` checks the requested contract, active offer, deadline, permission and spare capacity. The caller checks the binding again before finishing. No resources are reserved by selection.<br>
   目录核对契约、活跃能力、期限、权限和剩余容量。调用方在完成前再次核对绑定。匹配本身不会预留资源。
3. [Attempt and result / 执行尝试与结果](../src/experimental/rove/derived_result.hpp) · `Store::request` can return an existing result or a pending attempt. Only `finish` commits a new result. Each reader has its own permit.<br>
   请求可返回已有结果或待完成的尝试。只有完成尝试才提交新结果。每位读者使用独立许可。
4. [Use and review / 使用与复核](../src/experimental/rove/mean_contract.hpp) · `inspect` checks arithmetic, identity and eligibility. A history query needs specific permission. Neither inspection nor reading reissues work.<br>
   核验计算、身份与使用资格。查阅历史需要单独授权。核验和读取均不会重新派发任务。

The program compares two questions about the same inputs, delivery and permission to use a derived value. A conventional versioned cache can also enforce these rules. See the [lazy cache comparison / 惰性缓存对照](DERIVED-RESULT.md). There is no timing or traffic claim here.<br>
示例在同一输入上分别回答“消息有没有送到”和“派生值能否使用”。常规版本化缓存也可实施相同规则。这里没有得出速度或流量优势。

## Integration boundary / 整合边界

The [notification stream / 通知流](RFC-004.md), [composite graph / 组合图](COMPOSITE.md) and [resource policy / 资源策略](RESOURCE-POLICY.md) have separate clocks, identities or budgets. This program does not dispatch through them. It uses no prediction, remote provider or device.<br>
通知流、组合图与资源策略各自管理时钟、身份或预算。示例未通过它们调度，也未启用预测、远端计算提供方或设备。

A future integration must bind the source session, membership epoch, reader grant, capability revision and exact result dependencies to a shared time domain. Check them before commitment and again on use. If the mapping is unknown, withhold current use. Keep history and ordinary observations independently readable under their own grants.<br>
后续整合须将来源会话、成员代次、读者授权、能力修订和结果依赖绑定到同一时间域。在提交前和使用时各核对一次。时间映射未知时不作当前使用。历史与普通观测按各自权限独立可读。

[Separate Windows demand trial / 独立的 Windows 按需计算试验](DEMAND-RESULTS.md)

## Same value, different producer revision / 数值相同，能力版本已变

[Run the second example / 第二个示例](../examples/bound_read.cpp) · C++17 · MIT

From the repository root, use a C++17 compiler with GCC-compatible options. The example uses fixed local data. It does not load a driver or start a service.<br>
在仓库根目录使用兼容 GCC 选项的 C++17 编译器。示例只处理固定本地数据，不加载驱动或启动服务。

Linux (Bash) / Linux 终端

```bash
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental examples/bound_read.cpp -o bound_read
./bound_read
```

Windows (PowerShell, MinGW-w64) / Windows 终端（需 MinGW-w64）

```powershell
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Iinclude -Isrc/experimental examples/bound_read.cpp -o bound_read.exe
if ($LASTEXITCODE -eq 0) { .\bound_read.exe }
```

Expected output / 预期输出

```text
budget=63 refused calculations=0
budget=64 mean_mC=21500 current
replacement cached=21500 old_binding=reject new_binding_only=unknown
new_inputs mean_mC=21500 previous_attempt=reject current=2
deadline current=reject history=1 calculations=2
```

1. **Budget / 预算** — The offer needs 64 KiB after the foreground reserve. A 63 KiB request stops before computation. The numbers are declarations, not measured RAM.<br>
   扣除前台预留后，该能力需要 64 KiB。63 KiB 的请求在计算前停止。这里用的是声明值，未测实际内存。
2. **Binding / 绑定** — Save the directory selection when computing. Replacing the offer invalidates its revision. A cached mean can still match the inputs. A new selection alone gives no evidence about who computed it, so this example reports `unknown` without retrying.<br>
   计算时保存目录选择。替换能力声明后，旧修订号失效。缓存均值仍可能符合输入。仅凭新选择无法确认旧结果的计算来源，示例返回 `unknown`，不自动重试。
3. **Result / 结果** — A new observation with the same value and an explicit request produce result 2. A claim carrying result 1's attempt fails. At the request deadline, current use fails while the reviewer can inspect result 1 as history.<br>
   新观测即使数值相同，也会在显式请求后产生结果 2。给它填入结果 1 的尝试编号会被拒绝。达到请求期限后不能当作当前值使用，审阅者仍可按历史身份查看结果 1。

The example keeps the selection in memory beside the result. This check applies only to this trusted, sequential example. It does not authenticate providers, change the cache or store a binding in the offline archive. The Linux label describes a fictional offer. Ordinary subscription and prediction settings are unchanged.<br>
示例在内存中把能力选择与结果一同保留。检查仅适用于这个可信顺序示例。它不认证提供方，不修改缓存，也不向离线档案写入绑定。Linux 标签仅描述虚构的能力提供方。普通订阅和预测设置保持不变。
