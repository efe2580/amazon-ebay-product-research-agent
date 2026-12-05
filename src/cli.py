"""Command line entry point for the Amazon.de -> eBay.de research pipeline."""
import asyncio
import csv
import io
import json
from dataclasses import asdict
from typing import Any

import typer

from .amazon_scraper import AmazonProduct, AmazonScraper
from .ebay_scraper import EbayProduct, EbayScraper
from .matcher import MatchResult, ProductMatcher
from .profit_calculator import ProfitAnalysis, ProfitCalculator

app = typer.Typer(help="Amazon.de -> eBay.de product research agent")


def _mock_products() -> tuple[list[AmazonProduct], list[EbayProduct]]:
    amazon = AmazonProduct(
        asin="MOCKASIN001",
        title="Premium Hundespielzeug Beißwurst Zerrspielzeug",
        price_eur=10.00,
        brand="DemoBrand",
        product_url="https://example.invalid/amazon/MOCKASIN001",
    )
    ebay = EbayProduct(
        item_id="MOCKITEM001",
        title="DemoBrand Premium Hundespielzeug Beißwurst Zerrspielzeug",
        price_eur=16.00,
        shipping_cost_eur=0.00,
        sold_count=12,
        seller="demo-seller",
        brand="DemoBrand",
        item_url="https://example.invalid/ebay/MOCKITEM001",
    )
    return [amazon], [ebay]


def _record(analysis: ProfitAnalysis) -> dict[str, Any]:
    match = analysis.match
    return {
        "asin": match.amazon.asin,
        "amazon_title": match.amazon.title,
        "amazon_price_eur": round(match.amazon.price_eur, 2),
        "amazon_url": match.amazon.product_url,
        "ebay_item_id": match.ebay.item_id,
        "ebay_title": match.ebay.title,
        "ebay_price_eur": round(match.ebay.price_eur, 2),
        "ebay_shipping_eur": round(match.ebay.shipping_cost_eur, 2),
        "ebay_total_eur": round(match.ebay.total_price_eur, 2),
        "ebay_sold_count": match.ebay.sold_count,
        "ebay_url": match.ebay.item_url,
        "match_confidence": round(match.confidence, 2),
        "matched_fields": ",".join(match.matched_fields),
        "gross_profit_eur": round(analysis.gross_profit_eur, 2),
        "gross_margin_pct": round(analysis.gross_margin_pct, 2),
        "net_profit_eur": round(analysis.net_profit_eur, 2),
        "net_margin_pct": round(analysis.net_margin_pct, 2),
        "roi_pct": round(analysis.roi_pct, 2),
    }


def _csv_output(records: list[dict[str, Any]]) -> str:
    if not records:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue()


async def _run_pipeline(
    keywords: list[str],
    mode: str,
    max_pages: int,
    min_sold: int,
    min_confidence: float,
    min_gross_margin: float,
) -> list[dict[str, Any]]:
    if mode == "mock":
        amazon_products, ebay_products = _mock_products()
    else:
        amazon_products = await AmazonScraper().search(keywords, max_pages=max_pages)
        ebay_products = []
        for product in amazon_products:
            # Search each Amazon title so matching is evaluated per source product.
            ebay_products.extend(
                await EbayScraper().search(product.title.split(), max_pages=max_pages, min_sold=min_sold)
            )

    matcher = ProductMatcher(threshold=min_confidence)
    calculator = ProfitCalculator()
    records: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for amazon in amazon_products:
        candidates = [item for item in ebay_products if item.sold_count >= min_sold]
        for ebay in candidates:
            key = (amazon.asin, ebay.item_id)
            if key in seen:
                continue
            seen.add(key)
            match: MatchResult = matcher.compare(amazon, ebay)
            if match.confidence < min_confidence:
                continue
            analysis = calculator.calculate(match)
            if analysis.gross_margin_pct < min_gross_margin:
                continue
            records.append(_record(analysis))
    return records


@app.command()
def scan(
    keywords: str = "Hundekauspielzeug,Beißwurst",
    max_pages: int = 2,
    mode: str = typer.Option("browser", help="browser or mock"),
    min_sold: int = typer.Option(5, help="Minimum eBay sold-count signal"),
    min_confidence: float = typer.Option(75.0, help="Minimum match confidence (0-100)"),
    min_gross_margin: float = typer.Option(30.0, help="Minimum gross margin percentage"),
    output: str = typer.Option("terminal", help="terminal, json, or csv"),
):
    """Run Amazon -> eBay -> matching -> profitability and print filtered opportunities."""
    if mode not in {"browser", "mock"}:
        raise typer.BadParameter("mode must be browser or mock")
    if output not in {"terminal", "json", "csv"}:
        raise typer.BadParameter("output must be terminal, json, or csv")
    if not 0 <= min_confidence <= 100:
        raise typer.BadParameter("min-confidence must be between 0 and 100")
    terms = [item.strip() for item in keywords.split(",") if item.strip()]
    records = asyncio.run(_run_pipeline(terms, mode, max_pages, min_sold, min_confidence, min_gross_margin))
    if output == "json":
        typer.echo(json.dumps(records, ensure_ascii=False, indent=2))
    elif output == "csv":
        typer.echo(_csv_output(records), nl=False)
    else:
        typer.echo(f"Qualified opportunities: {len(records)}")
        for record in records:
            typer.echo(
                f"{record['asin']} -> {record['ebay_item_id']} | "
                f"confidence={record['match_confidence']:.1f} | "
                f"gross margin={record['gross_margin_pct']:.1f}% | "
                f"sold={record['ebay_sold_count']} | {record['ebay_url']}"
            )


@app.command()
def pipeline(mode: str = "mock"):
    """Compatibility command for the original mock pipeline entry point."""
    if mode == "mock":
        records = asyncio.run(_run_pipeline(["Hundekauspielzeug"], "mock", 1, 5, 75, 30))
        typer.echo(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        typer.echo("Use: python -m src.cli scan --mode browser")


if __name__ == "__main__":
    app()
