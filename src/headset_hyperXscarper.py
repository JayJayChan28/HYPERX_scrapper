import requests
from bs4 import BeautifulSoup
import pandas as pd

HEADSETS_URL = "https://hyperx.com/collections/headsets"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    )
}

def get_hyperx_headsets(url: str):
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    products = []
    seen = set()

    # Grab all <a> tags that look like product links
    for a in soup.select("a"):
        href = a.get("href") or ""
        text = a.get_text(strip=True)

        # HyperX product URLs usually look like /products/...
        if not href.startswith("/products/"):
            continue

        # Filter to “headset” products by name
        if "headset" not in text.lower():
            continue

        # Avoid duplicates
        key = (href, text)
        if key in seen:
            continue
        seen.add(key)

        full_url = "https://hyperx.com" + href
        products.append(
            {
                "name": text,
                "url": full_url,
            }
        )

    print(f"Found {len(products)} headsets")
    return products


HEADERS = {"User-Agent": "Mozilla/5.0"}
if __name__ == "__main__":
    headsets = get_hyperx_headsets(HEADSETS_URL)
    print(f"Found {len(headsets)} headsets")
    for h in headsets:
        print(h)

    # save to CSV
    df = pd.DataFrame(headsets)
    df.to_csv("hyperx_headsets_basic.csv", index=False)
    print("Saved hyperx_headsets_basic.csv")
df = pd.read_csv("hyperx_headsets_basic.csv")


def get_reviews_for_product(product_name: str, product_url: str):
    """Return a list of review dicts for a single product."""
    resp = requests.get(product_url, headers=HEADERS, timeout=20)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    reviews = []
    # TODO: change selector based on actual HTML structure
    for block in soup.select(".review"):  # e.g. '.review' or whatever you see in Inspect
        title_tag = block.select_one(".review-title")
        text_tag = block.select_one(".review-text")
        rating_tag = block.select_one(".review-rating")

        reviews.append({
            "product_name": product_name,
            "product_url": product_url,
            "review_title": title_tag.get_text(strip=True) if title_tag else None,
            "review_text": text_tag.get_text(strip=True) if text_tag else None,
            "rating": rating_tag.get_text(strip=True) if rating_tag else None,
        })

    return reviews