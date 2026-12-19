#!/usr/bin/env python3
"""Delivery Wrapped — a deliberately cheesy, badly edited slideshow of your
food-delivery drop-off photos.

Usage:
  python3 build.py                                  # this year, "DoorDash", ~2 min, silent
  python3 build.py --year 2026 --service "Uber Eats"
  python3 build.py --fit-to song.mp3                # retime so the video matches the song length

Reads photos.tsv + photos/ (see README). Output: build/wrapped.mp4 (silent).
Use ./add_music.sh to add a track.
"""
import argparse, calendar, csv, math, os, random, re, shutil, subprocess, sys
from collections import Counter
from datetime import date
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.abspath(__file__))
PHOTOS = os.path.join(ROOT, "photos")
BUILD = os.path.join(ROOT, "build")
FRAMES = os.path.join(BUILD, "frames")
SEGS = os.path.join(BUILD, "segs")
OUT = os.path.join(BUILD, "wrapped.mp4")

W, H, FPS = 1080, 1920, 30
XFADE = 0.5            # transition length (s)
PHOTO_DUR = 2.2        # seconds per photo before retiming
CARD_DUR = 3.0
MONTH_DUR = 1.6

# Fonts: the cheesy macOS classics. On other systems each falls back to the first
# font that exists in FALLBACK_FONTS (install Comic Sans / Impact for full effect).
FD = "/System/Library/Fonts/Supplemental/"
F_COMIC = FD + "Comic Sans MS Bold.ttf"
F_IMPACT = FD + "Impact.ttf"
F_PAPYRUS = FD + "Papyrus.ttc"
F_CHALK = FD + "Chalkduster.ttf"
FALLBACK_FONTS = [
    "C:/Windows/Fonts/comicbd.ttf",
    "/usr/share/fonts/truetype/msttcorefonts/Comic_Sans_MS_Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]

GARISH = [(255, 0, 170), (0, 230, 255), (255, 230, 0), (120, 0, 255), (0, 255, 120),
          (255, 100, 0), (255, 60, 60), (0, 120, 255), (200, 255, 0), (255, 140, 220)]
QUIPS = ["ANOTHER ONE!", "CHEF'S KISS", "NO PANTS REQUIRED", "THE DOORMAT ATE WELL",
         "SELF CARE", "HOT & FRESH-ISH", "LIVING MY BEST LIFE", "CONTACTLESS LOVE",
         "PEAK CUISINE", "DINNER IS SERVED", "TREAT YO SELF", "NOM NOM NOM",
         "MEMORIES <3", "SO BLESSED", "LOOK AT THAT BAG", "A CLASSIC", "WOW!!",
         "FIVE STARS", "BON APPETIT", "LIVE LAUGH LUNCH"]
XFADES = ["fade", "wipeleft", "wiperight", "slideup", "slidedown", "circleopen", "circleclose",
          "radial", "pixelize", "dissolve", "diagtl", "diagbr", "hblur", "zoomin", "squeezeh",
          "hlslice", "vertopen", "horzclose", "rectcrop", "fadewhite", "distance", "smoothleft"]


_font_warned = set()


def font(path, size):
    for p in [path] + FALLBACK_FONTS:
        if os.path.exists(p):
            if p != path and path not in _font_warned:
                _font_warned.add(path)
                print(f"\n[font] {os.path.basename(path)} not found, using {p}", file=sys.stderr)
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def clean_name(n):
    return re.sub(r"\s*\(.*?\)", "", n).strip()


# ---------- drawing helpers ----------
def gradient(w, h, c1, c2):
    top = Image.new("RGB", (w, h), c1)
    bot = Image.new("RGB", (w, h), c2)
    mask = Image.linear_gradient("L").resize((w, h))
    return Image.composite(bot, top, mask)


def starburst(draw, cx, cy, r1, r2, points, fill, outline):
    pts = []
    for i in range(points * 2):
        r = r2 if i % 2 == 0 else r1
        a = math.pi * i / points
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    draw.polygon(pts, fill=fill, outline=outline, width=6)


def sparkle(draw, cx, cy, s, color):
    draw.polygon([(cx, cy - s), (cx + s * .22, cy - s * .22), (cx + s, cy), (cx + s * .22, cy + s * .22),
                  (cx, cy + s), (cx - s * .22, cy + s * .22), (cx - s, cy), (cx - s * .22, cy - s * .22)],
                 fill=color)


def background(seed_colors=None):
    c1, c2 = seed_colors or random.sample(GARISH, 2)
    bg = gradient(W, H, c1, c2)
    d = ImageDraw.Draw(bg)
    for _ in range(40):
        sparkle(d, random.randint(0, W), random.randint(0, H), random.randint(8, 30),
                random.choice([(255, 255, 255), (255, 255, 150), (255, 200, 255)]))
    return bg


def wordart(text, fnt, fill_top, fill_bot, stroke=10, shadow=(0, 0, 0)):
    """Rainbow-ish gradient text with a fat outline and drop shadow, returned as RGBA."""
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = tmp.multiline_textbbox((0, 0), text, font=fnt, stroke_width=stroke, align="center")
    pad = stroke + 24
    w, h = int(r - l + pad * 2), int(b - t + pad * 2)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    org = (int(pad - l), int(pad - t))
    # shadow
    sh = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sh).multiline_text((org[0] + 10, org[1] + 12), text, font=fnt, fill=255,
                                      stroke_width=stroke, align="center")
    img.paste(Image.new("RGBA", (w, h), shadow + (255,)), (0, 0), sh.filter(ImageFilter.GaussianBlur(4)))
    # outline
    ol = Image.new("L", (w, h), 0)
    ImageDraw.Draw(ol).multiline_text(org, text, font=fnt, fill=255, stroke_width=stroke, align="center")
    img.paste(Image.new("RGBA", (w, h), (0, 0, 0, 255)), (0, 0), ol)
    # gradient fill
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).multiline_text(org, text, font=fnt, fill=255, align="center")
    img.paste(gradient(w, h, fill_top, fill_bot).convert("RGBA"), (0, 0), m)
    return img


def paste_center(base, im, cx, cy, angle=0):
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    base.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


def fit_text(text, path, max_w, start):
    size = start
    while size > 30:
        f = font(path, size)
        l, _, r, _ = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox((0, 0), text, font=f, stroke_width=10)
        if r - l <= max_w:
            return f
        size -= 4
    return font(path, size)


def polaroid(photo_path, max_w=820, max_h=1060):
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    im.thumbnail((max_w, max_h), Image.LANCZOS)
    b, bb = 26, 90
    card = Image.new("RGBA", (im.width + 2 * b, im.height + b + bb), (255, 255, 250, 255))
    card.paste(im, (b, b))
    sh = Image.new("RGBA", (card.width + 80, card.height + 80), (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", card.size, (0, 0, 0, 150)), (50, 55))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    sh.paste(card, (20, 20), card)
    return sh


# ---------- frames ----------
def photo_frame(i, n, row, out):
    bg = background().convert("RGBA")
    d = ImageDraw.Draw(bg)
    # counter
    paste_center(bg, wordart(f"#{i} of {n}", font(F_IMPACT, 110), (255, 255, 255), (255, 230, 0), stroke=8),
                 W / 2, 150, random.uniform(-4, 4))
    # the polaroid, crooked
    pol = polaroid(os.path.join(PHOTOS, row["file"]))
    paste_center(bg, pol, W / 2 + random.randint(-30, 30), 880, random.uniform(-7, 7))
    # caption
    name = row["name"]
    f = fit_text(name, F_COMIC, W - 120, 96)
    paste_center(bg, wordart(name, f, (255, 255, 255), (255, 200, 0), stroke=9), W / 2, 1560, random.uniform(-3, 3))
    dt = row["date"]
    paste_center(bg, wordart(dt.strftime("%A, %B ") + str(dt.day), font(F_COMIC, 62), (0, 255, 255), (255, 0, 200), stroke=7),
                 W / 2, 1690, 0)
    # quip in a starburst, slapped on a random corner
    cx, cy = random.choice([(210, 420), (W - 210, 420), (210, 1360), (W - 210, 1360)])
    burst = Image.new("RGBA", (440, 440), (0, 0, 0, 0))
    starburst(ImageDraw.Draw(burst), 220, 220, 150, 210, 14, (255, 235, 0), (255, 0, 0))
    q = random.choice(QUIPS)
    if len(q) > 10:
        q = q.replace(" ", "\n", 1)
    qf = fit_text(q, F_COMIC, 260, 56)
    ImageDraw.Draw(burst).multiline_text((220, 220), q, font=qf, fill=(255, 0, 90), anchor="mm",
                                         align="center", stroke_width=3, stroke_fill=(255, 255, 255))
    paste_center(bg, burst, cx, cy, random.uniform(-25, 25))
    bg.convert("RGB").save(out)


def card_frame(lines, out, colors=None, big_font=F_COMIC):
    """lines: list of (text, font_path, size, top_color, bottom_color)."""
    bg = background(colors).convert("RGBA")
    d = ImageDraw.Draw(bg)
    for _ in range(6):
        starburst(d, random.randint(0, W), random.randint(0, H), 40, 90, 10,
                  random.choice(GARISH), (255, 255, 255))
    total = len(lines)
    ys = [H * (i + 1) / (total + 1) for i in range(total)]
    for (text, fp, size, c1, c2), y in zip(lines, ys):
        f = fit_text(text, fp, W - 100, size)
        paste_center(bg, wordart(text, f, c1, c2), W / 2, y, random.uniform(-5, 5))
    bg.convert("RGB").save(out)


# ---------- video ----------
def effect_for(kind, dur):
    N = int(round(dur * FPS))
    zp = f"zoompan=d={N}:s={W}x{H}:fps={FPS}"
    cxy = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    effects = {
        "zoomin": f"{zp}:z='1+0.18*on/{N}':{cxy}",
        "zoomout": f"{zp}:z='1.18-0.18*on/{N}':{cxy}",
        "pan": f"{zp}:z=1.15:x='(iw-iw/zoom)*on/{N}':y='ih/2-(ih/zoom/2)'",
        "crash": f"{zp}:z='if(lt(on,{N}*0.35),1.02,1.4)':{cxy}",
        "still": f"{zp}:z=1.0:{cxy}",
    }
    vf = effects[kind]
    extra = random.random()
    if extra < 0.09:
        vf += ",eq=saturation=2.4:contrast=1.25"                     # deep-fried
    return vf


def render_seg(png, dur, kind, out):
    vf = f"scale={W*2}:{H*2}," + effect_for(kind, dur) + ",setsar=1,format=yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", png, "-vf", vf, "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", out], check=True)


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit-to", help="audio file; retime the slideshow to its length")
    ap.add_argument("--year", type=int, default=date.today().year, help="only use photos from this year")
    ap.add_argument("--service", default="DoorDash", help='name in the title, e.g. "Uber Eats"')
    ap.add_argument("--watermark", default="(c) my front door", help="text after the title in the watermark")
    args = ap.parse_args()
    year, service = args.year, args.service
    random.seed(year)

    for d in (FRAMES, SEGS):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)

    rows = []
    with open(os.path.join(ROOT, "photos.tsv")) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if not r["date"].startswith(str(year)):
                continue
            rows.append({"file": f"{r['date']}-{r['id']}.jpg", "name": clean_name(r["restaurant"]),
                         "date": date.fromisoformat(r["date"])})
    rows.sort(key=lambda r: r["date"])
    missing = [r["file"] for r in rows if not os.path.exists(os.path.join(PHOTOS, r["file"]))]
    if missing:
        sys.exit(f"missing photos in photos/: {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}")
    if not rows:
        sys.exit(f"no rows in photos.tsv dated {year}")
    n = len(rows)
    counts = Counter(r["name"] for r in rows)
    months = Counter(r["date"].month for r in rows)
    top = counts.most_common(5)
    busiest_m, busiest_n = months.most_common(1)[0]
    gap = (rows[-1]["date"] - rows[0]["date"]).days / max(n - 1, 1)

    # sequence: (png, base_duration, effect, is_photo)
    seq = []
    def add_card(name, lines, dur=CARD_DUR, colors=None, kind="zoomin"):
        p = os.path.join(FRAMES, name + ".png")
        card_frame(lines, p, colors)
        seq.append((p, dur, kind, False))

    WHITE, GOLD, PINK, CYAN = (255, 255, 255), (255, 215, 0), (255, 0, 170), (0, 240, 255)
    add_card("00_title", [("YOUR", F_IMPACT, 150, WHITE, GOLD),
                          (f"{service.upper()}\nWRAPPED", F_COMIC, 170, CYAN, PINK),
                          (str(year), F_IMPACT, 300, GOLD, (255, 80, 0)),
                          ("a year at the front door", F_PAPYRUS, 80, WHITE, (255, 200, 255))],
             dur=3.6, colors=((120, 0, 255), (255, 0, 170)), kind="crash")
    add_card("01_intro", [("This year...", F_CHALK, 110, WHITE, GOLD),
                          (f"{n} MEALS", F_IMPACT, 230, GOLD, (255, 60, 0)),
                          ("were left outside\nyour door", F_COMIC, 110, CYAN, WHITE),
                          ("let's relive them", F_PAPYRUS, 90, WHITE, PINK)], kind="zoomin")

    kinds = ["zoomin", "zoomout", "pan", "crash", "still"]
    last_month = None
    for i, r in enumerate(rows, 1):
        m = r["date"].month
        if m != last_month:
            add_card(f"m{m:02d}", [(f"~ {calendar.month_name[m].upper()} ~", F_PAPYRUS, 150, WHITE, GOLD),
                                   (f"{months[m]} drop-off{'s' if months[m] != 1 else ''}", F_COMIC, 110, CYAN, PINK)],
                     dur=MONTH_DUR, kind=random.choice(["zoomin", "crash"]))
            last_month = m
        p = os.path.join(FRAMES, f"p{i:03d}.png")
        photo_frame(i, n, r, p)
        seq.append((p, PHOTO_DUR, random.choice(kinds), True))
        print(f"\rframes {i}/{n}", end="", flush=True)
    print()

    medals = ["1st", "2nd", "3rd", "4th", "5th"]
    add_card("90_top", [("YOUR TOP\nRESTAURANTS", F_IMPACT, 150, GOLD, (255, 80, 0))] +
             [(f"{medals[k]}  {name} ({c})", F_COMIC, 80, WHITE, CYAN if k else GOLD) for k, (name, c) in enumerate(top)],
             dur=4.2, kind="zoomout")
    t1, t1c = top[0]
    add_card("91_fav", [("YOUR #1", F_IMPACT, 170, WHITE, GOLD),
                        (t1.upper(), F_COMIC, 170, CYAN, PINK),
                        (f"{t1c} deliveries!!", F_IMPACT, 150, GOLD, (255, 60, 0)),
                        ("they know your door\nbetter than your friends", F_PAPYRUS, 80, WHITE, (255, 200, 255))],
             kind="pan")
    add_card("92_month", [("BUSIEST MONTH", F_IMPACT, 150, WHITE, GOLD),
                          (calendar.month_name[busiest_m].upper(), F_CHALK, 160, CYAN, PINK),
                          (f"{busiest_n} drop-offs", F_COMIC, 120, GOLD, (255, 80, 0)),
                          ("(what happened??)", F_COMIC, 80, WHITE, WHITE)], kind="crash")
    add_card("93_gap", [("ON AVERAGE YOU ORDERED", F_IMPACT, 110, WHITE, GOLD),
                        (f"EVERY {gap:.1f} DAYS", F_COMIC, 150, CYAN, PINK),
                        ("your doormat has never\nbeen more employed", F_PAPYRUS, 80, WHITE, (255, 230, 150))],
             kind="zoomin")
    add_card("94_stats", [("OTHER STATS", F_IMPACT, 160, GOLD, (255, 80, 0)),
                          (f"Unique restaurants: {len(counts)}", F_COMIC, 80, WHITE, CYAN),
                          ("Pants worn at the door: 0", F_COMIC, 80, WHITE, CYAN),
                          ("Times you said 'just this once': " + str(n), F_COMIC, 80, WHITE, CYAN),
                          ("Dishes washed: also 0", F_COMIC, 80, WHITE, CYAN)], kind="pan")
    add_card("99_end", [("THANK YOU", F_IMPACT, 200, WHITE, GOLD),
                        ("for a delicious year", F_PAPYRUS, 100, WHITE, (255, 200, 255)),
                        ("SEE YOU AT\nTHE DOOR", F_COMIC, 160, CYAN, PINK),
                        (f"in {year + 1}", F_IMPACT, 200, GOLD, (255, 60, 0))],
             dur=4.5, colors=((255, 0, 170), (120, 0, 255)), kind="zoomout")

    # optional retime to the music
    if args.fit_to:
        target = probe_duration(args.fit_to)
        base = sum(d for _, d, _, _ in seq) - XFADE * (len(seq) - 1)
        k = (target + XFADE * (len(seq) - 1)) / (base + XFADE * (len(seq) - 1))
        seq = [(p, max(d * k, XFADE + 0.4), kd, ph) for p, d, kd, ph in seq]
        print(f"retimed x{k:.2f} to fit {target:.1f}s")

    segs = []
    for j, (p, d, kd, _) in enumerate(seq):
        out = os.path.join(SEGS, f"{j:03d}.mp4")
        render_seg(p, d, kd, out)
        segs.append((out, d))
        print(f"\rsegments {j+1}/{len(seq)}", end="", flush=True)
    print()

    # watermark (crooked, low-effort)
    wm = os.path.join(FRAMES, "watermark.png")
    wmi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wmt = wordart(f"{service} Wrapped {year} {args.watermark}", font(F_COMIC, 34), WHITE, WHITE, stroke=4)
    paste_center(wmi, wmt, W - wmt.width / 2 - 10, H - 70, 3)
    wmi.save(wm)

    # xfade chain
    inputs, fc = [], []
    for k, (s, _) in enumerate(segs):
        inputs += ["-i", s]
        fc.append(f"[{k}:v]fps={FPS},settb=AVTB,format=yuv420p[v{k}]")
    acc, length = "v0", segs[0][1]
    for k in range(1, len(segs)):
        tr = random.choice(XFADES)
        off = length - XFADE
        fc.append(f"[{acc}][v{k}]xfade=transition={tr}:duration={XFADE}:offset={off:.3f}[x{k}]")
        acc, length = f"x{k}", off + segs[k][1]
    wm_idx = len(segs)
    inputs += ["-i", wm]
    fc.append(f"[{acc}]noise=alls=9:allf=t+u,vignette=PI/5[nz];[nz][{wm_idx}:v]overlay=0:0,format=yuv420p[out]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
                    "-map", "[out]", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-movflags", "+faststart", OUT], check=True)
    print(f"done: {OUT} ({length:.1f}s, {n} photos)")


if __name__ == "__main__":
    main()
