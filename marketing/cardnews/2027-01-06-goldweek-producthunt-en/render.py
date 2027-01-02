#!/usr/bin/env python3
"""Product Hunt 그림(1270×760) — 왼쪽 한 줄, 오른쪽 실제 앱 화면. 남은 연차 화면은 status.png(새로 녹화한 1월 화면)가 있을 때만."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent
SHOTS = Path.home() / "Documents/workspace/Auto/골드위크/docs/screenshots"
F = "/Library/Fonts/SF-Pro-Display-Heavy.otf"
if not Path(F).exists(): F = "/Library/Fonts/SF-Pro-Display-Bold.otf"
W, H, BG = 1270, 760, "#E8890C"

def rounded(im, r):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *im.size), r, fill=255); return m

def card(name, head, shot, box, width, y):
    c = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(c)
    room = W - width - 60 - 70 - 40
    size = 84
    while max(d.textlength(l, ImageFont.truetype(F, size)) for l in head.split("\n")) > room: size -= 2
    f = ImageFont.truetype(F, size); b = d.multiline_textbbox((0, 0), head, font=f, spacing=8)
    d.multiline_text((70, (H - (b[3] - b[1])) // 2 - b[1]), head, font=f, fill="white", spacing=8)
    s = Image.open(shot).convert("RGB").crop(box); s = s.resize((width, round(s.height * width / s.width)), Image.LANCZOS)
    s = s.crop((0, 0, width, min(s.height, H - y))) if y else s
    y = y or (H - s.height) // 2
    c.paste(s, (W - width - 60, y), rounded(s, 32)); c.save(HERE / f"{name}.png")

raw = SHOTS / "raw/en"
card("1-recommend", "Longer breaks\nfrom fewer\nPTO days", raw / "02-recommend.png", (0, 130, 1320, 1800), 520, 60)
card("2-calendar", "See the days\nworth taking\noff", raw / "03-calendar.png", (0, 130, 1320, 1560), 590, 0)
if (HERE / "status.png").exists():
    card("3-left", "Know what’s\nleft before\nyou book", HERE / "status.png", (0, 170, Image.open(HERE / "status.png").width, 1428), 560, 0)
card("4-countries", "Holidays for\n42 countries", SHOTS / "marketing/en/04-countries.png", (95, 770, 1147, 1985), 590, 0)
