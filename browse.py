"""browse.py — يفتح صفحة بمتصفح حقيقي (Playwright)، ياخد سكرين شوت، ويبعت الصورة والنص للمخ.
مفيش أسرار هنا: المفتاح BRAIN_KEY بييجي من متغير بيئة (GitHub Actions secret)."""
import base64, json, os, sys, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

url = os.environ.get("TARGET_URL", "").strip()
brain = os.environ.get("BRAIN_URL", "https://elsayyad-ai.pages.dev").rstrip("/")
key = os.environ.get("BRAIN_KEY", "")
if not url.startswith("https://") or not brain or not key:
    sys.exit("TARGET_URL (https) و BRAIN_URL و BRAIN_KEY لازم يتحطوا")

def post(path, body, timeout=90):
    req = urllib.request.Request(brain + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-brain-key": key,
                                          "user-agent": "sayyad-browser/2.0 (+github-actions)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": "HTTP %s: %s" % (e.code, e.read().decode()[:200])}

t0 = time.time()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 430, "height": 932}, locale="ar-EG")
    pg.goto(url, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(2500)
    title = pg.title()
    text = pg.inner_text("body")[:12000]
    pg.screenshot(path="shot.png", full_page=False)
    b.close()

ms = int((time.time() - t0) * 1000)
shot_b64 = ""
try:
    with open("shot.png", "rb") as f:
        shot_b64 = base64.b64encode(f.read()).decode()
except Exception as e:
    print("no screenshot:", e)

print("title:", title, "chars:", len(text), "ms:", ms, "shot:", len(shot_b64))
out = post("/api/browse-result", {"url": url, "title": title, "text": text, "shot_b64": shot_b64, "ms": ms})
print("result:", json.dumps(out, ensure_ascii=False)[:400])
post("/api/brain", {"action": "learn_page", "url": url, "title": title, "text": text})
post("/api/brain", {"action": "archive", "kind": "browse", "text": "فتح " + url + " (" + title + ")",
                    "meta": {"chars": len(text), "runner": os.environ.get("RUNNER_NAME", "ci"), "ms": ms}})
