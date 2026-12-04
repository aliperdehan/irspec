#!/usr/bin/env python3
"""irspec palleros -- figures from your copy of the Palleros PDF as 1-bit PNGs.

    irspec palleros page  PDF PAGE... [--out-dir DIR]
    irspec palleros auto  PDF PAGE... [--out-dir DIR]
    irspec palleros crop  PAGE.png NAME x0,y0,x1,y1 [--out-dir DIR]
                          [--rotate DEG] [--angle DEG] [--deskew]
    irspec palleros build MANIFEST.tsv [--out-dir DIR]

Keep the manifest next to the figures so irspec can reproduce the extraction.

===============================================================================
1. WHAT THE PDF IS
===============================================================================
The 868-page scan of Experimental Organic Chemistry uses a flat colour layer
plus a 1-bit JBIG2 soft mask at 360 ppi that holds ALL the ink (text, line
art, spectra). The mask is the thing to extract: no thresholding, no
resampling, nothing from the colour layer. `pdfimages -png -f N -l N` writes
three files per page; the mask is the 1-bit one (`page` picks it by content,
not by file number), white ink on black, which `page` inverts to the usual
black on white and writes as pPAGE.png.

Mask pixels are not square (about 4.81 px/pt across, 4.94 px/pt down), so a
crop is ~2.6 % taller than the printed figure. That does not matter for
anything read off the figure's own axes (irspec digitize convert --palleros calibrates
both axes from the ticks); do not "fix" it by resampling.

Pages printed sideways in the book (Unit 21 NMR, Figs. 21.9-21.12) need a 90
degree turn: `crop ... --rotate -90` (clockwise 90; positive = anticlockwise,
as PIL). Unit 22 pages are portrait.

Known limit: JBIG2 symbol matching is lossy. Some glyphs come out as a
neighbouring glyph or a black block (Fig. 21.11's labels '2814.6', '1675.8'
show as black boxes; '787.6' can look like '767.6'). Numbers read off a figure
must be checked against the trace -- `irspec digitize ... --check` does that for
IR band positions.

===============================================================================
2. COMMANDS
===============================================================================
page   PDF PAGE...   -> OUT/pPAGE.png (whole page, black on white, 1 bit).
                        pdfimages walks the 868-page file on every call
                        (~30 s a page); give all the pages you need at once.
auto   PDF PAGE...   -> `page`, then PROPOSES a box for every caption
                        ('Figure 22.3 ...') found in the PDF's text layer: the
                        figure is the ink between the previous caption (or the
                        running header) and this caption, trimmed to its ink.
                        Prints the boxes and writes OUT/pPAGE_boxes.png (1/3
                        size) with them drawn on. A PROPOSAL, not a result: it
                        cannot tell a figure from a paragraph above it (Fig.
                        22.1 sits under body text) or one panel of three (Fig.
                        22.12a). Look at the _boxes.png and edit the numbers.
crop   PAGE.png NAME BOX -> OUT/Palleros_NAME.png, 1-bit, black on white.
       --rotate DEG      rotate the page first (sideways pages: -90).
       --deskew          level the crop: pick the angle in +-1 degree (0.05
                         steps) at which the row-ink profile is sharpest and
                         print it. Use on NMR spectra whose baseline is tilted
                         on the page (Fig. 22.5: 0.40 degrees; the IR on the
                         same page measures 0.05, so the tilt is in the print
                         of that figure). It re-levels a baseline the book drew
                         tilted -- say so in the report if it matters. IR plots
                         do NOT need it: irspec digitize convert --palleros levels them
                         itself from the x axis line.
       --angle DEG       the same levelling with a fixed angle (anticlockwise,
                         as PIL), for exact reproduction of an earlier
                         --deskew result.
build  MANIFEST.tsv  -> `page` once per page needed, then `crop` per row.
                        Lines:   PDF  /path/to/Palleros.pdf
                                 NAME  PAGE  x0,y0,x1,y1  [ANGLE]
                        '#' comments and blank lines ignored. The manifest is
                        the record: keep it beside the figures and the whole
                        set can be rebuilt.

Boxes are in page-mask pixels (2703 x 3665 for these pages, origin top left).
A rotation is applied to the whole page BEFORE cropping, so a box refers to
the rotated page.

Needs pdfimages (Poppler) to extract pages and pdftotext (Poppler) for auto.
NumPy and Pillow are installed with irspec.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageOps

Image.MAX_IMAGE_PIXELS = None


def page_mask(pdf, page, out_dir):
    """Extract the 1-bit ink mask of one page -> path of black-on-white PNG."""
    if shutil.which("pdfimages") is None:
        sys.exit("pdfimages not found on PATH (poppler-utils)")
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdfimages", "-png", "-f", str(page), "-l", str(page), pdf, os.path.join(d, "p")],
                       check=True)
        best = None
        for f in sorted(os.listdir(d)):
            im = Image.open(os.path.join(d, f)).convert("L")
            a = np.asarray(im)
            if set(np.unique(a[::7, ::7]).tolist()) <= {0, 255} and (best is None or im.size > best.size):
                best = im
        if best is None:
            sys.exit(f"page {page}: no 1-bit image found in the PDF")
        out = ImageOps.invert(best).point(lambda v: 255 if v >= 128 else 0).convert("1")
    path = os.path.join(out_dir, f"p{page}.png")
    out.save(path)
    print(f"page {page}: {out.size[0]}x{out.size[1]} -> {path}")
    return path


def captions(pdf, page, mask_size):
    """[(label, y_top_px, y_bottom_px)] of lines starting 'Figure N.M' in the
    PDF's text layer, scaled to mask pixels."""
    if shutil.which("pdftotext") is None:
        sys.exit("pdftotext not found on PATH (poppler-utils)")
    xml = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-bbox-layout", pdf, "-"],
                         capture_output=True, text=True).stdout
    pw = float(re.search(r'<page width="([\d.]+)"', xml).group(1))
    sc = mask_size[0] / pw
    out = []
    for m in re.finditer(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', xml, re.S):
        words = re.findall(r">([^<]+)</word>", m.group(3))
        if len(words) >= 2 and words[0] == "Figure" and re.match(r"^\d+\.\d+", words[1]):
            out.append((words[1], float(m.group(1)) * sc, float(m.group(2)) * sc))
    return sorted(out, key=lambda c: c[1])


def propose(img, caps):
    ink = np.asarray(img) == 0
    h = ink.shape[0]
    rows = ink.any(1)
    y = 0  # running header: the first ink band at the top of the page
    while y < h and not rows[y]:
        y += 1
    while y < h and rows[y]:
        y += 1
    prev = y + 8
    boxes = []
    for label, top, bot in caps:
        b = int(top) - 4
        ys, xs = np.nonzero(ink[prev:b])
        if len(ys):
            boxes.append((label, int(xs.min()) - 6, prev + int(ys.min()) - 6,
                          int(xs.max()) + 6, prev + int(ys.max()) + 6))
        prev = int(bot) + 4
    return boxes


def cmd_page(a):
    os.makedirs(a.out_dir, exist_ok=True)
    for p in a.pages:
        page_mask(a.pdf, p, a.out_dir)


def cmd_auto(a):
    os.makedirs(a.out_dir, exist_ok=True)
    for p in a.pages:
        img = Image.open(page_mask(a.pdf, p, a.out_dir))
        boxes = propose(img, captions(a.pdf, p, img.size))
        prev = img.convert("RGB")
        d = ImageDraw.Draw(prev)
        for label, x0, y0, x1, y1 in boxes:
            print(f"  Fig. {label:8s} {x0},{y0},{x1},{y1}")
            d.rectangle([x0, y0, x1, y1], outline=(220, 30, 30), width=6)
            d.text((x0 + 12, y0 + 12), label, fill=(220, 30, 30))
        bp = os.path.join(a.out_dir, f"p{p}_boxes.png")
        prev.resize((prev.width // 3, prev.height // 3)).save(bp)
        print(f"  boxes drawn -> {bp}")


def level(img, angle):
    return img.rotate(angle, resample=Image.BICUBIC, fillcolor=255)


def do_crop(page_png, name, box, out_dir, rotate=0.0, deskew=False, angle=0.0):
    img = Image.open(page_png).convert("L")
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor=255)
    x0, y0, x1, y1 = box
    if deskew:
        pad = 150
        big = img.crop((max(x0 - pad, 0), max(y0 - pad, 0), x1 + pad, y1 + pad))
        small = big.resize((big.width // 2, big.height // 2))
        angle = round(float(max((np.var((np.asarray(small.rotate(t, resample=Image.BILINEAR, fillcolor=255))
                                         < 128).sum(1)), t) for t in np.arange(-1.0, 1.001, 0.05))[1]), 2)
        print(f"  deskew angle {angle:+.2f} degrees")
    if angle:
        img = level(img, angle)  # whole page, then crop: no clipped corners
    out = img.crop((x0, y0, x1, y1)).point(lambda v: 255 if v >= 128 else 0).convert("1")
    path = os.path.join(out_dir, f"Palleros_{name}.png")
    out.save(path)
    print(f"  {name}: {out.size[0]}x{out.size[1]} -> {path}")


def cmd_crop(a):
    os.makedirs(a.out_dir, exist_ok=True)
    box = tuple(int(v) for v in a.box.split(","))
    if len(box) != 4:
        sys.exit("BOX must be x0,y0,x1,y1")
    do_crop(a.page_png, a.name, box, a.out_dir, rotate=a.rotate or 0.0, deskew=a.deskew, angle=a.angle or 0.0)


def cmd_build(a):
    os.makedirs(a.out_dir, exist_ok=True)
    rows, pdf = [], None
    with open(a.manifest, encoding="utf-8") as f:
        for line in f:
            r = line.split("#")[0].split()
            if not r:
                continue
            if r[0] == "PDF":
                pdf = os.path.expanduser(" ".join(r[1:]))
            else:
                rows.append(r)
    if not pdf:
        sys.exit("manifest needs a line:  PDF  /path/to/Palleros.pdf")
    paths = {}
    for p in sorted({int(r[1]) for r in rows}):
        existing = os.path.join(a.out_dir, f"p{p}.png")
        paths[p] = existing if os.path.exists(existing) else page_mask(pdf, p, a.out_dir)
    for r in rows:
        do_crop(paths[int(r[1])], r[0], tuple(int(v) for v in r[2].split(",")), a.out_dir,
                angle=float(r[3]) if len(r) > 3 else 0.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nm, fn in (("page", cmd_page), ("auto", cmd_auto)):
        p = sub.add_parser(nm)
        p.add_argument("pdf")
        p.add_argument("pages", nargs="+", type=int)
        p.add_argument("--out-dir", default=".")
        p.set_defaults(func=fn)
    p = sub.add_parser("crop")
    p.add_argument("page_png")
    p.add_argument("name", help="e.g. Fig22-3_IR_methyl-trans-cinnamate (written as Palleros_NAME.png)")
    p.add_argument("box", help="x0,y0,x1,y1 in page pixels")
    p.add_argument("--rotate", type=float, help="rotate the page first, degrees anticlockwise (sideways: -90)")
    p.add_argument("--angle", type=float, help="fixed levelling rotation, degrees anticlockwise")
    p.add_argument("--deskew", action="store_true", help="pick the levelling angle automatically")
    p.add_argument("--out-dir", default=".")
    p.set_defaults(func=cmd_crop)
    p = sub.add_parser("build")
    p.add_argument("manifest")
    p.add_argument("--out-dir", default=".")
    p.set_defaults(func=cmd_build)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
