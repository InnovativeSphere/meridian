"""
weather.py — Historical rainfall data fetcher for Meridian.
Queries the free Open‑Meteo API with automatic retries for transient network errors.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
import requests
import time
from typing import Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import settings

_cache: Dict[Tuple[float, float, int, int], Dict[str, float]] = {}

# Retry settings
MAX_RETRIES = 3
INITIAL_TIMEOUT = 10  # seconds


def _call_api_with_retry(url: str, timeout: int = INITIAL_TIMEOUT, retries: int = MAX_RETRIES):
    """Call a URL with retries on connection/timeout errors."""
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            last_exc = e
            if attempt < retries:
                wait = 2 ** (attempt - 1)  # exponential backoff: 1, 2, 4 seconds
                print(f"  ⚠️ Attempt {attempt}/{retries} failed. Retrying in {wait}s...")
                time.sleep(wait)
        except Exception as e:
            # Non‑retryable error (e.g., bad request)
            print(f"  ❌ API error: {e}")
            return None
    print(f"  ❌ API call failed after {retries} attempts: {last_exc}")
    return None


def _fetch_monthly_precipitation(lat: float, lon: float, year: int, month: int) -> float | None:
    start_date = f"{year}-{month:02d}-01"
    if month == 12:
        end_date = f"{year}-12-31"
    else:
        end_date = (datetime(year, month + 1, 1) - timedelta(days=1)).strftime("%Y-%m-%d")

    url = (
        f"{settings.open_meteo_base_url}"
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={start_date}&end_date={end_date}"
        f"&daily=precipitation_sum"
        f"&timezone=Africa/Lagos"
    )

    data = _call_api_with_retry(url)
    if data is None:
        return None
    daily_values = data.get("daily", {}).get("precipitation_sum", [])
    if not daily_values:
        return None
    total = sum(v for v in daily_values if v is not None)
    return total


def get_rainfall_features(lat: float, lon: float, date: str) -> dict:
    target = datetime.strptime(date, "%Y-%m-%d")
    year, month = target.year, target.month

    cache_key = (lat, lon, year, month)
    if cache_key in _cache:
        return _cache[cache_key]

    actual = _fetch_monthly_precipitation(lat, lon, year, month)

    historical_values = []
    for past_year in range(year - 10, year):
        past_total = _fetch_monthly_precipitation(lat, lon, past_year, month)
        if past_total is not None:
            historical_values.append(past_total)

    if actual is not None and len(historical_values) >= 5:
        avg = sum(historical_values) / len(historical_values)
        if avg > 0:
            anomaly = (actual - avg) / avg
        else:
            anomaly = 0.0
    else:
        actual = actual or 0.0
        anomaly = 0.0

    result = {
        "rainfall_mm": round(actual, 1) if actual else 0.0,
        "rainfall_anomaly": round(anomaly, 4)
    }
    _cache[cache_key] = result
    return result