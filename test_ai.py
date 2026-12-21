import json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
key = cfg.get("api_key", "")
if not key or key == "YOUR_DEEPSEEK_API_KEY":
    print("请先在 config.json 里把 api_key 换成真实 key")
    sys.exit(1)
url = cfg.get("api_base", "https://api.deepseek.com/v1").rstrip("/") + "/chat/completions"
payload = {
    "model": cfg.get("model", "deepseek-chat"),
    "messages": [{"role": "user", "content": "只回复：OK"}],
    "temperature": 0,
    "stream": False,
}
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
)
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    print("AI OK:", data["choices"][0]["message"]["content"][:200])
except Exception as e:
    print("AI FAILED:", repr(e))
    sys.exit(2)
