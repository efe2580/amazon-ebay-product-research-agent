"""Ecommerce-Price-Tracker-inspired opportunity and profit calculations."""
from dataclasses import dataclass
from .matcher import MatchResult

@dataclass
class ProfitAnalysis:
    match: MatchResult
    revenue_eur: float
    cost_eur: float
    gross_profit_eur: float
    gross_margin_pct: float
    net_profit_eur: float
    net_margin_pct: float
    roi_pct: float

class ProfitCalculator:
    def __init__(self, ebay_fee_pct=12.35, shipping_eur=4.99, vat_pct=19, packaging_eur=.50):
        self.ebay_fee_pct, self.shipping_eur, self.vat_pct, self.packaging_eur = ebay_fee_pct, shipping_eur, vat_pct, packaging_eur
    def calculate(self, match: MatchResult) -> ProfitAnalysis:
        buy = match.amazon.price_eur; revenue = match.ebay.total_price_eur
        fee = revenue * self.ebay_fee_pct / 100; vat = revenue * self.vat_pct / 119
        cost = buy + fee + vat + self.shipping_eur + self.packaging_eur
        gross = revenue - buy; net = revenue - cost
        return ProfitAnalysis(match, revenue, cost, gross, gross / buy * 100 if buy else 0, net, net / revenue * 100 if revenue else 0, net / cost * 100 if cost else 0)
