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
    """Collect visible Amazon.de search cards with explicit failure reasons.

    CAPTCHA, consent/robot interstitials, empty results and changed markup
    intentionally raise different RuntimeError messages instead of returning [].
    """

    async def search(self, keywords: list[str], max_pages: int = 3) -> list[AmazonProduct]:
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError
        from playwright.async_api import async_playwright

        if not keywords or not any(word.strip() for word in keywords):
            raise RuntimeError("Amazon.de boş arama ifadesi aldı; en az bir anahtar kelime gerekli.")

        results: list[AmazonProduct] = []
        headless = os.getenv("BROWSER_HEADLESS", "true").lower() != "false"
        timeout = int(os.getenv("SCRAPER_TIMEOUT_MS", "30000"))
        query = quote_plus(" ".join(keywords))
        card_selectors = (
            "div[data-component-type='s-search-result']",
            "div[data-asin][data-index]",
            "div.s-result-item[data-asin]",
        )

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=headless)
            page = await browser.new_page(
                locale="de-DE",
                user_agent=os.getenv("SCRAPER_USER_AGENT", "") or None,
            )
            try:
                for page_no in range(1, max_pages + 1):
                    url = f"https://www.amazon.de/s?k={query}&page={page_no}"
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
                    except PlaywrightTimeoutError as exc:
                        raise RuntimeError(
                            f"Amazon.de sayfası {timeout} ms içinde yüklenmedi; ağ veya erişim engeli olabilir. URL: {url}"
                        ) from exc

                    body = (await page.locator("body").inner_text()).lower()
                    if any(term in body for term in ("captcha", "robot check", "geben sie die zeichen", "enter the characters")):
                        raise RuntimeError("Amazon.de CAPTCHA/Robot Check algılandı; arama durduruldu.")
                    if any(term in body for term in ("cookie", "cookies", "datenschutz") ) and await page.locator(
                        "input#sp-cc-accept, input[name='accept'], #accept, [data-action='a-popover-close']"
                    ).count():
                        raise RuntimeError("Amazon.de çerez/onay ekranı algılandı; önce onay ekranı kapatılmalı.")
                    if any(term in body for term in ("sorry", "üzgünüz", "keine ergebnisse", "no results")):
                        if page_no == 1:
                            raise RuntimeError("Amazon.de araması geçerli sayfaya ulaştı ancak sonuç bulunamadı.")
                        break

                    cards = None
                    for selector in card_selectors:
                        candidate = page.locator(selector)
                        try:
                            await candidate.first.wait_for(state="attached", timeout=min(timeout, 8000))
                        except PlaywrightTimeoutError:
                            continue
                        if await candidate.count():
                            cards = candidate
                            break
                    if cards is None:
                        raise RuntimeError(
                            "Amazon.de ürün kartı seçicileri eşleşmedi; sayfa yapısı değişmiş veya sonuçlar yüklenmemiş olabilir."
                        )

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
                        link = card.locator("h2 a").first
                        href = await link.get_attribute("href") if await link.count() else None
                        rating_loc = card.locator("span.a-icon-alt").first
                        rating = _price(await rating_loc.inner_text()) if await rating_loc.count() else None
                        results.append(
                            AmazonProduct(
                                asin=asin,
                                title=title,
                                price_eur=price,
                                rating=rating,
                                product_url=(
                                    "https://www.amazon.de" + href.split("?")[0]
                                    if href and href.startswith("/")
                                    else f"https://www.amazon.de/dp/{asin}"
                                ),
                            )
                        )
            finally:
                await browser.close()

        unique = list({product.asin: product for product in results}.values())
        if not unique:
            raise RuntimeError(
                "Amazon.de ürün kartları bulundu ancak başlık/fiyat çıkarılamadı; seçiciler veya ürün biçimi değişmiş olabilir."
            )
        return unique
