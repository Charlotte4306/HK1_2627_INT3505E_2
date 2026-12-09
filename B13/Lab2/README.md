# B13 Lab 2 — Đóng gói Flask API thành pip-installable SDK

SDK gọi API Lab1 qua `pricing()` và `usage()`, trả dict có type hint. Có Bearer key, timeout, `APIError`; retry 429/5xx tối đa 3 lần thử (chờ 1, 2 giây), không retry các lỗi 4xx khác.

## Chạy thử

Bật API tại `B13/Lab1`:

```powershell
python -m flask --app app run --port 5013
```

Mở terminal khác tại `B13/Lab2`:

```powershell
python -m pip install ".[dev]"
python examples/quickstart.py
python -m pytest -v
```

SDK cài cục bộ, chưa xuất bản lên PyPI. Ví dụ dùng key `sk_test_demo`; Lab1 chưa xác thực key phía server. Tạo wheel bằng `python -m build`, file nằm trong `dist/`.

## Kết quả thực hành

**1. Gọi API bằng SDK:** bảng giá đủ 3 tier, version `2026-08-31`; phí c1/free = 0 USD, c2/free = 1 USD, c3/pro = 1,5 USD, c3/ent = 0 USD. Tier sai được xử lý thành `APIError`: `400 http_error invalid tier`.

![Gọi pricing và usage bằng SDK](evidence/01-sdk-quickstart.png)

**2. Kiểm thử tự động:** **20 passed in 0.30s**, bao gồm retry 429/500/503, không retry các lỗi 4xx khác, hết lượt thử và xử lý lỗi. Các tình huống retry dùng response giả lập.

![Kết quả 20 test SDK đều pass](evidence/02-pytest.png)
