import unittest

from price_alerts import PriceAlertError, validate_email_address


class PriceAlertInputTests(unittest.TestCase):
    def test_normalizes_valid_email_address(self):
        self.assertEqual(
            validate_email_address(" buyer@example.com "),
            "buyer@example.com",
        )

    def test_rejects_malformed_or_oversized_email_addresses(self):
        invalid_emails = [
            "",
            "not-an-email",
            "buyer @example.com",
            "buyer@example",
            "x" * 250 + "@example.com",
        ]

        for email in invalid_emails:
            with self.subTest(email=email[:32]):
                with self.assertRaises(PriceAlertError):
                    validate_email_address(email)


if __name__ == "__main__":
    unittest.main()
