"""Metadata Excel reader for HRSA Health Center dataset."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List

from src.utils.xlsx_reader import read_xlsx_sheets

logger = logging.getLogger("healthcare_dw.metadata")


def load_metadata(metadata_path: Path) -> Dict[str, object]:
    """Load metadata attributes and dictionary descriptions from the HRSA metadata XLSX."""
    logger.info("Reading metadata workbook: %s", metadata_path)
    sheets = read_xlsx_sheets(metadata_path)

    sheet_names = list(sheets.keys())
    attributes: List[Dict[str, str]] = []

    if sheet_names:
        meta_rows = sheets[sheet_names[0]]
        if meta_rows:
            headers = meta_rows[0]
            for row in meta_rows[1:]:
                if not any(cell.strip() for cell in row):
                    continue
                record = {
                    headers[i]: (row[i].strip() if i < len(row) else "")
                    for i in range(len(headers))
                }
                attributes.append(record)

    logger.info("Loaded %d attribute definitions from metadata.", len(attributes))
    return {
        "sheet_names": sheet_names,
        "attribute_count": len(attributes),
        "attributes": attributes,
    }
