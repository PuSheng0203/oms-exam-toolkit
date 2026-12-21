#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通过 QtWebEngine DevTools 协议操作 OMSClient 中的考试页面。

示例：
  python oms_cdp.py list
  python oms_cdp.py eval "document.title"
  python oms_cdp.py inject stealth.js
  python oms_cdp.py inject stealth.js --watch
  python oms_cdp.py auto --config config.json
"""
import argparse
import base64
import json
import os
import sys
import time
import hashlib
import urllib.request
import urllib.error

try:
    import websocket
except ImportError:
    print("缺少 websocket-client: pip install -i https://pypi.tuna.tsinghua.edu.cn/simple websocket-client")
    sys.exit(1)


def http_json(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_targets(port):
    return http_json(f"http://127.0.0.1:{port}/json")


def pick_target(targets, prefer=None, target_id=None):
    pages = [t for t in targets if t.get("type") == "page"]
    if not pages:
        pages = targets
    if target_id:
        for t in targets:
            if t.get("id") == target_id:
                return t
    if prefer:
        for t in pages:
            if prefer in (t.get("url") or "") or prefer in (t.get("title") or ""):
                return t
    # 优先非 about:blank
    for t in pages:
        if (t.get("url") or "") not in ("about:blank", ""):
            return t
    return pages[0]


class CDP:
    def __init__(self, port, target=None, target_id=None, prefer=None):
        targets = get_targets(port)
        self.target = target or pick_target(targets, prefer=prefer, target_id=target_id)
        self.ws = websocket.create_connection(self.target["webSocketDebuggerUrl"], timeout=30)
        self.next_id = 1
        self.events = []

    def send(self, method, params=None):
        mid = self.next_id
        self.next_id += 1
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            else:
                self.events.append(msg)
                if len(self.events) > 200:
                    self.events = self.events[-100:]

    def evaluate(self, expression, await_promise=True, return_by_value=True):
        res = self.send("Runtime.evaluate", {
            "expression": expression,
            "awaitPromise": await_promise,
            "returnByValue": return_by_value,
        })
        if "exceptionDetails" in res:
            raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False))
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def js_string(s):
    return json.dumps(s, ensure_ascii=False)


def cmd_list(args):
    targets = get_targets(args.port)
    for t in targets:
        print(json.dumps({k: t.get(k) for k in ("id", "type", "title", "url", "webSocketDebuggerUrl")}, ensure_ascii=False))


def cmd_eval(args):
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    try:
        val = cdp.evaluate(args.expr)
        if isinstance(val, (dict, list)):
            print(json.dumps(val, ensure_ascii=False, indent=2))
        else:
            print(val)
    finally:
        cdp.close()


def cmd_inject(args):
    js = open(args.file, encoding="utf-8").read()
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    try:
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        res = cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": js})
        print("addScriptToEvaluateOnNewDocument:", res.get("identifier"))
        if not args.no_now:
            # 当前页面立即执行一次
            val = cdp.evaluate("(function(){\n" + js + "\n})()")
            print("injected now:", val)
        if args.watch:
            print("watching console (Ctrl+C to stop)...")
            cdp.ws.settimeout(1.0)
            while True:
                try:
                    msg = json.loads(cdp.ws.recv())
                except websocket.WebSocketTimeoutException:
                    continue
                except KeyboardInterrupt:
                    break
                if msg.get("method") == "Runtime.consoleAPICalled":
                    args_ = msg.get("params", {}).get("args", [])
                    vals = []
                    for a in args_:
                        vals.append(a.get("value", a.get("description", "")))
                    print("[console]", *vals, flush=True)
                elif msg.get("method") == "Runtime.exceptionThrown":
                    print("[exception]", json.dumps(msg.get("params"), ensure_ascii=False)[:500], flush=True)
    finally:
        cdp.close()


def call_ai(cfg, question):
    base = cfg.get("api_base", "http://127.0.0.1:11434/v1").rstrip("/")
    url = base + "/chat/completions"
    key = cfg.get("api_key") or os.environ.get("OPENAI_API_KEY", "")
    payload = {
        "model": cfg.get("model", "qwen2.5:7b"),
        "messages": [
            {"role": "system", "content": cfg.get("system_prompt", "你是考试答题助手。请直接给出答案和简要解析。")},
            {"role": "user", "content": question},
        ],
        "temperature": cfg.get("temperature", 0.2),
        "stream": False,
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    timeout = cfg.get("timeout", 120)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def show_overlay(cdp, text):
    expr = """
(function(text){
  var id='__oms_plugin_overlay__';
  var el=document.getElementById(id);
  if(!el){
    el=document.createElement('div');
    el.id=id;
    el.style.cssText='position:fixed;right:10px;bottom:10px;z-index:2147483647;max-width:440px;max-height:60vh;overflow:auto;background:rgba(15,15,15,0.93);color:#e8e8e8;font:13px/1.5 Consolas,monospace;padding:10px 12px;border-radius:8px;white-space:pre-wrap;box-shadow:0 4px 18px rgba(0,0,0,.4);';
    (document.documentElement||document.body).appendChild(el);
  }
  el.textContent=text;
})(%s);
""" % js_string(text)
    cdp.evaluate(expr)


def cmd_dump(args):
    outdir = os.path.abspath(args.out)
    os.makedirs(outdir, exist_ok=True)
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    try:
        cdp.send("Page.enable")
        html = cdp.evaluate("document.documentElement.outerHTML") or ""
        open(os.path.join(outdir, "page.html"), "w", encoding="utf-8").write(html)
        probe = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe.js"), encoding="utf-8").read()
        data = cdp.evaluate("(" + probe + ")()")
        with open(os.path.join(outdir, "probe.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if args.screenshot:
            try:
                cdp.ws.settimeout(5)
                shot = cdp.send("Page.captureScreenshot", {"format": "png"})
                with open(os.path.join(outdir, "page.png"), "wb") as f:
                    f.write(base64.b64decode(shot.get("data", "")))
            except Exception as e:
                print("screenshot failed (skipped):", e)
        print("saved:", outdir)
        print("url:", (data or {}).get("url"))
        print("title:", (data or {}).get("title"))
    finally:
        cdp.close()


def _rect_of(cdp, selector):
    expr = """
(function(sel){
  var el = document.querySelector(sel);
  if (!el) return null;
  try { el.scrollIntoView({block:'center', inline:'center'}); } catch(e) {}
  var r = el.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) return null;
  return {x: r.left + r.width/2, y: r.top + r.height/2, w: r.width, h: r.height};
})(%s)
""" % js_string(selector)
    return cdp.evaluate(expr)


def _trusted_click(cdp, x, y):
    cdp.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.05)
    cdp.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    time.sleep(0.05)
    cdp.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})


def cmd_click(args):
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    try:
        rect = _rect_of(cdp, args.selector)
        if not rect:
            print("not found / not visible:", args.selector)
            sys.exit(2)
        _trusted_click(cdp, rect["x"], rect["y"])
        print("clicked at", round(rect["x"], 1), round(rect["y"], 1))
    finally:
        cdp.close()


def cmd_type(args):
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    try:
        cdp.send("Input.insertText", {"text": args.text})
        print("typed", len(args.text), "chars")
    finally:
        cdp.close()


def cmd_key(args):
    cdp = CDP(args.port, target_id=args.target, prefer=args.prefer)
    keys = {
        "Enter": ("Enter", "Enter", 13, "\r"),
        "Tab": ("Tab", "Tab", 9, ""),
        "Escape": ("Escape", "Escape", 27, ""),
        "Backspace": ("Backspace", "Backspace", 8, ""),
    }
    key, code, vk, text = keys.get(args.key, (args.key, args.key, 0, ""))
    try:
        cdp.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})
        if text:
            cdp.send("Input.dispatchKeyEvent", {"type": "char", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "text": text})
        cdp.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})
        print("key", key)
    finally:
        cdp.close()


def cmd_auto(args):
    cfg = json.load(open(args.config, encoding="utf-8"))
    port = args.port or cfg.get("port", 9333)
    cdp = CDP(port, target_id=args.target, prefer=cfg.get("prefer_url"))
    print("target:", cdp.target.get("url"), "|", cdp.target.get("title"))
    last_hash = None
    last_answer = ""
    try:
        while True:
            try:
                q = cdp.evaluate(cfg.get("question_js", "document.body.innerText"))
            except Exception as e:
                print("evaluate failed:", e)
                time.sleep(cfg.get("interval", 3))
                continue
            if not isinstance(q, str):
                q = "" if q is None else str(q)
            q = q.strip()
            min_len = cfg.get("min_question_len", 30)
            if len(q) >= min_len:
                h = hashlib.sha256(q.encode("utf-8", "ignore")).hexdigest()
                if h != last_hash:
                    last_hash = h
                    print("\n=== 新题目 (%d 字) ===\n%s" % (len(q), q[:800]), flush=True)
                    try:
                        ans = call_ai(cfg, q)
                    except Exception as e:
                        print("AI 调用失败:", e, flush=True)
                        ans = None
                    if ans:
                        last_answer = ans
                        print("\n--- 答案 ---\n%s\n" % ans, flush=True)
                        if cfg.get("show_overlay", True):
                            try:
                                show_overlay(cdp, ans)
                            except Exception as e:
                                print("overlay failed:", e)
                        fill_js = cfg.get("fill_js")
                        if fill_js:
                            try:
                                cdp.evaluate(fill_js.replace("__ANSWER__", js_string(ans)))
                            except Exception as e:
                                print("fill failed:", e)
            time.sleep(cfg.get("interval", 3))
    except KeyboardInterrupt:
        print("stop")
    finally:
        cdp.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    p.add_argument("--port", type=int, default=9333)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("eval")
    p.add_argument("expr")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("inject")
    p.add_argument("file")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.add_argument("--no-now", action="store_true")
    p.add_argument("--watch", action="store_true")
    p.set_defaults(func=cmd_inject)

    p = sub.add_parser("auto")
    p.add_argument("--config", required=True)
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--target", default=None)
    p.set_defaults(func=cmd_auto)

    p = sub.add_parser("dump")
    p.add_argument("--out", default="dump")
    p.add_argument("--screenshot", action="store_true", help="额外保存页面截图（QtWebEngine 的 about:blank 可能超时）")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_dump)

    p = sub.add_parser("click")
    p.add_argument("selector")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_click)

    p = sub.add_parser("type")
    p.add_argument("text")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_type)

    p = sub.add_parser("key")
    p.add_argument("key")
    p.add_argument("--port", type=int, default=9333)
    p.add_argument("--target", default=None)
    p.add_argument("--prefer", default=None)
    p.set_defaults(func=cmd_key)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
