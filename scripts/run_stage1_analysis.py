"""Entry point script for Stage 1: Dataset Analysis."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure project root is on sys.path when running directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.dataset_profiler import profile_csv
from src.analysis.metadata_reader import load_metadata
from src.config import (
    CSV_FILE_PATH,
    METADATA_XLSX_PATH,
    REPORTS_DIR,
    STAGE1_JSON_PATH,
    setup_logging,
)


def main() -> None:
    """Run Stage 1 profiling on CSV and Metadata Excel and save JSON summary."""
    logger = setup_logging()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    metadata_summary = load_metadata(METADATA_XLSX_PATH)
    csv_summary = profile_csv(CSV_FILE_PATH)

    combined = {
        "metadata": {
            "sheet_names": metadata_summary["sheet_names"],
            "attribute_count": metadata_summary["attribute_count"],
            "attributes": metadata_summary["attributes"],
        },
        "csv_profile": csv_summary,
    }

    with STAGE1_JSON_PATH.open("w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2, ensure_ascii=False)

    logger.info("Stage 1 profile summary written to %s", STAGE1_JSON_PATH)
    print(f"Rows: {csv_summary['row_count']}")
    print(f"Columns: {csv_summary['column_count']}")
    print(f"Exact duplicate rows: {csv_summary['exact_duplicate_rows']}")
    print(f"Metadata attributes: {metadata_summary['attribute_count']}")


if __name__ == "__main__":
    main()
