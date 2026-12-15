import os
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()


def get_engine():
    url = URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("PG_USER", "postgres"),
        password=os.getenv("PG_PASSWORD", ""),
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=int(os.getenv("PG_PORT", "5432")),
        database=os.getenv("PG_DB", "healthcare_dw"),
    )
    return create_engine(url, future=True)


def clean_str(series: pd.Series, default: str | None = None) -> pd.Series:
    """Chuẩn hóa chuỗi: strip khoảng trắng thừa, biến chuỗi rỗng/nan thành None hoặc default."""
    s = series.astype("string").str.strip()
    s = s.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    if default is not None:
        return s.fillna(default).astype(str)
    return s.where(s.notna(), None).astype(object)


def pad_code(series: pd.Series, width: int, default: str = "UNKNOWN") -> pd.Series:
    """Giữ số 0 ở đầu cho các mã FIPS / HHS Region."""
    s = clean_str(series, default=None)
    return s.apply(lambda x: str(x).zfill(width) if pd.notna(x) else default)


def extract_raw(csv_path: str) -> pd.DataFrame:
    print(f"[1/4] Đang đọc dữ liệu nguồn từ: {csv_path}")
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=True)
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    df.columns = [c.strip() for c in df.columns]
    print(f"      -> Đã đọc {len(df):,} dòng, {len(df.columns)} cột hợp lệ.")
    return df


def transform(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    print("[2/4] Đang làm sạch và chuẩn hóa dữ liệu theo mô hình Fact Constellation...")

    # --- A. DIM_HEALTH_CENTER ---
    dim_hc = pd.DataFrame({
        "health_center_number": clean_str(df["Health Center Number"], "UNKNOWN"),
        "bhcmis_org_id": clean_str(df["BHCMIS Organization Identification Number"], "UNKNOWN"),
        "health_center_name": clean_str(df["Health Center Name"], "Unknown Health Center"),
        "health_center_type": clean_str(df["Health Center Type"], "Unknown"),
        "grantee_org_type_desc": clean_str(df["Grantee Organization Type Description"], "Unknown"),
        "org_street_address": clean_str(df["Health Center Organization Street Address"], None),
        "org_city": clean_str(df["Health Center Organization City"], None),
        "org_state": clean_str(df["Health Center Organization State"], None),
        "org_zip_code": clean_str(df["Health Center Organization ZIP Code"], None),
    }).drop_duplicates(subset=["health_center_number"]).reset_index(drop=True)

    # --- B. DIM_OPERATOR_TYPE ---
    dim_op = pd.DataFrame({
        "operator_id": clean_str(df["Health Center Operator Identification Number"], "-1"),
        "operator_desc": clean_str(df["Health Center Operator Description"], "Unknown"),
    }).drop_duplicates(subset=["operator_id"]).reset_index(drop=True)

    # --- C. DIM_REGION ---
    county_fips_col = "State and County Federal Information Processing Standard Code"
    raw_county_fips = clean_str(df[county_fips_col], None)
    state_county_fips = raw_county_fips.apply(
        lambda x: str(x).zfill(5) if pd.notna(x) else "UNKNOWN"
    )

    dim_region_raw = pd.DataFrame({
        "state_county_fips": state_county_fips,
        "state_fips_code": pad_code(df["State FIPS Code"], 2, "UNK"),
        "state_name": clean_str(df["State Name"], "Unknown"),
        "state_abbr": clean_str(df["Site State Abbreviation"], "UNK"),
        "complete_county_name": clean_str(df["Complete County Name"], "Unknown"),
        "county_equivalent_name": clean_str(df["County Equivalent Name"], "Unknown"),
        "county_desc": clean_str(df["County Description"], "Unknown"),
        "hhs_region_code": pad_code(df["HHS Region Code"], 2, "UNKNOWN"),
        "hhs_region_name": clean_str(df["HHS Region Name"], "Unknown"),
        "border_100km_indicator": clean_str(df["U.S. - Mexico Border 100 Kilometer Indicator"], "Unknown"),
        "border_county_indicator": clean_str(df["U.S. - Mexico Border County Indicator"], "Unknown"),
    })
    dim_region = (
        dim_region_raw[dim_region_raw["state_county_fips"] != "UNKNOWN"]
        .drop_duplicates(subset=["state_county_fips"])
        .reset_index(drop=True)
    )

    # --- D. DIM_SITE ---
    lon = pd.to_numeric(clean_str(df["Geocoding Artifact Address Primary X Coordinate"]), errors="coerce")
    lat = pd.to_numeric(clean_str(df["Geocoding Artifact Address Primary Y Coordinate"]), errors="coerce")

    dim_site = pd.DataFrame({
        "bphc_assigned_number": clean_str(df["BPHC Assigned Number"], "UNKNOWN"),
        "site_name": clean_str(df["Site Name"], "Unknown Site"),
        "site_address": clean_str(df["Site Address"], None),
        "site_city": clean_str(df["Site City"], None),
        "site_state_abbr": clean_str(df["Site State Abbreviation"], None),
        "site_postal_code": clean_str(df["Site Postal Code"], None),
        "site_telephone": clean_str(df["Site Telephone Number"], None),
        "site_web_address": clean_str(df["Site Web Address"], None),
        "site_status_desc": clean_str(df["Site Status Description"], "Unknown"),
        "location_type_desc": clean_str(df["Health Center Location Type Description"], "Unknown"),
        "site_type_desc": clean_str(df["Health Center Type Description"], "Unknown"),
        "location_setting_desc": clean_str(df["Health Center Service Delivery Site Location Setting Description"], "Unknown"),
        "operational_schedule_id": clean_str(df["Health Center Operating Schedule Identification Number"], "-1"),
        "operational_schedule_desc": clean_str(df["Health Center Operational Schedule Description"], "Unknown"),
        "operating_calendar_id": clean_str(df["Health Center Operating Calendar Surrogate Key"], "-1"),
        "operating_calendar_desc": clean_str(df["Health Center Operating Calendar"], "Unknown"),
        "fqhc_npi_number": clean_str(df["FQHC Site NPI Number"], None),
        "fqhc_medicare_billing_number": clean_str(df["FQHC Site Medicare Billing Number"], None),
        "congressional_district_code": clean_str(df["Congressional District Code"], None),
        "longitude": lon.where(lon.notna(), None).astype(object),
        "latitude": lat.where(lat.notna(), None).astype(object),
    }).drop_duplicates(subset=["bphc_assigned_number"]).reset_index(drop=True)

    # --- E. STAGING BẢNG FACT ---
    hours = pd.to_numeric(clean_str(df["Operating Hours per Week"]), errors="coerce")
    snapshot_dt = pd.to_datetime(clean_str(df["Data Warehouse Record Create Date"]), errors="coerce")
    added_dt = pd.to_datetime(clean_str(df["Site Added to Scope this Date"]), errors="coerce")

    b100 = clean_str(df["U.S. - Mexico Border 100 Kilometer Indicator"], "Unknown")
    bcnty = clean_str(df["U.S. - Mexico Border County Indicator"], "Unknown")

    fact_staging = pd.DataFrame({
        "bphc_assigned_number": dim_site["bphc_assigned_number"],
        "health_center_number": clean_str(df["Health Center Number"], "UNKNOWN"),
        "state_county_fips": state_county_fips,
        "operator_id": clean_str(df["Health Center Operator Identification Number"], "-1"),
        "snapshot_date_key": snapshot_dt.dt.strftime("%Y%m%d").fillna("-1").astype(int),
        "added_date_key": added_dt.dt.strftime("%Y%m%d").fillna("-1").astype(int),
        "site_count": 1,
        "operating_hours_per_week": hours.where(hours.notna(), None).astype(object),
        "has_operating_hours": hours.notna().astype(int),
        "is_zero_hours": (hours.fillna(-1) == 0).astype(int),
        "is_border_100km": (b100 == "Y").astype(int),
        "is_border_county": (bcnty == "Y").astype(int),
        "has_valid_coordinates": (lon.notna() & lat.notna()).astype(int),
        "sites_added_count": 1,
    })

    return {
        "dim_health_center": dim_hc,
        "dim_operator_type": dim_op,
        "dim_region": dim_region,
        "dim_site": dim_site,
        "fact_staging": fact_staging,
    }


def upsert_df(conn, df: pd.DataFrame, table: str, conflict_col: str):
    cols = list(df.columns)
    update_cols = [c for c in cols if c != conflict_col]
    col_names = ", ".join(cols)
    placeholders = ", ".join([f":{c}" for c in cols])
    updates = ", ".join([f"{c} = EXCLUDED.{c}" for c in update_cols])

    sql = text(f"""
        INSERT INTO dw.{table} ({col_names})
        VALUES ({placeholders})
        ON CONFLICT ({conflict_col}) DO UPDATE SET {updates};
    """)
    records = df.to_dict(orient="records")
    conn.execute(sql, records)


def load_to_dw(engine, data: dict[str, pd.DataFrame]):
    print("[3/4] Đang nạp dữ liệu vào PostgreSQL (schema: dw)...")
    with engine.begin() as conn:
        upsert_df(conn, data["dim_health_center"], "dim_health_center", "health_center_number")
        print(f"      -> Upsert dim_health_center: {len(data['dim_health_center']):,} dòng")

        upsert_df(conn, data["dim_operator_type"], "dim_operator_type", "operator_id")
        print(f"      -> Upsert dim_operator_type: {len(data['dim_operator_type']):,} dòng")

        upsert_df(conn, data["dim_region"], "dim_region", "state_county_fips")
        print(f"      -> Upsert dim_region: {len(data['dim_region']):,} dòng")

        upsert_df(conn, data["dim_site"], "dim_site", "bphc_assigned_number")
        print(f"      -> Upsert dim_site: {len(data['dim_site']):,} dòng")

        site_map = dict(conn.execute(text("SELECT bphc_assigned_number, site_key FROM dw.dim_site")).fetchall())
        hc_map = dict(conn.execute(text("SELECT health_center_number, health_center_key FROM dw.dim_health_center")).fetchall())
        reg_map = dict(conn.execute(text("SELECT state_county_fips, region_key FROM dw.dim_region")).fetchall())
        op_map = dict(conn.execute(text("SELECT operator_id, operator_type_key FROM dw.dim_operator_type")).fetchall())

        stg = data["fact_staging"].copy()
        stg["site_key"] = stg["bphc_assigned_number"].map(site_map).fillna(-1).astype(int)
        stg["health_center_key"] = stg["health_center_number"].map(hc_map).fillna(-1).astype(int)
        stg["region_key"] = stg["state_county_fips"].map(reg_map).fillna(-1).astype(int)
        stg["operator_type_key"] = stg["operator_id"].map(op_map).fillna(-1).astype(int)

        snap_cols = [
            "site_key", "health_center_key", "region_key", "operator_type_key",
            "snapshot_date_key", "site_count", "operating_hours_per_week",
            "has_operating_hours", "is_zero_hours", "is_border_100km",
            "is_border_county", "has_valid_coordinates"
        ]
        upsert_df(conn, stg[snap_cols], "fact_site_snapshot", "site_key")
        print(f"      -> Upsert fact_site_snapshot: {len(stg):,} dòng")

        exp_cols = [
            "site_key", "health_center_key", "region_key", "added_date_key", "sites_added_count"
        ]
        upsert_df(conn, stg[exp_cols], "fact_expansion", "site_key")
        print(f"      -> Upsert fact_expansion: {len(stg):,} dòng")


def verify_dw(engine):
    print("[4/4] Kiểm tra đối soát chất lượng dữ liệu sau nạp (Data Quality Audit)...")
    queries = {
        "Số dòng từng bảng trong DW": """
            SELECT 'dim_health_center' AS table_name, COUNT(*) AS row_count FROM dw.dim_health_center
            UNION ALL SELECT 'dim_site', COUNT(*) FROM dw.dim_site
            UNION ALL SELECT 'dim_operator_type', COUNT(*) FROM dw.dim_operator_type
            UNION ALL SELECT 'dim_region', COUNT(*) FROM dw.dim_region
            UNION ALL SELECT 'dim_calendar', COUNT(*) FROM dw.dim_calendar
            UNION ALL SELECT 'fact_site_snapshot', COUNT(*) FROM dw.fact_site_snapshot
            UNION ALL SELECT 'fact_expansion', COUNT(*) FROM dw.fact_expansion;
        """,
        "Chỉ số KPI tổng hợp đối soát với báo cáo Phân tích Giai đoạn 1": """
            SELECT
                SUM(site_count) AS total_sites,
                SUM(has_operating_hours) AS sites_with_hours,
                SUM(site_count) - SUM(has_operating_hours) AS sites_missing_hours,
                ROUND(AVG(operating_hours_per_week), 2) AS avg_operating_hours,
                SUM(is_zero_hours) AS zero_hour_sites,
                SUM(is_border_100km) AS border_100km_sites,
                SUM(is_border_county) AS border_county_sites,
                SUM(has_valid_coordinates) AS valid_coord_sites
            FROM dw.fact_site_snapshot;
        """
    }
    with engine.connect() as conn:
        for title, sql in queries.items():
            print(f"\n--- {title} ---")
            res = pd.read_sql(text(sql), conn)
            print(res.to_string(index=False))


if __name__ == "__main__":
    csv_file = os.getenv("CSV_PATH", "data/raw/Health_Center_Service_Delivery_and_LookAlike_Sites.csv")
    if not Path(csv_file).exists():
        raise FileNotFoundError(f"Không tìm thấy file CSV tại: {csv_file}")

    engine = get_engine()
    raw_df = extract_raw(csv_file)
    transformed = transform(raw_df)
    load_to_dw(engine, transformed)
    verify_dw(engine)
    print("\nHoàn tất pipeline ETL nạp Data Warehouse!")