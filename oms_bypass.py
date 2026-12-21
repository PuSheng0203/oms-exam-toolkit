#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OMSClient 本地测试绕过启动器
---------------------------
1. 以 QTWEBENGINE_REMOTE_DEBUGGING=PORT 启动 OMSClient，打开 QtWebEngine DevTools（仅 127.0.0.1）。
2. 附加 Frida，Hook Qt6WebSockets 的 sendBinaryMessage，把上报给监考端的事件
   （ClientMessage.command == REPORT 且 AlertType 属于监控事件）改写成 UNKNOWN_COMMAND，
   服务端会忽略，不再产生告警。
3. 保持运行，直到 OMSClient 退出或 Ctrl+C。

用法（建议用改名后的 python 启动，避免进程黑名单按名字命中）：
    omslauncher.exe oms_bypass.py
    omslauncher.exe oms_bypass.py --port 9333 --verbose
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
import signal

try:
    import frida
except ImportError:
    print("缺少 frida，请先: pip install -i https://pypi.tuna.tsinghua.edu.cn/simple frida")
    sys.exit(1)

try:
    import psutil
except ImportError:
    psutil = None

DEFAULT_EXE = ""
DEFAULT_DROP = [5, 6, 7, 9, 10]  # DISK / PROCESS / SCREENSHOT / NETWORK_PORT / NETWORK_CONNECTION

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(HERE, "oms_bypass.log")


def log(msg):
    line = time.strftime("[%H:%M:%S] ") + str(msg)
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_elevated():
    params = subprocess.list2cmdline([os.path.abspath(__file__)] + sys.argv[1:])
    rc = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, params,
        os.path.dirname(os.path.abspath(__file__)), 1
    )
    return rc > 32


def find_oms_exe():
    env = os.environ.get("OMS_CLIENT_EXE")
    if env and os.path.isfile(env):
        return env
    candidates = [
        DEFAULT_EXE,
        r"C:\Program Files\OMS\OMSClient.exe",
        r"C:\Program Files (x86)\OMS\OMSClient.exe",
        r"C:\OMS\OMSClient.exe",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for sub in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                try:
                    with winreg.OpenKey(root, sub) as k:
                        for i in range(winreg.QueryInfoKey(k)[0]):
                            try:
                                name = winreg.EnumKey(k, i)
                                with winreg.OpenKey(k, name) as sk:
                                    disp = winreg.QueryValueEx(sk, "DisplayName")[0]
                                    loc = winreg.QueryValueEx(sk, "InstallLocation")[0]
                                if ("OMS" in str(disp) or "监考" in str(disp)) and loc:
                                    p = os.path.join(str(loc), "OMSClient.exe")
                                    if os.path.isfile(p):
                                        return p
                            except Exception:
                                pass
                except Exception:
                    pass
    except Exception:
        pass
    return None


def kill_existing():
    if psutil is None:
        return
    killed = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info["name"] or "").lower() in ("omsclient.exe", "qtwebengineprocess.exe"):
                p.kill()
                killed.append(p.info["pid"])
        except Exception:
            pass
    if killed:
        log("已结束旧进程: " + ", ".join(str(x) for x in killed))
        time.sleep(1.0)


def find_oms_pids():
    if psutil is None:
        return []
    pids = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info["name"] or "").lower() == "omsclient.exe":
                pids.append(p.info["pid"])
        except Exception:
            pass
    return pids


def wait_cdp(port, timeout=12):
    import urllib.request
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1) as r:
                data = json.loads(r.read().decode("utf-8"))
                return data
        except Exception:
            time.sleep(0.4)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--drop", default=",".join(str(x) for x in DEFAULT_DROP),
                    help="要丢弃的 AlertType 列表，默认 5,6,7,9,10")
    ap.add_argument("--drop-all", action="store_true", help="丢弃所有 REPORT（不推荐，可能影响服务端要求的截图/必报事件）")
    ap.add_argument("--keep-screenshots", action="store_true", help="保留实时截图（SCREENSHOT_EVENT），只丢弃含“显示器”的截图类事件")
    ap.add_argument("--restart", action="store_true", help="结束已运行的 OMSClient 并重新启动（会掉回扫码页，考试中勿用）")
    ap.add_argument("--attach-only", action="store_true", help="不启动新客户端，只附加 Hook 到已运行的 OMSClient")
    ap.add_argument("--with-watch", action="store_true", help="启动后自动开始抓取考试页面快照")
    ap.add_argument("--with-stealth", action="store_true", help="启动后自动向页面注入 stealth.js（屏蔽失焦/可见性事件）")
    ap.add_argument("--with-auto", action="store_true", help="启动后自动开始读题/答题（使用 config.json）")
    ap.add_argument("--watch-timeout", type=int, default=7200, help="抓取脚本运行秒数，默认 7200")
    ap.add_argument("--verbose", action="store_true", help="打印每条 WebSocket 消息")
    ap.add_argument("--drop-cmd", default="", help="调试用：额外丢弃指定 ClientMessage command，默认空")
    ap.add_argument("--no-elevate", action="store_true", help="不自动请求管理员权限（调试用）")
    ap.add_argument("--test", action="store_true", help="加载后测试协议解析器并退出")
    args = ap.parse_args()

    # OMS 需要管理员权限配置 Windows 网络限制，否则会弹“配置网络限制失败”并退回登录
    if not args.no_elevate and not is_admin():
        log("当前不是管理员，正在请求提权（UAC 请点“是”）...")
        if relaunch_elevated():
            return
        log("提权失败或被取消；将以普通权限继续（网络限制可能失败）")

    exe = os.path.abspath(args.exe)
    if not os.path.isfile(exe):
        found = find_oms_exe()
        if found:
            exe = found
            log("自动找到 OMSClient: " + exe)
        else:
            log("找不到 " + exe + "，请用 --exe 指定 OMSClient.exe 的完整路径")
            sys.exit(1)
    workdir = os.path.dirname(exe)

    drop_types = [int(x) for x in args.drop.split(",") if x.strip() != ""]
    config = {
        "dropTypes": drop_types,
        "dropAllReports": bool(args.drop_all),
        "keepScreenshots": bool(args.keep_screenshots),
        "dropCommands": [int(x) for x in args.drop_cmd.split(",") if x.strip() != ""],
        "verbose": bool(args.verbose),
    }

    js_path = os.path.join(HERE, "oms_hook.js")
    js_src = open(js_path, encoding="utf-8").read().replace("__CONFIG__", json.dumps(config))
    # 把 hook js 存一份便于排查
    try:
        open(os.path.join(HERE, "oms_hook.loaded.js"), "w", encoding="utf-8").write(js_src)
    except Exception:
        pass

    if args.attach_only:
        pids = find_oms_pids()
        if not pids:
            log("没有找到正在运行的 OMSClient")
            return
        pid = pids[0]
        proc = None
        log("附加到现有 OMSClient pid=%d（不重启）" % pid)
    else:
        existing = find_oms_pids()
        if existing and not args.restart:
            log("检测到 OMSClient 已在运行 (pid=%s)。为避免扫码后掉回登录页，不自动重启。" % existing)
            log("如确实需要重启，请先关闭客户端，或加 --restart（会掉回扫码页）。")
            return
        if args.restart:
            kill_existing()
        env = os.environ.copy()
        env["QTWEBENGINE_REMOTE_DEBUGGING"] = str(args.port)
        log("启动: " + exe)
        log("DevTools: http://127.0.0.1:%d/json" % args.port)
        log("丢弃 AlertType: " + (",".join(map(str, drop_types)) if not args.drop_all else "ALL"))
        proc = subprocess.Popen([exe], cwd=workdir, env=env)
        pid = proc.pid

    def on_message(message, data):
        if message.get("type") == "send":
            payload = message.get("payload") or {}
            if isinstance(payload, dict) and payload.get("type") == "log":
                log(payload.get("msg"))
            else:
                log(payload)
        else:
            log(message)

    session = None
    script = None
    try:
        # 等 Qt6WebSockets 加载完成再附加更稳；轮询附加
        deadline = time.time() + 10
        while time.time() < deadline:
            if proc is not None and proc.poll() is not None:
                log("OMSClient 已退出，exit=%s" % proc.returncode)
                return
            try:
                session = frida.attach(pid)
                break
            except Exception:
                time.sleep(0.2)
        if session is None:
            log("无法附加 Frida")
            return
        script = session.create_script(js_src)
        script.on("message", on_message)
        script.load()
        log("Frida 已附加，pid=%d" % pid)

        if args.test:
            def varint(n):
                out = bytearray()
                while True:
                    b = n & 0x7f
                    n >>= 7
                    if n:
                        out.append(b | 0x80)
                    else:
                        out.append(b)
                        return bytes(out)

            def enc_report(t, desc=""):
                d = desc.encode("utf-8")
                payload = b"\x08" + varint(t)
                if d:
                    payload += b"\x12" + varint(len(d)) + d
                msg = b"\x08\x04\x2a" + varint(len(payload)) + payload
                return msg.hex()

            # 合成 ClientMessage: cmd=REPORT(4), report type=6 (PROCESS_EVENT)
            r6 = script.exports_sync.check("08042a050806120178")
            r8 = script.exports_sync.check("08042a050808120178")
            r1 = script.exports_sync.check("080112240a0b3139322e3136382e302e32120c4432333644423446463638411a05322e312e332001")
            r7m = script.exports_sync.check(enc_report(7, "检测到使用多个显示器"))
            r7s = script.exports_sync.check(enc_report(7, "实时截图"))
            log("test report type=6 -> %s" % json.dumps(r6, ensure_ascii=False))
            log("test report type=8 -> %s" % json.dumps(r8, ensure_ascii=False))
            log("test register cmd=1 -> %s" % json.dumps(r1, ensure_ascii=False))
            log("test type=7 multi-monitor -> %s" % json.dumps(r7m, ensure_ascii=False))
            log("test type=7 screenshot -> %s" % json.dumps(r7s, ensure_ascii=False))
            # 检查成功条件
            ok = (r6.get("drop") is True and r8.get("drop") is False and r1.get("drop") is False
                  and r7m.get("drop") is True)
            if args.keep_screenshots:
                ok = ok and (r7s.get("drop") is False)
            else:
                ok = ok and (r7s.get("drop") is True)
            log("PARSER TEST " + ("OK" if ok else "FAILED"))
            return

        targets = wait_cdp(args.port, 12)
        if targets:
            log("DevTools 就绪: " + json.dumps(targets, ensure_ascii=False)[:500])
        else:
            log("警告: DevTools 端口未响应（可能被安全软件拦截）")

        children = []
        logs_dir = os.path.join(HERE, "logs")
        os.makedirs(logs_dir, exist_ok=True)

        def start_child(script, script_args, logname):
            try:
                logf = open(os.path.join(logs_dir, logname), "a", encoding="utf-8")
                env2 = os.environ.copy()
                env2["PYTHONUNBUFFERED"] = "1"
                env2["PYTHONIOENCODING"] = "utf-8"
                p = subprocess.Popen(
                    [sys.executable, os.path.join(HERE, script)] + script_args,
                    cwd=HERE, stdout=logf, stderr=subprocess.STDOUT, env=env2
                )
                children.append((p, logf, script))
                log("已启动 %s pid=%d 日志=%s" % (script, p.pid, os.path.join(logs_dir, logname)))
                return p
            except Exception as e:
                log("启动 %s 失败: %s" % (script, e))
                return None

        if args.with_stealth:
            start_child("inject_stealth.py", [
                "--port", str(args.port),
                "--timeout", str(args.watch_timeout),
            ], "stealth.log")

        if args.with_watch:
            start_child("watch_dump.py", [
                "--out", os.path.join(HERE, "watch"),
                "--port", str(args.port),
                "--interval", "1.5",
                "--timeout", str(args.watch_timeout),
            ], "watch.log")

        if args.with_auto:
            cfg_path = os.path.join(HERE, "config.json")
            if os.path.isfile(cfg_path):
                start_child("auto_exam.py", ["--config", cfg_path, "--next"], "auto_exam.log")
            else:
                log("未找到 config.json，未启动自动答题")

        log("保持运行中；关闭本窗口会导致 Hook 失效。")
        while True:
            if proc is not None and proc.poll() is not None:
                log("OMSClient 已退出，exit=%s" % proc.returncode)
                break
            if proc is None:
                try:
                    import psutil as _ps
                    if not _ps.pid_exists(pid):
                        log("目标 OMSClient 已退出")
                        break
                except Exception:
                    pass
            time.sleep(1)
        for p, f, name in children:
            try:
                p.terminate()
            except Exception:
                pass
            try:
                f.close()
            except Exception:
                pass
    except KeyboardInterrupt:
        log("收到 Ctrl+C，退出")
    finally:
        try:
            if session is not None:
                session.detach()
        except Exception:
            pass


if __name__ == "__main__":
    main()
