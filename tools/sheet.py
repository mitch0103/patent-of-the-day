"""Read what a patent prints about itself (number, grant date, names) from the USPTO's PDF, by OCR.

  python3 tools/sheet.py 617592          show what was read from the headings of the first pages
  python3 tools/sheet.py 617592 --text   print the patent's own description and claims, to write a caption from
"""
import re, sys, json, datetime, difflib, collections, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fetch, drawing
MONTH = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
DATE = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]{0,6}\.?\s*,?\s*(\d{1,2})\s*[,.]?\s*(1[789]\d\d)\b", re.I)

def first_numbers():
    """Year -> first utility patent number granted that year (the USPTO's table)."""
    return {int(y): n for y, n in json.loads((HERE.parent / "data" / "years.json").read_text())["first_utility"].items()}

def year_by_number(num):
    """The year a utility patent number belongs to, or None beyond the table."""
    first = first_numbers(); n = int(num); years = [y for y in first if first[y] <= n]
    return None if not years or max(years) == max(first) else max(years)

def top_text(pdf, page, share=0.30):
    """OCR of the top of one page, where the heading is printed."""
    out = fetch.CACHE / "ocr" / f"{pathlib.Path(pdf).stem}-p{page}.txt"
    if out.exists(): return out.read_text()
    import pytesseract
    im = drawing.page_image(pdf, page); text = pytesseract.image_to_string(im.crop((0, 0, im.width, int(im.height * share))), config="--psm 6")
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(text); return text

def grant_dates(text):
    """Dates on a page top that can be a grant date: a Tuesday, and not introduced by the word 'filed'."""
    out = []
    for m in DATE.finditer(text):
        if "filed" in text[max(0, m.start() - 28):m.start()].lower(): continue
        try: d = datetime.date(int(m.group(3)), MONTH[m.group(1).lower()[:3]], int(m.group(2)))
        except ValueError: continue
        if d.weekday() == 1: out.append(d.isoformat())
    return out

def read(num, pages=3):
    """What the first pages say: votes for the grant date, and how many pages print the patent number."""
    pdf = fetch.pdf(num); n = drawing.pdf_pages(pdf); votes = collections.Counter(); tops = []; number_pages = 0
    for page in range(1, min(n, pages) + 1):
        t = top_text(pdf, page); tops.append(t); ds = grant_dates(t)
        if ds: votes[ds[0]] += 1
        if num.isdigit() and re.search(rf"(?<!\d){int(num)}(?!\d)", re.sub(r"(?<=\d)[,.](?=\d{3})", "", t)): number_pages += 1
    return {"pages": n, "votes": dict(votes), "number_pages": number_pages, "text": "\n".join(tops)}

def granted(info, strict=True):
    """The grant date the pages agree on. Strict wants two pages saying the same date and no tie."""
    ranked = collections.Counter(info["votes"]).most_common()
    if not ranked: return None
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]: return None
    return ranked[0][0] if ranked[0][1] >= (2 if strict else 1) else None

def has_word(text, word, cut=0.8):
    """True when the word is printed in the text, allowing for a misread letter or two."""
    w = word.lower(); toks = set(re.findall(r"[a-z]{3,}", text.lower()))
    return w in toks or bool(difflib.get_close_matches(w, toks, n=1, cutoff=cut))

def surnames(inventor):
    out = []
    for person in re.split(r"\s+and\s+|,\s*|;\s*", inventor):
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z'\-]+", person) if w.lower().strip(".") not in ("jr", "sr", "ii", "iii", "et", "al")]
        if words: out.append(words[-1])
    return out

def full_text(num, limit=7000):
    """OCR of the text pages (the description and claims), in reading order."""
    import pytesseract
    pdf = fetch.pdf(num); out = []
    for page in range(1, min(drawing.pdf_pages(pdf), 12) + 1):
        im = drawing.page_image(pdf, page)
        if drawing.text_score(im)[0] < 0.72: continue   # a drawing sheet
        out.append(f"[page {page}]\n" + pytesseract.image_to_string(im, config="--psm 1"))
        if sum(map(len, out)) > limit: break
    return "\n".join(out)[:limit]

if __name__ == "__main__":
    if "--text" in sys.argv: print(full_text(sys.argv[1])); sys.exit(0)
    info = read(sys.argv[1]); print("pages", info["pages"], "| date votes", info["votes"], "| pages printing the number", info["number_pages"], "| granted", granted(info))
    print("by its number this patent belongs to", year_by_number(sys.argv[1]))
    print(re.sub(r"[ \t]+", " ", info["text"])[:1200])
