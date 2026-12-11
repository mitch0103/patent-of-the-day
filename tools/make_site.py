"""Render the screens whose content changed, and rebuild the day index and the gallery page.

  python3 tools/make_site.py          render only the days that changed
  python3 tools/make_site.py --all    render every day again
"""
import sys, json, html, hashlib, pathlib
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import plan as planner
from render import Renderer, LOOK
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
BASE = "https://mitch0103.github.io/patent-of-the-day"   # change if the repo moves to another account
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

def signature(fields, drawing):
    """Changes only when what the screen shows changes, so an unchanged day is never rendered again."""
    h = hashlib.sha1(json.dumps(fields, sort_keys=True).encode()); h.update(pathlib.Path(drawing).read_bytes()); h.update(f"look{LOOK}".encode())
    return h.hexdigest()[:16]

def day_record(d, r, sig):
    return {"date": d, "image": f"{BASE}/screens/{d}.png", "number": r["number_label"], "title": r["title"].rstrip(". "),
            "inventor": r["inventor_line"], "granted": r["granted_label"], "on_this_day": r["mmdd"] == d, "sig": sig}

def main(argv):
    batch = planner.load_batch(); plan = planner.load_plan(); force = "--all" in argv
    if set(plan) != set(planner.days()): sys.exit("data/plan.json does not cover the year: run tools/plan.py refill")
    (ROOT / "screens").mkdir(exist_ok=True); (ROOT / "days").mkdir(exist_ok=True)
    todo = []
    for d in planner.days():
        r = batch[plan[d]["num"]]; rec = day_record(d, r, signature(screen(r, d), ROOT / r["drawing"]))
        jp = ROOT / "days" / f"{d}.json"; old = json.loads(jp.read_text()) if jp.exists() else {}
        if force or old != rec or not (ROOT / "screens" / f"{d}.png").exists(): todo.append((d, r, rec))
    bad = []
    if todo:
        with Renderer() as R:
            for d, r, rec in todo:
                if render_fit(R, screen(r, d), str(ROOT / r["drawing"]), ROOT / "screens" / f"{d}.png") is None: bad.append(d); continue
                (ROOT / "days" / f"{d}.json").write_text(json.dumps(rec, indent=1) + "\n")
    (ROOT / "data" / "patents.json").write_text(json.dumps([{"number": r["number_label"], "title": r["title"].rstrip(". "), "inventor": r["inventor_line"],
        "granted": r["issued"], "added": r.get("by", "hand"), "theme": r["theme"], "caption": r["body"], "note": r["note"], "pdf_page": r["page"], "crop_box": r["box"]}
        for r in batch.values()], indent=1, ensure_ascii=False) + "\n")
    counts = {}; show = {}
    for d in planner.days():
        n = plan[d]["num"]; counts[n] = counts.get(n, 0) + 1
        if batch[n]["mmdd"] == d or n not in show: show[n] = d
    cards = "\n".join(f'<figure><img loading="lazy" width="800" height="480" src="screens/{d}.png" alt="{html.escape(batch[n]["title"])}">'
                      f'<figcaption>No. {batch[n]["number_label"]} · on screen {counts[n]} day{"s" if counts[n] != 1 else ""} a year</figcaption></figure>' for n, d in sorted(show.items(), key=lambda kv: kv[1]))
    (ROOT / "all.html").write_text(ALL_PAGE.replace("CARDS", cards))
    print("days", len(plan), "| patents on screen", len(counts), "| rendered", len(todo) - len(bad), "| on-this-day", sum(1 for d in plan if batch[plan[d]["num"]]["mmdd"] == d), "| overflow", bad)
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
