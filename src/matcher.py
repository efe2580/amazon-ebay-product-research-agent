"""TrueMatch Open-inspired product matching with confidence scoring."""
from dataclasses import dataclass, field
from rapidfuzz import fuzz
from .amazon_scraper import AmazonProduct
from .ebay_scraper import EbayProduct

@dataclass
class MatchResult:
    amazon: AmazonProduct
    ebay: EbayProduct
    confidence: float
    matched_fields: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)

class ProductMatcher:
    def __init__(self, threshold: float = 75): self.threshold = threshold
    def compare(self, amazon: AmazonProduct, ebay: EbayProduct) -> MatchResult:
        score = fuzz.token_set_ratio(amazon.title, ebay.title) * 0.7
        fields = []
        if amazon.brand and ebay.brand and amazon.brand.lower() == ebay.brand.lower():
            score += 30; fields.append("brand")
        if amazon.asin.lower() in ebay.title.lower(): score = 100; fields.append("asin")
        risks = [] if score >= self.threshold else ["low_confidence"]
        return MatchResult(amazon, ebay, min(score, 100), fields, risks)
