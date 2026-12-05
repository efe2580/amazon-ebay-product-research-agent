# Amazon.de → eBay.de Product Research Agent

Amazon.de ürünlerini keşfetmek, eBay.de ilanlarıyla eşleştirmek ve fırsat/kârlılık analizi yapmak için Python proje iskeleti.

## Mimari

`amazon_scraper` ve `ebay_scraper` normalize edilmiş ürün verisi üretir. `matcher`, TrueMatch Open yaklaşımıyla ASIN/EAN, marka, varyant ve başlık benzerliğinden 0-100 güven skoru hesaplar. `profit_calculator`, Ecommerce-Price-Tracker yaklaşımıyla fiyat geçmişi/fırsat hesabı için genişletilebilir maliyet kalemleri sunar. Apify entegrasyonu, ecommerce-agent-starter yaklaşımına uygun adapter noktaları olarak bırakılmıştır.

## Kurulum

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp config/.env.example .env
```

## Kullanım

```bash
python -m src.cli scan --keywords "Hundekauspielzeug,Beißwurst"
python -m src.cli pipeline --mode mock
```

`mock` modu çalışır örnek veri sağlar. `browser` ve `apify` modları entegrasyon noktalarıdır ve gerçek scraper/actor yapılandırması gerektirir.

## Yapı

- `src/amazon_scraper.py`: Amazon ürün modeli ve scraper adapter'ı
- `src/ebay_scraper.py`: eBay ürün modeli ve scraper adapter'ı
- `src/matcher.py`: ürün eşleştirme ve güven skoru
- `src/profit_calculator.py`: brüt/net kâr, marj, ROI ve riskler
- `src/cli.py`: scan, match, analyze, pipeline komutları
- `config/.env.example`: API ve eşik ayarları
- `.github/workflows/ci.yml`: lint ve test CI

## Lisans

MIT
