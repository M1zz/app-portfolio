#!/usr/bin/env python3
"""posts.json 의 글마다 그림 한 장(1080×1350): 앱 색 바탕 + 큰 제목 + 실제 앱 화면."""
import json, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
HERE = Path(__file__).resolve().parent
AUTO = Path.home() / "Documents/workspace/Auto"
BG = {"goldweek": "#E8890C", "catchslide": "#2456D6", "sekki": "#B23A06"}
F = next(f for f in ("/Library/Fonts/SF-Pro-Display-Heavy.otf", "/Library/Fonts/SF-Pro-Display-Bold.otf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf") if os.path.exists(f))
def rounded(im, r):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *im.size), r, fill=255); return m
for p in json.loads((HERE / "posts.json").read_text()):
    c = Image.new("RGB", (1080, 1350), BG[p["app"]]); d = ImageDraw.Draw(c)
    size = 118
    while max(d.textlength(l, ImageFont.truetype(F, size)) for l in p["head"].split("\n")) > 940: size -= 2
    d.multiline_text((70, 60), p["head"], font=ImageFont.truetype(F, size), fill="white", spacing=6)
    app, name = p["shot"].split("/")
    # file: 이 폴더에 따로 찍어 둔 화면(그달 날짜가 보여야 할 때). 폭을 스토어 그림과 같은 1320 으로 맞춘다.
    s = Image.open(HERE / p["file"] if p.get("file") else AUTO / app / f"docs/screenshots/raw/en/{name}.png").convert("RGB")
    if s.width != 1320: s = s.resize((1320, round(s.height * 1320 / s.width)))
    y = 370
    if p.get("before"):
        b = ImageOps.fit(Image.open(AUTO / app / "docs/screenshots/raw/en" / p["before"].split("/")[1]).convert("RGB"), (940, 470)); c.paste(b, (70, y), rounded(b, 36))
        s = s.crop((0, 940, 1320, 940 + 660)).resize((940, 470)); c.paste(s, (70, y + 495), rounded(s, 36))
    elif p.get("flags"):  # 나라 깃발만 — 스토어 그림에서 잘라 온다
        s = Image.open(AUTO / app / "docs/screenshots/marketing/en/04-countries.png").convert("RGB").crop((95, 770, 1147, 1985)); s = s.resize((790, int(s.height * 790 / s.width))); c.paste(s, (145, y), rounded(s, 48))
    elif p.get("parts"):  # 화면에서 필요한 두 곳만 — [위, 아래] 를 차례로
        for a, b in p["parts"]:
            part = s.crop((0, a, 1320, b)).resize((940, int((b - a) * 940 / 1320))); c.paste(part, (70, y), rounded(part, 36)); y += part.height + 25
    else:
        h = 1350 - y; ch = int(h * 1320 / 940)
        s = s.crop((0, p["top"], 1320, min(p["top"] + ch, 2868))).resize((940, int(min(ch, 2868 - p["top"]) * 940 / 1320)))
        c.paste(s, (70, y), rounded(s, 48))
    c.save(HERE / f"{p['date'][5:]}-{p['app']}-{p['tag']}.jpg", quality=92)
