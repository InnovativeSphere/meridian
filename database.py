"""
database.py — PostgreSQL interface for Meridian.
Handles price prediction storage and household vulnerability assessments.
"""

import psycopg2
from config import settings
from logger import get_logger

logger = get_logger(__name__)


def get_connection() -> psycopg2.extensions.connection:
    """Open and return a new PostgreSQL connection."""
    return psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password
    )


# ----------------------------------------------------------------------
# PRICE PREDICTIONS
# ----------------------------------------------------------------------
def insert_price_prediction(prediction: dict) -> int:
    """
    Insert a single price prediction record. Returns the new row ID.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO price_predictions (
                    commodity, market, state, horizon,
                    predicted_market_price, predicted_baseline_price,
                    differential, differential_pct,
                    prediction_date, target_date, model_version
                ) VALUES (
                    %(commodity)s, %(market)s, %(state)s, %(horizon)s,
                    %(predicted_market_price)s, %(predicted_baseline_price)s,
                    %(differential)s, %(differential_pct)s,
                    CURRENT_DATE, %(target_date)s, %(model_version)s
                ) RETURNING id;
                """,
                {
                    "commodity": prediction["commodity"],
                    "market": prediction["market"],
                    "state": prediction.get("state", ""),
                    "horizon": prediction["horizon"],
                    "predicted_market_price": prediction["predicted_market_price"],
                    "predicted_baseline_price": prediction["predicted_baseline_price"],
                    "differential": prediction["differential"],
                    "differential_pct": prediction["differential_pct"],
                    "target_date": prediction["target_date"],
                    "model_version": "v1.0"
                }
            )
            row_id = cur.fetchone()[0]
            conn.commit()
            logger.info(f"Price prediction inserted: {prediction['commodity']} @ {prediction['market']}")
            return row_id
    except Exception as e:
        conn.rollback()
        logger.error(f"Failed to insert price prediction: {e}")
        raise
    finally:
        conn.close()


def get_latest_predictions(state: str, commodity: str | None = None) -> list[dict]:
    """
    Retrieve the most recent price predictions for a state.
    Optionally filter by commodity.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            query = """
                SELECT DISTINCT ON (commodity, market)
                    commodity, market, state, horizon,
                    predicted_market_price, predicted_baseline_price,
                    differential, differential_pct, target_date
                FROM price_predictions
                WHERE state = %s
            """
            params = [state]
            if commodity:
                query += " AND commodity = %s"
                params.append(commodity)
            query += " ORDER BY commodity, market, target_date DESC;"

            cur.execute(query, params)
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()


# ----------------------------------------------------------------------
# HOUSEHOLD VULNERABILITY ASSESSMENTS
# ----------------------------------------------------------------------
def insert_household_assessment(assessment: dict) -> int:
    """
    Insert a new household vulnerability assessment. Returns the new row ID.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO households (
                    household_id, state, zone, urban_rural, household_size,
                    consumption_per_capita, poverty_line_value, poverty_ratio, score_a_tier,
                    shock_count, shock_types, food_security_status, coping_strategy_severity,
                    price_trend_risk, score_b_tier,
                    vulnerability_tier, assessment_date, model_version
                ) VALUES (
                    %(household_id)s, %(state)s, %(zone)s, %(urban_rural)s, %(household_size)s,
                    %(consumption_per_capita)s, %(poverty_line_value)s, %(poverty_ratio)s, %(score_a_tier)s,
                    %(shock_count)s, %(shock_types)s, %(food_security_status)s, %(coping_strategy_severity)s,
                    %(price_trend_risk)s, %(score_b_tier)s,
                    %(vulnerability_tier)s, CURRENT_DATE, 'v1.0'
                ) RETURNING id;
                """,
                assessment
            )
            row_id = cur.fetchone()[0]
            conn.commit()
            logger.info(f"Household assessment inserted: {assessment.get('household_id')}")
            return row_id
    except Exception as e:
        conn.rollback()
        logger.error(f"Failed to insert household assessment: {e}")
        raise
    finally:
        conn.close()


def get_household(household_id: str) -> dict | None:
    """Retrieve the most recent assessment for a household."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM households WHERE household_id = %s ORDER BY assessment_date DESC LIMIT 1;",
                (household_id,)
            )
            row = cur.fetchone()
            if row is None:
                return None
            columns = [desc[0] for desc in cur.description]
            return dict(zip(columns, row))
    finally:
        conn.close()


# ----------------------------------------------------------------------
# CONNECTION SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM price_predictions;")
            print(f"✅ Price predictions: {cur.fetchone()[0]} rows")
            cur.execute("SELECT count(*) FROM households;")
            print(f"✅ Household assessments: {cur.fetchone()[0]} rows")
        conn.close()
    except Exception as e:
        print(f"❌ Database connection failed: {e}")