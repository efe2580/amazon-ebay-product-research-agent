"""eBay.de Playwright scraper and normalized listing model."""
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


class EbayScraper:
    """Collects visible eBay.de search listings with Playwright and reports blockers."""
    async def search(self, keywords: list[str], max_pages: int = 3, min_sold: int = 5) -> list[EbayProduct]:
        from playwright.async_api import async_playwright
        results: list[EbayProduct] = []
        headless = os.getenv("BROWSER_HEADLESS", "true").lower() != "false"
        timeout = int(os.getenv("SCRAPER_TIMEOUT_MS", "30000"))
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=headless)
            page = await browser.new_page(locale="de-DE", user_agent=os.getenv("SCRAPER_USER_AGENT", "") or None)
            try:
                for page_no in range(1, max_pages + 1):
                    query = quote_plus(" ".join(keywords))
                    await page.goto(f"https://www.ebay.de/sch/i.html?_nkw={query}&_pgn={page_no}", wait_until="domcontentloaded", timeout=timeout)
                    await page.wait_for_timeout(1000)
                    body = (await page.locator("body").inner_text()).lower()
                    if "captcha" in body or "robot" in body:
                        raise RuntimeError("eBay.de CAPTCHA/Robot-Seite erkannt; Suche abgebrochen.")
                    cards = page.locator("li.s-item")
                    for i in range(await cards.count()):
                        card = cards.nth(i)
                        href = await card.locator("a.s-item__link").get_attribute("href")
                        match = re.search(r"/itm/(\d+)", href or "")
                        if not match:
                            continue
                        title = (await card.locator("h3.s-item__title").inner_text()).strip()
                        price = _price(await card.locator("span.s-item__price").inner_text())
                        if not title or not price or title.lower() in ("new listing", "neu eingestellt"):
                            continue
                        shipping = _price(await card.locator("span.s-item__shipping").inner_text()) or 0.0
                        seller = (await card.locator("span.s-item__seller-info-text").inner_text()).strip() if await card.locator("span.s-item__seller-info-text").count() else ""
                        sold_text = await card.locator("span.s-item__hotness, span.s-item__quantitySold").all_inner_texts()
                        sold_match = re.search(r"\d+", " ".join(sold_text))
                        sold = int(sold_match.group()) if sold_match else 0
                        if sold >= min_sold or min_sold <= 0:
                            results.append(EbayProduct(item_id=match.group(1), title=title, price_eur=price, shipping_cost_eur=shipping, sold_count=sold, seller=seller, item_url=href.split("?")[0]))
            finally:
                await browser.close()
        if not results:
            raise RuntimeError("eBay.de arama sonucu bulunamadı; filtre, sayfa yapısı, engel veya boş sonuç olabilir.")
        return list({p.item_id: p for p in results}.values())
