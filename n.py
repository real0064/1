import json
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import b

ZUSTAND = Path("zustand.json")


def sende(titel, text, link=None, prio="default"):
    req = urllib.request.Request(
        f"https://ntfy.sh/{b.NTFY_TOPIC}",
        data=text.encode("utf-8"),
        method="POST",
    )
    req.add_header("Title", titel)
    req.add_header("Priority", prio)
    req.add_header("Tags", "house")
    if link:
        req.add_header("Click", link)
    urllib.request.urlopen(req, timeout=30)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        _, links = b.hole_links(page)
        browser.close()

    aktuell = {}
    for l in links:
        name = l["text"].replace("\n", " ").strip()
        if name and l["href"]:
            aktuell[l["href"]] = name

    if len(aktuell) < 20:
        print("Zu wenige Links, Seite evtl. nicht richtig geladen. Abbruch.")
        return

    if not ZUSTAND.exists():
        sende(
            "AKAFOE Beobachter gestartet",
            f"{len(aktuell)} Links als Ausgangslage gespeichert. "
            "Ab jetzt melde ich neue Eintraege.",
        )
        ZUSTAND.write_text(json.dumps(sorted(aktuell), ensure_ascii=False))
        return

    vorher = set(json.loads(ZUSTAND.read_text()))
    neu = {h: n for h, n in aktuell.items() if h not in vorher}

    if neu:
        zeilen = []
        bochum = False
        for h, n in neu.items():
            text = (n + " " + h).lower()
            ist = any(w in text for w in b.BOCHUM_STICHWOERTER)
            bochum = bochum or ist
            zeilen.append(("BOCHUM: " if ist else "") + n)
        titel = "AKAFOE: NEU in BOCHUM!" if bochum else "AKAFOE: Neuer Eintrag"
        sende(
            titel,
            "\n".join(zeilen),
            link=b.URL,
            prio="high" if bochum else "default",
        )
        print("Gemeldet:", zeilen)
    else:
        print("Nichts Neues.")

    if len(aktuell) >= 0.8 * len(vorher):
        ZUSTAND.write_text(json.dumps(sorted(aktuell), ensure_ascii=False))


main()
