"""
ingest_wfp.py — WFP food price data loader for Meridian.

Loads and cleans the WFP food prices CSV, filters to the configured
commodity list, preserves the latitude/longitude already present in
the price data, and sorts chronologically.
"""

import sys
from pathlib import Path

# Allow imports from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from config import settings


def load_price_data(
    prices_path: str,
    markets_path: str,           # kept for compatibility; not used for lat/lon
    commodity_list: list[str]
) -> pd.DataFrame:
    """
    Load, clean, and filter WFP price data.

    Args:
        prices_path: Path to wfp_food_prices_nga.csv.
        markets_path: Path to wfp_markets_nga.csv (unused – lat/lon are in the price file).
        commodity_list: List of staple commodities to keep.

    Returns:
        Cleaned DataFrame with columns:
        date, commodity, market, state, latitude, longitude,
        price, usd_price, year, month.
    """
    # 1. Load price CSV
    prices = pd.read_csv(prices_path)

    # 2. Filter to the commodities we care about
    prices = prices[prices['commodity'].isin(commodity_list)]

    # 3. Keep the original lat/lon from the price file – no merge needed
    #    (The price CSV already contains 'latitude' and 'longitude' columns)

    # 4. Parse dates
    prices['date'] = pd.to_datetime(prices['date'], errors='coerce')
    prices = prices.dropna(subset=['date'])
    prices['year'] = prices['date'].dt.year
    prices['month'] = prices['date'].dt.month

    # 5. Sort chronologically
    prices = prices.sort_values(['commodity', 'market', 'date']).reset_index(drop=True)

    # 6. Keep only the columns we use downstream
    columns_to_keep = [
        'date', 'commodity', 'market', 'admin1',
        'latitude', 'longitude', 'price', 'usdprice', 'year', 'month'
    ]
    available_cols = [c for c in columns_to_keep if c in prices.columns]
    prices = prices[available_cols]

    # Rename admin1 → state for clarity
    if 'admin1' in prices.columns:
        prices = prices.rename(columns={'admin1': 'state'})

    return prices


def report_coverage_gaps(df: pd.DataFrame) -> None:
    """
    Print commodities and markets with sparse or missing data across time.
    """
    print("\n--- Coverage Gap Summary ---")
    for commodity in df['commodity'].unique():
        c_df = df[df['commodity'] == commodity]
        markets_present = c_df['market'].nunique()
        total_months = c_df.groupby('market')['date'].nunique()
        sparse_markets = total_months[total_months < 12].index.tolist()

        print(f"\n{commodity}:")
        print(f"  Markets with data: {markets_present}")
        if sparse_markets:
            print(f"  Sparse markets (<12 data points): {', '.join(sparse_markets)}")
        else:
            print("  All markets have at least 12 months of data.")


# ----------------------------------------------------------------------
# QUICK SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    print("Loading WFP price data...")
    df = load_price_data(
        settings.wfp_prices_path,
        settings.wfp_markets_path,
        settings.commodity_list
    )
    print(f"\n✅ Loaded {len(df):,} rows across {df['commodity'].nunique()} commodities.")
    print(f"   Markets: {df['market'].nunique()} | States: {df['state'].nunique()}")
    print(f"   Date range: {df['date'].min().date()} → {df['date'].max().date()}")
    print(f"   Latitude present: {'latitude' in df.columns}, Longitude present: {'longitude' in df.columns}")
    report_coverage_gaps(df)