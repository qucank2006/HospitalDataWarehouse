"""Lightweight XLSX reader using Python standard library (zipfile + xml)."""

from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List

MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS = {"s": MAIN_NS}


def _col_ref_to_index(cell_ref: str) -> int:
    """Convert an Excel cell reference like 'AB12' into a zero-based column index."""
    col_letters = "".join(ch for ch in cell_ref if ch.isalpha())
    idx = 0
    for ch in col_letters:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return max(idx - 1, 0)


def read_xlsx_sheets(file_path: Path) -> Dict[str, List[List[str]]]:
    """Read all worksheets from an .xlsx file into a dict of {sheet_name: rows}."""
    if not file_path.exists():
        raise FileNotFoundError(f"XLSX file not found: {file_path}")

    sheets_data: Dict[str, List[List[str]]] = {}
    with zipfile.ZipFile(file_path, "r") as zf:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("s:si", NS):
                text = "".join(t.text or "" for t in si.iter(f"{{{MAIN_NS}}}t"))
                shared_strings.append(text)

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        sheet_elements = wb_root.findall(".//s:sheet", NS)

        for idx, sheet_elem in enumerate(sheet_elements, start=1):
            sheet_name = sheet_elem.attrib.get("name", f"Sheet{idx}")
            sheet_xml_path = f"xl/worksheets/sheet{idx}.xml"
            if sheet_xml_path not in zf.namelist():
                continue

            ws_root = ET.fromstring(zf.read(sheet_xml_path))
            rows: List[List[str]] = []
            for row_elem in ws_root.findall(".//s:row", NS):
                row_cells: Dict[int, str] = {}
                max_col = -1
                for cell in row_elem.findall("s:c", NS):
                    ref = cell.attrib.get("r", "")
                    col_idx = _col_ref_to_index(ref) if ref else (max_col + 1)
                    max_col = max(max_col, col_idx)

                    cell_type = cell.attrib.get("t", "")
                    v_elem = cell.find("s:v", NS)
                    val = v_elem.text if v_elem is not None and v_elem.text is not None else ""

                    if cell_type == "s" and val != "":
                        val = shared_strings[int(val)]
                    elif cell_type == "inlineStr":
                        is_elem = cell.find("s:is", NS)
                        if is_elem is not None:
                            val = "".join(t.text or "" for t in is_elem.iter(f"{{{MAIN_NS}}}t"))

                    row_cells[col_idx] = val

                if max_col >= 0:
                    row_list = [row_cells.get(c, "") for c in range(max_col + 1)]
                    rows.append(row_list)

            sheets_data[sheet_name] = rows

    return sheets_data
