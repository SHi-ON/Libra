from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, Iterable, List

import requests
import tomllib
from requests import Session
from requests.exceptions import ConnectionError, HTTPError, Timeout, TooManyRedirects

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

CONFIG_PATH = Path(__file__).with_name("env.toml")
CMC_API_LISTINGS_URL = (
    "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/latest"
)
CMC_CURRENCY_PAGE_URL = "https://coinmarketcap.com/currencies/{}/"


def load_api_key(config_path: Path = CONFIG_PATH) -> str:
    """Read the CoinMarketCap API key from a TOML config file."""

    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found at {config_path}. Copy env-example.toml to env.toml and add your key."
        )

    config = tomllib.loads(config_path.read_text())
    api_key = config.get("api", {}).get("cmc_key")
    if not api_key:
        raise ValueError("Missing [api].cmc_key in env.toml")
    return api_key


def get_crypto_data(api_key: str, limit: int = 500) -> List[Dict]:
    session = Session()
    headers_params = {
        "Accepts": "application/json",
        "X-CMC_PRO_API_KEY": api_key,
    }
    session.headers.update(headers_params)

    request_params = {
        "start": "1",
        "limit": str(limit),
        "convert": "USD",
    }

    try:
        response = session.get(url=CMC_API_LISTINGS_URL, params=request_params, timeout=15)
        response.raise_for_status()
        crypto_content = response.json()
        return crypto_content.get("data", [])
    except (ConnectionError, Timeout, TooManyRedirects, HTTPError) as exc:
        logging.exception(exc)
        return []


def get_added_since_yesterday(data: Iterable[Dict]) -> List[str]:
    today = date.today()
    yesterday_str = str(today - timedelta(days=1))
    yesterday_datetime = datetime.strptime(yesterday_str, "%Y-%m-%d")

    recent: List[str] = []
    for entry in data:
        date_added_str = entry.get("date_added", "").split("T")[0]
        if not date_added_str:
            continue
        date_added_datetime = datetime.strptime(date_added_str, "%Y-%m-%d")
        if yesterday_datetime < date_added_datetime:
            recent.append(entry["name"])
            logging.info("New listing: %-40s %s", entry["name"], date_added_str)
    return recent


def _extract_watchlist_count(page_html: str) -> int | None:
    match = re.search(r"([0-9,]+)\s+watchlists", page_html, flags=re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1).replace(",", ""))


def get_sorted_by_watchlist(data: List[Dict], max_items: int = 300) -> Dict[str, int]:
    def _fetch_watchlist(slug: str) -> int | None:
        page = requests.get(CMC_CURRENCY_PAGE_URL.format(slug), timeout=10)
        if not page.ok:
            logging.warning("Skipping %s due to HTTP %s", slug, page.status_code)
            return None
        return _extract_watchlist_count(page.text)

    crypto_slugs = [entry["slug"] for entry in data][:max_items]
    wl_counts: Dict[str, int] = {}
    for i, slug in enumerate(crypto_slugs):
        if i and i % 5 == 0:
            time.sleep(5)
        count = _fetch_watchlist(slug)
        if count is None:
            continue
        wl_counts[slug] = count
        logging.info("%s watchlists: %s", slug, count)

    wl_counts = dict(sorted(wl_counts.items(), key=lambda x: x[1], reverse=True))
    return wl_counts


def main() -> None:
    try:
        api_key = load_api_key()
    except (FileNotFoundError, ValueError) as exc:
        logging.error(exc)
        return

    data = get_crypto_data(api_key)
    if not data:
        logging.error("No data returned from CoinMarketCap")
        return

    get_added_since_yesterday(data)
    wl_counts = get_sorted_by_watchlist(data)

    dates = {d["slug"]: d["date_added"] for d in data}

    for i, (slug, count) in enumerate(wl_counts.items()):
        print(f"{i} - {dates.get(slug, 'n/a')} - {slug}\t{count:,}")


if __name__ == "__main__":
    main()
