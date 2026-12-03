from playwright.sync_api import sync_playwright

import b

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    text, links = b.hole_links(page)
    browser.close()

namen = []
for l in links:
    n = l["text"].replace("\n", " ").strip()
    if n and n not in namen:
        namen.append(n)

bochum = b.finde_bochum(links)

nachricht = (
    f"Links auf der Seite: {len(links)}\n"
    f"Bochum-Treffer: {len(bochum)}\n\n"
    "Sichtbare Linktexte:\n"
    + "\n".join("- " + n for n in namen[:40])
    + "\n\nSeitenanfang:\n"
    + text[:300]
)

b.sende_nachricht("AKAFOE Seitentest", nachricht[:3500])
print("Testnachricht gesendet.")
