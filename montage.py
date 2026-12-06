#!/usr/bin/env python3
# montage.py — يبني فيديو إعلاني رأسي 1080×1920 من نص + صور + فويس أوفر، بكابشن عربي متصل وحروف صح.
# بيتشغل في GitHub Actions أو محليًا. مفيش أي حاجة مدفوعة.
import json, os, subprocess, sys, urllib.request, tempfile, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import arabic_reshaper
from bidi.algorithm import get_display

W, H = 1080, 1920
FPS = 30
FONT_PATH = os.environ.get("AR_FONT", os.path.join(os.path.dirname(__file__), "fonts", "NotoNaskhArabic-Regular.ttf"))
BRAND = os.environ.get("BRAND", "دار الصياد")

from PIL import features as _feat
HAVE_RAQM = _feat.check("raqm")
def ar(t):
    # لو Pillow مبني بـRaqm، هو اللي بيعمل التشكيل والاتجاه — أي معالجة زيادة بتبوّظ النص
    if HAVE_RAQM:
        return str(t)
    return get_display(arabic_reshaper.reshape(str(t)))

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit("ffmpeg failed: " + " ".join(cmd[:12]) + "\n" + p.stderr[-800:])
    return p

def dur_of(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path], capture_output=True, text=True)
    try:
        return float(json.loads(p.stdout)["format"]["duration"])
    except Exception:
        return 0.0

def fetch(url, suffix):
    if os.path.exists(url):
        return url
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    req = urllib.request.Request(url, headers={"user-agent": "sayyad-montage/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r, open(path, "wb") as f:
        f.write(r.read())
    return path

def bg_from_image(path):
    # الصورة بتغطي الإطار كله (زي أي إعلان حقيقي): تكبير + قص من النص
    im = Image.open(path).convert("RGB")
    scale = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * scale) + 1, int(im.height * scale) + 1), Image.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))

def gradient(seed=0):
    top = (18 + seed * 12 % 40, 22 + seed * 7 % 30, 30 + seed * 11 % 40)
    bot = (52, 40 + seed * 9 % 30, 34)
    im = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(top[0] + (bot[0] - top[0]) * t), int(top[1] + (bot[1] - top[1]) * t), int(top[2] + (bot[2] - top[2]) * t)))
    return im.filter(ImageFilter.GaussianBlur(1))

def wrap(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def scene(bg, caption, out, seconds, idx):
    # خلفية + تعتيم + كابشن عربي
    base = bg.copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # سكرم متدرّج من الشفاف للأسود (مش مستطيل صلب) — يبان احترافي والكلام يتقري
    top_y = int(H * 0.42)
    for y in range(top_y, H):
        t = (y - top_y) / max(1, (H - top_y))
        d.line([(0, y), (W, y)], fill=(0, 0, 0, int(215 * (t ** 1.35))))
    base = Image.alpha_composite(base.convert("RGBA"), ov)
    d = ImageDraw.Draw(base)
    font = ImageFont.truetype(FONT_PATH, 84)
    lines = wrap(d, ar(caption), font, W - 140)
    y = int(H * 0.70)
    for ln in lines[:5]:
        d.text((W // 2, y), ln, font=font, fill=(255, 255, 255), anchor="ma")
        y += 108
    # شريط البراند
    small = ImageFont.truetype(FONT_PATH, 46)
    d.text((W // 2, H - 130), ar(BRAND), font=small, fill=(255, 214, 102), anchor="ma")
    png = out + ".png"
    base.convert("RGB").save(png)
    frames = max(1, int(seconds * FPS))
    # زووم بطيء (كين برنز) على الصورة الثابتة
    run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-t", f"{seconds:.3f}",
         "-vf", f"scale=1280:-1,zoompan=z='min(zoom+0.0006,1.12)':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", out + ".mp4"])
    return out + ".mp4"

def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    script = [str(x).strip() for x in cfg.get("script", []) if str(x).strip()]
    if not script:
        sys.exit("script required")
    outdir = cfg.get("outdir", "out")
    os.makedirs(outdir, exist_ok=True)
    name = cfg.get("out") or "montage"
    # فويس أوفر
    audio = None
    if cfg.get("voice"):
        audio = fetch(cfg["voice"], ".mp3")
    total_audio = dur_of(audio) if audio else 0.0
    # الصور
    imgs = []
    for u in (cfg.get("images") or [])[:6]:
        try:
            imgs.append(bg_from_image(fetch(u, ".jpg")))
        except Exception:
            pass
    if not imgs:
        imgs = [gradient(i) for i in range(max(1, len(script)))]
    # توزيع الوقت: لو فيه صوت، الوقت على قد الصوت، وإلا 3.2 ثانية للسطر
    per = (total_audio / len(script)) if total_audio else 3.2
    per = max(1.6, min(per, 8.0))
    clips = []
    for i, line in enumerate(script):
        clips.append(scene(imgs[i % len(imgs)], line, os.path.join(outdir, f"{name}_s{i}"), per, i))
    # كارت النهاية
    end = gradient(3)
    d = ImageDraw.Draw(end)
    big = ImageFont.truetype(FONT_PATH, 110)
    d.text((W // 2, H // 2 - 60), ar(BRAND), font=big, fill=(255, 214, 102), anchor="ma")
    sub = ImageFont.truetype(FONT_PATH, 54)
    d.text((W // 2, H // 2 + 90), ar(cfg.get("cta", "للتواصل والطلب")), font=sub, fill=(255, 255, 255), anchor="ma")
    endp = os.path.join(outdir, f"{name}_end.png")
    end.convert("RGB").save(endp)
    run(["ffmpeg", "-y", "-loop", "1", "-i", endp, "-t", "2.2", "-vf", f"scale={W}:{H},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", os.path.join(outdir, f"{name}_end.mp4")])
    clips.append(os.path.join(outdir, f"{name}_end.mp4"))
    lst = os.path.join(outdir, f"{name}_list.txt")
    with open(lst, "w") as f:
        for c in clips:
            f.write("file '" + os.path.abspath(c) + "'\n")
    silent = os.path.join(outdir, f"{name}_silent.mp4")
    # انتقالات ناعمة: xfade 0.4s بين كل مشهد واللي بعده (قاعدة أحمد: مفيش قطع حاد)
    if len(clips) > 1:
        durs = [dur_of(c) for c in clips]
        ins = []
        for c in clips:
            ins += ["-i", c]
        filt = []
        # توحيد كل مقطع (fps/timebase/format) قبل الدمج — من غير كده xfade بيرفض
        for i in range(len(clips)):
            filt.append(f"[{i}:v]fps={FPS},format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v{i}in]")
        cur = "v0in"
        acc = durs[0]
        fade = 0.4
        for i in range(1, len(clips)):
            off = max(0.0, acc - fade)
            lbl = f"v{i}"
            filt.append(f"[{cur}][v{i}in]xfade=transition=fade:duration={fade}:offset={off:.3f}[{lbl}]")
            cur = lbl
            acc = acc + durs[i] - fade
        run(["ffmpeg", "-y", *ins, "-filter_complex", ";".join(filt), "-map", f"[{cur}]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", silent])
    else:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    final = os.path.join(outdir, name + ".mp4")
    if audio:
        run(["ffmpeg", "-y", "-i", silent, "-i", audio, "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", final])
    else:
        run(["ffmpeg", "-y", "-i", silent, "-c", "copy", "-movflags", "+faststart", final])
    info = {"out": final, "seconds": round(dur_of(final), 2), "scenes": len(clips), "audio": bool(audio), "size": os.path.getsize(final)}
    print(json.dumps(info, ensure_ascii=False))

if __name__ == "__main__":
    main()
