import json
import unittest
from decimal import Decimal
from email.message import EmailMessage
from unittest.mock import MagicMock, patch
from urllib.request import Request

from price_alerts import (
    PriceAlertError,
    _AllowedRedirectHandler,
    _listing_from_html,
    send_price_alert_email,
    validate_email_address,
    validate_official_retailer_url,
)


class PriceAlertValidationTests(unittest.TestCase):
    def test_accepts_https_urls_on_approved_domains_and_subdomains(self):
        url = "https://www.nike.com/t/free-running-shoe"

        self.assertEqual(
            validate_official_retailer_url(
                url,
                allowed_domains=("nike.com",),
            ),
            url,
        )

    def test_rejects_unapproved_hosts_and_unsafe_url_forms(self):
        unsafe_urls = [
            "http://www.nike.com/product",
            "https://nike.com.example.org/product",
            "https://nike.com@evil.example/product",
            "https://127.0.0.1/product",
            "https://www.nike.com:444/product",
            "https://www.nike.com",
        ]

        for url in unsafe_urls:
            with self.subTest(url=url):
                with self.assertRaises(PriceAlertError):
                    validate_official_retailer_url(
                        url,
                        allowed_domains=("nike.com",),
                    )

    def test_redirect_handler_rejects_redirects_outside_allowlist(self):
        handler = _AllowedRedirectHandler(("nike.com",))
        request = Request("https://www.nike.com/product")

        with self.assertRaises(PriceAlertError):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://127.0.0.1/private",
            )

    def test_requires_a_valid_email_address(self):
        self.assertEqual(
            validate_email_address("buyer@example.com"),
            "buyer@example.com",
        )
        for email in ("", "not-an-email", "buyer @example.com"):
            with self.subTest(email=email):
                with self.assertRaises(PriceAlertError):
                    validate_email_address(email)


class RetailerStructuredPriceTests(unittest.TestCase):
    def test_reads_matching_in_stock_usd_offer_from_json_ld(self):
        document = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": "Nike Free RN Flyknit Men's Running Shoe",
            "offers": {
                "@type": "Offer",
                "price": "129.99",
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock",
            },
        }
        html = (
            '<script type="application/ld+json">'
            + json.dumps(document)
            + "</script>"
        )

        listing = _listing_from_html(
            html,
            "Nike Free RN Flyknit",
            "Nike",
        )

        self.assertEqual(listing.name, document["name"])
        self.assertEqual(listing.price, Decimal("129.99"))

    def test_ignores_wrong_products_out_of_stock_and_non_usd_offers(self):
        documents = [
            {
                "@type": "Product",
                "name": "Nike Air Max 90",
                "offers": {
                    "price": "100",
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                },
            },
            {
                "@type": "Product",
                "name": "Nike Free RN Flyknit",
                "offers": {
                    "price": "100",
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/OutOfStock",
                },
            },
            {
                "@type": "Product",
                "name": "Nike Free RN Flyknit",
                "offers": {
                    "price": "100",
                    "priceCurrency": "CAD",
                    "availability": "https://schema.org/InStock",
                },
            },
        ]
        html = "".join(
            '<script type="application/ld+json">'
            + json.dumps(document)
            + "</script>"
            for document in documents
        )

        with self.assertRaises(PriceAlertError):
            _listing_from_html(html, "Nike Free RN Flyknit", "Nike")


class PriceAlertEmailTests(unittest.TestCase):
    @patch.dict(
        "os.environ",
        {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_FROM": "alerts@example.com",
            "SMTP_USERNAME": "alerts@example.com",
            "SMTP_PASSWORD": "test-password",
        },
        clear=True,
    )
    @patch("price_alerts.smtplib.SMTP")
    def test_sends_email_using_starttls(self, smtp_class):
        smtp = MagicMock()
        smtp.__enter__.return_value = smtp
        smtp_class.return_value = smtp

        send_price_alert_email(
            "buyer@example.com",
            "Nike Free RN Flyknit",
            Decimal("129.99"),
            Decimal("150"),
            "https://www.nike.com/t/free-running-shoe",
        )

        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("alerts@example.com", "test-password")
        smtp.send_message.assert_called_once()
        message = smtp.send_message.call_args.args[0]
        self.assertIsInstance(message, EmailMessage)
        self.assertEqual(message["To"], "buyer@example.com")
        self.assertIn("$129.99", message.get_content())
        self.assertIn("does not purchase the shoe", message.get_content())

    @patch.dict("os.environ", {}, clear=True)
    def test_refuses_to_send_without_smtp_configuration(self):
        with self.assertRaises(PriceAlertError):
            send_price_alert_email(
                "buyer@example.com",
                "Nike Free RN Flyknit",
                Decimal("129.99"),
                Decimal("150"),
                "https://www.nike.com/t/free-running-shoe",
            )


if __name__ == "__main__":
    unittest.main()
