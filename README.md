# ET4230 – Đề tài 03: Mô phỏng CSMA/CD và Binary Exponential Backoff

## Cấu trúc thư mục
- src/: Mã nguồn lõi DES, kênh truyền, CSMA/CD, BEB, Pure/Slotted ALOHA
- configs/: Các tệp JSON cấu hình 04 kịch bản thí nghiệm
- tests/: Kịch bản kiểm thử xác minh (Test 1 tất định, Test 2 ALOHA)
- results/: Dữ liệu thô CSV sau khi chạy >= 5 seeds
- plots/: Biểu đồ xuất từ script
- demo/: Video trình diễn và log minh chứng
- report/: Báo cáo PDF và slide bảo vệ

## Cài đặt môi trường
Yêu cầu: Python 3.10+. Chạy các lệnh sau để tạo môi trường ảo và cài thư viện:

    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

(Trên Windows PowerShell, thay dòng kích hoạt bằng: .venv\Scripts\Activate.ps1)

## Chạy nhanh (Dùng khi bảo vệ)
(Cập nhật lệnh chạy demo < 10 giây sau khi hoàn thiện src/)
