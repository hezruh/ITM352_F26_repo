"""Load a licensed sneaker-sales feed for the storefront.

The feed endpoint must be authorized to provide aggregated sales volume. This
module deliberately does not scrape marketplace storefront pages.

Expected JSON:
{
    "source": "Licensed provider",
    "period": "last 30 days",
    "currency": "USD",
    "updated_at": "2026-12-01T00:00:00Z",
    "products": [
        {
            "id": "style-id",
            "name": "Example sneaker",
            "brand": "Example brand",
            "category": "lifestyle",
            "price": 120.0,
            "units_sold": 250,
            "image_url": "https://images.example.com/shoe.jpg",
            "product_url": "https://shop.example.com/shoe"
        }
    ]
}
"""

import json
import math
import os
import ssl
import time
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

FEED_URL_ENV = "POPULAR_SHOES_FEED_URL"
FEED_TOKEN_ENV = "POPULAR_SHOES_FEED_TOKEN"
FEED_CACHE_SECONDS = 900
FEED_TIMEOUT_SECONDS = 8
MAX_FEED_BYTES = 2_000_000
PRODUCT_LIMIT = 30
ALLOWED_CATEGORIES = {
    "lifestyle",
    "running",
    "trail",
    "basketball",
    "skateboarding",
}
MEN_SIZE_KEYS = tuple(f"{size / 2:g}" for size in range(11, 26))

PREVIEW_SHOES = [
    {
        "id": "preview-nike-free-rn-flyknit",
        "name": "Nike Free RN Flyknit",
        "brand": "Nike",
        "category": "running",
        "price": 128.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Red Flyknit upper with a flexible Nike Free sole.",
    },
    {
        "id": "preview-air-jordan-1-high",
        "name": "Air Jordan 1 High",
        "brand": "Jordan",
        "category": "basketball",
        "price": 145.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1552346154-21d32810aba3"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black, red, and white leather high-top sneakers.",
    },
    {
        "id": "preview-puma-white-sneakers",
        "name": "PUMA White Sneakers",
        "brand": "PUMA",
        "category": "lifestyle",
        "price": 110.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1608231387042-66d1773070a5"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Clean white low-top PUMA sneakers.",
    },
    {
        "id": "preview-air-max-deluxe-photo-blue",
        "name": "Nike Air Max Deluxe 'Photo Blue'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 162.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1515955656352-a1fa3ffcd111"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Photo Blue with Wolf Grey, Orange Peel, and black accents.",
    },
    {
        "id": "preview-adidas-samba-og-clay-strata",
        "name": "Adidas Samba OG 'Clay Strata'",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 100.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1695552837468-a336693ff6ae"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White leather and Clay Strata suede with a gum sole.",
    },
    {
        "id": "preview-adidas-superstar-white",
        "name": "Adidas Superstar - White",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 95.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1519931127525-6b6a7619a003"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Classic white Adidas Superstar shell-toe sneakers.",
    },
    {
        "id": "preview-nike-sb-dunk-low-pale-ivory",
        "name": "Nike SB Dunk Low Pro 'Pale Ivory'",
        "brand": "Nike",
        "category": "skateboarding",
        "price": 125.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1750929471162-c8b9a7e3613b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Pale Ivory suede with a white midsole and gum outsole.",
    },
    {
        "id": "preview-nike-dunk-low-disrupt-2-phantom",
        "name": "Nike Dunk Low Disrupt 2 'Phantom'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 115.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1656872254631-1d6d14341be4"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Green and black Dunk Low Disrupt 2 in a Phantom colorway.",
    },
    {
        "id": "preview-adidas-gazelle-bold-cream-green",
        "name": "Adidas Gazelle Bold 'Cream Collegiate Green'",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 120.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1700853010051-dce31802dafc"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Cream and Collegiate Green suede with gold lettering.",
    },
    {
        "id": "preview-air-jordan-4-black-white",
        "name": "Air Jordan 4 - Black/White",
        "brand": "Jordan",
        "category": "basketball",
        "price": 215.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1560906992-4b00de401b90"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Air Jordan 4 basketball sneakers.",
    },
    {
        "id": "preview-new-balance-white-grey",
        "name": "New Balance Sneakers - White/Grey",
        "brand": "New Balance",
        "category": "running",
        "price": 110.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1542272604-78d13c1f741a"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White and grey New Balance athletic sneakers.",
    },
    {
        "id": "preview-air-max-97-silver-bullet",
        "name": "Nike Air Max 97 'Silver Bullet'",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 175.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1579446650032-86effeeb3389"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Metallic silver and grey Air Max 97 with red accents.",
    },
    {
        "id": "preview-converse-chuck-taylor-black-white",
        "name": "Converse Chuck Taylor All Star - Black/White",
        "brand": "Converse",
        "category": "lifestyle",
        "price": 70.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1654147801991-a9fa8594e900"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Converse Chuck Taylor All Star sneakers.",
    },
    {
        "id": "preview-vans-old-skool-black-white",
        "name": "Vans Old Skool - Black/White",
        "brand": "Vans",
        "category": "skateboarding",
        "price": 75.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1516640175543-849c7368499b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Vans Old Skool skate sneakers.",
    },
    {
        "id": "preview-nike-blue-white-sneakers",
        "name": "Nike Sneakers - Blue/White",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 105.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1613166945462-cc582838b56e"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Blue-and-white Nike sneakers with a classic court look.",
    },
    {
        "id": "preview-adidas-ultraboost-laceless-black",
        "name": "Adidas UltraBoost Laceless - Black",
        "brand": "Adidas",
        "category": "running",
        "price": 180.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1511499008188-de491bbbae98"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black laceless UltraBoost with a knit upper.",
    },
    {
        "id": "preview-asics-gel-kayano-mita",
        "name": "ASICS x mita GEL-Kayano Trainer",
        "brand": "ASICS",
        "category": "running",
        "price": 150.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1560072810-1cffb09faf0f"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Blue ASICS x mita GEL-Kayano Trainer.",
    },
    {
        "id": "preview-reebok-club-c-85",
        "name": "Reebok Club C 85",
        "brand": "Reebok",
        "category": "lifestyle",
        "price": 85.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1541597455068-49e3562bdfa4"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White Reebok Club C 85 low-tops with subtle grey accents.",
    },
    {
        "id": "preview-puma-white-red-sneakers",
        "name": "PUMA Sneakers - White/Red",
        "brand": "PUMA",
        "category": "lifestyle",
        "price": 90.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1676379748664-86dc37244f6b"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "White PUMA sneakers with red detailing.",
    },
    {
        "id": "preview-air-force-1-black-white",
        "name": "Nike Air Force 1 - Black/White",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 115.0,
        "units_sold": None,
        "image_url": (
            "https://images.unsplash.com/photo-1543508282-5c1f427f023f"
            "?auto=format&fit=crop&w=700&q=85"
        ),
        "product_url": None,
        "description": "Black-and-white Nike Air Force 1 leather sneakers.",
    },
    {
        "id": "preview-adidas-stan-smith",
        "name": "Adidas Stan Smith",
        "brand": "Adidas",
        "category": "lifestyle",
        "price": 100.0,
        "units_sold": None,
        "image_url": (
            "https://upload.wikimedia.org/wikipedia/commons/0/03/"
            "Stan_Smith_white_and_green.png"
        ),
        "image_credit": "Raizin",
        "image_title": "Stan Smith white and green.png",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Stan_Smith_white_and_green.png"
        ),
        "image_license": "CC BY-SA 3.0",
        "image_license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
        "product_url": None,
        "description": "A clean leather court classic with its signature heel tab.",
    },
    {
        "id": "preview-nike-air-max-90",
        "name": "Nike Air Max 90",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 130.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b3/"
            "Nike_Air_Max_90.jpg/960px-Nike_Air_Max_90.jpg"
        ),
        "image_credit": "Mfagoaguna1",
        "image_title": "Nike Air Max 90.jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/File:Nike_Air_Max_90.jpg"
        ),
        "image_license": "CC BY-SA 4.0",
        "image_license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "product_url": None,
        "description": "A bold retro runner with visible Air cushioning.",
    },
    {
        "id": "preview-nike-air-max-95",
        "name": "Nike Air Max 95",
        "brand": "Nike",
        "category": "lifestyle",
        "price": 175.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/3/34/"
            "Air_Max_95.jpg/960px-Air_Max_95.jpg"
        ),
        "image_credit": "Mr. Carter4",
        "image_title": "Air Max 95.jpg",
        "image_source_url": "https://commons.wikimedia.org/wiki/File:Air_Max_95.jpg",
        "image_license": "Public domain",
        "product_url": None,
        "description": "A layered retro design inspired by human anatomy.",
    },
    {
        "id": "preview-new-balance-574",
        "name": "New Balance 574",
        "brand": "New Balance",
        "category": "lifestyle",
        "price": 100.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a2/"
            "New_Balance_574_Classic._%2817079561049%29.jpg/"
            "960px-New_Balance_574_Classic._%2817079561049%29.jpg"
        ),
        "image_credit": "MIKI Yoshihito",
        "image_title": "New Balance 574 Classic. (17079561049).jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:New_Balance_574_Classic._(17079561049).jpg"
        ),
        "image_license": "CC BY 2.0",
        "image_license_url": "https://creativecommons.org/licenses/by/2.0/",
        "product_url": None,
        "description": "A versatile suede-and-mesh everyday classic.",
    },
    {
        "id": "preview-new-balance-990",
        "name": "New Balance 990",
        "brand": "New Balance",
        "category": "running",
        "price": 185.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/4/42/"
            "New_Balance_Women%27s_990_Running_Shoes.jpg/"
            "960px-New_Balance_Women%27s_990_Running_Shoes.jpg"
        ),
        "image_credit": "slgckgc",
        "image_title": "New Balance Women's 990 Running Shoes.jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:New_Balance_Women%27s_990_Running_Shoes.jpg"
        ),
        "image_license": "CC BY 2.0",
        "image_license_url": "https://creativecommons.org/licenses/by/2.0/",
        "product_url": None,
        "description": "A premium heritage running shoe known for all-day comfort.",
    },
    {
        "id": "preview-air-jordan-11",
        "name": "Air Jordan 11",
        "brand": "Jordan",
        "category": "basketball",
        "price": 230.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/c/ce/"
            "Air_Jordan_XI_%28cropped%29.jpg/"
            "960px-Air_Jordan_XI_%28cropped%29.jpg"
        ),
        "image_credit": "2Pacalyp",
        "image_title": "Air Jordan XI (cropped).jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Air_Jordan_XI_(cropped).jpg"
        ),
        "image_license": "CC BY-SA 4.0",
        "image_license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "product_url": None,
        "description": "A landmark basketball silhouette with patent-leather accents.",
    },
    {
        "id": "preview-nike-pegasus-41",
        "name": "Nike Pegasus 41",
        "brand": "Nike",
        "category": "running",
        "price": 140.0,
        "units_sold": None,
        "image_url": (
            "https://nmp.about.nike.com/about/prod/"
            "5593cfa7-39ca-407f-a2f2-4347be5c2d96/"
            "su24-peg41-volt-womens-lateral-re.jpg?"
            "m=eyJlZGl0cyI6eyJqcGVnIjp7InF1YWxpdHkiOjEwMH0s"
            "IndlYnAiOnsicXVhbGl0eSI6MTAwfSwiZXh0cmFjdCI6eyJs"
            "ZWZ0IjowLCJ0b3AiOjAsIndpZHRoIjozMDAwLCJoZWlnaHQi"
            "OjIyNTB9LCJyZXNpemUiOnsid2lkdGgiOjM4NDB9fX0%3D"
            "&s=9894ea59b1a4357ab3f1c53b4aa95da43c628757f1a6e1dfad1a5f927a944361"
        ),
        "image_credit": "Nike, official newsroom image",
        "image_title": "Nike Pegasus 41 (Volt) official newsroom image",
        "image_source_url": (
            "https://about.nike.com/en/newsroom/releases/"
            "nike-pegasus-41-official-images"
        ),
        "image_license": "© Nike; rights reserved",
        "product_url": None,
        "description": "A responsive neutral road-running shoe for daily miles.",
    },
    {
        "id": "preview-asics-gel-1130",
        "name": "ASICS GEL-1130",
        "brand": "ASICS",
        "category": "running",
        "price": 100.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/3/35/"
            "Asics_Gel-1130.jpg/960px-Asics_Gel-1130.jpg"
        ),
        "image_credit": "LeDroider",
        "image_title": "Asics Gel-1130.jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/File:Asics_Gel-1130.jpg"
        ),
        "image_license": "CC0 1.0",
        "image_license_url": (
            "https://creativecommons.org/publicdomain/zero/1.0/"
        ),
        "product_url": None,
        "description": "A retro stability runner with signature GEL cushioning.",
    },
    {
        "id": "preview-vans-classic-slip-on",
        "name": "Vans Classic Slip-On",
        "brand": "Vans",
        "category": "skateboarding",
        "price": 65.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/f/f2/"
            "Vans_sneakers_and_socks.jpg/960px-Vans_sneakers_and_socks.jpg"
        ),
        "image_credit": "Downtowngal",
        "image_title": "Vans sneakers and socks.jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Vans_sneakers_and_socks.jpg"
        ),
        "image_license": "CC BY-SA 4.0",
        "image_license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "product_url": None,
        "description": "A low-profile skate staple with an easy slip-on fit.",
    },
    {
        "id": "preview-nike-vomero-5",
        "name": "Nike Zoom Vomero 5",
        "brand": "Nike",
        "category": "running",
        "price": 160.0,
        "units_sold": None,
        "image_url": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/7/7a/"
            "Nike_Zoom_Vomero_5.jpg/960px-Nike_Zoom_Vomero_5.jpg"
        ),
        "image_credit": "LeDroider",
        "image_title": "Nike Zoom Vomero 5.jpg",
        "image_source_url": (
            "https://commons.wikimedia.org/wiki/File:Nike_Zoom_Vomero_5.jpg"
        ),
        "image_license": "CC0 1.0",
        "image_license_url": (
            "https://creativecommons.org/publicdomain/zero/1.0/"
        ),
        "product_url": None,
        "description": "A cushioned retro runner reimagined for everyday wear.",
    },
]

PREVIEW_DETAILS = {
    "preview-nike-free-rn-flyknit": {
        "colors": ["Red", "Black"],
        "release_year": 2016,
    },
    "preview-air-jordan-1-high": {
        "colors": ["Black", "Red", "White"],
        "release_year": 1985,
    },
    "preview-puma-white-sneakers": {
        "colors": ["White"],
        "release_year": None,
    },
    "preview-air-max-deluxe-photo-blue": {
        "colors": ["Photo Blue", "Wolf Grey", "Orange", "Black"],
        "release_year": 1999,
    },
    "preview-adidas-samba-og-clay-strata": {
        "colors": ["White", "Clay Strata", "Brown"],
        "release_year": 1950,
    },
    "preview-adidas-superstar-white": {
        "colors": ["White", "Black"],
        "release_year": 1969,
    },
    "preview-nike-sb-dunk-low-pale-ivory": {
        "colors": ["Pale Ivory", "Sail", "Gum"],
        "release_year": 2002,
    },
    "preview-nike-dunk-low-disrupt-2-phantom": {
        "colors": ["Green", "Black", "Phantom"],
        "release_year": 2022,
    },
    "preview-adidas-gazelle-bold-cream-green": {
        "colors": ["Cream", "Collegiate Green"],
        "release_year": 2022,
    },
    "preview-air-jordan-4-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1989,
    },
    "preview-new-balance-white-grey": {
        "colors": ["White", "Grey"],
        "release_year": None,
    },
    "preview-air-max-97-silver-bullet": {
        "colors": ["Metallic Silver", "Grey", "Red"],
        "release_year": 1997,
    },
    "preview-converse-chuck-taylor-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1917,
    },
    "preview-vans-old-skool-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1977,
    },
    "preview-nike-blue-white-sneakers": {
        "colors": ["Blue", "White"],
        "release_year": None,
    },
    "preview-adidas-ultraboost-laceless-black": {
        "colors": ["Black"],
        "release_year": 2015,
    },
    "preview-asics-gel-kayano-mita": {
        "colors": ["Blue", "Grey", "White"],
        "release_year": 1993,
    },
    "preview-reebok-club-c-85": {
        "colors": ["White", "Grey"],
        "release_year": 1985,
    },
    "preview-puma-white-red-sneakers": {
        "colors": ["White", "Red"],
        "release_year": None,
    },
    "preview-air-force-1-black-white": {
        "colors": ["Black", "White"],
        "release_year": 1982,
    },
    "preview-adidas-stan-smith": {
        "colors": ["White", "Green"],
        "release_year": 1965,
    },
    "preview-nike-air-max-90": {
        "colors": ["White", "Black", "Grey"],
        "release_year": 1990,
    },
    "preview-nike-air-max-95": {
        "colors": ["Grey", "Black"],
        "release_year": 1995,
    },
    "preview-new-balance-574": {
        "colors": ["Grey", "White"],
        "release_year": 1988,
    },
    "preview-new-balance-990": {
        "colors": ["Grey", "White"],
        "release_year": 1982,
    },
    "preview-air-jordan-11": {
        "colors": ["Black", "White"],
        "release_year": 1995,
    },
    "preview-nike-pegasus-41": {
        "colors": ["Volt Green", "Black"],
        "release_year": 2024,
    },
    "preview-asics-gel-1130": {
        "colors": ["Grey", "White"],
        "release_year": 2008,
    },
    "preview-vans-classic-slip-on": {
        "colors": ["Black", "White"],
        "release_year": 1977,
    },
    "preview-nike-vomero-5": {
        "colors": ["Blue", "White", "Grey"],
        "release_year": 2010,
    },
}

PREVIEW_SIZE_PRICES = {
    "preview-nike-free-rn-flyknit": {
        "5.5": 249, "6": None, "6.5": 195, "7": None, "7.5": None,
        "8": None, "8.5": None, "9": 165, "9.5": None, "10": None,
        "10.5": None,
    },
    "preview-air-jordan-1-high": {
        "8": 233, "8.5": 225, "9": 249, "9.5": 266, "10": 282,
        "10.5": 290, "11": 295, "11.5": 299, "12": 284, "12.5": 280,
    },
    "preview-puma-white-sneakers": {
        "5.5": 87, "6": 55, "6.5": 76, "7": 58, "7.5": 70,
        "8": 67, "8.5": 85, "9": 80, "9.5": 83, "10": 68,
        "10.5": 66, "11": 72,
    },
    "preview-air-max-deluxe-photo-blue": {
        "5.5": 87, "6": 55, "6.5": 76, "7": 58, "7.5": 70,
        "8": 67, "8.5": 85, "9": 80, "9.5": 83, "10": 68,
        "10.5": 66, "11": 72, "11.5": 77, "12": 67,
    },
    "preview-adidas-samba-og-clay-strata": {
        "6": None, "6.5": None, "7": None, "7.5": None, "8": 510,
        "8.5": None, "9": 399, "9.5": None, "10": None, "10.5": 535,
        "11": 411, "11.5": None, "12": None, "12.5": 550,
    },
    "preview-adidas-superstar-white": {
        "5.5": 48, "6": 202, "6.5": 166, "7": 116, "7.5": 206,
        "8": 144, "8.5": 178, "9": 247, "9.5": 95, "10": 95,
        "10.5": 177, "11": 95, "11.5": 79, "12": 192, "12.5": 223,
    },
    "preview-nike-sb-dunk-low-pale-ivory": {
        "5.5": 206, "6": 185, "6.5": 248, "7": 296, "7.5": 220,
        "8": 292, "8.5": 343, "9": 172, "9.5": 150, "10": 139,
        "10.5": 179, "11": 341, "11.5": 250, "12": 143, "12.5": None,
    },
    "preview-nike-dunk-low-disrupt-2-phantom": {
        "5.5": 74, "6": 143, "6.5": 171, "7": 115, "7.5": 153,
        "8": 169, "8.5": 181, "9": 176, "9.5": 117, "10": 127,
        "10.5": 155,
    },
    "preview-adidas-gazelle-bold-cream-green": {
        "5.5": 85, "6": 204, "6.5": 71, "7": 71, "7.5": 56,
        "8": 126, "8.5": 87, "9": 41, "9.5": 57, "10": 123,
        "10.5": None, "11": None,
    },
    "preview-air-jordan-4-black-white": {
        "5.5": 304, "6": 294, "6.5": 275, "7": 250, "7.5": 259,
        "8": 244, "8.5": 256, "9": 248, "9.5": 249, "10": 250,
        "10.5": 260, "11": 244, "11.5": 249, "12": 249,
    },
    "preview-new-balance-white-grey": {
        "5.5": 99, "6": 161, "6.5": 278, "7": 282, "7.5": 109,
        "8": 258, "8.5": 120, "9": 137, "9.5": 49, "10": 148,
        "10.5": 120, "11": 177, "11.5": 119, "12": 284, "12.5": 120,
    },
    "preview-air-max-97-silver-bullet": {
        "5.5": None, "6": None, "6.5": 346, "7": 297, "7.5": 341,
        "8": 299, "8.5": 277, "9": 217, "9.5": 269, "10": 315,
        "10.5": 260, "11": 264, "11.5": 231, "12": 305, "12.5": 225,
    },
    "preview-converse-chuck-taylor-black-white": {
        "5.5": 79, "6": 67, "6.5": 102, "7": 66, "7.5": 64,
        "8": 68, "8.5": 66, "9": 73, "9.5": 69, "10": 66,
        "10.5": 68, "11": 64, "11.5": 56,
    },
    "preview-vans-old-skool-black-white": {
        "5.5": 49, "6": 47, "6.5": 48, "7": 44, "7.5": 45,
        "8": 54, "8.5": 53, "9": 48, "9.5": 48, "10": 53,
        "10.5": 47, "11": 48, "11.5": 126, "12": 57,
    },
    "preview-nike-blue-white-sneakers": {
        "5.5": None, "6": 377, "6.5": 385, "7": 260, "7.5": 453,
        "8": 516, "8.5": 333, "9": None, "9.5": 140, "10": 182,
        "10.5": None, "11": None, "11.5": None, "12": None,
        "12.5": None,
    },
    "preview-adidas-ultraboost-laceless-black": {
        "5.5": None, "6": 202, "6.5": 111, "7": 60, "7.5": 88,
        "8": 90, "8.5": 102, "9": 130, "9.5": 193, "10": 208,
        "10.5": 211, "11": 214, "11.5": 230, "12": 217,
        "12.5": None,
    },
    "preview-asics-gel-kayano-mita": {
        "5.5": None, "6": None, "6.5": None, "7": None, "7.5": None,
        "8": 199, "8.5": 229, "9": 199, "9.5": 226, "10": 200,
        "10.5": 199, "11": 200, "11.5": 220, "12": None,
        "12.5": None,
    },
    "preview-reebok-club-c-85": {
        "5.5": 188, "6": 115, "6.5": 119, "7": 130, "7.5": 131,
        "8": 82, "8.5": 93, "9": 111, "9.5": 117, "10": 115,
        "10.5": 157, "11": 173, "11.5": 131, "12": 188,
        "12.5": 131,
    },
    "preview-puma-white-red-sneakers": {
        "5.5": 79, "6": 75, "6.5": 110, "7": 119, "7.5": 119,
        "8": 129, "8.5": 86, "9": 84, "9.5": 107, "10": 79,
        "10.5": 49, "11": 103, "11.5": 113, "12": 113,
        "12.5": None,
    },
    "preview-air-force-1-black-white": {
        "5.5": None, "6": 108, "6.5": 112, "7": 66, "7.5": 75,
        "8": 77, "8.5": 83, "9": 84, "9.5": 77, "10": 85,
        "10.5": 83, "11": 86, "11.5": 76, "12": 79, "12.5": 86,
    },
    "preview-adidas-stan-smith": {
        "5.5": 82, "6": 97, "6.5": 67, "7": 79, "7.5": 96,
        "8": 39, "8.5": 34, "9": 39, "9.5": 56, "10": 69,
        "10.5": 92, "11": 78, "11.5": 106, "12": 84, "12.5": 68,
    },
    "preview-nike-air-max-90": {
        "6": 155, "6.5": 120, "7": 136, "7.5": 100, "8": 72,
        "8.5": 71, "9": 74, "9.5": 83, "10": 73, "10.5": 80,
        "11": 83, "11.5": 83, "12": 79, "12.5": 90,
    },
    "preview-nike-air-max-95": {
        "5.5": 98, "6": 95, "6.5": 100, "7": 129, "7.5": 125,
        "8": 101, "8.5": 138, "9": 170, "9.5": 179, "10": 306,
        "10.5": 198, "11": 186, "11.5": None, "12": 160,
    },
    "preview-new-balance-574": {
        "5.5": 87, "6": 97, "6.5": 85, "7": 55, "7.5": 59,
        "8": 66, "8.5": 46, "9": 72, "9.5": 65, "10": 96,
        "10.5": 57, "11": 77, "11.5": 75, "12": 91,
        "12.5": None,
    },
    "preview-new-balance-990": {
        "6.5": None, "7": 115, "7.5": 147, "8": 139, "8.5": 153,
        "9": 127, "9.5": 160, "10": 153, "10.5": 203, "11": 153,
        "11.5": 119,
    },
    "preview-air-jordan-11": {
        "5.5": 550, "6": 983, "6.5": 998, "7": 698, "7.5": 365,
        "8": 279, "8.5": 309, "9": 329, "9.5": 333, "10": 369,
        "10.5": 391, "11": 447, "11.5": 497, "12": 449,
    },
    "preview-nike-pegasus-41": {
        "6": 546, "6.5": 150, "7": 197, "7.5": 211, "8": 96,
        "8.5": 104, "9": 195, "9.5": 230, "10": 260, "10.5": 253,
        "11": 223, "11.5": 546, "12": 163, "12.5": 207,
    },
    "preview-asics-gel-1130": {
        "5.5": 122, "6": 98, "6.5": 101, "7": 95, "7.5": 85,
        "8": 81, "8.5": 82, "9": 84, "9.5": 88, "10": 96,
        "10.5": 93, "11": 122, "11.5": 126, "12": 137,
        "12.5": 121,
    },
    "preview-vans-classic-slip-on": {
        "5.5": 24, "6": 41, "6.5": 41, "7": 42, "7.5": 42,
        "8": 27, "8.5": 42, "9": 49, "9.5": 42, "10": 32,
        "10.5": 33, "11": 33, "11.5": 42, "12": 49,
    },
    "preview-nike-vomero-5": {
        "5.5": 149, "6": 160, "6.5": 178, "7": 92, "7.5": 83,
        "8": 86, "8.5": 91, "9": 101, "9.5": 112, "10": 133,
        "10.5": 140, "11": 135, "11.5": 133, "12": 97,
    },
}

_feed_cache = None


class MarketFeedError(ValueError):
    """Raised when a configured market-data feed cannot be safely loaded."""


class _SameOriginHTTPSRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        source = urlsplit(request.full_url)
        destination_url = urljoin(request.full_url, new_url)
        destination = urlsplit(destination_url)
        try:
            same_origin = (
                source.hostname == destination.hostname
                and (source.port or 443) == (destination.port or 443)
            )
        except ValueError as error:
            raise MarketFeedError(
                "The market feed returned an invalid redirect."
            ) from error

        if destination.scheme != "https" or not same_origin:
            raise MarketFeedError(
                "The market feed redirected outside its HTTPS origin."
            )
        return super().redirect_request(
            request, response, code, message, headers, destination_url
        )


def _require_https_url(value, field_name):
    if not isinstance(value, str):
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.")

    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        username = parsed.username
        password = parsed.password
    except ValueError as error:
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.") from error
    if (
        parsed.scheme != "https"
        or not hostname
        or username
        or password
    ):
        raise MarketFeedError(f"{field_name} must be an HTTPS URL.")
    return value.strip()


def _required_text(record, field_name, index):
    value = record.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise MarketFeedError(
            f"Product {index} is missing a valid {field_name}."
        )
    return value.strip()


def _positive_price(value, index):
    if isinstance(value, bool):
        raise MarketFeedError(f"Product {index} has an invalid price.")
    try:
        price = float(value)
    except (TypeError, ValueError) as error:
        raise MarketFeedError(
            f"Product {index} has an invalid price."
        ) from error
    if not math.isfinite(price) or price <= 0:
        raise MarketFeedError(f"Product {index} has an invalid price.")
    return price


def _sales_volume(value, index):
    if isinstance(value, bool):
        raise MarketFeedError(f"Product {index} has an invalid units_sold value.")
    try:
        volume = int(value)
    except (TypeError, ValueError) as error:
        raise MarketFeedError(
            f"Product {index} has an invalid units_sold value."
        ) from error
    if volume < 0 or str(value).strip() not in {str(volume), f"{volume}.0"}:
        raise MarketFeedError(f"Product {index} has an invalid units_sold value.")
    return volume


def _color_options(value, index):
    if not isinstance(value, list) or len(value) > 30:
        raise MarketFeedError(f"Product {index} has invalid colors.")
    colors = []
    for color in value:
        if not isinstance(color, str) or not color.strip() or len(color) > 60:
            raise MarketFeedError(f"Product {index} has invalid colors.")
        colors.append(color.strip())
    return colors


def _release_year(value, index):
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 1900
        or value > date.today().year
    ):
        raise MarketFeedError(f"Product {index} has an invalid release_year.")
    return value


def _size_prices(value, index):
    if not isinstance(value, dict) or len(value) > len(MEN_SIZE_KEYS):
        raise MarketFeedError(f"Product {index} has invalid size_prices.")
    if any(size not in MEN_SIZE_KEYS for size in value):
        raise MarketFeedError(f"Product {index} has an unsupported men's size.")
    return {
        size: _positive_price(value[size], index)
        for size in MEN_SIZE_KEYS
        if size in value
    }


def _estimate_missing_preview_size_prices(size_prices, fallback_price):
    """Fill omitted preview sizes from the nearest screenshot prices."""
    known_prices = [
        (index, size_prices[size])
        for index, size in enumerate(MEN_SIZE_KEYS)
        if size in size_prices and size_prices[size] is not None
    ]
    estimated_prices = dict(size_prices)
    estimated_sizes = []

    for index, size in enumerate(MEN_SIZE_KEYS):
        if size in size_prices:
            continue

        lower = next(
            (entry for entry in reversed(known_prices) if entry[0] < index),
            None,
        )
        upper = next(
            (entry for entry in known_prices if entry[0] > index),
            None,
        )
        if lower and upper:
            lower_index, lower_price = lower
            upper_index, upper_price = upper
            fraction = (index - lower_index) / (upper_index - lower_index)
            price = lower_price + (upper_price - lower_price) * fraction
        elif lower:
            price = lower[1]
        elif upper:
            price = upper[1]
        else:
            price = fallback_price

        estimated_prices[size] = int(price + 0.5)
        estimated_sizes.append(size)

    return estimated_prices, estimated_sizes


def validate_market_feed(payload):
    """Validate, normalize, and rank a provider's aggregated product feed."""
    if not isinstance(payload, dict) or not isinstance(
        payload.get("products"), list
    ):
        raise MarketFeedError("The market feed must contain a products list.")
    if len(payload["products"]) > 1000:
        raise MarketFeedError("The market feed contains too many products.")

    source = payload.get("source")
    if not isinstance(source, str) or not source.strip():
        raise MarketFeedError("The market feed is missing its source name.")
    period = payload.get("period")
    if not isinstance(period, str) or not period.strip():
        raise MarketFeedError("The market feed is missing its sales period.")
    if payload.get("currency") != "USD":
        raise MarketFeedError("The market feed must report prices in USD.")
    updated_at = payload.get("updated_at")
    if updated_at is not None and not isinstance(updated_at, str):
        raise MarketFeedError("The market feed has an invalid update timestamp.")

    products = []
    seen_ids = set()
    for index, record in enumerate(payload["products"], start=1):
        if not isinstance(record, dict):
            raise MarketFeedError(f"Product {index} must be an object.")

        product_id = _required_text(record, "id", index)
        if product_id in seen_ids:
            raise MarketFeedError("The market feed contains duplicate product IDs.")
        seen_ids.add(product_id)

        category = record.get("category", "lifestyle")
        if (
            not isinstance(category, str)
            or category.lower() not in ALLOWED_CATEGORIES
        ):
            raise MarketFeedError(
                f"Product {index} has an unsupported shoe category."
            )

        description = record.get("description")
        if description is not None and (
            not isinstance(description, str) or len(description) > 1000
        ):
            raise MarketFeedError(f"Product {index} has an invalid description.")

        products.append(
            {
                "id": product_id,
                "name": _required_text(record, "name", index),
                "brand": _required_text(record, "brand", index),
                "category": category.lower(),
                "price": _positive_price(record.get("price"), index),
                "units_sold": _sales_volume(record.get("units_sold"), index),
                "image_url": _require_https_url(
                    record.get("image_url"), f"Product {index} image_url"
                ),
                "product_url": _require_https_url(
                    record.get("product_url"), f"Product {index} product_url"
                ),
                "colors": _color_options(record.get("colors", []), index),
                "release_year": _release_year(
                    record.get("release_year"), index
                ),
                "size_prices": _size_prices(
                    record.get("size_prices", {}), index
                ),
                "detail_description": description.strip() if description else None,
                "description": f"Reported sales volume: {record['units_sold']} units.",
            }
        )

    price_metric = payload.get("price_metric")
    if price_metric is not None and (
        not isinstance(price_metric, str) or not price_metric.strip()
    ):
        raise MarketFeedError("The market feed has an invalid price_metric.")
    if any(product["size_prices"] for product in products) and not price_metric:
        raise MarketFeedError(
            "The market feed must name its price_metric when size prices are provided."
        )

    products.sort(
        key=lambda product: (
            -product["units_sold"],
            product["name"].casefold(),
        )
    )
    return {
        "source": source.strip(),
        "period": period.strip(),
        "currency": "USD",
        "updated_at": updated_at,
        "price_metric": price_metric.strip() if price_metric else None,
        "products": products[:PRODUCT_LIMIT],
        "is_live": True,
        "notice": (
            f"Ranked by units sold over {period.strip()} from {source.strip()}."
        ),
    }


def preview_feed(notice=None):
    """Return clearly identified local preview products when no feed is usable."""
    products = []
    for product in PREVIEW_SHOES:
        details = PREVIEW_DETAILS.get(product["id"], {})
        screenshot_prices = PREVIEW_SIZE_PRICES.get(product["id"], {})
        size_prices, estimated_sizes = _estimate_missing_preview_size_prices(
            screenshot_prices, product["price"]
        )
        products.append(
            {
                **product,
                "colors": list(details.get("colors", [])),
                "release_year": details.get("release_year"),
                "size_prices": size_prices,
                "estimated_sizes": estimated_sizes,
                "detail_description": product["description"],
            }
        )
    return {
        "source": "Preview catalog",
        "period": None,
        "currency": "USD",
        "updated_at": None,
        "price_metric": "Prices transcribed from user-provided screenshots",
        "products": products,
        "is_live": False,
        "notice": notice
        or (
            "Preview shoes only. Configure an authorized HTTPS sales feed to "
            "show marketplace volume rankings."
        ),
    }


def generate_shoe_bio(product):
    """Build a short shoe bio from catalog facts without inventing missing data."""
    category_descriptions = {
        "lifestyle": "everyday",
        "running": "running",
        "trail": "trail",
        "basketball": "basketball",
        "skateboarding": "skateboarding",
    }
    category = category_descriptions.get(product["category"], "casual")
    paragraphs = [
        f"The {product['name']} is a {category} sneaker from {product['brand']}."
    ]
    if product.get("release_year"):
        paragraphs.append(
            f"The silhouette first appeared in {product['release_year']}."
        )
    if product.get("detail_description"):
        paragraphs.append(product["detail_description"])
    if product.get("colors"):
        paragraphs.append(
            f"Listed colors: {', '.join(product['colors'])}."
        )
    return " ".join(paragraphs)


def load_market_feed():
    """Fetch and rank an authorized JSON feed, caching it for 15 minutes."""
    global _feed_cache

    feed_url = os.environ.get(FEED_URL_ENV, "").strip()
    if not feed_url:
        return preview_feed()

    feed_url = _require_https_url(feed_url, FEED_URL_ENV)
    now = time.monotonic()
    if _feed_cache and _feed_cache[0] == feed_url:
        cached_at, cached_feed = _feed_cache[1], _feed_cache[2]
        if now - cached_at < FEED_CACHE_SECONDS:
            return cached_feed

    headers = {"Accept": "application/json", "User-Agent": "SoleTherapy/1.0"}
    token = os.environ.get(FEED_TOKEN_ENV, "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(feed_url, headers=headers)
    opener = build_opener(
        HTTPSHandler(context=ssl.create_default_context()),
        _SameOriginHTTPSRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=FEED_TIMEOUT_SECONDS) as response:
            body = response.read(MAX_FEED_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise MarketFeedError(
            "The configured market feed could not be reached."
        ) from error

    if len(body) > MAX_FEED_BYTES:
        raise MarketFeedError("The configured market feed is too large.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MarketFeedError(
            "The configured market feed did not return valid JSON."
        ) from error

    feed = validate_market_feed(payload)
    _feed_cache = (feed_url, now, feed)
    return feed
