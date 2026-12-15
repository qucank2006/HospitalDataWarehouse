# Thiết Kế Kho Dữ Liệu (Giai Đoạn 2 – Data Warehouse Design)

**Dự án:** Healthcare Data Warehouse & Multi-Dimensional Business Intelligence Analytics  
**Mô hình:** Fact Constellation (Galaxy Schema) — **5 Dimension, 2 Fact** *(Phương án B đã chốt)*  
**Hệ quản trị CSDL:** PostgreSQL (Schema: `dw`)

---

## 1. Các Quyết Định Thiết Kế Đã Thống Nhất

1. **Mô hình 2 Fact (`fact_site_snapshot` + `fact_expansion`):**
   - Gộp `fact_service_area` và `fact_operational_efficiency` thành **`fact_site_snapshot`** vì cả hai cùng có grain `1 dòng / 1 cơ sở (site_key)` tại thời điểm snapshot `04/17/2025`, giúp loại bỏ hoàn toàn sự dư thừa bộ khóa ngoại giữa hai bảng.
   - Giữ **`fact_expansion`** là bảng Fact riêng phục vụ phân tích xu hướng lịch sử mở rộng cơ sở theo thời gian (`Site Added to Scope this Date`).
2. **5 Dimension chuẩn hóa theo đúng cấp nghiệp vụ:**
   - Đổi tên `dim_operator` $\rightarrow$ **`dim_operator_type`** (chỉ lưu thuần túy loại đơn vị vận hành: `Health Center/Applicant`, `Subrecipient`, `Contractor`, `Unknown`).
   - Đặt **`operational_schedule_id`**, **`operational_schedule_desc`**, **`operating_calendar_id`**, **`operating_calendar_desc`** vào **`dim_site`** (do 1.117/1.581 cặp Health Center + Operator quản lý các Site có lịch hoạt động khác nhau).
   - Loại bỏ 3 cột đại biểu/thượng nghị sĩ (`U.S. Congressional Representative Name`, `Senator One`, `Senator Two`); giữ **`congressional_district_code`** trong **`dim_site`** (do 216/2.297 County FIPS trải trên nhiều khu vực bầu cử Quốc hội nên không đưa vào `dim_region` cấp County).
3. **Chất lượng dữ liệu & NULL:**
   - Giữ `NULL` cho `operating_hours_per_week` bị thiếu (743 dòng), tuyệt đối không thay bằng `0`.
   - Không để khóa ngoại (FK) nào trong các bảng Fact bị `NULL`; mọi giá trị thiếu ở nguồn đều ánh xạ về bản ghi `Unknown` trong Dimension tương ứng.

---

## 2. So Sánh Grain & Mục Đích Nghiệp Vụ Của 2 Bảng Fact

| Tiêu chí | `dw.fact_site_snapshot` | `dw.fact_expansion` |
|---|---|---|
| **Mục đích nghiệp vụ** | Phân tích trạng thái hiện tại tại ngày snapshot (`04/17/2025`): độ phủ địa lý, phân bố vùng biên giới U.S.–Mexico và năng lực giờ hoạt động hàng tuần (Dashboard 1, 2, 3, 4, 6). | Phân tích xu hướng lịch sử mở rộng mạng lưới cơ sở được đưa vào phạm vi HRSA theo năm/thập kỷ/khu vực (Dashboard 5, 6). |
| **Grain (Mức độ chi tiết)** | **1 dòng / 1 cơ sở (`site_key`)** tại ngày snapshot (`snapshot_date_key = 20250417`). | **1 dòng / 1 sự kiện bổ sung cơ sở (`site_key`)** tại ngày được thêm vào phạm vi HRSA (`added_date_key`). |
| **Dimensions liên kết (FK)** | `site_key`, `health_center_key`, `region_key`, `operator_type_key`, `snapshot_date_key` | `site_key`, `health_center_key`, `region_key`, `added_date_key` |
| **Measures** | `site_count`, `operating_hours_per_week`, `has_operating_hours`, `is_zero_hours`, `is_border_100km`, `is_border_county`, `has_valid_coordinates` | `sites_added_count` |

---

## 3. Sơ Đồ ERD (Fact Constellation — 5 Dimension, 2 Fact)

```mermaid
erDiagram
    DIM_HEALTH_CENTER ||--o{ FACT_SITE_SNAPSHOT : "has"
    DIM_SITE ||--o{ FACT_SITE_SNAPSHOT : "describes"
    DIM_REGION ||--o{ FACT_SITE_SNAPSHOT : "in_region"
    DIM_OPERATOR_TYPE ||--o{ FACT_SITE_SNAPSHOT : "operated_by"
    DIM_CALENDAR ||--o{ FACT_SITE_SNAPSHOT : "snapshot_on"

    DIM_HEALTH_CENTER ||--o{ FACT_EXPANSION : "expands"
    DIM_SITE ||--o{ FACT_EXPANSION : "added_site"
    DIM_REGION ||--o{ FACT_EXPANSION : "in_region"
    DIM_CALENDAR ||--o{ FACT_EXPANSION : "added_on"

    DIM_HEALTH_CENTER {
        serial health_center_key PK
        varchar health_center_number UK
        varchar bhcmis_org_id
        varchar health_center_name
        varchar health_center_type
        varchar grantee_org_type_desc
        varchar org_street_address
        varchar org_city
        varchar org_state
        varchar org_zip_code
    }

    DIM_SITE {
        serial site_key PK
        varchar bphc_assigned_number UK
        varchar site_name
        varchar site_address
        varchar site_city
        varchar site_state_abbr
        varchar site_postal_code
        varchar site_telephone
        varchar site_web_address
        varchar site_status_desc
        varchar location_type_desc
        varchar site_type_desc
        varchar location_setting_desc
        varchar operational_schedule_id
        varchar operational_schedule_desc
        varchar operating_calendar_id
        varchar operating_calendar_desc
        varchar fqhc_npi_number
        varchar fqhc_medicare_billing_number
        varchar congressional_district_code
        numeric longitude
        numeric latitude
    }

    DIM_OPERATOR_TYPE {
        serial operator_type_key PK
        varchar operator_id UK
        varchar operator_desc
    }

    DIM_REGION {
        serial region_key PK
        varchar state_county_fips UK
        varchar state_fips_code
        varchar state_name
        varchar state_abbr
        varchar complete_county_name
        varchar county_equivalent_name
        varchar county_desc
        varchar hhs_region_code
        varchar hhs_region_name
        varchar border_100km_indicator
        varchar border_county_indicator
    }

    DIM_CALENDAR {
        integer date_key PK
        date full_date
        integer year
        smallint quarter
        smallint month
        varchar month_name
        smallint day
        smallint day_of_week
        varchar day_name
        integer decade
    }

    FACT_SITE_SNAPSHOT {
        serial site_snapshot_id PK
        integer site_key FK
        integer health_center_key FK
        integer region_key FK
        integer operator_type_key FK
        integer snapshot_date_key FK
        integer site_count
        numeric operating_hours_per_week
        smallint has_operating_hours
        smallint is_zero_hours
        smallint is_border_100km
        smallint is_border_county
        smallint has_valid_coordinates
    }

    FACT_EXPANSION {
        serial expansion_id PK
        integer site_key FK
        integer health_center_key FK
        integer region_key FK
        integer added_date_key FK
        integer sites_added_count
    }
```

---

## 4. Thiết Kế Chi Tiết Các Bảng Dimension (PostgreSQL)

### 4.1. `dw.dim_health_center` (~1.520 bản ghi + 1 `Unknown`)
Lưu thông tin tổ chức y tế mẹ (Grantee / Look-Alike).

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Nguồn CSV & Ghi chú |
|---|---|---|---|
| `health_center_key` | `SERIAL` | **PK** | Surrogate key tự tăng |
| `health_center_number` | `VARCHAR(20)` | **UNIQUE, NOT NULL** | `Health Center Number` (max_len=10; `'UNKNOWN'` cho Unknown) |
| `bhcmis_org_id` | `VARCHAR(20)` | `NOT NULL` | `BHCMIS Organization Identification Number` (max_len=8) |
| `health_center_name` | `VARCHAR(150)` | `NOT NULL` | `Health Center Name` (max_len=89) |
| `health_center_type` | `VARCHAR(60)` | `NOT NULL` | `Health Center Type` (`FQHC` / `FQHC Look-Alike`) |
| `grantee_org_type_desc` | `VARCHAR(60)` | `NOT NULL` | `Grantee Organization Type Description` (max_len=40) |
| `org_street_address` | `VARCHAR(100)` | `NULL` | `Health Center Organization Street Address` |
| `org_city` | `VARCHAR(50)` | `NULL` | `Health Center Organization City` |
| `org_state` | `VARCHAR(10)` | `NULL` | `Health Center Organization State` |
| `org_zip_code` | `VARCHAR(15)` | `NULL` | `Health Center Organization ZIP Code` (giữ dạng chuỗi) |

### 4.2. `dw.dim_site` (18.407 bản ghi + 1 `Unknown`)
Lưu thông tin chi tiết từng địa điểm cung cấp dịch vụ, bao gồm lịch vận hành cấp Site và `congressional_district_code`.

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Nguồn CSV & Ghi chú |
|---|---|---|---|
| `site_key` | `SERIAL` | **PK** | Surrogate key tự tăng |
| `bphc_assigned_number` | `VARCHAR(25)` | **UNIQUE, NOT NULL** | `BPHC Assigned Number` (max_len=14; `'UNKNOWN'` cho Unknown) |
| `site_name` | `VARCHAR(255)` | `NOT NULL` | `Site Name` (max_len=168) |
| `site_address` | `VARCHAR(150)` | `NULL` | `Site Address` (max_len=85) |
| `site_city` | `VARCHAR(50)` | `NULL` | `Site City` (max_len=25) |
| `site_state_abbr` | `VARCHAR(10)` | `NULL` | `Site State Abbreviation` |
| `site_postal_code` | `VARCHAR(15)` | `NULL` | `Site Postal Code` (giữ dạng chuỗi) |
| `site_telephone` | `VARCHAR(30)` | `NULL` | `Site Telephone Number` |
| `site_web_address` | `VARCHAR(255)` | `NULL` | `Site Web Address` (max_len=138) |
| `site_status_desc` | `VARCHAR(20)` | `NOT NULL` | `Site Status Description` (`Active`) |
| `location_type_desc` | `VARCHAR(20)` | `NOT NULL` | `Health Center Location Type Description` (`Permanent`/`Seasonal`/`Mobile Van`) |
| `site_type_desc` | `VARCHAR(50)` | `NOT NULL` | `Health Center Type Description` |
| `location_setting_desc` | `VARCHAR(40)` | `NOT NULL` | `Health Center Service Delivery Site Location Setting Description` |
| `operational_schedule_id` | `VARCHAR(10)` | `NOT NULL` | `Health Center Operating Schedule Identification Number` |
| `operational_schedule_desc` | `VARCHAR(20)` | `NOT NULL` | `Health Center Operational Schedule Description` (`Full-Time`/`Part-Time`/`Unknown`) |
| `operating_calendar_id` | `VARCHAR(10)` | `NOT NULL` | `Health Center Operating Calendar Surrogate Key` |
| `operating_calendar_desc` | `VARCHAR(20)` | `NOT NULL` | `Health Center Operating Calendar` (`Year-Round`/`Seasonal`/`Unknown`) |
| `fqhc_npi_number` | `VARCHAR(20)` | `NULL` | `FQHC Site NPI Number` (thiếu 68,12%) |
| `fqhc_medicare_billing_number` | `VARCHAR(50)` | `NULL` | `FQHC Site Medicare Billing Number` (thiếu 54,28%) |
| `congressional_district_code` | `VARCHAR(10)` | `NULL` | `Congressional District Code` (đã `.strip()`) |
| `longitude` | `NUMERIC(12,8)` | `NULL` | `Geocoding Artifact Address Primary X Coordinate` |
| `latitude` | `NUMERIC(12,8)` | `NULL` | `Geocoding Artifact Address Primary Y Coordinate` |

### 4.3. `dw.dim_operator_type` (3 bản ghi + 1 `Unknown`)
Lưu thuần túy loại đơn vị vận hành cơ sở.

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Nguồn CSV & Ghi chú |
|---|---|---|---|
| `operator_type_key` | `SERIAL` | **PK** | Surrogate key tự tăng |
| `operator_id` | `VARCHAR(10)` | **UNIQUE, NOT NULL** | `Health Center Operator Identification Number` (`1`, `2`, `3`, `-1`) |
| `operator_desc` | `VARCHAR(50)` | `NOT NULL` | `Health Center Operator Description` (`Health Center/Applicant`, `Subrecipient`, `Contractor`, `Unknown`) |

### 4.4. `dw.dim_region` (2.297 quận + 1 `Unknown`)
Lưu thông tin địa lý chuẩn hóa ở cấp Quận/Hạt (`State and County FIPS`).

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Nguồn CSV & Ghi chú |
|---|---|---|---|
| `region_key` | `SERIAL` | **PK** | Surrogate key tự tăng |
| `state_county_fips` | `VARCHAR(10)` | **UNIQUE, NOT NULL** | `State and County FIPS Code` (5 ký tự giữ số `0` đầu; `'UNKNOWN'` nếu NULL) |
| `state_fips_code` | `VARCHAR(5)` | `NOT NULL` | `State FIPS Code` (`'00'` hoặc `'UNK'` cho Unknown) |
| `state_name` | `VARCHAR(50)` | `NOT NULL` | `State Name` (`'Unknown'` nếu thiếu) |
| `state_abbr` | `VARCHAR(10)` | `NOT NULL` | `Site State Abbreviation` (`'UNK'` nếu thiếu) |
| `complete_county_name` | `VARCHAR(60)` | `NOT NULL` | `Complete County Name` (`'Unknown'` nếu thiếu) |
| `county_equivalent_name` | `VARCHAR(50)` | `NOT NULL` | `County Equivalent Name` (`'Unknown'` nếu thiếu) |
| `county_desc` | `VARCHAR(30)` | `NOT NULL` | `County Description` (đã `.strip()`; `'Unknown'` nếu thiếu) |
| `hhs_region_code` | `VARCHAR(10)` | `NOT NULL` | `HHS Region Code` (`'UNKNOWN'` cho 14 dòng NULL) |
| `hhs_region_name` | `VARCHAR(20)` | `NOT NULL` | `HHS Region Name` (`'Unknown'` cho 14 dòng NULL) |
| `border_100km_indicator` | `VARCHAR(10)` | `NOT NULL` | `U.S. - Mexico Border 100 Kilometer Indicator` (`Y`/`N`/`U`) |
| `border_county_indicator` | `VARCHAR(10)` | `NOT NULL` | `U.S. - Mexico Border County Indicator` (`Y`/`N`/`Unknown`) |

### 4.5. `dw.dim_calendar`
Bảng thời gian dùng chung cho ngày bổ sung site (`1966-01-01` đến `2025-12-31`) và ngày snapshot (`2025-04-17`), cộng 1 dòng `date_key = -1` (`Unknown`).

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Ghi chú |
|---|---|---|---|
| `date_key` | `INTEGER` | **PK** | Smart key `YYYYMMDD` (vd: `20250417`), `-1` cho `Unknown` |
| `full_date` | `DATE` | `NULL` | `NULL` chỉ cho dòng `date_key = -1` |
| `year` | `INTEGER` | `NOT NULL` | Năm (vd: `2025`, `-1` cho Unknown) |
| `quarter` | `SMALLINT` | `NOT NULL` | Quý `1..4` (`0` cho Unknown) |
| `month` | `SMALLINT` | `NOT NULL` | Tháng `1..12` (`0` cho Unknown) |
| `month_name` | `VARCHAR(15)` | `NOT NULL` | Tên tháng (`January`..`December`, `'Unknown'`) |
| `day` | `SMALLINT` | `NOT NULL` | Ngày `1..31` (`0` cho Unknown) |
| `day_of_week` | `SMALLINT` | `NOT NULL` | Thứ `1..7` (`0` cho Unknown) |
| `day_name` | `VARCHAR(15)` | `NOT NULL` | Tên thứ (`Monday`..`Sunday`, `'Unknown'`) |
| `decade` | `INTEGER` | `NOT NULL` | Thập kỷ (vd: `2020`, `-1` cho Unknown) |

---

## 5. Thiết Kế Chi Tiết 2 Bảng Fact (PostgreSQL)

### 5.1. `dw.fact_site_snapshot` (18.407 bản ghi)
- **Grain:** 1 dòng / 1 cơ sở dịch vụ y tế (`site_key`) tại ngày snapshot (`2025-04-17`).
- **Mục đích:** Bảng Fact trung tâm cho các phân tích trạng thái hiện tại (tổng quan cơ sở, độ phủ địa lý, vùng biên giới, giờ hoạt động).

| Tên cột | Kiểu PostgreSQL | Vai trò | Ràng buộc & Ghi chú |
|---|---|---|---|
| `site_snapshot_id` | `SERIAL` | **PK** | Surrogate key |
| `site_key` | `INTEGER` | **FK** | `NOT NULL, UNIQUE`, tham chiếu `dw.dim_site(site_key)` |
| `health_center_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_health_center(health_center_key)` |
| `region_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_region(region_key)` |
| `operator_type_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_operator_type(operator_type_key)` |
| `snapshot_date_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_calendar(date_key)` |
| `site_count` | `INTEGER` | **Measure** | `NOT NULL DEFAULT 1` |
| `operating_hours_per_week` | `NUMERIC(6,2)` | **Measure** | `NULL` (giữ `NULL` cho 743 dòng thiếu dữ liệu) |
| `has_operating_hours` | `SMALLINT` | **Measure** | `NOT NULL` (`1` nếu có giờ hoạt động, `0` nếu `NULL`) |
| `is_zero_hours` | `SMALLINT` | **Measure** | `NOT NULL` (`1` nếu `operating_hours_per_week = 0`, ngược lại `0`) |
| `is_border_100km` | `SMALLINT` | **Measure** | `NOT NULL` (`1` nếu `Border 100km = 'Y'`, ngược lại `0`) |
| `is_border_county` | `SMALLINT` | **Measure** | `NOT NULL` (`1` nếu `Border County = 'Y'`, ngược lại `0`) |
| `has_valid_coordinates` | `SMALLINT` | **Measure** | `NOT NULL` (`1` nếu có cả X và Y hợp lệ, ngược lại `0`) |

### 5.2. `dw.fact_expansion` (18.407 bản ghi)
- **Grain:** 1 dòng / 1 sự kiện cơ sở được bổ sung vào phạm vi HRSA (`site_key` theo `added_date_key`).
- **Mục đích:** Phân tích xu hướng mở rộng mạng lưới theo thời gian (năm, quý, thập kỷ), theo loại hình cơ sở, tổ chức mẹ và khu vực địa lý. Không chứa `operator_type_key` hay `snapshot_date_key` vì không phục vụ phân tích xu hướng mở rộng theo lịch sử.

| Tên cột | Kiểu PostgreSQL | Vai trò | Ràng buộc & Ghi chú |
|---|---|---|---|
| `expansion_id` | `SERIAL` | **PK** | Surrogate key |
| `site_key` | `INTEGER` | **FK** | `NOT NULL, UNIQUE`, tham chiếu `dw.dim_site(site_key)` |
| `health_center_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_health_center(health_center_key)` |
| `region_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_region(region_key)` |
| `added_date_key` | `INTEGER` | **FK** | `NOT NULL`, tham chiếu `dw.dim_calendar(date_key)` (`-1` cho 1 dòng thiếu ngày) |
| `sites_added_count` | `INTEGER` | **Measure** | `NOT NULL DEFAULT 1` |

---

## 6. Quy Tắc Surrogate Key, Ánh Xạ Unknown & Quan Hệ Bảng

### 6.1. Quy tắc tạo Surrogate Key
- Các bảng `dim_health_center`, `dim_site`, `dim_operator_type`, `dim_region` và 2 bảng Fact dùng `SERIAL` làm PK tự tăng.
- Khi nạp dữ liệu (Giai đoạn 4), chèn sẵn bản ghi `Unknown` ở từng Dimension (hoặc dùng `ON CONFLICT (natural_key) DO UPDATE` để đảm bảo chạy lại ETL nhiều lần không sinh bản ghi trùng).
- Riêng `dim_calendar` dùng Smart Key `INTEGER` dạng `YYYYMMDD` (và `-1` cho `Unknown`).

### 6.2. Quy tắc ánh xạ `Unknown` và khóa ngoại trong Fact
1. **Tất cả các cột FK trong `fact_site_snapshot` và `fact_expansion` đều `NOT NULL`.**
2. **Ánh xạ cụ thể khi thiếu dữ liệu nguồn:**
   - Thiếu `State and County FIPS Code` (29 dòng) $\rightarrow$ ánh xạ tới `region_key` của dòng `state_county_fips = 'UNKNOWN'` trong `dim_region`.
   - Thiếu `HHS Region Code / Name` (14 dòng nhưng có hoặc không có FIPS) $\rightarrow$ chuẩn hóa thành `'UNKNOWN'` / `'Unknown'` trong `dim_region`.
   - Thiếu `Border County Indicator` (29 dòng) $\rightarrow$ chuẩn hóa thành `'Unknown'`; `Border 100km Indicator = 'U'` (2 dòng) $\rightarrow$ giữ `'U'` hoặc chuẩn hóa `'Unknown'` trong `dim_region`, đồng thời `is_border_100km = 0`, `is_border_county = 0` trong `fact_site_snapshot`.
   - Thiếu `Site Added to Scope this Date` (1 dòng) $\rightarrow$ ánh xạ `added_date_key = -1` (`Unknown`) trong `dim_calendar`.
   - Thiếu `Operating Hours per Week` (743 dòng) $\rightarrow$ giữ `NULL` trong `fact_site_snapshot.operating_hours_per_week`, đặt `has_operating_hours = 0`, `is_zero_hours = 0`.
3. **Quan hệ bảng & Lưu ý Power BI:**
   - Tất cả các quan hệ từ Dimension $\rightarrow$ Fact là **1 chiều lọc (Single-direction cross-filter, `1 -> *`)** để tránh vòng lặp lọc (ambiguous paths) khi 2 Fact dùng chung `dim_site`, `dim_health_center`, `dim_region` và `dim_calendar`.

---

## 7. Hướng Dẫn Chuẩn Bị Môi Trường Python 3.13 (Dành Cho Giai Đoạn 3–4)

Sau khi bạn cài **Python 3.13** (không dùng Python 3.15 cho dự án), thực hiện các lệnh sau tại thư mục gốc `F:\HospitalDataWarehouse` trong PowerShell:

```powershell
# 1. Kiểm tra phiên bản Python 3.13
py -3.13 --version

# 2. Tạo môi trường ảo .venv bằng Python 3.13
py -3.13 -m venv .venv

# 3. Kích hoạt môi trường ảo
.\.venv\Scripts\Activate.ps1

# 4. Nâng cấp pip và kiểm tra/cài đặt các thư viện từ requirements.txt
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> [!TIP]
> Nếu bạn muốn kiểm tra trước danh sách package sẽ cài mà chưa cài ngay, có thể chạy `pip install --dry-run -r requirements.txt` sau khi kích hoạt `.venv`.
