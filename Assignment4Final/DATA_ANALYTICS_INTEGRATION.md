# Data analytics integration

This storefront automatically logs all user activity and purchase data to CSV
files for analysis and reporting. The `data_analysis.py` module handles event
logging, closet tracking, and user profile updates without requiring a login
system.

## Setup

No environment variables required. The analytics module runs automatically when
the Flask app starts. Data is saved to the `data/` folder:

- `activitylogs.csv` - User behavior events (searches, views, purchases, returns)
- `closetdata.csv` - User's purchased/owned shoes
- `userdata.csv` - User profiles and spending statistics

## How it works

Each visitor gets a unique session ID on their first visit. The app logs:

- **Views** when they click a shoe
- **Searches** on the homepage
- **Cart actions** (add/remove items)
- **Purchases** with quantity and total price
- **Wishlist changes** (add/remove)
- **Returns** when they refund a closet item

All events are timestamped in ISO 8601 format and tagged with the user's
session ID. User data persists across sessions in CSV format for easy analysis
with pandas or other tools.

## Activity logs

Events are appended to `data/activitylogs.csv` with these columns:

```
timestamp, user_id, event_type, shoe_id, details
```

Supported event types are: `search`, `view`, `add_to_cart`, `remove_from_cart`,
`purchase`, `return`. The timestamp uses ISO 8601 format (for example,
`2026-12-01T22:18:01`). The `shoe_id` is empty for search events. The `details`
column contains context-specific information: shoe name, purchase quantity and
total, return reason, or wishlist action.

Example events:

```
2026-12-01T22:18:01,lrffFcrPQI0,search,,running shoes
2026-12-01T22:18:01,lrffFcrPQI0,view,preview-nike-free-rn-flyknit,Nike Free RN Flyknit
2026-12-01T22:18:01,lrffFcrPQI0,add_to_cart,preview-nike-free-rn-flyknit,Nike Free RN Flyknit
2026-12-01T22:18:01,lrffFcrPQI0,purchase,preview-nike-free-rn-flyknit,"Nike Free RN Flyknit (qty: 1, total: $128.00)"
```

## User profiles

A new entry is added to `userdata.csv` when a visitor arrives for the first
time. The entry includes auto-generated username, registration timestamp,
and total purchase statistics. Stats are updated after each purchase or return:

```
user_id, username, email, registration_date, total_purchases, total_spent
```

User IDs are 8-character random session tokens. Email is empty unless a login
system is added later. Usernames are auto-generated from the user ID prefix.

## Closet tracking

Each shoe purchased is recorded in `closetdata.csv`. This represents a user's
virtual closet and allows analysis of which shoes are popular, pricing patterns,
and purchase history:

```
user_id, shoe_id, shoe_name, brand, purchase_date, price, size
```

Prices are stored in USD. The `size` column is currently empty but ready for
future size selection features. When a user returns a closet item, the row is
removed and stats are recalculated.

## Data analysis

Load any CSV into pandas for analysis:

```python
import pandas as pd

# User activity by type
activity = pd.read_csv("data/activitylogs.csv")
print(activity["event_type"].value_counts())

# Total spending by user
users = pd.read_csv("data/userdata.csv")
print(users[["user_id", "total_spent"]].sort_values("total_spent", ascending=False))

# Most popular shoes by purchase count
closet = pd.read_csv("data/closetdata.csv")
print(closet["shoe_name"].value_counts())
```

## Running the app

```sh
cd "C:\Users\dusti\Downloads\ASSN4\ASSN4"
python Assignment4Program.py
```

The app serves at `http://127.0.0.1:5051` and logs activity continuously to
CSV files in the `data/` folder. All CSV files are created automatically on
first use; manually deleting them causes the app to recreate them with headers
on the next write.

