# Patent of the Day

One real U.S. patent a day, laid out as an 800x480 four-gray screen for an e-paper frame.

- `screens/MM-DD.png` is the screen for each calendar day.
- `days/MM-DD.json` says which patent that day shows.
- `data/patents.json` lists every patent in rotation, with the page and crop used.
- `data/candidates.py` is the list of picks and their captions.
- `tools/` holds the scripts that build everything.

Number, title, inventor and grant date come from the Google Patents record for each patent. The drawing comes from the USPTO's PDF of the same patent. The captions and examiner's notes are written for this frame and are not part of any patent.

To rebuild: `python3 tools/build.py`, then `python3 tools/make_site.py`. Needs Python with Pillow, NumPy, SciPy and Playwright, plus Chrome, poppler-utils and the TeX Gyre Schola font.
