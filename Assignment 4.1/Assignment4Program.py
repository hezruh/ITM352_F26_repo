"""Run the Assignment 4 shoe storefront locally for frontend testing."""

import hashlib
import hmac
import json
import os
import random
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import quote
import data_analysis
import click
from stretch_features import (
    create_raffle,
    enter_raffle,
    draw_raffle_winner,
    open_raffle_database,
    summarize_closet,
)

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from popular_shoes import (
    MEN_SIZE_KEYS,
    MarketFeedError,
    generate_shoe_bio,
    load_market_feed,
    preview_feed,
)
from price_alerts import (
    PriceAlertError,
    validate_email_address,
)

ASSIGNMENT_DIR = Path(__file__).resolve().parent
DEFAULT_BUDGET_CENTS = 250_000
TRENDING_LIMIT = 10
LEGACY_CART_SIZE_KEY = "__unselected__"
TRENDING_PERIODS = {
    "24h": ("Past 24 hours", timedelta(hours=24)),
    "7d": ("Past 7 days", timedelta(days=7)),
    "30d": ("Past 30 days", timedelta(days=30)),
    "all": ("All time", None),
}

app = Flask(
    __name__,
    template_folder=str(ASSIGNMENT_DIR / "templates"),
    static_folder=str(ASSIGNMENT_DIR / "static"),
)
app.config.update(
    SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
    DATABASE_PATH=os.environ.get("STORE_DATABASE_PATH")
    or str(ASSIGNMENT_DIR / "storefront.sqlite3"),
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


def _get_db():
    if "db" not in g:
        database_path = Path(app.config["DATABASE_PATH"])
        database_path.parent.mkdir(parents=True, exist_ok=True)
        database = sqlite3.connect(database_path, timeout=10)
        database.row_factory = sqlite3.Row
        database.executescript(
            """
            CREATE TABLE IF NOT EXISTS purchase_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0),
                purchased_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS purchase_events_purchased_at
                ON purchase_events (purchased_at);
            CREATE TABLE IF NOT EXISTS shared_collections (
                token_hash TEXT PRIMARY KEY,
                collection_type TEXT NOT NULL
                    CHECK (collection_type IN ('closet', 'wishlist')),
                product_ids TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        g.db = database
    return g.db


@app.teardown_appcontext
def _close_db(_error=None):
    database = g.pop("db", None)
    if database is not None:
        database.close()


@app.before_request
def _initialize_request():
    session.permanent = True
    session.setdefault("wallet_balance_cents", DEFAULT_BUDGET_CENTS)
    _get_db()


def _log_activity(event_type, shoe_id=None, details=None):
    user_id = session.get("activity_user_id")
    if not isinstance(user_id, str) or not user_id:
        user_id = secrets.token_urlsafe(16)
        session["activity_user_id"] = user_id
    data_analysis.log_user_event(user_id, event_type, shoe_id, details)


def _csrf_token():
    token = session.get("_csrf_token")
    if token is None:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _require_csrf_token():
    expected = session.get("_csrf_token")
    submitted = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(submitted, expected):
        abort(400, description="The form expired. Reload the page and try again.")


@app.context_processor
def _store_context():
    cart = session.get("cart", {})
    wishlist = session.get("wishlist", [])
    wallet_balance_cents = session.get(
        "wallet_balance_cents", DEFAULT_BUDGET_CENTS
    )
    return {
        "cart_count": sum(
            quantity for _product_id, _size, quantity in _cart_lines(cart)
        ),
        "wallet_balance_cents": wallet_balance_cents,
        "wallet_balance": wallet_balance_cents / 100,
        "wishlist_count": len(wishlist) if isinstance(wishlist, list) else 0,
        "wishlist_ids": set(wishlist) if isinstance(wishlist, list) else set(),
        "csrf_token": _csrf_token,
    }


def _market_feed_or_preview():
    try:
        return load_market_feed()
    except MarketFeedError as error:
        app.logger.warning("Popular shoe feed unavailable: %s", error)
        return preview_feed(
            f"Live market data is unavailable ({error}). Showing preview shoes."
        )


def _catalog(market_feed):
    return {product["id"]: product for product in market_feed["products"]}


def _cart_lines(cart):
    if not isinstance(cart, dict):
        return
    for product_id, quantities in cart.items():
        if isinstance(quantities, dict):
            for size, quantity in quantities.items():
                yield (
                    product_id,
                    None if size == LEGACY_CART_SIZE_KEY else size,
                    quantity,
                )
        else:
            yield product_id, None, quantities


def _size_options(product):
    size_prices = product.get("size_prices", {})
    estimated_sizes = set(product.get("estimated_sizes", []))
    return [
        {
            "size": size,
            "price": size_prices[size],
            "estimated": size in estimated_sizes,
        }
        for size in MEN_SIZE_KEYS
        if size_prices.get(size) is not None
    ]


def _to_cents(price):
    return int(
        (Decimal(str(price)) * 100).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def _target_price_cents(value):
    try:
        price = Decimal(value)
    except (InvalidOperation, TypeError) as error:
        raise PriceAlertError("Enter a valid target price.") from error
    if not price.is_finite() or price <= 0 or price > Decimal("100000"):
        raise PriceAlertError(
            "The target price must be greater than $0 and at most $100,000."
        )
    target_cents = _to_cents(price)
    if target_cents < 1:
        raise PriceAlertError("The target price must be at least one cent.")
    return target_cents


def _form_return_target(product_id=None):
    return_to = request.form.get("return_to")
    if return_to == "detail" and product_id:
        return url_for("shoe_detail", product_id=product_id)

    targets = {
        "index": url_for("index"),
        "wishlist": url_for("wishlist"),
        "trending": url_for("trending"),
    }
    return targets.get(return_to, url_for("index"))


def _cart_items(catalog):
    items = []
    cart = session.get("cart", {})
    for product_id, size, quantity in _cart_lines(cart):
        product = catalog.get(product_id)
        if product is None:
            items.append(
                {
                    "id": product_id,
                    "name": "Pair no longer in catalog",
                    "brand": "",
                    "image_url": "",
                    "size": size,
                    "quantity": quantity,
                    "unit_price_cents": 0,
                    "line_total_cents": 0,
                    "unavailable": True,
                }
            )
            continue
        size_price = (
            product.get("size_prices", {}).get(size)
            if size is not None
            else product["price"]
        )
        unavailable = size_price is None
        unit_price_cents = 0 if unavailable else _to_cents(size_price)
        items.append(
            {
                **product,
                "size": size,
                "quantity": quantity,
                "unit_price_cents": unit_price_cents,
                "line_total_cents": unit_price_cents * quantity,
                "unavailable": unavailable,
            }
        )
    return items


def _closet_items(catalog):
    items = []
    for owned_item in session.get("closet", []):
        product = catalog.get(owned_item["product_id"], {})
        items.append(
            {
                **owned_item,
                "name": product.get("name", owned_item.get("name", "Shoe")),
                "brand": product.get("brand", owned_item.get("brand", "")),
                "image_url": product.get(
                    "image_url", owned_item.get("image_url", "")
                ),
                "image_credit": product.get(
                    "image_credit", owned_item.get("image_credit", "")
                ),
                "image_title": product.get(
                    "image_title", owned_item.get("image_title", "")
                ),
                "image_source_url": product.get(
                    "image_source_url", owned_item.get("image_source_url", "")
                ),
                "image_license": product.get(
                    "image_license", owned_item.get("image_license", "")
                ),
                "image_license_url": product.get(
                    "image_license_url", owned_item.get("image_license_url", "")
                ),
            }
        )
    return items


def _social_share_links(share_url, collection_type):
    if not share_url:
        return None
    title = f"Check out my Sole Therapy {collection_type}!"
    encoded_url = quote(share_url, safe="")
    encoded_text = quote(f"{title} {share_url}", safe="")
    return {
        "url": share_url,
        "facebook": (
            "https://www.facebook.com/sharer/sharer.php?u=" + encoded_url
        ),
        "whatsapp": "https://wa.me/?text=" + encoded_text,
        "x": (
            "https://x.com/intent/post?text="
            + quote(title, safe="")
            + "&url="
            + encoded_url
        ),
    }


def _make_share_link(collection_type, product_ids):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    database = _get_db()
    with database:
        database.execute(
            """
            INSERT INTO shared_collections
                (token_hash, collection_type, product_ids, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                token_hash,
                collection_type,
                json.dumps(product_ids),
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
    return url_for("shared_collection", token=token, _external=True)


def _trending_products(market_feed, period):
    catalog = _catalog(market_feed)
    duration = TRENDING_PERIODS[period][1]
    if duration is None:
        rows = _get_db().execute(
            """
            SELECT product_id, SUM(quantity) AS bought
            FROM purchase_events
            GROUP BY product_id
            ORDER BY bought DESC, product_id
            """
        ).fetchall()
    else:
        cutoff = (
            datetime.now(timezone.utc) - duration
        ).isoformat(timespec="seconds")
        rows = _get_db().execute(
            """
            SELECT product_id, SUM(quantity) AS bought
            FROM purchase_events
            WHERE purchased_at >= ?
            GROUP BY product_id
            ORDER BY bought DESC, product_id
            """,
            (cutoff,),
        ).fetchall()

    trending = []
    ranked_ids = set()
    for row in rows:
        product = catalog.get(row["product_id"])
        if product is None:
            continue
        trending.append(
            {**product, "purchase_count": row["bought"], "trend_type": "bought"}
        )
        ranked_ids.add(row["product_id"])
        if len(trending) == TRENDING_LIMIT:
            break

    sample_ids = session.get("trending_sample", [])
    if not isinstance(sample_ids, list):
        sample_ids = []
    sample_ids = list(dict.fromkeys(
        product_id for product_id in sample_ids if product_id in catalog
    ))
    sample_target = min(TRENDING_LIMIT, len(catalog))
    if len(sample_ids) < sample_target:
        candidates = [
            product_id
            for product_id in catalog
            if product_id not in sample_ids
        ]
        sample_ids.extend(
            random.sample(candidates, min(sample_target - len(sample_ids), len(candidates)))
        )
    session["trending_sample"] = sample_ids

    for product_id in sample_ids:
        if product_id in ranked_ids:
            continue
        trending.append(
            {
                **catalog[product_id],
                "purchase_count": 0,
                "trend_type": "discover",
            }
        )
        ranked_ids.add(product_id)
        if len(trending) == TRENDING_LIMIT:
            break
    return trending


@app.route("/", methods=["GET"])
def index():
    """Render the storefront with ranked market data or labeled preview shoes."""
    market_feed = _market_feed_or_preview()
    _log_activity("view", details="home")
    market_feed = {
        **market_feed,
        "products": [
            {**product, "size_options": _size_options(product)}
            for product in market_feed["products"]
        ],
    }
    return render_template(
        "index.html",
        market_feed=market_feed,
        show_search=True,
    )


@app.post("/activity/search")
def log_search_activity():
    _require_csrf_token()
    query = request.form.get("query", "").strip()[:100]
    category = request.form.get("category", "all").strip()[:32]
    era = request.form.get("era", "all").strip()[:16]
    details = f"query={query}; category={category}; era={era}"
    _log_activity("search", details=details)
    return "", 204


@app.route("/shoes/<product_id>", methods=["GET"])
def shoe_detail(product_id):
    """Show catalog details and any live, size-specific market quotes."""
    market_feed = _market_feed_or_preview()
    product = _catalog(market_feed).get(product_id)
    if product is None:
        abort(404)
    _log_activity("view", product_id, "shoe detail")

    size_prices = product.get("size_prices", {})
    estimated_sizes = set(product.get("estimated_sizes", []))
    size_quotes = [
        {
            "size": size,
            "price": size_prices.get(size),
            "estimated": size in estimated_sizes,
            "not_for_sale": (
                size in size_prices and size_prices[size] is None
            ),
        }
        for size in MEN_SIZE_KEYS
    ]
    return render_template(
        "shoe_detail.html",
        market_feed=market_feed,
        product=product,
        shoe_bio=generate_shoe_bio(product),
        size_quotes=size_quotes,
    )


@app.post("/price-alerts/<product_id>")
def create_price_alert(product_id):
    _require_csrf_token()
    market_feed = _market_feed_or_preview()
    product = _catalog(market_feed).get(product_id)
    if product is None:
        abort(404)

    try:
        email = validate_email_address(request.form.get("email", ""))
        target_price_cents = _target_price_cents(
            request.form.get("target_price", "")
        )
    except PriceAlertError as error:
        flash(str(error), "error")
        return redirect(url_for("shoe_detail", product_id=product_id))

    return render_template(
        "price_alert_success.html",
        market_feed=market_feed,
        product=product,
        email=email,
        target_price=Decimal(target_price_cents) / 100,
    )


@app.post("/cart/add/<product_id>")
def add_to_cart(product_id):
    _require_csrf_token()
    product = _catalog(_market_feed_or_preview()).get(product_id)
    if product is None:
        abort(404)
    size = request.form.get("size", "")
    size_price = product.get("size_prices", {}).get(size)
    if size not in MEN_SIZE_KEYS or size_price is None:
        flash("Choose a size with an available price before adding this shoe.", "error")
        return redirect(_form_return_target(product_id))

    _log_activity("add_to_cart", product_id, f"size={size}; quantity=1")
    cart = session.setdefault("cart", {})
    sizes = cart.get(product_id)
    if not isinstance(sizes, dict):
        sizes = (
            {LEGACY_CART_SIZE_KEY: sizes}
            if isinstance(sizes, int) and sizes > 0
            else {}
        )
        cart[product_id] = sizes
    sizes[size] = sizes.get(size, 0) + 1
    session.modified = True
    flash(
        f"{product['name']} size {size} added to your pretend cart.",
        "success",
    )
    return redirect(_form_return_target(product_id))


@app.route("/cart", methods=["GET"])
def cart():
    market_feed = _market_feed_or_preview()
    _log_activity("view", details="cart")
    items = _cart_items(_catalog(market_feed))
    total_cents = sum(item["line_total_cents"] for item in items)
    return render_template(
        "cart.html",
        market_feed=market_feed,
        items=items,
        total_cents=total_cents,
    )


@app.post("/cart/remove/<product_id>")
def remove_from_cart(product_id):
    _require_csrf_token()
    cart_items = session.get("cart", {})
    removed = False
    if isinstance(cart_items, dict) and product_id in cart_items:
        size = request.form.get("size")
        quantities = cart_items[product_id]
        if isinstance(quantities, dict):
            if size is None and LEGACY_CART_SIZE_KEY in quantities:
                del quantities[LEGACY_CART_SIZE_KEY]
                removed = True
            elif size in quantities:
                del quantities[size]
                removed = True
            elif size is None:
                del cart_items[product_id]
                removed = True
            if not quantities and product_id in cart_items:
                del cart_items[product_id]
        else:
            del cart_items[product_id]
            removed = True
    if removed:
        _log_activity(
            "remove_from_cart",
            product_id,
            f"size={request.form.get('size', '')}",
        )
        session.modified = True
        flash("The shoe was removed from your cart.", "success")
    return redirect(url_for("cart"))


@app.post("/checkout")
def checkout():
    _require_csrf_token()
    cart = session.get("cart", {})
    cart_lines = list(_cart_lines(cart))
    if not cart_lines:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))

    catalog = _catalog(_market_feed_or_preview())
    unavailable = [
        (product_id, size)
        for product_id, size, _quantity in cart_lines
        if product_id not in catalog
        or (
            size is not None
            and catalog[product_id].get("size_prices", {}).get(size) is None
        )
    ]
    if unavailable:
        flash(
            "Some cart items or sizes are no longer available. "
            "Remove them to continue.",
            "error",
        )
        return redirect(url_for("cart"))

    purchases = []
    total_cents = 0
    for product_id, size, quantity in cart_lines:
        product = catalog[product_id]
        size_price = (
            product.get("size_prices", {}).get(size)
            if size is not None
            else product["price"]
        )
        unit_price_cents = _to_cents(size_price)
        total_cents += unit_price_cents * quantity
        purchases.append(
            (product_id, size, quantity, unit_price_cents, product)
        )

    wallet_cents = session.get("wallet_balance_cents", DEFAULT_BUDGET_CENTS)
    if total_cents > wallet_cents:
        flash("Your pretend wallet does not have enough for this cart.", "error")
        return redirect(url_for("cart"))

    purchased_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    database = _get_db()
    try:
        with database:
            database.executemany(
                """
                INSERT INTO purchase_events
                    (product_id, quantity, unit_price_cents, purchased_at)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (product_id, quantity, unit_price_cents, purchased_at)
                    for product_id, _size, quantity, unit_price_cents, _product
                    in purchases
                ],
            )
    except sqlite3.Error:
        app.logger.exception("Could not save the pretend purchase.")
        flash("Your purchase could not be saved. Please try again.", "error")
        return redirect(url_for("cart"))

    try:
        for product_id, size, quantity, _price, _product in purchases:
            _log_activity(
                "purchase",
                product_id,
                f"size={size or ''}; quantity={quantity}",
            )
    except OSError:
        app.logger.exception(
            "The pretend purchase succeeded, but activity logging failed."
        )
        flash(
            "Your purchase succeeded, but its activity could not be logged.",
            "error",
        )

    closet = session.setdefault("closet", [])
    for product_id, size, quantity, unit_price_cents, product in purchases:
        for _ in range(quantity):
            closet.append(
                {
                    "purchase_id": secrets.token_urlsafe(12),
                    "product_id": product_id,
                    "size": size,
                    "name": product["name"],
                    "brand": product["brand"],
                    "image_url": product["image_url"],
                    "image_credit": product.get("image_credit", ""),
                    "image_title": product.get("image_title", ""),
                    "image_source_url": product.get("image_source_url", ""),
                    "image_license": product.get("image_license", ""),
                    "image_license_url": product.get("image_license_url", ""),
                    "price_cents": unit_price_cents,
                }
            )
    session["wallet_balance_cents"] = wallet_cents - total_cents
    session["cart"] = {}
    session.pop("trending_sample", None)
    session.modified = True
    flash("Your pretend purchase is complete. Enjoy the new pair!", "success")
    return redirect(url_for("closet"))


@app.route("/closet", methods=["GET"])
def closet():
    market_feed = _market_feed_or_preview()
    _log_activity("view", details="closet")
    share = session.pop("created_share", None)
    share_links = None
    if share and share.get("collection_type") == "closet":
        share_links = _social_share_links(share["url"], "virtual closet")
    return render_template(
        "closet.html",
        market_feed=market_feed,
        items=_closet_items(_catalog(market_feed)),
        share_links=share_links,
    )


@app.post("/closet/return/<purchase_id>")
def return_from_closet(purchase_id):
    _require_csrf_token()
    closet_items = session.get("closet", [])
    owned_item = next(
        (item for item in closet_items if item["purchase_id"] == purchase_id),
        None,
    )
    if owned_item is None:
        abort(404)
    _log_activity(
        "return",
        owned_item["product_id"],
        f"size={owned_item.get('size', '')}",
    )
    closet_items.remove(owned_item)
    session["wallet_balance_cents"] = (
        session.get("wallet_balance_cents", DEFAULT_BUDGET_CENTS)
        + owned_item["price_cents"]
    )
    session.modified = True
    flash(f"{owned_item['name']} returned to your pretend wallet.", "success")
    return redirect(url_for("closet"))


@app.route("/wishlist", methods=["GET"])
def wishlist():
    market_feed = _market_feed_or_preview()
    _log_activity("view", details="wishlist")
    catalog = _catalog(market_feed)
    share = session.pop("created_share", None)
    share_links = None
    if share and share.get("collection_type") == "wishlist":
        share_links = _social_share_links(share["url"], "wishlist")
    products = []
    for product_id in session.get("wishlist", []):
        product = catalog.get(product_id)
        if product is None:
            products.append(
                {
                    "id": product_id,
                    "name": "Pair no longer in catalog",
                    "brand": "",
                    "category": "lifestyle",
                    "image_url": "",
                    "description": "Remove this unavailable saved pair.",
                    "unavailable": True,
                }
            )
        else:
            products.append({**product, "unavailable": False})
    return render_template(
        "wishlist.html",
        market_feed=market_feed,
        products=products,
        share_links=share_links,
    )


@app.post("/wishlist/toggle/<product_id>")
def toggle_wishlist(product_id):
    _require_csrf_token()
    product = _catalog(_market_feed_or_preview()).get(product_id)
    wishlist_ids = session.setdefault("wishlist", [])
    if product is None and product_id not in wishlist_ids:
        abort(404)
    if product_id in wishlist_ids:
        wishlist_ids.remove(product_id)
        name = product["name"] if product else "Unavailable pair"
        flash(f"{name} removed from your wishlist.", "success")
    else:
        wishlist_ids.append(product_id)
        flash(f"{product['name']} saved to your wishlist.", "success")
    session.modified = True
    return redirect(_form_return_target(product_id))


@app.post("/share/<collection_type>")
def create_share(collection_type):
    _require_csrf_token()
    if collection_type == "closet":
        product_ids = [
            item["product_id"] for item in session.get("closet", [])
        ]
    elif collection_type == "wishlist":
        product_ids = list(session.get("wishlist", []))
    else:
        abort(404)

    if not product_ids:
        flash("Add a shoe to this collection before sharing it.", "error")
        return redirect(url_for(collection_type))

    share_url = _make_share_link(collection_type, product_ids)
    session["created_share"] = {
        "collection_type": collection_type,
        "url": share_url,
    }
    return redirect(url_for(collection_type))


@app.route("/shared/<token>", methods=["GET"])
def shared_collection(token):
    if len(token) > 128:
        abort(404)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    share = _get_db().execute(
        """
        SELECT collection_type, product_ids
        FROM shared_collections
        WHERE token_hash = ?
        """,
        (token_hash,),
    ).fetchone()
    if share is None:
        abort(404)

    market_feed = _market_feed_or_preview()
    _log_activity("view", details=f"shared {share['collection_type']}")
    catalog = _catalog(market_feed)
    products = [
        catalog[product_id]
        for product_id in json.loads(share["product_ids"])
        if product_id in catalog
    ]
    return render_template(
        "shared_collection.html",
        market_feed=market_feed,
        collection_type=share["collection_type"],
        products=products,
    )


@app.route("/trending", methods=["GET"])
def trending():
    period = request.args.get("period", "30d")
    if period not in TRENDING_PERIODS:
        abort(400, description="Choose one of the available trending periods.")
    market_feed = _market_feed_or_preview()
    _log_activity("view", details=f"trending period={period}")
    return render_template(
        "trending.html",
        market_feed=market_feed,
        period=period,
        period_label=TRENDING_PERIODS[period][0],
        period_options=TRENDING_PERIODS,
        products=_trending_products(market_feed, period),
    )


@app.route("/archetypes")
def archetypes():
    items = session.get("closet", [])
    summary = summarize_closet(items)

    return render_template(
        "archetypes.html",
        summary=summary,
        pairs_kept=len(items),
    )

@app.get("/raffles")
def raffles():
    market_feed = _market_feed_or_preview()
    catalog = _catalog(market_feed)

    _log_activity("view", details="raffles")
    user_id = session["activity_user_id"]

    database = open_raffle_database(app.config["DATABASE_PATH"])
    try:
        rows = database.execute(
            """
            SELECT raffle_id, shoe_id, drawn, winner_user_id
            FROM raffles
            ORDER BY raffle_id DESC
            """
        ).fetchall()

        raffle_list = []
        for row in rows:
            product = catalog.get(row["shoe_id"])
            if product is None:
                continue

            raffle = dict(row)
            raffle["product"] = product
            raffle["drawn"] = bool(row["drawn"])
            raffle["is_winner"] = row["winner_user_id"] == user_id
            raffle["entry_count"] = database.execute(
                "SELECT COUNT(*) FROM raffle_entries WHERE raffle_id = ?",
                (row["raffle_id"],),
            ).fetchone()[0]
            raffle["has_entered"] = database.execute(
                """
                SELECT 1 FROM raffle_entries
                WHERE raffle_id = ? AND user_id = ?
                """,
                (row["raffle_id"], user_id),
            ).fetchone() is not None
            raffle_list.append(raffle)
    finally:
        database.close()

    return render_template("raffles.html", raffles=raffle_list)

@app.post("/raffles/<int:raffle_id>/enter")
def enter_raffle_route(raffle_id):
    _require_csrf_token()
    _log_activity("view", details=f"enter raffle {raffle_id}")

    try:
        entered = enter_raffle(
            session["activity_user_id"],
            raffle_id,
            database_path=app.config["DATABASE_PATH"],
        )
    except ValueError as error:
        flash(str(error), "error")
    except sqlite3.Error:
        app.logger.exception("Could not save the raffle entry.")
        flash("Your raffle entry could not be saved. Please try again.", "error")
    else:
        if entered:
            flash("You are entered in the raffle!", "success")
        else:
            flash("You have already entered this raffle.", "error")

    return redirect(url_for("raffles"))

@app.cli.command("create-raffle")
@click.argument("product_id")
def create_raffle_command(product_id):
    product = _catalog(_market_feed_or_preview()).get(product_id)
    if product is None:
        raise click.ClickException(f"Unknown shoe: {product_id}")

    raffle_id = create_raffle(
        product_id,
        database_path=app.config["DATABASE_PATH"],
    )
    click.echo(f"Created raffle {raffle_id} for {product['name']}.")


@app.cli.command("draw-raffle")
@click.argument("raffle_id", type=int)
def draw_raffle_command(raffle_id):
    try:
        result = draw_raffle_winner(
            raffle_id,
            database_path=app.config["DATABASE_PATH"],
        )
    except ValueError as error:
        raise click.ClickException(str(error)) from error

    if result is None:
        click.echo("Raffle drawn with no entries.")
    else:
        click.echo(f"Winner for raffle {raffle_id}: {result['winner']}")


def main():
    app.run(host="127.0.0.1", port=5052, debug=True)


if __name__ == "__main__":
    main()
