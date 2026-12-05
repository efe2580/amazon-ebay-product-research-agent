"""Command line entry point."""
import asyncio
import typer
from .amazon_scraper import AmazonScraper

app = typer.Typer(help="Amazon.de → eBay.de product research agent")

@app.command()
def scan(keywords: str = "Hundekauspielzeug,Beißwurst", max_pages: int = 2):
    """Scan Amazon adapter and print normalized result count."""
    products = asyncio.run(AmazonScraper().search([x.strip() for x in keywords.split(",")], max_pages))
    typer.echo(f"Found {len(products)} Amazon products")

@app.command()
def pipeline(mode: str = "mock"):
    """Run the pipeline skeleton."""
    typer.echo(f"Pipeline mode: {mode}. Configure adapters before live collection.")

if __name__ == "__main__": app()
