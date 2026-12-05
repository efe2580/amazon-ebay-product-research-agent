"""eBay.de Playwright scraper with explicit parse, block, empty and filter states."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
import re
from urllib.parse import quote_plus


@dataclass
class EbayProduct:
    item_id: str
    title: str
    price_eur: float
    shipping_cost_eur: float = 0.0
    sold_count: int = 0
    seller: str = ""
    brand: str = ""
    item_url: str = ""
    scraped_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def total_price_eur(self) -> float:
        return self.price_eur + self.shipping_cost_eur


def _price(text: str) -> float | None:
    match = re.search(r"(\d{1,4}(?:[.]\d{3})*(?:,\d{1,2})?|\d+(?:\.\d{1,2})?)", (text or "").replace("\xa0", " "))
    if not match:
        return None
    raw = match.group(1).replace(".", "").replace(",", ".") if "," in match.group(1) else match.group(1)
    try:
        return float(raw)
    except ValueError:
        return None


async def _first_text(card, selectors: list[str]) -> str:
    for selector in selectors:
        locator = card.locator(selector)
        if await locator.count():
            value = (await locator.first.inner_text()).strip()
            if value:
                return value
    return ""


class EbayScraper:
    """Collect visible eBay.de cards. ``last_report`` explains the last search state."""

    def __init__(self) -> None:
        self.last_report = "not run"

    async def search(self, keywords: list[str], max_pages: int = 3, min_sold: int = 5) -> list[EbayProduct]:
        from playwright.async_api import async_playwright

        parsed: list[EbayProduct] = []
        raw_cards = 0
        parse_failures = 0
        headless = os.getenv("BROWSER_HEADLESS", "true").lower() != "false"
        timeout = int(os.getenv("SCRAPER_TIMEOUT_MS", "30000"))
        query = quote_plus(" ".join(keywords))

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=headless)
            page = await browser.new_page(locale="de-DE", user_agent=os.getenv("SCRAPER_USER_AGENT", "") or None)
            try:
                for page_no in range(1, max_pages + 1):
                    await page.goto(f"https://www.ebay.de/sch/i.html?_nkw={query}&_pgn={page_no}", wait_until="domcontentloaded", timeout=timeout)
                    await page.wait_for_timeout(1000)
                    body = (await page.locator("body").inner_text()).lower()
                    if any(term in body for term in ("captcha", "robot check", "sicherheitsprüfung", "verify you are human")):
                        self.last_report = "blocked: CAPTCHA/robot check"
                        raise RuntimeError("eBay.de CAPTCHA/Robot-Sperre erkannt; Suche abgebrochen.")
                    if any(term in body for term in ("cookie-richtlinie", "cookies akzeptieren", "datenschutzpräferenzen")) and not await page.locator("li.s-item").count():
                        self.last_report = "blocked: cookie consent"
                        raise RuntimeError("eBay.de Cookie-/Zustimmungsseite erkannt; Suchergebnisse sind nicht zugänglich.")

                    cards = page.locator("li.s-item, li.s-card, div.s-item")
                    count = await cards.count()
                    raw_cards += count
                    for i in range(count):
                        card = cards.nth(i)
                        href = await card.locator("a.s-item__link, a.s-card__link").first.get_attribute("href") if await card.locator("a.s-item__link, a.s-card__link").count() else ""
                        match = re.search(r"/itm/(?:[^/]+/)?(\d+)", href or "")
                        title = await _first_text(card, ["h3.s-item__title", ".s-card__title", "[role='heading']"])
                        price_text = await _first_text(card, [".s-item__price", ".s-card__price", "[class*='price']"])
                        price = _price(price_text)
                        if not match or not title or title.lower() in {"new listing", "neu eingestellt"} or price is None:
                            parse_failures += 1
                            continue
                        shipping = _price(await _first_text(card, [".s-item__shipping", ".s-card__shipping", "[class*='shipping']"])) or 0.0
                        seller = await _first_text(card, [".s-item__seller-info-text", ".s-card__seller-info", "[class*='seller']"])
                        sold_text = await _first_text(card, [".s-item__hotness", ".s-item__quantitySold", ".s-card__caption", "[class*='sold']"])
                        sold_match = re.search(r"\d+", sold_text.replace(".", ""))
                        sold = int(sold_match.group()) if sold_match else 0
                        parsed.append(EbayProduct(match.group(1), title, price, shipping, sold, seller, item_url=(href or "").split("?")[0]))
            finally:
                await browser.close()

        unique = list({item.item_id: item for item in parsed}.values())
        if raw_cards == 0:
            self.last_report = "empty: no result cards"
            raise RuntimeError("eBay.de wirklich leer: Keine Ergebniskarten gefunden.")
        if not unique:
            self.last_report = f"parse_failed: {raw_cards} cards, {parse_failures} not parseable"
            raise RuntimeError("eBay.de Ergebniskarten gefunden, aber Titel/Preis/Item-ID konnten nicht gelesen werden; Selektoren oder Seitenstruktur könnten sich geändert haben.")

        qualified = [item for item in unique if min_sold <= 0 or item.sold_count >= min_sold]
        if not qualified:
            self.last_report = f"filtered: parsed={len(unique)}, min_sold={min_sold}, qualified=0"
            raise RuntimeError(f"eBay.de {len(unique)} Anzeigen gelesen, aber keine erfüllt min_sold={min_sold}.")
        self.last_report = f"ok: parsed={len(unique)}, min_sold={min_sold}, qualified={len(qualified)}"
        return qualified
