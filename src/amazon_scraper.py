"""Amazon.de scraper adapter and normalized product model."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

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

class AmazonScraper:
    """Returns normalized products. Replace adapter methods with Apify/browser calls."""
    async def search(self, keywords: list[str], max_pages: int = 3) -> list[AmazonProduct]:
        return []
