"""Render one 800x480 Patent of the Day screen to a 4-gray PNG."""
import sys, json, html, re, pathlib, base64, subprocess
from playwright.sync_api import sync_playwright
from PIL import Image

LOOK = 1   # raise this number when the layout changes, so every day is rendered again
CHROME = "/usr/bin/google-chrome"
FONT = "TeX Gyre Schola"

CSS = """
*{box-sizing:border-box}
html,body{margin:0;background:#fff}
.screen{width:800px;height:480px;padding:14px 22px 16px;font-family:'TeX Gyre Schola',serif;color:#000;display:flex;flex-direction:column;overflow:hidden}
header{display:flex;justify-content:space-between;align-items:baseline;font-size:13px;font-weight:bold;letter-spacing:.2em;border-bottom:2px solid #000;padding-bottom:5px}
main{flex:1;display:flex;gap:20px;min-height:0;padding-top:8px}
figure{margin:0;width:340px;display:flex;flex-direction:column;align-items:center;justify-content:center;border-right:1px solid #000;padding-right:18px}
figure svg{max-width:100%;max-height:100%;display:block}
figure img{display:block}
figcaption{font-size:10.5px;letter-spacing:.08em;margin-top:4px;white-space:nowrap}
.text{flex:1;display:flex;flex-direction:column;min-width:0}
.kicker{font-size:13px;letter-spacing:.18em;font-weight:bold;margin-top:6px}
h1{font-size:TITLE_PXpx;line-height:1.1;text-transform:uppercase;margin:7px 0 10px;font-weight:bold}
.meta{font-size:12.5px;letter-spacing:.09em;border-top:1px solid #000;border-bottom:1px solid #000;padding:5px 0 4px;text-transform:uppercase}
.body{font-size:BODY_PXpx;line-height:1.25;margin:11px 0 0}
.body b{font-weight:bold}
.note{margin-top:auto;border-top:3px double #000;padding-top:7px;font-size:16.5px;font-style:italic;line-height:1.22}
.note b{display:block;font-style:normal;font-size:11.5px;letter-spacing:.2em;margin-bottom:3px}
"""
LEAD = re.compile(r"^(\d+\.|[A-Z][A-Za-z ]{2,14}:)\s+(.*)$", re.S)

def _para(t):
    m = LEAD.match(t); e = html.escape
    return f'<p class="body"><b>{e(m.group(1))}</b> {e(m.group(2))}</p>' if m else f'<p class="body">{e(t)}</p>'

def build_html(d, drawing):
    e = html.escape
    if drawing.lstrip().startswith("<svg"):
        fig = drawing
    else:
        b64 = base64.b64encode(pathlib.Path(drawing).read_bytes()).decode()
        fig = f'<img src="data:image/png;base64,{b64}">'
    cap = f'<figcaption>{e(d["fig_credit"])}</figcaption>' if d.get("fig_credit") else ""
    note = f'<p class="note"><b>EXAMINER&#8217;S NOTE</b>{e(d["note"])}</p>' if d.get("note") else ""
    css = CSS.replace("TITLE_PX", str(d.get("title_px", 27))).replace("BODY_PX", str(d.get("body_px", 18)))
    body = "".join(_para(t) for t in d["body"])
    return f"""<!doctype html><meta charset="utf-8"><style>{css}</style>
<div class="screen"><header><span>PATENT OF THE DAY</span><span>{e(d["date_label"])}</span></header>
<main><figure>{fig}{cap}</figure><section class="text">
<div class="kicker">{e(d["kicker"])}</div><h1>{e(d["title"])}</h1><div class="meta">{e(d["meta"])}</div>
{body}{note}</section></main></div>"""

def quantize4(src, dst):
    im = Image.open(src).convert("L")
    lut = [0 if v < 43 else 85 if v < 128 else 170 if v < 213 else 255 for v in range(256)]
    im.point(lut).save(dst, optimize=True)

class Renderer:
    def __enter__(self):
        have = subprocess.run(["fc-match", "-f", "%{family}", FONT], capture_output=True, text=True).stdout
        if FONT not in have: raise RuntimeError(f"font {FONT!r} is not installed (fc-match gave {have!r}); screens would not match")
        self.pw = sync_playwright().start()
        exe = {"executable_path": CHROME} if pathlib.Path(CHROME).exists() else {}
        self.b = self.pw.chromium.launch(**exe, args=["--no-sandbox", "--disable-background-networking", "--disable-component-update", "--no-first-run"])
        self.pg = self.b.new_page(viewport={"width": 800, "height": 480}, device_scale_factor=1); return self
    def __exit__(self, *a):
        self.b.close(); self.pw.stop()
    def render(self, d, drawing, out_png):
        out_png = pathlib.Path(out_png); raw = out_png.with_suffix(".raw.png")
        self.pg.set_content(build_html(d, drawing)); self.pg.wait_for_timeout(120)
        # more than 0 means it does not fit: the text overflows, or the caption comes within 10px of the note
        over = self.pg.evaluate("""(()=>{const t=document.querySelector('.text'),b=[...document.querySelectorAll('.body')].pop(),n=document.querySelector('.note');
            const gap=(b&&n)?n.getBoundingClientRect().top-b.getBoundingClientRect().bottom:99; return Math.max(t.scrollHeight-t.clientHeight,10-gap)})()""")
        self.pg.screenshot(path=str(raw)); quantize4(raw, out_png); raw.unlink(); return over

if __name__ == "__main__":
    d = json.load(open(sys.argv[1])); drawing = sys.argv[2]
    if drawing.endswith(".svg"): drawing = open(drawing).read()
    with Renderer() as r: print("text overflow px:", r.render(d, drawing, sys.argv[3]))
