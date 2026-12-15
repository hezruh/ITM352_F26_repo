# Popular sneaker feed

This storefront does not scrape StockX or Flight Club pages. Their terms
restrict automated extraction ([StockX](https://stockx.com/news/en-gb/we-are-updating-our-tcs/),
[Flight Club](https://www.flightclub.com/en-jp/terms-conditions)), and public
pages do not provide a reliable, licensed market-wide sales-volume feed. Use a
provider/API that is authorized to supply aggregated product sales instead.

Set these environment variables before starting the Flask app:

```sh
export POPULAR_SHOES_FEED_URL="https://your-authorized-provider.example/api/popular-shoes"
export POPULAR_SHOES_FEED_TOKEN="your-provider-token"
python3 "Assignment 4/Assignment4Program.py"
```

The bearer token is optional if the feed is public. Do not commit credentials.
The endpoint must use HTTPS and return JSON in this shape:

```json
{
  "source": "Authorized provider",
  "period": "last 30 days",
  "currency": "USD",
  "updated_at": "2026-12-01T12:00:00Z",
  "price_metric": "Lowest current ask",
  "products": [
    {
      "id": "style-id",
      "name": "Example sneaker",
      "brand": "Example brand",
      "category": "lifestyle",
      "price": 120.0,
      "units_sold": 250,
      "image_url": "https://images.example.com/shoe.jpg",
      "product_url": "https://shop.example.com/shoe",
      "description": "Lightweight mesh upper with a responsive foam sole.",
      "colors": ["Black", "White"],
      "release_year": 2024,
      "size_prices": {
        "5.5": 145.00,
        "6": 148.00,
        "12.5": 190.00
      }
    }
  ]
}
```

`units_sold` should already represent comparable aggregated volume for each
shoe and the `period` reporting window. Prices must be in USD. The page sorts
descending and displays up to the top 30. Supported shoe types are `lifestyle`,
`running`, `trail`, `basketball`, and `skateboarding`. The home-page type and
release-era filters can be combined with the text search.
Image and product links must use HTTPS. Results are cached in-process for 15
minutes. Without a configured feed, the page clearly labels 30 locally listed
preview shoes as demo data rather than presenting them as marketplace rankings.
The ten added preview shoes use model-specific images with linked source, creator,
title, and license or rights information displayed alongside each image. The
Pegasus 41 image is a Nike newsroom image and is marked rights reserved.

Clicking a shoe image or name opens its detail page. The bio is composed from
the product description, brand, release year, colors, and category supplied by
the catalog. `colors`, `release_year`, `description`, and `size_prices` are
optional; omitted facts are shown as unavailable rather than guessed. When
`size_prices` contains values, `price_metric` is required and should identify
what those current market prices represent (for example, lowest current ask).
Use men's US sizes from 5.5 through 12.5 in half-size increments as string keys;
the page lists all 15 sizes and marks any missing live quote as unavailable.
Quotes are only described as live when they come from the configured authorized
feed. The local preview catalog shows static size prices transcribed from the
user-provided screenshots. Missing preview prices are estimated by linear
interpolation between the nearest known sizes, or by carrying the nearest known
price outward at the size-range edges; estimates are rounded to whole dollars
and labeled as estimates. Sizes explicitly marked `BID` remain unavailable for
sale and are never estimated. All preview prices remain static and are not live.

The home-page quick-add control asks shoppers to choose a size before adding the
shoe. Shoe detail tables provide a size-specific add button for each size with
an available price. The cart and virtual closet retain the selected size and
charge the selected size's quote.

## Buy It IRL price alerts

The shoe detail page lets a visitor save an email address, target price in USD,
and official retailer product URL. Alerts are tied to the visitor's signed
browser session, limited to 25 active alerts per session and 50 across the
database, and stored in the configured SQLite database. Removing an alert
deletes its stored email and URL.
Once the official retailer's product data exposes a matching, available USD
offer at or below the target, the app sends one email with the retailer link;
the user must complete the actual purchase on the retailer's site.

The checker fetches HTTPS pages only from approved retailer domains and follows
redirects only when they remain on the allowlist. It reads a matching
`Product`/`Offer` JSON-LD entry with an available USD price; it does not guess
from screenshot prices or scrape arbitrary page text. Pages that block automated
access, omit structured USD pricing, or do not identify the selected shoe
remain unverified and are retried on the next check. Add comma-separated
hostnames to `PRICE_ALERT_ALLOWED_DOMAINS` to extend the built-in official
retailer allowlist (Adidas, ASICS, Converse, Dick's Sporting Goods, Finish
Line, Foot Locker, HOKA, JD Sports, New Balance, Nike, PUMA, Reebok, Saucony,
Under Armour, Vans, and Zappos); do not include URL schemes or paths.

Configure outbound email through environment variables (never commit SMTP
credentials):

- `SMTP_HOST` — SMTP server hostname.
- `SMTP_PORT` — STARTTLS port; defaults to `587`.
- `SMTP_FROM` — sender address; defaults to `SMTP_USERNAME`.
- `SMTP_USERNAME` and `SMTP_PASSWORD` — both set for authenticated SMTP, or
  both omitted when the server permits unauthenticated relay.

The detail page shows when SMTP is not configured. Start the regular polling
worker in a separate process alongside Flask:

```sh
cd "Assignment 4"
flask --app Assignment4Program run-price-alert-worker
```

The worker checks immediately and then every 15 minutes. Set
`PRICE_ALERT_CHECK_INTERVAL_SECONDS` to another interval of at least 60 seconds
if needed. A one-time check can be run with
`flask --app Assignment4Program check-price-alerts`. The web app and worker must
share the same `STORE_DATABASE_PATH`; configure a stable `FLASK_SECRET_KEY` so
the browser session can continue to manage its alerts. Run only one worker per
database to avoid duplicate retailer requests or emails.

## Simulator features

- Each browser starts with a **$2,500 pretend wallet**. Cart contents, wishlist,
  closet purchases, and the trending discovery sample are kept in Flask's
  signed session cookie for up to 30 days. Set `FLASK_SECRET_KEY` to a stable,
  private value so those browser sessions survive app restarts.
- Checkout subtracts the pretend total from the wallet and records an
  anonymous aggregate purchase event in SQLite. Returning a closet item refunds
  its pretend cost; the completed purchase remains in gross trending counts.
- The default database is `Assignment 4/storefront.sqlite3`. Override its path
  with `STORE_DATABASE_PATH`. The database contains purchase counts and public
  share-token collections, not a user account or user identity. The `.gitignore`
  excludes the runtime database files.
- Trending periods are the past 24 hours, 7 days, 30 days, or all time. Actual
  purchases rank first. Any remaining slots are labeled **Discover** and
  chosen randomly once per browser cookie; completing a purchase clears that
  browser's sample. Counts are shared only by visitors using the same database,
  so a multi-instance deployment needs one shared persistent database.
- Closet and wishlist sharing creates a public, unguessable link and social
  share links for Facebook, WhatsApp, and X. Anyone with the link can see that
  collection. A local `127.0.0.1` link is only reachable on that computer; use
  the deployed public site URL for sharing with friends.
