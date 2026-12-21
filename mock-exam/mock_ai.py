#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地 mock 答题服务（仅用于 mock-exam 自检，不连接任何真实考试系统）

同一个进程同时提供：
  1. 静态页面：GET /            -> mock-exam/index.html
  2. 健康检查：GET /health
  3. 模型列表：GET /v1/models
  4. 答题接口：POST /v1/chat/completions（OpenAI 兼容，固定答案来自 questions.json）

用法：
  python mock_ai.py --port 18010
  python mock_ai.py --port 18010 --mode wrong     # 故意答错，验证判分/纠错路径
"""
import argparse
import json
import os
import re
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))


def load_bank(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("questions") or []
    return data


def squash(s):
    return re.sub(r"\s+", "", str(s or ""))


def split_prompt(user_text):
    """从 auto_exam.py 的提示词里取出【题目】段落。"""
    m = re.search(r"【题目】\s*\n(.*?)\n\s*【选项】", user_text or "", re.S)
    if m:
        return m.group(1).strip()
    return user_text or ""


def find_question(bank, prompt):
    hay = squash(prompt)
    best = None
    for q in bank:
        needle = squash(q.get("stem"))
        if needle and needle in hay:
            if best is None or len(needle) > len(squash(best.get("stem"))):
                best = q
    return best


def flip_answer(q):
    keys = [o.get("key") for o in q.get("options") or []]
    ans = list(q.get("answer") or [])
    if str(q.get("type", "")).startswith("judge"):
        wrong = [k for k in keys if k not in ans]
        return wrong[:1] or ans[:1]
    if q.get("type") == "multi":
        wrong = [k for k in keys if k not in ans]
        return wrong[:1] or ans[:1]
    wrong = [k for k in keys if k not in ans]
    return wrong[:1] or ans[:1]


def fallback_answer(user_text):
    """题库没匹配上时，至少返回一个页面里存在的选项字母。"""
    keys = re.findall(r"^\s*([A-Ha-h])\.\s", user_text or "", re.M)
    if keys:
        return keys[0].upper()
    if "判断题" in (user_text or ""):
        return "T"
    return "A"


def make_answer(bank, user_text, mode):
    q = find_question(bank, split_prompt(user_text))
    if not q:
        letter = fallback_answer(user_text)
        return {"answer": letter, "explanation": "MOCK: 未匹配到题库，返回占位答案"}, None
    ans = flip_answer(q) if mode == "wrong" else list(q.get("answer") or [])
    if str(q.get("type", "")).startswith("judge"):
        text = ",".join(ans)
    else:
        text = ",".join(ans)
    return {"answer": text, "explanation": "MOCK: " + (q.get("explanation") or "")}, q


class Handler(SimpleHTTPRequestHandler):
    server_version = "OMSMockAI/1.0"
    bank = []
    mode = "correct"
    delay = 0.0
    quiet = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    # ---------- 输出 ----------
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _log(self, msg):
        if not self.quiet:
            print("[mock-ai] " + msg, flush=True)

    # ---------- GET ----------
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self._send(200, {"ok": True, "questions": len(self.bank), "mode": self.mode})
        if path == "/v1/models":
            return self._send(200, {
                "object": "list",
                "data": [{"id": "mock-answer", "object": "model", "owned_by": "mock-exam"}],
            })
        return super().do_GET()

    # ---------- POST ----------
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/v1/chat/completions", "/chat/completions"):
            return self._send(404, {"error": {"message": "not found: " + path}})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception as e:
            return self._send(400, {"error": {"message": "bad json: %s" % e}})

        msgs = req.get("messages") or []
        user_text = ""
        for m in reversed(msgs):
            if m.get("role") == "user":
                c = m.get("content")
                user_text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
                break

        if self.delay > 0:
            time.sleep(self.delay)

        obj, q = make_answer(self.bank, user_text, self.mode)
        content = json.dumps(obj, ensure_ascii=False)
        qid = q.get("id") if q else "-"
        self._log("POST /v1/chat/completions  question=%s  mode=%s  -> %s" % (qid, self.mode, content))

        resp = {
            "id": "chatcmpl-mock-%d" % int(time.time() * 1000),
            "object": "chat.completion",
            "created": int(time.time()),
            "model": req.get("model") or "mock-answer",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }
        return self._send(200, resp)

    # 静态文件日志压到一行，避免刷屏
    def log_message(self, fmt, *args):
        if not self.quiet:
            sys.stdout.write("[mock-ai] " + (fmt % args) + "\n")
            sys.stdout.flush()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18010)
    ap.add_argument("--bank", default=os.path.join(HERE, "questions.json"))
    ap.add_argument("--mode", choices=["correct", "wrong"], default="correct",
                    help="correct=返回题库标准答案；wrong=故意返回错误答案")
    ap.add_argument("--delay", type=float, default=0.0, help="模拟模型延迟（秒）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    bank = load_bank(args.bank)
    Handler.bank = bank
    Handler.mode = args.mode
    Handler.delay = args.delay
    Handler.quiet = args.quiet

    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("mock 服务已启动: http://127.0.0.1:%d/index.html" % args.port, flush=True)
    print("题库: %s（%d 题）  模式: %s" % (args.bank, len(bank), args.mode), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
