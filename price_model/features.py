"""
features.py — Feature engineering for the Meridian Price Forecaster.

Builds a training DataFrame with lagged prices, a rolling inflation proxy,
and regional identifiers.  Rainfall anomaly is optional and disabled by
default to avoid network bottlenecks on slow connections.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np


def build_features(
    price_df: pd.DataFrame,
    horizon_months: int,
    target_commodity: str | None = None,
    use_rainfall: bool = False        # ← off by default for now
) -> pd.DataFrame:
    df = price_df.copy()

    if target_commodity:
        df = df[df['commodity'] == target_commodity].copy()

    df = df.sort_values(['commodity', 'market', 'date']).reset_index(drop=True)

    # 1. Lagged price features
    for lag in [1, 3, 6, 12]:
        df[f'lag_{lag}'] = df.groupby(['commodity', 'market'])['price'].shift(lag)

    # 2. Time features
    df['month'] = df['date'].dt.month
    df['year'] = df['date'].dt.year

    # 3. Rainfall anomaly (only if explicitly requested)
    if use_rainfall and 'latitude' in df.columns and 'longitude' in df.columns:
        from data.weather import get_rainfall_features

        rainfall_cache = {}
        unique_combos = df[['latitude', 'longitude', 'date']].drop_duplicates()
        total = len(unique_combos)
        print(f"Fetching rainfall for {total} unique (location, date) combinations...")
        for i, (_, row) in enumerate(unique_combos.iterrows()):
            key = (row['latitude'], row['longitude'], row['date'].strftime('%Y-%m-%d'))
            if key not in rainfall_cache:
                try:
                    result = get_rainfall_features(row['latitude'], row['longitude'], key[2])
                    rainfall_cache[key] = result['rainfall_anomaly']
                except Exception:
                    rainfall_cache[key] = 0.0
            if (i + 1) % 20 == 0 or i + 1 == total:
                print(f"  Progress: {i+1}/{total}")

        df['rainfall_anomaly'] = df.apply(
            lambda r: rainfall_cache.get(
                (r['latitude'], r['longitude'], r['date'].strftime('%Y-%m-%d')), 0.0
            ), axis=1
        )
    else:
        df['rainfall_anomaly'] = 0.0

    # 4. Rolling inflation proxy
    df['price_pct_change'] = df.groupby(['commodity', 'market'])['price'].pct_change() * 100

    def _rolling_inflation(group):
        return group.rolling(window=6, min_periods=3).mean()

    df['inflation_proxy'] = df.groupby('state')['price_pct_change'].transform(_rolling_inflation)

    # 5. Target – future price
    df['target'] = df.groupby(['commodity', 'market'])['price'].shift(-horizon_months)

    # 6. Drop rows with missing features or target
    feature_cols = [c for c in df.columns if c.startswith('lag_')] + [
        'month', 'year', 'rainfall_anomaly', 'inflation_proxy'
    ]
    df = df.dropna(subset=feature_cols + ['target'])

    print(f"Features built: {len(df):,} rows, {len(feature_cols)+1} columns (features + target)")
    return df


# ----------------------------------------------------------------------
# QUICK SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    from data.ingest_wfp import load_price_data
    from config import settings

    print("Loading price data...")
    prices = load_price_data(
        settings.wfp_prices_path,
        settings.wfp_markets_path,
        settings.commodity_list
    )

    # Build features without rainfall (default) – works offline
    features = build_features(prices, horizon_months=6, target_commodity='Maize')
    print(f"\nSample features (first 5 rows):\n{features.head()}")