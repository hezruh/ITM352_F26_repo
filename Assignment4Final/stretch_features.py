# Stretch Goals:
# Spending Habits Summary (Shopper Class): A profile analytics page summarizing total fake money spent, favorite brand, and keep-vs.-return ratio, assigning the user a shopper archetype (e.g., *Impulse Buyer*, *Window Shopper*, *Brand Loyalist*).
# Simulated Raffles: A sneaker-app-style raffle system for winning a chance to buy limited-edition virtual shoes.
# **Resell Market:** Demand-driven price fluctuations for shoes in users' virtual closets, paired with a virtual trading/reselling system for profit.

from collections import Counter
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3

ARCHETYPE_DESCS = {
    "Returning Champion": "You're good at knowing what you like. Your closet has seen its share of returns.",
    "Window Stalker": "Your shoe story is just beginning. Start buying some shoes!",
    "Sole Collector": "Your virtual closet is packeddd. My gosh.",
    "Big Baller": "You don't hold back when it comes to shoes. You're the biggest spender in the world!",
    "Brand Hopper": "You love exploring different brands and trying new styles.",
    "Loyalty Power Over 9000": "You are a true brand loyalist.",
    "Budget Hunter": "You keep an eye on prices and know how to find a good deal.",
    "Impulsive Shoehead": "Slow down, partner!",
}

RAFFLE_DATABASE_PATH = Path(
    os.environ.get("STORE_DATABASE_PATH")
    or Path(__file__).with_name("storefront.sqlite3")
)

def summarize_closet(items, returned_count=None):
    """Summarize currently owned shoes and optional return history.

    total_spent is the purchase value of shoes still owned, in dollars.
    returned_count must be supplied separately because returns leave the closet.
    """
    if returned_count is not None and (
        isinstance(returned_count, bool)
        or not isinstance(returned_count, int)
        or returned_count < 0
    ):
        raise ValueError("returned_count must be a non-negative integer or None")

    total_cents = sum(item["price_cents"] for item in items)
    brands = Counter(item["brand"] for item in items)
    favorite_brand = brands.most_common(1)[0][0] if brands else None
    kept = len(items)
    keep_return_ratio = kept / returned_count if returned_count else None

    if returned_count is not None and returned_count > kept:
        archetype = "Returning Champion"
    elif not items:
        archetype = "Window Stalker"
    elif kept >= 10:
        archetype = "Sole Collector"
    elif total_cents >= 100_000:
        archetype = "Big Baller"
    elif len(brands) >= 4:
        archetype = "Brand Hopper"
    elif len(brands) == 1:
        archetype = "Loyalty Power Over 9000"
    elif total_cents < 10_000 * kept:
        archetype = "Budget Hunter"
    else:
        archetype = "Impulsive Shoehead"

    return {
        "total_spent": total_cents / 100,
        "favorite_brand": favorite_brand,
        "keep_return_ratio": keep_return_ratio,
        "archetype": archetype,
        "description": ARCHETYPE_DESCS[archetype],
    }

def simulated_raffle(participants, shoe):
    """Simulate a raffle for a chance to buy a limited-edition virtual shoe."""
    import random

    if not participants:
        return None
    return {
        "winner": random.choice(participants),
        "shoe": shoe,
    }

def open_raffle_database(database_path=None):
    path = Path(database_path) if database_path is not None else RAFFLE_DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(path, timeout=10)
    database.row_factory = sqlite3.Row
    database.execute("PRAGMA foreign_keys = ON")
    database.executescript(
        """
        CREATE TABLE IF NOT EXISTS raffles (
            raffle_id INTEGER PRIMARY KEY AUTOINCREMENT,
            shoe_id TEXT NOT NULL,
            drawn INTEGER NOT NULL DEFAULT 0 CHECK (drawn IN (0, 1)),
            winner_user_id TEXT
        );

        CREATE TABLE IF NOT EXISTS raffle_entries (
            raffle_id INTEGER NOT NULL REFERENCES raffles(raffle_id),
            user_id TEXT NOT NULL,
            entered_at TEXT NOT NULL,
            PRIMARY KEY (raffle_id, user_id)
        );
        """
    )

    raffle_columns = {
        row["name"] for row in database.execute("PRAGMA table_info(raffles)")
    }
    if "shoe_id" not in raffle_columns:
        database.execute("ALTER TABLE raffles ADD COLUMN shoe_id TEXT")

    return database


def create_raffle(shoe_id, *, database_path=None):
    """Create a raffle for a shoe and return its new raffle ID."""
    if not isinstance(shoe_id, str) or not shoe_id.strip():
        raise ValueError("shoe_id must be a non-empty string")

    database = open_raffle_database(database_path)
    try:
        with database:
            cursor = database.execute(
                "INSERT INTO raffles (shoe_id) VALUES (?)",
                (shoe_id.strip(),),
            )
            return cursor.lastrowid
    finally:
        database.close()


def enter_raffle(user_id, raffle_id, *, database_path=None):
    """Enter a user once in an open raffle; return False for repeat entries."""
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string")
    if (
        isinstance(raffle_id, bool)
        or not isinstance(raffle_id, int)
        or raffle_id < 1
    ):
        raise ValueError("raffle_id must be a positive integer")

    database = open_raffle_database(database_path)
    try:
        with database:
            database.execute("BEGIN IMMEDIATE")
            raffle = database.execute(
                "SELECT drawn FROM raffles WHERE raffle_id = ?",
                (raffle_id,),
            ).fetchone()
            if raffle is None:
                raise ValueError(f"Raffle {raffle_id} does not exist")
            if raffle["drawn"]:
                raise ValueError(f"Raffle {raffle_id} has already been drawn")

            result = database.execute(
                """
                INSERT OR IGNORE INTO raffle_entries
                    (raffle_id, user_id, entered_at)
                VALUES (?, ?, ?)
                """,
                (
                    raffle_id,
                    user_id.strip(),
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            return result.rowcount == 1
    finally:
        database.close()


def draw_raffle_winner(raffle_id, *, database_path=None):
    """Draw once and return {"winner": user_id, "shoe": shoe_id}, or None if there are no entries."""
    if isinstance(raffle_id, bool) or not isinstance(raffle_id, int) or raffle_id < 1:
        raise ValueError("raffle_id must be a positive integer")

    database = open_raffle_database(database_path)
    try:
        with database:
            database.execute("BEGIN IMMEDIATE")
            raffle = database.execute(
                "SELECT shoe_id, drawn FROM raffles WHERE raffle_id = ?",
                (raffle_id,),
            ).fetchone()

            if raffle is None:
                raise ValueError("raffle_id does not exist")
            if raffle["drawn"]:
                raise ValueError("raffle has already been drawn")

            participants = [
                row["user_id"]
                for row in database.execute(
                    "SELECT user_id FROM raffle_entries WHERE raffle_id = ?",
                    (raffle_id,),
                )
            ]

            result = simulated_raffle(participants, raffle["shoe_id"])
            winner = result["winner"] if result else None

            database.execute(
                "UPDATE raffles SET drawn = 1, winner_user_id = ? WHERE raffle_id = ?",
                (winner, raffle_id),
            )

            return result
    finally:
        database.close()