

```markdown
# Meridian — Economic Resilience Forecaster

A dual‑model system that forecasts staple food prices across Nigerian markets and classifies household economic vulnerability — then connects the two, so that forward‑looking price risk feeds directly into vulnerability scoring.

Built with **classical ML (scikit‑learn)**, real **WFP price data**, and raw **NLSS household survey data** — no pre‑cleaned Kaggle datasets.

## Features

- **Price Forecaster** — predicts staple food prices at 1‑month, 6‑month, and 1‑year horizons per market using RandomForestRegressor.
- **Regional Baseline & Differential** — calculates the price markup between a specific market and the regional average, turning raw prices into meaningful risk signals.
- **Vulnerability Classifier** — computes two parallel scores (poverty/consumption and risk/shock exposure) then combines them into a final Low/Medium/High tier using a “worse of the two” logic that respects households under invisible stress.
- **Rainfall Anomaly Integration** — fetches historical weather data from the free Open‑Meteo API and computes rainfall deviation from the 10‑year average, improving price forecasts with real climate signals.
- **PostgreSQL Storage** — all price predictions and household assessments are persisted in a relational database for querying and historical tracking.
- **Auto‑generated PDF Reports** — each household assessment produces a clean, human‑readable document with tables, a written summary, and a score‑breakdown chart.
- **Fully Typed Configuration** — Pydantic‑validated settings loaded from a `.env` file, with `config.example.py` for GitHub safety.

## How It Works

1. **Ingest** WFP food price data and NLSS household survey data (the latter is decoded from a 240k‑line XML codebook).
2. **Engineer features** — lagged prices, rainfall anomalies, rolling inflation proxy, regional identifiers.
3. **Train** three Random Forest regressors (1‑month, 6‑month, 1‑year horizons).
4. **Score** every household on poverty/consumption (Score A) and risk/shock exposure (Score B), then combine into a final vulnerability tier.
5. **Connect** the two models: predicted price differentials from the Price Forecaster feed into Score B as `price_trend_risk`.
6. **Generate** a PDF report and store everything in PostgreSQL.

## Project Structure

``
MERIDIAN/
├── main.py                     # Orchestrator (train / predict / assess)
├── database.py                 # PostgreSQL interface
├── logger.py                   # Centralized logging
├── utils.py                    # Shared helpers
├── config.py / config.example.py  # Pydantic settings
├── .env / .gitignore
├── requirements.txt
│
├── price_model/
│   ├── train_1month.py / train_6month.py / train_1year.py
│   ├── predict.py
│   └── features.py
├── vulnerability_model/
│   ├── score_a.py / score_b.py
│   └── classify_vulnerability.py
├── data/
│   ├── ingest_wfp.py / ingest_nlss.py
│   ├── parse_codebook.py
│   └── weather.py
├── reports/
│   └── generate_pdf.py
├── raw_data/                   # Downloaded datasets (gitignored)
├── models/                     # Trained .pkl files (gitignored)
├── generated_reports/          # Output PDFs
└── logs/
```

## Installation

1. Clone the repo:
   ```bash
   git clone https://github.com/InnovativeSphere/meridian.git
   cd meridian
   ```

2. Set up a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   ```

3. Download the datasets (see below) and place them in `raw_data/`.

4. Create a `.env` file with your PostgreSQL credentials and file paths:
   ```
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=meridian
   DB_USER=postgres
   DB_PASSWORD=your_password
   WFP_PRICES_PATH=raw_data/wfp_food_prices_nga.csv
   WFP_MARKETS_PATH=raw_data/wfp_markets_nga.csv
   NLSS_DATA_DIR=raw_data/nlss
   NLSS_CODEBOOK_PATH=raw_data/nlss/nlss_codebook.xml
   OPEN_METEO_BASE_URL=https://archive-api.open-meteo.com/v1/archive
   ```

5. Set up the PostgreSQL database (see schema below).

## Data Sources

- **WFP Food Prices Nigeria** (HDX) — 80,000+ rows, 2002‑2025. Columns: date, state, market, commodity, price.
- **WFP Markets Nigeria** (HDX) — market reference list with lat/lon.
- **NLSS 2018‑2019** (World Bank Microdata Portal) — household‑level survey across multiple modules (consumption, shocks, food security, housing, etc.).
- **Open‑Meteo API** — free historical rainfall data, no key required.

Place all raw files inside `raw_data/` (the NLSS CSVs go in `raw_data/nlss/`). The `.gitignore` excludes this folder.

## Database Schema

```sql
CREATE TABLE price_predictions (
    id SERIAL PRIMARY KEY,
    commodity VARCHAR(50), market VARCHAR(100), state VARCHAR(50),
    horizon VARCHAR(10), predicted_market_price NUMERIC(10,2),
    predicted_baseline_price NUMERIC(10,2), differential NUMERIC(10,2),
    differential_pct NUMERIC(5,2), prediction_date DATE,
    target_date DATE, model_version VARCHAR(20), created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE households (
    id SERIAL PRIMARY KEY,
    household_id VARCHAR(50) UNIQUE NOT NULL,
    state VARCHAR(50), zone VARCHAR(50), urban_rural VARCHAR(10),
    household_size INTEGER,
    consumption_per_capita NUMERIC(12,2), poverty_line_value NUMERIC(12,2),
    poverty_ratio NUMERIC(5,2), score_a_tier VARCHAR(10),
    shock_count INTEGER, shock_types TEXT,
    food_security_status VARCHAR(30), coping_strategy_severity VARCHAR(20),
    price_trend_risk NUMERIC(5,2), score_b_tier VARCHAR(10),
    vulnerability_tier VARCHAR(10) NOT NULL,
    assessment_date DATE NOT NULL, model_version VARCHAR(20),
    report_path VARCHAR(255), created_at TIMESTAMP DEFAULT NOW()
);
```

## Usage

### Train the Price Forecaster
```bash
python main.py --mode train
```
Trains all three horizon models and saves them to `models/`.

### Predict a Price
```bash
python main.py --mode predict --commodity "Rice (local)" --market "Baga Road" --horizon 6_month
```
Outputs the predicted market price, regional baseline, and differential, and stores the result in PostgreSQL.

### Assess a Household
```bash
python main.py --mode assess --household 101001
```
Calculates Score A and Score B, determines the final vulnerability tier, inserts the assessment into PostgreSQL, and generates a PDF report in `generated_reports/`.

## Sample Report Output

```
Vulnerability Assessment Report
Household ID: 101001  |  State: Borno
Score A: Medium  |  Score B: High  →  Final: High

"This household is at high risk. Both consumption levels and
 exposure to shocks indicate significant economic vulnerability."
```

## Dependencies

- pandas, numpy
- scikit-learn
- requests
- psycopg2‑binary
- python‑dotenv, pydantic
- matplotlib, fpdf2
- jupyter (for exploration notebooks)

All listed in `requirements.txt`.

## Future Upgrades

- **Rainfall fully integrated** — retrain with `use_rainfall=True` when the network is stable for even sharper forecasts.
- **Live dashboard** — FastAPI + front‑end for regional and aggregate views.
- **Harvest‑cycle‑aware features** — replace month‑as‑proxy with days since last harvest.
- **Cross‑document consistency** — compare the same household across multiple survey waves.
- **Generalisation** — apply the Meridian architecture to other countries with comparable WFP price data and household surveys.

---
