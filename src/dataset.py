from __future__ import annotations

import time
import random
from typing import List, Dict, Any, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
import pandas as pd

# -----------------------------
# Shared request headers
# -----------------------------
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    )
}

SEARCH_URL = "https://www.bestbuy.com/site/searchpage.jsp?st=hyperx+headset"
REVIEWS_BASE_URL = "https://www.bestbuy.com/ugc/v2/reviews"


# -------------------------------------------------------
# 1. Use BeautifulSoup to get SKUs from the search page
# -------------------------------------------------------

# Limits to keep things sane while you test
MAX_PRODUCTS: Optional[int] = 3      # set to None for all products on page
MAX_REVIEW_PAGES: Optional[int] = 3  # set to None for all review pages


# -----------------------------
# Session with retries
# -----------------------------
def make_session() -> requests.Session:
    """Create a requests Session with retry + backoff."""
    session = requests.Session()
    session.headers.update(HEADERS)

    retry_policy = Retry(
        total=5,                # total retries
        backoff_factor=1.0,     # wait 1s, 2s, 4s, ... between retries
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )

    adapter = HTTPAdapter(max_retries=retry_policy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    return session


# -------------------------------------------------------
# 1. Get products (SKUs) from search page
# -------------------------------------------------------
def get_products_from_search(session: requests.Session, url: str) -> List[Dict[str, str]]:
    print(f"➡  Requesting search page: {url}")

    try:
        resp = session.get(url, timeout=(5, 30))  # (connect_timeout, read_timeout)
        print(f"   Search page status: {resp.status_code}")
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        print("   ❌ Timed out while loading search page.")
        return []
    except requests.exceptions.RequestException as e:
        print(f"   ❌ Request error while loading search page: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    products: List[Dict[str, str]] = []
    for item in soup.select(".sku-item"):
        sku = item.get("data-sku-id")
        name_tag = item.select_one(".sku-header a")

        if not sku or not name_tag:
            continue

        name = name_tag.get_text(strip=True)
        pdp_path = name_tag["href"]
        pdp_url = "https://www.bestbuy.com" + pdp_path

        products.append(
            {
                "sku": sku,
                "name": name,
                "url": pdp_url,
            }
        )

    print(f"✅ Found {len(products)} products on search page.")

    # respect MAX_PRODUCTS limit while testing
    if MAX_PRODUCTS is not None:
        products = products[:MAX_PRODUCTS]

    return products

session = make_session()

products = get_products_from_search(session, SEARCH_URL)
resp = requests.get("https://www.bestbuy.com", headers=HEADERS, timeout=10)
print(resp.status_code, len(resp.text))

# -------------------------------------------------------
# 2. Helpers for the reviews API you found
# -------------------------------------------------------
def get_reviews_page(sku: str, page: int = 1, page_size: int = 20):
    params = {
        "sku": sku,
        "page": page,
        "pageSize": page_size,
        "sort": "BEST_REVIEW",
        "variant": "A",
    }
    r = requests.get(REVIEWS_BASE_URL, headers=HEADERS, params=params)
    r.raise_for_status()
    return r.json()


def parse_topics(json_obj, sku: str):
    rows = []
    for t in json_obj.get("topics", []):
        rows.append(
            {
                "sku": sku,
                "review_id": t["id"],
                "rating": t["rating"],
                "recommended": t["recommended"],
                "title": t["title"],
                "text": t["text"],
                "author": t["author"],
                "submissionTime": t["submissionTime"],
                "pros": ", ".join(t.get("pros") or []),
                "cons": ", ".join(t.get("cons") or []),
                "daysOfOwnership": t.get("daysOfOwnership"),
            }
        )
    return rows


def get_all_reviews_for_sku(sku: str, max_pages: int | None = None):
    first = get_reviews_page(sku, page=1)
    total_pages = first["totalPages"]
    if max_pages is not None:
        total_pages = min(total_pages, max_pages)

    all_rows = parse_topics(first, sku)

    for page in range(2, total_pages + 1):
        data = get_reviews_page(sku, page=page)
        all_rows.extend(parse_topics(data, sku))
        print(f"  fetched page {page}/{total_pages} for sku {sku}")
        time.sleep(0.3)  # be polite

    return all_rows


# -------------------------------------------------------
# 3. Glue it all together
# -------------------------------------------------------
def main():
    products = get_products_from_search(SEARCH_URL)
    print(f"Found {len(products)} products on search page.")
    for p in products:
        print(f"- {p['sku']}: {p['name']}")

    all_reviews = []

    # while testing, limit to 1–2 SKUs and a few pages
    for product in products[:3]:     # change [:3] to remove limit
        sku = product["sku"]
        name = product["name"]
        print(f"\nScraping reviews for {sku} - {name}")
        reviews = get_all_reviews_for_sku(sku, max_pages=3)  # set to None for ALL pages
        all_reviews.extend(reviews)

    df = pd.DataFrame(all_reviews)
    df.to_csv("hyperx_headset_reviews.csv", index=False)
    print(f"\nSaved {len(df)} reviews to hyperx_headset_reviews.csv")


if __name__ == "__main__":
    main()
