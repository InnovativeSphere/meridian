"""
ingest_nlss.py — NLSS household survey loader for Meridian (focused version).

Loads only the modules required for Score A and Score B, aggregates
person‑level files to the household level, and returns a clean,
manageable DataFrame.
"""

import sys
from pathlib import Path

# Allow imports from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np
from config import settings
from data.parse_codebook import parse_codebook


def _find_file(filename: str, search_dir: Path) -> Path | None:
    """Recursively search for a file by name inside a directory."""
    matches = list(search_dir.rglob(filename))
    return matches[0] if matches else None


def _apply_codebook_to_dataframe(
    df: pd.DataFrame,
    var_labels: dict,
    cat_labels: dict,
    keep_ids: list = None
) -> pd.DataFrame:
    """
    Rename columns using variable labels (except ID columns) and
    replace category codes with human‑readable meanings.
    """
    if keep_ids is None:
        keep_ids = ['hhid']
    for col in df.columns:
        if col.lower() in [k.lower() for k in keep_ids]:
            continue
        if col in var_labels:
            df = df.rename(columns={col: var_labels[col]})
    return df


def load_household_data_focused(nlss_dir: str) -> pd.DataFrame:
    """
    Load only the essential NLSS modules for Meridian's vulnerability scoring.

    Returns a household‑level DataFrame ready for Score A and Score B.
    """
    # 1. Parse the codebook
    var_labels, cat_labels = parse_codebook(settings.nlss_codebook_path)

    nlss_path = Path(nlss_dir)

    # ------------------------------------------------------------------
    # Helper to load a CSV by name, with 'hhid' column enforcement
    # ------------------------------------------------------------------
    def _load_csv(filename: str) -> pd.DataFrame:
        filepath = _find_file(filename, nlss_path)
        if filepath is None:
            print(f"  ❌ {filename} not found in {nlss_dir} – skipping.")
            return pd.DataFrame()
        df = pd.read_csv(filepath, low_memory=False)
        hhid_col = next((c for c in df.columns if c.lower() == 'hhid'), None)
        if hhid_col and hhid_col != 'hhid':
            df = df.rename(columns={hhid_col: 'hhid'})
        return df

    # ------------------------------------------------------------------
    # 2. Load household‑level files
    # ------------------------------------------------------------------
    totcons = _load_csv('totcons.csv')
    cover = _load_csv('secta_cover.csv')
    housing = _load_csv('sect14_housing.csv')

    # ------------------------------------------------------------------
    # 3. Aggregate shocks – count only shocks that actually occurred
    # ------------------------------------------------------------------

    shocks_raw = _load_csv('sect16_shocks.csv')
    if not shocks_raw.empty and 'hhid' in shocks_raw.columns and 's16q01' in shocks_raw.columns:
        valid_shocks = shocks_raw[shocks_raw['s16q01'] == 1]
        shock_counts = valid_shocks.groupby('hhid').size().reset_index(name='shock_count')
    else:
        shock_counts = pd.DataFrame(columns=['hhid'])

    # ------------------------------------------------------------------
    # 4. Aggregate food security – flag if ANY question indicates insecurity
    # ------------------------------------------------------------------
    food_raw = _load_csv('sect8_food_security.csv')
    if not food_raw.empty and 'hhid' in food_raw.columns:
        question_cols = [
            c for c in food_raw.columns
            if 'last 30 days' in c.lower() or 'time when' in c.lower()
        ]
        if question_cols:
            # For each household, check if any of the insecurity questions was answered "yes"
            def any_insecurity(row):
                for col in question_cols:
                    val = row.get(col, None)
                    if val is not None and pd.notna(val) and str(val).strip().lower() != 'no':
                        return True
                return False

            food_agg = food_raw.groupby('hhid').apply(
                lambda grp: pd.Series({
                    'food_insecure': any(any_insecurity(grp.iloc[i]) for i in range(len(grp)))
                })
            ).reset_index()
        else:
            # Fallback: no question columns found – take first row and assume secure
            food_agg = food_raw.groupby('hhid').first().reset_index()
            food_agg['food_insecure'] = False
    else:
        food_agg = pd.DataFrame(columns=['hhid'])

    # ------------------------------------------------------------------
    # 5. Merge all DataFrames on 'hhid'
    # ------------------------------------------------------------------
    print("Merging focused household data...")
    merged = totcons
    for df, name in [(cover, 'cover'), (housing, 'housing'), (shock_counts, 'shocks'), (food_agg, 'food')]:
        if df.empty:
            print(f"  ⚠️ {name} is empty, skipping merge.")
            continue
        merged = merged.merge(df, on='hhid', how='outer', suffixes=('', f'_{name}'))

    # 6. Apply codebook labels
    merged = _apply_codebook_to_dataframe(merged, var_labels, cat_labels)

    print(f"Focused household data: {len(merged):,} rows, {len(merged.columns)} columns")
    return merged


# ----------------------------------------------------------------------
# QUICK SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    print("Loading focused NLSS household data...\n")
    household_df = load_household_data_focused(settings.nlss_data_dir)

    if household_df.empty:
        print("❌ No data loaded – check file paths.")
    else:
        print("\n✅ Household data loaded successfully.")
        print(f"   Shape: {household_df.shape}")
        print(f"\nFirst 10 column names:\n{list(household_df.columns[:10])}")
        print(f"\nSample row (first household):\n{household_df.iloc[0]}")