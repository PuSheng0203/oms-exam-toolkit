#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
读取 mock 考试页当前状态并打印校验结果。

用法：
  python verify_result.py --port 9333 --prefer 127.0.0.1:18010
退出码：0 = 已交卷且全部正确；1 = 未交卷或存在错题/未作答；2 = 没连上 mock 页面。
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from oms_cdp import CDP  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--prefer", default="127.0.0.1:18010")
    args = ap.parse_args()

    cdp = CDP(args.port, prefer=args.prefer)
    try:
        raw = cdp.evaluate(
            "JSON.stringify(window.__mockExam ? window.__mockExam.getState() : null)"
        )
    finally:
        cdp.close()

    if not raw or raw == "null":
        print("[verify] 没有找到 mock 考试页状态：页面未加载完成，或连接到的不是 mock 页面。")
        return 2

    st = json.loads(raw)
    total = st.get("total") or 0
    print("[verify] 布局=%s 自动切题=%s 限速模拟=%s 重复提交保护=%s" % (
        st.get("layout"), st.get("autoSwitch"), st.get("rateLimit"), st.get("repeatGuard")))
    print("[verify] 已作答 %s/%s，已保存 %s/%s，已交卷=%s" % (
        st.get("answered"), total, st.get("saved"), total, st.get("finished")))

    if not st.get("finished"):
        print("[verify] 尚未交卷：请确认脚本带 --submit，且最后一题已作答。")
        return 1

    details = st.get("details") or []
    score = st.get("score")
    print("[verify] 得分：%s / %s" % (score, total))
    for i, d in enumerate(details, 1):
        mark = "OK  " if d.get("ok") else "FAIL"
        print("  [%s] 第 %d 题  作答=%s  标准=%s" % (
            mark, i, ",".join(d.get("given") or []) or "-", ",".join(d.get("expect") or [])))
    return 0 if score == total else 1


if __name__ == "__main__":
    sys.exit(main())
