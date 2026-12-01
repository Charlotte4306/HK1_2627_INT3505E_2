# B10 Lab 3 — RED metrics

Flask xuất request count và histogram duration tại `/metrics`. Prometheus scrape mỗi 10 giây, nạp rule từ `rules/alert.yml`. Grafana tự nạp datasource và dashboard gồm Rate, Error và Duration p95. Redis exporter cung cấp metrics Redis theo cấu hình trong slide.

## Chạy bằng Docker Compose

Mở Docker Desktop, đợi engine hoạt động. Từ PowerShell ở `B10/Lab3`:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(24))"
Write-Output $env:GRAFANA_ADMIN_PASSWORD
docker compose up -d --build
curl.exe -i http://127.0.0.1:8003/health
curl.exe -i -X POST http://127.0.0.1:8003/orders
curl.exe http://127.0.0.1:8003/metrics
1..120 | ForEach-Object { curl.exe -s -o NUL -X POST http://127.0.0.1:8003/orders; Start-Sleep -Seconds 1 }
```

POST trả `201` với `{"id":42}`. GET /health trả `200` và `ok`. Trong metrics có `flask_http_request_total` cùng `flask_http_request_duration_seconds_bucket`, `_sum`, `_count`.

- Prometheus tại http://127.0.0.1:9093 — mở Targets, kiểm tra `flask-api` và `redis` UP. Thử `up{job="flask-api"}`, kết quả phải bằng 1.
- Grafana tại http://127.0.0.1:3003 — đăng nhập `admin` và mật khẩu vừa in. Mở dashboard `flask-api RED`. Cần ít nhất hai lần scrape và có request để các truy vấn rate có dữ liệu.
- Kiểm tra cấu hình bằng `docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml` và `docker compose exec prometheus promtool check rules /etc/prometheus/rules/alert.yml`.

Error % tính request HTTP 5xx trên tổng request. Ứng dụng mẫu không cố ý tạo lỗi nên error thường là 0%. Thời gian histogram và p95 dùng đơn vị giây. Rule `ApiP95High` pending khi p95 > 1 giây, chỉ firing sau khi điều kiện duy trì 5 phút. Endpoint mẫu nhanh có thể để alert ở trạng thái inactive. Xem Alerts trong Prometheus; muốn gửi thông báo ra ngoài cần cấu hình thêm Alertmanager.

## Các điểm theo yêu cầu slide

- Histogram có bucket tại 1 giây phù hợp ngưỡng alert. Nhãn dùng endpoint cố định, không đưa user ID hoặc URL động vào metric. `/health` và `/metrics` được loại khỏi HTTP metrics để probe/scrape không làm sai RED.
- Cổng Flask, Prometheus và Grafana chỉ bind loopback của máy chạy Docker. Redis và exporter chỉ có cổng nội bộ Docker. Trên VPS, dùng SSH tunnel để xem dashboard. Giữ cấu hình bind này để giới hạn truy cập `/metrics`.
- Gunicorn chạy đúng **1 worker**, phù hợp registry hiện tại. Nếu tăng worker, phải cấu hình exporter multiprocess, thư mục `PROMETHEUS_MULTIPROC_DIR` và lifecycle hook Gunicorn trước khi tăng. Không tăng workers trực tiếp với cấu hình này.
- Các image giám sát dùng tag `latest` cho bài thực hành. Khi cần tái lập môi trường lâu dài, chốt version/digest đã chạy đạt.

Tắt bộ lab bằng `docker compose down`.
