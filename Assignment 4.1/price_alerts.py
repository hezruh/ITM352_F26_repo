"""Input validation for the demo-only Buy It IRL confirmation screen."""

import re


class PriceAlertError(ValueError):
    """Raised when a demo price-alert form contains invalid input."""


def validate_email_address(email):
    email = email.strip()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise PriceAlertError("Enter a valid email address.")
    return email
