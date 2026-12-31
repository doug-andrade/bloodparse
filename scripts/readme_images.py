#!/usr/bin/env python3
"""Draws the README's pictures into docs/images, in the look of bloodparse.dev: near-black, one red, and dots. Needs only Python.

scripts/readme_images.py          from benchmarks/results.json: the charts, the badge with a time, the plots of speed against accuracy,
                                  and the part of README.md between the two "numbers" comments
scripts/readme_images.py --demo   also the banner, the other badges and the before and after, which runs ./bp on docs/images/blood_count.pdf
--results FILE                    other results than benchmarks/results.json

Run it after scripts/benchmark_results.py, so that the README keeps up with the numbers. Each picture is one file for
GitHub's light and dark theme, as it brings its own background."""
import argparse
import base64
import html
import json
import math
import os
import pathlib
import re
import statistics
import struct
import subprocess
import tempfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMAGES = ROOT / "docs/images"
DEMO = IMAGES / "blood_count.pdf"
WIDTH = 880  # about what GitHub gives a README, so that the dots stay whole
BG, PANEL, INK, SOFT, RULE, RED, HOT = "#0b0a0a", "#171412", "#f3efea", "#9a938d", "#4a4441", "#dd1b35", "#ff4d60"
# Shown in the chart of times, by their ids in the results: with text in the file, scanned, and Office
TIMES = ["pdf-121-text", "pdf-121-markdown", "scan-real", "xlsx-large"]
DRAFT = "draft numbers"
WITH_OCR = {"bloodparse": "134 ms", "liteparse": "713 ms"}  # 121 pages to text with the default options, measured apart: BENCHMARKS.md, "How to read it"
# "bloodparse" in Barlow Condensed ExtraBold (OFL), 1000 units an em, with the holes of both o's made into drops.
DROP = "M{x} -412C{x} -412 {a} -262 {a} -190A58 58 0 0 0 {b} -190C{b} -262 {x} -412 {x} -412Z"
WORDMARK = (
    "M429 -352V-165Q429 8 292 8Q234 8 201 -34Q199 -36 197 -36Q195 -35 195 -32V-12Q195 -7 192 -4Q188 0 183 0H41Q36 0 32 -4"
    "Q29 -7 29 -12V-688Q29 -693 32 -696Q36 -700 41 -700H183Q188 -700 192 -696Q195 -693 195 -688V-482Q195 -480 196 -480"
    "Q199 -480 208 -489Q240 -525 292 -525Q429 -525 429 -352ZM230 -383Q214 -383 204 -371Q195 -359 195 -339V-178Q195 -158 204 "
    "-146Q214 -134 230 -134Q245 -134 254 -146Q263 -158 263 -178V-339Q263 -359 254 -371Q245 -383 230 -383Z"
    "M480 -12V-688Q480 -693 484 -696Q487 -700 492 -700H634Q639 -700 642 -696Q646 -693 646 -688V-12Q646 -7 642 -4Q639 0 634 0"
    "H492Q487 0 484 -4Q480 -7 480 -12Z"
    "M696 -165V-352Q696 -430 750 -478Q803 -525 898 -525Q993 -525 1046 -478Q1100 -431 1100 -352V-165Q1100 -84 1047 -38"
    "Q994 8 898 8Q802 8 749 -38Q696 -84 696 -165Z" + DROP.format(x=898, a=840, b=956) +
    "M1148 -165V-352Q1148 -430 1202 -478Q1255 -525 1350 -525Q1445 -525 1498 -478Q1552 -431 1552 -352V-165Q1552 -84 1499 -38"
    "Q1446 8 1350 8Q1254 8 1201 -38Q1148 -84 1148 -165Z" + DROP.format(x=1350, a=1292, b=1408) +
    "M1846 -700H1988Q1993 -700 1996 -696Q2000 -693 2000 -688V-12Q2000 -7 1996 -4Q1993 0 1988 0H1846Q1841 0 1838 -4Q1834 -7 "
    "1834 -12V-32Q1834 -35 1832 -36Q1830 -36 1828 -34Q1795 8 1737 8Q1600 8 1600 -165V-352Q1600 -525 1737 -525Q1795 -525 1828 "
    "-481Q1830 -478 1832 -478Q1834 -479 1834 -482V-688Q1834 -693 1838 -696Q1841 -700 1846 -700ZM1834 -178V-339Q1834 -359 1824 "
    "-371Q1815 -383 1799 -383Q1784 -383 1775 -371Q1766 -359 1766 -339V-178Q1766 -158 1775 -146Q1784 -134 1799 -134Q1815 -134 "
    "1824 -146Q1834 -158 1834 -178Z",
    "M2461 -352V-165Q2461 8 2324 8Q2266 8 2233 -36Q2231 -39 2229 -38Q2227 -38 2227 -35V171Q2227 176 2224 180Q2220 183 2215 183"
    "H2073Q2068 183 2064 180Q2061 176 2061 171V-505Q2061 -510 2064 -514Q2068 -517 2073 -517H2215Q2220 -517 2224 -514Q2227 "
    "-510 2227 -505V-485Q2227 -483 2229 -483Q2233 -483 2239 -491Q2272 -525 2324 -525Q2461 -525 2461 -352ZM2262 -383Q2246 -383 "
    "2236 -371Q2227 -359 2227 -339V-178Q2227 -158 2236 -146Q2246 -134 2262 -134Q2277 -134 2286 -146Q2295 -158 2295 -178V-339"
    "Q2295 -359 2286 -371Q2277 -383 2262 -383Z"
    "M2918 -358V-12Q2918 -7 2914 -4Q2911 0 2906 0H2764Q2759 0 2756 -4Q2752 -7 2752 -12V-36Q2752 -39 2750 -40Q2748 -40 2746 -37"
    "Q2712 8 2640 8Q2502 8 2502 -149Q2502 -216 2527 -251Q2552 -286 2596 -298Q2639 -309 2707 -309H2747Q2752 -309 2752 -314V-338"
    "Q2752 -358 2741 -370Q2730 -383 2713 -383Q2700 -383 2692 -376Q2683 -368 2680 -354Q2679 -342 2668 -342L2522 -343Q2510 -343 "
    "2510 -355Q2515 -434 2570 -480Q2626 -525 2713 -525Q2805 -525 2862 -479Q2918 -433 2918 -358ZM2752 -156V-193Q2752 -198 2747 "
    "-198H2717Q2697 -198 2684 -186Q2672 -174 2672 -154Q2672 -135 2682 -125Q2692 -115 2707 -115Q2724 -115 2738 -126Q2752 -138 "
    "2752 -156Z"
    "M3266 -513Q3273 -507 3272 -498L3249 -357Q3248 -346 3235 -349Q3221 -353 3210 -353Q3193 -353 3178 -347Q3160 -341 3148 -322"
    "Q3137 -303 3137 -280V-13Q3137 -8 3134 -4Q3130 -1 3125 -1H2983Q2978 -1 2974 -4Q2971 -8 2971 -13V-505Q2971 -510 2974 -514"
    "Q2978 -517 2983 -517H3125Q3130 -517 3134 -514Q3137 -510 3137 -505V-473Q3137 -469 3138 -468Q3140 -468 3142 -471Q3169 -524 "
    "3223 -524Q3248 -524 3266 -513Z"
    "M3296 -150V-156Q3296 -161 3300 -164Q3303 -168 3308 -168H3442Q3447 -168 3450 -164Q3454 -161 3454 -156V-154Q3454 -136 3466 "
    "-126Q3479 -115 3494 -115Q3508 -115 3516 -124Q3524 -132 3524 -145Q3524 -163 3507 -172Q3490 -182 3453 -194L3431 -201Q3302 "
    "-245 3302 -361Q3302 -437 3353 -481Q3404 -525 3489 -525Q3576 -525 3628 -478Q3680 -430 3680 -352Q3680 -341 3668 -341H3538"
    "Q3533 -341 3530 -344Q3526 -348 3526 -353V-361Q3526 -377 3517 -386Q3508 -396 3493 -396Q3478 -396 3470 -386Q3461 -375 3461 "
    "-361Q3461 -339 3481 -327Q3501 -315 3537 -303Q3581 -288 3613 -272Q3645 -255 3668 -224Q3691 -194 3691 -147Q3691 -75 3638 "
    "-34Q3584 8 3495 8Q3404 8 3350 -36Q3296 -79 3296 -150Z"
    "M4117 -213H3899Q3894 -213 3894 -208V-178Q3894 -158 3904 -146Q3913 -134 3929 -134Q3943 -134 3952 -144Q3961 -154 3964 -169"
    "Q3965 -180 3977 -180L4115 -172Q4120 -172 4124 -168Q4127 -165 4126 -159Q4117 8 3929 8Q3834 8 3781 -38Q3728 -83 3728 -165"
    "V-352Q3728 -430 3782 -478Q3835 -525 3929 -525Q4023 -525 4076 -478Q4129 -431 4129 -352V-225Q4129 -220 4126 -216Q4122 -213 "
    "4117 -213ZM3894 -339V-308Q3894 -303 3899 -303H3958Q3963 -303 3963 -308V-339Q3963 -358 3954 -370Q3944 -383 3929 -383"
    "Q3913 -383 3904 -371Q3894 -359 3894 -339Z",
)


def font(family, weight, name):
    data = base64.b64encode((IMAGES / f"fonts/{name}.woff2").read_bytes()).decode()
    return f"@font-face{{font-family:{family};font-weight:{weight};src:url(data:font/woff2;base64,{data})}}"


ADVANCE = 0.612  # of each letter of the font, in ems


def svg(width, height, title, body, style="", ground=BG):
    """A picture on GitHub can't load other files, so each carries its font."""
    style = font("Martian", "300 700", "MartianMono-Condensed") + (
        f"text{{font:300 14px Martian,ui-monospace,monospace;fill:{INK};white-space:pre}}"
        f".s{{fill:{SOFT}}}.h{{fill:{HOT}}}.b{{font-weight:500}}.k{{fill:{BG};font-weight:600}}.t{{font-size:12.5px}}"
        f"image{{image-rendering:pixelated}}") + style
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">'
            f'<title>{html.escape(title)}</title><style>{style}</style>'
            f'<path d="M0 0H{width}V{height}H0Z" fill="{ground}"/>\n{body}\n</svg>\n')


def text(x, y, words, cls="", anchor="", size=None):
    return (f'<text x="{x:g}" y="{y:g}"' + (f' class="{cls}"' if cls else "") + (f' text-anchor="{anchor}"' if anchor else "")
            + (f' style="font-size:{size}px"' if size else "") + f">{html.escape(words)}</text>")


# ---------------------------------------------------------------- dots
def bayer():
    m = [[0]]
    while len(m) < 8:
        n = len(m)
        m = [[4 * m[y % n][x % n] + ((0, 2), (3, 1))[y // n][x // n] for x in range(2 * n)] for y in range(2 * n)]
    return [[(v + 0.5) / 64 for v in row] for row in m]


BAYER = bayer()
# Nothing, three tones of bone, three of blood
TONES = [None, "#4c4744", "#a39c96", "#f3efea", "#6e0d1e", "#dd1b35", "#ff6a78"]


def dot(x, y, light, red):
    """Which of the tones a dot has: three of each colour, and dither between them. `light` is from 0 to 1."""
    v = min(light, 0.999) * 3
    if v <= 0:
        return 0
    n = int(v) + (v % 1 > BAYER[y & 7][x & 7])
    return n + 3 * red if n else 0


def noise(n):
    s = math.sin(n * 127.1) * 43758.5453
    return s - math.floor(s)


def rgb(color):
    return bytes(int(color[i:i + 2], 16) for i in (1, 3, 5))


def png(rows, palette):
    """A picture of rows of numbers into `palette`, where None is nothing."""
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    small = len(palette) <= 16
    lines = []
    for row in rows:
        if small:
            row = list(row) + [0] * (len(row) % 2)
            row = [a << 4 | b for a, b in zip(row[::2], row[1::2])]
        lines.append(b"\0" + bytes(row))
    data = (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 4 if small else 8, 3, 0, 0, 0))
            + part(b"PLTE", b"".join(rgb(c or "#000000") for c in palette)) + part(b"tRNS", bytes(255 if c else 0 for c in palette))
            + part(b"IDAT", zlib.compress(b"".join(lines), 9)) + part(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(data).decode()


def rough(x, y, w, h, seed, fill=RED):
    """A box with the edges of a brush."""
    points = []
    for n, (length, at) in enumerate(((w, lambda t, e: (x + t * w, y + e)), (h, lambda t, e: (x + w + 1.3 * e, y + t * h)),
                                      (w, lambda t, e: (x + w - t * w, y + h + e)), (h, lambda t, e: (x + 1.3 * e, y + h - t * h)))):
        steps = max(2, round(length / 9))
        points += [at(i / steps, (noise(seed * 13 + n * 200 + i) - 0.5) * 3.4) for i in range(steps)]
    return f'<path d="M{"L".join(f"{a:.1f} {b:.1f}" for a, b in points)}Z" fill="{fill}"/>'


def marked(x, y, line, size=14):
    """A line of text, with its [words in brackets] black on a mark of blood."""
    out, step = [], ADVANCE * size
    for i, words in enumerate(re.split(r"\[([^]]*)\]", line)):
        if i % 2:
            out.append(rough(x - 0.5, y - size * 1.02, len(words) * step + 9, size * 1.4, i + len(words)))
            out.append(text(x + 4, y, words, "k", size=size))
            x += len(words) * step + 8
        elif words:
            out.append(text(x, y, words, size=size))
            x += len(words) * step
    return "".join(out)


# ---------------------------------------------------------------- the banner
FRAMES, SCENE_W, SCENE_H = 16, 352, 150
VIALS, PIPE, BULB, TOP, FOOT = (257, 296, 334), 27, (151, 78, 33), 42, 126


def scene(frame):
    """A page that drains through a glass bulb into three vials, as on the site. The frames go round."""
    turn = 2 * math.pi * frame / FRAMES
    bx, by, radius = BULB
    sheet_x, sheet_y, sheet_w, sheet_h = 16, 36, 62, 84
    sin, rows = math.sin, []

    def written(x, y):
        if y < 0.16:
            return y > 0.08 and x < 0.62
        if y < 0.4:
            return (y * 25) % 2 < 0.9 and x < 0.95 - 0.3 * (y > 0.33)
        if y < 0.74:
            return (y * 100) % 8.5 < 1.3 or (x * 100) % 25 < 2.2
        return (y * 25) % 2 < 0.9 and x < 0.8

    for y in range(SCENE_H):
        row = []
        for x in range(SCENE_W):
            light, red = 0, False

            def pipe(across, along, r):
                n = across / r
                if abs(n) > 1:
                    return light, red
                if abs(n) > 0.66:
                    return (0.92 if n < 0 else 0.42), False
                return 0.54 + 0.2 * sin(along * 0.16 - turn) + 0.12 * sin(along * 0.37 - 2 * turn + x + y) - n * 0.12, True

            u, v = (x - sheet_x) / sheet_w, (y - sheet_y) / sheet_h
            if 0 <= u < 1 and 0 <= v < 1:
                iu, iv = (u - 0.1) / 0.8, (v - 0.09) / 0.82
                ink = 0 <= iu < 1 and 0 <= iv < 1 and written(iu, iv)
                light = 0 if ink else max(0.12, 0.98 - 0.62 * math.hypot(u * 0.8, v))
            edge = sheet_x + sheet_w
            if edge + 6 <= x < bx - radius + 3:
                light, red = pipe(y - 78, x, 4.5)
            if edge - 8 <= x < edge + 6 and abs(y - 78) < 1.6:
                light, red = 1, False
            if edge + 4 <= x < edge + 9 and abs(y - 78) < 7:
                light, red = 0.5 - (y - 78) * 0.05, False
            if PIPE + 4 < y < by - radius + 3 and abs(x - bx) <= 4.5:
                light, red = pipe(x - bx, 200 - y, 4.5)
            if PIPE - 4.5 <= y <= PIPE + 4.5 and bx - 4.5 <= x <= VIALS[2] + 4.5:
                light, red = pipe(y - PIPE, x + 60, 4.5)
            for i, vx in enumerate(VIALS):
                if abs(x - vx) <= 3.5 and PIPE + 3 < y < TOP + 4:
                    light, red = pipe(x - vx, y + vx, 3.5)
                r = math.hypot(x - vx, max(0, y - (FOOT - 12.5))) / 12.5
                if y >= TOP + 2 and r < 1:
                    n, near = (x - vx) / 12.5, math.sqrt(1 - r * r)
                    level = FOOT - 58 + sin(x * 0.4 + turn + i * 2) * 1.1
                    red = y > level
                    light = (0.2 + 0.62 * near * (0.8 - n * 0.45) + 0.3 * (y < level + 1.5)) if red else 0.05 + 0.6 * (1 - near) ** 1.4
                    if abs(n + 0.55) < 0.09 and TOP + 8 < y < FOOT - 14:
                        light, red = 1, False
                if TOP <= y < TOP + 4 and abs(x - vx) < 15:
                    light, red = 0.9 - abs(x - vx + 5) * 0.03, False
            dx, dy = x - bx, y - by
            r = math.hypot(dx, dy) / radius
            if r < 1:
                near = math.sqrt(1 - r * r)
                level = -5 + sin(dx * 0.14 + turn) * 2.4 + sin(dx * 0.31 - turn)
                lit = max(0, (-dx * 0.45 - dy * 0.6) / radius + near * 0.66)
                red = dy > level
                light = (0.2 + 0.55 * lit + 0.13 * sin(math.atan2(dy - 6, dx) * 3 + r * 9 - turn) + 0.2 * near + 0.35 * (dy < level + 1.6)
                         if red else 0.04 + 0.7 * (1 - near) ** 1.7)
                glint = math.hypot(dx + radius * 0.46, (dy + radius * 0.52) * 1.2)
                if glint < 5:
                    light, red = 1.05 - glint * 0.06, False
                if r > 0.965:
                    light, red = (0.95 if dx + dy < 0 else 0.5), False
            if light == 0 and y > 20 and noise(x * 5.3 + y * 733.1) > 0.9988:
                light = 0.6  # dust
            if light == 0 and 131 < y < 141:
                glow = (math.exp(-((x - bx) / 34) ** 2) + 0.7 * sum(math.exp(-((x - vx) / 12) ** 2) for vx in VIALS)
                        + 0.6 * math.exp(-((x - 47) / 34) ** 2))
                light, red = 0.26 * glow * math.exp(-((y - 135) / 3) ** 2), x > 100
            row.append(dot(x, y, light, red))
        rows.append(row)
    return rows


def banner():
    frames = png([row for n in range(FRAMES) for row in scene(n)], TONES)
    left, top = 88, 134
    b = [f'<filter id="r" x="-5%" y="-20%" width="110%" height="140%"><feTurbulence type="fractalNoise" baseFrequency=".035 .09" '
         f'numOctaves="2" seed="9"/><feDisplacementMap in="SourceGraphic" scale="3" xChannelSelector="R" yChannelSelector="G"/></filter>',
         f'<g filter="url(#r)"><g transform="translate(41 98) scale(.092)" fill-rule="evenodd"><path d="{WORDMARK[0]}" fill="{RED}"/>'
         f'<path d="{WORDMARK[1]}" fill="{INK}"/></g></g>',
         marked(44, 146, "draws [text], [tables] and [layout] out of documents.", 15),
         f'<svg x="{left}" y="{top}" width="{2 * SCENE_W}" height="{2 * SCENE_H}" viewBox="0 0 {SCENE_W} {SCENE_H}">'
         f'<image class="flow" width="{SCENE_W}" height="{SCENE_H * FRAMES}" href="{frames}"/></svg>']
    b += [text(left + 2 * x, top + 306, name, anchor="middle", size=13) for x, name in
          ((47, "PDF, scan, Office"), *zip(VIALS, ("Markdown", "text", "JSON")))]
    style = (f".flow{{animation:flow 1.6s steps({FRAMES}) infinite}}@keyframes flow{{to{{transform:translateY(-{SCENE_H * FRAMES}px)}}}}"
             f"@media (prefers-reduced-motion:reduce){{.flow{{animation:none}}}}")
    return svg(WIDTH, 466, "bloodparse: a page drains through a glass bulb into three vials, for Markdown, text and JSON", "\n".join(b), style)


# ---------------------------------------------------------------- badges
def badge(label, value, color):
    """One fact, as wide as its words."""
    step, high = 11.5 * ADVANCE, 28
    a, b = round(len(label) * step + 20), round(len(value) * step + 20)
    ink = BG if color == RED else INK
    body = (f'<path d="M{a} 0H{a + b}V{high}H{a}Z" fill="{color}"/>' + text(10, 18.2, label, "s", size=11.5)
            + f'<text x="{a + 10}" y="18.2" style="font-size:11.5px;font-weight:600;fill:{ink}">{html.escape(value)}</text>')
    return svg(a + b, high, f"{label}: {value}", body, ground="#241f1c")


BADGES = {
    "version": ("version", None, RED),
    "blood": ("written in", "Blood 0.0.28", RED),
    "reads": ("reads", "PDF | scans | Office", RED),
    "systems": ("runs on", "Linux x64 | macOS arm64", RULE),
    "agents": ("AI agents", "skill included", RULE),
    "licence": ("license", "Apache-2.0", RULE),
}


# ---------------------------------------------------------------- the before and after
def bp(*arguments):
    env = dict(os.environ, LD_LIBRARY_PATH=str(ROOT / "vendor/lib"))
    return subprocess.run([ROOT / "bp", *arguments], check=True, capture_output=True, text=True, env=env).stdout


def pixels(data):
    """The darkest channel of each pixel of a PNG file with 8 bits a channel, from 0 to 255."""
    at, body = 8, b""
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        if kind == b"IHDR":
            wide, high, depth, color, _, _, laced = struct.unpack(">IIBBBBB", data[at + 8:at + 21])
        elif kind == b"IDAT":
            body += data[at + 8:at + 8 + size]
        at += size + 12
    step = {0: 1, 2: 3, 6: 4}[color]
    if depth != 8 or laced:
        raise ValueError("not a PNG file as bloodparse writes them")
    body, line, rows = zlib.decompress(body), wide * step, []
    before = bytearray(line)
    for y in range(high):
        kind, row = body[y * (line + 1)], bytearray(body[y * (line + 1) + 1:(y + 1) * (line + 1)])
        if kind:
            for i in range(line):
                a, b, c = row[i - step] if i >= step else 0, before[i], before[i - step] if i >= step else 0
                if kind == 4:
                    p, q, r = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    add = a if p <= q and p <= r else b if q <= r else c
                else:
                    add = (0, a, b, (a + b) // 2)[kind]
                row[i] = (row[i] + add) & 255
        rows.append([min(row[i:i + min(step, 3)]) for i in range(0, line, step)])
        before = row
    return rows


def mix(color, light):
    """`color` with ink of this much light over it, from 0 to 15."""
    dark, bright = rgb(BG), rgb(color)
    return "#" + "".join(f"{round(d + (b - d) * light / 15):02x}" for d, b in zip(dark, bright))


def before_after():
    """The page as bp draws it, falling apart into dots, and its table under blood. Beside it the Markdown. Both come from bp."""
    with tempfile.TemporaryDirectory() as folder:
        bp("screenshot", DEMO, "-o", folder, "--dpi", "137", "-q")
        page = pixels(next(pathlib.Path(folder).glob("*.png")).read_bytes())
    answer = json.loads(bp("parse", DEMO, "--no-ocr", "-q", "--format", "json"))["pages"][0]
    lines = bp("parse", DEMO, "--no-ocr", "-q", "--format", "markdown").rstrip("\n").split("\n")
    size, dots = len(page), len(page) // 4  # four pixels a dot, which are two units of the picture
    scale = size / answer["width"] / 4
    boxes = [[i[k] * scale for k in ("x", "y", "width", "height")] for i in answer["text_items"]]
    # the table: from its first cell to its last, by the words in the Markdown
    rows = [i for i, line in enumerate(lines) if line.startswith("|")]
    cells = {c.strip() for i in rows for c in lines[i].strip("|").split("|")}
    inside = [b for b, i in zip(boxes, answer["text_items"]) if i["text"].strip() in cells]
    x0, y0 = min(b[0] for b in inside) - 7, min(b[1] for b in inside) - 5
    x1, y1 = dots - x0, max(b[1] + b[3] for b in inside) + 5
    drips = [(x0 + 8 + (n + 0.2 + 0.6 * noise(n * 7 + 3)) * (x1 - x0 - 16) / 8, 4 + 19 * noise(n + 3) ** 2, 1 + (n % 3 == 0)) for n in range(8)]

    def bloody(x, y):
        if x0 + 2 * noise(y // 4) <= x < x1 - 2 * noise(y // 4 + 90) and y0 + 1.6 * noise(x // 5 + 7) <= y < y1:
            return True
        return any(y1 - 1 <= y < y1 + long and abs(x - at) < wide + (y > y1 + long - 4) * 0.6 + 2.5 * (y < y1 + 1) for at, long, wide in drips)

    red = [[bloody(x, y) for x in range(dots)] for y in range(dots)]
    palette = [None] + [mix(c, n) for c in ("#f3efea", "#dd1b35", "#8c1023") for n in range(16)]
    out = [[0] * (4 * dots) for _ in range(4 * dots)]
    for y in range(dots):
        for x in range(dots):
            part = [page[4 * y + j][4 * x:4 * x + 4] for j in range(4)]
            inked = min(min(p) for p in part) < 235
            if red[y][x]:
                below = y + 1 < dots and red[y + 1][x]
                base = 33 if not below or (x + 1 < dots and not red[y][x + 1]) else 17
            else:
                base = 1
                near = min(math.hypot(max(a - x, 0, x - a - w), max(b - y, 0, y - b - h)) for a, b, w, h in boxes)
                u, v = x / dots, y / dots
                edge = min(1, u * 16 + 0.1, v * 22 + 0.1, (1 - u) * 11, (1 - v) * 13)
                lamp = (1.06 - math.hypot(u - 0.25, (v - 0.12) * 0.95) * 0.72) * edge
                if not inked and max(lamp, 1.12 - near / 16) <= BAYER[y & 7][x & 7]:
                    continue
            for j in range(4):
                for i in range(4):
                    out[4 * y + j][4 * x + i] = base + (part[j][i] * 15 + 127) // 255
    left, top, side, x = 28, 28, 2 * dots, 478
    b = [f'<image x="{left}" y="{top}" width="{side}" height="{side}" href="{png(out, palette)}"/>']
    y, first, last = top + 18, None, None
    shown = []
    for i, line in enumerate(lines):
        for piece in wrapped(line, 46):
            if i in rows:
                first, last = first or y, y
                shown.append(text(x, y, piece, "k", size=13))
            elif piece:
                sign = re.match(r"#+ |\d+\. ", piece)
                shown.append(f'<text x="{x}" y="{y}" class="{"b" if piece[0] == "#" else ""}" style="font-size:13px">' + re.sub(
                    r"^(#+|\d+\.)|(\*\*)", lambda m: f'<tspan class="h">{m[0]}</tspan>', html.escape(piece)) + "</text>")
            y += 20 if piece else 13
    b.append(rough(x - 12, first - 18, WIDTH - 16 - x + 12, last - first + 27, 5))
    start, end = (left + 2 * x1 - 2, top + y0 + y1), (x - 10, (first + last) / 2 - 4)
    middle = (start[0] + end[0]) / 2
    vein = f"M{start[0]:.0f} {start[1]:.0f}C{middle:.0f} {start[1]:.0f} {middle:.0f} {end[1]:.0f} {end[0]} {end[1]:.0f}"
    b += [f'<path d="{vein}" fill="none" stroke="{RED}" stroke-width="5"/>',
          f'<path class="pulse" d="{vein}" fill="none" stroke="#ff8390" stroke-width="2" stroke-linecap="round" stroke-dasharray="10 46"/>'] + shown
    style = (".pulse{animation:pulse 1.5s linear infinite}@keyframes pulse{to{stroke-dashoffset:-56}}"
             "@media (prefers-reduced-motion:reduce){.pulse{animation:none}}")
    return svg(WIDTH, top + side + 28, "A page of a made-up lab report, and the Markdown that bloodparse makes of it", "\n".join(b), style)


def wrapped(line, most):
    while len(line) > most:
        cut = line.rfind(" ", 0, most + 1)
        yield line[:cut]
        line = line[cut + 1:]
    yield line


# ---------------------------------------------------------------- the numbers
def chart(title, rows, notes):
    """Bars in dots: blood for bloodparse, bone for the others. A row is its name, two lines about it, and the bars: a program's name, its
    share of the longest and what is written behind it."""
    names, bars, right, wide = 252, 402, WIDTH - 28, 180
    b, y = [], 38
    grid = [[0] * wide for _ in range(sum(22 * len(r[3]) + 34 for r in rows) // 2)]
    top = y - 14
    for name, verdict, won, lines, small in rows:
        b += [text(28, y, name, "b"), text(28, y + 22, verdict, "h" if won else "s", size=12.5)]
        if small:
            b.append(text(28, y + 44, small, "s", size=12.5))
        for program, share, shown in lines:
            ours = program == "bloodparse"
            b += [text(names, y, program, "b t" if ours else "s t"), text(right, y, shown, "b t" if ours else "s t", "end")]
            high, middle = (7 if ours else 5), (y - 4 - top) // 2
            for j in range(high):
                for i in range(max(1, round(share * wide)) if share > 0 else 0):
                    light = (0.5 + 0.22 * math.sin(i * 0.07 + j * 0.5) + 0.16 * math.sin(i * 0.19 - j) - abs(j - 3) / 4 * 0.14 if ours
                             else 0.36 + 0.07 * math.sin(i * 0.11 + j))
                    grid[middle - high // 2 + j][i] = dot(i, j, light, ours)
            y += 22
        y += 34 + 22 * max(0, (3 if small else 2) - len(lines))
        if len(grid) * 2 < y - top:
            grid += [[0] * wide for _ in range((y - top) // 2 - len(grid) + 1)]
    b.append(f'<image x="{bars}" y="{top}" width="{2 * wide}" height="{2 * len(grid)}" href="{png(grid, TONES)}"/>')
    for note in notes:
        for piece in wrapped(note, 106):
            b.append(marked(28, y, piece, 12.5) if "[" in piece else text(28, y, piece, "s", size=12.5))
            y += 20
    return svg(WIDTH, y + 6, title, "\n".join(b))


def listed(words):
    return " and ".join(words) if len(words) < 3 else ", ".join(words[:-1]) + " and " + words[-1]


def times(n):
    return f"{n:.0f}×" if n >= 9.95 else f"{n:.1f}×"


class Numbers:
    def __init__(self, path):
        self.data = data = json.loads(path.read_text())
        # "bloodparse-..." is bloodparse with another option, not another program
        self.names = {p["id"]: p["name"] for p in data["programs"] if not p["id"].startswith("bloodparse-")}
        self.rows = {r["id"]: r for r in data["rows"]}
        self.under = ([f"[{DRAFT}] of a trial run, to be replaced"] if not data["final"] else []) + [
            f'{data["machine"]["cores"]}-core cloud server, {data["date"]}, commit {data["bloodparse_commit"][:7]}. all of it is in BENCHMARKS.md.']
        self.tables = sorted((f for f in data["frontier"] if f["which"] == "set aside" and f["what"] in ("tables", "table cells")),
                             key=lambda f: -f["pages"])

    def values(self, id):
        return {p: v for p, v in self.rows[id]["values"].items() if p in self.names and v.get("value") is not None}

    def shown(self, id, program="bloodparse"):
        return self.values(id)[program]["display"]

    def ahead(self, id):
        """How many times as long LiteParse takes."""
        v = self.values(id)
        return v["liteparse"]["value"] / v["bloodparse"]["value"]

    def lead(self, id):
        """How much faster than LiteParse, or slower, by the two times that are shown. The benchmark's table goes by pairs of runs, which can say a little more or less."""
        by = self.ahead(id)
        return "level" if 0.98 <= by <= 1.02 else f"{times(max(by, 1 / by))} {'faster' if by > 1 else 'slower'}"

    def faster(self, id):
        """The programs that need less time than bloodparse, the fastest first."""
        v = self.values(id)
        quick = [p for p in v if v[p]["value"] < v["bloodparse"]["value"] * 0.98 and not v[p].get("incomplete")]
        return sorted(quick, key=lambda p: v[p]["value"])

    def speed(self):
        small = {"pdf": "OCR off", "scan": "with OCR", "xlsx": "60,000 rows"}
        rows, incomplete = [], False
        for id in TIMES:
            v, lead = self.values(id), self.lead(id)
            incomplete |= any(x.get("incomplete") for x in v.values())
            most = max(x["value"] for x in v.values())
            rows.append((self.rows[id]["short"], f"{lead} {'with' if lead == 'level' else 'than'} LiteParse", "faster" in lead, [(self.names[p], x["value"] / most, x["display"] + "*" * bool(x.get("incomplete")))
                                                                        for p, x in v.items()], small[id.split("-")[0]]))
        notes = ["shorter is better. LiteParse opens Excel files through LibreOffice."]
        return chart("Times of bloodparse, LiteParse and the other programs written in Blood", rows,
                     notes + ["* gave less than 80% of the words."] * incomplete + self.under)

    def scores(self, f):
        """The scores without OCR on one set, and the best of the other programs."""
        s = {p["program"]: p["score"] for p in f["points"] if not p["ocr"] and p["program"] in self.names}
        return s, max((p for p in s if p != "bloodparse"), key=s.get)

    def weak(self, low=50):
        """The programs that score less than this on every set."""
        return set.intersection(*({p for p, v in self.scores(f)[0].items() if v < low} for f in self.tables))

    def accuracy(self):
        low, rows, weak = 50, [], self.weak()
        for f in self.tables:
            s, best = self.scores(f)
            by = round(s["bloodparse"] - s[best], 1)
            verdict = f"{by} ahead of {self.names[best]}" if by > 0 else f"{self.names[best]} is {-by} ahead" if by < 0 else f"level with {self.names[best]}"
            sure = by > 0 and f["leads"][best]
            if by > 0 and not sure:
                verdict = f"{by} ahead, may be chance"
            rows.append((f["set"], verdict, sure, [(self.names[p], v / 100, f"{v:.1f}") for p, v in s.items() if p not in weak], f'{f["pages"]} pages'))
        notes = ["tables, out of 100, OCR off. only pages set aside while bloodparse was made."]
        if weak:
            notes.append(f"left out, as they score under {low} on each: {', '.join(self.names[p] for p in self.names if p in weak)}.")
        return chart("Scores for tables of bloodparse, LiteParse and the other programs written in Blood", rows, notes + self.under)

    def readme(self):
        """The part of the README that has numbers in it."""
        for id in TIMES:
            if self.ahead(id) < 1.02:
                raise SystemExit(f"LiteParse isn't slower on {id}: write the sentence in readme() again")
        text_, markdown, scans, excel = TIMES
        won = [f for f in self.tables if self.scores(f)[0]["bloodparse"] > self.scores(f)[0][self.scores(f)[1]]]
        lost = [f for f in self.tables if f not in won]
        pair = lambda id: f"{self.shown(id)}, LiteParse {self.shown(id, 'liteparse')}"
        speed = (f"Bars of the time each program takes. 121 pages to text: bloodparse {pair(text_)}. 121 pages to Markdown: {pair(markdown)}. "
                 f"5 real scans: {pair(scans)}. Large Excel file: {pair(excel)}. Every number is in BENCHMARKS.md.")
        table = "Bars of the scores for tables. " + " ".join(
            f"{f['set']}: " + ", ".join(f"{self.names[p]} {v:.1f}" for p, v in self.scores(f)[0].items() if p not in self.weak()) + "." for f in self.tables)
        out = [] if self.data["final"] else [f"**{DRAFT.capitalize()}, from a trial run.** The final ones replace them before launch.", ""]
        out += [f'<p><img src="docs/images/speed.svg" width="100%" alt="{html.escape(speed)}"></p>', "",
                f"Against LiteParse, a 121-page report becomes text {self.lead(text_)} and Markdown {self.lead(markdown)}, "
                f"and scans are read {self.lead(scans)} with the same OCR engine. **The times for PDFs with text are with OCR off.** It is on by default, and "
                f"then the same report takes {WITH_OCR['bloodparse']} to text, and LiteParse {WITH_OCR['liteparse']}."]
        quick = self.faster(markdown)
        if quick:
            scanning = [p["id"] for p in self.data["programs"] if p["id"] in quick and "scans" in p["reads"]]
            out += ["", f"It isn't the fastest PDF reader in Blood: {listed([self.names[p] for p in quick])} {'is' if len(quick) == 1 else 'are'} quicker on "
                    "that report." + ("" if scanning else " bloodparse also reads scans, which none of them does.")]
        out += ["", f'<p><img src="docs/images/tables.svg" width="100%" alt="{html.escape(table)}"></p>', ""]
        says = []
        for f in lost:
            s, best = self.scores(f)
            says.append(f"{self.names[best]} leads on {f['set']}, {s[best]:.1f} to {s['bloodparse']:.1f}.")
        sure = [f for f in won if all(f["leads"].values())]
        if sure:
            says.append(f"bloodparse leads on {listed([f['set'] for f in sure])}.")
        if chance := [f for f in won if f not in sure]:
            unsure = [self.names[p] for p in self.names if any(p in f["leads"] and f["leads"][p] is None for f in chance)]
            says.append(f"bloodparse scores higher than {listed(unsure)} on {listed([f['set'] for f in chance])}, but with {listed([str(f['pages']) for f in chance])} pages that may be chance.")
        out += [" ".join(says) + " These pages were set aside: they were only scored, and not looked at, while bloodparse's rules for tables were made. So they say most about new documents."]
        return "\n".join(out)


def frontier(data, which):
    """Speed against accuracy on the same pages: a panel each for words, order and tables, averaged over the test sets."""
    names = {p["id"]: p["name"] for p in data["programs"] if not p["id"].startswith("bloodparse-")}
    b = [f'<text x="40" y="58" font-size="24" font-weight="600" fill="{INK}">speed against accuracy</text>',
         f'<text x="40" y="88" class="s" font-size="15">up and to the left is better. {"the pages set aside while bloodparse was made" if which == "set aside" else "all pages of the tests"}, each to Markdown.</text>']
    top, bottom, wide = 160, 470, 330
    for n, (kind, title) in enumerate((("words found", "words found"), ("reading order", "reading order"), ("tables", "tables"))):
        rows = [r for r in data["frontier"] if r["what"] == kind and r["which"] == which]
        points = {}
        for r in rows:
            for q in r["points"]:
                if q["program"] not in names or q.get("score") is None or q.get("ms") is None:
                    continue
                points.setdefault((q["program"], q["ocr"]), []).append((q["ms"], q["score"]))
        points = {k: (statistics.mean(m for m, _ in v), statistics.mean(q for _, q in v)) for k, v in points.items()}
        left = 74 + n * (wide + 74)
        low, high = math.log10(1), math.log10(3000)
        at_x = lambda ms: left + (wide - 10) * (min(max(math.log10(ms), low), high) - low) / (high - low)
        floor = 10 * math.floor(min(q for _, q in points.values()) / 10)
        at_y = lambda score: bottom - (bottom - top) * (score - floor) / (100 - floor)
        b.append(f'<text x="{left}" y="{top - 24}" font-size="16" font-weight="600" fill="{RED}">{title}</text>')
        for score in range(floor, 101, 10 if 100 - floor <= 50 else 20):
            b += [f'<path d="M{left} {at_y(score):.1f}H{left + wide}" stroke="{RULE}"/>',
                  f'<text x="{left - 8}" y="{at_y(score) + 5:.1f}" text-anchor="end" class="s" font-size="13">{score}</text>']
        for ms, shown in ((1, "1 ms"), (10, "10 ms"), (100, "100 ms"), (1000, "1 s")):
            b.append(f'<text x="{at_x(ms):.1f}" y="{bottom + 22}" text-anchor="{"start" if ms == 1 else "middle"}" class="s" font-size="13">{shown}</text>')
        # nobody is both faster and better than the programs on this line
        edge, best = [], -1
        for key, (ms, score) in sorted(points.items(), key=lambda p: (p[1][0], -p[1][1])):
            if score > best:
                edge.append((ms, score))
                best = score
        line = f"M{at_x(edge[0][0]):.1f} {bottom}" + "".join(f"V{at_y(q):.1f}" + (f"H{at_x(edge[i + 1][0]):.1f}" if i + 1 < len(edge) else f"H{left + wide}") for i, (_, q) in enumerate(edge))
        b.append(f'<path d="{line}" fill="none" stroke="{SOFT}" stroke-width="2" stroke-dasharray="3 5"/>')
        taken = []
        for (program, ocr), (ms, score) in sorted(points.items(), key=lambda p: (p[0][0] != "bloodparse", -p[1][1])):
            x, y, ours = at_x(ms), at_y(score), program == "bloodparse"
            label = names[program] + (", OCR" if ocr else "")
            half, right = 4.2 * len(label), x < left + wide * 0.55
            spots = [(x + 12, y + 5, "start"), (x - 12, y + 5, "end")][:: 1 if right else -1] + [(x, y - 13, "middle"), (x, y + 24, "middle")]
            spots += [(x + 12 * side, y + d, "start" if side > 0 else "end") for d in (26, -14, 44, -32, 62, -50) for side in (1, -1)]

            def box(spot):
                start = spot[0] - {"start": 0, "middle": half, "end": 2 * half}[spot[2]]
                return start, spot[1] - 13, start + 2 * half, spot[1] + 4

            def free(spot):
                a = box(spot)
                dots = [(at_x(m) - 7, at_y(q) - 7, at_x(m) + 7, at_y(q) + 7) for m, q in points.values()]
                return a[0] >= left and a[2] <= left + wide + 40 and a[3] <= bottom + 4 and not any(a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3] for c in taken + dots)

            spot = next((s for s in spots if free(s)), spots[0])
            taken.append(box(spot))
            if abs(spot[1] - y) > 25:  # so far away that it needs a line to its dot
                b.append(f'<path d="M{x:.1f} {y:.1f}L{spot[0]:.1f} {spot[1] - 5:.1f}" stroke="{SOFT}"/>')
            b += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{RED if ours else BG if ocr else SOFT}" stroke="{RED if ours else SOFT}" stroke-width="3"/>',
                  f'<text x="{spot[0]:.1f}" y="{spot[1]:.1f}" text-anchor="{spot[2]}" stroke="{BG}" stroke-width="5" paint-order="stroke" stroke-linejoin="round" font-size="13.5" font-weight="{600 if ours else 300}">{label}</text>']
    said = ["score from 0 to 100, by time a page. dashed: no program is both faster and more accurate than those on this line.",
            "LiteParse was partly tuned on these tests, and bloodparse is a port of it.",
            f'{"" if data["final"] else DRAFT + ". "}commit {data["bloodparse_commit"][:7]}, {data["date"]}. every number is in BENCHMARKS.md.']
    b += [text(40, bottom + 56 + 23 * i, line, "s", size=14) for i, line in enumerate(said)]
    # a style sheet wins over sizes and colors given as attributes, so they move into the style of each text
    return svg(1280, bottom + 122, "Speed against accuracy of bloodparse and other programs, on the same pages", re.sub(r"<text([^>]*)>", styled, "\n".join(b)))


def styled(tag):
    if "style=" in tag[1]:
        return tag[0]
    found = re.findall(r' (font-size|font-weight|fill)="([^"]*)"', tag[1])
    css = ";".join(f"{k}:{v}{'px' if k == 'font-size' else ''}" for k, v in found)
    return "<text" + re.sub(r' (font-size|font-weight|fill)="[^"]*"', "", tag[1]) + (f' style="{css}"' if css else "") + ">"


def write(name, picture):
    (IMAGES / f"{name}.svg").write_text(picture)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--results", type=pathlib.Path, default=ROOT / "benchmarks/results.json")
    options = parser.parse_args()
    if options.demo:
        write("banner", banner())
        write("before-after", before_after())
        version = re.search(r'"version": "([^"]+)"', (ROOT / "packages/node/package.json").read_text())[1]
        for name, (label, value, color) in BADGES.items():
            write(f"badge-{name}", badge(label, value or version, color))
    numbers = Numbers(options.results)
    write("speed", numbers.speed())
    write("tables", numbers.accuracy())
    write("badge-speed", badge("121 pages, no OCR", numbers.shown("pdf-121-text"), RED))
    write("frontier", frontier(numbers.data, "all"))
    write("frontier-set-aside", frontier(numbers.data, "set aside"))
    path = ROOT / "README.md"
    start, end = "<!-- numbers: written by scripts/readme_images.py -->", "<!-- end of the numbers -->"
    before, rest = path.read_text().split(start)
    path.write_text(before + start + "\n" + numbers.readme() + "\n" + end + rest.split(end)[1])


if __name__ == "__main__":
    main()
