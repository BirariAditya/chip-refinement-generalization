"""Render the slide deck (deck.json + slides/*.html) to a PDF and a speaker-notes file.

Usage: python render_pdf.py <out_dir> [chrome_exe]
Joins the slides in deck.json order into one 1920x1080-per-page HTML file, prints it with
headless Chrome, and writes each slide's <aside> text to speaker_notes.md.
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main():
    out = Path(sys.argv[1]).resolve()
    chrome = sys.argv[2] if len(sys.argv) > 2 else CHROME
    out.mkdir(parents=True, exist_ok=True)
    deck = json.loads((HERE / "deck.json").read_text(encoding="utf-8"))
    fonts = {f["href"] for f in deck.get("faces", {}).values()}
    css = (HERE / "deck.css").read_text(encoding="utf-8")
    slides, notes = [], [f"# {deck['title']}: speaker notes", ""]
    for i, sid in enumerate(deck["order"], 1):
        text = (HERE / "slides" / f"{sid}.html").read_text(encoding="utf-8")
        aside = re.search(r"<aside>(.*?)</aside>", text, re.S)
        title = re.search(r"<h[12][^>]*>(.*?)</h[12]>", text, re.S)
        notes += [f"## {i}. {html.unescape(re.sub('<[^>]+>', '', title[1])) if title else sid}", "",
                  html.unescape(re.sub("<[^>]+>", "", aside[1])).strip() if aside else "(no notes)", ""]
        slides.append(re.sub(r"<aside>.*?</aside>", "", text, flags=re.S))
    page = f"""<!doctype html><html><head><meta charset="utf-8">
{''.join(f'<link rel="stylesheet" href="{h}">' for h in fonts)}
<style>
@page {{ size: 1920px 1080px; margin: 0; }}
html, body {{ margin: 0; padding: 0; }}
{css}
section {{ width: 1920px; height: 1080px; overflow: hidden; page-break-after: always; break-after: page; }}
.rise {{ animation: none !important; }}
</style></head><body>
{''.join(slides)}
</body></html>"""
    src = out / "deck_print.html"
    src.write_text(page, encoding="utf-8")
    pdf = out / "Presentation_Macro_Regulation.pdf"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--virtual-time-budget=10000", f"--print-to-pdf={pdf}", src.as_uri()], check=True)
    (out / "speaker_notes.md").write_text("\n".join(notes), encoding="utf-8")
    src.unlink()
    print(pdf)


if __name__ == "__main__":
    main()
