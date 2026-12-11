"""Add one new patent to the picks and build it.

  python3 tools/add.py --num 31128 --granted 1861-01-15 --title "Improvement in Hoisting Apparatus" \\
      --inventor "E. G. Otis" --caption "..." --note "..."
  python3 tools/add.py --remove 31128      take a weekly pick back out (before it is on a day)

--title and --inventor are the words printed on the patent itself. --granted is the date printed on it.
Run it again with the same --num to change the caption, the note or the names.
Add --hand for a hand-built pick, which may joke about the frame's owner and is not tied to its anniversary.
"""
import sys, pathlib, argparse, datetime
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import build

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("num", "granted", "title", "inventor", "caption", "note", "theme", "remove"): ap.add_argument("--" + k)
    ap.add_argument("--hand", action="store_true"); a = ap.parse_args()
    picks = build.load("picks.json", [])
    if a.remove:
        num = a.remove; plan = build.load("plan.json", {})
        if any(v["num"] == num for v in plan.values()): sys.exit(f"{num} is on a day in data/plan.json; put another patent there first")
        if any(p["num"] == num and p.get("by") != "weekly" for p in picks): sys.exit(f"{num} is a hand-built pick; leave it alone")
        build.save("picks.json", [p for p in picks if p["num"] != num])
        ov = build.load("overrides.json", {}); ov.pop(num, None); build.save("overrides.json", ov)
        build.save("batch.json", [r for r in build.load("batch.json", []) if r["num"] != num]); (ROOT / "drawings" / f"{num}.png").unlink(missing_ok=True)
        print("removed", num); return 0
    missing = [k for k in ("num", "granted", "title", "inventor", "caption", "note") if not getattr(a, k)]
    if missing: sys.exit("missing: " + ", ".join("--" + k for k in missing))
    if not a.num.isdigit(): sys.exit("--num is the plain patent number, digits only")
    try: datetime.date.fromisoformat(a.granted)
    except ValueError: sys.exit("--granted is YYYY-MM-DD")
    by = "hand" if a.hand else "weekly"; old = next((p for p in picks if p["num"] == a.num), None)
    if old and (old.get("by", "hand") != by or "granted" not in old): sys.exit(f"{a.num} is already a pick of another kind")
    pick = {"num": a.num, "granted": a.granted, "title": a.title.strip(), "inventor": a.inventor.strip(), "theme": a.theme or ("" if a.hand else "weekly"),
            "caption": a.caption.strip(), "note": a.note.strip(), "by": by, "added": (old or {}).get("added") or datetime.date.today().isoformat()}
    if by == "weekly": pick["date"] = a.granted[5:]
    if old: picks[picks.index(old)] = pick
    else: picks.append(pick)
    build.save("picks.json", picks)
    if old: build.save("batch.json", [r for r in build.load("batch.json", []) if r["num"] != a.num])   # names may have changed: verify again
    return build.main([a.num])

if __name__ == "__main__":
    sys.exit(main())
