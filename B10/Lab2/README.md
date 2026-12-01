# B10 Lab 2 — Bốn lớp bảo vệ Flask API

`app_v0.py` là bản ban đầu. `app_secure.py` ghép secrets từ environment, HTTPS/security headers, rate-limit Redis và xác thực JWT. Endpoint giữ ID mô phỏng 42 theo slide; `DATABASE_URL` được đọc từ environment để chuẩn bị kết nối DB.

## Chạy trên PowerShell

Từ thư mục `B10/Lab2`, dùng môi trường Python đã kích hoạt. Docker cần đang chạy để bật Redis local:

```powershell
python -m pip install -r requirements.txt
docker run -d --name b10-lab2-redis -p 127.0.0.1:6379:6379 redis:7-alpine
$env:JWT_SECRET = python -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = "sqlite:///items.db"
$env:RATELIMIT_STORAGE_URI = "redis://127.0.0.1:6379/0"
$token = python -c "import os,time,jwt; print(jwt.encode({'sub':'student','exp':int(time.time())+3600},os.environ['JWT_SECRET'],algorithm='HS256'))"
$expired = python -c "import os,time,jwt; print(jwt.encode({'sub':'expired-student','exp':int(time.time())-60},os.environ['JWT_SECRET'],algorithm='HS256'))"
Write-Output $token
Write-Output $expired
python -m flask --app app_secure run --host 127.0.0.1 --port 5005 --cert adhoc
```

Giữ server chạy. Token được tạo phục vụ kiểm thử local bằng cùng secret của server. Không lưu secret hoặc token thật vào repo.

## Kiểm tra bằng curl

Mở terminal PowerShell thứ hai. Sao chép giá trị `$token` và `$expired` từ terminal đầu bằng cách in chúng trước khi bật server, rồi gán lại vào terminal thứ hai:

```powershell
$token = "TOKEN_HOP_LE_TU_TERMINAL_DAU"
$expired = "TOKEN_HET_HAN_TU_TERMINAL_DAU"
curl.exe -k -i -X POST https://127.0.0.1:5005/items
curl.exe -k -i -X POST https://127.0.0.1:5005/items -H "Authorization: Bearer invalid"
curl.exe -k -i -X POST https://127.0.0.1:5005/items -H "Authorization: Bearer $expired"
'{"name":"book"}' | curl.exe -k -i -X POST https://127.0.0.1:5005/items -H "Authorization: Bearer $token" -H "Content-Type: application/json" --data-binary '@-'
1..10 | ForEach-Object { '{"name":"book"}' | curl.exe -k -s -o NUL -w "%{http_code}\n" -X POST https://127.0.0.1:5005/items -H "Authorization: Bearer $token" -H "Content-Type: application/json" --data-binary '@-' }
```

Ba lệnh đầu trả 401. Request hợp lệ trả 201, body có `id` và `name`. Sau tổng 10 request trong một phút cùng `sub`, request tiếp theo trả 429. Request bị từ chối hoặc JSON sai cũng tính vào hạn mức. Chờ hết cửa sổ một phút khi muốn thử lại.

Token hợp lệ được giới hạn theo `sub` đã kiểm tra chữ ký, thuật toán HS256 và các claim bắt buộc `sub`, `exp`. Token thiếu/sai/hết hạn dùng IP làm key và bị JWT decorator từ chối. Tên item phải là chuỗi dài 1–64 ký tự, sai trả 400.

Response HTTPS có HSTS, CSP `default-src 'none'` và `X-Content-Type-Options: nosniff`. `-k` dùng với chứng chỉ tự ký trong bài thực hành local. Khi triển khai, dùng chứng chỉ HTTPS hợp lệ. Debug được tắt.
