"""Amazon.de Playwright scraper and normalized product model."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
import re
from typing import Optional
from urllib.parse import quote_plus

@dataclass
class AmazonProduct:
    asin: str
    title: str
    price_eur: float
    brand: str = ""
    rating: Optional[float] = None
    review_count: int = 0
    product_url: str = ""
    scraped_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def _price(text: str) -> Optional[float]:
    if not text:
        return None
    match = re.search(r"(\d{1,4}(?:[.]\d{3})*(?:,\d{1,2})?|\d+(?:\.\d{1,2})?)", text.replace("\xa0", " "))
    if not match:
        return None
    value = match.group(1).replace(".", "").replace(",", ".") if "," in match.group(1) else match.group(1)
    try:
        return float(value)
    except ValueError:
        return None


class AmazonScraper:
    """Collects visible Amazon.de search cards with Playwright.

    CAPTCHA and interstitial pages raise RuntimeError instead of silently returning [].
    """
    async def search(self, keywords: list[str], max_pages: int = 3) -> list[AmazonProduct]:
        from playwright.async_api import async_playwright
        results: list[AmazonProduct] = []
        headless = os.getenv("BROWSER_HEADLESS", "true").lower() != "false"
        timeout = int(os.getenv("SCRAPER_TIMEOUT_MS", "30000"))
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=headless)
            page = await browser.new_page(locale="de-DE", user_agent=os.getenv("SCRAPER_USER_AGENT", "") or None)
            try:
                for page_no in range(1, max_pages + 1):
                    query = quote_plus(" ".join(keywords))
                    await page.goto(f"https://www.amazon.de/s?k={query}&page={page_no}", wait_until="domcontentloaded", timeout=timeout)
                    await page.wait_for_timeout(1200)
                    body = (await page.locator("body").inner_text()).lower()
                    if any(x in body for x in ("captcha", "robot check", "geben sie die zeichen")):
                        raise RuntimeError("Amazon.de CAPTCHA/Robot Check erkannt; Suche abgebrochen.")
                    cards = page.locator("div[data-component-type='s-search-result']")
                    for i in range(await cards.count()):
                        card = cards.nth(i)
                        asin = await card.get_attribute("data-asin")
                        if not asin:
                            continue
                        title_loc = card.locator("h2 a span, h2 span").first
                        title = (await title_loc.inner_text()).strip() if await title_loc.count() else ""
                        price_loc = card.locator("span.a-price span.a-offscreen").first
                        price = _price(await price_loc.inner_text()) if await price_loc.count() else None
                        if not title or price is None:
                            continue
                        href = await card.locator("h2 a").first.get_attribute("href")
                        rating = _price(await card.locator("span.a-icon-alt").first.inner_text()) if await card.locator("span.a-icon-alt").count() else None
                        results.append(AmazonProduct(asin=asin, title=title, price_eur=price, rating=rating, product_url="https://www.amazon.de" + href.split("?")[0] if href else f"https://www.amazon.de/dp/{asin}"))
            finally:
                await browser.close()
        if not results:
            raise RuntimeError("Amazon.de arama sonucu bulunamadı; sayfa yapısı, engel veya boş sonuç olabilir.")
        return list({p.asin: p for p in results}.values())
