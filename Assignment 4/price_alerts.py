"""Official-retailer price checks and email delivery for Buy It IRL alerts."""

import ipaddress
import json
import os
import re
import smtplib
import ssl
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)


DEFAULT_OFFICIAL_RETAILER_DOMAINS = (
    "adidas.com",
    "asics.com",
    "converse.com",
    "dickssportinggoods.com",
    "finishline.com",
    "footlocker.com",
    "hoka.com",
    "jdsports.com",
    "newbalance.com",
    "nike.com",
    "puma.com",
    "reebok.com",
    "saucony.com",
    "underarmour.com",
    "vans.com",
    "zappos.com",
)
MAX_RETAILER_PAGE_BYTES = 2_000_000
RETAILER_TIMEOUT_SECONDS = 10
MAX_EMAIL_LENGTH = 254
IGNORED_PRODUCT_WORDS = {
    "air",
    "basketball",
    "for",
    "in",
    "men",
    "mens",
    "new",
    "of",
    "on",
    "road",
    "running",
    "shoe",
    "shoes",
    "sneaker",
    "sneakers",
    "the",
    "to",
    "unisex",
    "with",
    "women",
    "womens",
}
COLOR_WORDS = {
    "beige",
    "black",
    "blue",
    "brown",
    "cream",
    "green",
    "grey",
    "gray",
    "ivory",
    "orange",
    "pink",
    "purple",
    "red",
    "strata",
    "tan",
    "white",
    "yellow",
}


class PriceAlertError(ValueError):
    """Raised when a retailer price or email alert cannot be processed."""


@dataclass(frozen=True)
class RetailerListing:
    name: str
    price: Decimal


class _StructuredDataParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self._active_script = False
        self._script_parts = []
        self.json_ld_documents = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "script":
            return
        attributes = dict(attrs)
        if attributes.get("type", "").split(";", 1)[0].strip().lower() == (
            "application/ld+json"
        ):
            self._active_script = True
            self._script_parts = []

    def handle_data(self, data):
        if self._active_script:
            self._script_parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._active_script:
            self.json_ld_documents.append("".join(self._script_parts))
            self._active_script = False
            self._script_parts = []


def validate_email_address(email):
    email = email.strip()
    if (
        len(email) > MAX_EMAIL_LENGTH
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    ):
        raise PriceAlertError("Enter a valid email address.")
    return email


def allowed_retailer_domains():
    configured = os.environ.get("PRICE_ALERT_ALLOWED_DOMAINS", "").strip()
    if not configured:
        return DEFAULT_OFFICIAL_RETAILER_DOMAINS
    return tuple(
        domain.strip().lower().lstrip(".")
        for domain in configured.split(",")
        if domain.strip()
    )


def validate_official_retailer_url(url, allowed_domains=None):
    url = url.strip()
    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or "").rstrip(".").lower()
        port = parsed.port
    except ValueError as error:
        raise PriceAlertError(
            "Enter a valid HTTPS product URL from an approved retailer."
        ) from error

    if (
        parsed.scheme.lower() != "https"
        or not hostname
        or parsed.path in ("", "/")
        or parsed.username
        or parsed.password
        or port not in (None, 443)
    ):
        raise PriceAlertError(
            "Enter a valid HTTPS product URL from an approved retailer."
        )
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        raise PriceAlertError(
            "Enter a valid HTTPS product URL from an approved retailer."
        )

    domains = (
        allowed_retailer_domains()
        if allowed_domains is None
        else allowed_domains
    )
    if not any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in domains
    ):
        raise PriceAlertError(
            "Use a product URL on an approved official retailer domain."
        )
    return url


class _AllowedRedirectHandler(HTTPRedirectHandler):
    def __init__(self, allowed_domains):
        super().__init__()
        self.allowed_domains = allowed_domains

    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        destination = urljoin(request.full_url, new_url)
        validate_official_retailer_url(destination, self.allowed_domains)
        return super().redirect_request(
            request, file_pointer, code, message, headers, destination
        )


def _tokenize(value):
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def _product_name_matches(expected_name, expected_brand, actual_name):
    actual_words = _tokenize(actual_name)
    brand_words = _tokenize(expected_brand)
    if not brand_words or not brand_words.issubset(actual_words):
        return False

    expected_words = _tokenize(expected_name) - brand_words - IGNORED_PRODUCT_WORDS
    model_words = expected_words - COLOR_WORDS
    if not model_words:
        model_words = expected_words
    return model_words.issubset(actual_words)


def _product_nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from _product_nodes(item)
        return
    if not isinstance(value, dict):
        return

    product_types = value.get("@type", [])
    if isinstance(product_types, str):
        product_types = [product_types]
    product_types = [
        str(product_type).rsplit("/", 1)[-1].rsplit("#", 1)[-1]
        for product_type in product_types
    ]
    if "Product" in product_types and isinstance(value.get("name"), str):
        yield value

    for key in ("@graph", "mainEntity", "itemListElement"):
        yield from _product_nodes(value.get(key))


def _offer_prices(offers):
    if isinstance(offers, dict):
        offers = [offers]
    if not isinstance(offers, list):
        return

    for offer in offers:
        if not isinstance(offer, dict):
            continue
        availability = str(offer.get("availability", "")).lower()
        if not any(
            status in availability
            for status in (
                "instock",
                "limitedavailability",
                "onlineonly",
                "instoreonly",
                "preorder",
            )
        ):
            continue

        currency = str(offer.get("priceCurrency", "")).upper()
        price = offer.get("price")
        if price is None:
            price = offer.get("lowPrice")
        if price is None:
            specifications = offer.get("priceSpecification", [])
            if isinstance(specifications, dict):
                specifications = [specifications]
            for specification in specifications:
                if (
                    isinstance(specification, dict)
                    and str(specification.get("priceCurrency", "")).upper()
                    == "USD"
                ):
                    price = specification.get("price")
                    currency = "USD"
                    break
        if currency != "USD" or price is None:
            continue
        try:
            amount = Decimal(str(price))
        except InvalidOperation:
            continue
        if amount.is_finite() and amount > 0:
            yield amount


def _listing_from_html(html, expected_name, expected_brand):
    parser = _StructuredDataParser()
    parser.feed(html)
    parser.close()

    for document in parser.json_ld_documents:
        try:
            payload = json.loads(document)
        except json.JSONDecodeError:
            continue
        for product in _product_nodes(payload):
            if not _product_name_matches(
                expected_name, expected_brand, product["name"]
            ):
                continue
            for price in _offer_prices(product.get("offers")):
                return RetailerListing(product["name"], price)

    raise PriceAlertError(
        "The approved retailer page did not expose a matching available USD price."
    )


def fetch_retailer_listing(
    retailer_url,
    expected_name,
    expected_brand,
    allowed_domains=None,
):
    domains = tuple(
        allowed_retailer_domains()
        if allowed_domains is None
        else allowed_domains
    )
    retailer_url = validate_official_retailer_url(retailer_url, domains)
    request = Request(
        retailer_url,
        headers={
            "Accept": "text/html,application/xhtml+xml",
            "User-Agent": "SoleTherapyPriceAlert/1.0",
        },
    )
    opener = build_opener(_AllowedRedirectHandler(domains))
    try:
        with opener.open(request, timeout=RETAILER_TIMEOUT_SECONDS) as response:
            content = response.read(MAX_RETAILER_PAGE_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except PriceAlertError:
        raise
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as error:
        raise PriceAlertError("Could not retrieve the approved retailer page.") from error

    if len(content) > MAX_RETAILER_PAGE_BYTES:
        raise PriceAlertError("The retailer page is larger than the allowed limit.")
    try:
        html = content.decode(charset, errors="replace")
    except LookupError:
        html = content.decode("utf-8", errors="replace")
    return _listing_from_html(html, expected_name, expected_brand)


def email_delivery_is_configured():
    username = os.environ.get("SMTP_USERNAME", "")
    password = os.environ.get("SMTP_PASSWORD", "")
    sender = os.environ.get("SMTP_FROM") or username
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError:
        return False
    try:
        validate_email_address(sender)
    except PriceAlertError:
        return False
    return bool(
        os.environ.get("SMTP_HOST")
        and sender
        and bool(username) == bool(password)
        and 1 <= port <= 65535
    )


def send_price_alert_email(
    recipient,
    product_name,
    current_price,
    target_price,
    retailer_url,
):
    host = os.environ.get("SMTP_HOST", "").strip()
    sender = (
        os.environ.get("SMTP_FROM")
        or os.environ.get("SMTP_USERNAME")
        or ""
    ).strip()
    username = os.environ.get("SMTP_USERNAME", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "")
    if not host or not sender:
        raise PriceAlertError(
            "SMTP_HOST and SMTP_FROM (or SMTP_USERNAME) must be configured."
        )
    if bool(username) != bool(password):
        raise PriceAlertError(
            "Configure both SMTP_USERNAME and SMTP_PASSWORD, or neither."
        )
    recipient = validate_email_address(recipient)
    sender = validate_email_address(sender)
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError as error:
        raise PriceAlertError("SMTP_PORT must be a valid port number.") from error

    message = EmailMessage()
    message["Subject"] = f"Sole Therapy price alert: {product_name}"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"{product_name} is listed at ${Decimal(current_price):.2f}, "
        f"which meets your target of ${Decimal(target_price):.2f}.\n\n"
        f"Buy it from the official retailer: {retailer_url}\n\n"
        "This alert does not purchase the shoe. Visit the retailer to confirm "
        "availability, size, shipping, and final price."
    )

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            if username:
                server.login(username, password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise PriceAlertError("The price-alert email could not be delivered.") from error
