"""Dataset profiler for Stage 1 analysis of the HRSA CSV dataset."""

from __future__ import annotations

import csv
import logging
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set

logger = logging.getLogger("healthcare_dw.profiler")

CATEGORICAL_COLUMNS = [
    "Health Center Type",
    "Site Status Description",
    "Health Center Location Type Description",
    "Health Center Type Description",
    "Health Center Service Delivery Site Location Setting Description",
    "Health Center Operator Description",
    "Health Center Operational Schedule Description",
    "Health Center Operating Calendar",
    "Grantee Organization Type Description",
    "U.S. - Mexico Border 100 Kilometer Indicator",
    "U.S. - Mexico Border County Indicator",
    "HHS Region Name",
]

KEY_CANDIDATES = [
    "BPHC Assigned Number",
    "Health Center Number",
    "BHCMIS Organization Identification Number",
    "FQHC Site NPI Number",
    "FQHC Site Medicare Billing Number",
    "Site Name",
    "State and County Federal Information Processing Standard Code",
]


def _is_int(val: str) -> bool:
    try:
        int(val)
        return True
    except ValueError:
        return False


def _is_float(val: str) -> bool:
    try:
        float(val)
        return True
    except ValueError:
        return False


def _parse_date(val: str) -> datetime | None:
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            continue
    return None


def _infer_type(non_empty_values: List[str]) -> str:
    if not non_empty_values:
        return "empty"
    if all(_is_int(v) for v in non_empty_values):
        return "integer"
    if all(_is_float(v) for v in non_empty_values):
        return "float"
    if all(_parse_date(v) is not None for v in non_empty_values):
        return "date"
    return "string"


def profile_csv(csv_path: Path) -> Dict[str, Any]:
    """Profile the HRSA CSV file for schema, nulls, duplicates, keys, and anomalies."""
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    logger.info("Profiling CSV dataset: %s", csv_path)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        raw_headers = next(reader)
        headers = [
            h if h != "" else f"Unnamed: {idx}" for idx, h in enumerate(raw_headers)
        ]
        num_cols = len(headers)

        row_count = 0
        exact_row_hashes: Counter[tuple[str, ...]] = Counter()
        col_nulls = [0] * num_cols
        col_whitespace_only = [0] * num_cols
        col_trailing_ws = [0] * num_cols
        col_values: List[List[str]] = [[] for _ in range(num_cols)]
        col_unique: List[Set[str]] = [set() for _ in range(num_cols)]
        col_max_len = [0] * num_cols

        # Specialized trackers
        cat_counters: Dict[str, Counter[str]] = {c: Counter() for c in CATEGORICAL_COLUMNS}
        state_counter: Counter[str] = Counter()
        year_added_counter: Counter[int] = Counter()
        snapshot_dates: Counter[str] = Counter()

        op_hours: List[float] = []
        op_hours_zero = 0
        op_hours_negative = 0
        op_hours_gt_168 = 0
        op_hours_invalid = 0

        coord_x_vals: List[float] = []
        coord_y_vals: List[float] = []
        coord_zero_count = 0
        coord_invalid_count = 0

        added_dates: List[datetime] = []
        added_date_invalid = 0

        # Functional dependency checks
        hc_num_to_name: Dict[str, Set[str]] = defaultdict(set)
        hc_num_to_bhcmis: Dict[str, Set[str]] = defaultdict(set)
        hc_num_to_type: Dict[str, Set[str]] = defaultdict(set)
        fips_to_county: Dict[str, Set[str]] = defaultdict(set)
        fips_to_state: Dict[str, Set[str]] = defaultdict(set)
        border_pair_counts: Counter[tuple[str, str]] = Counter()

        header_idx = {name: i for i, name in enumerate(headers)}

        for row in reader:
            row_count += 1
            # Pad or trim if malformed
            if len(row) < num_cols:
                row = row + [""] * (num_cols - len(row))
            elif len(row) > num_cols:
                row = row[:num_cols]

            exact_row_hashes[tuple(row)] += 1

            for idx, val in enumerate(row):
                if val == "":
                    col_nulls[idx] += 1
                else:
                    stripped = val.strip()
                    if stripped == "":
                        col_whitespace_only[idx] += 1
                    else:
                        if val != stripped:
                            col_trailing_ws[idx] += 1
                        col_values[idx].append(stripped)
                        col_unique[idx].add(stripped)
                        col_max_len[idx] = max(col_max_len[idx], len(stripped))

            # Categorical counts
            for col_name in CATEGORICAL_COLUMNS:
                if col_name in header_idx:
                    v = row[header_idx[col_name]].strip()
                    cat_counters[col_name][v if v else "<NULL>"] += 1

            if "State Name" in header_idx:
                st = row[header_idx["State Name"]].strip()
                state_counter[st if st else "<NULL>"] += 1

            if "Data Warehouse Record Create Date" in header_idx:
                dt = row[header_idx["Data Warehouse Record Create Date"]].strip()
                snapshot_dates[dt if dt else "<NULL>"] += 1

            # Operating hours
            if "Operating Hours per Week" in header_idx:
                raw_oh = row[header_idx["Operating Hours per Week"]].strip()
                if raw_oh != "":
                    try:
                        oh = float(raw_oh)
                        op_hours.append(oh)
                        if oh == 0:
                            op_hours_zero += 1
                        elif oh < 0:
                            op_hours_negative += 1
                        if oh > 168:
                            op_hours_gt_168 += 1
                    except ValueError:
                        op_hours_invalid += 1

            # Coordinates
            if (
                "Geocoding Artifact Address Primary X Coordinate" in header_idx
                and "Geocoding Artifact Address Primary Y Coordinate" in header_idx
            ):
                rx = row[header_idx["Geocoding Artifact Address Primary X Coordinate"]].strip()
                ry = row[header_idx["Geocoding Artifact Address Primary Y Coordinate"]].strip()
                if rx != "" and ry != "":
                    try:
                        x = float(rx)
                        y = float(ry)
                        coord_x_vals.append(x)
                        coord_y_vals.append(y)
                        if x == 0.0 and y == 0.0:
                            coord_zero_count += 1
                    except ValueError:
                        coord_invalid_count += 1

            # Site Added to Scope Date
            if "Site Added to Scope this Date" in header_idx:
                rd = row[header_idx["Site Added to Scope this Date"]].strip()
                if rd != "":
                    parsed = _parse_date(rd)
                    if parsed is None:
                        added_date_invalid += 1
                    else:
                        added_dates.append(parsed)
                        year_added_counter[parsed.year] += 1

            # Functional dependencies
            hc_num = row[header_idx["Health Center Number"]].strip()
            hc_name = row[header_idx["Health Center Name"]].strip()
            bhcmis = row[header_idx["BHCMIS Organization Identification Number"]].strip()
            hc_type = row[header_idx["Health Center Type"]].strip()
            if hc_num:
                hc_num_to_name[hc_num].add(hc_name)
                hc_num_to_bhcmis[hc_num].add(bhcmis)
                hc_num_to_type[hc_num].add(hc_type)

            fips = row[header_idx["State and County Federal Information Processing Standard Code"]].strip()
            county = row[header_idx["Complete County Name"]].strip()
            state = row[header_idx["State Name"]].strip()
            if fips:
                fips_to_county[fips].add(county)
                fips_to_state[fips].add(state)

            b100 = row[header_idx["U.S. - Mexico Border 100 Kilometer Indicator"]].strip()
            bcty = row[header_idx["U.S. - Mexico Border County Indicator"]].strip()
            border_pair_counts[(b100 or "<NULL>", bcty or "<NULL>")] += 1

    exact_duplicate_rows = sum(cnt - 1 for cnt in exact_row_hashes.values() if cnt > 1)

    columns_profile: List[Dict[str, Any]] = []
    for idx, col_name in enumerate(headers):
        null_cnt = col_nulls[idx] + col_whitespace_only[idx]
        non_null_cnt = row_count - null_cnt
        columns_profile.append(
            {
                "index": idx,
                "name": col_name,
                "inferred_type": _infer_type(col_values[idx]),
                "non_null_count": non_null_cnt,
                "null_count": null_cnt,
                "null_pct": round((null_cnt / row_count) * 100, 2) if row_count else 0.0,
                "unique_count": len(col_unique[idx]),
                "max_length": col_max_len[idx],
                "whitespace_padded_count": col_trailing_ws[idx],
                "sample_values": col_values[idx][:3],
            }
        )

    key_analysis: Dict[str, Dict[str, Any]] = {}
    for key_col in KEY_CANDIDATES:
        if key_col in header_idx:
            idx = header_idx[key_col]
            non_null = row_count - (col_nulls[idx] + col_whitespace_only[idx])
            uniq = len(col_unique[idx])
            key_analysis[key_col] = {
                "non_null_count": non_null,
                "null_count": row_count - non_null,
                "unique_count": uniq,
                "is_unique_non_null": (non_null == row_count and uniq == row_count),
                "duplicate_values_count": non_null - uniq,
            }

    op_hours_stats: Dict[str, Any] = {}
    if op_hours:
        op_hours_stats = {
            "count": len(op_hours),
            "min": min(op_hours),
            "max": max(op_hours),
            "mean": round(statistics.mean(op_hours), 2),
            "median": round(statistics.median(op_hours), 2),
            "zero_count": op_hours_zero,
            "negative_count": op_hours_negative,
            "gt_168_count": op_hours_gt_168,
            "invalid_count": op_hours_invalid,
        }

    date_stats: Dict[str, Any] = {}
    if added_dates:
        date_stats = {
            "count": len(added_dates),
            "min_date": min(added_dates).strftime("%Y-%m-%d"),
            "max_date": max(added_dates).strftime("%Y-%m-%d"),
            "invalid_count": added_date_invalid,
            "by_year": dict(sorted(year_added_counter.items())),
        }

    coord_stats: Dict[str, Any] = {}
    if coord_x_vals and coord_y_vals:
        coord_stats = {
            "valid_count": len(coord_x_vals),
            "x_min": min(coord_x_vals),
            "x_max": max(coord_x_vals),
            "y_min": min(coord_y_vals),
            "y_max": max(coord_y_vals),
            "zero_zero_count": coord_zero_count,
            "invalid_count": coord_invalid_count,
        }

    fd_checks = {
        "hc_number_multi_name": sum(1 for v in hc_num_to_name.values() if len(v) > 1),
        "hc_number_multi_bhcmis": sum(1 for v in hc_num_to_bhcmis.values() if len(v) > 1),
        "hc_number_multi_type": sum(1 for v in hc_num_to_type.values() if len(v) > 1),
        "fips_multi_county": sum(1 for v in fips_to_county.values() if len(v) > 1),
        "fips_multi_state": sum(1 for v in fips_to_state.values() if len(v) > 1),
    }

    logger.info(
        "Profiling complete: %d rows, %d columns, %d exact duplicates.",
        row_count,
        num_cols,
        exact_duplicate_rows,
    )

    return {
        "row_count": row_count,
        "column_count": num_cols,
        "exact_duplicate_rows": exact_duplicate_rows,
        "columns": columns_profile,
        "key_analysis": key_analysis,
        "categorical_distributions": {
            k: dict(v.most_common()) for k, v in cat_counters.items()
        },
        "state_count": len([s for s in state_counter if s != "<NULL>"]),
        "top_10_states": state_counter.most_common(10),
        "snapshot_dates": dict(snapshot_dates),
        "operating_hours_stats": op_hours_stats,
        "site_added_date_stats": date_stats,
        "coordinate_stats": coord_stats,
        "border_pair_distribution": {
            f"{k[0]} | {k[1]}": v for k, v in border_pair_counts.most_common()
        },
        "functional_dependency_checks": fd_checks,
    }
