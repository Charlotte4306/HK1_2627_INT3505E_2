# B10 Lab 1 — CI/CD cho Flask trên Ubuntu

Khi push thay đổi của Lab 1 lên `main`, GitHub Actions chạy pytest, build image Python 3.12 với Gunicorn chạy non-root, rồi publish lên GHCR với tag commit SHA. Job deploy kết nối SSH và truyền digest của image cho VM.

Workflow nằm ở [gốc repo](../../.github/workflows/b10-lab1-ci.yml). Các lệnh test và build chỉ dùng thư mục `B10/Lab1`.

## Thử trên máy local

Chạy từ PowerShell trong `B10/Lab1`:

```powershell
python -m pip install -r requirements.txt pytest
python -m pytest -q
docker build -t b10-lab1:local .
docker run --rm -p 127.0.0.1:8000:8000 b10-lab1:local
```

Mở terminal khác và chạy `curl.exe -i http://127.0.0.1:8000/healthz`. Kết quả là HTTP 200 và `{"status":"ok"}`.

## Chuẩn bị VM và GitHub

1. Dùng VM Ubuntu x86-64 có Docker, Bash, `curl` và `flock`. SSH trên cổng 22 phải truy cập được từ GitHub Actions. Tài khoản deploy cần chạy được Docker và ghi được vào `/opt/api`. Trên VM, tạo thư mục bằng `sudo install -d -o "$(id -un)" /opt/api` khi đăng nhập bằng tài khoản deploy.
2. Từ `B10/Lab1`, upload script bằng `scp deploy.sh YOUR_USER@YOUR_HOST:/opt/api/deploy.sh`. Thay hai giá trị mẫu bằng thông tin VM. Workflow gọi bản script đã cài trên VM, vì vậy upload lại nếu sửa script.
3. Tạo environment `production` trong repo GitHub. Thêm secrets `PROD_HOST` (tên máy hoặc IP), `PROD_USER` (tài khoản deploy), `SSH_KEY` (khóa riêng dành cho CI) và `SSH_KNOWN_HOSTS` (dòng known_hosts chứa host key đã xác minh từ VM). Cài khóa công khai tương ứng vào `authorized_keys` của tài khoản deploy.
4. Nếu package GHCR là private, đăng nhập GHCR trên VM bằng chính tài khoản deploy. Với personal access token (classic) có quyền `read:packages` và quyền đọc package, dùng `docker login ghcr.io -u YOUR_GITHUB_USERNAME` rồi nhập token ở lời nhắc mật khẩu. Job publish dùng `GITHUB_TOKEN` tự cấp của GitHub.
5. Commit các file Lab 1 và workflow, rồi push lên `main`. Trong tab Actions, xem ba job `test → publish → deploy`.

Trên VM, kiểm tra bằng `curl -i http://127.0.0.1:8000/healthz` hoặc dùng SSH tunnel `ssh -L 8000:127.0.0.1:8000 YOUR_USER@YOUR_HOST` rồi gọi cùng URL từ máy bạn.

Script pull image mới trước khi dừng container cũ. Nó giữ container cũ trong lúc chờ `/healthz` trả đúng HTTP 200. Nếu bản mới không đạt, script khởi động lại container cũ nếu có và báo thất bại cho GitHub Actions. Lần triển khai đầu tiên chỉ có thể dọn container lỗi. Vì hai bản dùng cùng cổng, có thể có gián đoạn ngắn khi đổi phiên bản.

## Thử trực tiếp trên VPS với image local

Khi chưa publish lên GHCR, chép thư mục Lab 1 sang VPS và chạy từ chính thư mục đó:

```bash
docker build --iidfile /tmp/b10-lab1-image.id .
bash deploy.sh --local-image "$(cat /tmp/b10-lab1-image.id)"
curl -i http://127.0.0.1:8000/healthz
```

Chế độ này dùng Docker image ID có sẵn trên VPS. Khi chạy từ GitHub Actions, script vẫn nhận tham chiếu GHCR có digest.
