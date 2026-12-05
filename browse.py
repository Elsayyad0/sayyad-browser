"""browse.py — يفتح صفحة بمتصفح حقيقي (Playwright) ويبعت النص للمخ الواحد.
مفيش أسرار هنا: المفتاح BRAIN_KEY بييجي من متغير بيئة. ينفع على GitHub Actions أو GitLab CI من غير تغيير."""
import json, os, sys, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

url = os.environ.get("TARGET_URL", "").strip()
brain = os.environ.get("BRAIN_URL", "").rstrip("/")
key = os.environ.get("BRAIN_KEY", "")
if not url.startswith("https://") or not brain or not key:
    sys.exit("TARGET_URL (https) و BRAIN_URL و BRAIN_KEY لازم يتحطوا")

def post(body):
    req = urllib.request.Request(brain + "/api/brain", data=json.dumps(body).encode(), headers={"content-type": "application/json", "x-brain-key": key, "user-agent": "sayyad-browser/1.0 (+github-actions)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        sys.exit("brain replied HTTP %s: %s" % (e.code, e.read().decode()[:200]))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844})
    pg.goto(url, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(2500)
    title = pg.title()
    text = pg.inner_text("body")[:12000]
    pg.screenshot(path="shot.png", full_page=False)
    b.close()

print("title:", title, "chars:", len(text))
out = post({"action": "learn_page", "url": url, "title": title, "text": text})
print(json.dumps(out, ensure_ascii=False)[:500])
post({"action": "archive", "kind": "browse", "text": "فتح " + url + " (" + title + ")", "meta": {"chars": len(text), "runner": os.environ.get("RUNNER_NAME", "ci")}})
