"""Draws the profile images and README from profile.json.

    pip install fonttools brotli
    python build.py

Text is drawn as shapes, so it looks the same on every device. Each image exists in four
versions: light and dark, wide (computer) and narrow (phone).
"""
import json
from html import escape
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).parent
DATA = json.loads((HERE / "profile.json").read_text("utf-8"))
CARS = json.loads((HERE / "cars_sample.json").read_text("utf-8"))   # [age in years, price in DH]
THEMES = {
    "light": dict(ink="#1f2328", soft="#59636e", line="#d1d9e0", accent="#2f5fd0"),
    "dark": dict(ink="#f0f6fc", soft="#9198a1", line="#3d444d", accent="#7ea2f5"),
}
SIZES = {"wide": 880, "narrow": 400}


class Face:
    def __init__(self, file, **axes):
        f = TTFont(HERE / "fonts" / file)
        if axes:
            f = instantiateVariableFont(f, axes)
        self.cmap, self.glyphs, self.hmtx, self.upm = f.getBestCmap(), f.getGlyphSet(), f["hmtx"], f["head"].unitsPerEm

    def width(self, s, size):
        return sum(self.hmtx[self.cmap[ord(c)]][0] for c in s) * size / self.upm

    def draw(self, s, x, y, size, fill, end=False):
        if end:
            x -= self.width(s, size)
        k, pen = size / self.upm, SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for c in s:
            g = self.cmap[ord(c)]      # a missing letter stops the build instead of vanishing
            self.glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += self.hmtx[g][0] * k
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'

    def wrap(self, s, size, room):
        lines = [""]
        for w in s.split():
            t = f"{lines[-1]} {w}".strip()
            if self.width(t, size) <= room:
                lines[-1] = t
            else:
                lines.append(w)
        return lines


HEAD = Face("archivo-latin-wdth.woff2", wght=720, wdth=112)
BODY = Face("ibm-plex-sans-latin-400-normal.woff2")
BOLD = Face("ibm-plex-sans-latin-600-normal.woff2")


def rule(y, w, t, x=0):
    return f'<path d="M{x} {y}H{w}" stroke="{t["line"]}"/>'


def paragraph(out, s, x, y, size, room, fill, face=BODY):
    for l in face.wrap(s, size, room):
        out.append(face.draw(l, x, y, size, fill))
        y += size * 1.55
    return y


def chart(out, x, y, w, h, t):
    """Real listings: age of the car (left = new) against asking price."""
    old, top = 20, 500_000
    px = lambda a: x + a / old * w
    py = lambda p: y + h - min(p, top) / top * h
    for i, (a, p) in enumerate(CARS):
        if a <= old and p <= top:
            spread = min(max(a + (i * 37 % 80 - 40) / 100, 0), old)     # ages are whole years: spread the dots a little
            out.append(f'<circle cx="{px(spread):.1f}" cy="{py(p):.1f}" r="2.1" fill="{t["soft"]}" fill-opacity=".42"/>')
    med = []
    for a in range(0, old + 1, 2):
        near = sorted(p for b, p in CARS if abs(b - a) <= 1)
        if len(near) >= 5:
            med.append((px(a), py(near[len(near) // 2])))
    d = f"M{med[0][0]:.1f} {med[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(med, med[1:]):
        m = (x0 + x1) / 2
        d += f"C{m:.1f} {y0:.1f} {m:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    out.append(f'<path class="trend" pathLength="1" d="{d}" fill="none" stroke="{t["accent"]}" stroke-width="3" stroke-linecap="round"/>')
    out.append(rule(y + h + .5, x + w, t, x))
    out.append(BODY.draw("New", x, y + h + 20, 13, t["soft"]))
    out.append(BODY.draw("20 years old", x + w, y + h + 20, 13, t["soft"], end=True))


def header(w, t, wide):
    out = []
    if wide:
        chart(out, 500, 14, 380, 190, t)
        first, last = DATA["name"].split(" ", 1)
        out += [HEAD.draw(first, 0, 62, 62, t["ink"]), HEAD.draw(last, 0, 126, 62, t["ink"])]
        y = paragraph(out, DATA["tagline"], 0, 166, 18, 420, t["ink"])
        out.append(BODY.draw(DATA["place"], 0, y + 4, 15, t["soft"]))
        out.append(BODY.draw(f"Used-car price by age, {len(CARS)} listings in Morocco (MUCars-2024)", 880, 248, 13, t["soft"], end=True))
        return out, 262
    out += [HEAD.draw(n, 0, 44 + 48 * i, 46, t["ink"]) for i, n in enumerate(DATA["name"].split(" ", 1))]
    y = paragraph(out, DATA["tagline"], 0, 132, 18, w, t["ink"])
    out.append(BODY.draw(DATA["place"], 0, y + 2, 16, t["soft"]))
    chart(out, 0, y + 28, w, 170, t)
    y = paragraph(out, f"Used-car price by age, {len(CARS)} listings in Morocco (MUCars-2024)", 0, y + 246, 14, w, t["soft"])
    return out, y


def section(n, title):
    def draw(w, t, wide):
        x = HEAD.width(title, 28)
        return [HEAD.draw(title, 0, 46, 28, t["ink"]), rule(37, w - 34, t, x + 18), BOLD.draw(f"{n:02}", w, 43, 16, t["accent"], end=True)], 62
    return draw


def about(w, t, wide):
    out, y = [], 24
    for p in DATA["about"]:
        y = paragraph(out, p, 0, y, 17, min(w, 720), t["ink"]) + 10
    return out, y - 14


def project(p):
    def draw(w, t, wide):
        out, side = [], 210 if wide else 0
        y = 30
        for l in HEAD.wrap(p["title"], 23, w - side):
            out.append(HEAD.draw(l, 0, y, 23, t["ink"]))
            y += 28
        if wide:
            out += [HEAD.draw(p["figure"], w, 46, 46, t["accent"], end=True), BODY.draw(p["figure_label"], w, 70, 14, t["soft"], end=True)]
        else:
            out += [HEAD.draw(p["figure"], 0, y + 14, 38, t["accent"]), BODY.draw(p["figure_label"], HEAD.width(p["figure"], 38) + 10, y + 13, 15, t["soft"])]
            y += 44
        y = paragraph(out, p["text"], 0, y + 2, 16, w - side - (20 if wide else 0), t["ink"])
        y = paragraph(out, p["tools"], 0, y + 6, 14.5, w - side, t["soft"])
        return out, y - 8
    return draw


def stack(w, t, wide):
    out, y = [], 0
    for name, tools in DATA["stack"]:
        x0 = 190 if wide else 0
        out.append(BOLD.draw(name, 0, y + 31, 16, t["ink"]))
        x, yy = x0, y + (8 if wide else 44)
        for s in tools:
            pw = BODY.width(s, 15) + 26
            if x + pw > w:
                x, yy = x0, yy + 44
            out.append(f'<rect x="{x + .5:.1f}" y="{yy + .5}" width="{pw:.1f}" height="35" rx="6" fill="none" stroke="{t["line"]}"/>')
            out.append(BODY.draw(s, x + 13, yy + 23.5, 15, t["ink"]))
            x += pw + 8
        y = yy + 48
    return out, y


def image(name, draw, alt):
    for size, w in SIZES.items():
        for theme, t in THEMES.items():
            body, h = draw(w, t, size == "wide")
            style = ("<style>.trend{stroke-dasharray:1;animation:d 1.6s ease-out both}@keyframes d{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
                     "@media(prefers-reduced-motion:reduce){.trend{animation:none}}</style>") if name == "header" else ""
            (HERE / "assets" / f"{name}-{size}-{theme}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h:.0f}" width="{w}" height="{h:.0f}">{style}{"".join(body)}</svg>\n', "utf-8", newline="\n")
    a = f"assets/{name}"
    return (f'<picture><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="{a}-narrow-dark.svg">'
            f'<source media="(max-width: 600px)" srcset="{a}-narrow-light.svg">'
            f'<source media="(prefers-color-scheme: dark)" srcset="{a}-wide-dark.svg">'
            f'<img src="{a}-wide-light.svg" width="100%" alt="{escape(alt)}"></picture>')


def main():
    (HERE / "assets").mkdir(exist_ok=True)
    md = [image("header", header, f'{DATA["name"]}. {DATA["tagline"]} {DATA["place"]}.'),
          image("s-about", section(1, "About"), "About"), image("about", about, " ".join(DATA["about"])),
          image("s-projects", section(2, "Projects"), "Projects")]
    for p in DATA["projects"]:
        pic = image(p["id"], project(p), f'{p["title"]}. {p["text"]} {p["figure"]} {p["figure_label"]}. Built with {p["tools"]}.')
        md.append(f'<a href="{p["live"]}">{pic}</a>\n\n**[{p.get("live_label", "Live site")}]({p["live"]})** &nbsp;·&nbsp; **[Source code]({p["repo"]})**')
    md += [image("s-stack", section(3, "Stack"), "Stack"),
           image("stack", stack, "Stack. " + ". ".join(f"{n}: {', '.join(v)}" for n, v in DATA["stack"]) + ".")]
    (HERE / "README.md").write_text("\n\n".join(md) + "\n\n<!-- Made by build.py from profile.json: edit the JSON, then run python build.py -->\n", "utf-8", newline="\n")


main()
