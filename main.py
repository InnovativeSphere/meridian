"""
main.py — Meridian orchestrator.
Usage:
    python main.py --mode train
    python main.py --mode predict --commodity "Rice (local)" --market "Baga Road" --horizon 6_month
    python main.py --mode assess --household HH-0001
"""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import argparse
from config import settings
from utils import ensure_folder_exists

from data.ingest_wfp import load_price_data
from data.ingest_nlss import load_household_data_focused
from price_model.features import build_features
from price_model.train_1month import train_1month_model
from price_model.train_6month import train_6month_model
from price_model.train_1year import train_1year_model
from price_model.predict import predict_price
from vulnerability_model.score_a import calculate_score_a
from vulnerability_model.score_b import calculate_score_b
from vulnerability_model.classify_vulnerability import classify_vulnerability
from reports.generate_pdf import generate_report
from database import insert_price_prediction, insert_household_assessment
from logger import get_logger

logger = get_logger(__name__)


def run_training():
    """Train all three price forecasters."""
    logger.info("Training 1‑month model…")
    train_1month_model()
    logger.info("Training 6‑month model…")
    train_6month_model()
    logger.info("Training 1‑year model…")
    train_1year_model()
    logger.info("All models trained and saved.")


def run_prediction(args):
    """Predict price for a single commodity/market/horizon and store it."""
    logger.info(f"Predicting {args.commodity} @ {args.market} ({args.horizon})")
    result = predict_price(args.commodity, args.market, "2026-06-15", args.horizon)
    if "error" in result:
        logger.error(result["error"])
        return
    print(result)
    # Optionally store to DB
    try:
        insert_price_prediction(result)
        logger.info("Prediction stored in database.")
    except Exception as e:
        logger.error(f"Failed to store prediction: {e}")


def run_assessment(args):
    """Assess a single household: Score A, Score B, final tier, store, and generate PDF."""
    logger.info("Loading household data…")
    household_df = load_household_data_focused(settings.nlss_data_dir)
    # For simplicity, select the first household or search by ID
    if args.household:
        matches = household_df[household_df['hhid'].astype(str) == str(args.household)]
        if matches.empty:
            logger.error(f"Household {args.household} not found.")
            return
        household = matches.iloc[0]
    else:
        household = household_df.iloc[0]

    logger.info("Calculating Score A…")
    score_a = calculate_score_a(household)
    logger.info("Calculating Score B…")
    score_b = calculate_score_b(household)  # price_trend_risk placeholder=0 for now
    logger.info("Classifying vulnerability…")
    final = classify_vulnerability(score_a['score_a_tier'], score_b['score_b_tier'])

    assessment = {
        "household_id": str(household['hhid']),
        "state": household.get('state', 'Unknown'),
        "assessment_date": "2026-06-24",
        "poverty_ratio": score_a.get('poverty_ratio'),
        "score_a_tier": score_a['score_a_tier'],
        "shock_count": score_b.get('shock_count', 0),
        "food_insecure": score_b.get('food_insecure', False),
        "price_trend_risk": score_b.get('price_trend_risk', 0.0),
        "score_b_tier": score_b['score_b_tier'],
        "vulnerability_tier": final['final_tier']
    }

    logger.info(f"Final tier: {final['final_tier']}")
    # Store in DB
    try:
        insert_household_assessment(assessment)
        logger.info("Assessment stored in database.")
    except Exception as e:
        logger.error(f"Failed to store assessment: {e}")

    # Generate PDF
    report_path = generate_report(assessment)
    logger.info(f"Report saved to {report_path}")


def main():
    parser = argparse.ArgumentParser(description="Meridian — Economic Resilience Forecaster")
    parser.add_argument("--mode", required=True, choices=["train", "predict", "assess"],
                        help="Run mode")
    parser.add_argument("--commodity", help="Commodity name (for predict)")
    parser.add_argument("--market", help="Market name (for predict)")
    parser.add_argument("--horizon", default="6_month", help="Prediction horizon (for predict)")
    parser.add_argument("--household", help="Household ID (for assess)")

    args = parser.parse_args()

    ensure_folder_exists(settings.model_dir)
    ensure_folder_exists(settings.report_output_dir)
    ensure_folder_exists("logs")

    if args.mode == "train":
        run_training()
    elif args.mode == "predict":
        run_prediction(args)
    elif args.mode == "assess":
        run_assessment(args)


if __name__ == "__main__":
    main()