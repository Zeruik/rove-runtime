# SPDX-License-Identifier: MIT
"""Rove local SDK / 本地合成数据开发包"""
from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    commands = {"lab":"rove_session.py", "timeline":"rove_node.py",
                "history":"rove_continuous.py", "window":"rove_window.py"}
    if len(sys.argv)<2 or sys.argv[1] in ("-h","--help"):
        print(__doc__)
        print("lab       Sealed synthetic RN1 session / 合成多类型会话")
        print("timeline  RN1 --history replay or raw pipe / 回放或原始管道")
        print("history   Full verified temperature history / 全档核验、连续读取与迁移")
        print("window    Build index or read one chunk / 生成目录或读取单块")
        print("h4        Original recording commands / 旧录制命令")
        print("Use COMMAND --help for arguments.")
        sys.exit(0)
    command = sys.argv.pop(1)
    if command == "h4":
        path = root/"h4.py"
    elif command in commands:
        path = root/"rove_sdk"/commands[command]
    else:
        sys.exit("Unknown command / 未知命令")
    if command == "window":
        # Keep the standalone RWI1 CLI unchanged. The kit shares archive/pin/source
        # ordering with history. Preserve option parsing after the subcommand.
        if len(sys.argv) < 5 or any(x in ("-h","--help") for x in sys.argv[1:4]):
            print("window ARCHIVE PIN SOURCE build INDEX")
            print("window ARCHIVE PIN SOURCE read PRODUCER JOURNAL CHUNK GENERATION "
                  "--consumer NAME [--create] [--limit N] [--retry-unknown] "
                  "[--window INDEX TRUSTED_INDEX_SHA]")
            sys.exit(0 if any(x in ("-h","--help") for x in sys.argv[1:]) else 2)
        sys.argv[2],sys.argv[3] = sys.argv[3],sys.argv[2]
    runpy.run_path(str(path),run_name="__main__")
