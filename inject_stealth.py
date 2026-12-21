#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
等待 OMSClient 的 DevTools 页面出现，并自动注入 stealth.js。
用法：python inject_stealth.py --port 9333 --timeout 7200
"""
import argparse
import os
import time

from oms_cdp import CDP, get_targets

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--timeout", type=float, default=7200)
    args = ap.parse_args()
    js = open(os.path.join(HERE, "stealth.js"), encoding="utf-8").read()
    seen = {}
    t0 = time.time()
    print("stealth watcher on port", args.port, flush=True)
    while time.time() - t0 < args.timeout:
        try:
            targets = get_targets(args.port)
        except Exception:
            time.sleep(1.0)
            continue
        for t in targets:
            if t.get("type") != "page":
                continue
            tid = t.get("id")
            url = t.get("url") or ""
            if seen.get(tid) == url:
                continue
            try:
                cdp = CDP(args.port, target=t)
                try:
                    cdp.send("Page.enable")
                    cdp.send("Runtime.enable")
                    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": js})
                    if url not in ("about:blank", ""):
                        try:
                            cdp.evaluate("(function(){\n" + js + "\n})()")
                        except Exception:
                            pass
                finally:
                    cdp.close()
                seen[tid] = url
                print(time.strftime("[%H:%M:%S]"), "stealth injected:", url, flush=True)
            except Exception as e:
                print("stealth inject failed:", e, flush=True)
        time.sleep(2.0)
    print("stealth watcher timeout", flush=True)


if __name__ == "__main__":
    main()
