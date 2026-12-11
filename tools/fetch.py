"""Download a patent's PDF from the USPTO, with a local cache."""
import time, pathlib, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[1]; CACHE = ROOT / "cache"
UA = "patent-of-the-day (+https://github.com/mitch0103/patent-of-the-day)"

def get(url, dest):
    dest = pathlib.Path(dest)
    if dest.exists() and dest.stat().st_size > 500: return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in (1, 2):   # one more try after a pause, for a dropped connection
        r = subprocess.run(["curl", "-sS", "-L", "-A", UA, "--max-time", "90", "-o", str(dest), "-w", "%{http_code}", url], capture_output=True, text=True)
        time.sleep(1.2)
        if r.stdout.strip() == "200" and dest.exists() and dest.read_bytes()[:4] == b"%PDF": return dest
        dest.unlink(missing_ok=True)
        if attempt == 1: time.sleep(8)
    raise RuntimeError(f"HTTP {r.stdout.strip() or 'no answer'} for {url}")

def pdf(num):
    """The USPTO's PDF of a U.S. patent: plain digits for a utility patent, D1234567 for a design patent."""
    key = num.zfill(7) if num.isdigit() else num
    return get(f"https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/{key}", CACHE / "pdf" / f"{key}.pdf")
