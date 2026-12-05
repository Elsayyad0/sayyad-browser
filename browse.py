"""browse.py — متصفح حقيقي (Playwright): يفتح الصفحة، يتأكد إن فيها محتوى فعلاً، ياخد سكرين شوت، ويبعت النتيجة للمخ.
مفيش أسرار هنا: BRAIN_KEY من متغير بيئة (GitHub Actions secret)."""
import base64, json, os, sys, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/122.0.0.0 Safari/537.36")
BLOCK_MARKS = ["just a moment", "attention required", "access denied", "are you a robot",
               "captcha", "cloudflare", "verify you are human", "unusual traffic", "403 forbidden",
               "request blocked", "تم حجب", "غير مصرح"]

url = os.environ.get("TARGET_URL", "").strip()
brain = os.environ.get("BRAIN_URL", "https://elsayyad-ai.pages.dev").rstrip("/")
key = os.environ.get("BRAIN_KEY", "")
notify = os.environ.get("NOTIFY", "0") == "1"
if not url.startswith("https://") or not brain or not key:
    sys.exit("TARGET_URL (https) و BRAIN_URL و BRAIN_KEY لازم يتحطوا")

def post(path, body, timeout=90):
    req = urllib.request.Request(brain + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-brain-key": key,
                                          "user-agent": "sayyad-browser/3.0 (+github-actions)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": "HTTP %s: %s" % (e.code, e.read().decode()[:200])}

t0 = time.time()
status, title, text, blocked, shot_b64, note = 0, "", "", "", "", ""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-blink-features=AutomationControlled", "--no-sandbox"])
    ctx = b.new_context(user_agent=UA, viewport={"width": 1366, "height": 900}, locale="ar-EG",
                        extra_http_headers={"accept-language": "ar-EG,ar;q=0.9,en;q=0.8"})
    pg = ctx.new_page()
    try:
        resp = pg.goto(url, wait_until="domcontentloaded", timeout=45000)
        status = resp.status if resp else 0
    except Exception as e:
        note = "goto: " + str(e)[:120]
    pg.wait_for_timeout(3000)
    try:
        title = pg.title() or ""
    except Exception:
        pass
    try:
        text = pg.inner_text("body")
    except Exception:
        text = ""
    if len(text.strip()) < 120:
        try:
            pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        pg.wait_for_timeout(1500)
        try:
            text = pg.inner_text("body")
        except Exception:
            pass
    low = (title + " " + text[:1500]).lower()
    for m in BLOCK_MARKS:
        if m in low and len(text.strip()) < 1500:
            blocked = "الصفحة شكلها بلوك/تحقق: " + m
            break
    try:
        pg.screenshot(path="shot.png", full_page=False)
    except Exception as e:
        note = (note + " shot: " + str(e))[:200]
    b.close()

ms = int((time.time() - t0) * 1000)
try:
    raw = open("shot.png", "rb").read()
    shot_b64 = base64.b64encode(raw).decode()
    if len(raw) < 6000 and not blocked:
        blocked = "الصورة فاضية تقريبًا (%d بايت) — الصفحة مطلعتش محتوى" % len(raw)
except Exception as e:
    note = (note + " read: " + str(e))[:200]

chars = len(text.strip())
ok = (status in (200, 0)) and chars >= 80 and not blocked
print("status:", status, "chars:", chars, "blocked:", blocked or "-", "ms:", ms, "shot:", len(shot_b64))

out = post("/api/browse-result", {
    "url": url, "title": title[:200], "text": text[:12000], "shot_b64": shot_b64, "ms": ms,
    "status": status, "ok": ok, "blocked": blocked, "chars": chars, "notify": notify, "note": note,
})
print("result:", json.dumps(out, ensure_ascii=False)[:400])
post("/api/brain", {"action": "learn_page", "url": url, "title": title, "text": text[:12000]})
post("/api/brain", {"action": "archive", "kind": "browse",
                    "text": "فتح %s (%s) — %s" % (url, title, "نجح" if ok else "فشل: " + (blocked or note or "بدون محتوى")),
                    "meta": {"chars": chars, "ms": ms, "ok": ok}})
