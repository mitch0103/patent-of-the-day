"""Check that this machine can build the site. Exit code 0 means yes."""
import sys, shutil, subprocess, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
bad = []

def check(name, ok, hint=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok or not hint else f"  ->  {hint}"))
    if not ok: bad.append(name)

for mod in ("PIL", "numpy", "scipy", "playwright", "pytesseract"):
    try: __import__(mod); ok = True
    except Exception: ok = False
    check(f"python module {mod}", ok, "pip install pillow numpy scipy playwright pytesseract")
for exe in ("pdftoppm", "pdfinfo", "curl", "fc-match", "git", "tesseract"): check(f"program {exe}", shutil.which(exe) is not None)
try:
    import render
    fam = subprocess.run(["fc-match", "-f", "%{family}", render.FONT], capture_output=True, text=True).stdout
    check(f"font {render.FONT}", render.FONT in fam, "the fonts-texgyre package provides it")
    with render.Renderer() as R: w = R.pg.evaluate("1+1")
    check("Chrome starts", w == 2)
except Exception as e: check("Chrome starts", False, f"{type(e).__name__}: {str(e)[:120]}")
try:
    import pytesseract; pytesseract.get_tesseract_version(); ok = True
except Exception: ok = False
check("OCR (tesseract and pytesseract)", ok)
try:
    import fetch, sheet
    (fetch.CACHE / "pdf" / "0006469.pdf").unlink(missing_ok=True)
    info = sheet.read("6469"); check("can download from the USPTO (image-ppubs.uspto.gov)", True)
    check("reads a known patent correctly (No. 6,469, granted 1849-05-22)", sheet.granted(info) == "1849-05-22" and info["number_pages"] >= 2, str(info["votes"]))
except Exception as e: check("can download from the USPTO (image-ppubs.uspto.gov)", False, f"{type(e).__name__}: {str(e)[:120]}")
print("READY" if not bad else f"NOT READY: {len(bad)} problem(s). Publish nothing.")
sys.exit(1 if bad else 0)
