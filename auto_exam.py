#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用自动答题驱动（配合 oms_cdp.py / OMS 绕过使用）

流程：读取页面题目与选项（支持一页多题）-> 调 AI -> 解析答案 ->
      用 CDP 真实鼠标事件点击选项 -> 保存 -> 下一题。

支持题型：单选题（radio）、多选题（checkbox）、判断题（T/F 或 TRUE/FALSE）。
默认不自动交卷；需要时加 --submit（谨慎）。
"""
import argparse
import hashlib
import json
import os
import random
import re
import time
import urllib.request

from oms_cdp import CDP, _trusted_click, js_string  # 同目录

HERE = os.path.dirname(os.path.abspath(__file__))


def detect_kind(options):
    if any((o.get("kind") or "") == "checkbox" for o in options):
        return "多选"
    keys = {(o.get("key") or "").upper() for o in options}
    texts = " ".join((o.get("text") or "") for o in options).lower()
    if len(options) == 2 and (keys <= {"T", "F", "TRUE", "FALSE"} or
                              any(k in texts for k in ("正确", "错误", "true", "false"))):
        return "判断"
    return "单选"


def call_ai(cfg, question, options, kind="单选", temperature=None):
    base = cfg.get("api_base", "http://127.0.0.1:11434/v1").rstrip("/")
    url = base + "/chat/completions"
    key = cfg.get("api_key") or os.environ.get("OPENAI_API_KEY", "")
    opt_text = "\n".join("%s. %s" % (o.get("key"), o.get("text")) for o in options)
    if kind == "多选":
        rule = ('这是多选题。请逐个判断 A/B/C/D 每个选项是否正确，再给出所有正确选项；'
                'answer 用逗号分隔，如 "A,C"。')
    elif kind == "判断":
        rule = '这是判断题。T 表示正确，F 表示错误。请先判断陈述，再给出答案；answer 只能是 T 或 F。'
    else:
        rule = '这是单选题。请逐项分析每个选项，再给出唯一正确选项；answer 只填一个选项字母。'
    user = (
        "下面是考试题目和选项。请判断正确答案。注意题干里的否定词、限定词和范围。\n"
        + rule + "\n"
        "只返回 JSON，不要输出其他内容，格式："
        '{"answer":"选项字母","explanation":"简要理由"}\n\n'
        "【题目】\n" + question + "\n\n【选项】\n" + opt_text
    )
    payload = {
        "model": cfg.get("model", "qwen2.5:7b"),
        "messages": [
            {"role": "system", "content": cfg.get("system_prompt", "你是严谨的考试答题助手，只根据题目作答。")},
            {"role": "user", "content": user},
        ],
        "temperature": cfg.get("temperature", 0.1) if temperature is None else temperature,
        "stream": False,
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=cfg.get("timeout", 120)) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def pick_letter(text, options):
    """选择题：只接受 A-H 作为答案字母，避免判断题的 T/F 误命中。"""
    keys = [str(o.get("key")) for o in options if o.get("key")]
    key_upper = {k.upper(): k for k in keys}

    def match_letters(ans):
        letters = re.findall(r"[A-Ha-h]", str(ans))
        found = []
        for c in letters:
            c = c.upper()
            if c in key_upper and key_upper[c] not in found:
                found.append(key_upper[c])
        return found

    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            obj = json.loads(m.group(0))
            ans = obj.get("answer") or obj.get("answers") or ""
            if isinstance(ans, list):
                ans = ",".join(str(x) for x in ans)
            found = match_letters(ans)
            if found:
                return found
        except Exception:
            pass
    return match_letters(text)[: len(keys)]


def pick_judge(text, options):
    """判断题：选项可能是 T/F 或 TRUE/FALSE。"""
    keys = [str(o.get("key")).upper() for o in options if o.get("key")]
    norm = {}
    for k in keys:
        if k in ("T", "TRUE"):
            norm["T"] = k
        elif k in ("F", "FALSE"):
            norm["F"] = k

    def from_word(word):
        w = str(word).strip().lower()
        if w in ("t", "true", "对", "正确", "是", "√"):
            return "T"
        if w in ("f", "false", "错", "错误", "否", "×"):
            return "F"
        return None

    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            obj = json.loads(m.group(0))
            ans = obj.get("answer") or obj.get("answers") or ""
            if isinstance(ans, list):
                ans = ans[0] if ans else ""
            w = from_word(ans)
            if w and w in norm:
                return [norm[w]]
        except Exception:
            pass
    w = from_word(text.strip()[:20])
    if w and w in norm:
        return [norm[w]]
    # 兜底：在文本里找 T/F 单独词
    if re.search(r"\bT\b", text.upper()) and "T" in norm:
        return [norm["T"]]
    if re.search(r"\bF\b", text.upper()) and "F" in norm:
        return [norm["F"]]
    return []


def parse_answer(text, options, kind="单选"):
    if kind == "判断":
        return pick_judge(text, options)
    return pick_letter(text, options)


def question_sig(q, opts):
    blob = q + "|" + "|".join("%s:%s" % (o.get("key"), o.get("text")) for o in opts)
    return hashlib.sha256(blob.encode("utf-8", "ignore")).hexdigest()


def sigs_of(data):
    qs = data.get("questions") or [{"id": "", "question": data.get("question") or "", "options": data.get("options") or []}]
    out = set()
    for g in qs:
        opts = g.get("options") or []
        if opts:
            out.add(question_sig((g.get("question") or "").strip(), opts))
    return out


def find_group(fresh, gid):
    qs = fresh.get("questions") or []
    if gid:
        for g in qs:
            if g.get("id") == gid:
                return g
    if qs:
        return qs[0]
    return fresh


def click_by_id(cdp, eid):
    expr = """
(function(id){
  var input = document.getElementById(id);
  if (!input) return null;
  var label = null;
  try { label = document.querySelector('label[for="' + CSS.escape(id) + '"]'); } catch (e) {}
  var el = label || input;
  try { el.scrollIntoView({block:'center', inline:'center'}); } catch (e) {}
  var r = el.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) return null;
  return {x: r.left + r.width/2, y: r.top + r.height/2};
})(%s)
""" % js_string(eid)
    rect = cdp.evaluate(expr)
    if not rect:
        return False
    _trusted_click(cdp, rect["x"], rect["y"])
    return True


def click_button_text(cdp, text):
    expr = """
(function(t){
  var els = document.querySelectorAll('button,a,[role=button],input[type=button],input[type=submit]');
  for (var i = 0; i < els.length; i++) {
    var el = els[i];
    var s = ((el.innerText || el.value || '') + '').trim();
    if (s === t || s.indexOf(t) >= 0) {
      var r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      try { el.scrollIntoView({block:'center', inline:'center'}); } catch (e) {}
      r = el.getBoundingClientRect();
      return {x: r.left + r.width/2, y: r.top + r.height/2};
    }
  }
  return null;
})(%s)
""" % js_string(text)
    rect = cdp.evaluate(expr)
    if not rect:
        return False
    _trusted_click(cdp, rect["x"], rect["y"])
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--extract", default=os.path.join(HERE, "extract.js"))
    ap.add_argument("--dry-run", action="store_true", help="只打印答案，不点击")
    ap.add_argument("--next", action="store_true", help="作答后自动点击下一题")
    ap.add_argument("--submit", action="store_true", help="出现提交按钮时自动点击（谨慎）")
    ap.add_argument("--interval", type=float, default=None)
    ap.add_argument("--max-questions", type=int, default=0,
                    help="答完 N 道不同题目后退出（0 表示不限制），便于 mock 自检")
    args = ap.parse_args()

    cfg = json.load(open(args.config, encoding="utf-8"))
    interval = args.interval or cfg.get("interval", 3)
    extract_js = open(args.extract, encoding="utf-8").read()
    min_len = cfg.get("min_question_len", 10)

    cdp = CDP(args.port, prefer=cfg.get("prefer_url"))
    print("target:", cdp.target.get("url"), "|", cdp.target.get("title"), flush=True)

    answered = {}          # sig -> picked keys
    last_next_time = 0.0

    try:
        while True:
            if args.max_questions and len(answered) >= args.max_questions:
                print("已达到 --max-questions=%d，退出" % args.max_questions, flush=True)
                break
            try:
                data = cdp.evaluate("(" + extract_js + ")()")
            except Exception as e:
                print("extract failed:", e, flush=True)
                time.sleep(interval)
                continue

            page_text = data.get("page_text") or ""
            if ("您访问得太快" in page_text) or ("操作太频繁" in page_text) or ("休息一会儿" in page_text) \
                    or ("不可提交与上次提交完全一样的答案" in page_text):
                print("检测到页面限速/重复提交提示，等待 10 秒", flush=True)
                time.sleep(10)
                continue

            questions = data.get("questions")
            if not questions:
                questions = [{"id": "", "question": data.get("question") or "", "options": data.get("options") or []}]

            initial_sigs = sigs_of(data)
            processed_any = False
            auto_switched = False
            for g in questions:
                q = (g.get("question") or "").strip()
                opts = g.get("options") or []
                if len(q) < min_len or not opts:
                    continue
                sig = question_sig(q, opts)
                if sig in answered:
                    prev = answered[sig]
                    checked = [o.get("key") for o in opts if o.get("checked")]
                    if set(checked) != set(prev):
                        print("答案状态与记录不一致，跳过（避免重复提交）:", checked, "!=", prev, flush=True)
                    continue

                print("\n=== 题目 (%s) ===\n%s" % (g.get("id") or "-", q[:1200]), flush=True)
                print("=== 选项 ===", flush=True)
                for o in opts:
                    print("  %s. %s%s" % (o.get("key"), (o.get("text") or "")[:200],
                                           " [disabled]" if o.get("disabled") else ""), flush=True)

                if not [o for o in opts if not o.get("disabled")]:
                    print("选项全部被禁用（测试账号无答题权限或题目锁定）", flush=True)
                    continue

                kind = detect_kind(opts)
                try:
                    raw = call_ai(cfg, q, opts, kind)
                except Exception as e:
                    print("AI failed:", e, flush=True)
                    time.sleep(interval)
                    continue
                print("kind:", kind, "| AI raw:", raw[:400], flush=True)
                picked = parse_answer(raw, opts, kind)
                if cfg.get("double_check") and picked:
                    try:
                        raw2 = call_ai(cfg, q, opts, kind, temperature=max(0.3, float(cfg.get("temperature", 0.1))))
                        picked2 = parse_answer(raw2, opts, kind)
                        print("double-check #2:", picked2, "|", raw2[:200], flush=True)
                        if picked2 and set(picked2) != set(picked):
                            raw3 = call_ai(cfg, q, opts, kind, temperature=float(cfg.get("temperature", 0.1)))
                            picked3 = parse_answer(raw3, opts, kind)
                            print("double-check #3:", picked3, "|", raw3[:200], flush=True)
                            votes = {}
                            for p in (picked, picked2, picked3):
                                if p:
                                    k = tuple(sorted(p))
                                    votes[k] = votes.get(k, 0) + 1
                            if votes:
                                best = max(votes.items(), key=lambda kv: kv[1])[0]
                                picked = list(best)
                                print("double-check votes:", votes, "->", picked, flush=True)
                    except Exception as e:
                        print("double-check failed (use first answer):", e, flush=True)
                print("picked:", picked, flush=True)
                if not picked:
                    print("无法解析答案，跳过", flush=True)
                    continue

                if args.dry_run:
                    answered[sig] = picked
                    processed_any = True
                    continue

                for key in picked:
                    try:
                        fresh = cdp.evaluate("(" + extract_js + ")()")
                    except Exception:
                        fresh = data
                    fg = find_group(fresh, g.get("id"))
                    fopts = fg.get("options") or []
                    opt = next((o for o in fopts if o.get("key") == key), None)
                    if not opt or opt.get("disabled"):
                        continue
                    if opt.get("checked"):
                        print("option", key, "already checked", flush=True)
                        continue
                    time.sleep(random.uniform(0.3, 0.7))
                    click_by_id(cdp, opt["id"])
                    print("clicked option", key, flush=True)
                    time.sleep(random.uniform(0.3, 0.6))
                    try:
                        chk = cdp.evaluate("(" + extract_js + ")()")
                        if sig not in sigs_of(chk):
                            print("页面已自动切到下一题", flush=True)
                            auto_switched = True
                            break
                        cg = find_group(chk, g.get("id"))
                        co = next((o for o in (cg.get("options") or []) if o.get("key") == key), None)
                        if co and not co.get("checked"):
                            click_by_id(cdp, opt["id"])
                            print("retry clicked option", key, flush=True)
                            time.sleep(random.uniform(0.3, 0.6))
                    except Exception:
                        pass

                if auto_switched:
                    answered[sig] = picked
                    processed_any = True
                    break
                answered[sig] = picked
                processed_any = True

            try:
                data2 = cdp.evaluate("(" + extract_js + ")()")
            except Exception:
                data2 = data

            if auto_switched:
                time.sleep(interval)
                continue

            if processed_any and not args.dry_run:
                time.sleep(random.uniform(0.5, 1.0))
                if data2.get("save"):
                    click_button_text(cdp, data2["save"]["text"])
                    print("clicked save:", data2["save"]["text"], flush=True)
                    time.sleep(random.uniform(1.5, 2.5))
                    try:
                        data2 = cdp.evaluate("(" + extract_js + ")()")
                    except Exception:
                        pass
                if sigs_of(data2) and sigs_of(data2) != initial_sigs:
                    print("保存后页面已自动切到下一题，不再点下一题", flush=True)
                elif args.next and data2.get("next"):
                    # 页面保存后可能还在跳转，等 0.8 秒再判断一次，避免连点翻页
                    time.sleep(0.8)
                    try:
                        data3 = cdp.evaluate("(" + extract_js + ")()")
                    except Exception:
                        data3 = data2
                    if sigs_of(data3) and sigs_of(data3) != initial_sigs:
                        print("保存后页面已自动切到下一题，不再点下一题", flush=True)
                    else:
                        click_button_text(cdp, data2["next"]["text"])
                        print("clicked next:", data2["next"]["text"], flush=True)
                        last_next_time = time.time()
                        time.sleep(random.uniform(1.5, 2.5))
                elif args.submit and data2.get("submit"):
                    click_button_text(cdp, data2["submit"]["text"])
                    print("clicked submit:", data2["submit"]["text"], flush=True)
            elif args.next and data2.get("next") and (time.time() - last_next_time > 6):
                click_button_text(cdp, data2["next"]["text"])
                print("clicked next (all answered):", data2["next"]["text"], flush=True)
                last_next_time = time.time()
                time.sleep(random.uniform(1.5, 2.5))

            time.sleep(interval)
    except KeyboardInterrupt:
        print("stop")
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
