"""
train_1month.py — Train the 1‑month Price Forecaster for Meridian.

Splits the feature table by time, trains a RandomForestRegressor,
evaluates on a held‑out test set, and saves the model.
"""

import sys
from pathlib import Path

# Allow imports from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np
import pickle
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from config import settings
from data.ingest_wfp import load_price_data
from price_model.features import build_features


def train_1month_model(save_model: bool = True) -> RandomForestRegressor:
    """
    Train a 1‑month horizon price prediction model.

    Returns:
        Trained RandomForestRegressor.
    """
    # ---- 1. Load and prepare data ----
    print("Loading price data...")
    prices = load_price_data(
        settings.wfp_prices_path,
        settings.wfp_markets_path,
        settings.commodity_list
    )

    print("Building features for 1‑month horizon...")
    data = build_features(prices, horizon_months=1, use_rainfall=True)

    # ---- 2. Time‑based split ----
    # Sort by date and split chronologically: first 80% train, last 20% test
    data = data.sort_values('date')
    split_idx = int(len(data) * 0.8)
    train_df = data.iloc[:split_idx]
    test_df = data.iloc[split_idx:]

    print(f"Train set: {len(train_df):,} rows ({train_df['date'].min().date()} → {train_df['date'].max().date()})")
    print(f"Test set:  {len(test_df):,} rows ({test_df['date'].min().date()} → {test_df['date'].max().date()})")

    # Feature columns (all except target and identifiers)
    exclude_cols = ['date', 'commodity', 'market', 'state', 'price', 'usdprice', 'target',
                    'year', 'price_pct_change']
    feature_cols = [c for c in data.columns if c not in exclude_cols]

    X_train = train_df[feature_cols]
    y_train = train_df['target']
    X_test = test_df[feature_cols]
    y_test = test_df['target']

    # ---- 3. Train Random Forest ----
    print("Training RandomForestRegressor...")
    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=15,
        random_state=42,
        n_jobs=-1
    )
    model.fit(X_train, y_train)

    # ---- 4. Evaluate ----
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    print(f"\n--- 1‑Month Model Evaluation ---")
    print(f"MAE  (₦): {mae:,.2f}")
    print(f"RMSE (₦): {rmse:,.2f}")
    print(f"R²      : {r2:.4f}")

    # Feature importance
    importances = model.feature_importances_
    indices = np.argsort(importances)[::-1]
    print("\nTop 5 most important features:")
    for i in range(min(5, len(indices))):
        print(f"  {i+1}. {feature_cols[indices[i]]}: {importances[indices[i]]:.4f}")

    # ---- 5. Save model ----
    if save_model:
        model_path = Path(settings.model_dir) / 'price_1month.pkl'
        model_path.parent.mkdir(exist_ok=True)
        with open(model_path, 'wb') as f:
            pickle.dump(model, f)
        print(f"\n✅ Model saved to {model_path}")

    return model


# ----------------------------------------------------------------------
# RUN TRAINING
# ----------------------------------------------------------------------
if __name__ == "__main__":
    train_1month_model()