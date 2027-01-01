# Rove Result History · 结果历史

**1.0.0-preview.1 · C++17 source example / C++17 源码示例**<br>
TechABJ · zeruik@qq.com · MIT · unsigned / 未签名

Two calculations both give **five words**. A source revision changed between them. Which result is usable now? Which can you still read as history? Start with this offline example. It uses five built-in synthetic texts and discrete simulation ticks. It never opens a user document or a network connection.<br>
两次统计都是 **5 个词**，但有一个来源已经换版。现在能用哪一次？哪一次只能作为历史查阅？这个离线例子使用五段内置合成文本和模拟时刻，不打开个人文档，也不联网。

## 1 · Run the lesson / 运行第一课

Download [rove_history.cpp](rove_history.cpp) or enter the directory containing that file. Use an existing C++17 g++ compiler in a fresh working directory. No runtime installation, ROS or Python is required for the demo.<br>
下载 [rove_history.cpp](rove_history.cpp)，或进入包含该文件的目录。请在新目录使用已有的 C++17 版 g++ 编译器。演示无需安装运行时、ROS 或 Python。

Linux

```sh
g++ -std=c++17 -O2 rove_history.cpp -o rove-history
./rove-history demo --zh
./rove-history demo
```

Windows PowerShell · g++

```powershell
g++ -std=c++17 -O2 rove_history.cpp -o rove-history.exe
.\rove-history.exe demo --zh
.\rove-history.exe demo
```

Use a UTF-8 terminal for Chinese output. If the compiler is missing, stop and use a trusted toolchain from your own development environment. Both languages show the same six decisions.<br>
中文输出请使用 UTF-8 终端。如果找不到编译器，请先使用自己开发环境中的可信工具链。两种语言展示同样六次判定。

| Read / 读取 | Meaning / 含义 |
|---|---|
| 72.1 · stale | Source 3 changed from version 3 to 4. Keep the five-word count as history. / 来源 3 从第 3 版变到第 4 版。原来的五词结果只能作为历史。 |
| 72.2 · revalidated | Same count with the newer inputs. Eligible at tick 12. / 新输入所得计数相同，在时刻 12 可用。 |
| View 3, minimum 4 · below-floor | The reader independently remembers that at least view 4 is required. Reject the old table and withhold both values. / 读端另存的下限要求至少第 4 代。拒绝旧表，当前值和历史值均不提供。 |
| View 4, 72.2 · revoked | Withdrawal blocks both views. The earlier result does not become current again. / 撤销后两种读取均被阻止，早先的结果也不会重新生效。 |
| 73.1, tick 23 · revalidated | A second session counts 18 bytes. / 另一个会话按字节计数，结果为 18。 |
| 73.1, tick 24 · expired | At the deadline only an explicitly requested historical copy is available. / 到期时只能显式回读历史。 |

## 2 · Read after a restart / 在新进程中读取

In a fresh Linux directory, write view 3 once and read it with two independently supplied minimum generations. The second read deliberately fails with exit 3. Never redirect over a saved original.<br>
在新的 Linux 目录写出第 3 代表，再由两个新进程提供不同的独立下限。第二次读取应以退出码 3 拒绝。不要覆盖原档。

```sh
set -C
./rove-history index-save 3 > view3.rti
./rove-history review 3 3 72 2 12 --history < view3.rti
./rove-history review 4 3 72 2 12 --history < view3.rti
```

Windows users can use the following binary-safe Python check. Avoid redirecting binary data through a text pipeline. From the same directory on either platform, use Python 3.10+ and g++ to compile and test in a temporary directory. No packages to install.<br>
Windows 下请使用以下 Python 二进制检查，避免让文本管道转换原始字节。两平台均可在同一目录用 Python 3.10+ 和 g++ 临时编译并验证，无需额外软件包。

```text
Linux     python3 -I -B -S check.py
Windows   py -3 -I -B -S check.py
```

The argument order is `review MINIMUM VIEW SESSION SERIAL TICK [--history]`. VIEW selects one of four known synthetic tables. A minimum of 0 means missing independent evidence. Keep this number separately. Never copy it from the table under review. Missing files, bad versions and damaged frames must not supply values. Exit 2 indicates usage error. Exit 3 means the table could not be admitted or the stream failed. With exit 0 still read the current status. A successfully opened table can contain an expired or revoked result.<br>
参数顺序为下限、表代际、会话、序号、模拟时刻和可选历史请求。表代际只能选 1 至 4。下限为 0 表示缺独立依据。请将下限与待审资料分开保存，不可从待审表中复制。缺档、错版或损坏均不能产生数值。退出码 2 为参数错误，3 为拒绝接收或流错误。即使退出码为 0 也要看当前状态，成功打开的表仍可能包含过期或已撤销的结果。

## 3 · Why the reader can decline a result / 读端为什么会拒绝

The tutorial supplies fixed source versions, clock and active sessions. To test the lower-level reader, the checker sends a complete view and independent evidence over standard input. The key is a session and serial pair. One retained reader must check each read, including after an identical reload. Only a newer row in the same session supersedes an old one.<br>
教学入口使用预设来源版本、时钟和活动会话。核验脚本通过标准输入，给底层读取器分别提供完整视图和独立依据。每条记录由会话和序号共同标识。重复加载相同内容后仍要逐次核验，只有同会话的新条目才会取代旧条目。

At tick 12 a reader may learn that source 3 expires at 13 while the computation version is missing. It must answer `unknown`. Even if the next request restores the computation version and repeats the old deadline, the result is `expired` at 13. A newer known source revision makes it `stale`. Evidence for another session or clock cannot change this decision.<br>
在时刻 12，读端得知来源 3 的期限缩短到 13，同时计算版本缺失。此时必须答复 `unknown`。即使下一次请求补齐版本并重发旧期限，到了 13 也只能答复 `expired`。若已知来源换版，则为 `stale`。其他会话或时钟提供的信息不能改变这一判断。

```text
load stream generation crc32 N
history session serial allowed
current session serial active_session clock now epoch api mask v1 v2 v3 v4 v5 end1 end2 end3 end4 end5
```

Each line ends in LF. Immediately after the load line send exactly N bytes. Only explicitly selected sources count. A missing or damaged table blocks both reads while retaining the last table for an explicit recheck. No automatic retry. A status of `denied` means there was no permission to view history.<br>
每行以 LF 结尾，加载行后紧跟 N 字节。只检查明确选择的来源。表格缺失或损坏时两种读取都停止，保留上一张表等待显式复核，不自动重试。`denied` 表示未获历史读取许可。

## 4 · Boundaries / 使用边界

- **A floor is only a lower bound.** A known minimum of 4 rejects generation 3. If the minimum, declaration and data all roll back to 3, a new process can still accept 72.2. The check reproduces this limitation. CRC32 catches accidental changes. It cannot authenticate a source or establish the latest state.<br>
  **下限不能证明最新。** 独立保留的下限 4 能拒绝第 3 代。若下限、声明和数据一起退到第 3 代，新进程仍可能接受已撤销的 72.2。检查脚本保留此反例。CRC32 仅检测意外损坏，不能认证来源或证明最新状态。
- RTI1 holds three immutable RTS1 records across sessions. Each record uses 120 bytes. One, two and three records require 148, 268 and 388 bytes. An independent head adds 20 logical bytes. A separate 64-bit floor adds 8 more, excluding command framing. Withdrawn slots count against capacity. Withdrawal is a reader rule and cannot erase a copy already delivered.<br>
  RTI1 跨会话最多保存三条不可变的 RTS1 记录，每条 120 字节。一至三条分别需要 148、268、388 字节。独立声明另计 20 逻辑字节，另存的 64 位下限再计 8 字节，未含命令封装。已撤销条目仍占容量。撤销只约束读取，无法擦除已交付副本。
- The low-level `index` mode accepts controlled teaching frames. Use `index --minimum N` for an explicit floor. Plain `index` retains the original in-memory baseline without an independent restart floor. See [check.py](check.py) for exact input. One reader retains tighter deadlines and clock progress through repeated loads. These guards expire with the process. Recheck every use with fresh evidence. A history result proves neither timely delivery nor processing.<br>
  底层 index 模式只接收教学帧，可显式指定代际下限。不指定时保留原内存基线，不额外保护重启下限。确切输入见 [check.py](check.py)。同一读端重复恢复会保留收紧的期限和时间进度，这些约束随进程结束而丢失。每次使用都需要重新核对依据。历史结果不能证明及时交付或处理成功。
- This separate lesson leaves Room SDK, RN1, subscriptions and prediction defaults unchanged. It does not include device access, ROS integration, a durable witness or guarantees about speed, concurrency, crash recovery or power loss. For rollback keep previous builds and source files separate. Remove only the new lesson directory after saving any needed examples.<br>
  独立示例不改变 Room SDK、RN1、普通订阅和默认关闭的预测。没有设备访问、ROS 集成或独立持久见证，也不保证性能、并发、崩溃恢复或断电安全。回退时直接使用旧目录。保存所需样例后，只删除新增的示例目录即可。

Tested on Debian 13 x86-64 with GCC 14.2. Windows commands are provided for reference. No Windows or ROS validation is claimed for this example.<br>
本示例在 Debian 13 x86-64 和 GCC 14.2 上实测。Windows 命令供参考，本轮未验证 Windows 或 ROS。
