# Báo Cáo Phân Tích Dữ Liệu Nguồn (Giai Đoạn 1 – Dataset Analysis)

**Dự án:** Healthcare Data Warehouse & Multi-Dimensional Business Intelligence Analytics  
**Nguồn dữ liệu:** HRSA (Health Resources and Services Administration) – *Health Center Service Delivery and Look-Alike Sites*  
**Ngày snapshot dữ liệu:** `04/17/2025` (`Data Warehouse Record Create Date`)

---

## 1. Tổng Quan Tập Dữ Liệu & Metadata

| Thông số | Kết quả kiểm tra thực tế |
|---|---|
| File CSV chính | `data/raw/Health_Center_Service_Delivery_and_LookAlike_Sites.csv` |
| File Metadata | `data/raw/Health_Center_Service_Delivery_and_LookAlike_Sites_Data_Download_Metadata.xlsx` |
| Số bản ghi (rows) | **18.407** |
| Số cột vật lý trong CSV | **56** (55 cột dữ liệu có nghĩa + 1 cột rỗng `Unnamed: 55`) |
| Số thuộc tính trong Metadata | **55** (Sheet `SITE_FQHC_FQHC_LAL_DD_META_VX`) |
| Bản ghi trùng lặp hoàn toàn (Exact duplicates) | **0** |
| Ngày cập nhật snapshot (`Data Warehouse Record Create Date`) | `04/17/2025` (100% bản ghi cùng 1 ngày snapshot) |

> [!NOTE]
> Dữ liệu phản ánh các **cơ sở cung cấp dịch vụ chăm sóc sức khỏe ban đầu (FQHC và FQHC Look-Alike)** tại Hoa Kỳ và vùng lãnh thổ tại một thời điểm snapshot (`04/17/2025`), không chứa dữ liệu bệnh nhân, lượt khám, số giường bệnh hay doanh thu.

---

## 2. Kiểm Tra Khóa Nghiệp Vụ (Business Keys) & Quan Hệ Phụ Thuộc

| Trường ứng viên khóa | Non-NULL | NULL | Giá trị duy nhất (Unique) | Kết luận |
|---|---:|---:|---:|---|
| `BPHC Assigned Number` | 18.407 | 0 | **18.407** | **Khóa tự nhiên duy nhất (100%)** cho mỗi Site |
| `Health Center Number` | 18.407 | 0 | **1.520** | **Khóa tự nhiên** cho tổ chức mẹ (`DIM_HealthCenter`) |
| `BHCMIS Organization Identification Number` | 18.407 | 0 | 1.517 | Ít hơn `Health Center Number` 3 giá trị (1 BHCMIS có thể gắn >1 grant/LAL) |
| `FQHC Site NPI Number` | 5.869 | 12.538 (68,12%) | 5.816 | Không dùng làm khóa (thiếu 68,12% và có 53 giá trị lặp) |
| `FQHC Site Medicare Billing Number` | 8.415 | 9.992 (54,28%) | 8.258 | Không dùng làm khóa (thiếu 54,28% và có 157 giá trị lặp) |
| `Site Name` | 18.407 | 0 | 17.554 | Trùng tên ở 853 bản ghi |
| `State and County FIPS Code` | 18.378 | 29 (0,16%) | 2.297 | Khóa tự nhiên tốt cho cấp Quận/Hạt (`DIM_Region`) |

### Kiểm tra phụ thuộc hàm (Functional Dependencies):
- `Health Center Number` $\rightarrow$ `Health Center Name`: **0 vi phạm** (1–1 nhất quán hoàn toàn).
- `Health Center Number` $\rightarrow$ `BHCMIS Organization Identification Number`: **0 vi phạm**.
- `Health Center Number` $\rightarrow$ `Health Center Type`: **0 vi phạm**.
- `State and County FIPS Code` $\rightarrow$ `Complete County Name`, `State Name`: **0 vi phạm**.
- `State and County FIPS Code` $\rightarrow$ `Congressional District Code`: **216/2.297** quận trải trên nhiều khu vực bầu cử Quốc hội $\Rightarrow$ Không nên gộp `Congressional District` vào `DIM_Region` cấp County nếu giữ grain theo County FIPS.

---

## 3. Chất Lượng Dữ Liệu: Giá Trị NULL, Định Dạng & Bất Thường

### 3.1. Các cột có giá trị NULL đáng chú ý

| Cột | Kiểu suy luận | Số NULL | Tỷ lệ NULL | Ghi chú xử lý ETL |
|---|---|---:|---:|---|
| `Unnamed: 55` | empty | 18.407 | **100,00%** | **Loại bỏ (Drop)** khỏi pipeline |
| `FQHC Site NPI Number` | string | 12.538 | 68,12% | Giữ dạng nullable ở `DIM_Site` |
| `FQHC Site Medicare Billing Number` | string | 9.992 | 54,28% | Giữ dạng nullable ở `DIM_Site` |
| `Site Web Address` | string | 8.035 | 43,65% | Giữ dạng nullable ở `DIM_Site` |
| `Operating Hours per Week` | float | 743 | **4,04%** | Giữ `NULL` (không gán bằng 0 để tránh sai lệch trung bình) |
| `Name of U.S. Senator Number One / Two` | string | 288 | 1,56% | Bình thường (DC và vùng lãnh thổ không có Thượng nghị sĩ) |
| `U.S. - Mexico Border County Indicator` | string | 29 | 0,16% | Chuẩn hóa thành `'Unknown'` hoặc `NULL` |
| `State and County FIPS Code` | integer (chuỗi 5 ký tự) | 29 | 0,16% | Đọc dạng `string` để giữ số `0` đầu (`08077`); gán surrogate key `Unknown` |
| `County Description` | string | 29 | 0,16% | **18.193 bản ghi có khoảng trắng thừa cuối chuỗi** (vd: `'County            '`) $\rightarrow$ cần `.strip()` |
| `U.S. Congressional Representative Name` | string | 26 | 0,14% | Nullable |
| `Site Postal Code` | string | 22 | 0,12% | Giữ dạng `string` (ZIP 5 hoặc ZIP+4) |
| `Site Telephone Number` | string | 17 | 0,09% | Giữ dạng `string` |
| `Geocoding X / Y Coordinate` | float | 16 | 0,09% | 18.391 bản ghi hợp lệ; không có tọa độ `(0, 0)` |
| `Site Address` / `Site City` | string | 15 | 0,08% | Có thể là Mobile Van hoặc thiếu địa chỉ |
| `HHS Region Code` / `HHS Region Name` | integer / string | 14 | 0,08% | Chuẩn hóa thành `'Unknown'` |
| `Health Center Organization ZIP Code` | string | 9 | 0,05% | Giữ dạng `string` |
| `Site Added to Scope this Date` | date | 1 | 0,01% | Gán surrogate date key `Unknown` (`-1`) |
| `Complete County Name` | string | 1 | 0,01% | Chuẩn hóa `'Unknown'` |

### 3.2. Các giá trị đặc biệt / bất thường cần lưu ý
1. **Khoảng trắng thừa (Trailing whitespace):** `County Description` có **18.193** dòng dư khoảng trắng cuối chuỗi; `Congressional District Number` và `Congressional District Code` có **22** dòng dư khoảng trắng. Cần chuẩn hóa `.strip()` cho toàn bộ cột chuỗi.
2. **Mã số có số 0 ở đầu (Leading zeros):** `State FIPS Code` (`08`), `State and County FIPS` (`08077`), `HHS Region Code` (`08`), `Congressional District Number` (`03`), `Site Postal Code` bắt buộc phải đọc/lưu dạng `VARCHAR`, **không** lưu kiểu `INTEGER` để tránh mất số 0 đầu.
3. **`Operating Hours per Week`:**
   - Số bản ghi có dữ liệu: **17.664** (thiếu 743).
   - Min: `0.0` (**5 bản ghi** có giá trị `0.0` giờ/tuần), Max: `168.0` (24/7), Mean: **`39,04`**, Median: **`40,0`**. Không có giá trị âm hay `> 168`.
4. **`Site Status Description`:** Toàn bộ **18.407** bản ghi đều là `'Active'` (không có site Inactive/Closed trong file snapshot này).
5. **Tỷ lệ `'Unknown'` cao ở lịch vận hành:**
   - `Health Center Operational Schedule Description`: `'Unknown'` chiếm **12.493** (67,87%), `'Full-Time'` **5.097**, `'Part-Time'` **817**.
   - `Health Center Operating Calendar`: `'Unknown'` chiếm **12.437** (67,57%), `'Year-Round'` **5.593**, `'Seasonal'` **377**.
6. **Chênh lệch 2 chỉ báo biên giới U.S.–Mexico:**
   - `N | N`: 17.776; `Y | Y`: 550; `N | Y`: 48 (trong Border County nhưng ngoài 100km); `Y | N`: 4; `N | <NULL>`: 27; `U | <NULL>`: 2 (`U` = Unknown).
7. **Phân bố theo thời gian (`Site Added to Scope this Date`):**
   - Từ `1966-01-01` đến `2025-04-15` (18.406 bản ghi hợp lệ, 1 NULL).
   - Giai đoạn tăng mạnh từ 2015–2024 (đỉnh năm 2023 với **1.620** site, năm 2024 với **1.439** site; năm 2025 mới đến tháng 4 với 244 site).
8. **Phạm vi địa lý (`State Name`):** **60** bang và vùng lãnh thổ; dẫn đầu là California (2.873), New York (882), Texas (823), Florida (808), North Carolina (744).

---

## 4. Đánh Giá Khả Năng Đáp Ứng 6 Dashboard Dự Kiến

| # | Dashboard | Dữ liệu hỗ trợ? | Ghi chú & Đề xuất thực tế |
|---|---|---|---|
| 1 | **Tổng quan cơ sở y tế** | **Có (100%)** | Tổng số địa điểm (18.407), loại hình (`FQHC` vs `Look-Alike`), loại vị trí (`Permanent`, `Seasonal`, `Mobile Van`), cài đặt địa điểm (`School`, `Hospital`,...), đơn vị vận hành (`Operator`). |
| 2 | **Hiệu suất vận hành** | **Có (95,96%)** | Giờ hoạt động TB (`39,04` giờ/tuần), phân bố theo `Full-Time`/`Part-Time`, `Year-Round`/`Seasonal`. Lưu ý cần hiển thị rõ tỷ lệ `Unknown` (~67,6%) và `NULL` (4,04%). |
| 3 | **Phân bố địa lý** | **Có (99,8%+)** | Theo Bang (`State Name`), Quận (`Complete County Name`), Vùng HHS (`HHS Region Name`), và bản đồ tọa độ X/Y (`18.391` điểm hợp lệ). |
| 4 | **Khả năng tiếp cận (Vùng biên giới)** | **Có (100%)** | Phân tích theo `Border 100km Indicator` (554 `Y`) và `Border County Indicator` (598 `Y`), kết hợp tọa độ và loại hình cơ sở. |
| 5 | **Xu hướng mở rộng** | **Có (99,99%)** | Số địa điểm được bổ sung theo năm/tháng dựa trên `Site Added to Scope this Date` (1966–2025). *(Lưu ý: đây là ngày bổ sung vào phạm vi HRSA của các site đang Active tại thời điểm snapshot, không phản ánh các site đã đóng cửa trước đó).* |
| 6 | **Dashboard tổng hợp** | **Có (100%)** | Slice/Dice đa chiều theo Loại hình × Khu vực × Thời gian × Lịch vận hành. |

---

## 5. Đề Xuất Mô Hình Data Warehouse (Giai Đoạn 2)

Dựa trên kết quả kiểm tra thực tế, dữ liệu **hỗ trợ tốt** mô hình **Fact Constellation** với **5 Dimension** và **3 Fact** như định hướng ban đầu, với các tinh chỉnh sau để đảm bảo chuẩn hóa và không dư thừa dữ liệu:

### 5.1. Các bảng Dimension (5 bảng)

1. **`dim_health_center`** *(1.520 bản ghi)*
   - **PK:** `health_center_key` (Surrogate Key, `SERIAL`)
   - **Natural Key:** `health_center_number` (`VARCHAR`, UNIQUE)
   - **Thuộc tính:** `bhcmis_org_id`, `health_center_name`, `health_center_type` (FQHC / Look-Alike), `grantee_org_type_desc`, `org_street_address`, `org_city`, `org_state`, `org_zip_code`.
2. **`dim_site`** *(18.407 bản ghi)*
   - **PK:** `site_key` (Surrogate Key, `SERIAL`)
   - **Natural Key:** `bphc_assigned_number` (`VARCHAR`, UNIQUE)
   - **Thuộc tính:** `site_name`, `site_address`, `site_city`, `site_state_abbr`, `site_postal_code`, `site_telephone`, `site_web_address`, `site_status_desc`, `location_type_desc`, `site_type_desc`, `location_setting_desc`, `fqhc_npi_number`, `fqhc_medicare_billing_number`, `congressional_district_code`, `longitude` (X), `latitude` (Y).
3. **`dim_operator`** *(Tổ hợp hồ sơ vận hành – Junk/Conformed Dimension, ~20–30 tổ hợp)*
   - **PK:** `operator_key` (`SERIAL`)
   - **Thuộc tính:** `operator_id`, `operator_desc`, `operating_schedule_id`, `operational_schedule_desc`, `operating_calendar_key`, `operating_calendar_desc`.
   - *Lý do:* Gộp 3 cặp thuộc tính vận hành/lịch hoạt động có cardinality thấp (mỗi cặp chỉ 3 giá trị) giúp tránh phình to `dim_site` và dùng chung cho cả `fact_service_area` và `fact_operational_efficiency`.
4. **`dim_region`** *(2.297 quận + 1 bản ghi `Unknown`)*
   - **PK:** `region_key` (`SERIAL`)
   - **Natural Key:** `state_county_fips` (`VARCHAR(10)`, UNIQUE)
   - **Thuộc tính:** `state_fips_code`, `state_name`, `state_abbr`, `complete_county_name`, `county_equivalent_name`, `county_desc`, `hhs_region_code`, `hhs_region_name`, `border_100km_indicator`, `border_county_indicator`.
5. **`dim_calendar`** *(Dải ngày từ 1966-01-01 đến 2025-12-31 + 1 bản ghi `Unknown`)*
   - **PK:** `date_key` (`INTEGER`, định dạng `YYYYMMDD`, `-1` cho `Unknown`)
   - **Thuộc tính:** `full_date`, `year`, `quarter`, `month`, `month_name`, `day`, `day_of_week`, `decade`.

### 5.2. Các bảng Fact (3 bảng)

1. **`fact_service_area`**
   - **Grain:** 1 dòng / 1 cơ sở y tế (`site_key`) tại ngày snapshot (`04/17/2025`).
   - **FK:** `site_key`, `health_center_key`, `region_key`, `operator_key`, `snapshot_date_key`.
   - **Measures:** `site_count` (= 1), `is_border_100km` (0/1), `is_border_county` (0/1), `has_valid_coordinates` (0/1).
2. **`fact_operational_efficiency`**
   - **Grain:** 1 dòng / 1 cơ sở y tế (`site_key`) phản ánh năng lực giờ hoạt động.
   - **FK:** `site_key`, `health_center_key`, `operator_key`, `region_key`.
   - **Measures:** `operating_hours_per_week` (`NUMERIC(6,2)`, nullable), `has_operating_hours` (0/1), `is_zero_hours` (0/1), `site_count` (= 1).
3. **`fact_expansion`**
   - **Grain:** 1 dòng / 1 sự kiện bổ sung cơ sở vào phạm vi HRSA (`site_key` theo `added_date_key`).
   - **FK:** `site_key`, `health_center_key`, `region_key`, `added_date_key`.
   - **Measures:** `sites_added_count` (= 1).

> [!IMPORTANT]
> **Lưu ý kiến trúc để xác nhận trước Giai đoạn 2:**
> Vì `fact_service_area` và `fact_operational_efficiency` có cùng grain (`1 dòng / site_key`), về mặt tối ưu thuần túy có thể gộp thành 1 bảng Fact. Tuy nhiên, giữ tách 3 bảng Fact theo chủ đề nghiệp vụ (**Service Area / Accessibility**, **Operational Efficiency**, **Historical Expansion**) giúp minh họa rõ ràng mô hình **Fact Constellation** với các Dimension dùng chung (`dim_health_center`, `dim_region`, `dim_operator`, `dim_site`).
