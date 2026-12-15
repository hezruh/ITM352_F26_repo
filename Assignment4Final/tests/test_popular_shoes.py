import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.request import HTTPSHandler

from Assignment4Program import app
import popular_shoes
from popular_shoes import (
    FEED_TOKEN_ENV,
    FEED_URL_ENV,
    MarketFeedError,
    generate_shoe_bio,
    load_market_feed,
    preview_feed,
    validate_market_feed,
)


def product(product_id, name, units_sold):
    return {
        "id": product_id,
        "name": name,
        "brand": "Example",
        "category": "lifestyle",
        "price": 120,
        "units_sold": units_sold,
        "image_url": "https://images.example.com/shoe.jpg",
        "product_url": "https://shop.example.com/shoe",
    }


class ValidateMarketFeedTests(unittest.TestCase):
    def test_products_are_ranked_by_reported_units_sold(self):
        feed = validate_market_feed({
            "source": "Test provider",
            "period": "last 30 days",
            "currency": "USD",
            "products": [
                product("low", "Low volume", 8),
                product("high", "High volume", 40),
                product("middle", "Middle volume", 20),
            ],
        })

        self.assertEqual(
            [item["id"] for item in feed["products"]],
            ["high", "middle", "low"],
        )
        self.assertTrue(feed["is_live"])

    def test_returns_top_thirty_products(self):
        products = [
            product(f"shoe-{index}", f"Shoe {index}", index)
            for index in range(35)
        ]
        feed = validate_market_feed({
            "source": "Test provider",
            "period": "last 30 days",
            "currency": "USD",
            "products": products,
        })

        self.assertEqual(len(feed["products"]), 30)
        self.assertEqual(feed["products"][0]["id"], "shoe-34")
        self.assertEqual(feed["products"][-1]["id"], "shoe-5")

    def test_accepts_basketball_and_skateboarding_categories(self):
        products = [
            {
                **product("basketball-shoe", "Basketball Shoe", 20),
                "category": "basketball",
            },
            {
                **product("skate-shoe", "Skate Shoe", 10),
                "category": "skateboarding",
            },
        ]
        feed = validate_market_feed({
            "source": "Test provider",
            "period": "last 30 days",
            "currency": "USD",
            "products": products,
        })

        self.assertEqual(
            [item["category"] for item in feed["products"]],
            ["basketball", "skateboarding"],
        )
        self.assertIn("basketball sneaker", generate_shoe_bio(feed["products"][0]))
        self.assertIn(
            "skateboarding sneaker",
            generate_shoe_bio(feed["products"][1]),
        )

    def test_rejects_non_https_product_links(self):
        unsafe_product = product("shoe", "Example shoe", 10)
        unsafe_product["product_url"] = "http://shop.example.com/shoe"

        with self.assertRaises(MarketFeedError):
            validate_market_feed({
                "source": "Test provider",
                "period": "last 30 days",
                "currency": "USD",
                "products": [unsafe_product],
            })

    def test_rejects_negative_sales_volume(self):
        with self.assertRaises(MarketFeedError):
            validate_market_feed({
                "source": "Test provider",
                "period": "last 30 days",
                "currency": "USD",
                "products": [product("shoe", "Example shoe", -1)],
            })

    def test_validates_size_prices_and_requires_a_price_metric(self):
        shoe = product("shoe", "Example shoe", 10)
        shoe["size_prices"] = {"5.5": 145, "12.5": 180}
        payload = {
            "source": "Test provider",
            "period": "today",
            "currency": "USD",
            "products": [shoe],
        }

        with self.assertRaisesRegex(MarketFeedError, "price_metric"):
            validate_market_feed(payload)

        payload["price_metric"] = "Lowest current ask"
        feed = validate_market_feed(payload)
        self.assertEqual(
            feed["products"][0]["size_prices"],
            {"5.5": 145.0, "12.5": 180.0},
        )

    def test_rejects_size_prices_outside_supported_range(self):
        shoe = product("shoe", "Example shoe", 10)
        shoe["size_prices"] = {"13": 145}

        with self.assertRaisesRegex(MarketFeedError, "unsupported men's size"):
            validate_market_feed({
                "source": "Test provider",
                "period": "today",
                "currency": "USD",
                "price_metric": "Lowest current ask",
                "products": [shoe],
            })


class LoadMarketFeedTests(unittest.TestCase):
    def setUp(self):
        self.previous_cache = popular_shoes._feed_cache
        popular_shoes._feed_cache = None

    def tearDown(self):
        popular_shoes._feed_cache = self.previous_cache

    def test_requires_an_https_feed_url(self):
        with patch.dict(os.environ, {FEED_URL_ENV: "http://feed.example.com"}):
            with self.assertRaisesRegex(MarketFeedError, "HTTPS"):
                load_market_feed()

    def test_fetches_authorized_json_with_verified_https_handler(self):
        payload = {
            "source": "Licensed test provider",
            "period": "last 30 days",
            "currency": "USD",
            "products": [
                product("shoe", "Example shoe", 20),
            ],
        }
        response = MagicMock()
        response.read.return_value = json.dumps(payload).encode("utf-8")
        response_context = MagicMock()
        response_context.__enter__.return_value = response
        opener = MagicMock()
        opener.open.return_value = response_context

        with patch.dict(os.environ, {
            FEED_URL_ENV: "https://feed.example.com/popular",
            FEED_TOKEN_ENV: "test-token",
        }):
            with patch(
                "popular_shoes.build_opener",
                return_value=opener,
            ) as build_opener:
                feed = load_market_feed()

        self.assertIsInstance(build_opener.call_args.args[0], HTTPSHandler)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(feed["products"][0]["name"], "Example shoe")


class StorefrontMarketFeedTests(unittest.TestCase):
    def setUp(self):
        self.database_directory = tempfile.TemporaryDirectory()
        self.previous_database_path = app.config["DATABASE_PATH"]
        app.config["DATABASE_PATH"] = str(
            Path(self.database_directory.name) / "storefront.sqlite3"
        )
        self.activity_log_patcher = patch(
            "Assignment4Program.data_analysis.log_user_event"
        )
        self.activity_log_patcher.start()
        self.addCleanup(self.activity_log_patcher.stop)

    def tearDown(self):
        app.config["DATABASE_PATH"] = self.previous_database_path
        self.database_directory.cleanup()

    def test_homepage_renders_ranked_products_and_source(self):
        feed = validate_market_feed({
            "source": "Licensed test provider",
            "period": "last 30 days",
            "currency": "USD",
            "products": [
                product("top", "Volume Leader", 250),
                product("next", "Next Pair", 175),
            ],
        })

        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=feed,
            ):
                response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertLess(html.index("Volume Leader"), html.index("Next Pair"))
        self.assertIn("250 sold", html)
        self.assertIn("Licensed test provider listing", html)

    def test_homepage_marks_fallback_products_as_preview(self):
        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=preview_feed(),
            ):
                response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Demo catalog", html)
        self.assertIn("PREVIEW", html)
        self.assertIn("Preview shoes only", html)
        self.assertIn("Nike Free RN Flyknit", html)
        self.assertIn("Air Jordan 1 High", html)
        self.assertIn("PUMA White Sneakers", html)
        self.assertIn("Photo: Raizin", html)
        self.assertIn("Stan Smith white and green.png", html)
        self.assertIn("CC BY-SA 3.0", html)
        self.assertIn("Nike Air Max Deluxe &#39;Photo Blue&#39;", html)
        self.assertEqual(html.count('class="product-card"'), 30)
        self.assertIn("Adidas Samba OG &#39;Clay Strata&#39;", html)
        self.assertIn(
            'href="/shoes/preview-nike-free-rn-flyknit"',
            html,
        )

    def test_preview_catalog_has_thirty_unique_products(self):
        products = preview_feed()["products"]

        self.assertEqual(len(products), 30)
        self.assertEqual(len({product["id"] for product in products}), 30)
        self.assertEqual(len({product["image_url"] for product in products}), 30)
        self.assertEqual(popular_shoes.MEN_SIZE_KEYS[0], "5.5")
        self.assertEqual(popular_shoes.MEN_SIZE_KEYS[-1], "12.5")
        self.assertEqual(len(popular_shoes.MEN_SIZE_KEYS), 15)
        for product in products[-10:]:
            self.assertTrue(product["image_credit"])
            self.assertTrue(product["image_title"])
            self.assertTrue(product["image_source_url"])
            self.assertTrue(product["image_license"])
        self.assertTrue(any(
            product["category"] == "basketball" for product in products
        ))
        self.assertTrue(any(
            product["category"] == "skateboarding" for product in products
        ))
        self.assertTrue(any(
            product["release_year"] == 1990 for product in products
        ))

    def test_preview_prices_include_screenshot_prices_and_bid_status(self):
        products = {
            product["id"]: product
            for product in preview_feed()["products"]
        }

        free_run = products["preview-nike-free-rn-flyknit"]
        self.assertEqual(
            popular_shoes.PREVIEW_SIZE_PRICES[free_run["id"]]["5.5"],
            249,
        )
        self.assertIsNone(free_run["size_prices"]["6"])
        self.assertEqual(free_run["size_prices"]["11"], 165)
        self.assertIn("11", free_run["estimated_sizes"])
        self.assertNotIn("6", free_run["estimated_sizes"])
        for shoe in products.values():
            self.assertEqual(
                set(shoe["size_prices"]),
                set(popular_shoes.MEN_SIZE_KEYS),
            )
            for size in shoe["estimated_sizes"]:
                self.assertNotIn(size, popular_shoes.PREVIEW_SIZE_PRICES[shoe["id"]])

    def test_preview_size_estimates_interpolate_and_clamp_without_changing_bid(self):
        size_prices, estimated_sizes = (
            popular_shoes._estimate_missing_preview_size_prices(
                {"5.5": 100, "6": None, "7.5": 200},
                75,
            )
        )

        self.assertIsNone(size_prices["6"])
        self.assertEqual(size_prices["6.5"], 150)
        self.assertEqual(size_prices["7"], 175)
        self.assertEqual(size_prices["8"], 200)
        self.assertEqual(estimated_sizes[0], "6.5")
        self.assertNotIn("6", estimated_sizes)

    def test_homepage_exposes_type_and_release_era_filters(self):
        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=preview_feed(),
            ):
                response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="category-filter"', html)
        self.assertIn('value="basketball">Basketball</option>', html)
        self.assertIn('value="skateboarding">Skateboarding</option>', html)
        self.assertIn('id="era-filter"', html)
        self.assertIn('value="1990s">1990s</option>', html)
        self.assertIn('data-category="basketball"', html)
        self.assertIn('data-category="skateboarding"', html)
        self.assertIn('data-release-year="1990"', html)
        self.assertIn("Add selected size", html)
        self.assertIn("(estimated)", html)
        self.assertIn('name="size" required', html)

    def test_detail_page_shows_product_facts_and_size_quotes(self):
        shoe = product("sample-runner", "Sample Runner", 50)
        shoe.update({
            "brand": "Example",
            "description": "Lightweight mesh with a responsive foam sole.",
            "colors": ["Blue", "White"],
            "release_year": 2024,
            "size_prices": {"5.5": 130, "12.5": 160},
        })
        feed = validate_market_feed({
            "source": "Licensed test provider",
            "period": "today",
            "currency": "USD",
            "updated_at": "2026-12-01T10:00:00Z",
            "price_metric": "Lowest current ask",
            "products": [shoe],
        })

        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=feed,
            ):
                response = client.get("/shoes/sample-runner")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sample Runner", html)
        self.assertIn("Lightweight mesh with a responsive foam sole.", html)
        self.assertIn("2024", html)
        self.assertIn("Blue, White", html)
        self.assertIn("Lowest current ask", html)
        self.assertIn("$130.00", html)
        self.assertIn("$160.00", html)
        self.assertIn("No current quote", html)
        self.assertEqual(html.count('<th scope="row">'), 15)

    def test_preview_detail_does_not_present_demo_price_as_market_quote(self):
        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=preview_feed(),
            ):
                response = client.get("/shoes/preview-nike-free-rn-flyknit")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Prices transcribed from user-provided screenshots", html)
        self.assertIn("Shoe not for sale in this size", html)
        self.assertIn("Estimated $165.00", html)
        self.assertIn('name="size" value="9"', html)
        self.assertIn('aria-label="Add size 9 to bag"', html)
        self.assertIn("Red, Black", html)
        self.assertNotIn("$128.00", html)

    def test_unknown_shoe_detail_returns_404(self):
        with app.test_client() as client:
            with patch(
                "Assignment4Program.load_market_feed",
                return_value=preview_feed(),
            ):
                response = client.get("/shoes/not-in-catalog")

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
