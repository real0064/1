import re
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import b


def text_senden(titel, text):
    req = urllib.request.Request(
        f"https://ntfy.sh/{b.NTFY_TOPIC}",
        data=text.encode("utf-8"),
        method="POST",
    )
    req.add_header("Title", titel)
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


FELDER_JS = """els => els.map(e => [
  e.tagName, e.type || '', e.name || '', e.id || '',
  e.getAttribute('aria-label') || '', e.placeholder || '',
  (e.closest('label') ? e.closest('label').innerText.trim().slice(0, 40) : '')
].join('|'))"""

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": 900, "height": 1000})
    page = context.new_page()
    _, links = b.hole_links(page)

    ziel = None
    for l in links:
        t = l["text"].lower()
        if "benölkenplatz" in t or "wodanstra" in t:
            ziel = l
            break
    if not ziel:
        text_senden("Erkundung", "Keine Anlage gefunden.")
        raise SystemExit

    page.goto(ziel["href"], wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(3000)
    page.screenshot(path="schritt1_anlage.png", full_page=True)

    knoepfe = page.eval_on_selector_all(
        "a,button",
        "els => els.map(e => (e.innerText || '').trim() + ' -> ' + (e.href || ''))",
    )
    wichtig = [k for k in knoepfe if re.search("bewerb|anfrage|jetzt|zimmer|apartment", k, re.I)]
    text_senden(
        "Erkundung Anlage",
        "URL: " + page.url + "\n\nKnoepfe:\n" + "\n".join(wichtig[:25]),
    )
    bild_senden("schritt1_anlage.png")

    try:
        page.get_by_text(re.compile("bewerb", re.I)).first.click(timeout=8000)
        page.wait_for_timeout(6000)
        if len(context.pages) > 1:
            page = context.pages[-1]
            page.wait_for_load_state("networkidle", timeout=30000)
        page.screenshot(path="schritt2_bewerbung.png", full_page=True)
        bild_senden("schritt2_bewerbung.png")

        zeilen = ["URL: " + page.url]
        for fr in page.frames:
            try:
                f = fr.eval_on_selector_all(
                    "input,select,textarea,[role=combobox],[role=radio],[role=checkbox]",
                    FELDER_JS,
                )
                zeilen.append(f"Frame {fr.url[:60]}: {len(f)} Felder")
                zeilen += f[:40]
            except Exception:
                pass
        text_senden("Erkundung Formular", "\n".join(zeilen)[:3500])
    except Exception as e:
        text_senden("Erkundung", "Kein Bewerben-Knopf geklickt: " + str(e)[:300])

    browser.close()
