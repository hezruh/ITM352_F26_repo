# Data side of Shoe Retail Therapy to log what users do and reads it back for analysis.
# Names: Hezra Calventas & Dustin Lopera
# Date: Dec. 2, 2026

import csv
import pandas as pd
from pathlib import Path
from datetime import datetime
import data_analysis

# Locating data files inside data folder.
ACTIVITY_LOG_FILE = Path(__file__).with_name("data") / "activitylogs.csv"
CLOSET_DATA_FILE = Path(__file__).with_name("data") / "closetdata.csv"
USER_DATA_FILE = Path(__file__).with_name("data") / "userdata.csv"

# Column lists for each CSV file
LOG_COLUMNS = ["timestamp", "user_id", "event_type", "shoe_id", "details"]
CLOSET_COLUMNS = ["user_id", "shoe_id", "shoe_name", "brand", "purchase_date", "price", "size"]
USER_COLUMNS = ["user_id", "username", "email", "registration_date", "total_purchases", "total_spent"]
EVENT_CHECKS = ["search", "view", "add_to_cart", "remove_from_cart", "purchase", "return"]

# Collecting user data based on the following columns.
def log_user_event(user_id, event_type, shoe_id=None, details=None, log_file=ACTIVITY_LOG_FILE):
    log_file = Path(log_file)

    # Raises ValueError if the event_type is not valid.
    if event_type not in EVENT_CHECKS:
        raise ValueError(f"Unknown event type: '{event_type}'. Please use one of {EVENT_CHECKS}.")

    # Creating a row dictionary to log the user event.
    row = {
        "timestamp": datetime.now().isoformat(timespec='seconds'), # Logs timestamp in ISO format
        "user_id": user_id,
        "event_type": event_type,
        "shoe_id": shoe_id if shoe_id is not None else "",
        "details": details if details is not None else ""
    }

    # Checks if the log file needs a header before writing.
    NEEDS_HEADER = not log_file.exists() or log_file.stat().st_size == 0

    with log_file.open("a", newline="") as file: # a = append mode so new rows are added to end of file.
        writer = csv.DictWriter(file, fieldnames=LOG_COLUMNS)
        if NEEDS_HEADER:
            writer.writeheader()
        writer.writerow(row)

    return row

# Save closet item when user purchases a shoe
def save_closet_item(user_id, shoe_id, shoe_name, brand, price_cents, size="", closet_file=CLOSET_DATA_FILE):
    closet_file = Path(closet_file)
    closet_file.parent.mkdir(parents=True, exist_ok=True)
    
    row = {
        "user_id": user_id,
        "shoe_id": shoe_id,
        "shoe_name": shoe_name,
        "brand": brand,
        "purchase_date": datetime.now().isoformat(timespec='seconds'),
        "price": price_cents / 100,  # Convert cents to dollars
        "size": size if size else ""
    }
    
    NEEDS_HEADER = not closet_file.exists() or closet_file.stat().st_size == 0
    
    with closet_file.open("a", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CLOSET_COLUMNS)
        if NEEDS_HEADER:
            writer.writeheader()
        writer.writerow(row)
    
    return row

# Remove closet item when user returns a shoe
def remove_closet_item(user_id, shoe_id, closet_file=CLOSET_DATA_FILE):
    closet_file = Path(closet_file)
    
    if not closet_file.exists():
        return False
    
    # Read all closet data
    df = pd.read_csv(closet_file)
    
    # Remove matching entry (most recent one)
    mask = (df["user_id"] == user_id) & (df["shoe_id"] == shoe_id)
    if mask.any():
        # Remove the first matching entry
        df = df.drop(df[mask].index[0])
        df.to_csv(closet_file, index=False)
        return True
    
    return False

# Update user profile data
def save_user_data(user_id, username="", email="", registration_date=None, user_file=USER_DATA_FILE):
    user_file = Path(user_file)
    user_file.parent.mkdir(parents=True, exist_ok=True)
    
    if registration_date is None:
        registration_date = datetime.now().isoformat(timespec='seconds')
    
    # Read existing user data
    if user_file.exists():
        df = pd.read_csv(user_file)
        # Update if user exists, otherwise add new row
        if user_id in df["user_id"].values:
            df.loc[df["user_id"] == user_id, "username"] = username or df.loc[df["user_id"] == user_id, "username"].values[0]
            df.loc[df["user_id"] == user_id, "email"] = email or df.loc[df["user_id"] == user_id, "email"].values[0]
            df.to_csv(user_file, index=False)
            return
    
    # Create new user entry
    row = {
        "user_id": user_id,
        "username": username if username else f"User_{user_id[:8]}",
        "email": email if email else "",
        "registration_date": registration_date,
        "total_purchases": 0,
        "total_spent": 0.0
    }
    
    NEEDS_HEADER = not user_file.exists() or user_file.stat().st_size == 0
    
    with user_file.open("a", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=USER_COLUMNS)
        if NEEDS_HEADER:
            writer.writeheader()
        writer.writerow(row)

# Update user purchase statistics
def update_user_stats(user_id, closet_file=CLOSET_DATA_FILE, user_file=USER_DATA_FILE):
    closet_file = Path(closet_file)
    user_file = Path(user_file)
    
    # Calculate stats from closet
    total_purchases = 0
    total_spent = 0.0
    
    if closet_file.exists():
        try:
            df_closet = pd.read_csv(closet_file)
            user_closet = df_closet[df_closet["user_id"] == user_id]
            total_purchases = len(user_closet)
            total_spent = user_closet["price"].sum()
        except:
            pass
    
    # Update user data file
    if user_file.exists():
        df_users = pd.read_csv(user_file)
        if user_id in df_users["user_id"].values:
            df_users.loc[df_users["user_id"] == user_id, "total_purchases"] = total_purchases
            df_users.loc[df_users["user_id"] == user_id, "total_spent"] = total_spent
            df_users.to_csv(user_file, index=False)

# Reading activity logs into a DataFrame for analysis.
# Checks for empty log file before reading.
def load_activity_logs(log_file=ACTIVITY_LOG_FILE):
    try:
        df = pd.read_csv(log_file)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=LOG_COLUMNS)

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    return df

# Read closet data
def load_closet_data(closet_file=CLOSET_DATA_FILE):
    try:
        df = pd.read_csv(closet_file)
        return df
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=CLOSET_COLUMNS)

# Read user data
def load_user_data(user_file=USER_DATA_FILE):
    try:
        df = pd.read_csv(user_file)
        return df
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=USER_COLUMNS)

# Pivot activity logs by user and action
def activity_pivot_by_shoe(log_file=ACTIVITY_LOG_FILE):
    df = load_activity_logs(log_file)

    if df.empty:
        return pd.DataFrame(columns=EVENT_CHECKS).rename_axis("shoe_id")

    df = df.dropna(subset=["shoe_id"])
    df = df[df["shoe_id"].astype(str).str.strip() != ""]

    if df.empty:
        return pd.DataFrame(columns=EVENT_CHECKS).rename_axis("shoe_id")

    pivot = pd.pivot_table(
    df,
    index="shoe_id",
    columns="event_type",
    values="user_id",
    aggfunc="count",
    fill_value=0,
    margins=True,
    margins_name="Totals:",
)

    columns = [*EVENT_CHECKS, "Totals:"]
    pivot = pivot.reindex(columns=columns, fill_value=0).astype(int)

# Keep the Total row at the bottom.
    totals = pivot.loc[["Totals:"]]
    regular_rows = pivot.drop(index="Totals:").sort_index()
    return pd.concat([regular_rows, totals])

if __name__ == "__main__":
    print(activity_pivot_by_shoe())