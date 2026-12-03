import json
import os
import smtplib
import ssl
import sys
import time
from email.message import EmailMessage
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://www.akafoe.de/wohnen/wohnanlagen/freie-zimmer"
EMPFAENGER = os.environ.get("EMPFAENGER", "")
INTERVALL_SEKUNDEN = 600
GESEHEN_DATEI = Path("gesehen.json")

BOCHUM_STICHWOERTER = [
    "bochum",
    "markstraße", "markstrasse",
    "stiepeler",
    "laerheide",
    "laerholz",
    "kollegstraße", "kollegstrasse",
    "querenburger",
    "papenburg",
    "glücksburger", "gluecksburger",
    "eulenbaum",
    "buscheyplatz",
    "sumperkamp",
    "overberg",
]


def lade_gesehen():
    if GESEHEN_DATEI.exists():
        return set(json.loads(GESEHEN_DATEI.read_text()))
    return set()


def speichere_gesehen(gesehen):
    GESEHEN_DATEI.write_text(json.dumps(sorted(gesehen), ensure_ascii=False))


def sende_mail(betreff, text):
    user = os.environ["YAHOO_USER"]
    passwort = os.environ["YAHOO_APP_PASSWORT"]
    msg = EmailMessage()
    msg["Subject"] = betreff
    msg["From"] = user
    msg["To"] = EMPFAENGER
    msg.set_content(text)
    with smtplib.SMTP_SSL("smtp.mail.yahoo.com", 465, context=ssl.create_default_context()) as s:
        s.login(user, passwort)
        s.send_message(msg)


def hole_links(page):
    page.goto(URL, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(3000)
    links = page.eval_on_selector_all(
        "a",
        "els => els.map(e => ({text: (e.innerText || '').trim(), href: e.href}))",
    )
    return page.inner_text("body"), links


def finde_bochum(links):
    treffer = {}
    for l in links:
        suchtext = (l["text"] + " " + l["href"]).lower()
        if any(w in suchtext for w in BOCHUM_STICHWOERTER):
            name = l["text"].replace("\n", " ").strip() or l["href"]
            treffer[l["href"]] = name
    return treffer


def pruefen(page, gesehen):
    _, links = hole_links(page)
    treffer = finde_bochum(links)
    neu = {h: n for h, n in treffer.items() if h not in gesehen}
    if neu:
        zeilen = [f"- {n}\n  {h}" for h, n in neu.items()]
        text = (
            "Auf der AKAFÖ-Seite 'Freie Zimmer' ist etwas in Bochum aufgetaucht:\n\n"
            + "\n".join(zeilen)
            + f"\n\nSeite: {URL}\nJetzt schnell bewerben!"
        )
        sende_mail("AKAFÖ: Freies Zimmer in Bochum!", text)
        gesehen.update(neu.keys())
        speichere_gesehen(gesehen)
        print(f"{time.strftime('%H:%M')} Mail gesendet: {list(neu.values())}")
    else:
        print(f"{time.strftime('%H:%M')} nichts Neues in Bochum.")


def main():
    if "--test" in sys.argv:
        sende_mail("AKAFÖ-Beobachter Test", "Wenn du das liest, funktioniert der E-Mail-Versand.")
        print("Test-Mail gesendet.")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        if "--dump" in sys.argv:
            text, links = hole_links(page)
            Path("seite_text.txt").write_text(text, encoding="utf-8")
            Path("seite_links.json").write_text(
                json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            page.screenshot(path="seite.png", full_page=True)
            print("Gespeichert: seite_text.txt, seite_links.json, seite.png")
            browser.close()
            return

        if "--einmal" in sys.argv:
            gesehen = lade_gesehen()
            pruefen(page, gesehen)
            browser.close()
            return

        gesehen = lade_gesehen()
        fehler_gemeldet = False
        while True:
            try:
                pruefen(page, gesehen)
                fehler_gemeldet = False
            except Exception as e:
                print("Fehler:", e)
                if not fehler_gemeldet:
                    try:
                        sende_mail("AKAFÖ-Beobachter: Problem", f"Fehler:\n{e}")
                    except Exception:
                        pass
                    fehler_gemeldet = True
            time.sleep(INTERVALL_SEKUNDEN)


if __name__ == "__main__":
    main()
