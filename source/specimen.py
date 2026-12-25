# SPDX-License-Identifier: OFL-1.1
"""用仓库里的可变字体排印 README 样张"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "variable/Na1coSans[wght].ttf"
PAPER = "#F8F6EE"
INK = "#112347"
BLUE = "#2048DA"
S = 2
canvas = Image.new("RGB", (1800 * S, 1080 * S), PAPER)
draw = ImageDraw.Draw(canvas)


def line(x, y, u, v, color=INK, width=2):
    draw.line((x * S, y * S, u * S, v * S), color, width * S)


def label(x, y, text, size, weight=400, color=INK, right=False, stroke=0, edge=None):
    font = ImageFont.truetype(FONT, size * S)
    font.set_variation_by_axes([weight])
    a, b, c, d = font.getbbox(text)
    origin = (x * S - (c if right else a), y * S - (b + d) // 2)
    draw.text(
        origin, text, fill=color, font=font, stroke_width=stroke * S, stroke_fill=edge
    )


label(78, 75, "中西文混排", 30, 550)
label(305, 75, "VARIABLE  SANS", 28, 540)
label(1722, 75, "wght 250 — 1000    /    v1.000", 28, 490, right=True)
line(78, 132, 1722, 132)
for i in range(10, -1, -1):
    label(
        1228 + i * 14,
        484 - i * 5,
        "3",
        604,
        765,
        BLUE if not i else PAPER,
        stroke=2,
        edge=BLUE,
    )
label(62, 316, "Na1coSans", 194, 655)
label(73, 516, "凌晨 3 点的海", 114, 465, BLUE)
label(77, 676, "Ocean at 03:00", 65, 350)
line(78, 798, 1722, 798)
for i, w in enumerate(range(300, 901, 100)):
    x = 78 + i * 238
    line(x, 798, x, 817, INK)
    label(x, 865, str(w), 29, 500, BLUE)
    label(x - 3, 965, "海 Aa3", 63, w)
canvas.resize((1800, 1080), Image.Resampling.LANCZOS).save(
    ROOT / "source" / "specimen.png"
)
