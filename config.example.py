"""
config.example.py — Template configuration for Meridian.
Copy this file to config.py and fill in your actual values,
or (preferred) create a .env file and let config.py load from there.
"""

from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv
import os

load_dotenv()


class Settings(BaseModel):
    # PostgreSQL
    db_host: str = Field(default="localhost")
    db_port: int = Field(default=5432)
    db_name: str = Field(default="meridian")
    db_user: str = Field(default="postgres")
    db_password: str = Field(default="")   # fill via .env

    # File paths
    wfp_prices_path: str = Field(default="raw_data/wfp_food_prices_nga.csv")
    wfp_markets_path: str = Field(default="raw_data/wfp_markets_nga.csv")
    nlss_data_dir: str = Field(default="raw_data/nlss")
    nlss_codebook_path: str = Field(default="raw_data/nlss/nlss_codebook.xml")

    # External API
    open_meteo_base_url: str = Field(default="https://archive-api.open-meteo.com/v1/archive")

    # Model output
    report_output_dir: str = Field(default="generated_reports")
    model_dir: str = Field(default="models")

    # Commodity list (placeholder — real list will be confirmed against data)
    commodity_list: list[str] = Field(default=[
        "Rice (local)", "Rice (imported)", "Maize", "Millet", "Sorghum",
        "Garri", "Yam", "Beans (brown)", "Beans (white)", "Cassava",
        "Groundnut", "Palm Oil", "Tomatoes", "Onions", "Bread"
    ])

    @field_validator('db_password')
    @classmethod
    def password_not_empty(cls, v):
        if not v:
            raise ValueError("DB_PASSWORD must be set in .env")
        return v

    @field_validator('wfp_prices_path', 'wfp_markets_path', 'nlss_codebook_path')
    @classmethod
    def no_trailing_slash(cls, v):
        return v.rstrip('/\\')


settings = Settings()