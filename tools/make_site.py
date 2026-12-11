"""Lay out the year and render every day's screen into screens/ and days/."""
import sys, json, html, pathlib, datetime, random
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; WORK = ROOT / "work"
sys.path.insert(0, str(HERE))
from render import Renderer
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
BASE = "https://mitch0103.github.io/patent-of-the-day"   # change if the repo moves to another account
# When two patents share a grant date, this one gets the anniversary.
ALL_PAGE = """<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Patent of the Day: every patent</title>
<style>body{margin:0;padding:16px;background:#e9e6df;font-family:Georgia,serif;color:#333}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr));gap:18px;max-width:1700px;margin:auto}
figure{margin:0}img{width:100%;height:auto;background:#fff;box-shadow:0 1px 8px rgba(0,0,0,.2);display:block}figcaption{font-size:13px;padding:6px 2px}</style>
<main>
CARDS
</main>
"""
PREFER = {"12-28": "3999756", "05-22": "6469", "06-17": "430388", "08-22": "5443036", "10-18": "2485039"}

def screen(r, mmdd):
    m, d = int(mmdd[:2]), int(mmdd[3:]); otd = (r["mmdd"] == mmdd)
    return {"date_label": f"{MONTHS[m-1]} {d}", "kicker": f"ON THIS DAY IN {r['year']}" if otd else f"GRANTED {r['granted_label'].upper()}",
            "title": r["title"].rstrip(". "), "meta": f"U.S. Patent No. {r['number_label']} · {r['inventor_line']}",
            "body": [r["body"]], "note": r["note"]}

def render_fit(R, d, drawing, out):
    """Shrink the title, then the body, until nothing overflows. Returns the sizes used, or None."""
    for tp, bp in ((27, 18), (24, 18), (24, 17), (21, 17), (21, 16), (19, 16), (19, 15)):
        d["title_px"], d["body_px"] = tp, bp
        if R.render(d, drawing, out) <= 0: return tp, bp
    return None

def schedule(batch):
    """Each patent takes its own grant anniversary; every other day is filled in turn."""
    days = []; day = datetime.date(2028, 1, 1)
    while day.year == 2028: days.append(day.strftime("%m-%d")); day += datetime.timedelta(days=1)
    by = {r["num"]: r for r in batch}
    order = sorted(batch, key=lambda r: r["num"]); random.Random(7).shuffle(order)
    pinned = {d: n for d, n in PREFER.items() if n in by and by[n]["mmdd"] == d}
    for r in order: pinned.setdefault(r["mmdd"], r["num"])
    last = {r["num"]: -999 - i for i, r in enumerate(order)}; plan = {}
    idx = {d: i for i, d in enumerate(days)}
    for i, d in enumerate(days):
        if d in pinned: n = pinned[d]
        else:
            def soon(num):  # don't show a patent in the week before its own anniversary
                j = idx[by[num]["mmdd"]]; return pinned.get(by[num]["mmdd"]) == num and 0 < (j - i) % 366 <= 8
            n = [n for n in sorted(last, key=lambda n: last[n]) if not soon(n)][0]
        plan[d] = n; last[n] = i
    return plan

if __name__ == "__main__":
    batch = [r for r in json.loads((WORK / "batch.json").read_text()) if r["ok"]]
    mode = sys.argv[1] if len(sys.argv) > 1 else "site"
    if mode == "qa":   # one screen per patent, on its own anniversary, into work/qa
        (WORK / "qa").mkdir(exist_ok=True)
        with Renderer() as R:
            for r in batch:
                fit = render_fit(R, screen(r, r["mmdd"]), str(ROOT / r["drawing"]), WORK / "qa" / f"{r['num']}.png")
                if fit != (27, 18): print(r["num"], "fit", fit)
    else:
        (ROOT / "screens").mkdir(exist_ok=True); (ROOT / "days").mkdir(exist_ok=True)
        plan = schedule(batch); by = {r["num"]: r for r in batch}; bad = 0
        with Renderer() as R:
            for d, n in plan.items():
                r = by[n]
                if render_fit(R, screen(r, d), str(ROOT / r["drawing"]), ROOT / "screens" / f"{d}.png") is None: bad += 1
                (ROOT / "days" / f"{d}.json").write_text(json.dumps({"date": d, "image": f"{BASE}/screens/{d}.png", "number": r["number_label"],
                    "title": r["title"].rstrip(". "), "inventor": r["inventor_line"], "granted": r["granted_label"], "on_this_day": r["mmdd"] == d}, indent=1) + "\n")
        (ROOT / "data" / "patents.json").write_text(json.dumps([{"number": r["number_label"], "title": r["title"].rstrip(". "), "inventor": r["inventor_line"],
            "granted": r["issued"], "theme": r["theme"], "caption": r["body"], "note": r["note"], "pdf_page": r["page"], "crop_box": r["box"]} for r in batch], indent=1) + "\n")
        counts = {}
        for n in plan.values(): counts[n] = counts.get(n, 0) + 1
        # all.html: one screen per patent, for reading through the whole set
        show = {}
        for d, n in plan.items():
            if by[n]["mmdd"] == d or n not in show: show[n] = d
        cards = "\n".join(f'<figure><img loading="lazy" width="800" height="480" src="screens/{d}.png" alt="{html.escape(by[n]["title"])}">'
                          f'<figcaption>No. {by[n]["number_label"]} \u00b7 on screen {counts[n]} days a year</figcaption></figure>' for n, d in sorted(show.items(), key=lambda kv: kv[1]))
        (ROOT / "all.html").write_text(ALL_PAGE.replace("CARDS", cards))
        print("days", len(plan), "patents", len(counts), "shows each", min(counts.values()), "to", max(counts.values()),
              "on-this-day", sum(1 for d, n in plan.items() if by[n]["mmdd"] == d), "overflow", bad)
