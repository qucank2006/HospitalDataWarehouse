"""Configuration and logging setup for the Healthcare Data Warehouse project."""

import logging
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

# Reports directory
REPORTS_DIR = BASE_DIR / "reports"

# Source file paths
CSV_FILE_PATH = RAW_DATA_DIR / "Health_Center_Service_Delivery_and_LookAlike_Sites.csv"
METADATA_XLSX_PATH = (
    RAW_DATA_DIR / "Health_Center_Service_Delivery_and_LookAlike_Sites_Data_Download_Metadata.xlsx"
)
EXCEL_DATA_PATH = RAW_DATA_DIR / "Health_Center_Service_Delivery_and_LookAlike_Sites.xlsx"

# Output report paths for Stage 1
STAGE1_JSON_PATH = REPORTS_DIR / "stage1_profile_summary.json"
STAGE1_MD_PATH = REPORTS_DIR / "01_dataset_analysis.md"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return the project logger."""
    logger = logging.getLogger("healthcare_dw")
    if not logger.handlers:
        logger.setLevel(level)
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger
