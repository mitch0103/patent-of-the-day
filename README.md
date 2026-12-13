# Patent of the Day

One real U.S. patent a day, laid out as an 800x480 four-gray screen for an e-paper frame.

- `screens/MM-DD.png` is the screen for each calendar day.
- `days/MM-DD.json` says which patent that day shows.
- `data/picks.json` is the list of patents with their captions. `data/plan.json` says which one is on which day.
- `drawings/` holds the cropped figure for each patent.
- `fonts/` holds the typeface the frame uses when it draws text itself.
- `pins/` holds small marker files the frame fetches on four holidays whose date moves from year to year.
- `tools/` holds the scripts that build everything. `WEEKLY.md` describes the weekly run that adds new patents.

The first 30 patents were checked against their Google Patents records. Every patent added since is checked against the USPTO's own copy of the document: the number and grant date are read off its pages, and must agree with the USPTO's table of patent numbers by year. The captions and examiner's notes are written for this frame and are not part of any patent.

To rebuild after a change: `python3 tools/build.py`, `python3 tools/make_site.py`, then `python3 tools/check.py`. `python3 tools/doctor.py` says whether a machine has what the tools need: Python with Pillow, NumPy, SciPy, Playwright and pytesseract, plus Chrome, poppler-utils, tesseract and the TeX Gyre Schola font.
