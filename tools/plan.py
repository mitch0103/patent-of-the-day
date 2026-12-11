"""Which patent shows on which day of the year. data/plan.json holds all 366 days.

  python3 tools/plan.py refill             hand-built patents: grant anniversaries, then rotation on every day the weekly run has not filled
  python3 tools/plan.py week [YYYY-MM-DD]  the 7 dates this week's run should fill: 7 to 13 days after the given day (default today, US Eastern)
  python3 tools/plan.py assign MM-DD NUM   put a newly added weekly patent on its grant anniversary
"""
import sys, json, pathlib, datetime, random
from zoneinfo import ZoneInfo
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; DATA = ROOT / "data"
BASE_YEAR = 2026
# When two hand-built patents share a grant date, this one takes the date in BASE_YEAR and they alternate after that.
PREFER = {"12-28": "3999756", "05-22": "6469", "06-17": "430388", "08-22": "5443036", "10-18": "2485039"}
# A hand-built patent shown every year on a fixed day that is not its anniversary. The weekly run leaves these days alone.
SPECIAL = {"12-24": "5523741"}
# Rotation days at the turn of the year, chosen by hand. The weekly run replaces them when it next comes around.
OPENING = {"12-27": "5443036", "12-29": "6469", "12-30": "468258", "01-03": "1426824", "01-06": "430388", "01-07": "2741146", "01-08": "2485039", "01-09": "3287649"}

def days():
    out = []; day = datetime.date(2028, 1, 1)
    while day.year == 2028: out.append(day.strftime("%m-%d")); day += datetime.timedelta(days=1)
    return out

def load_batch(): return {r["num"]: r for r in json.loads((DATA / "batch.json").read_text()) if r.get("ok")}

def load_plan():
    p = DATA / "plan.json"
    return json.loads(p.read_text()) if p.exists() else {}

def save_plan(plan): (DATA / "plan.json").write_text(json.dumps({d: plan[d] for d in days() if d in plan}, indent=1) + "\n")

def hand(batch): return [r for r in batch.values() if r.get("by", "hand") == "hand"]

def on_date(batch):
    """Hand-built patents by grant anniversary, the preferred one first."""
    out = {}
    for r in sorted(hand(batch), key=lambda r: r["num"]): out.setdefault(r["mmdd"], []).append(r["num"])
    for d, nums in out.items(): nums.sort(key=lambda n: (PREFER.get(d) != n, n))
    return out

def refill(plan, batch):
    """Anniversaries for hand-built patents, then rotation through them on every day the weekly run has not filled."""
    ds = days(); by = {r["num"]: r for r in hand(batch)}; idx = {d: i for i, d in enumerate(ds)}
    order = sorted(by.values(), key=lambda r: r["num"]); random.Random(7).shuffle(order)
    pinned = {d: nums[0] for d, nums in on_date(batch).items()}
    last = {r["num"]: -999 - i for i, r in enumerate(order)}; new = {}
    for i, d in enumerate(ds):
        if SPECIAL.get(d) in by: n = SPECIAL[d]; kind = "special"
        elif d in pinned: n = pinned[d]; kind = "keeper"
        elif plan.get(d, {}).get("kind") == "weekly" and plan[d]["num"] in batch: new[d] = plan[d]; continue
        elif OPENING.get(d) in by: n = OPENING[d]; kind = "filler"
        else:
            def soon(num):   # not in the week before its own anniversary
                j = idx[by[num]["mmdd"]]; return pinned.get(by[num]["mmdd"]) == num and 0 < (j - i) % 366 <= 8
            n = [n for n in sorted(last, key=lambda n: last[n]) if not soon(n)][0]; kind = "filler"
        new[d] = {"num": n, "kind": kind}; last[n] = i
    return new

def week(plan, batch, today):
    """Rotate hand-built patents that share a date, and list the dates that need a new patent."""
    keep = on_date(batch); need = []
    for k in range(7, 14):
        day = today + datetime.timedelta(days=k); d = day.strftime("%m-%d"); label = day.strftime("%a %b %d %Y")
        if SPECIAL.get(d) in batch:
            n = SPECIAL[d]; plan[d] = {"num": n, "kind": "special"}
            print(f"{d}  {label}  fixed day: {batch[n]['number_label']} {batch[n]['title']}. Nothing to add.")
        elif d in keep:
            n = keep[d][(day.year - BASE_YEAR) % len(keep[d])]; plan[d] = {"num": n, "kind": "keeper"}
            print(f"{d}  {label}  hand-built: {batch[n]['number_label']} {batch[n]['title']}. Nothing to add.")
        else:
            cur = plan.get(d, {}); need.append(d)
            print(f"{d}  {label}  NEEDS a new patent granted on {day.strftime('%B')} {day.day} of any year before 1980 (showing now: {cur.get('kind')} {cur.get('num')})")
    return need

def assign(plan, batch, d, num):
    r = batch.get(num)
    if r is None: sys.exit(f"{num} has no verified record: run tools/build.py {num}")
    if r.get("by") != "weekly": sys.exit(f"{num} is a hand-built patent; only weekly picks are assigned by hand")
    if r["mmdd"] != d: sys.exit(f"{num} was granted on {r['mmdd']}, not {d}")
    if d in on_date(batch) or d in SPECIAL: sys.exit(f"{d} belongs to a hand-built patent")
    plan[d] = {"num": num, "kind": "weekly"}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""; batch = load_batch(); plan = load_plan()
    if cmd == "refill":
        plan = refill(plan, batch); save_plan(plan)
        kinds = [v["kind"] for v in plan.values()]; print("days", len(plan), {k: kinds.count(k) for k in sorted(set(kinds))})
    elif cmd == "week":
        today = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.datetime.now(ZoneInfo("America/New_York")).date()
        print(f"Run date {today}. Dates to fill:"); need = week(plan, batch, today); save_plan(plan)
        print(f"{len(need)} dates need a new patent: {' '.join(need)}")
    elif cmd == "assign" and len(sys.argv) == 4:
        assign(plan, batch, sys.argv[2], sys.argv[3]); save_plan(plan); print(f"{sys.argv[2]} now shows {sys.argv[3]}")
    else: sys.exit(__doc__)
