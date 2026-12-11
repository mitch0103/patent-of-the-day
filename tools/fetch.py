"""Fetch a US patent's record and drawing sheets from Google Patents, with a local cache."""
import re, json, time, html, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]; CACHE = ROOT / "cache"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

def _get(url, dest):
    dest = pathlib.Path(dest)
    if dest.exists() and dest.stat().st_size > 500: return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["curl", "-sS", "-L", "-A", UA, "--max-time", "60", "-o", str(dest), "-w", "%{http_code}", url], capture_output=True, text=True)
    if r.stdout.strip() != "200":
        dest.unlink(missing_ok=True); raise RuntimeError(f"HTTP {r.stdout.strip()} for {url}")
    time.sleep(1.2); return dest

def record(pub):
    """pub like 'US3005282' or 'USD1089460S1'. Returns dict of verified fields from the record."""
    h = _get(f"https://patents.google.com/patent/{pub}/en", CACHE / f"{pub}.html").read_text(encoding="utf-8", errors="replace")
    def meta(name, scheme=None):
        pat = rf'<meta name="{name}" content="([^"]*)"' + (rf' scheme="{scheme}"' if scheme else "")
        return [html.unescape(x).strip() for x in re.findall(pat, h)]
    num = meta("citation_patent_number")
    claims = re.search(r'<section itemprop="claims".*?</section>', h, re.S)
    ctext = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", claims.group(0)))).strip() if claims else ""
    return {"pub": pub, "number_raw": num[0] if num else "", "title": (meta("DC.title") or [""])[0],
            "issued": (meta("DC.date", "issue") or [""])[0], "filed": (meta("DC.date", "dateSubmitted") or [""])[0],
            "inventors": meta("DC.contributor", "inventor"), "assignees": meta("DC.contributor", "assignee"),
            "images": re.findall(r'<meta itemprop="full" content="([^"]+)"', h), "claims_text": ctext[:1500]}

def sheets(pub, limit=8):
    rec = record(pub); out = []
    for i, u in enumerate(rec["images"][:limit]):
        ext = u.rsplit(".", 1)[-1].lower()
        out.append(str(_get(u, CACHE / pub / f"{i:02d}.{ext}")))
    return rec, out

if __name__ == "__main__":
    rec, files = sheets(sys.argv[1])
    rec["images"] = len(rec["images"]); print(json.dumps(rec, indent=1)[:1200]); print(len(files), "sheets cached")
