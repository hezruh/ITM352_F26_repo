# Assignment 4: Shoe Retail Therapy

This project is a sneaker storefront made with Python and Flask. It lets
visitors look through shoes and try out shopping with pretend money. Nothing
in the app makes a real shoe purchase.

## What the app can do

- Browse and search the shoe catalog, and view details and available sizes.
- Add shoes to a cart, check out with a pretend wallet, and manage a virtual
  closet and wishlist.
- Return virtual closet items and share a closet or wishlist with a link.
- View trending shoes and a spending summary with a shopper archetype.
- Enter simulated sneaker raffles.
- Preview a demo-only Buy It IRL price-alert confirmation.

The trending page uses preview data when an authorized market feed has not
been configured. The Buy It IRL screen displays a confirmation preview only; it
does not monitor retailer prices or send email.

## Run the app

You need Python 3. From this folder, install the packages and start the app:

```sh
python3 -m pip install Flask pandas
python3 Assignment4Program.py
```

Then open [http://127.0.0.1:5052](http://127.0.0.1:5052) in a browser. If you
get a `No module named pandas` error, install pandas in the same Python
environment that you use to run the app.

## Run the tests

From this folder, run:

```sh
python3 -m unittest discover -s tests
```

## Project files

- `Assignment4Program.py` runs the Flask app and connects the storefront
  features.
- `popular_shoes.py`, `price_alerts.py`, `data_analysis.py`, and
  `stretch_features.py` contain supporting features.
- `templates/` contains the pages, and `static/` contains the CSS and
  JavaScript.
- `data/` contains CSV files used by the data features. The app saves its
  storefront state in `storefront.sqlite3` by default.
- `tests/` contains the automated tests.

## Optional configuration

The app can use an authorized popular-shoes feed. Setup details and the
supported feed format are in
[MARKET_FEED.md](./MARKET_FEED.md). Keep API credentials private and do not
commit them to the project.
