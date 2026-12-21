#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
等待 OMSClient 的 DevTools 端口出现，自动抓取考试页面 DOM/文本/交互元素。
用法：python watch_dump.py --out watch --port 9333 --interval 2 --timeout 1800
"""
import argparse
import json
import os
import time
import hashlib

from oms_cdp import CDP, get_targets

HERE = os.path.dirname(os.path.abspath(__file__))

PROBE = r"""
(function(){
  function visible(el){ if(!el) return false; var r=el.getBoundingClientRect(); if(r.width<=0||r.height<=0) return false; var s=getComputedStyle(el); return s.visibility!=='hidden' && s.display!=='none'; }
  function txt(el){ return ((el.innerText||el.textContent||el.value||'')+'').trim(); }
  var out={url:location.href,title:document.title,text:(document.body?document.body.innerText:'').slice(0,20000),inputs:[],buttons:[],iframes:[]};
  Array.prototype.forEach.call(document.querySelectorAll('input,textarea,select'),function(el){ if(!visible(el))return; out.inputs.push({tag:el.tagName,type:el.type||'',id:el.id||'',name:el.name||'',value:(el.value||'').slice(0,100),checked:!!el.checked,placeholder:el.placeholder||''}); });
  Array.prototype.forEach.call(document.querySelectorAll('button,a,[role=button],input[type=button],input[type=submit]'),function(el){ if(!visible(el))return; var t=txt(el); if(!t)return; out.buttons.push({tag:el.tagName,text:t.slice(0,100),id:el.id||'',cls:(el.className||'').toString().slice(0,100),disabled:!!el.disabled}); });
  Array.prototype.forEach.call(document.querySelectorAll('iframe'),function(f){ var d=''; try{ d=f.contentDocument?(f.contentDocument.body?f.contentDocument.body.innerText:''):'(cross-origin)'; }catch(e){ d='(cross-origin)'; } out.iframes.push({src:f.src||'',text:d.slice(0,5000)}); });
  return out;
})()
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "watch"))
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=1800)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    print("watching port", args.port, "->", args.out, flush=True)

    t0 = time.time()
    last_hash = None
    last_url = None
    while time.time() - t0 < args.timeout:
        try:
            targets = get_targets(args.port)
        except Exception:
            time.sleep(1.0)
            continue
        pages = [t for t in targets if t.get("type") == "page"]
        if not pages:
            time.sleep(1.0)
            continue
        t = pages[0]
        url = t.get("url") or ""
        if url in ("about:blank", ""):
            time.sleep(1.0)
            continue
        try:
            cdp = CDP(args.port, target=t)
            try:
                info = cdp.evaluate(PROBE)
                html = cdp.evaluate("document.documentElement.outerHTML") or ""
            finally:
                cdp.close()
        except Exception as e:
            time.sleep(1.0)
            continue
        blob = json.dumps(info, ensure_ascii=False, sort_keys=True)
        h = hashlib.sha256(blob.encode("utf-8", "ignore")).hexdigest()
        if h != last_hash or url != last_url:
            last_hash = h
            last_url = url
            ts = time.strftime("%H%M%S")
            base = os.path.join(args.out, "snap_" + ts)
            with open(base + ".json", "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
            with open(base + ".html", "w", encoding="utf-8") as f:
                f.write(html)
            print(time.strftime("[%H:%M:%S]"), "SNAP", url, "|", (info.get("title") or "")[:80],
                  "| text", len(info.get("text") or ""), "| inputs", len(info.get("inputs") or []),
                  "| buttons", len(info.get("buttons") or []), flush=True)
        time.sleep(args.interval)
    print("watch timeout", flush=True)


if __name__ == "__main__":
    main()
