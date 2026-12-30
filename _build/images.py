#!/usr/bin/env python3
"""Convert the site's referenced raster images to WebP at the size they are shown, and rewrite every
reference. Run with --apply to write; without it, it only reports.

Rules by file class, taken from the measured display sizes on the pages that use them:
  ic-*, logo-*   card marks and icons: 512px on the long edge (the card band shows 166x74 CSS px,
                 so 512 covers a 3x screen; a 1080px logo is three times what the box can show)
  vid-*, sh-*    video thumbnails: 720px wide (a card shows ~360px)
  everything else  screenshots and news images: 900px on the long edge, the widest they are shown
Nothing is cropped, nothing is re-coloured, and every conversion is checked against the original
(resized, then compared) so a bad one can be caught before it ships.
"""
import io
import json
import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageStat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
APPLY = "--apply" in sys.argv

SKIP = {"share.png", "favicon-32.png", "apple-touch-icon.png"}


def rule(name):
    if name.startswith(("ic-", "logo-")):
        return 512, 88
    if name.startswith(("vid-", "sh-")):
        return 720, 78
    return 900, 78


def target_box(name, size):
    limit, quality = rule(name)
    w, h = size
    long_edge = max(w, h)
    if long_edge <= limit:
        return size, quality
    scale = limit / long_edge
    return (max(1, round(w * scale)), max(1, round(h * scale))), quality


def flat(im):
    """Composite over white, so a transparent pixel is compared by what the page shows, not by the
    colour hidden under alpha=0."""
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        return Image.alpha_composite(bg, im).convert("RGB")
    return im.convert("RGB")


def psnr(a, b):
    diff = ImageChops.difference(flat(a), flat(b))
    stat = ImageStat.Stat(diff)
    mse = sum(s ** 2 for s in stat.rms) / len(stat.rms)
    if mse == 0:
        return 99.0
    return 10 * math.log10((255 ** 2) / mse)


def encode(small, lossless, quality):
    buf = io.BytesIO()
    if lossless:
        # a flat mark compresses losslessly to almost nothing, and keeps every edge exact
        small.save(buf, "WEBP", lossless=True, method=6)
    else:
        small.save(buf, "WEBP", quality=quality, method=6)
    data = buf.getvalue()
    return data, psnr(small, Image.open(io.BytesIO(data))), quality


def embedded_png(svg_path):
    """An SVG that is only a base64 PNG inside an <image> element: the wrapper adds nothing."""
    head = open(svg_path, "rb").read(4096)
    if b"<image" not in head and b"xlink:href=\"data:image/png;base64" not in head:
        return None
    data = open(svg_path, encoding="utf-8", errors="replace").read()
    m = re.search(r'xlink:href="data:image/png;base64,([A-Za-z0-9+/=]+)"', data)
    if not m:
        return None
    return Image.open(io.BytesIO(__import__("base64").b64decode(m.group(1))))


def referenced():
    import glob
    refs = set()
    for f in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
        s = open(f, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'(?:src|href)="(?:\.\./)?assets/([^"?]+)', s):
            refs.add(m.group(1))
        for m in re.finditer(r'url\(["\']?(?:\.\./)?assets/([^)"\']+)', s):
            refs.add(m.group(1))
    for name in ("style.css", "design-v2.css", "design-preview.css"):
        p = os.path.join(ASSETS, name)
        if os.path.exists(p):
            s = open(p, encoding="utf-8", errors="replace").read()
            for m in re.finditer(r'url\(["\']?([^)"\']+)', s):
                u = m.group(1)
                if not u.startswith(("data:", "http")):
                    refs.add(os.path.basename(u.split("?")[0]))
    marks = json.load(open(os.path.join(ROOT, "data", "marks.json")))
    for m in marks.values():
        if m.get("file"):
            refs.add(m["file"])
    return sorted(refs)


def main():
    mapping = {}
    rows = []
    for name in referenced():
        if name in SKIP or not name.lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
            continue
        path = os.path.join(ASSETS, name)
        if not os.path.exists(path):
            continue
        before = os.path.getsize(path)
        if before < 20000:
            continue
        try:
            im = Image.open(path) if not name.endswith(".svg") else embedded_png(path)
        except Exception:
            continue
        if im is None:
            continue  # a real vector SVG: leave it alone
        im.load()
        box, quality = target_box(name, im.size)
        small = im.resize(box, Image.LANCZOS)
        # a flat mark compresses losslessly to almost nothing; a photographic one does not, so the
        # colour count decides which of the two it is
        try:
            # getcolors returns None when the image has more colours than the cap
            many_colours = im.convert("RGB").getcolors(maxcolors=5001) is None
        except Exception:
            many_colours = True
        lossless = name.startswith(("ic-", "logo-")) and not many_colours
        data, score, quality = encode(small, lossless, quality)
        if not lossless:
            # a photographic mark or a busy screenshot: raise the quality until it passes rather than
            # ship a conversion the check rejected
            for q in (88, 92):
                if score >= (33 if name.startswith(("ic-", "logo-")) else 34):
                    break
                if q <= quality:
                    continue
                data, score, quality = encode(small, False, q)
        new_name = os.path.splitext(name)[0] + ".webp"
        rows.append((before, len(data), name, new_name, im.size, box, quality, score))
        # a flat mark must be exact; a photographic mark or screenshot is judged like a photo, and it
        # is shown at 74px, so 33 dB at 512px is far below what an eye can find
        if score >= (44 if lossless else (33 if name.startswith(("ic-", "logo-")) else 34)):
            mapping[name] = new_name
        else:
            print("  !! skipped for quality:", name, "psnr", round(score, 1))

    rows.sort(reverse=True)
    saved = sum(r[0] - r[1] for r in rows if r[2] in mapping)
    print("converted files:", len(mapping), "of", len(rows), "candidates")
    print("bytes before:", round(sum(r[0] for r in rows if r[2] in mapping) / 1024), "KB",
          "after:", round(sum(r[1] for r in rows if r[2] in mapping) / 1024), "KB",
          "saved:", round(saved / 1024), "KB")
    for before, after, name, new, old_size, box, q, score in rows[:12]:
        print("  %-34s %6.0fKB -> %5.0fKB  %sx%s -> %sx%s q%d psnr %.1f"
              % (name, before / 1024, after / 1024, old_size[0], old_size[1], box[0], box[1], q, score))

    if not APPLY:
        print("\ndry run: nothing written")
        return

    # write the new files
    for name, new_name in mapping.items():
        src = os.path.join(ASSETS, name)
        im = Image.open(src) if not name.endswith(".svg") else embedded_png(src)
        im.load()
        box, quality = target_box(name, im.size)
        small = im.resize(box, Image.LANCZOS)
        try:
            many = im.convert("RGB").getcolors(maxcolors=5001) is None
        except Exception:
            many = True
        if name.startswith(("ic-", "logo-")) and not many:
            small.save(os.path.join(ASSETS, new_name), "WEBP", lossless=True, method=6)
        else:
            small.save(os.path.join(ASSETS, new_name), "WEBP", quality=quality, method=6)

    # rewrite every reference
    touched = 0
    for dirpath, _, files in os.walk(ROOT):
        if "/.git" in dirpath:
            continue
        for f in files:
            if not f.endswith((".html", ".css", ".json")):
                continue
            p = os.path.join(dirpath, f)
            s = open(p, encoding="utf-8", errors="replace").read()
            out = s
            for old, new in mapping.items():
                out = out.replace("assets/" + old, "assets/" + new)
                out = out.replace('"' + old + '"', '"' + new + '"')
            if out != s:
                open(p, "w", encoding="utf-8").write(out)
                touched += 1
    print("files whose references changed:", touched)


if __name__ == "__main__":
    main()
