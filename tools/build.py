"""Verify and crop picks. Prints one line per patent it processes.

  python3 tools/build.py              build every pick that has no verified record yet
  python3 tools/build.py 6469 8080    build these again (after changing a crop in data/overrides.json)

A new pick is verified against the USPTO's own copy of the patent: the number and the grant date are read
off the document by OCR and two pages must agree; the title and the inventor's surname must be printed on it.
"""
import sys, json, re, pathlib, datetime
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import fetch, drawing, sheet
from PIL import ImageDraw
DATA = ROOT / "data"; DRAW = ROOT / "drawings"
MON = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]

def load(name, default):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default

def save(name, obj): (DATA / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")

def commas(num): return f"{int(num):,}" if num.isdigit() else num

def drawing_page(pdf, year, o):
    """The page to draw from: the override, else the first page that is a drawing sheet and not text."""
    if o.get("page"): return o["page"]
    start = 2 if year >= 1971 else 1
    for p in range(start, min(drawing.pdf_pages(pdf), start + 3) + 1):
        if drawing.text_score(drawing.page_image(pdf, p))[0] < 0.72: return p
    return start

def crop_box(im, o):
    if "frac" in o: box = (o["frac"][0] * im.width, o["frac"][1] * im.height, o["frac"][2] * im.width, o["frac"][3] * im.height)
    elif "box" in o: box = tuple(o["box"])
    elif o.get("mode") == "all": box = drawing.all_ink_box(im, skip_top=o.get("skip_top", 0.09))
    else: box = drawing.main_figure_box(im, skip_top=o.get("skip_top", 0.09))
    if "sub" in o:
        x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; a, b, c, d = o["sub"]
        box = (int(x0 + a * w), int(y0 + b * h), int(x0 + c * w), int(y0 + d * h))
    return tuple(int(v) for v in box)

def draw(num, year, o):
    """Crop the figure and save drawings/NUM.png. Returns the fields that describe the crop."""
    pdf = fetch.pdf(num); page = drawing_page(pdf, year, o); im = drawing.page_image(pdf, page)
    if "erase" in o:   # white out neighbouring figures: boxes as fractions of the page
        im = im.copy(); pen = ImageDraw.Draw(im); pw, ph = im.size
        for ex0, ey0, ex1, ey1 in o["erase"]: pen.rectangle([int(ex0 * pw), int(ey0 * ph), int(ex1 * pw), int(ey1 * ph)], fill="white")
    box = crop_box(im, o); DRAW.mkdir(exist_ok=True)
    size, f, k = drawing.prepare(im, box, DRAW / f"{num}.png", rotate=o.get("rotate", 0), gamma=o.get("gamma", 2.0), thicken=o.get("thicken"), speck=o.get("speck", 14))
    return {"drawing": f"drawings/{num}.png", "page": page, "pages": drawing.pdf_pages(pdf), "box": list(box), "scale": f, "img": list(size)}

def verify(p):
    """Check a new pick against the document itself. Returns (problems, grant date)."""
    num = p["num"]; why = []
    for k in ("granted", "title", "inventor", "caption", "note"):
        if not p.get(k): why.append(f"pick has no {k}")
    if why: return why, None
    info = sheet.read(num); issued = sheet.granted(info); sandwiched = False
    if issued is None:
        # Fewer than two pages gave a date. Patents are numbered in the order granted, so if a patent just below this
        # number and one just above it both print the pick's date, this one was granted that day too.
        def near(step):
            for k in (1, 2, 3):
                try: d = sheet.granted(sheet.read(str(int(num) + step * k)), strict=False)
                except Exception: d = None
                if d: return d
        if near(-1) == p["granted"] == near(1): issued = p["granted"]; sandwiched = True
    if info["number_pages"] < 1 and not sandwiched: why.append("the patent number could not be read on the first pages")
    if issued is None: why.append(f"the pages do not agree on one grant date: {info['votes']}")
    elif issued != p["granted"]: why.append(f"OCR of the document reads {issued}, the pick says {p['granted']}. Look at the heading again, enlarged; do not change the pick just to match")
    if datetime.date.fromisoformat(p["granted"]).weekday() != 1: why.append(f"{p['granted']} is not a Tuesday, and patents are granted on Tuesdays")
    by_number = sheet.year_by_number(num)
    if by_number != int(p["granted"][:4]): why.append(f"patent numbers this high were granted in {by_number}, not {p['granted'][:4]}")
    words = re.findall(r"[A-Za-z]{4,}", p["title"]); seen = [w for w in words if sheet.has_word(info["text"], w)]
    if words and len(seen) * 2 < len(words): why.append(f"most title words are not printed on the document: {[w for w in words if w not in seen]}")
    names = sheet.surnames(p["inventor"])
    if not any(sheet.has_word(info["text"], s) for s in names): why.append(f"no inventor surname of {names} is printed on the document")
    if p.get("by") == "weekly":
        if p.get("date") != p["granted"][5:]: why.append(f"granted {p['granted']}, which is not {p.get('date')}")
        if p["granted"] >= "1980": why.append("weekly picks must be granted before 1980")
    return why, issued

def process(p, old, overrides):
    num = p["num"]; o = overrides.get(num, {})
    if old and old.get("ok"):   # verified before: only the drawing is made again
        r = dict(old); r.update(draw(num, r["year"], o)); return r
    why, issued = verify(p)
    if why: return {"num": num, "ok": False, "why": "; ".join(why)}
    y, m, d = (int(x) for x in issued.split("-"))
    r = {"num": num, "ok": True, "by": p.get("by", "hand"), "title": p["title"], "issued": issued, "inventor_line": p["inventor"],
         "checked": "uspto document", "theme": p.get("theme", ""), "body": p["caption"], "note": p["note"],
         "granted_label": f"{MON[m-1]} {d}, {y}", "mmdd": f"{m:02d}-{d:02d}", "year": y, "number_label": commas(num)}
    r.update(draw(num, y, o)); return r

def main(argv):
    picks = load("picks.json", []); overrides = load("overrides.json", {})
    done = {r["num"]: r for r in load("batch.json", [])}; only = set(argv)
    unknown = only - {p["num"] for p in picks}
    if unknown: sys.exit(f"not in data/picks.json: {sorted(unknown)}")
    out = []; failed = 0
    for p in picks:
        old = done.get(p["num"]); fresh = bool(old and old.get("ok") and (ROOT / old["drawing"]).exists())
        if (only and p["num"] not in only) or (not only and fresh):
            if old:
                if old.get("ok"): old.update(theme=p.get("theme", ""), body=p["caption"], note=p["note"], by=p.get("by", "hand"))
                out.append(old)
            continue
        try: r = process(p, old, overrides)
        except Exception as e: r = {"num": p["num"], "ok": False, "why": f"{type(e).__name__}: {str(e)[:140]}"}
        out.append(r); failed += not r["ok"]
        print(("OK  " if r["ok"] else "FAIL"), r["num"].rjust(8), (f'{r["issued"]} p{r["page"]}/{r["pages"]} x{r["scale"]} {r["img"]} {r["inventor_line"][:34]:34} | {r["title"][:44]}' if r["ok"] else r["why"]))
    save("batch.json", out)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
