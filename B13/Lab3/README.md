# B13 Lab 3 — Middleware analytics

`before_request` bắt đầu đo giờ; `after_request` lưu customer, endpoint, status, latency (ms) và thời điểm UTC vào SQLite qua SQLAlchemy. Metrics trả lượt gọi hôm nay (UTC), số customer phân biệt trong 30 ngày và độ trễ trung bình hôm nay. Không ghi request health/admin; khách thiếu `X-Customer-Id` được ghi `anon` và không tính MAU.

## Chạy thử

Tại `B13/Lab3`:

```powershell
python -m pip install -r requirements.txt
python -m flask --app app run --port 5014
```

## Kiểm thử bằng Postman

Base URL: `http://127.0.0.1:5014`. Thực hiện đúng thứ tự với DB mới:

| Bước | Method và path | Header / Body | Kết quả |
|---|---|---|---|
| 1 | GET `/api/v1/admin/metrics` | Body none | calls=0, MAU=0, latency=0 |
| 2 | GET `/api/v1/items` | `X-Customer-Id: c1`, Body none | 200 |
| 3 | POST `/api/v1/items` | `X-Customer-Id: c2`, Body raw JSON `{"name":"book"}` | 201 |
| 4 | POST `/api/v1/items` | `X-Customer-Id: c1`, Body raw JSON `{}` | 400 |
| 5 | GET `/api/v1/admin/metrics` | Body none | today_calls=3, api_mau_30d=2, avg_latency_ms_today >= 0 |
| 6 | GET `/health`, rồi GET metrics lại | Body none | 200; số calls/MAU không tăng |



DB mặc định ở `instance/analytics.db`, giữ dữ liệu khi restart. Muốn chạy lại từ DB mới để chụp ảnh: dừng server bằng Ctrl+C rồi chạy:

```powershell
$env:ANALYTICS_DATABASE_URL = "sqlite:///instance/demo-$(Get-Date -Format yyyyMMdd-HHmmss).db"
python -m flask --app app run --port 5014
```

Kiểm tra tự động: `python -m pytest -v tests/`.

## Kết quả thực hành

Đã ghi nhận **3 lượt gọi, 2 khách hàng hoạt động (MAU)** và latency trung bình **0,232 ms**. Gọi health/metrics không làm tăng bộ đếm. Các ảnh minh họa gồm bước gọi API và kết quả metrics sau khi bổ sung customer ID.

<table>
  <tr>
    <td width="33%" valign="top">
      <a href="evidence/01-initial-metrics.png"><img src="evidence/01-initial-metrics.png" width="100%" alt="Metrics ban đầu bằng 0"></a>
      <p><strong>1. Ban đầu:</strong> calls, MAU và latency đều bằng 0.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/02-get-items.png"><img src="evidence/02-get-items.png" width="100%" alt="GET items trả HTTP 200"></a>
      <p><strong>2. GET items:</strong> HTTP 200, trả danh sách mẫu và ghi một event.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/03-create-item.png"><img src="evidence/03-create-item.png" width="100%" alt="POST item hợp lệ trả HTTP 201"></a>
      <p><strong>3. POST hợp lệ:</strong> tên book, trả HTTP 201.</p>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <a href="evidence/04-invalid-item.png"><img src="evidence/04-invalid-item.png" width="100%" alt="POST thiếu name trả HTTP 400"></a>
      <p><strong>4. POST sai:</strong> body rỗng trả HTTP 400, invalid name; request lỗi vẫn được đếm.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/05-metrics.png"><img src="evidence/05-metrics.png" width="100%" alt="Metrics có 3 calls, MAU 2 và latency 0,232 ms"></a>
      <p><strong>5. Thống kê:</strong> 3 calls, 2 MAU, latency trung bình 0,232 ms.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/06-health.png"><img src="evidence/06-health.png" width="100%" alt="Health trả HTTP 200 và status ok"></a>
      <p><strong>6. Health:</strong> HTTP 200, status ok.</p>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <a href="evidence/07-metrics-after-health.png"><img src="evidence/07-metrics-after-health.png" width="100%" alt="Metrics sau health giữ nguyên 3 calls và 2 MAU"></a>
      <p><strong>7. Sau health:</strong> giữ nguyên 3 calls, 2 MAU và latency, xác nhận health/admin không được ghi event.</p>
    </td>
    <td width="33%"></td>
    <td width="33%"></td>
  </tr>
</table>
