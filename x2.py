import re
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import b


def text_senden(titel, text):
    teile = [text[i:i + 3000] for i in range(0, len(text), 3000)] or [""]
    for n, teil in enumerate(teile, 1):
        req = urllib.request.Request(
            f"https://ntfy.sh/{b.NTFY_TOPIC}",
            data=teil.encode("utf-8"),
            method="POST",
        )
        req.add_header("Title", f"{titel} {n}/{len(teile)}")
        urllib.request.urlopen(req, timeout=30)


def bild_senden(name):
    req = urllib.request.Request(
        f"https://ntfy.sh/{b.NTFY_TOPIC}",
        data=Path(name).read_bytes(),
        method="PUT",
    )
    req.add_header("Filename", name)
    req.add_header("Title", name)
    urllib.request.urlopen(req, timeout=60)


FELDER_JS = """els => els.map(e => {
  let lab = '';
  if (e.id) { const l = document.querySelector('label[for="' + e.id + '"]'); if (l) lab = l.innerText; }
  if (!lab && e.closest('label')) lab = e.closest('label').innerText;
  if (!lab) lab = e.getAttribute('aria-label') || e.placeholder || '';
  if (!lab && e.parentElement) lab = e.parentElement.innerText || '';
  const opts = e.tagName === 'SELECT' ? Array.from(e.options).slice(0, 12).map(o => o.text).join(' / ') : '';
  return [e.tagName, e.type || '', e.name || '', e.id || '', lab.trim().replace(/\\n/g, ' ').slice(0, 60), e.required ? 'REQ' : '', opts].join(' | ');
})"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 900, "height": 1000})
        _, links = b.hole_links(page)
        ziel = next(
            (l for l in links if re.search("benölkenplatz|wodanstra", l["text"], re.I)),
            None,
        )
        if not ziel:
            text_senden("Erkundung 2", "Keine Anlage gefunden.")
            return
        page.goto(ziel["href"], wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2000)
        knoepfe = page.eval_on_selector_all(
            "a",
            "els => els.map(e => ({t: (e.innerText || '').trim(), h: e.href}))",
        )
        bew = next(
            (k for k in knoepfe if "bewerben" in k["t"].lower() and "wohnungshelden" in k["h"]),
            None,
        )
        if not bew:
            text_senden("Erkundung 2", "Kein Bewerben-Link gefunden.")
            return
        page.goto(bew["h"], wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(6000)
        page.screenshot(path="formular.png", full_page=True)
        bild_senden("formular.png")
        zeilen = ["URL: " + page.url]
        for fr in page.frames:
            try:
                f = fr.eval_on_selector_all(
                    "input,select,textarea,[role=combobox],[role=radio],[role=checkbox]",
                    FELDER_JS,
                )
                zeilen.append(f"--- Frame {fr.url[:70]}: {len(f)} Felder")
                zeilen += f
            except Exception:
                pass
        text_senden("Formularfelder", "\n".join(zeilen))
        browser.close()


try:
    main()
except Exception as e:
    text_senden("Erkundung 2 Fehler", str(e)[:1500])
    raise
