#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Initialize the OMS toolkit on Windows."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED = (("frida", "frida"), ("psutil", "psutil"), ("websocket-client", "websocket"))


def main() -> int:
    print("=== OMS 工具初始化 ===", flush=True)
    if os.name != "nt":
        print("[错误] 此初始化脚本目前只支持 Windows。", flush=True)
        return 1

    if sys.version_info[:2] != (3, 12):
        print("[错误] 需要 Python 3.12 x64；当前版本：", sys.version.split()[0], flush=True)
        print("请安装 Python 3.12，并勾选 Add python.exe to PATH，然后重新运行 setup.bat。", flush=True)
        return 1

    print("Python:", sys.executable, flush=True)
    pip_cmd = [sys.executable, "-m", "pip", "install", "-i",
               "https://pypi.tuna.tsinghua.edu.cn/simple", "frida", "psutil", "websocket-client"]
    print("正在安装依赖 frida、psutil、websocket-client ...", flush=True)
    try:
        subprocess.run(pip_cmd, check=True)
    except subprocess.CalledProcessError as exc:
        print("[错误] pip 安装失败，退出码：", exc.returncode, flush=True)
        return exc.returncode or 1

    python_exe = Path(sys.executable).resolve()
    launcher = python_exe.with_name("omslauncher.exe")
    try:
        if python_exe != launcher:
            shutil.copy2(python_exe, launcher)
        selected = launcher if launcher.is_file() else python_exe
    except OSError as exc:
        print("[提示] 不能创建 omslauncher.exe，将直接使用 Python：", exc, flush=True)
        selected = python_exe

    try:
        (ROOT / "python_exe.txt").write_text(str(selected), encoding="utf-8")
    except OSError as exc:
        print("[错误] 无法写入 python_exe.txt：", exc, flush=True)
        return 1

    config = ROOT / "config.json"
    example = ROOT / "config.example.json"
    if not config.exists():
        try:
            shutil.copy2(example, config)
            print("已从 config.example.json 创建 config.json。", flush=True)
        except OSError as exc:
            print("[错误] 无法创建 config.json：", exc, flush=True)
            return 1
    else:
        print("保留现有 config.json。", flush=True)

    print("\n初始化完成。", flush=True)
    print("1. 双击 open_config.bat 填写自己的 API Key 和模型。", flush=True)
    print("2. 双击 test_ai.bat 验证 API。", flush=True)
    print("3. 安装 OMS 考试客户端后，双击 oms_start_all.bat 启动。", flush=True)
    print("Python launcher:", selected, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
