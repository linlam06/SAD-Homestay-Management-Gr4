# TH Homestay

Website đặt phòng của Nhóm 4 môn Phân tích thiết kế hệ thống. Chạy trên Python 3.11+ và SQLite có sẵn theo Python. JavaScript, ảnh và font đều nằm trong repo.

## Mở website

Trên Windows, mở **Mo_Website.bat** trong thư mục mã nguồn. Có thể chạy bằng Terminal trong VS Code.

```powershell
py -3 chay_web.py
```

Trên macOS hoặc Linux, chạy `python3 chay_web.py`. Website mở ở [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Giữ cửa sổ chạy Python mở. Nếu cổng đang được dùng, thêm `--port 8001` vào lệnh.

Cơ sở dữ liệu được tạo khi khởi động lần đầu tại `data/TH_Homestay.sqlite`. Các lượt đặt, cấu hình giá và phân công của mỗi máy được giữ lại giữa các lần chạy. Nhóm cập nhật chung mã nguồn qua Git, còn mỗi máy có dữ liệu chạy riêng.

## Cập nhật từ GitHub

Sau khi nhánh `linhbrand` có trên GitHub, thành viên tải lần đầu bằng lệnh sau.

```powershell
git clone --branch linhbrand https://github.com/linlam06/SAD-Homestay-Management-Gr4.git
cd SAD-Homestay-Management-Gr4
py -3 chay_web.py
```

Nếu đã clone repo trước đó, lấy nhánh về và chuyển nhánh.

```powershell
git fetch origin
git switch --track origin/linhbrand
```

Từ lần sau, khi máy đã có nhánh cục bộ, dùng `git switch linhbrand` rồi `git pull --ff-only origin linhbrand`. Đóng rồi mở lại website để nạp code cập nhật.

## Vào hệ thống

| Vai trò | Đăng nhập | Có thể thao tác |
| --- | --- | --- |
| Khách | Đi thẳng vào trang tìm phòng | Chọn chi nhánh và giờ, xem 8 ảnh mỗi phòng, giữ phòng 5 phút, thanh toán, tra cứu, yêu cầu đổi/hủy/thêm giờ, in hóa đơn và đánh giá |
| Lễ tân | Chọn tên có vai trò **Lễ tân**, mật khẩu `1111` | Kiểm tra phòng, lên đơn hotline, quản lý hồ sơ, hỗ trợ, xem điểm và thưởng |
| Nhân viên dọn dẹp | Chọn tên có vai trò **Nhân viên dọn dẹp**, mật khẩu `2222` | Xem phiếu được giao, bắt đầu, hoàn thành hoặc báo hư hại |
| Quản lý đặt phòng | Chọn tên có vai trò **Quản lý đặt phòng**, mật khẩu `1111` | Quản lý đơn, xác nhận nhận/trả phòng, xử lý đổi/hủy/thêm giờ và đối soát |
| Quản lý chi nhánh | Chọn tên có vai trò **Quản lý chi nhánh**, mật khẩu `1111` | Cập nhật phòng, giá, tài khoản, điểm và thưởng, giao việc dọn phòng, xem báo cáo |

Nhân viên vào mục **Nhân viên** và chọn chi nhánh trước. Ba chi nhánh đang mở có sẵn mỗi vai trò một tài khoản. Muốn thử ngay tại CN1, chọn Minh Anh (Lễ tân), Thanh Mai (Dọn dẹp), Gia Huy (Quản lý đặt phòng) hoặc Ngọc Hà (Quản lý chi nhánh). Tên nhân sự, ảnh, mô tả và giá phòng là dữ liệu khởi tạo của đồ án.

Chức năng **Quên mật khẩu** tạo yêu cầu trong mục **Nhân sự** của Quản lý chi nhánh. Quản lý xử lý tại đó. Chủ máy có thể khôi phục tài khoản Quản lý chi nhánh bằng `py -3 chay_web.py --reset-password CN01-QLCN` (thay mã chi nhánh tương ứng).

## Gửi email thật bằng Gmail

Gmail khách nhập ở bước đặt phòng là **địa chỉ nhận**. Website gửi từ hộp thư của TH Homestay qua SMTP. Thư gồm mã đơn, phòng, chi nhánh, địa chỉ, giờ nhận và trả phòng. Bật xác minh hai bước cho Gmail gửi, rồi tạo mật khẩu ứng dụng. [Hướng dẫn của Google](https://support.google.com/accounts/answer/185833?hl=vi)

1. Tạo tệp `.env` bằng cách sao chép `.env.example`. Trên PowerShell dùng `Copy-Item .env.example .env`.
2. Đặt `TH_SMTP_USER` và `TH_SMTP_FROM` thành Gmail gửi của nhóm. Điền mật khẩu ứng dụng vào `TH_SMTP_PASSWORD` trên máy chạy.
3. Khởi động lại website, đặt một phòng bằng Gmail của mình rồi xác nhận giao dịch. Kiểm tra trạng thái thư ở trang thanh toán hoặc tra cứu.

`.env` được Git bỏ qua. Khi chưa thiết lập SMTP, đơn vẫn được lưu và email ở trạng thái chờ. Khi có cấu hình và kết nối tới dịch vụ gửi, chương trình xử lý thư trong hàng đợi. Giao dịch thanh toán của đồ án chạy chế độ thử nghiệm, số tiền thu thực tế bằng 0. CCCD trên web là dữ liệu mô phỏng gồm 12 chữ số và hệ thống lưu bốn số cuối.

## Kiểm tra trên máy nhóm

```powershell
py -3 -m unittest discover -s tests -v
```

Bộ kiểm tra dùng cơ sở dữ liệu riêng, chạy API qua HTTP và kiểm tra email với máy nhận SMTP cục bộ.
