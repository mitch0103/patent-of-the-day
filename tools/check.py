"""Check everything before publishing. Exit code 0 means it is safe to publish.

  python3 tools/check.py            the whole site
  python3 tools/check.py --weekly   also: a weekly run may only have added patents and changed the days it was asked to fill
"""
import sys, json, re, pathlib, datetime, subprocess
from zoneinfo import ZoneInfo
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; DATA = ROOT / "data"
sys.path.insert(0, str(HERE))
import plan as planner, make_site, sheet
from PIL import Image
bad = []

def need(ok, msg):
    if not ok: bad.append(msg)
    return ok

def load(name): return json.loads((DATA / name).read_text())

picks = load("picks.json"); records = {r["num"]: r for r in load("batch.json")}; plan = planner.load_plan(); days = planner.days()
nums = [p["num"] for p in picks]
need(len(nums) == len(set(nums)), "a patent is listed twice in data/picks.json")
need(set(records) == set(nums), f"picks and verified records differ: {sorted(set(records) ^ set(nums))}")
for p in picks:
    num = p["num"]; r = records.get(num, {}); by = p.get("by", "hand")
    if not need(r.get("ok"), f"{num}: not verified ({r.get('why', 'no record')})"): continue
    f = ROOT / r["drawing"]
    if need(f.exists(), f"{num}: drawing file is missing"):
        im = Image.open(f); need(im.width <= 322 and im.height <= 410 and min(im.size) >= 60, f"{num}: drawing is {im.size}, outside 322 x 410")
    need(r.get("by", "hand") == by and r["body"] == p["caption"] and r["note"] == p["note"], f"{num}: record is out of date, run tools/build.py")
    need(datetime.date.fromisoformat(r["issued"]).weekday() == 1, f"{num}: {r['issued']} is not a Tuesday")
    if int(r["issued"][:4]) <= 1984 and num.isdigit(): need(sheet.year_by_number(num) == int(r["issued"][:4]), f"{num}: number and grant year disagree")
    if by == "weekly":
        need(r.get("checked") == "uspto document", f"{num}: weekly pick was not verified against the USPTO document")
        need(r["issued"] == p.get("granted") and r["mmdd"] == p.get("date"), f"{num}: grant date fields disagree")
        need(r["issued"] < "1980", f"{num}: weekly picks must be granted before 1980")
        need(40 <= len(p["caption"]) <= 260, f"{num}: caption is {len(p['caption'])} characters, wanted 40 to 260")
        need(10 <= len(p["note"]) <= 120, f"{num}: note is {len(p['note'])} characters, wanted 10 to 120")
        text = p["caption"] + " " + p["note"]
        need(not re.search(r"\b(owner|this frame)\b", text, re.I), f"{num}: weekly picks do not mention the frame or its owner")
        need(not re.search(r"https?:|www\.|@|[<>{}\[\]\\]", text), f"{num}: caption or note has a link or stray markup")
need(set(plan) == set(days), "data/plan.json does not cover exactly the 366 days")
on_date = planner.on_date(records) if all(r.get("ok") for r in records.values()) else {}
for d in days:
    e = plan.get(d)
    if e is None: continue
    r = records.get(e["num"], {})
    if not need(r.get("ok"), f"{d}: shows {e['num']}, which is not verified"): continue
    kind = e.get("kind"); need(kind in ("keeper", "filler", "weekly", "special"), f"{d}: unknown kind {kind}")
    if planner.SPECIAL.get(d) in records: need(kind == "special" and e["num"] == planner.SPECIAL[d], f"{d}: is a fixed day for {planner.SPECIAL[d]}")
    need((kind == "weekly") == (r.get("by") == "weekly"), f"{d}: kind {kind} does not fit a {r.get('by')} pick")
    if kind in ("keeper", "weekly"): need(r["mmdd"] == d, f"{d}: {e['num']} was granted on {r['mmdd']}")
    if d in on_date and d not in planner.SPECIAL: need(kind == "keeper", f"{d}: belongs to a hand-built patent")
    png = ROOT / "screens" / f"{d}.png"; jp = ROOT / "days" / f"{d}.json"
    if not need(png.exists() and jp.exists(), f"{d}: screen or day file is missing"): continue
    im = Image.open(png)
    need(im.size == (800, 480) and im.mode == "L" and {v for v, c in enumerate(im.histogram()) if c} <= {0, 85, 170, 255}, f"{d}: screen is not an 800 x 480 four-gray image")
    want = make_site.day_record(d, r, make_site.signature(make_site.screen(r, d), ROOT / r["drawing"]))
    need(json.loads(jp.read_text()) == want, f"{d}: screen is out of date, run tools/make_site.py")
extra = sorted({p.stem for p in (ROOT / "screens").glob("*")} ^ set(days)) + sorted({p.stem for p in (ROOT / "days").glob("*")} ^ set(days))
need(not extra, f"unexpected or missing files in screens/ or days/: {extra[:6]}")
gallery = (ROOT / "all.html").read_text() if (ROOT / "all.html").exists() else ""
srcs = re.findall(r'src="(screens/[0-9-]+\.png)"', gallery)
need(len(srcs) == len({e["num"] for e in plan.values()}) and all((ROOT / s).exists() for s in srcs), "all.html is out of date, run tools/make_site.py")

if "--weekly" in sys.argv:
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout
    changed = [(l[:2], l[3:].strip().strip('"')) for l in git("status", "--porcelain").splitlines()]
    allowed = re.compile(r"^(data/(picks|batch|plan|issues|overrides|patents)\.json|drawings/\d+\.png|screens/\d\d-\d\d\.png|days/\d\d-\d\d\.json|all\.html)$")
    for st, path in changed:
        need(allowed.match(path), f"a weekly run must not change {path}")
        need("D" not in st, f"a weekly run must not delete {path}")
    need(len([1 for st, p in changed if p.startswith("screens/")]) <= 8, "a weekly run changes at most 8 screens")
    try: before = {p["num"]: p for p in json.loads(git("show", "HEAD:data/picks.json"))}; old_plan = json.loads(git("show", "HEAD:data/plan.json"))
    except Exception: before = None; need(False, "cannot read the last published picks and plan from git")
    if before is not None:
        now = {p["num"]: p for p in picks}
        need(all(now.get(n) == p for n, p in before.items()), "a weekly run must not change or remove picks that are already published")
        need(all(p.get("by") == "weekly" for n, p in now.items() if n not in before), "a weekly run adds weekly picks only")
        need(len([n for n in now if n not in before]) <= 7, "a weekly run adds at most 7 patents")
        today = datetime.datetime.now(ZoneInfo("America/New_York")).date()
        window = {(today - datetime.timedelta(days=back) + datetime.timedelta(days=k)).strftime("%m-%d") for back in (0, 1) for k in range(7, 14)}
        moved = [d for d in days if plan.get(d) != old_plan.get(d)]
        need(set(moved) <= window, f"a weekly run only changes days 7 to 13 days ahead; it changed {sorted(set(moved) - window)}")

if bad:
    print(f"NOT SAFE TO PUBLISH: {len(bad)} problem(s)")
    for b in bad[:40]: print("  -", b)
    sys.exit(1)
kinds = [e["kind"] for e in plan.values()]
print(f"OK: 366 days, {len({e['num'] for e in plan.values()})} patents on screen ({sum(1 for p in picks if p.get('by', 'hand') == 'hand')} hand-built, {sum(1 for p in picks if p.get('by') == 'weekly')} weekly), "
      f"{kinds.count('keeper') + kinds.count('weekly')} days are true anniversaries")
