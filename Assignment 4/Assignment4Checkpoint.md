# ITM 352 – Project Checkpoint

**Project Title:** Shoe Retail Therapy  
**Team Members:** Hezra Calventas, Dustin Lopera  
**Instructor:** Professor Kazman  
**Course:** ITM 352  
**Date:** November 27, 2026

---

## Step 1: Quick Review of Approved Project Proposal

### Brief Summary of the Proposal
* **Purpose:** Build a footwear-focused "retail therapy" web application where sneaker enthusiasts can simulate shopping with zero financial consequence, while logging user interactions (searches, views, cart actions, purchases, and returns) to generate behavioral and trend data useful for recommendations and external market analysis.
* **Core Features:**
  * **Catalog:** A browsable collection of ~30 shoes filterable by attributes (such as brand, size, price, and design/style).
  * **Wallet/Cart:** A simulated budget users spend from, paired with a shopping cart to add or remove sneakers before checking out.
  * **Virtual Closet:** A persistent inventory of a user's virtual purchases where they can view or return items.
  * **Sharing with Friends:** Ability to share virtual closet collections and wishlists on social media.
  * **Trending Tab:** Displays the top ~10 best-selling shoes across all users over user-specified time windows.
  * **Buy It IRL:** Lets users set a target price for a shoe and sends an automated email alert if that sneaker drops to or below the target price on an official retailer's website.
* **Stretch Goals:**
  * **Spending Habits Summary:** A profile analytics page summarizing total fake money spent, favorite brand, and keep-vs.-return ratio, assigning the user a shopper archetype (e.g., *Impulse Buyer*, *Window Shopper*, *Brand Loyalist*).
  * **Simulated Raffles:** A sneaker-app-style raffle system for winning a chance to buy limited-edition virtual shoes.
  * **Resell Market:** Demand-driven price fluctuations for shoes in users' virtual closets, paired with a virtual trading/reselling system for profit.
* **Tech Stack & Workflow:** Built in Python using Flask, HTML, and CSS for an authentic retail storefront feel; CSV files and `pandas` for storage and data segmentation; `pytest` for terminal-based unit/integration testing; GitHub for version control; and AI tools for brainstorming, code generation, and debugging.
* **Initial Work Division Plan:** Split work primarily into the **Store Side** (catalog, filters, wallet/cart, virtual closet, front-end UI) and the **Data Side** (activity logging, CSV schemas, `pandas` analytics, trending/segmentation logic), syncing progress and troubleshooting collaboratively on GitHub.

---

### Verification & Evidence

#### 1. No Full Implementation Online (Web Search Evidence)
A web search was conducted across GitHub and Python tutorial sites using queries such as `"retail therapy" simulator Flask Python tutorial GitHub`, `fake shopping simulator sneaker virtual closet Python Flask tutorial`, and `Python Flask sneaker store simulator fake budget price alert email pandas tutorial`.

* **Finding:** There is **no existing full implementation or end-to-end tutorial** that combines a zero-consequence sneaker retail therapy simulator, virtual wallet/closet with returns, social wishlist/closet sharing, multi-user time-windowed `pandas` trend segmentation, and an automated "Buy It IRL" retailer price-alert system.
* **Partial Building-Block Resources Found (Documented for Reference):**
  * *Price Tracker & Email Alert Tutorials:* Oxylabs' "How to Build a Price Tracker With Python" demonstrates loading target URLs and alert prices from CSV using `pandas`, fetching web pages with `requests` and `BeautifulSoup`, and emailing alerts with `smtplib`. Similarly, Victor Lourme's "Sneaker price tracker in Python" demonstrates tracking sneaker prices by size and handling edge cases like missing asks or inconsistent casing.
  * *Virtual Fashion / Flask Web App Demos:* Existing Flask fashion repositories on GitHub (such as `Virtual-Dressing-Room` and `KnowYourFit`) focus on OpenCV webcam AR try-on overlays rather than simulated retail therapy, behavioral data analytics, or virtual sneaker closets.
* **Conclusion:** Criteria (a) is satisfied. The partial price-tracker tutorials can serve as documented references for implementing the "Buy It IRL" module.

#### 2. Cannot Be Fully Implemented by AI
Running the full proposal through an AI to generate a complete, working application demonstrates that AI **cannot one-shot a fully functional implementation** without substantial human engineering, customization, and iterative debugging:
* **Live External Retailer Integration ("Buy It IRL"):** Official sneaker retail websites use dynamic JavaScript rendering, varied HTML structures, and anti-bot protections that break AI-generated scrapers; furthermore, AI cannot configure or verify live SMTP credentials or test real email delivery end-to-end.
* **Cross-Module Data Architecture & Consistency:** Coordinating multi-user session state, wallet balances, virtual closet returns, and timestamped activity logs across multiple CSV files so `pandas` aggregations remain accurate (especially under edge cases like returns affecting net trending sales) requires manual schema design and iterative `pytest` verification.
* **Curated Catalog & Retail-Grade UI:** AI cannot automatically assemble verified imagery, accurate sizing/pricing metadata for ~30 real sneakers, or cohesive custom CSS styling across every template without human curation and visual refinement.
* **Recommended Scope Adjustment (Practical Safeguard):** If live scraping of official retailer websites is blocked by anti-bot measures during development, "Buy It IRL" can check prices against a curated set of scrape-friendly product URLs or a structured retailer price feed/mock endpoint while still executing real automated email notifications via `smtplib`. *(Note: Save a brief transcript/screenshot of your AI prototype attempt and its failures to attach to your final documentation as direct evidence.)*

---

## Step 2: Outline Initial Technical Requirements

### Core Features
* **Filterable Sneaker Catalog:** Display ~30 shoes with images, brand, model, style/design, available sizes, and price; support filtering by attribute and keyword search.
* **Simulated Wallet & Shopping Cart:** Provide each user a starting fake budget (with optional top-up/reset), plus a cart to add, update size/quantity, remove items, and complete simulated checkouts.
* **Virtual Closet & Returns:** Persist purchased shoes per user, allowing users to browse their owned collection and return shoes to refund their fake wallet balance.
* **Wishlist & Social Sharing:** Allow users to save favorite sneakers to a wishlist and generate a shareable link or summary view of their closet/wishlist for friends or social media.
* **Trending Tab:** Aggregate all users' purchase logs using `pandas` to display the top ~10 selling shoes within a user-selected time range (e.g., last 24 hours, 7 days, 30 days, or all time).
* **Buy It IRL Price Alerts:** Allow users to enter an email address and target price for a shoe; check official retailer prices and trigger an automated email notification when the price meets or falls below the target.
* **User Activity Logging & Segmentation:** Automatically log searches, product views, cart actions, purchases, and returns to CSV files to analyze brand/size/design trends and generate basic recommendations.
* **Stretch Features (Post-MVP):** Spending Habits Summary (stats + shopper archetype classification), Simulated Limited-Edition Raffles, and a demand-driven Virtual Resell Market.

### Key Inputs & Outputs
* **Inputs:** Search queries, filter selections (brand, size, price range, style), shoe IDs, cart actions (add/remove/checkout), return requests, time-window selections (Trending tab), user email & target price ("Buy It IRL"), and CSV data files.
* **Outputs:** Rendered HTML/CSS storefront pages, updated wallet balances, persisted CSV rows (transactions, closet inventory, activity logs, alerts), shareable closet/wishlist URLs, ranked Top 10 Trending tables/summaries, recommendations, and automated alert emails.

### Data Types & Structures
* **Lists:** Filtered shoe results, cart items in session, top-10 trending rankings, raffle entrant pools.
* **Dictionaries:** Individual shoe records, active filter parameters, user session state (`user_id`, `wallet_balance`, `cart`), and spending summary statistics.
* **Classes (Lightweight Models):** `Shoe` (attributes & formatting), `User` (wallet, closet, wishlist), `PriceAlert` (email, shoe ID, target price, active status).
* **Pandas DataFrames & CSV Files:**
  * `shoes.csv` (static/editable catalog of ~30 sneakers)
  * `users.csv` (user IDs, usernames, fake wallet balances)
  * `closet.csv` (owned shoes, purchase timestamps, return status)
  * `activity_log.csv` (timestamps, user ID, event type: search/view/cart/purchase/return, shoe ID, price)
  * `price_alerts.csv` (user ID, email, shoe ID, retailer URL, target price, notified flag)

### Two Required Class Topics Used
1. **Web Application Development (Python + Flask + HTML/CSS):** Routing, Jinja2 templating, form handling (`GET`/`POST`), and session management for the storefront, cart, closet, and analytics dashboards.
2. **Data Management & Analysis (File I/O with CSV + `pandas`):** Reading/writing structured CSV logs, filtering/grouping transactions by timestamp and product attributes, and computing popularity trends and spending habits.

### Error Handling Requirements
* **Needs error handling for** insufficient fake wallet funds during checkout.
* **Needs error handling for** invalid filter inputs (e.g., negative or non-numeric price bounds, min price > max price) and nonexistent shoe IDs in URLs.
* **Needs error handling for** attempting to remove an item not in the cart, checking out an empty cart, or returning a shoe that is already returned / not in the user's virtual closet.
* **Needs error handling for** missing, empty, or corrupted CSV files (`FileNotFoundError`, `pd.errors.EmptyDataError`, missing columns).
* **Needs error handling for** invalid email formats, non-positive target prices, unreachable retailer URLs / HTTP timeouts, and SMTP authentication or delivery errors in "Buy It IRL."
* **Needs error handling for** Trending tab queries when no sales exist in the selected timeframe (graceful empty-state message instead of crashing).

---

## Step 3: Brief Project Plan Notes

### Team Roles & Task Division
Work is split between **Hezra Calventas** and **Dustin Lopera** along the proposal's **Store Side** vs. **Data Side** boundary (confirm exact partner-to-track assignment before coding begins):

* **Store Side Lead (Partner A):**
  * Curate the ~30-shoe catalog (`shoes.csv`) with consistent attributes and image assets.
  * Build Flask routes and HTML/CSS templates for the Catalog, Search/Filter bar, Shoe Detail view, Wallet/Cart, Checkout, and Virtual Closet (view & return).
  * Implement Wishlist and "Sharing with Friends" shareable view/link.
  * Style the interface with CSS for an authentic sneaker-retailer look.
* **Data Side Lead (Partner B):**
  * Design CSV schemas and build the activity logging utility (`activity_log.csv`, `closet.csv`, `users.csv`).
  * Implement `pandas` analysis functions for the **Trending Tab** (top ~10 sellers by timeframe), popularity segmentation (brand/size/design), and basic recommendations.
  * Build the **Buy It IRL** price-checking and automated email notification module (`price_alerts.csv`).
  * Lead the `pytest` automated test suite setup (both partners write tests for their own functions).
* **Shared Responsibilities:**
  * Initial repo setup, data schema agreement, connecting Store Side routes to Data Side functions, integration testing, and Stretch Goals (prioritizing **Spending Habits Summary** first, followed by **Simulated Raffles** or **Resell Market** if schedule allows).

### Project Phases & Milestones
1. **Phase 1 – Foundation & Data Setup:** Initialize GitHub repository, finalize CSV column schemas, assemble the ~30-shoe catalog, and stand up a skeleton Flask app with base HTML/CSS layout.
2. **Phase 2 – Core MVP:** Complete Catalog filtering, Wallet/Cart checkout, Virtual Closet (view + return), and Activity Logging to CSV; verify with initial `pytest` tests.
3. **Phase 3 – Analytics, Sharing & Alerts:** Implement the `pandas`-powered Trending Tab, Sharing with Friends (wishlist/closet share links), Buy It IRL price alerts/emails, and storefront CSS polish.
4. **Phase 4 – Testing, Integration & Stretch Goals:** Run full `pytest` suite and end-to-end manual walkthroughs, fix edge-case bugs, implement at least one stretch goal (Spending Habits Summary / Shopper Archetypes), and finalize project documentation.

### Planned Communication & Collaboration Method
* **Version Control:** **GitHub** using separate feature branches (e.g., `store-catalog`, `data-trending`), pull requests, and commit messages so both partners can review code before merging into `main`.
* **Daily Coordination:** Quick messaging (Discord/text) for day-to-day updates and blockers, plus brief scheduled syncs (in-person or call) at the end of each phase to integrate Store Side and Data Side code.

---

## Step 4: Sketch Software Design Outline

### Modular Architecture (Scoped to ITM 352)
To keep the codebase understandable and maintainable within class scope, the app avoids heavy external databases or front-end JavaScript frameworks and is organized into four core Python modules plus Flask templates/static files:

```text
shoe_retail_therapy/
├── app.py                 # Flask routes, request handling, session management
├── store_logic.py         # Catalog loading/filtering, cart, wallet, closet, sharing
├── data_analytics.py      # Activity logging, pandas trending/segmentation, recommendations
├── price_alerts.py        # "Buy It IRL" target saving, price check, email alerts
├── stretch_features.py    # (Optional) Spending archetypes, raffles, resell market
├── data/                  # CSV storage (shoes.csv, users.csv, closet.csv, activity_log.csv, price_alerts.csv)
├── templates/             # Jinja2 HTML pages (base, catalog, shoe_detail, cart, closet, trending, share)
├── static/                # CSS stylesheets and sneaker images
└── tests/                 # pytest test modules (test_store.py, test_analytics.py, test_alerts.py)
```

### Main Functions by Module

#### 1. `app.py` (Flask Routes)
* `index()` / `catalog_page()` – Renders the filterable ~30-shoe catalog and logs search/filter events.
* `shoe_detail_page(shoe_id)` – Displays shoe specs, logs a product view, and renders Add-to-Cart / Buy-It-IRL forms.
* `cart_page()`, `add_to_cart()`, `remove_from_cart()`, `checkout()` – Manages cart session state and triggers purchase logic.
* `closet_page()`, `return_shoe(purchase_id)` – Displays owned shoes and handles virtual returns/refunds.
* `share_collection(user_id, list_type)` – Renders a read-only shareable view of a user's closet or wishlist.
* `trending_page()` – Accepts a timeframe parameter and displays the Top 10 selling shoes.
* `create_alert()` – Handles form submission for setting a "Buy It IRL" target price.

#### 2. `store_logic.py` (Storefront & Transactions)
* `load_catalog(csv_path)` – Reads `shoes.csv` into a `pandas` DataFrame/list of dicts with validation.
* `filter_shoes(catalog_df, brand=None, size=None, max_price=None, query=None)` – Filters shoes by user criteria.
* `calculate_cart_total(cart_items, catalog_df)` – Computes total cost of items in the cart.
* `process_purchase(user_id, cart_items)` – Checks wallet balance, deducts fake money, saves items to `closet.csv`, and calls `log_user_event()`.
* `process_return(user_id, purchase_id)` – Marks item returned in `closet.csv`, refunds fake wallet, and logs the return event.
* `get_user_closet(user_id)` / `generate_share_url(user_id, list_type)` – Fetches closet/wishlist items and creates a shareable route link.

#### 3. `data_analytics.py` (Logging & `pandas` Analysis)
* `log_user_event(user_id, event_type, shoe_id=None, details=None)` – Appends timestamped activity rows to `activity_log.csv`.
* `get_trending_shoes(days=30, top_n=10)` – Filters purchase logs by date window using `pandas` and returns the top-selling shoes.
* `analyze_brand_and_size_trends(activity_df, catalog_df)` – Segments views and sales by brand, design, and size.
* `recommend_shoes(user_id, activity_df, catalog_df, limit=4)` – Recommends similar unowned shoes based on the user's most viewed/purchased brands or styles.

#### 4. `price_alerts.py` ("Buy It IRL")
* `save_price_alert(user_id, email, shoe_id, target_price)` – Validates inputs and stores alert in `price_alerts.csv`.
* `fetch_retailer_price(retailer_url)` – Retrieves current price from the official retailer link (or structured price source) with timeout/error handling.
* `send_alert_email(recipient_email, shoe_name, current_price, retailer_url)` – Sends an automated email via `smtplib`.
* `check_all_price_alerts()` – Loops through active alerts, compares live price vs. target price, triggers emails, and marks triggered alerts as sent.

#### 5. `stretch_features.py` (Optional Stretch Goals)
* `compute_spending_habits(user_id)` & `assign_shopper_archetype(stats)` – Calculates total spent, favorite brand, keep-to-return ratio, and maps the user to an archetype (*Impulse Buyer*, *Window Shopper*, *Brand Loyalist*).
* `enter_raffle(user_id, raffle_id)` & `draw_raffle_winner(raffle_id)` – Runs simulated limited-edition drops.
* `recalculate_resell_prices(activity_df)` & `trade_closet_shoe(seller_id, buyer_id, shoe_id)` – Adjusts virtual shoe values based on site-wide demand and processes trades.

### External & Standard Libraries Needed
* **Core / Class Topics:**
  * `flask` – Web framework for routing, HTML templates (Jinja2), forms, and user sessions.
  * `pandas` – Reading/writing CSV datasets, filtering catalog data, grouping sales for the Trending Tab, and segmenting user behavior.
  * `pytest` – Automated unit and route testing from the terminal.
* **"Buy It IRL" Module:**
  * `requests` & `beautifulsoup4` – Fetching and parsing retailer product pages for live price checks.
  * `smtplib` & `email.message` *(Python Standard Library)* – Sending automated email notifications.
* **Standard Library Utilities:**
  * `datetime` (time-window filtering for Trending Tab and event timestamps), `csv` (lightweight log appending), `re` (basic email validation), `random` (simulated raffles), `uuid` (unique transaction/purchase IDs).
* **Scope Check:** Every library above is lightweight, widely documented, and directly tied to Python fundamentals, Flask, `pandas`, or a specific proposal feature—no unnecessary frameworks are included.

---

## Step 5: Rough UI Sketch

### Main User Interaction Sequence
```text
[1. Catalog / Home] ──(Filter / Search)──> [Filtered Shoe Grid]
        │                                          │
        │ (Click Shoe)                             │ (Click Shoe)
        ▼                                          ▼
[2. Shoe Detail Page] ──(Set Target Price)──> [Buy It IRL Alert Saved -> Email on Drop]
        │
        │ (Select Size & "Add to Cart")
        ▼
[3. Cart & Fake Wallet Checkout] ──("Confirm Purchase")──> [Wallet Deducted & Logged]
        │
        ▼
[4. Virtual Closet] ──("Return Shoe")──> [Refund Fake Wallet & Log Return]
        │
        ├──("Share Closet / Wishlist")──> [5. Public Shareable Collection Page]
        │
        └──(Top Nav: "Trending")──> [6. Trending Tab (Top 10 by Timeframe)]
                                           │
                                           └──(Stretch Nav)──> [Spending Profile / Raffles / Resell]
```

### Wireframe Mock-Ups

#### Screen 1: Navigation Bar & Catalog Home (`/`)
```text
+------------------------------------------------------------------------+
|  SHOE RETAIL THERAPY   [Catalog] [Trending] [Closet] [Cart(2)]  $1,250 |
+------------------------------------------------------------------------+
|  Search: [________________]  Brand: [All v]  Size: [All v] Max$: [___] |
|                                                              [Filter]  |
+------------------------------------------------------------------------+
|  +-----------------+   +-----------------+   +-----------------+       |
|  |   [Shoe Img]    |   |   [Shoe Img]    |   |   [Shoe Img]    |       |
|  | Jordan 1 High   |   | NB 990v6 Grey   |   | Nike Dunk Low   |       |
|  | $180  [View]    |   | $200  [View]    |   | $115  [View]    |       |
|  +-----------------+   +-----------------+   +-----------------+       |
|  ... (~30 shoes grid) ...                                              |
|  Recommended For You: [Shoe A] [Shoe B] [Shoe C]                       |
+------------------------------------------------------------------------+
```

#### Screen 2: Shoe Detail & "Buy It IRL" (`/shoe/<id>`)
```text
+------------------------------------------------------------------------+
|  < Back to Catalog                                       Wallet: $1,250|
+------------------------------------------------------------------------+
|  +---------------------+   New Balance 990v6 (Grey)                    |
|  |                     |   Brand: New Balance | Style: Runner          |
|  |    [Large Image]    |   Simulated Price: $200.00                    |
|  |                     |   Size: [ 9.5 v ]                             |
|  +---------------------+   [ + Add to Cart ]   [ ♡ Add to Wishlist ]   |
|                                                                        |
|  --- Buy It IRL Price Alert -----------------------------------------  |
|  Email: [ you@email.com ]   Target Price ($): [ 150 ]  [ Set Alert ]   |
+------------------------------------------------------------------------+
```

#### Screen 3: Cart & Fake Wallet Checkout (`/cart`)
```text
+------------------------------------------------------------------------+
|  YOUR CART                                     Fake Wallet: $1,250.00  |
+------------------------------------------------------------------------+
|  1. New Balance 990v6 (Size 9.5)   $200.00                 [ Remove ]  |
|  2. Jordan 1 High (Size 9.5)       $180.00                 [ Remove ]  |
|  --------------------------------------------------------------------  |
|  Subtotal: $380.00   |   Remaining After Purchase: $870.00             |
|                                            [ Complete Fake Purchase ]  |
+------------------------------------------------------------------------+
```

#### Screen 4: Virtual Closet & Sharing (`/closet`)
```text
+------------------------------------------------------------------------+
|  MY VIRTUAL CLOSET             [ Share Closet Link ] [ View Wishlist ] |
+------------------------------------------------------------------------+
|  +--------------------+  +--------------------+                        |
|  | NB 990v6 (Sz 9.5)  |  | Nike Dunk (Sz 9.5) |                        |
|  | Bought: 11/27/2026 |  | Bought: 11/25/2026 |                        |
|  | Paid: $200         |  | Paid: $115         |                        |
|  |   [ Return Item ]  |  |   [ Return Item ]  |                        |
|  +--------------------+  +--------------------+                        |
|  (Stretch: [ View My Spending Habits & Shopper Archetype -> ])         |
+------------------------------------------------------------------------+
```

#### Screen 5: Trending Tab (`/trending`)
```text
+------------------------------------------------------------------------+
|  TRENDING SNEAKERS (Top 10)   Timeframe: [ 24h ] [ 7 Days* ] [ 30 Days]|
+------------------------------------------------------------------------+
|  #1  Nike Dunk Low Panda        |  42 virtual sales  |  $115  [ View ] |
|  #2  New Balance 990v6 Grey     |  35 virtual sales  |  $200  [ View ] |
|  #3  Jordan 1 Retro High        |  29 virtual sales  |  $180  [ View ] |
|  ... (#4 - #10) ...                                                    |
+------------------------------------------------------------------------+
```

---

## Step 6: Begin Testing Plan Ideas (`pytest`)

All automated tests will be run via `pytest` in the terminal throughout development to catch regressions early.

### 1. Critical Requirement: Catalog Filtering & Search (`store_logic.py`)
* **Expected Behavior Test (`test_filter_shoes_by_brand_and_max_price`):** Load a fixture catalog DataFrame with known brands, sizes, and prices; filter by `brand="Nike"` and `max_price=150`; assert only matching Nike shoes priced at or below $150 are returned.
* **Error / Edge Case Test (`test_filter_shoes_invalid_inputs`):** Pass a negative `max_price`, non-numeric price string, or a brand that does not exist; verify the function handles invalid values cleanly (raising a handled validation error or returning an empty DataFrame without crashing) and that missing CSV files trigger a graceful error response.

### 2. Critical Requirement: Fake Wallet Checkout & Virtual Closet Returns (`store_logic.py`)
* **Expected Behavior Test (`test_purchase_and_return_flow`):** Start a test user with a `$500` fake wallet, purchase a `$200` shoe, and assert wallet balance becomes `$300`, the shoe appears in `closet.csv`, and a `"purchase"` row is written to `activity_log.csv`. Then call `process_return()` on that purchase ID and assert wallet balance returns to `$500`, the shoe is marked returned, and a `"return"` event is logged.
* **Error / Edge Case Test (`test_checkout_insufficient_funds_and_duplicate_return`):** Attempt to buy a `$600` shoe with a `$500` balance and assert checkout is rejected with an insufficient-funds message and zero balance change. Also attempt to return the same `purchase_id` twice and assert the second attempt fails without double-refunding the wallet.

### 3. Critical Requirement: Activity Logging & Trending Tab (`data_analytics.py`)
* **Expected Behavior Test (`test_trending_shoes_timeframe_filtering`):** Populate a temporary `activity_log.csv` with purchase timestamps spanning 2 days ago, 10 days ago, and 45 days ago; call `get_trending_shoes(days=7, top_n=10)` and assert only purchases from the past 7 days are counted and sorted in descending order of sales volume.
* **Error / Edge Case Test (`test_trending_shoes_empty_log_and_invalid_days`):** Test `get_trending_shoes()` against an empty `activity_log.csv` (headers only) and with `days <= 0`; assert it returns an empty list/DataFrame cleanly rather than throwing a `KeyError` or `EmptyDataError`.

### 4. Critical Requirement: "Buy It IRL" Price Alerts (`price_alerts.py`)
* **Expected Behavior Test (`test_price_alert_triggers_email_when_below_target`):** Using `pytest`'s `monkeypatch` to mock `fetch_retailer_price()` returning `$140` and mock `smtplib.SMTP`, set a target price of `$150` and run `check_all_price_alerts()`; assert the mocked email function is called once with the correct recipient and shoe details, and the alert is marked as notified.
* **Error / Edge Case Test (`test_price_alert_bad_email_and_network_timeout`):** Verify `save_price_alert()` rejects malformed emails (e.g., `"not-an-email"`) or target prices `<= 0`. Mock a `requests.Timeout` inside `fetch_retailer_price()` and assert `check_all_price_alerts()` logs the failure safely and continues checking remaining alerts without crashing.

---

## Step 7: Organized Notes & Documentation Log

### Checkpoint Readiness Checklist
* [x] Proposal reviewed and summarized, including two-person Store Side / Data Side split.
* [x] Web search verification completed and partial reference tutorials documented.
* [x] AI full-implementation limitation assessed with practical fallback noted for "Buy It IRL."
* [x] Technical requirements, inputs/outputs, data structures, two class topics, and error-handling points outlined.
* [x] Partner project plan, phased milestones, and GitHub/communication workflow documented.
* [x] Scoped software architecture, module/function list, and libraries defined.
* [x] Rough UI interaction flow and screen wireframes sketched.
* [x] Specific `pytest` happy-path and error-case tests outlined for core requirements.

### Documented Sources & AI Usage Note
* **Sources Referenced:**
  * Oxylabs, *How to Build a Price Tracker With Python* (GitHub) – Reference for CSV-backed price monitoring with `pandas`, `requests`, `BeautifulSoup`, and `smtplib`.
  * Victor Lourme, *Sneaker price tracker in Python: watch StockX asks by size* – Reference for sneaker-size price tracking edge cases.
* **AI Usage Note:** AI was used at this checkpoint to summarize the approved proposal, draft the initial technical requirements, project plan, scoped software design, ASCII UI wireframes, and `pytest` plan. Before starting Phase 1 coding, both partners will review and edit these notes (e.g., confirming exact Store/Data partner assignments and final CSV column names) so we maintain full understanding of our design and avoid over-relying on AI generation.