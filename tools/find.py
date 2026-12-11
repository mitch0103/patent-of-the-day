"""Find real patents granted on a calendar date, using only the USPTO's own copies.

  python3 tools/find.py 01-17                 choose a year and show a sample of that day's patents
  python3 tools/find.py 01-17 --year 1899     use this year
  python3 tools/find.py 01-17 --year 1899 --sample 12 --seed 2    a bigger or a different sample

Patents are numbered in the order they are granted, and since 1848 they have been granted on Tuesdays,
so each Tuesday owns one unbroken run of numbers. This homes in on that run by reading the printed date
on a few patents, then samples the run. It writes work/find/MM-DD-YYYY.png, one first page per patent.
"""
import sys, json, re, random, datetime, pathlib, argparse
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; DATA = ROOT / "data"
sys.path.insert(0, str(HERE))
import fetch, drawing, sheet
from PIL import Image, ImageDraw

def years_for(mmdd):
    m, d = int(mmdd[:2]), int(mmdd[3:]); out = []
    for y in range(1850, 1980):
        try:
            if datetime.date(y, m, d).weekday() == 1: out.append(y)
        except ValueError: pass
    return out

def printed_date(n):
    """The grant date printed on patent n, or None when it cannot be read."""
    try: return sheet.granted(sheet.read(str(n), pages=3), strict=False)
    except Exception: return None

def probe(mid, lo, hi, known):
    """The readable patent nearest to mid, strictly between lo and hi."""
    for off in range(6):
        for n in sorted({mid + off, mid - off}):
            if lo < n < hi:
                d = printed_date(n)
                if d and known[lo] <= d <= known[hi]: known[n] = d; return n, d
    return None

def home_in(target, known):
    """A patent number granted on the target date, with the nearest known numbers below and above it."""
    o = lambda s: datetime.date.fromisoformat(s).toordinal()
    lo = max(n for n, d in known.items() if d < target); hi = min(n for n, d in known.items() if d > target)
    hit = next((n for n, d in known.items() if d == target), None); steps = 0
    while hit is None:
        if hi - lo <= 1 or steps > 40: return None
        guess = lo + round((hi - lo) * (o(target) - o(known[lo])) / max(o(known[hi]) - o(known[lo]), 1))
        mid = (lo + hi) // 2 if steps % 3 == 2 else min(max(guess, lo + 1), hi - 1)
        p = probe(mid, lo, hi, known) or probe((lo + hi) // 2, lo, hi, known); steps += 1
        if p is None: return None
        n, d = p
        if d < target: lo = n
        elif d > target: hi = n
        else: hit = n
    return hit, lo, hi

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("date", help="MM-DD"); ap.add_argument("--year", type=int); ap.add_argument("--sample", type=int, default=8); ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    if not re.fullmatch(r"\d\d-\d\d", a.date): sys.exit("date must be MM-DD")
    years = years_for(a.date)
    if not years: sys.exit(f"{a.date} never fell on a Tuesday between 1850 and 1979")
    print(f"{a.date} was a patent Tuesday in: {' '.join(map(str, years))}")
    rng = random.Random(f"{a.date}-{a.seed}")
    year = a.year or rng.choice([y for y in years if 1870 <= y <= 1940] or years)   # the years with the best drawings
    if year not in years: sys.exit(f"{a.date} was not a Tuesday in {year}")
    target = f"{year}-{a.date}"; issues_path = DATA / "issues.json"
    issues = json.loads(issues_path.read_text()) if issues_path.exists() else {}
    known = {int(r["num"]): r["issued"] for r in json.loads((DATA / "batch.json").read_text()) if r.get("ok") and r["num"].isdigit()}
    for day, nums in issues.items():
        for n in nums: known[n] = day
    for y, n in sheet.first_numbers().items(): known.setdefault(n, f"{y}-01-01")   # the year's first patent: on or after January 1
    found = home_in(target, known)
    if found is None: sys.exit(f"could not find the patents of {target}; try another year with --year")
    hit, lo, hi = found
    o = lambda s: datetime.date.fromisoformat(s).toordinal()
    per_week = (hi - lo) / max((o(known[hi]) - o(known[lo])) / 7, 1); reach = int(min(max(per_week * 0.45, 12), 400))
    have = {p["num"] for p in json.loads((DATA / "picks.json").read_text())}
    offsets = [k for k in range(-reach, reach + 1) if k]; rng.shuffle(offsets); same_day = [hit]; kept = []
    for k in [0] + offsets[: a.sample * 3]:
        if len(kept) >= a.sample: break
        n = hit + k
        if n <= 0 or (k and printed_date(n) != target): continue
        same_day.append(n)
        if str(n) not in have: kept.append(n)
    issues[target] = sorted({min(same_day), max(same_day)}); issues_path.write_text(json.dumps(dict(sorted(issues.items())), indent=1) + "\n")
    print(f"Granted {target}, near U.S. Patent {hit:,} (about {int(per_week)} patents that week). Sample:")
    cols = 4; w = 440; cells = []
    for n in kept:
        pdf = fetch.pdf(str(n)); im = drawing.page_image(pdf, 1); t = im.resize((w, round(w * im.height / im.width)), Image.LANCZOS).convert("RGB")
        ImageDraw.Draw(t).rectangle([0, 0, 150, 26], fill="white"); ImageDraw.Draw(t).text((6, 6), f"No. {n}", fill=(200, 0, 0)); cells.append(t)
        head = " ".join(re.sub(r"[^A-Za-z0-9.,&' -]", " ", sheet.top_text(pdf, 1)).split())
        print(f"{n:>8}  {drawing.pdf_pages(pdf):>2} pages  {head[:110]}")
    if cells:
        h = max(c.height for c in cells); rows = (len(cells) + cols - 1) // cols; page = Image.new("RGB", (cols * w, rows * h), "white")
        for i, c in enumerate(cells): page.paste(c, ((i % cols) * w, (i // cols) * h))
        out = ROOT / "work" / "find" / f"{a.date}-{year}.png"; out.parent.mkdir(parents=True, exist_ok=True); page.save(out)
        print(f"First pages, left to right in the order above: {out}")

if __name__ == "__main__":
    main()
