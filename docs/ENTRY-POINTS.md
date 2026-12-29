# Rove · 公开入口 / Published entry points

As checked at a2879af. CI (continuous integration) builds and tests a
particular source revision. A successful job covers the tests it ran.
CLI means command-line interface. MCP (Model Context Protocol) is a
separate interface for AI clients. No public Rove MCP server or MCP
tool manifest was found in this revision or the three kits below.

|公开版本|入口|用途|
|---|---|---|
|[Runtime alpha.5](https://github.com/Zeruik/rove-runtime/releases/tag/v0.1.0-alpha.5)|bin/rove-runtime.exe on Windows|本地合成演示、记录、回放、图查询|
|[H5 SDK](https://github.com/Zeruik/rove-runtime/releases/tag/sdk-h5-preview.1)|run.py lab and run.py timeline --history|使用独立 C++ 生产端及 Python 命令行读取 RN1|
|[Observation SDK v1](https://github.com/Zeruik/rove-runtime/releases/tag/sdk-observation-v1-preview.1)|examples/room_observe.py|需先编译 C++ 示例，再运行普通订阅|

Windows PowerShell, from a fresh extracted alpha.5 Windows package directory:

    .\bin\rove-runtime.exe version
    .\bin\rove-runtime.exe demo --count 3 --record room.rvr --json
    .\bin\rove-runtime.exe replay --input room.rvr --json

The published Windows ZIP was checked against its SHA-256. These commands
returned success with synthetic data in a temporary workspace. Use a new
output path. Alpha.5 RVR and the SDK's RN1 are distinct file formats.
See [H5](LOCAL-CANDIDATE.md) and [Observation](OBSERVATION-SDK.md) for builds.

CI 是提交后的自动构建和测试。CLI 供人在终端运行。MCP 供 AI 客户端
发现和调用工具。当前没有核实到公开的 Rove MCP 服务。若以后提供，
建议先限于只读归档查询，并让历史和实时数据有明确的不同标记。

[MCP stdio](OBSERVATION-MCP.md) · Local source experiment after a2879af. Not included in any published package.

[Independent MCP client](OBSERVATION-MCP.md#independent-client) · Local independent Node stdio client example. Not bundled in the public SDK.
