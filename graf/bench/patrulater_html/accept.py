"""Poarta patrulater_html: index.html din folderul curent (folderul rulării). Exit 0 doar dacă e corect.

Static, cu biblioteca standard: un singur fișier, fără resurse externe, `<polygon id="patrulater">` cu 4 puncte,
cercurile v0…v3 și elementul `aria`. Dacă Playwright are Chromium: aria afișată la încărcare și după tragerea
lui v0 corespunde poligonului. Fără Playwright, partea din browser e sărită și spusă la ieșire."""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

NUMAR = r"-?\d+(?:\.\d+)?(?:e-?\d+)?"
RESURSE = {"script", "link", "img", "image", "iframe", "audio", "video", "source", "object", "embed", "use", "track"}


class Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.externe, self.text = {}, [], []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v or "" for k, v in attrs}
        if "id" in a:
            self.ids.setdefault(a["id"], []).append((tag, a))
        for k in ("src", "href", "xlink:href", "data"):
            v = a.get(k, "").strip()
            if not v or tag == "a" and k == "href":
                continue
            if re.match(r"(https?:)?//", v, re.I) or tag in RESURSE and not re.match(r"(#|data:)", v, re.I):
                self.externe.append(f"<{tag} {k}={v!r}>")

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        self.text.append(data)


def puncte(s):
    n = [float(x) for x in re.findall(NUMAR, s or "", re.I)]
    return [(n[i], n[i + 1]) for i in range(0, len(n) - 1, 2)] if len(n) % 2 == 0 else []


def aria(p):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]))) / 2


def static(html):
    pg = Pagina()
    pg.feed(html)
    if pg.externe:
        return "resurse externe: " + ", ".join(pg.externe)
    text = "\n".join(pg.text)
    if re.search(r"@import|url\(\s*[\"']?(https?:)?//|(from\s*|import\s*\(\s*)[\"'](https?:)?//", text, re.I):
        return "CSS sau JavaScript încarcă o resursă externă"
    poli = pg.ids.get("patrulater", [])
    if len(poli) != 1 or poli[0][0] != "polygon":
        return 'trebuie exact un <polygon id="patrulater">'
    p = puncte(poli[0][1].get("points"))
    if len(p) != 4:
        return f"poligonul are {len(p)} puncte în `points`, nu 4"
    for i in range(4):
        if f"v{i}" not in pg.ids:
            return f"lipsește vârful cu id-ul v{i}"
    if "aria" not in pg.ids:
        return 'lipsește elementul cu id="aria"'
    if not any(t == "svg" for t, _ in pg.ids.get("scena", [])):
        return 'lipsește <svg id="scena">'
    return None


def browser(f):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright lipsește: doar verificarea statică")
        return None
    try:
        with sync_playwright() as pw:
            try:
                b = pw.chromium.launch()
            except Exception as e:
                print(f"Chromium nu pornește ({str(e).splitlines()[0]}): doar verificarea statică")
                return None
            erori = []
            pg = b.new_page()
            pg.on("pageerror", lambda e: erori.append(str(e)))
            pg.goto(f.resolve().as_uri())
            pg.wait_for_timeout(300)

            def compara(cand):
                p = pg.evaluate("""() => { const e = document.getElementById('patrulater');
                    return e.points && e.points.numberOfItems ? Array.from(e.points).map(q => [q.x, q.y])
                                                             : e.getAttribute('points'); }""")
                p = [tuple(q) for q in p] if isinstance(p, list) else puncte(p)
                if len(p) != 4:
                    return None, f"{cand}: poligonul are {len(p)} puncte"
                t = pg.inner_text("#aria").replace(" ", " ")
                m = re.search(r"-?\d+(?:[.,]\d+)?", t.replace(" ", ""))
                if not m:
                    return p, f"{cand}: aria afișată ({t!r}) nu e un număr"
                afisat, real = float(m[0].replace(",", ".")), aria(p)
                if abs(afisat - real) > max(0.5, 0.01 * real):
                    return p, f"{cand}: aria afișată e {afisat}, a poligonului e {real:.2f}"
                return p, None

            p0, eroare = compara("la încărcare")
            if not eroare:
                c = pg.locator("#v0").bounding_box()
                if not c:
                    eroare = "vârful v0 nu se vede în pagină"
                else:
                    x, y = c["x"] + c["width"] / 2, c["y"] + c["height"] / 2
                    pg.mouse.move(x, y)
                    pg.mouse.down()
                    pg.mouse.move(x + 40, y + 30, steps=6)
                    pg.mouse.up()
                    pg.wait_for_timeout(200)
                    p1, eroare = compara("după tragerea lui v0")
                    if not eroare and p1 == p0:
                        eroare = "vârful v0 nu se trage: poligonul nu s-a schimbat"
            b.close()
            if erori and not eroare:
                eroare = "erori JavaScript: " + "; ".join(erori[:3])
            return eroare
    except Exception as e:
        return f"verificarea în browser a căzut: {e!r}"


def main():
    f = Path.cwd() / "index.html"
    if not f.is_file():
        return f"lipsește {f}"
    return static(f.read_text(encoding="utf-8", errors="replace")) or browser(f)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pe Windows, într-un pipe, implicit e cp1252
    eroare = main()
    print(f"PICĂ patrulater_html: {eroare}" if eroare else "TRECE patrulater_html")
    sys.exit(1 if eroare else 0)
