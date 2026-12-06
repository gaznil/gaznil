"""v2: frameless animated SVGs for the GitHub profile. Transparent backgrounds, one light and one dark
version of each (README uses <picture> + prefers-color-scheme), so the design sits on GitHub's own page.
Run: python v2.py heroA heroB
"""
import base64, io, math, os
from fontTools.ttLib import TTFont
from fontTools import subset
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "assets", "fonts")
OUT = os.path.join(HERE, "cards")
PHOTO = os.path.join(HERE, "..", "src", "me_cut.png")

THEMES = {
    "light": {"ink": "#111214", "muted": "#6b6e73", "rule": "#d0d3d7", "acc": "#ff3d00"},
    "dark": {"ink": "#f2f1ec", "muted": "#8c9096", "rule": "#30363d", "acc": "#ff5a24"},
}
EASE = "cubic-bezier(.16,1,.3,1)"
EASE_IO = "cubic-bezier(.76,0,.24,1)"

# key: (file, family, weight, style)
F = {
    "s4": ("schibsted-grotesk-400-normal.ttf", "S", 400, "normal"),
    "s5": ("schibsted-grotesk-500-normal.ttf", "S", 500, "normal"),
    "s8": ("schibsted-grotesk-800-normal.ttf", "S", 800, "normal"),
    "si": ("schibsted-grotesk-400-italic.ttf", "S", 400, "italic"),
    "b9": ("big-shoulders-display-900-normal.ttf", "B", 900, "normal"),
    "b6": ("big-shoulders-display-600-normal.ttf", "B", 600, "normal"),
    "bc7": ("bitcount-grid-double-700-normal.ttf", "BC", 700, "normal"),
    "rd4": ("red-hat-display-400-normal.ttf", "RD", 400, "normal"),
    "rd5": ("red-hat-display-500-normal.ttf", "RD", 500, "normal"),
    "rd9": ("red-hat-display-900-normal.ttf", "RD", 900, "normal"),
    "rdi": ("red-hat-display-400-italic.ttf", "RD", 400, "italic"),
    "rm4": ("red-hat-mono-400-normal.ttf", "RM", 400, "normal"),
    "rm5": ("red-hat-mono-500-normal.ttf", "RM", 500, "normal"),
    "j10": ("jersey-10-400-normal.ttf", "J", 400, "normal"),
    "mm7": ("museomoderno-700-normal.ttf", "MM", 700, "normal"),
    "mmi": ("museomoderno-400-italic.ttf", "MM", 400, "italic"),
    "nx4": ("nixie-one-400-normal.ttf", "NX", 400, "normal"),
}
# font pairings for hero B: name, question, "Top result", body, body-strong, meta-strong, meta
SCHEMES = {
    "orig":  dict(name="s8", tr=-8, q="s4", top="si", body="s4", strong="s4", ms="s5", m="s4"),
    "pixel": dict(name="bc7", tr=0, q="rm4", top="rm5", body="rd4", strong="rd5", ms="rm5", m="rm4"),
    "redhat": dict(name="rd9", tr=-6, q="rm4", top="rdi", body="rd4", strong="rd5", ms="rd5", m="rd4"),
    "score": dict(name="j10", tr=0, q="rm4", top="rdi", body="rd4", strong="rd5", ms="rd5", m="rd4"),
    "retro": dict(name="mm7", tr=-4, q="nx4", top="mmi", body="rd4", strong="rd5", ms="nx4", m="nx4"),
}
_tt = {}


def tt(k):
    if k not in _tt:
        _tt[k] = TTFont(os.path.join(FONTS, F[k][0]))
    return _tt[k]


def adv(ch, k, size):
    f = tt(k)
    cmap = f.getBestCmap()
    g = cmap.get(ord(ch)) or cmap.get(63) or ".notdef"
    return f["hmtx"][g][0] * size / f["head"].unitsPerEm


def width(s, k, size, tr=0):
    return sum(adv(c, k, size) for c in s) + tr * max(len(s) - 1, 0)


class SVG:
    def __init__(self, w, h, theme, bg=None):
        self.w, self.h, self.t, self.bg = w, h, THEMES[theme], bg
        self.pad_b = 0
        self.body, self.css, self.defs = [], [], []
        self.used = {k: set() for k in F}

    def text(self, x, y, s, k, size, fill, tr=0, cls="", style="", anchor="start"):
        self.used[k].update(s)
        _, fam, wt, st = F[k]
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        c = f' class="{cls}"' if cls else ""
        sty = f' style="{style}"' if style else ""
        self.body.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{wt}" font-style="{st}" '
                         f'font-size="{size}" letter-spacing="{tr}" fill="{fill}" text-anchor="{anchor}"{c}{sty}>{esc}</text>')

    def fonts(self):
        out = []
        for k, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options()
            opts.layout_features = ["kern", "liga"]
            f = TTFont(os.path.join(FONTS, F[k][0]))
            s = subset.Subsetter(opts)
            s.populate(text="".join(sorted(chars)) + " ")
            s.subset(f)
            buf = io.BytesIO()
            f.save(buf)
            _, fam, wt, st = F[k]
            out.append(f"@font-face{{font-family:{fam};font-weight:{wt};font-style:{st};"
                       f"src:url(data:font/ttf;base64,{base64.b64encode(buf.getvalue()).decode()}) format('truetype')}}")
        return "".join(out)

    def save(self, name, title):
        css = "".join(self.css) + "@media (prefers-reduced-motion: reduce){*{animation-duration:1ms!important;animation-delay:0s!important;animation-iteration-count:1!important}}"
        P = 44 if self.bg else 0  # side margin so the white sheet breathes on dark GitHub
        W, H = self.w + 2 * P, self.h + self.pad_b
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">'
               f"<title>{title}</title><style>{self.fonts()}{css}</style><defs>{''.join(self.defs)}</defs>"
               + (f'<rect width="{W}" height="{H}" fill="{self.bg}"/>' if self.bg else "")
               + f'<g transform="translate({P},0)">' + "".join(self.body) + "</g></svg>")
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{name}: {len(svg)//1024} KB")


COMMON = (f".rise{{transform:translateY(110%);transform-box:fill-box;animation:rise 1100ms {EASE} forwards}}"
          f"@keyframes rise{{to{{transform:none}}}}"
          f".fade{{opacity:0;transform:translateY(10px);animation:fade 900ms {EASE} forwards}}"
          f"@keyframes fade{{to{{opacity:1;transform:none}}}}"
          f".draw{{transform:scaleX(0);transform-box:fill-box;transform-origin:left;animation:draw 1200ms {EASE_IO} forwards}}"
          f"@keyframes draw{{to{{transform:none}}}}"
          f".scan{{transform:scaleX(0);transform-box:fill-box;transform-origin:left;animation:draw 1000ms {EASE} forwards}}")


def linescreen(box, x0, y0, h, theme, pitch=6.0, maxw=4.6, delay0=0, per_row=22, invert=None, fade=None):
    """Portrait as horizontal engraving lines whose thickness follows the photo's tone.
    Light theme: thick where dark. Dark theme: thick where bright. Each row sweeps in left to right."""
    im = Image.open(PHOTO).convert("RGBA").crop(box)
    im = im.crop(im.getbbox())
    w = im.width * h / im.height
    cols = int(w / 2.5)
    rows = int(h / pitch)
    sm = im.resize((cols, rows), Image.LANCZOS)
    px = sm.load()
    lum = [(0.299 * r + 0.587 * g + 0.114 * b) / 255 for (r, g, b, a) in (px[i, j] for j in range(rows) for i in range(cols)) if a > 120]
    lum.sort()
    lo, hi = lum[int(len(lum) * .03)], lum[int(len(lum) * .97)]
    dark_mode = theme == "dark" if invert is None else invert
    out = []
    import random
    rnd = random.Random(7)
    def smooth(e):  # 0 at the photo border, 1 once far enough inside
        e = min(1, max(0, e))
        return e * e * (3 - 2 * e)
    for j in range(rows):
        yc = y0 + j * pitch + pitch / 2
        jit = 1 + rnd.uniform(-0.35, 0.35)  # each row fades at a slightly different point
        segs, cur = [], []
        for i in range(cols):
            r, g, b, a = px[i, j]
            if a <= 120:
                if cur: segs.append(cur); cur = []
                continue
            v = min(1, max(0, ((0.299 * r + 0.587 * g + 0.114 * b) / 255 - lo) / (hi - lo)))
            v = v if dark_mode else 1 - v
            t = (0.25 + maxw * (v ** 1.15)) if dark_mode else (0.45 + maxw * (v ** 0.8))
            if fade:  # dissolve where the photo itself was cut (left, right, bottom)
                fl, fr, fb = fade
                k = 1.0
                if fl: k *= smooth(i / (cols * fl * jit))
                if fr: k *= smooth((cols - 1 - i) / (cols * fr * jit))
                if fb: k *= smooth((rows - 1 - j) / (rows * fb))
                t *= k
                if t < 0.3:
                    if cur: segs.append(cur); cur = []
                    continue
            cur.append((x0 + i * w / cols, t))
        if cur: segs.append(cur)
        d = ""
        for sg in segs:
            if len(sg) < 2:
                continue
            top = " L".join(f"{x:.1f},{yc - t/2:.2f}" for x, t in sg)
            bot = " L".join(f"{x:.1f},{yc + t/2:.2f}" for x, t in reversed(sg))
            d += f"M{top} L{bot} Z"
        if d:
            out.append(f'<path class="scan" style="animation-delay:{delay0 + j*per_row}ms" d="{d}"/>')
    return "".join(out), w


# ---------------------------------------------------------------- A: Swiss poster
def heroA(theme):
    t = THEMES[theme]
    s = SVG(900, 470, theme)
    s.css.append(COMMON)
    # top grid line + four columns
    s.body.append(f'<rect x="0" y="0" width="900" height="1" fill="{t["rule"]}" class="draw"/>')
    cols = ["Gaznil KT", "SEO executive in Kochi", "Based in Kannur, India", "gaznil.com", "@gznl.ai"]
    for i, c in enumerate(cols):
        s.text(i * 180, 30, c, "s5" if i == 0 else "s4", 14, t["ink"] if i == 0 else t["muted"], cls="fade", style=f"animation-delay:{150+i*70}ms")
    # giant name filling the width
    word = "GAZNIL"
    size = 880 / width(word, "b9", 1, 0) * 1.0
    tr = -2
    size = (900 - tr * (len(word) - 1)) / width(word, "b9", 1)
    base = 330
    s.defs.append(f'<clipPath id="win"><rect x="0" y="40" width="900" height="{base-28}"/></clipPath>')
    letters, x = [], 0
    for i, ch in enumerate(word):
        letters.append((x, ch, i))
        x += adv(ch, "b9", size) + tr
    s.body.append('<g clip-path="url(#win)">')
    for x, ch, i in letters:
        s.text(x, base, ch, "b9", round(size, 1), t["acc"], cls="rise", style=f"animation-delay:{300+i*70}ms")
    s.body.append("</g>")
    # portrait engraved inside the letters
    s.defs.append('<clipPath id="type">' + "".join(
        f'<text x="{x:.1f}" y="{base}" font-family="B" font-weight="900" font-size="{size:.1f}">{ch}</text>' for x, ch, i in letters) + "</clipPath>")
    paths, pw = linescreen((300, 150, 690, 370), 0, -40, 500, theme, pitch=5.0, maxw=4.4, delay0=900, per_row=12, invert=False, fade=(0.2, 0.2, 0))
    s.body.append(f'<g clip-path="url(#type)"><g transform="translate({(900-pw)/2:.1f},0)" fill="{THEMES["light"]["ink"]}">{paths}</g></g>')
    # statement
    for n, ln in enumerate(["I rank brands on Google,", "then build the tools that do the dull half."]):
        s.text(0, 392 + n * 36, ln, "s5", 30, t["ink"], tr=-0.6, cls="fade", style=f"animation-delay:{1300+n*90}ms")
    s.save(f"heroA-{theme}.svg", "Gaznil KT, SEO executive")


# ---------------------------------------------------------------- B: the answer to a search
def heroB(theme, sc="orig", out=None):
    S_ = SCHEMES[sc]
    t = THEMES[theme]
    s = SVG(900, 470, theme, bg="#ffffff" if out else None)
    if out:
        s.body.append('<g transform="translate(0,26)">'); s.h += 26
    s.css.append(COMMON)
    # portrait behind, right side, in accent engraving lines
    ph = 360  # the whole photo, uncropped, fitted inside the frame
    paths, pw = linescreen((0, 0, 900, 675), 0, 470 - ph, ph, theme, pitch=5.6, maxw=4.4, delay0=200, per_row=16, fade=(0.22, 0.28, 0.30))
    s.body.append(f'<g transform="translate({900 - pw:.1f},0)" fill="{t["acc"]}">{paths}</g>')
    # who and where, top right
    s.text(898, 34, "@gznl.ai on Instagram", S_["ms"], 14, t["ink"], anchor="end", cls="fade", style="animation-delay:200ms")
    s.text(898, 56, "Kannur, India. Works in Kochi.", S_["m"], 14, t["muted"], anchor="end", cls="fade", style="animation-delay:280ms")
    # typed question
    q = "who gets brands to the top of Google?"
    x, size = 2, 24 if S_["q"] != "rm4" else 21
    for i, ch in enumerate(q):
        if ch != " ":
            s.text(x, 52, ch, S_["q"], size, t["muted"], cls="type", style=f"animation-delay:{400+i*38}ms")
        x += adv(ch, S_["q"], size)
    end_t = 400 + len(q) * 38
    s.body.append(f'<rect x="{x+4:.1f}" y="32" width="2" height="26" fill="{t["acc"]}" class="caret" style="animation-delay:{end_t}ms"/>')
    s.css.append(f".type{{opacity:0;animation:type 1ms linear forwards}}@keyframes type{{to{{opacity:1}}}}"
                 f".caret{{opacity:0;animation:blink 1000ms steps(1) 4 forwards}}@keyframes blink{{0%{{opacity:1}}50%{{opacity:0}}}}")
    s.body.append(f'<rect x="2" y="76" width="{x:.1f}" height="1" fill="{t["rule"]}" class="draw" style="animation-delay:{end_t-300}ms"/>')
    # answer
    a0 = end_t + 250
    s.text(2, 152, "Top result", S_["top"], 24, t["acc"], cls="fade", style=f"animation-delay:{a0}ms")
    name, tr = "Gaznil", S_["tr"]
    size = round(min(240, 420 / (width(name, S_["name"], 1) + tr * (len(name) - 1) / 178)), 1)
    s.defs.append('<clipPath id="nm"><rect x="0" y="160" width="900" height="200"/></clipPath>')
    s.body.append('<g clip-path="url(#nm)">')
    x = -4
    for i, ch in enumerate(name):
        s.text(x, 330, ch, S_["name"], size, t["ink"], cls="rise", style=f"animation-delay:{a0+120+i*55}ms")
        x += adv(ch, S_["name"], size) + tr
    s.body.append("</g>")
    for n, ln in enumerate(["SEO executive. I rank brands", "on Google, then build the tools", "that do the dull half."]):
        s.text(2, 392 + n * 27, ln, S_["strong"] if n == 0 else S_["body"], 19, t["ink"] if n == 0 else t["muted"], cls="fade", style=f"animation-delay:{a0+600+n*90}ms")
    if out:
        s.body.append("</g>")
    s.save(out or (f"heroB-{theme}.svg" if sc == "orig" else f"font-{sc}-{theme}.svg"), "Gaznil KT, SEO executive")


# ================================================================ FINAL (light only, font 3)
BG = "#ffffff"
T = THEMES["light"]
NAME, TEXT, TEXT5, MONO, MONO5, ITAL = "j10", "rd4", "rd5", "rm4", "rm5", "rdi"


def odo(s, x, y, txt, k, size, fill, delay, step=60):
    """Scoreboard count-up: each digit is a column 0-9 that rolls to its value."""
    L = size
    cid = f"o{len(s.defs)}"
    s.defs.append(f'<clipPath id="{cid}"><rect x="{x-6}" y="{y-size*0.82:.1f}" width="900" height="{size*0.9:.1f}"/></clipPath>')
    key = f"r{int(size)}"
    if key not in "".join(s.css):
        s.css.append("".join(f".{key}{d}{{animation:{key}{d} 1500ms {EASE} forwards}}@keyframes {key}{d}{{to{{transform:translateY(-{d*L}px)}}}}" for d in range(10)))
    s.body.append(f'<g clip-path="url(#{cid})">')
    n = 0
    for ch in txt:
        if ch.isdigit():
            d = int(ch)
            s.body.append(f'<g class="{key}{d}" style="animation-delay:{delay + n*step}ms">')
            for v in range(10):
                s.text(x, y + v * L, str(v), k, size, fill)
            s.body.append("</g>")
            n += 1
        else:
            s.text(x, y, ch, k, size, fill, cls="fade", style=f"animation-delay:{delay}ms")
        x += adv(ch, k, size)
    s.body.append("</g>")
    return x


def f_numbers():
    s = SVG(900, 330, "light", bg=BG)
    s.css.append(COMMON)
    s.text(2, 30, "Results from my SEO work, 2026", MONO, 14, T["muted"], cls="fade")
    s.body.append(f'<rect x="2" y="46" width="896" height="1" fill="{T["rule"]}" class="draw" style="animation-delay:100ms"/>')
    # one big figure, two smaller ones stacked on the right
    end = odo(s, 0, 236, "1,987", NAME, 200, T["ink"], 250)
    s.text(4, 286, "search queries my brands rank for,", TEXT5, 19, T["ink"], cls="fade", style="animation-delay:700ms")
    s.text(4, 312, "146 of them on page one", TEXT, 19, T["acc"], cls="fade", style="animation-delay:780ms")
    for i, (val, l1, dl) in enumerate([("52,903", "rupees of sales a store had never tracked, recovered in month one", 550),
                                       ("25", "days to take a brand-new store from zero to page one", 750)]):
        y = 132 + i * 140
        x0 = 560
        if i == 0:
            s.text(x0, y, "₹", TEXT5, 44, T["ink"], cls="fade", style=f"animation-delay:{dl}ms")
            x1 = x0 + adv("₹", TEXT5, 44) + 4
        else:
            x1 = x0
        odo(s, x1, y, val, NAME, 96, T["ink"], dl)
        words, line, lines = l1.split(), "", []
        for w_ in words:
            if width(line + " " + w_, TEXT, 16) > 330:
                lines.append(line.strip()); line = ""
            line += " " + w_
        lines.append(line.strip())
        for n, ln in enumerate(lines):
            s.text(x0, y + 30 + n * 21, ln, TEXT, 16, T["muted"], cls="fade", style=f"animation-delay:{dl+300}ms")
    s.save("numbers.svg", "1,987 ranking queries. 52,903 rupees recovered. Page one in 25 days.")


def f_activity():
    import sys as _s
    _s.path.insert(0, HERE)
    from build import calendar
    total, weeks = calendar()
    sums = [sum(w) for w in weeks]
    s = SVG(900, 300, "light", bg=BG)
    s.css.append(COMMON)
    x = odo(s, 0, 100, f"{total:,}", NAME, 96, T["ink"], 150)
    s.text(x + 14, 72, "contributions on GitHub", TEXT5, 19, T["ink"], cls="fade", style="animation-delay:400ms")
    s.text(x + 14, 98, "in the last year, redrawn every morning", TEXT, 19, T["muted"], cls="fade", style="animation-delay:480ms")
    # the year as one line that draws itself
    gx, gy, gw, gh = 2, 140, 896, 120
    mx = max(sums) or 1
    n = len(sums)
    pts = [(gx + i * gw / (n - 1), gy + gh - gh * (v / mx) ** 0.7) for i, v in enumerate(sums)]
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(1, n):  # smooth curve through the weekly points
        x0, y0 = pts[i - 1]; x1, y1 = pts[i]
        cx = (x0 + x1) / 2
        d += f" C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    s.body.append(f'<rect x="{gx}" y="{gy+gh}" width="{gw}" height="1" fill="{T["rule"]}" class="draw" style="animation-delay:200ms"/>')
    s.body.append(f'<path d="{d}" fill="none" stroke="{T["acc"]}" stroke-width="2.4" stroke-linecap="round" pathLength="1" class="line"/>')
    s.css.append(f".line{{stroke-dasharray:1;stroke-dashoffset:1;animation:line 2600ms {EASE_IO} 500ms forwards}}@keyframes line{{to{{stroke-dashoffset:0}}}}")
    pk = max(range(n), key=lambda i: sums[i])
    px_, py_ = pts[pk]
    s.body.append(f'<circle cx="{px_:.1f}" cy="{py_:.1f}" r="5" fill="{T["acc"]}" class="fade" style="animation-delay:2700ms"/>')
    s.text(min(px_, 760), py_ - 14, f"busiest week: {sums[pk]}", MONO, 13, T["ink"], cls="fade", style="animation-delay:2800ms")
    import datetime as _d
    start = _d.date.today() - _d.timedelta(days=7 * n)
    seen = None
    for i in range(n):
        dt = start + _d.timedelta(days=7 * i + 7)
        if dt.month != seen and i < n - 2:
            seen = dt.month
            s.text(gx + i * gw / (n - 1), gy + gh + 24, dt.strftime("%b"), MONO, 12, T["muted"], cls="fade", style="animation-delay:300ms")
    s.save("activity.svg", f"{total:,} GitHub contributions in the last year")


WORK = [
    ("seo-skills-by-gaznil", "81 SEO skills for Claude", "AI search, technical SEO, ecommerce, local and a full blog pipeline."),
    ("reverse-edit", "Reverse-engineer any video edit", "Cuts, pace, camera and ease curves, measured frame by frame."),
    ("finds", "Everything my research turns up", "Tools, skills and repos worth keeping, plus the dead ends."),
    ("paperbatch", "Design once, print a batch", "One PDF per record, straight from a spreadsheet."),
]


def f_work():
    h = SVG(900, 70, "light", bg=BG)
    h.css.append(COMMON)
    h.text(2, 50, "Things I built", NAME, 44, T["ink"], cls="fade")
    h.text(898, 50, "open source on GitHub", MONO, 14, T["muted"], anchor="end", cls="fade", style="animation-delay:120ms")
    h.save("work-head.svg", "Things I built")
    for i, (repo, head, body) in enumerate(WORK):
        s = SVG(900, 104, "light", bg=BG)
        s.css.append(COMMON)
        s.body.append(f'<rect x="2" y="1" width="896" height="1" fill="{T["rule"]}" class="draw"/>')
        s.text(2, 50, head, TEXT5, 30, T["ink"], tr=-0.5, cls="fade", style="animation-delay:120ms")
        s.text(2, 80, body, TEXT, 16, T["muted"], cls="fade", style="animation-delay:220ms")
        s.text(860, 50, repo, MONO, 13, T["acc"], anchor="end", cls="fade", style="animation-delay:260ms")
        s.body.append(f'<path d="M868 54 L888 34 M873 34 H888 V49" stroke="{T["ink"]}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" pathLength="1" class="arr"/>')
        s.css.append(f".arr{{stroke-dasharray:1;stroke-dashoffset:1;animation:line 700ms {EASE} 400ms forwards}}@keyframes line{{to{{stroke-dashoffset:0}}}}")
        if i == len(WORK) - 1:
            s.pad_b = 30
        s.save(f"work-{repo}.svg", f"{repo}: {head}")


def final():
    heroB("light", "score", out="hero.svg")
    f_numbers(); f_activity(); f_work()


if __name__ == "__main__":
    import sys
    args = sys.argv[1:] or ["heroA", "heroB"]
    if args == ["final"]:
        final()
    elif args[0].startswith("f_"):
        for f in args:
            globals()[f]()
    elif args == ["fonts"]:
        for sc in SCHEMES:
            if sc != "orig":
                for th in THEMES:
                    heroB(th, sc)
    else:
        for f in args:
            for th in THEMES:
                globals()[f](th)
