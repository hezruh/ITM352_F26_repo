"""Load a licensed sneaker-sales feed for the storefront.

The feed endpoint must be authorized to provide aggregated sales volume. This
module deliberately does not scrape marketplace storefront pages.

Expected JSON:
{
    "source": "Licensed provider",
    "period": "last 30 days",
    "currency": "USD",
    "updated_at": "2026-12-01T00:00:00Z",
    "products": [
        {
            "id": "style-id",
            "name": "Example sneaker",
            "brand": "Example brand",
            "category": "lifestyle",
            "price": 120.0,
            "units_sold": 250,
            "image_url": "https://images.example.com/shoe.jpg",
            "product_url": "https://shop.example.com/shoe"
        }
    ]
}
"""

import json
import math
import os
import ssl
import time
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

FEED_URL_ENV = "POPULAR_SHOES_FEED_URL"
FEED_TOKEN_ENV = "POPULAR_SHOES_FEED_TOKEN"
FEED_CACHE_SECONDS = 900
FEED_TIMEOUT_SECONDS = 8
MAX_FEED_BYTES = 2_000_000
PRODUCT_LIMIT = 20
ALLOWED_CATEGORIES = {"lifestyle", "running", "trail"}
MEN_SIZE_KEYS = tuple(f"{size / 2:g}" for size in range(11, 31))

PREVIEW_SHOES = [
    {
        "id": "preview-nike-free-rn-flyknit",
        "name": "Nike Free RN Flyknit",
        "brand": "Nike",
        "category": "running",
        "price": 128.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Red Flyknit upper with a flexible Nike Free sole.",
    },
    {
        "id": "preview-air-jordan-1-high",
        "name": "Air Jordan 1 High",
        "brand": "Jordan",
        "category": "lifestyle",
        "price": 145.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1552346154-21d32810aba3"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black, red, and white leather high-top sneakers.",
    },
    {
        "id": "preview-puma-white-sneakers",
        "name": "PUMA White Sneakers",
        "brand": "PUMA",
        "category": "lifestyle",
        "price": 110.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1608231387042-66d1773070a5"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Clean white low-top PUMA sneakers.",
    },
    {
        "id": "preview-air-max-deluxe-photo-blue",
        "name": "Nike Air Max Deluxe 'Photo Blue'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 162.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1515955656352-a1fa3ffcd111"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Photo Blue with Wolf Grey, Orange Peel, and black accents.",
    },
    {
        "id": "preview-adidas-samba-og-clay-strata",
        "name": "Adidas Samba OG 'Clay Strata'",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 100.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1695552837468-a336693ff6ae"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White leather and Clay Strata suede with a gum sole.",
    },
    {
        "id": "preview-adidas-superstar-white",
        "name": "Adidas Superstar - White",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 95.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1519931127525-6b6a7619a003"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Classic white Adidas Superstar shell-toe sneakers.",
    },
    {
        "id": "preview-nike-sb-dunk-low-pale-ivory",
        "name": "Nike SB Dunk Low Pro 'Pale Ivory'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 125.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1750929471162-c8b9a7e3613b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Pale Ivory suede with a white midsole and gum outsole.",
    },
    {
        "id": "preview-nike-dunk-low-disrupt-2-phantom",
        "name": "Nike Dunk Low Disrupt 2 'Phantom'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 115.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1656872254631-1d6d14341be4"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Green and black Dunk Low Disrupt 2 in a Phantom colorway.",
    },
    {
        "id": "preview-adidas-gazelle-bold-cream-green",
        "name": "Adidas Gazelle Bold 'Cream Collegiate Green'",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 120.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1700853010051-dce31802dafc"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Cream and Collegiate Green suede with gold lettering.",
    },
    {
        "id": "preview-air-jordan-4-black-white",
        "name": "Air Jordan 4 - Black/White",
        "brand": "Jordan",
        "category": "lifestyle",
        "price": 215.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1560906992-4b00de401b90"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Air Jordan 4 basketball sneakers.",
    },
    {
        "id": "preview-new-balance-white-grey",
        "name": "New Balance Sneakers - White/Grey",
        "brand": "New Balance",
        "category": "running",
        "price": 110.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1542272604-78d13c1f741a"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White and grey New Balance athletic sneakers.",
    },
    {
        "id": "preview-air-max-97-silver-bullet",
        "name": "Nike Air Max 97 'Silver Bullet'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 175.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1579446650032-86effeeb3389"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Metallic silver and grey Air Max 97 with red accents.",
    },
    {
        "id": "preview-converse-chuck-taylor-black-white",
        "name": "Converse Chuck Taylor All Star - Black/White",
        "brand": "Converse",
        "category": "lifestyle",
        "price": 70.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1654147801991-a9fa8594e900"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Converse Chuck Taylor All Star sneakers.",
    },
    {
        "id": "preview-vans-old-skool-black-white",
        "name": "Vans Old Skool - Black/White",
        "brand": "Vans",
        "category": "lifestyle",
        "price": 75.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1516640175543-849c7368499b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Vans Old Skool skate sneakers.",
    },
    {
        "id": "preview-nike-blue-white-sneakers",
        "name": "Nike Sneakers - Blue/White",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 105.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1613166945462-cc582838b56e"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Blue-and-white Nike sneakers with a classic court look.",
    },
    {
        "id": "preview-adidas-ultraboost-laceless-black",
        "name": "Adidas UltraBoost Laceless - Black",
        "brand": "Adidas",
        "category": "running",
        "price": 180.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1511499008188-de491bbbae98"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black laceless UltraBoost with a knit upper.",
    },
    {
        "id": "preview-asics-gel-kayano-mita",
        "name": "ASICS x mita GEL-Kayano Trainer",
        "brand": "ASICS",
        "category": "running",
        "price": 150.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1560072810-1cffb09faf0f"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Blue ASICS x mita GEL-Kayano Trainer.",
    },
    {
        "id": "preview-reebok-club-c-85",
        "name": "Reebok Club C 85",
        "brand": "Reebok",
        "category": "lifestyle",
        "price": 85.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1541597455068-49e3562bdfa4"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White Reebok Club C 85 low-tops with subtle grey accents.",
    },
    {
        "id": "preview-puma-white-red-sneakers",
        "name": "PUMA Sneakers - White/Red",
        "brand": "PUMA",
        "category": "lifestyle",
        "price": 90.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1676379748664-86dc37244f6b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White PUMA sneakers with red detailing.",
    },
    {
        "id": "preview-air-force-1-black-white",
        "name": "Nike Air Force 1 - Black/White",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 115.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1543508282-5c1f427f023f"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Nike Air Force 1 leather sneakers.",
    },
]

PREVIEW_DETAILS = {
    "preview-nike-free-rn-flyknit": {
        "colors": ["Red", "Black"],
        "release_year": 2016,
    },
    "preview-air-jordan-1-high": {
        "colors": ["Black", "Red", "White"],
        "release_year": 1985,
    },
    "preview-puma-white-sneakers": {
        "colors": ["White"],
        "release_year": None,
    },
    "preview-air-max-deluxe-photo-blue": {
        "colors": ["Photo Blue", "Wolf Grey", "Orange", "Black"],
        "release_year": 1999,
    },
    "preview-adidas-samba-og-clay-strata": {
        "colors": ["White", "Clay Strata", "Brown"],
        "release_year": 1950,
    },
    "preview-adidas-superstar-white": {
        "colors": ["White", "Black"],
        "release_year": 1969,
    },
    "preview-nike-sb-dunk-low-pale-ivory": {
        "colors": ["Pale Ivory", "Sail", "Gum"],
        "release_year": 2002,
    },
    "preview-nike-dunk-low-disrupt-2-phantom": {
        "colors": ["Green", "Black", "Phantom"],
        "release_year": 2022,
    },
    "preview-adidas-gazelle-bold-cream-green": {
        "colors": ["Cream", "Collegiate Green"],
        "release_year": 2022,
    },
    "preview-air-jordan-4-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1989,
    },
    "preview-new-balance-white-grey": {
        "colors": ["White", "Grey"],
        "release_year": None,
    },
    "preview-air-max-97-silver-bullet": {
        "colors": ["Metallic Silver", "Grey", "Red"],
        "release_year": 1997,
    },
    "preview-converse-chuck-taylor-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1917,
    },
    "preview-vans-old-skool-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1977,
    },
    "preview-nike-blue-white-sneakers": {
        "colors": ["Blue", "White"],
        "release_year": None,
    },
    "preview-adidas-ultraboost-laceless-black": {
        "colors": ["Black"],
        "release_year": 2015,
    },
    "preview-asics-gel-kayano-mita": {
        "colors": ["Blue", "Grey", "White"],
        "release_year": 1993,
    },
    "preview-reebok-club-c-85": {
        "colors": ["White", "Grey"],
        "release_year": 1985,
    },
    "preview-puma-white-red-sneakers": {
        "colors": ["White", "Red"],
        "release_year": None,
    },
    "preview-air-force-1-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1982,
    },
}

_feed_cache = None


class MarketFeedError(ValueError):
    """Raised when a configured market-data feed cannot be safely loaded."""


class _SameOriginHTTPSRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        source = urlsplit(request.full_url)
        destination_url = urljoin(request.full_url, new_url)
        destination = urlsplit(destination_url)
        try:
            same_origin = (
                source.hostname == destination.hostname
                and (source.port or 443) == (destination.port or 443)
            )
        except ValueError as error:
            raise MarketFeedError(
                "The market feed returned an invalid redirect."
            ) from error

        if destination.scheme != "https" or not same_origin:
            raise MarketFeedError(
                "The market feed redirected outside its HTTPS origin."
            )
        return super().redirect_request(
            request, response, code, message, headers, destination_url
        )


def _require_https_url(value, field_name):
    if not isinstance(value, str):
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.")

    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        username = parsed.username
        password = parsed.password
    except ValueError as error:
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.") from error
    if (
        parsed.scheme != "https"
        or not hostname
        or username
        or password
    ):
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.")
    return value.strip()


def _required_text(record, field_name, index):
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise MarketFeedError(
            f"Product {index} is missing a valid {field_name}."
        )
    return value.strip()


def _positive_price(value, index):
    if isinstance(value, bool):
        raise MarketFeedError(f"Product {index} has an invalid price.")
    try:
        price = float(value)
    except (TypeError, ValueError) as error:
        raise MarketFeedError(
            f"Product {index} has an invalid price."
        ) from error
    if not math.isfinite(price) or price <= 0:
        raise MarketFeedError(f"Product {index} has an invalid price.")
    return price


def _sales_volume(value, index):
    if isinstance(value, bool):
        raise MarketFeedError(f"Product {index} has an invalid units_sold value.")
    try:
        volume = int(value)
    except (TypeError, ValueError) as error:
        raise MarketFeedError(
            f"Product {index} has an invalid units_sold value."
        ) from error
    if volume < 0 or str(value).strip() not in {str(volume), f"{volume}.0"}:
        raise MarketFeedError(f"Product {index} has an invalid units_sold value.")
    return volume


def _color_options(value, index):
    if not isinstance(value, list) or len(value) > 30:
        raise MarketFeedError(f"Product {index} has invalid colors.")
    colors = []
    for color in value:
        if not isinstance(color, str) or not color.strip() or len(color) > 60:
            raise MarketFeedError(f"Product {index} has invalid colors.")
        colors.append(color.strip())
    return colors


def _release_year(value, index):
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 1900
        or value > date.today().year
    ):
        raise MarketFeedError(f"Product {index} has an invalid release_year.")
    return value


def _size_prices(value, index):
    if not isinstance(value, dict) or len(value) > len(MEN_SIZE_KEYS):
        raise MarketFeedError(f"Product {index} has invalid size_prices.")
    if any(size not in MEN_SIZE_KEYS for size in value):
        raise MarketFeedError(f"Product {index} has an unsupported men's size.")
    return {
        size: _positive_price(value[size], index)
        for size in MEN_SIZE_KEYS
        if size in value
    }


def validate_market_feed(payload):
    """Validate, normalize, and rank a provider's aggregated product feed."""
    if not isinstance(payload, dict) or not isinstance(
        payload.get("products"), list
    ):
        raise MarketFeedError("The market feed must contain a products list.")
    if len(payload["products"]) > 1000:
        raise MarketFeedError("The market feed contains too many products.")

    source = payload.get("source")
    if not isinstance(source, str) or not source.strip():
        raise MarketFeedError("The market feed is missing its source name.")
    period = payload.get("period")
    if not isinstance(period, str) or not period.strip():
        raise MarketFeedError("The market feed is missing its sales period.")
    if payload.get("currency") != "USD":
        raise MarketFeedError("The market feed must report prices in USD.")
    updated_at = payload.get("updated_at")
    if updated_at is not None and not isinstance(updated_at, str):
        raise MarketFeedError("The market feed has an invalid update timestamp.")

    products = []
    seen_ids = set()
    for index, record in enumerate(payload["products"], start=1):
        if not isinstance(record, dict):
            raise MarketFeedError(f"Product {index} must be an object.")

        product_id = _required_text(record, "id", index)
        if product_id in seen_ids:
            raise MarketFeedError("The market feed contains duplicate product IDs.")
        seen_ids.add(product_id)

        category = record.get("category", "lifestyle")
        if (
            not isinstance(category, str)
            or category.lower() not in ALLOWED_CATEGORIES
        ):
            raise MarketFeedError(
                f"Product {index} has an unsupported shoe category."
            )

        description = record.get("description")
        if description is not None and (
            not isinstance(description, str) or len(description) > 1000
        ):
            raise MarketFeedError(f"Product {index} has an invalid description.")

        products.append(
            {
                "id": product_id,
                "name": _required_text(record, "name", index),
                "brand": _required_text(record, "brand", index),
                "category": category.lower(),
                "price": _positive_price(record.get("price"), index),
                "units_sold": _sales_volume(record.get("units_sold"), index),
                "image_url": _require_https_url(
                    record.get("image_url"), f"Product {index} image_url"
                ),
                "product_url": _require_https_url(
                    record.get("product_url"), f"Product {index} product_url"
                ),
                "colors": _color_options(record.get("colors", []), index),
                "release_year": _release_year(
                    record.get("release_year"), index
                ),
                "size_prices": _size_prices(
                    record.get("size_prices", {}), index
                ),
                "detail_description": description.strip() if description else None,
                "description": f"Reported sales volume: {record['units_sold']} units.",
            }
        )

    price_metric = payload.get("price_metric")
    if price_metric is not None and (
        not isinstance(price_metric, str) or not price_metric.strip()
    ):
        raise MarketFeedError("The market feed has an invalid price_metric.")
    if any(product["size_prices"] for product in products) and not price_metric:
        raise MarketFeedError(
            "The market feed must name its price_metric when size prices are provided."
        )

    products.sort(
        key=lambda product: (
            -product["units_sold"],
            product["name"].casefold(),
        )
    )
    return {
        "source": source.strip(),
        "period": period.strip(),
        "currency": "USD",
        "updated_at": updated_at,
        "price_metric": price_metric.strip() if price_metric else None,
        "products": products[:PRODUCT_LIMIT],
        "is_live": True,
        "notice": (
            f"Ranked by units sold over {period.strip()} from {source.strip()}."
        ),
    }


def preview_feed(notice=None):
    """Return clearly identified local preview products when no feed is usable."""
    products = []
    for product in PREVIEW_SHOES:
        details = PREVIEW_DETAILS.get(product["id"], {})
        products.append(
            {
                **product,
                "colors": list(details.get("colors", [])),
                "release_year": details.get("release_year"),
                "size_prices": {},
                "detail_description": product["description"],
            }
        )
    return {
        "source": "Preview catalog",
        "period": None,
        "currency": "USD",
        "updated_at": None,
        "price_metric": None,
        "products": products,
        "is_live": False,
        "notice": notice
        or (
            "Preview shoes only. Configure an authorized HTTPS sales feed to "
            "show marketplace volume rankings."
        ),
    }


def generate_shoe_bio(product):
    """Build a short shoe bio from catalog facts without inventing missing data."""
    category_descriptions = {
        "lifestyle": "everyday",
        "running": "running",
        "trail": "trail",
    }
    category = category_descriptions.get(product["category"], "casual")
    paragraphs = [
        f"The {product['name']} is a {category} sneaker from {product['brand']}."
    ]
    if product.get("release_year"):
        paragraphs.append(
            f"The silhouette first appeared in {product['release_year']}."
        )
    if product.get("detail_description"):
        paragraphs.append(product["detail_description"])
    if product.get("colors"):
        paragraphs.append(
            f"Listed colors: {', '.join(product['colors'])}."
        )
    return " ".join(paragraphs)


def load_market_feed():
    """Fetch and rank an authorized JSON feed, caching it for 15 minutes."""
    global _feed_cache

    feed_url = os.environ.get(FEED_URL_ENV, "").strip()
    if not feed_url:
        return preview_feed()

    feed_url = _require_https_url(feed_url, FEED_URL_ENV)
    now = time.monotonic()
    if _feed_cache and _feed_cache[0] == feed_url:
        cached_at, cached_feed = _feed_cache[1], _feed_cache[2]
        if now - cached_at < FEED_CACHE_SECONDS:
            return cached_feed

    headers = {"Accept": "application/json", "User-Agent": "SoleTherapy/1.0"}
    token = os.environ.get(FEED_TOKEN_ENV, "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(feed_url, headers=headers)
    opener = build_opener(
        HTTPSHandler(context=ssl.create_default_context()),
        _SameOriginHTTPSRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=FEED_TIMEOUT_SECONDS) as response:
            body = response.read(MAX_FEED_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise MarketFeedError(
            "The configured market feed could not be reached."
        ) from error

    if len(body) > MAX_FEED_BYTES:
        raise MarketFeedError("The configured market feed is too large.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MarketFeedError(
            "The configured market feed did not return valid JSON."
        ) from error

    feed = validate_market_feed(payload)
    _feed_cache = (feed_url, now, feed)
    return feed
