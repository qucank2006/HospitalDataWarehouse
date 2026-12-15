# Báo cáo Triển khai Dashboard Power BI – `Healthcare_DW_Analytics.pbip`

## 1. Tổng quan & Kiểm toán Dữ liệu (Pre-Implementation Audit)

Trước khi thiết kế và triển khai 6 trang Dashboard trong [Healthcare_DW_Analytics.pbip](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.pbip), toàn bộ Semantic Model (TMDL) và cơ sở dữ liệu PostgreSQL (`healthcare_dw`, schema `dw`) đã được kiểm toán trực tiếp:

### 1.1. Quy mô & Grain của các bảng
| Bảng (`dw`) | Số dòng | Grain / Ghi chú |
|---|---:|---|
| `dim_calendar` | 21,916 | 1 dòng / ngày (1966–2025 + khóa `-1` cho Unknown) |
| `dim_health_center` | 1,521 | 1,520 Health Center thực tế + 1 dòng Unknown (`-1`) |
| `dim_operator_type` | 4 | 3 loại Operator thực tế + 1 dòng Unknown (`-1`) |
| `dim_region` | 2,298 | Theo `state_county_fips` (59 State/Territory, 11 HHS Region gồm `Unknown`) |
| `dim_site` | 18,408 | 18,407 Site thực tế + 1 dòng Unknown (`-1`) |
| `fact_site_snapshot` | 18,407 | 1 dòng / `site_key` tại ngày snapshot `20250417` (`SUM(site_count) = 18,407`) |
| `fact_expansion` | 18,407 | 1 dòng / `site_key` theo `added_date_key` (`SUM(sites_added_count) = 18,407`) |

### 1.2. Các phát hiện quan trọng về Relationship & Dữ liệu
1. **Quan hệ không hoạt động (`isActive: false`)**: Trong [relationships.tmdl](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.SemanticModel/definition/relationships.tmdl), quan hệ `'dw fact_site_snapshot'[site_key]` → `'dw dim_site'[site_key]` đang ở trạng thái `isActive: false` (do tránh vòng lặp với `fact_expansion` → `dim_site`). Toàn bộ các measure trên `fact_site_snapshot` đã được cập nhật dùng `USERELATIONSHIP('dw fact_site_snapshot'[site_key], 'dw dim_site'[site_key])` để các bộ lọc/trục từ `dim_site` (`location_type_desc`, `operational_schedule_desc`, `operating_calendar_desc`, `latitude`, `longitude`) hoạt động chính xác.
2. **Sửa lỗi định dạng Measure có sẵn**: Measure `Sites Added` trước đây có `formatString: 0.00%;-0.00%;0.00%` (sai kiểu phần trăm) và `Measure` trống trong `dw dim_calendar.tmdl` đã được dọn dẹp và chuẩn hóa về `#,##0`.
3. **Sai khác Border 100km giữa Fact và Dim**:
   - Ở mức **Site** (`fact_site_snapshot[is_border_100km]`): **554** site nằm trong hành lang 100km, **17,853** site nằm ngoài.
   - Ở mức **County** (`dim_region[border_100km_indicator]`): `Y` = **524** site, `N` = **17,854** site, `Unknown` = **29** site. Nguyên nhân là một số County cắt ngang ranh giới 100km nhưng `dim_region` chỉ lưu một giá trị đại diện cho mỗi `state_county_fips` (khiến 40 site có `is_border_100km = 1` nằm trong county gắn nhãn `N`, và 10 site có `is_border_100km = 0` nằm trong county gắn nhãn `Y`).
4. **Dữ liệu thiếu ngày trong `fact_expansion`**: Có **1** site mang khóa ngày Unknown (`year = -1`, `decade = -1`). Các biểu đồ xu hướng thời gian (Page 5, Page 6) và KPI `First Addition Year` đã lọc `year >= 1966` để không làm méo trục X.

### 1.3. Backup trước khi chỉnh sửa
- Report definition gốc: [Healthcare_DW_Analytics_backup.zip](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics_backup.zip)
- Semantic Model gốc: [Healthcare_DW_Analytics_SemanticModel_backup.zip](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics_SemanticModel_backup.zip)

---

## 2. Hệ thống Thiết kế & Điều hướng (Design System & Navigation)

- **Canvas**: Widescreen 16:9 (`1920 × 1080`, `FitToPage`), nền trang `#F5F7FA`, nền visual `#FFFFFF`, viền `#E2E8F0` bo góc `8px`.
- **Theme tùy chỉnh**: [HealthcareBITheme.json](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.Report/StaticResources/RegisteredResources/HealthcareBITheme.json) đăng ký trong [report.json](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.Report/definition/report.json) với bảng màu `#17365D`, `#2878B5`, `#16A6A1`, `#55B8A9`, `#263445`, `#718096` và font `Segoe UI`.
- **Điều hướng**: Sử dụng `pageNavigator` trên header của cả 6 trang, liên kết tự động theo `pageOrder` trong [pages.json](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.Report/definition/pages/pages.json).

---

## 3. Chi tiết 6 Trang đã Triển khai

### Page 1 – Tổng quan cơ sở y tế (`f4dfa85e3a989fc6b4b3`)
- **KPI Cards (4)**: `Total Sites` (**18,407**), `Total Health Centers` (**1,520**), `Avg Operating Hours` (**39.04**), `Border 100km Sites` (**554**).
- **Visuals (4)**:
  1. Donut Chart: Tỷ trọng theo `health_center_type` (FQHC: 17,618 | Look-Alike: 789).
  2. Clustered Column Chart: Phân bổ theo `location_type_desc` (Permanent: 14,887 | Seasonal: 2,243 | Mobile Van: 1,277).
  3. Clustered Bar Chart: Phân bổ theo `operator_desc` (Health Center/Applicant: 18,050 | Subrecipient: 209 | Contractor: 148).
  4. Clustered Bar Chart (bổ sung): Phân bổ theo `location_setting_desc`.
- **Slicers (4)**: `health_center_type`, `location_type_desc`, `operator_desc`, `state_name`.

### Page 2 – Hiệu suất vận hành (`af209ae2de164562cc83`)
- **KPI Cards (4)**: `Avg Operating Hours` (**39.04**), `Sites With Hours` (**17,664**), `Sites Missing Hours` (**743**), `Sites With Zero Hours` (**5**).
- **Visuals (4)**:
  1. Clustered Bar Chart: Phân bổ theo `operational_schedule_desc` (Unknown: **12,493 / 67.87%**, Full-Time: 5,097 / 27.69%, Part-Time: 817 / 4.44%).
  2. Donut Chart: Phân bổ theo `operating_calendar_desc` (Unknown: **12,437 / 67.57%**, Year-Round: 5,593 / 30.39%, Seasonal: 377 / 2.05%).
  3. Clustered Column Chart: `Avg Operating Hours` theo `operator_desc` (Subrecipient: 39.96 | Contractor: 39.86 | Health Center/Applicant: 39.02).
  4. Clustered Column Chart: `Avg Operating Hours` theo `health_center_type` (Look-Alike: 41.07 | FQHC: 38.95).
- **Slicers (4)**: `health_center_type`, `operator_desc`, `operational_schedule_desc`, `operating_calendar_desc`.
- **Data Annotation**: Ghi rõ tỷ lệ `Unknown` chính xác của từng cột (67.87% và 67.57%), không gộp `Unknown`, không chuyển `NULL` thành 0, không suy diễn năng suất lao động/điều trị.

### Page 3 – Phân bố địa lý (`cfc6a570863246382ccd`)
- **KPI Cards (4)**: `Sites With Valid Coordinates` (**18,391**), `Number of States` (**59**), `Number of HHS Regions` (**11**), `Number of Counties` (**2,298**).
- **Visuals (4)**:
  1. Map: `latitude`, `longitude`, màu theo `health_center_type` (lọc bỏ 16 site thiếu tọa độ ở mức visual, không loại khỏi KPI).
  2. Clustered Bar Chart: Ranking Site theo `state_name`.
  3. Clustered Bar Chart: Top 10 States (California: 2,872; New York: 882; Texas: 823; Florida: 808; North Carolina: 744; Kentucky: 669; Ohio: 599; Illinois: 533; West Virginia: 516; Louisiana: 485).
  4. Clustered Bar Chart: Phân bổ theo `hhs_region_name` (Region 4 dẫn đầu: 3,783; Unknown: 29).
- **Slicers (4)**: `state_name`, `hhs_region_name`, `health_center_type`, `operator_desc`.

### Page 4 – Khả năng tiếp cận – Vùng biên giới (`b4d9e8a1c2f345678904`)
- **KPI Cards (4)**: `Border 100km Sites` (**554**), `Border County Sites` (**598**), `Non-Border 100km Sites` (**17,853**), `Non-Border County Sites` (**17,780** — loại trừ 29 site `Unknown`).
- **Visuals (4)**:
  1. Clustered Column Chart: So sánh `Border 100km Sites` vs `Non-Border 100km Sites`.
  2. Clustered Column Chart: So sánh `Border County Sites` vs `Non-Border County Sites`.
  3. Donut Chart: Tỷ lệ theo `border_100km_indicator` (`N`: 17,854 | `Y`: 524 | `Unknown`: 29).
  4. Clustered Bar Chart: Số lượng Site theo `state_name` và `border_county_indicator`.
- **Slicers (4)**: `state_name`, `border_100km_indicator`, `border_county_indicator`, `health_center_type`.
- **Data Annotation**: Phân biệt rõ 2 tiêu chí giao nhau (524 site đạt cả hai, 74 site thuộc Border County nhưng ngoài 100km), không cộng 554 + 598, giữ nguyên nhóm `Unknown` (29 site).

### Page 5 – Xu hướng mở rộng mạng lưới (`c5e0f9b2d3a456789005`)
- **KPI Cards (4)**: `Sites Added` (**18,407**), `First Addition Year` (**1966**), `Latest Addition Year` (**2025**), `Peak Expansion Year` (**2023** — 1,620 sites).
- **Visuals (3)**:
  1. Clustered Column Chart: `Sites Added` theo `dim_calendar[year]` (1966–2025).
  2. Line Chart: `Cumulative Sites Added` theo `dim_calendar[year]` (1966–2025).
  3. Clustered Column Chart: `Sites Added` theo `dim_calendar[decade]` (1960–2020).
- **Slicers (4)**: `decade`, `health_center_type`, `state_name`, `hhs_region_name`.
- **Data Annotation**: Xác nhận giai đoạn **2015–2024** chiếm **11,898 / 18,407 site (64.64%)**, đồng thời nhấn mạnh đây là ngày thêm vào Scope (`Site Added to Scope`), không phải ngày khai trương thực tế.

### Page 6 – Phân tích đa chiều tổng hợp (`d6f1a0c3e4b567890006`)
- **Slicers đa chiều (9)**: `health_center_type`, `location_type_desc`, `operator_desc`, `state_name`, `hhs_region_name`, `year`, `operational_schedule_desc`, `operating_calendar_desc`, `border_100km_indicator`.
- **KPI Cards (3)**: `Total Sites`, `Total Health Centers`, `Avg Operating Hours`.
- **Visuals (3)**:
  1. Matrix (`pivotTable`): Rows `health_center_type` → `operator_desc` (hỗ trợ Drill Down/Up), Columns `hhs_region_name`, Values: `Total Sites`, `Avg Operating Hours`, `Sites With Hours`, `Border 100km Sites`.
  2. Clustered Bar Chart: `Total Sites` theo `state_name`.
  3. Line Chart: `Sites Added` theo `year` (1966–2025).

---

## 4. Danh sách Measures đã sử dụng

- Trong [dw dim_calendar.tmdl](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.SemanticModel/definition/tables/dw%20dim_calendar.tmdl): `Total Sites`, `Total Health Centers`, `Avg Operating Hours`, `Sites With Hours`, `Total Sites Display`, `Total Health Centers Display`.
- Trong [dw fact_site_snapshot.tmdl](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.SemanticModel/definition/tables/dw%20fact_site_snapshot.tmdl): `Sites Added`, `Border 100km Sites`, `Sites Missing Hours`, `Sites With Zero Hours`, `Sites With Valid Coordinates`, `Number of States`, `Number of HHS Regions`, `Number of Counties`, `Non-Border 100km Sites`, `Border County Sites`, `Non-Border County Sites`.
- Trong [dw fact_expansion.tmdl](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.SemanticModel/definition/tables/dw%20fact_expansion.tmdl): `Cumulative Sites Added`, `First Addition Year`, `Latest Addition Year`, `Peak Expansion Year`, `Sites Added 2015-2024`.

---

## 5. Các trường chưa thể biểu diễn & Lưu ý còn tồn tại

1. **Chỉ số không có trong dataset**: Không có dữ liệu về năng suất lao động, số lượt khám bệnh nhân, hay hiệu suất điều trị; mọi phân tích Page 2 chỉ phản ánh giờ hoạt động công bố.
2. **Tương tác Slicer `Year` trên Page 6**: `dim_calendar` nối với `fact_site_snapshot` qua `snapshot_date_key` (cố định `20250417`) và nối với `fact_expansion` qua `added_date_key`. Nếu người dùng chọn một năm khác `2025` trên slicer `Year`, các measure của `fact_site_snapshot` sẽ trả về trống (Blank) theo đúng quan hệ dữ liệu hiện tại.
3. **Kiểm thử trên Power BI Desktop**: Đã kiểm tra toàn bộ cấu trúc JSON/TMDL, tham chiếu trường dữ liệu và chống chồng lấn visual bằng script (`89 visuals` trên `6 trang`, `0 lỗi`). Do môi trường CLI hiện tại không có `PBIDesktop.exe` tại đường dẫn mặc định, cần mở trực tiếp [Healthcare_DW_Analytics.pbip](file:///f:/HospitalDataWarehouse/reports/Healthcare_DW_Analytics.pbip) bằng Power BI Desktop để kiểm tra hiển thị trực quan cuối cùng.
