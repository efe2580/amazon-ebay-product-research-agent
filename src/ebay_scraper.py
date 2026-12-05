"""eBay.de scraper adapter and normalized listing model."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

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

class EbayScraper:
    """Returns normalized listings. Replace adapter methods with Apify/browser calls."""
    async def search(self, keywords: list[str], max_pages: int = 3, min_sold: int = 5) -> list[EbayProduct]:
        return []
