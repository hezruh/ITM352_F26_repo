import datetime
import re
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from Assignment4Program import app, check_all_price_alerts
from price_alerts import PriceAlertError, RetailerListing
from popular_shoes import preview_feed


class StorefrontStateTests(unittest.TestCase):
    def setUp(self):
        self.database_directory = tempfile.TemporaryDirectory()
        self.previous_database_path = app.config["DATABASE_PATH"]
        app.config["DATABASE_PATH"] = str(
            Path(self.database_directory.name) / "storefront.sqlite3"
        )
        self.activity_log_patcher = patch(
            "Assignment4Program.data_analysis.log_user_event"
        )
        self.activity_log = self.activity_log_patcher.start()
        self.addCleanup(self.activity_log_patcher.stop)
        self.client = app.test_client()
        self.shoe_id = preview_feed()["products"][0]["id"]
        self.shoe_size = "9"

    def tearDown(self):
        app.config["DATABASE_PATH"] = self.previous_database_path
        self.database_directory.cleanup()

    def csrf_token(self, client=None):
        client = client or self.client
        response = client.get("/")
        match = re.search(
            r'name="csrf_token" value="([^"]+)"',
            response.get_data(as_text=True),
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def post(self, url, client=None, **data):
        client = client or self.client
        return client.post(
            url,
            data={"csrf_token": self.csrf_token(client), **data},
            follow_redirects=True,
        )

    def test_activity_logging_tracks_search_and_shopping_events(self):
        self.client.get(f"/shoes/{self.shoe_id}")
        with self.client.session_transaction() as browser_session:
            visitor_id = browser_session["activity_user_id"]

        self.post(
            "/activity/search",
            query="runner",
            category="running",
            era="2020s",
        )
        self.post(f"/cart/add/{self.shoe_id}", size=self.shoe_size)
        self.post(
            f"/cart/remove/{self.shoe_id}",
            size=self.shoe_size,
        )
        self.post(f"/cart/add/{self.shoe_id}", size=self.shoe_size)
        self.post("/checkout")
        with self.client.session_transaction() as browser_session:
            purchase_id = browser_session["closet"][0]["purchase_id"]
        self.post(f"/closet/return/{purchase_id}")

        self.activity_log.assert_any_call(
            visitor_id,
            "view",
            self.shoe_id,
            "shoe detail",
        )
        self.activity_log.assert_any_call(
            visitor_id,
            "search",
            None,
            "query=runner; category=running; era=2020s",
        )
        self.activity_log.assert_any_call(
            visitor_id,
            "add_to_cart",
            self.shoe_id,
            f"size={self.shoe_size}; quantity=1",
        )
        self.activity_log.assert_any_call(
            visitor_id,
            "remove_from_cart",
            self.shoe_id,
            f"size={self.shoe_size}",
        )
        self.activity_log.assert_any_call(
            visitor_id,
            "purchase",
            self.shoe_id,
            f"size={self.shoe_size}; quantity=1",
        )
        self.activity_log.assert_any_call(
            visitor_id,
            "return",
            self.shoe_id,
            f"size={self.shoe_size}",
        )

    def test_cart_checkout_wallet_closet_and_return(self):
        self.post(f"/cart/add/{self.shoe_id}", size=self.shoe_size)
        cart_page = self.client.get("/cart").get_data(as_text=True)
        self.assertIn("Nike Free RN Flyknit", cart_page)
        self.assertIn("US 9", cart_page)
        self.assertIn("$165.00", cart_page)

        closet_page = self.post("/checkout").get_data(as_text=True)
        self.assertIn("Your virtual closet", closet_page)
        self.assertIn("Nike Free RN Flyknit", closet_page)
        self.assertIn("Men's US size 9", closet_page)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["wallet_balance_cents"], 233_500)
            self.assertEqual(len(browser_session["closet"]), 1)
            self.assertEqual(browser_session["closet"][0]["size"], "9")
            purchase_id = browser_session["closet"][0]["purchase_id"]
            self.assertNotIn("trending_sample", browser_session)

        returned_page = self.post(
            f"/closet/return/{purchase_id}"
        ).get_data(as_text=True)
        self.assertIn("returned to your pretend wallet", returned_page)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["wallet_balance_cents"], 250_000)
            self.assertEqual(browser_session["closet"], [])

    def test_detail_page_adds_shoe_and_stays_on_detail_page(self):
        detail_url = f"/shoes/{self.shoe_id}"
        detail_page = self.client.get(detail_url).get_data(as_text=True)
        self.assertIn("Choose a size below", detail_page)
        self.assertIn('name="size" value="9"', detail_page)

        result = self.post(
            f"/cart/add/{self.shoe_id}",
            size=self.shoe_size,
            return_to="detail",
        )
        self.assertEqual(result.request.path, detail_url)
        self.assertIn("Nike Free RN Flyknit", result.get_data(as_text=True))
        self.assertIn("added to your pretend cart", result.get_data(as_text=True))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(
                browser_session["cart"][self.shoe_id][self.shoe_size],
                1,
            )

    def test_budget_prevents_checkout_and_cart_can_be_removed(self):
        with self.client.session_transaction() as browser_session:
            browser_session["wallet_balance_cents"] = 100

        self.post(f"/cart/add/{self.shoe_id}", size=self.shoe_size)
        result = self.post("/checkout")
        self.assertIn("wallet does not have enough", result.get_data(as_text=True))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(
                browser_session["cart"][self.shoe_id][self.shoe_size],
                1,
            )
            self.assertEqual(browser_session.get("closet", []), [])

        self.post(
            f"/cart/remove/{self.shoe_id}",
            size=self.shoe_size,
        )
        self.assertIn("Your cart is waiting", self.client.get("/cart").get_data(as_text=True))

    def test_unavailable_cart_items_remain_visible_and_removable(self):
        with self.client.session_transaction() as browser_session:
            browser_session["cart"] = {"removed-from-catalog": 1}

        cart_page = self.client.get("/cart").get_data(as_text=True)
        self.assertIn("Pair no longer in catalog", cart_page)
        self.assertIn("Unavailable", cart_page)
        checkout_page = self.post("/checkout").get_data(as_text=True)
        self.assertIn("Some cart items or sizes are no longer available", checkout_page)

        self.post("/cart/remove/removed-from-catalog")
        self.assertIn("Your cart is waiting", self.client.get("/cart").get_data(as_text=True))

    def test_add_to_cart_requires_a_size_with_a_price(self):
        response = self.post(
            f"/cart/add/{self.shoe_id}",
            size="6",
            return_to="detail",
        )

        self.assertIn(
            "Choose a size with an available price",
            response.get_data(as_text=True),
        )
        with self.client.session_transaction() as browser_session:
            self.assertNotIn("cart", browser_session)

    def test_price_alert_saves_and_is_visible_to_its_browser(self):
        response = self.post(
            f"/price-alerts/{self.shoe_id}",
            email="buyer@example.com",
            target_price="150.00",
            retailer_url="https://www.nike.com/t/free-running-shoe",
        )

        self.assertIn("price alert is saved", response.get_data(as_text=True))
        self.assertIn("buyer@example.com", response.get_data(as_text=True))
        self.assertIn("$150.00", response.get_data(as_text=True))
        with self.client.session_transaction() as browser_session:
            owner_token = browser_session["price_alert_owner"]
        friend_page = app.test_client().get(f"/shoes/{self.shoe_id}")
        self.assertNotIn("buyer@example.com", friend_page.get_data(as_text=True))
        self.assertTrue(owner_token)

    def test_price_alert_checker_emails_at_exact_target_price(self):
        self.post(
            f"/price-alerts/{self.shoe_id}",
            email="buyer@example.com",
            target_price="150.00",
            retailer_url="https://www.nike.com/t/free-running-shoe",
        )
        listing = RetailerListing(
            "Nike Free RN Flyknit Men's Running Shoe",
            Decimal("150.00"),
        )

        with (
            patch(
                "Assignment4Program.fetch_retailer_listing",
                return_value=listing,
            ) as fetch_listing,
            patch("Assignment4Program.send_price_alert_email") as send_email,
            app.app_context(),
        ):
            result = check_all_price_alerts()

        self.assertEqual(result, {"checked": 1, "sent": 1, "failed": 0})
        fetch_listing.assert_called_once()
        send_email.assert_called_once_with(
            "buyer@example.com",
            "Nike Free RN Flyknit",
            Decimal("150.00"),
            Decimal("150"),
            "https://www.nike.com/t/free-running-shoe",
        )
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        row = connection.execute(
            "SELECT active, last_price_cents, notified_at "
            "FROM price_alerts"
        ).fetchone()
        connection.close()
        self.assertEqual(row[0], 0)
        self.assertEqual(row[1], 15000)
        self.assertTrue(row[2])

    def test_price_alert_checker_keeps_alert_active_above_target(self):
        self.post(
            f"/price-alerts/{self.shoe_id}",
            email="buyer@example.com",
            target_price="150.00",
            retailer_url="https://www.nike.com/t/free-running-shoe",
        )
        listing = RetailerListing(
            "Nike Free RN Flyknit Men's Running Shoe",
            Decimal("175.00"),
        )

        with (
            patch(
                "Assignment4Program.fetch_retailer_listing",
                return_value=listing,
            ),
            patch("Assignment4Program.send_price_alert_email") as send_email,
            app.app_context(),
        ):
            result = check_all_price_alerts()

        send_email.assert_not_called()
        self.assertEqual(result, {"checked": 1, "sent": 0, "failed": 0})
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        row = connection.execute(
            "SELECT active, last_price_cents, notified_at "
            "FROM price_alerts"
        ).fetchone()
        connection.close()
        self.assertEqual(row, (1, 17500, None))

    def test_price_alert_checker_retries_after_email_delivery_error(self):
        self.post(
            f"/price-alerts/{self.shoe_id}",
            email="buyer@example.com",
            target_price="150.00",
            retailer_url="https://www.nike.com/t/free-running-shoe",
        )
        listing = RetailerListing(
            "Nike Free RN Flyknit Men's Running Shoe",
            Decimal("140.00"),
        )

        with (
            patch(
                "Assignment4Program.fetch_retailer_listing",
                return_value=listing,
            ),
            patch(
                "Assignment4Program.send_price_alert_email",
                side_effect=PriceAlertError("Delivery is not configured."),
            ),
            app.app_context(),
        ):
            result = check_all_price_alerts()

        self.assertEqual(result, {"checked": 1, "sent": 0, "failed": 1})
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        row = connection.execute(
            "SELECT active, last_price_cents, last_error, notified_at "
            "FROM price_alerts"
        ).fetchone()
        connection.close()
        self.assertEqual(row, (1, 14000, "Delivery is not configured.", None))

    def test_price_alert_rejects_bad_email_price_and_retailer_url(self):
        invalid_forms = [
            {
                "email": "not-an-email",
                "target_price": "150",
                "retailer_url": "https://www.nike.com/t/free-running-shoe",
            },
            {
                "email": "buyer@example.com",
                "target_price": "0",
                "retailer_url": "https://www.nike.com/t/free-running-shoe",
            },
            {
                "email": "buyer@example.com",
                "target_price": "0.001",
                "retailer_url": "https://www.nike.com/t/free-running-shoe",
            },
            {
                "email": "buyer@example.com",
                "target_price": "150",
                "retailer_url": "https://example.com/shoe",
            },
        ]

        for form in invalid_forms:
            with self.subTest(form=form):
                response = self.post(
                    f"/price-alerts/{self.shoe_id}",
                    **form,
                )
                self.assertIn(
                    "flash-error",
                    response.get_data(as_text=True),
                )
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        count = connection.execute(
            "SELECT COUNT(*) FROM price_alerts"
        ).fetchone()[0]
        connection.close()
        self.assertEqual(count, 0)

    def test_sized_add_preserves_a_legacy_cart_item(self):
        with self.client.session_transaction() as browser_session:
            browser_session["cart"] = {self.shoe_id: 1}

        self.post(
            f"/cart/add/{self.shoe_id}",
            size=self.shoe_size,
        )
        cart_page = self.client.get("/cart").get_data(as_text=True)

        self.assertIn("Not selected", cart_page)
        self.assertIn("US 9", cart_page)
        self.assertIn("$128.00", cart_page)
        self.assertIn("$165.00", cart_page)

    def test_post_routes_reject_missing_csrf_tokens(self):
        response = self.client.post(f"/cart/add/{self.shoe_id}")
        self.assertEqual(response.status_code, 400)

    def test_wishlist_can_be_shared_as_a_public_link(self):
        self.post(f"/wishlist/toggle/{self.shoe_id}")
        self.assertIn(
            "Nike Free RN Flyknit",
            self.client.get("/wishlist").get_data(as_text=True),
        )

        wishlist_page = self.post("/share/wishlist").get_data(as_text=True)
        match = re.search(r'value="(http://localhost/shared/[^"]+)"', wishlist_page)
        self.assertIsNotNone(match)

        friend_client = app.test_client()
        shared_page = friend_client.get(match.group(1))
        self.assertEqual(shared_page.status_code, 200)
        self.assertIn(
            "Nike Free RN Flyknit",
            shared_page.get_data(as_text=True),
        )

    def test_unavailable_wishlist_items_can_be_removed(self):
        with self.client.session_transaction() as browser_session:
            browser_session["wishlist"] = ["removed-from-catalog"]

        wishlist_page = self.client.get("/wishlist").get_data(as_text=True)
        self.assertIn("Pair no longer in catalog", wishlist_page)

        self.post("/wishlist/toggle/removed-from-catalog")
        self.assertIn("No saved pairs yet", self.client.get("/wishlist").get_data(as_text=True))

    def test_trending_sample_is_stable_until_a_purchase(self):
        first_page = self.client.get("/trending?period=7d").get_data(as_text=True)
        first_sample = re.findall(r'data-product-id="([^"]+)"', first_page)
        second_page = self.client.get("/trending?period=7d").get_data(as_text=True)
        second_sample = re.findall(r'data-product-id="([^"]+)"', second_page)

        self.assertEqual(len(first_sample), 10)
        self.assertEqual(first_sample, second_sample)

        self.post(f"/cart/add/{self.shoe_id}", size=self.shoe_size)
        self.post("/checkout")
        with self.client.session_transaction() as browser_session:
            self.assertNotIn("trending_sample", browser_session)

        trending_page = self.client.get("/trending?period=all").get_data(as_text=True)
        self.assertIn('value="all" selected', trending_page)
        self.assertIn("1 bought", trending_page)

    def test_purchase_counts_are_shared_between_browsers(self):
        friend_client = app.test_client()
        self.post(
            f"/cart/add/{self.shoe_id}",
            client=friend_client,
            size=self.shoe_size,
        )
        self.post("/checkout", client=friend_client)

        trending_page = self.client.get("/trending?period=all").get_data(as_text=True)
        self.assertIn("1 bought", trending_page)
        self.assertIn("Past 30 days", self.client.get(
            "/trending?period=30d"
        ).get_data(as_text=True))

    def test_trending_period_excludes_older_purchases(self):
        self.client.get("/")
        purchased_at = (
            datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(days=40)
        ).isoformat(timespec="seconds")
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        with connection:
            connection.execute(
                """
                INSERT INTO purchase_events
                    (product_id, quantity, unit_price_cents, purchased_at)
                VALUES (?, ?, ?, ?)
                """,
                (self.shoe_id, 1, 12800, purchased_at),
            )
        connection.close()

        recent = self.client.get(
            "/trending?period=30d"
        ).get_data(as_text=True)
        all_time = self.client.get(
            "/trending?period=all"
        ).get_data(as_text=True)
        self.assertNotIn("1 bought", recent)
        self.assertIn("1 bought", all_time)


if __name__ == "__main__":
    unittest.main()
