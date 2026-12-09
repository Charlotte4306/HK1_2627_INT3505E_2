# B13 Lab 1 — Pricing và Usage

API trả bảng giá 3 tier với version `2026-08-31` theo slide. Mỗi lần thay đổi giá cần tăng `VERSION`. Pricing có `Cache-Control: public, max-age=60`; usage có `Cache-Control: no-store`. Cả hai trả header `X-Pricing-Version` và trường `v` trong JSON.

| Tier | Quota | USD / 1.000 lượt vượt quota |
|---|---:|---:|
| free | 10.000 | 0,50 |
| pro | 1.000.000 | 0,30 |
| ent | Không giới hạn | 0,10 |

Theo công thức trong slide, ent có quota null nên số lượt tính phí vượt quota và cost_usd đều bằng 0. Hai tier còn lại tính `max(0, calls - quota) / 1000 × rate`, làm tròn 4 chữ số thập phân.

## Khởi động API

PowerShell tại `B13/Lab1`, với môi trường Python đã kích hoạt:

```powershell
python -m pip install -r requirements.txt
python -m flask --app app run --port 5013
```

Giữ terminal chạy, sau đó mở Postman để kiểm thử.

## Kiểm thử bằng Postman

Tạo collection `B13 Lab1`, thêm các request sau với method **GET**, Body chọn **none**, rồi bấm **Send**.

| Request | URL | Kết quả mong đợi |
|---|---|---|
| Bảng giá | `http://127.0.0.1:5013/api/v1/pricing` | 200, đủ free/pro/ent, v=2026-08-31 |
| Free trong quota | `http://127.0.0.1:5013/api/v1/usage/c1?tier=free` | 200, calls=5000, cost_usd=0 |
| Free vượt quota | `http://127.0.0.1:5013/api/v1/usage/c2?tier=free` | 200, calls=12000, cost_usd=1 |
| Pro vượt quota | `http://127.0.0.1:5013/api/v1/usage/c3?tier=pro` | 200, calls=1005000, cost_usd=1.5 |
| Enterprise | `http://127.0.0.1:5013/api/v1/usage/c3?tier=ent` | 200, cost_usd=0 |
| Tier sai | `http://127.0.0.1:5013/api/v1/usage/c1?tier=invalid` | 400, error=invalid tier |

Trong **Headers của response**, kiểm tra `X-Pricing-Version: 2026-08-31`. Request pricing có `Cache-Control: public, max-age=60`; các request usage, kể cả tier sai, có `Cache-Control: no-store`.

## Ba pytest case theo đề

Đề yêu cầu thêm 3 pytest case kiểm tra pricing, version và usage. Mở terminal khác tại `B13/Lab1` để chạy:

```powershell
python -m pytest -v tests/
```

## Kết quả thực hành

Kiểm thử API tại `http://127.0.0.1:5013` bằng Postman. Các ảnh dưới đây thể hiện HTTP status và JSON trả về; bấm vào ảnh để xem rõ.

<table>
  <tr>
    <td width="33%" valign="top">
      <a href="evidence/01-pricing.png"><img src="evidence/01-pricing.png" width="100%" alt="Bảng giá trả HTTP 200 với ba tier"></a>
      <p><strong>1. Bảng giá:</strong> HTTP 200, đủ free/pro/ent và version <code>2026-08-31</code>.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/02-free-within-quota.png"><img src="evidence/02-free-within-quota.png" width="100%" alt="c1 gói free trong quota có phí bằng 0"></a>
      <p><strong>2. Free trong quota:</strong> c1 có 5.000 lượt, dưới quota 10.000 nên phí bằng 0 USD; HTTP 200.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/03-free-over-quota.png"><img src="evidence/03-free-over-quota.png" width="100%" alt="c2 gói free vượt quota có phí 1 USD"></a>
      <p><strong>3. Free vượt quota:</strong> c2 có 12.000 lượt. Phí = (12.000 − 10.000) / 1.000 × 0,50 = 1 USD; HTTP 200.</p>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <a href="evidence/04-pro-over-quota.png"><img src="evidence/04-pro-over-quota.png" width="100%" alt="c3 gói pro vượt quota có phí 1,5 USD"></a>
      <p><strong>4. Pro vượt quota:</strong> c3 có 1.005.000 lượt. Phí = (1.005.000 − 1.000.000) / 1.000 × 0,30 = 1,5 USD; HTTP 200.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/05-enterprise.png"><img src="evidence/05-enterprise.png" width="100%" alt="c3 gói enterprise có phí vượt quota bằng 0"></a>
      <p><strong>5. Enterprise:</strong> c3 có 1.005.000 lượt, quota không giới hạn nên phí vượt quota bằng 0 USD theo công thức của slide; HTTP 200.</p>
    </td>
    <td width="33%" valign="top">
      <a href="evidence/06-invalid-tier.png"><img src="evidence/06-invalid-tier.png" width="100%" alt="Tier không hợp lệ trả HTTP 400 và invalid tier"></a>
      <p><strong>6. Tier không hợp lệ:</strong> <code>tier=invalid</code> trả HTTP 400 và JSON <code>{"error":"invalid tier"}</code>.</p>
    </td>
  </tr>
</table>

### Kết quả pytest

Ba case `test_pricing_200`, `test_version_match`, `test_free_zero` đều **PASSED**. Kết quả trong ảnh: **3 passed, 1 warning in 0.16s**. Cảnh báo liên quan đến việc tạo cache của pytest, không làm test thất bại. Các test còn kiểm tra header version và chính sách cache.

<a href="evidence/07-pytest.png"><img src="evidence/07-pytest.png" width="100%" alt="Kết quả pytest: 3 passed, 1 warning in 0.16s"></a>
