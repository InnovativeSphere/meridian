"""
predict.py — Price prediction module for Meridian.
Loads a trained model and predicts the price for a given market,
the regional baseline price, and the differential.
"""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np
import pickle

from config import settings
from data.ingest_wfp import load_price_data
from price_model.features import build_features


# Map horizon strings to months and model file names
HORIZON_MAP = {
    "1_month": 1,
    "6_month": 6,
    "12_month": 12,
}
MODEL_FILES = {
    "1_month": "price_1month.pkl",
    "6_month": "price_6month.pkl",
    "12_month": "price_1year.pkl",
}


def _load_model(horizon: str):
    """Load a trained model from disk."""
    model_path = Path(settings.model_dir) / MODEL_FILES[horizon]
    with open(model_path, 'rb') as f:
        return pickle.load(f)


def predict_price(
    commodity: str,
    market: str,
    date: str,
    horizon: str
) -> dict:
    """
    Predict the market price and regional baseline for a given horizon.

    Args:
        commodity: Commodity name (e.g., 'Maize').
        market: Market name (e.g., 'Damassack (CBM)').
        date: Target date string 'YYYY-MM-DD'.
        horizon: '1_month', '6_month', or '12_month'.

    Returns:
        Dictionary with predicted market price, baseline price, and differential.
    """
    horizon_months = HORIZON_MAP[horizon]

    # 1. Load price data and build features (cached in memory for reuse)
    print("Loading price data for prediction...")
    prices = load_price_data(
        settings.wfp_prices_path,
        settings.wfp_markets_path,
        settings.commodity_list
    )
    features = build_features(prices, horizon_months=horizon_months, use_rainfall=False)

    # 2. Filter to the specific commodity and market
    subset = features[(features['commodity'] == commodity) & (features['market'] == market)].copy()
    if subset.empty:
        return {"error": f"No data for {commodity} in {market}."}

    # Use the most recent row as the prediction point
    subset = subset.sort_values('date')
    latest_row = subset.iloc[-1]

    # Feature columns (same as during training)
    exclude_cols = ['date', 'commodity', 'market', 'state', 'price', 'usdprice', 'target',
                    'year', 'price_pct_change']
    feature_cols = [c for c in features.columns if c not in exclude_cols]
    X = pd.DataFrame([latest_row[feature_cols].values], columns=feature_cols)

    # 3. Load model and predict market price
    model = _load_model(horizon)
    predicted_market_price = model.predict(X)[0]

    # 4. Compute regional baseline – average prediction across other markets in same state
    state = latest_row['state']
    state_markets = features[(features['commodity'] == commodity) & (features['state'] == state)]
    other_markets = state_markets[state_markets['market'] != market]
    other_predictions = []
    for mkt in other_markets['market'].unique():
        mkt_data = other_markets[other_markets['market'] == mkt]
        if mkt_data.empty:
            continue
        mkt_latest = mkt_data.iloc[-1]
        X_mkt = pd.DataFrame([mkt_latest[feature_cols].values], columns=feature_cols)
        pred = model.predict(X_mkt)[0]
        other_predictions.append(pred)

    if other_predictions:
        baseline_price = np.mean(other_predictions)
        differential = predicted_market_price - baseline_price
        differential_pct = (differential / baseline_price) * 100
    else:
        baseline_price = predicted_market_price
        differential = 0.0
        differential_pct = 0.0

    return {
        "commodity": commodity,
        "market": market,
        "horizon": horizon,
        "target_date": date,
        "predicted_market_price": round(predicted_market_price, 2),
        "predicted_baseline_price": round(baseline_price, 2),
        "differential": round(differential, 2),
        "differential_pct": round(differential_pct, 2)
    }


# ----------------------------------------------------------------------
# QUICK SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    # Example: predict maize price in Damassack for 6 months out
    result = predict_price(
        commodity="Maize",
        market="Damassack (CBM)",
        date="2026-06-15",
        horizon="6_month"
    )
    print("\nPrediction Result:")
    for k, v in result.items():
        print(f"  {k}: {v}")