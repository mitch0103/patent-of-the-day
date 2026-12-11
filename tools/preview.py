"""Look at a pick before it goes on the site.

  python3 tools/preview.py NUM            work/preview/NUM.png: the screen as it will show on its grant anniversary
  python3 tools/preview.py NUM --page     work/preview/NUM-page.png: the drawing sheet with a grid and the current crop in green
  python3 tools/preview.py NUM --page 3   the same for PDF page 3
  python3 tools/preview.py NUM --head     work/preview/NUM-head.png: the heading of page 1, enlarged, to read the number, date, name and title
  python3 tools/preview.py NUM --head 3   the same for PDF page 3
"""
import sys, json, pathlib
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import build, drawing, fetch
from PIL import Image, ImageDraw
OUT = ROOT / "work" / "preview"

def page_view(num, page):
    batch = {r["num"]: r for r in build.load("batch.json", [])}; o = build.load("overrides.json", {}).get(num, {}); r = batch.get(num, {})
    pdf = fetch.pdf(num); n = drawing.pdf_pages(pdf)
    page = page or o.get("page") or r.get("page") or 1
    im = drawing.page_image(pdf, page); W, H = im.size
    t = im.resize((1000, round(1000 * H / W)), Image.LANCZOS).convert("RGB"); pen = ImageDraw.Draw(t)
    for i in range(1, 20):
        x = round(i * 0.05 * t.width); y = round(i * 0.05 * t.height)
        pen.line([(x, 0), (x, t.height)], fill=(255, 170, 170) if i % 2 else (225, 60, 60)); pen.line([(0, y), (t.width, y)], fill=(170, 170, 255) if i % 2 else (60, 60, 225))
        if i % 2 == 0: pen.text((x + 3, 3), f".{i * 5:02d}"[:3], fill=(200, 0, 0)); pen.text((3, y + 3), f".{i * 5:02d}"[:3], fill=(0, 0, 200))
    if r.get("ok") and r.get("page") == page and not o.get("rotate"):
        s = t.width / W; pen.rectangle([v * s for v in r["box"]], outline=(0, 150, 0), width=3)
    OUT.mkdir(parents=True, exist_ok=True); out = OUT / f"{num}-page.png"; t.save(out)
    print(f"{out}  (page {page} of {n}; red numbers are fractions across, blue are fractions down)")

def head_view(num, page):
    pdf = fetch.pdf(num); im = drawing.page_image(pdf, page or 1)
    t = im.crop((0, 0, im.width, int(im.height * 0.24))); t = t.resize((1600, round(1600 * t.height / t.width)), Image.LANCZOS)
    OUT.mkdir(parents=True, exist_ok=True); out = OUT / f"{num}-head.png"; t.save(out); print(out)

def screen_view(num):
    import make_site
    from render import Renderer
    batch = {r["num"]: r for r in build.load("batch.json", []) if r.get("ok")}
    if num not in batch: sys.exit(f"{num} has no verified record: run tools/build.py {num}")
    r = batch[num]; OUT.mkdir(parents=True, exist_ok=True); out = OUT / f"{num}.png"
    with Renderer() as R: fit = make_site.render_fit(R, make_site.screen(r, r["mmdd"]), str(ROOT / r["drawing"]), out)
    print(f"{out}  " + (f"(title {fit[0]}px, text {fit[1]}px; 27 and 18 are full size)" if fit else "TEXT DOES NOT FIT: shorten the caption or the note"))
    return fit

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args: sys.exit(__doc__)
    if "--page" in args:
        i = args.index("--page"); page_view(args[0], int(args[i + 1]) if len(args) > i + 1 else None)
    elif "--head" in args:
        i = args.index("--head"); head_view(args[0], int(args[i + 1]) if len(args) > i + 1 else None)
    else: sys.exit(0 if screen_view(args[0]) else 1)
