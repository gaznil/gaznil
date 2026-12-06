"""Builds the animated profile cards (SVG) for github.com/gaznil.
Run: python build.py            (uses GITHUB_TOKEN env, or `gh auth token`)
Outputs into cards/. The GitHub Action runs this daily to refresh activity.svg.
"""
import base64, io, json, math, os, subprocess, urllib.request, datetime
from fontTools.ttLib import TTFont
from fontTools import subset

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "assets", "fonts")
OUT = os.path.join(HERE, "cards")
USER = "gaznil"

# palette: off-black + cool off-white + one signal-orange accent
BG, LINE, INK, MUTED, ACC = "#0f100f", "#242624", "#ecece6", "#8b8e89", "#ff5b23"
EASE = "cubic-bezier(.16,1,.3,1)"
R = 22  # one corner radius for every card

FONTFILES = {"g4": "geist-400.ttf", "g6": "geist-600.ttf", "m4": "geist-mono-400.ttf", "m5": "geist-mono-500.ttf", "x6": "geist-ext-600.ttf"}
FAMILY = {"g4": ("G", 400), "g6": ("G", 600), "m4": ("M", 400), "m5": ("M", 500), "x6": ("GX", 600)}
_tt = {}


def tt(key):
    if key not in _tt:
        _tt[key] = TTFont(os.path.join(FONTS, FONTFILES[key]))
    return _tt[key]


def width(text, key, size, tracking=0):
    f = tt(key)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = sum(hmtx[cmap.get(ord(c)) or cmap.get(63) or ".notdef"][0] for c in text)
    return w * size / upm + tracking * max(len(text) - 1, 0)


def fontface(used):
    """used: {key: set(chars)} -> @font-face rules with subset fonts as data URIs."""
    css = []
    for key, chars in used.items():
        if not chars:
            continue
        opts = subset.Options()
        opts.layout_features = ["kern", "liga", "tnum"]
        f = TTFont(os.path.join(FONTS, FONTFILES[key]))
        s = subset.Subsetter(opts)
        s.populate(text="".join(sorted(chars)) + " ")
        s.subset(f)
        buf = io.BytesIO()
        f.save(buf)
        fam, wt = FAMILY[key]
        b64 = base64.b64encode(buf.getvalue()).decode()
        css.append(f"@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/ttf;base64,{b64}) format('truetype')}}")
    return "\n".join(css)


class Card:
    def __init__(self, w, h):
        self.w, self.h, self.body, self.css = w, h, [], []
        self.used = {k: set() for k in FONTFILES}

    def text(self, x, y, s, key, size, fill=INK, tracking=0, extra="", anchor="start"):
        self.used[key].update(s)
        fam, wt = FAMILY[key]
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        self.body.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{wt}" font-size="{size}" '
            f'letter-spacing="{tracking}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc}</text>')

    def svg(self, title):
        base = (f"svg{{font-kerning:normal}}\n"
                "@media (prefers-reduced-motion: reduce){*{animation-duration:1ms!important;animation-delay:0s!important}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{title}">'
                f"<title>{title}</title><style>{fontface(self.used)}\n{''.join(self.css)}\n{base}</style>"
                f'<rect width="{self.w}" height="{self.h}" rx="{R}" fill="{BG}"/>'
                + "".join(self.body) + "</svg>")


def save(name, svg):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"{name}: {len(svg)//1024} KB")


# ---------------------------------------------------------------- hero
def hero():
    from PIL import Image
    c = Card(840, 400)
    # portrait: halftone dots from the cut-out photo, appearing as a ripple from the face
    im = Image.open(os.path.join(HERE, "..", "src", "me_cut.png")).convert("RGBA")
    im = im.crop((300, 20, 690, 620))  # head and shoulders, keep the hand mostly out
    im = im.crop(im.getbbox())
    ph = 400
    pw = int(im.width * ph / im.height)
    step = 6.4
    cols, rows = int(pw / step), int(ph / step)
    small = im.resize((cols, rows), Image.LANCZOS)
    x0 = 840 - pw + 10
    lums = sorted((0.299*p_[0]+0.587*p_[1]+0.114*p_[2])/255 for p_ in small.getdata() if p_[3] >= 120)
    lo, hi = lums[int(len(lums)*.04)], lums[int(len(lums)*.97)]  # bleeds slightly off the right edge
    cx, cy = x0 + pw * 0.52, ph * 0.38  # roughly the face
    rings = {}
    for j in range(rows):
        for i in range(cols):
            r_, g_, b_, a_ = small.getpixel((i, j))
            if a_ < 120:
                continue
            lum = (0.299 * r_ + 0.587 * g_ + 0.114 * b_) / 255
            lum = min(1, max(0, (lum - lo) / (hi - lo)))
            rad = (step / 2) * 0.98 * (lum ** 0.85)
            if rad < 0.45:
                continue
            x, y = x0 + i * step + step / 2, j * step + step / 2
            ring = int(math.hypot(x - cx, y - cy) / 26)
            rings.setdefault(ring, []).append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.2f}"/>')
    c.body.append(f'<g fill="{INK}">')
    for ring, dots in sorted(rings.items()):
        c.body.append(f'<g class="rg" style="animation-delay:{300 + ring * 70}ms">' + "".join(dots) + "</g>")
    c.body.append("</g>")
    c.css.append(f".rg{{opacity:0;animation:rg 900ms {EASE} forwards}}@keyframes rg{{from{{opacity:0}}to{{opacity:1}}}}")
    # soft fade so the portrait melts into the card on its left edge
    c.body.append(f'<defs><linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="{BG}"/><stop offset="1" stop-color="{BG}" stop-opacity="0"/></linearGradient></defs>'
                  f'<rect x="{x0-2}" y="0" width="110" height="400" fill="url(#fade)"/>')

    # eyebrow
    c.text(56, 92, "SEO EXECUTIVE", "m5", 12, MUTED, tracking=2.4, extra='class="up" style="animation-delay:100ms"')
    # name, letter by letter rising out of a mask
    name, size = "Gaznil KT", 84
    c.body.append('<defs><clipPath id="nm"><rect x="40" y="110" width="520" height="100"/></clipPath></defs><g clip-path="url(#nm)">')
    x = 52
    for k, ch in enumerate(name):
        if ch != " ":
            c.text(x, 190, ch, "g6", size, INK, extra=f'class="ch" style="animation-delay:{180 + k*45}ms"')
        x += width(ch, "g6", size) - 3.2
    c.text(x, 190, ".", "g6", size, ACC, extra=f'class="ch" style="animation-delay:{180 + len(name)*45}ms"')
    c.body.append("</g>")
    c.css.append(f".ch{{transform:translateY(105px);animation:ch 900ms {EASE} forwards}}@keyframes ch{{to{{transform:translateY(0)}}}}")
    # line under
    lines = ["I get brands ranking on Google, then build", "the tools that do the boring half for me."]
    for n, ln in enumerate(lines):
        c.text(56, 246 + n * 30, ln, "g4", 20, MUTED, extra=f'class="up" style="animation-delay:{700 + n*80}ms"')
    c.text(56, 344, "gaznil.com", "m4", 13, INK, tracking=0.6, extra='class="up" style="animation-delay:950ms"')
    c.body.append(f'<rect x="56" y="352" width="{width("gaznil.com","m4",13,0.6):.1f}" height="1.5" fill="{ACC}" class="ln"/>')
    c.css.append(f".up{{opacity:0;transform:translateY(14px);animation:up 800ms {EASE} forwards}}@keyframes up{{to{{opacity:1;transform:none}}}}"
                 f".ln{{transform:scaleX(0);transform-origin:56px 0;animation:ln 700ms {EASE} 1150ms forwards}}@keyframes ln{{to{{transform:scaleX(1)}}}}")
    save("hero.svg", c.svg("Gaznil KT, SEO executive"))


# ---------------------------------------------------------------- numbers (odometer count-up)
def odometer(c, x, y, s, key, size, fill, delay):
    """Digits roll up to their value; other characters fade in. Returns end x."""
    L = size * 1.0
    cid = f"od{len(c.body)}"
    p = f"s{size}d"
    if p not in "".join(c.css):
        c.css.append("".join(f".{p}{d}{{animation:{p}{d} 1600ms {EASE} forwards}}@keyframes {p}{d}{{to{{transform:translateY(-{d*L}px)}}}}" for d in range(10)))
    c.body.append(f'<defs><clipPath id="{cid}"><rect x="{x-4}" y="{y-size*0.86}" width="600" height="{size*1.0}"/></clipPath></defs><g clip-path="url(#{cid})">')
    k = 0
    for ch in s:
        w = width(ch, key, size, 0)
        if ch.isdigit():
            d = int(ch)
            c.body.append(f'<g class="{p}{d}" style="animation-delay:{delay + k*70}ms">')
            for v in range(10):
                c.text(x, y + v * L, str(v), key, size, fill)
            c.body.append("</g>")
            k += 1
        else:
            k2 = "x6" if ch == "₹" else key
            w = width(ch, k2, size, 0) - 2
            c.text(x, y, ch, k2, size, fill, extra=f'class="fd" style="animation-delay:{delay}ms"')
        x += w
    c.body.append("</g>")
    return x, L


def numbers():
    c = Card(840, 270)
    c.css.append(f".fd{{opacity:0;animation:fd 600ms {EASE} forwards}}@keyframes fd{{to{{opacity:1}}}}")
    # big accent tile
    c.body.append(f'<rect x="14" y="14" width="400" height="242" rx="{R-8}" fill="{ACC}"/>')
    odometer(c, 44, 132, "1,987", "g6", 84, BG, 200)
    c.text(44, 196, "search queries my brands rank for,", "g4", 17, BG)
    c.text(44, 220, "146 of them on page one", "g4", 17, BG)
    # two dark tiles
    for i, (val, l1, l2, dl) in enumerate([("₹52,903", "revenue a store never tracked,", "recovered in month one", 450),
                                            ("25 days", "a brand-new store, from zero", "to page one on Google", 650)]):
        y = 14 + i * 124
        c.body.append(f'<rect x="426" y="{y}" width="400" height="118" rx="{R-8}" fill="none" stroke="{LINE}"/>')
        odometer(c, 452, y + 62, val, "g6", 44, INK, dl)
        c.text(452, y + 88, l1, "g4", 14, MUTED)
        c.text(452, y + 106, l2, "g4", 14, MUTED)
    save("numbers.svg", c.svg("1,987 ranking queries, 52,903 rupees revenue recovered, page one in 25 days"))


# ---------------------------------------------------------------- activity (daily refresh)
def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not t:
        t = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    return t


def calendar():
    q = {"query": 'query{user(login:"%s"){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}' % USER}
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps(q).encode(),
                                 headers={"Authorization": f"bearer {token()}", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req) as r:
        cal = json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]]


def activity():
    total, weeks = calendar()
    c = Card(840, 250)
    c.text(40, 62, f"{total:,} contributions", "g6", 30, INK, extra='class="up"')
    c.text(40 + width(f"{total:,} contributions ", "g6", 30), 62, "in the last year", "g4", 30, MUTED, extra='class="up" style="animation-delay:80ms"')
    c.text(800, 58, "REFRESHED DAILY", "m5", 11, MUTED, tracking=2, anchor="end", extra='class="up" style="animation-delay:160ms"')
    c.css.append(f".up{{opacity:0;transform:translateY(10px);animation:up 700ms {EASE} forwards}}@keyframes up{{to{{opacity:1;transform:none}}}}")
    cell, gap = 11, 3.2
    n = len(weeks)
    gx = (840 - (n * (cell + gap) - gap)) / 2
    gy = 96
    flat = sorted(v for w in weeks for v in w if v)
    q = lambda p: flat[min(len(flat) - 1, int(len(flat) * p))] if flat else 1
    cuts = [q(.25), q(.5), q(.75)]
    for i, w in enumerate(weeks):
        c.body.append(f'<g class="wk" style="animation-delay:{250 + i*14}ms">')
        for j, v in enumerate(w):
            if v == 0:
                fill, op = LINE, 1
            else:
                lvl = sum(v > t for t in cuts)
                fill, op = ACC, [0.3, 0.5, 0.75, 1][lvl]
            c.body.append(f'<rect x="{gx + i*(cell+gap):.1f}" y="{gy + j*(cell+gap):.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" fill-opacity="{op}"/>')
        c.body.append("</g>")
    c.css.append(f".wk{{opacity:0;transform:translateY(6px);animation:up 600ms {EASE} forwards}}")
    # month labels
    seen = None
    start = datetime.date.today() - datetime.timedelta(days=7 * n)
    for i in range(n):
        d = start + datetime.timedelta(days=7 * i + 7)
        if d.month != seen and i < n - 2:
            seen = d.month
            c.text(gx + i * (cell + gap), gy + 7 * (cell + gap) + 18, d.strftime("%b"), "m4", 10, MUTED)
    save("activity.svg", c.svg(f"{total:,} GitHub contributions in the last year"))


# ---------------------------------------------------------------- work cards (one per repo, each clickable)
WORK = [
    ("seo-skills-by-gaznil", "81 SEO skills for Claude", ["AI search, technical SEO, ecommerce,", "local and a full blog pipeline."]),
    ("reverse-edit", "Reverse-engineer any video edit", ["Cuts, pace, camera and ease curves,", "measured frame by frame."]),
    ("finds", "Everything my research turns up", ["Tools, skills and repos worth keeping,", "plus the dead ends."]),
    ("paperbatch", "Design once, print a batch", ["One PDF per record, straight", "from a spreadsheet."]),
]


def work():
    for n, (repo, head, body) in enumerate(WORK):
        c = Card(412, 172)
        c.text(30, 44, repo, "m5", 12, ACC, tracking=0.4, extra='class="up"')
        c.text(30, 86, head, "g6", 21, INK, extra='class="up" style="animation-delay:90ms"')
        for k, ln in enumerate(body):
            c.text(30, 120 + k * 22, ln, "g4", 15, MUTED, extra=f'class="up" style="animation-delay:{170 + k*60}ms"')
        c.body.append(f'<path d="M371 47 L383 35 M374 35 H383 V44" stroke="{MUTED}" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round" class="up" style="animation-delay:120ms"/>')
        c.body.insert(0, f'<rect x="0.5" y="0.5" width="411" height="171" rx="{R}" fill="none" stroke="{LINE}"/>')
        c.css.append(f".up{{opacity:0;transform:translateY(12px);animation:up 800ms {EASE} forwards}}"
                     f"@keyframes up{{to{{opacity:1;transform:none}}}}")
        save(f"work-{repo}.svg", c.svg(f"{repo}: {head}"))


if __name__ == "__main__":
    import sys
    only = sys.argv[1:] or ["hero", "numbers", "activity", "work"]
    for f in only:
        globals()[f]()
