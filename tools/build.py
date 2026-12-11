"""Fetch, verify, crop and render the batch. Prints one compact line per patent."""
import sys, json, re, pathlib, subprocess, time, datetime, random
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / "data"))
import fetch, drawing
from PIL import ImageDraw
DISPLAY = json.loads((ROOT / "data" / "display.json").read_text())
WORK = ROOT / "work"; WORK.mkdir(exist_ok=True)
MON = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]

def uspto_pdf(num):
    key = num if not num.isdigit() else num.zfill(7)
    dest = fetch.CACHE / "pdf" / f"{key}.pdf"
    return fetch._get(f"https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/{key}", dest)

def nice_name(n):
    n = re.sub(r"\s+", " ", n).strip()
    return n.title() if n.isupper() else n

def inventors_line(names):
    names = [nice_name(n) for n in names]
    if not names: return ""
    if len(names) == 1: return names[0]
    if len(names) == 2: return f"{names[0]} and {names[1]}"
    return f"{names[0]} et al."

def commas(num): return f"{int(num):,}" if num.isdigit() else num

def process(c, overrides):
    num, kws, year, theme, body, note = c
    rec = fetch.record("US" + num)
    title = re.sub(r"\s+", " ", rec["title"]).strip(); issued = rec["issued"]
    disp = DISPLAY.get(num, {})
    raw_html = (fetch.CACHE / f"US{num}.html").read_text(encoding="utf-8", errors="replace").lower()
    if "title" in disp and not rec["inventors"] and all(w.lower() in raw_html for w in disp["title"].split("-")): title = disp["title"]
    ok_kw = any(k in title.lower() for k in kws); ok_year = issued.startswith(str(year))
    ok_num = num in rec["number_raw"].replace(",", "")
    if not (ok_kw and ok_year and ok_num):
        return {"num": num, "ok": False, "why": f"kw={ok_kw} year={ok_year} num={ok_num} title={title[:50]!r} issued={issued}"}
    pdf = uspto_pdf(num); o = overrides.get(num, {})
    npages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    page = o.get("page")
    if page is None:
        start = 2 if year >= 1971 else 1; page = start
        for p in range(start, min(npages, start + 3) + 1):
            if drawing.text_score(drawing.page_image(pdf, p))[0] < 0.72: page = p; break
    im = drawing.page_image(pdf, page)
    if "erase" in o:   # white out neighbouring figures: boxes as fractions of the page
        im = im.copy(); pen = ImageDraw.Draw(im); pw, ph = im.size
        for ex0, ey0, ex1, ey1 in o["erase"]: pen.rectangle([int(ex0 * pw), int(ey0 * ph), int(ex1 * pw), int(ey1 * ph)], fill="white")
    box = tuple(o["box"]) if "box" in o else (drawing.all_ink_box(im, skip_top=o.get("skip_top", 0.09)) if o.get("mode") == "all" else drawing.main_figure_box(im, skip_top=o.get("skip_top", 0.09)))
    if "sub" in o:
        x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; a, b, c2, d2 = o["sub"]
        box = (int(x0 + a * w), int(y0 + b * h), int(x0 + c2 * w), int(y0 + d2 * h))
    png = WORK / f"{num}.png"
    size, f, k = drawing.prepare(im, box, png, rotate=o.get("rotate", 0), gamma=o.get("gamma", 2.0), thicken=o.get("thicken"))
    y, m, d = (int(x) for x in issued.split("-"))
    return {"num": num, "ok": True, "title": title, "issued": issued, "inventors": [nice_name(n) for n in rec["inventors"]],
            "inventor_line": disp.get("inventor") or inventors_line(rec["inventors"]),
            "surnames_in_record": all(t.lower().strip(".") in raw_html for t in re.findall(r"[A-Z][a-z]{3,}", disp.get("inventor", ""))), "theme": theme, "body": body, "note": note, "drawing": f"work/{num}.png",
            "page": page, "pages": npages, "box": [int(v) for v in box], "scale": f, "img": list(size),
            "granted_label": f"{MON[m-1]} {d}, {y}", "mmdd": f"{m:02d}-{d:02d}", "year": y, "number_label": commas(num)}

if __name__ == "__main__":
    from candidates import C
    ov_path = ROOT / "data" / "overrides.json"
    overrides = json.loads(ov_path.read_text()) if ov_path.exists() else {}
    only = set(sys.argv[1:]); out = []
    for c in C:
        if only and c[0] not in only: continue
        try: r = process(c, overrides)
        except Exception as e: r = {"num": c[0], "ok": False, "why": f"error {type(e).__name__}: {str(e)[:80]}"}
        out.append(r)
        print(("OK  " if r["ok"] else "FAIL"), r["num"].rjust(8), (f'{r["issued"]} p{r["page"]}/{r["pages"]} x{r["scale"]} {r["img"]} {r["inventor_line"][:30]:30} names_ok={r["surnames_in_record"]} | {r["title"][:44]}' if r["ok"] else r["why"]))
    prev = {r["num"]: r for r in json.loads((WORK / "batch.json").read_text())} if (WORK / "batch.json").exists() and only else {}
    for r in out: prev[r["num"]] = r
    (WORK / "batch.json").write_text(json.dumps(list(prev.values()) if only else out, indent=1))
