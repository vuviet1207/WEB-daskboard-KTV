# Flask dashboard đọc JSONL theo tháng

## Cấu trúc thư mục mẫu

```text
flask_month_dashboard/
├─ app.py
├─ requirements.txt
├─ templates/
│  ├─ base.html
│  ├─ index.html
│  └─ month.html
├─ static/
│  └─ style.css
└─ data/
   ├─ jsonl/
   │  ├─ 2026-01.jsonl
   │  └─ 2026-02.jsonl
   └─ images/
      ├─ baotpt_20260112-145026_6d1cf1db.jpg
      ├─ baotpt_20260209-184256_c7260558.jpg
      └─ ...
```

## Chạy nhanh

```bash
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# hoặc .venv\Scripts\activate trên Windows
pip install -r requirements.txt
python app.py
```

Mở trình duyệt tại:

```text
http://127.0.0.1:5000
```

## Nếu dữ liệu nằm ở thư mục khác

Có thể truyền biến môi trường:

```bash
export JSONL_DIR=/duong_dan/toi/jsonl
export IMAGE_DIR=/duong_dan/toi/images
python app.py
```

Windows PowerShell:

```powershell
$env:JSONL_DIR = "D:\data\jsonl"
$env:IMAGE_DIR = "D:\data\images"
python app.py
```

## Logic nối ảnh với JSONL

- Dashboard đọc file JSONL theo tên `YYYY-MM.jsonl`.
- Mỗi tháng lấy dữ liệu trong file tương ứng, ví dụ `2026-02.jsonl`.
- Khi mở chi tiết tháng, app sẽ quét toàn bộ thư mục ảnh và lọc ảnh theo tháng từ tên file, ví dụ:
  - `baotpt_20260209-184256_c7260558.jpg` -> tháng `2026-02`
- Ảnh được ghép với dòng JSONL bằng:
  - `image_id` trong JSONL
  - so với tên file ảnh thực tế
  - cả hai đều được bỏ phần đuôi mở rộng (`.jpg`, `.png`, ...)

Ví dụ:

- JSONL: `baotpt_20260209-184256_c7260558.jpg`
- Ảnh thật: `baotpt_20260209-184256_c7260558`

=> vẫn ghép đúng.

## Những gì đang hiển thị

### Trang chủ
- Tổng số bản ghi
- Tổng pass / fail
- Danh sách các tháng
- Thống kê pass / fail theo từng tiêu chí
- Thống kê từng tiêu chí của từng tháng

### Trang chi tiết tháng
- Tổng pass / fail của tháng
- Thống kê từng tiêu chí trong tháng
- Gallery ảnh của tháng
- Email phía trên mỗi ảnh
- Trạng thái pass/fail của ảnh
- Các badge tiêu chí như `helmet`, `shirt`, `glove`, ...
- Số bản ghi không tìm thấy ảnh tương ứng

## Gợi ý cải tiến sau

- thêm bộ lọc theo email
- thêm tìm kiếm theo ngày
- thêm biểu đồ cột pass/fail
- thêm phân trang nếu ảnh quá nhiều
