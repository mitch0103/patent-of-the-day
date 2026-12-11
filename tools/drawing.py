"""Turn one page of a USPTO patent PDF into a cropped, e-ink-ready drawing."""
import re, subprocess, pathlib
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = pathlib.Path(__file__).resolve().parents[1]; CACHE = ROOT / "cache"

def pdf_pages(pdf):
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))

def page_image(pdf, page, dpi=72):
    out = CACHE / "pages" / f"{pathlib.Path(pdf).stem}-p{page}-{dpi}"
    png = out.with_suffix(".png")
    if not png.exists():
        png.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-f", str(page), "-l", str(page), "-singlefile", str(pdf), str(out)], check=True)
    return Image.open(png).convert("L")

def text_score(im):
    """Share of ink sitting in character-sized blobs. High = text page, low = drawing sheet."""
    small = im.resize((im.width // 4, im.height // 4), Image.BILINEAR)
    ink = np.asarray(small) < 160
    lab, n = ndimage.label(ink)
    if n == 0: return 1.0, 0
    sl = ndimage.find_objects(lab)
    hs = np.array([s[0].stop - s[0].start for s in sl]); ws = np.array([s[1].stop - s[1].start for s in sl])
    sizes = ndimage.sum(ink, lab, range(1, n + 1))
    charlike = (hs < small.height * 0.012) & (ws < small.width * 0.03)
    return float(sizes[charlike].sum() / max(sizes.sum(), 1)), int(n)

def all_ink_box(im, pad=0.015, skip_top=0.07, skip_bottom=0.02):
    """Bounding box of everything drawn below the header strip."""
    W, H = im.size; a = np.asarray(im) < 190
    a[: int(H * skip_top), :] = False; a[int(H * (1 - skip_bottom)):, :] = False
    ys, xs = np.where(a); px, py = int(W * pad), int(H * pad)
    return (max(0, int(xs.min()) - px), max(0, int(ys.min()) - py), min(W, int(xs.max()) + px), min(H, int(ys.max()) + py))

def main_figure_box(im, pad=0.025, skip_top=0.07, merge=0.03):
    """Bounding box of the largest connected drawing on the sheet, ignoring the header strip."""
    W, H = im.size; s = 8
    small = np.asarray(im.resize((W // s, H // s), Image.BILINEAR)) < 190
    small[: int(small.shape[0] * skip_top), :] = False
    r = max(2, int(small.shape[1] * merge))
    lab, n = ndimage.label(ndimage.binary_dilation(small, iterations=r))
    if n == 0: return (0, 0, W, H)
    areas = ndimage.sum(small, lab, range(1, n + 1)); k = int(np.argmax(areas)) + 1
    ys, xs = np.where((lab == k) & small)
    px, py = int(W * pad), int(H * pad)
    return (max(0, int(xs.min()) * s - px), max(0, int(ys.min()) * s - py), min(W, (int(xs.max()) + 1) * s + px), min(H, (int(ys.max()) + 1) * s + py))

def despeckle(im, min_area=14):
    """Drop isolated specks left by old scans."""
    a = np.asarray(im); ink = a < 170
    lab, n = ndimage.label(ink, structure=np.ones((3, 3)))
    if n == 0: return im
    sizes = ndimage.sum(ink, lab, range(1, n + 1))
    keep = np.concatenate([[False], sizes >= min_area])
    out = a.copy(); out[ink & ~keep[lab]] = 255
    return Image.fromarray(out)

def prepare(im, box, out_png, max_w=322, max_h=410, rotate=0, thicken=None, gamma=1.6, speck=14):
    crop = im.crop(box)
    if speck: crop = despeckle(crop, speck)
    if rotate: crop = crop.rotate(rotate, expand=True, fillcolor=255)
    f = max(crop.width / max_w, crop.height / max_h)
    k = thicken if thicken is not None else (1 if f < 2.2 else 3 if f < 5 else 5)
    if k > 1: crop = crop.filter(ImageFilter.MinFilter(k))
    size = (max(1, round(crop.width / f)), max(1, round(crop.height / f)))
    small = crop.resize(size, Image.LANCZOS)
    lut = [round(255 * (v / 255) ** gamma) for v in range(256)]
    small.point(lut).save(out_png); return size, round(f, 2), k
