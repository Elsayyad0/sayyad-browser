#!/usr/bin/env python3
# يبعت نتيجة المونتاج للمخ (ومنه للمالك لو الطلب كان من الشات). مفيش أسرار هنا.
import json, os, sys, urllib.request

res = json.load(open("result.json", encoding="utf-8"))
name = os.path.basename(res.get("out", "montage.mp4")).replace(".mp4", "")
raw = "https://raw.githubusercontent.com/%s/main/out/%s.mp4" % (os.environ.get("GH_REPO", "Elsayyad0/sayyad-browser"), name)
cdn = "https://cdn.jsdelivr.net/gh/%s@main/out/%s.mp4" % (os.environ.get("GH_REPO", "Elsayyad0/sayyad-browser"), name)
body = json.dumps({"name": name, "url": raw, "cdn": cdn, "seconds": res.get("seconds"), "scenes": res.get("scenes")}).encode()
req = urllib.request.Request(os.environ["BRAIN_URL"].rstrip("/") + "/api/montage-result", data=body,
                             headers={"content-type": "application/json", "x-brain-key": os.environ["BRAIN_KEY"], "user-agent": "sayyad-montage/1.0"})
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        print(r.read().decode()[:300])
except Exception as e:
    print("notify failed:", e)
    sys.exit(0)
