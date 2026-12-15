import unittest

from stretch_features import summarize_closet


def shoe(brand, price_cents):
    return {"brand": brand, "price_cents": price_cents}


class SpendingSummaryTests(unittest.TestCase):
    def test_summary_uses_current_closet_prices_and_brands(self):
        result = summarize_closet(
            [shoe("Nike", 12000), shoe("Nike", 8000), shoe("Adidas", 5000)]
        )
        self.assertEqual(result["total_spent"], 250)
        self.assertEqual(result["favorite_brand"], "Nike")
        self.assertIsNone(result["keep_return_ratio"])

    def test_archetype_rules_and_priority(self):
        cases = [
            ([], None, "Window Stalker"),
            ([shoe("Nike", 20000)] * 10, None, "Sole Collector"),
            ([shoe("Nike", 100000)], None, "Big Spender"),
            ([shoe(brand, 10000) for brand in ("A", "B", "C", "D")], None, "Brand Explorer"),
            ([shoe("Nike", 10000)], None, "Loyalty Power Over 9000"),
            ([shoe("A", 5000), shoe("B", 14999)], None, "Budget Hunter"),
            ([shoe("A", 5000), shoe("B", 15000)], None, "Impulsive Shoehead"),
            ([shoe("Nike", 20000)] * 10, 11, "Return Champion"),
        ]
        for items, returned_count, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(
                    summarize_closet(items, returned_count)["archetype"], expected
                )

    def test_return_count_is_optional_and_validated(self):
        items = [shoe("Nike", 12000), shoe("Adidas", 12000)]
        self.assertEqual(summarize_closet(items, 1)["keep_return_ratio"], 2)
        self.assertIsNone(summarize_closet(items, 0)["keep_return_ratio"])
        with self.assertRaises(ValueError):
            summarize_closet(items, -1)


if __name__ == "__main__":
    unittest.main()
