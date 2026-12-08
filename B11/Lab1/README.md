# B11 Lab 1 — Webhook thanh toán

Thực hành gồm sender gửi sự kiện, receiver merchant xác thực và chống xử lý trùng. Demo dùng sự kiện `payment.paid`, mô phỏng lần gửi đầu trả HTTP 500, sender retry cùng event ID và receiver ghi nhận thanh toán đúng một lần.

## Thiết kế

- `event.json` chứa sự kiện `payment.paid` và thông tin thanh toán; event ID giữ nguyên khi gửi lại.
- Sender retry tối đa 4 lần khi gặp lỗi tạm thời, dùng backoff và jitter.
- Receiver kiểm tra chữ ký HMAC-SHA256 và timestamp trong ±300 giây bằng secret chung.
- SQLite lưu event ID và nghiệp vụ trong cùng transaction. Sự kiện trùng trả `200 duplicate`, không cộng thêm doanh thu.

## Chạy thử 

Mở hai terminal PowerShell tại `B11/Lab1`, dùng cùng môi trường Python và nhập cùng một secret.

Terminal 1:

```powershell
python -m pip install -r requirements.txt
$env:WEBHOOK_SECRET = Read-Host "Nhap secret chung cho sender va receiver"
$env:WEBHOOK_DB = "instance/demo-$(Get-Date -Format yyyyMMdd-HHmmss).db"
$env:DEMO_FAIL_FIRST = "1"
python receiver.py
```

Terminal 2 — nhập lại đúng secret đã dùng ở terminal 1:

```powershell
$env:WEBHOOK_SECRET = Read-Host "Nhap cung secret nhu receiver"
python sender.py
python sender.py
curl.exe http://127.0.0.1:5011/demo/status
```

Lần chạy sender đầu thấy **500 → retry → 200 processed**; lần chạy thứ hai nhận **200 duplicate**. Status cuối có 3 lần nhận, 1 lần xử lý và doanh thu 150.000 VND. Có thể dùng Postman gửi cùng payload và ký HMAC trong Pre-request Script để kiểm tra như các ảnh bên dưới.

## Kết quả thực hành

Thực hành bằng Postman trong VS Code, environment `B11 Local`, receiver chạy tại `http://127.0.0.1:5011`. Các lần gửi dùng cùng sự kiện `evt_payment_paid_001`, thanh toán `pay_001`, số tiền 150.000 VND. Trong bộ ảnh này, người thực hành bấm Send để gửi lại request sau lỗi và kiểm tra nhận trùng. Luồng tự động retry được triển khai riêng trong `sender.py`.

| Tình huống | Kết quả quan sát |
|---|---|
| Lần gửi 1 | HTTP 500, log receiver ghi simulated failure và attempt=1 |
| Lần gửi 2 | HTTP 200, status processed, log attempt=2 và business_count=1 |
| Lần gửi 3 | HTTP 200, status duplicate, log attempt=3 skipped |
| Kiểm tra trạng thái | delivery_attempts=3, business_count=1, revenue_vnd=150000 |

### 1. Lần gửi đầu gặp lỗi giả lập

POST `/webhooks/payments` lần đầu trả HTTP 500 với `error: simulated receiver failure` và `event_id: evt_payment_paid_001`. Log receiver ghi `simulated failure` và `attempt=1`, xác nhận lỗi giả lập xảy ra trước khi ghi nhận thanh toán.

![Lần gửi đầu trả HTTP 500 với simulated receiver failure, log attempt=1](evidence/01-first-delivery-500.png)

### 2. Gửi lại cùng sự kiện và xử lý thành công

Giữ nguyên event ID và payload, gửi lại request nhận HTTP 200 với `status: processed`. Log receiver ghi `attempt=2` và `business_count=1`.

![Gửi lại nhận HTTP 200 với status processed](evidence/02-processed.png)

### 3. Bỏ qua sự kiện đã xử lý

Gửi thêm một lần cùng sự kiện nhận HTTP 200 với `status: duplicate`. Log ghi `attempt=3 skipped`, thể hiện receiver nhận ra event ID đã được lưu và bỏ qua thao tác ghi nhận thanh toán.

![Sự kiện trùng trả status duplicate và log skipped](evidence/03-duplicate.png)

### 4. Đối chiếu số lần nhận và tác động nghiệp vụ

GET `/demo/status` trả HTTP 200. Sự kiện có `delivery_attempts: 3` nhưng `business_count: 1`; `revenue_vnd: 150000` tương ứng một lần thanh toán. Kết quả cho thấy việc gửi lại cùng event ID không cộng doanh thu thêm lần nữa.

![Trạng thái tổng hợp ba lần nhận và một lần xử lý nghiệp vụ](evidence/04-status.png)

`/demo/status` là endpoint quan sát local. Receiver bind 127.0.0.1. File DB nằm trong `instance/` đã được gitignore.
