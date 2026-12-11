"""Phiên nhân viên và các thao tác giới hạn theo vai trò, chi nhánh."""
import hashlib
import math
import re
import secrets
import time

from du_lieu import DEFAULTS, ROLES, password_hash, password_matches
from nghiep_vu import bat_buoc, ghi, mot
from quan_ly import chi_tiet, chu, dien_thoai, gio, ma, ngay, rows

TABS = {
    "NVLT":[("hotline","Kiểm tra phòng"),("orders","Đơn đặt"),("requests","Thêm giờ"),
            ("clients","Khách hàng"),("support","Hỗ trợ"),("ledger","Giao dịch")],
    "NVDD":[("cleaning","Phòng được giao")],
    "QLDP":[("orders","Đơn đặt"),("requests","Đổi, hủy và thêm giờ"),("ledger","Đối soát")],
    "QLCN":[("orders","Đơn đặt"),("rooms","Phòng và giá"),("cleaning","Dọn phòng"),
            ("staff","Nhân sự"),("support","Hỗ trợ"),("report","Báo cáo")],
}
ACTIONS = {
    "hotline_booking":{"NVLT"}, "decision":{"QLDP","NVLT"}, "checkin":{"QLCN","QLDP"},
    "checkout":{"QLCN","QLDP"}, "payment_staff":{"QLDP","NVLT"}, "assign":{"QLCN"},
    "start_clean":{"NVDD"}, "done":{"NVDD"}, "damage":{"NVDD"}, "room_status":{"QLCN"},
    "staff_status":{"QLCN"}, "shift":{"QLCN"}, "support_status":{"NVLT","QLCN"},
    "support_assign":{"QLCN"}, "report":{"QLCN"}, "profile":{"NVLT"}, "room_edit":{"QLCN"},
    "rate_edit":{"QLCN"}, "rate_schedule":{"QLCN"}, "branch_edit":{"QLCN"}, "score":{"QLCN"},
    "staff_edit":{"QLCN"}, "resolve_reset":{"QLCN"}, "ledger_note":{"QLDP","NVLT"},
}
SESSION_SECONDS = 8*60*60


class AuthenticationError(Exception):
    pass


class AccessDenied(Exception):
    pass


def public_employee(nv):
    return {k:nv[k] for k in ("MaNV","MaChiNhanh","MaVaiTro","HoTenNV","TenVaiTro")}


def list_employees(db, branch):
    return rows(db,"""SELECT MaNV,HoTenNV,TenVaiTro FROM NhanVien JOIN VaiTro USING(MaVaiTro)
              JOIN ChiNhanh USING(MaChiNhanh) WHERE MaChiNhanh=? AND TrangThaiLamViec='DANG_LAM'
              AND TrangThai=1 ORDER BY HoTenNV""",branch)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def who(db, token):
    if not token:
        return None
    return mot(db,"""SELECT n.MaNV,n.MaChiNhanh,n.MaVaiTro,n.HoTenNV,v.TenVaiTro
                    FROM Phien p JOIN NhanVien n USING(MaNV) JOIN VaiTro v USING(MaVaiTro)
                    JOIN ChiNhanh cn ON cn.MaChiNhanh=n.MaChiNhanh
                    WHERE p.TokenHash=? AND p.HetHan>? AND n.TrangThaiLamViec='DANG_LAM'
                    AND cn.TrangThai=1""",token_hash(token),int(time.time()))


def login(db,d):
    branch = chu(d,"branch",30,can=True)
    employee = chu(d,"employee",40,can=True)
    password = chu(d,"password",128,can=True)
    nv = mot(db,"""SELECT n.*,v.TenVaiTro FROM NhanVien n JOIN VaiTro v USING(MaVaiTro)
                  JOIN ChiNhanh cn ON cn.MaChiNhanh=n.MaChiNhanh
                  WHERE MaNV=? AND n.MaChiNhanh=? AND n.TrangThaiLamViec='DANG_LAM' AND cn.TrangThai=1""",
             employee,branch)
    if not nv or not password_matches(password,nv["MatKhauHash"]):
        raise AuthenticationError("Chi nhánh, nhân viên hoặc mật khẩu chưa đúng.")
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with ghi(db):
        db.execute("DELETE FROM Phien WHERE HetHan<=?",(now,))
        db.execute("INSERT INTO Phien VALUES (?,?,?)",(token_hash(token),employee,now+SESSION_SECONDS))
    return public_employee(nv), token


def logout(db, token):
    if token:
        db.execute("DELETE FROM Phien WHERE TokenHash=?",(token_hash(token),))


def forgot(db,d):
    branch = chu(d,"branch",30,can=True)
    employee = chu(d,"employee",40,can=True)
    bat_buoc(any(n["MaNV"]==employee for n in list_employees(db,branch)),
             "Chọn nhân viên đang làm việc tại chi nhánh.")
    db.execute("INSERT OR IGNORE INTO KhoiPhuc VALUES (?,?)",(employee,gio(db)))
    return {"message":"Đã gửi yêu cầu đặt lại mật khẩu đến quản lý chi nhánh."}


def reset_password(db,uid):
    nv = mot(db,"SELECT MaVaiTro FROM NhanVien WHERE MaNV=?",uid)
    bat_buoc(nv,"Không tìm thấy nhân viên.")
    with ghi(db):
        db.execute("UPDATE NhanVien SET MatKhauHash=? WHERE MaNV=?",(password_hash(DEFAULTS[nv[0]]),uid))
        db.execute("DELETE FROM Phien WHERE MaNV=?",(uid,))
        db.execute("DELETE FROM KhoiPhuc WHERE MaNV=?",(uid,))


def staff_dashboard(db,nv,tab):
    role, branch, uid = nv["MaVaiTro"],nv["MaChiNhanh"],nv["MaNV"]
    base = {"employee":public_employee(nv),"tabs":TABS[role],"clock":gio(db)}
    result = {**base,"branch":dict(mot(db,"SELECT * FROM ChiNhanh WHERE MaChiNhanh=?",branch))}
    score = mot(db,"SELECT Diem,Thuong FROM HieuSuat WHERE MaNV=?",uid)
    if role=="NVLT":
        result["score"] = dict(score) if score else {"Diem":None,"Thuong":0}
    if not tab:
        tab = TABS[role][0][0]
    if tab not in [t[0] for t in TABS[role]]:
        raise AccessDenied("Tài khoản không được mở mục này.")
    result["tab"] = tab
    if tab in ("orders","requests","ledger"):
        ids = rows(db,"SELECT MaDatPhong FROM DatPhong WHERE MaChiNhanh=? ORDER BY NgayDat DESC,rowid DESC",branch)
        result["bookings"] = [chi_tiet(db,item["MaDatPhong"]) for item in ids]
    if tab=="rooms":
        result["rooms"] = rows(db,"""SELECT p.*,l.TenLoaiPhong,
            (SELECT GiaThue FROM KhungGioGia WHERE MaPhong=p.MaPhong AND MaKhungGio=p.MaPhong||'GIO') AS GiaGio,
            (SELECT GiaThue FROM KhungGioGia WHERE MaPhong=p.MaPhong AND MaKhungGio=p.MaPhong||'DEM') AS GiaDem
            FROM Phong p JOIN LoaiPhong l USING(MaLoaiPhong) WHERE MaChiNhanh=? ORDER BY SoPhong""",branch)
        result["rates"] = rows(db,"""SELECT k.*,p.TenPhong FROM KhungGioGia k
            JOIN Phong p USING(MaPhong) WHERE k.TheoLich=1 AND p.MaChiNhanh=? ORDER BY k.TuNgay DESC""",branch)
    if tab=="cleaning":
        assignee = uid if role=="NVDD" else None
        result["cleaning"] = rows(db,"""SELECT p.MaPC,p.MaPhong,p.TuNgay,p.DenNgay,p.TinhTrangHuHai,
              p.MaNV_ThucHien,p.TrangThaiDonDep,r.TenPhong,n.HoTenNV
              FROM PhanCongDonDep p JOIN Phong r USING(MaPhong)
              LEFT JOIN NhanVien n ON n.MaNV=p.MaNV_ThucHien WHERE p.MaChiNhanh=?
              AND (? IS NULL OR p.MaNV_ThucHien=?) ORDER BY p.TuNgay DESC""",branch,assignee,assignee)
        if role=="QLCN":
            result["workers"] = rows(db,"""SELECT MaNV,HoTenNV FROM NhanVien WHERE MaChiNhanh=?
                AND MaVaiTro='NVDD' AND TrangThaiLamViec='DANG_LAM' ORDER BY HoTenNV""",branch)
    if tab=="support":
        result["support"] = rows(db,"""SELECT h.*, k.HoTen, n.HoTenNV,
              coalesce(h.SoDienThoai,k.SoDienThoai) AS LienHe
              FROM YeuCauHoTro h LEFT JOIN DatPhong d USING(MaDatPhong)
              LEFT JOIN NguoiDat k USING(MaDatPhong) LEFT JOIN ChiNhanhHoTro m USING(MaHoTro)
              LEFT JOIN NhanVien n ON n.MaNV=h.MaNV
              WHERE coalesce(d.MaChiNhanh,m.MaChiNhanh)=? ORDER BY h.ThoiGianGui DESC""",branch)
        if role=="QLCN":
            result["reception"] = rows(db,"""SELECT MaNV,HoTenNV FROM NhanVien WHERE MaChiNhanh=?
              AND MaVaiTro='NVLT' AND TrangThaiLamViec='DANG_LAM' ORDER BY HoTenNV""",branch)
    if tab=="staff":
        result["staff"] = rows(db,"""SELECT MaNV,HoTenNV,TenDangNhap,SoDienThoai,MaVaiTro,TenVaiTro,
              TrangThaiLamViec,Diem,coalesce(Thuong,0) AS Thuong,NgayGui
              FROM NhanVien JOIN VaiTro USING(MaVaiTro) LEFT JOIN HieuSuat USING(MaNV)
              LEFT JOIN KhoiPhuc USING(MaNV) WHERE MaChiNhanh=? ORDER BY HoTenNV""",branch)
        result["shifts"] = rows(db,"""SELECT c.*,n.HoTenNV FROM CaLamViec c JOIN NhanVien n USING(MaNV)
              WHERE n.MaChiNhanh=? AND c.DenNgay>=? ORDER BY c.TuNgay""",branch,base["clock"])
        result["roles"] = ROLES
    if tab=="clients":
        result["clients"] = rows(db,"""SELECT k.MaKH,k.HoTen,k.SoDienThoai,k.Email,
              count(DISTINCT d.MaDatPhong) AS SoDon FROM KhachHang k
              LEFT JOIN DatPhong d ON d.MaKH=k.MaKH AND d.MaChiNhanh=?
              LEFT JOIN KhachTaiChiNhanh kc ON kc.MaKH=k.MaKH AND kc.MaChiNhanh=?
              WHERE d.MaDatPhong IS NOT NULL OR kc.MaKH IS NOT NULL
              GROUP BY k.MaKH ORDER BY k.HoTen""",branch,branch)
    return result


def scoped(db, table, column, key, nv):
    # table và column lấy từ các hằng nội bộ tại nơi gọi.
    item = mot(db,f"SELECT * FROM {table} WHERE {column}=? AND MaChiNhanh=?",key,nv["MaChiNhanh"])
    if not item:
        raise AccessDenied("Bản ghi không thuộc chi nhánh của bạn.")
    return item


def staff_edit(db,d,nv):
    uid = chu(d,"id",40)
    target = scoped(db,"NhanVien","MaNV",uid,nv) if uid else None
    name = chu(d,"name",100,can=True)
    username = chu(d,"username",40,can=True)
    phone = dien_thoai(d) if d.get("phone") else None
    role = d.get("role")
    bat_buoc(role in ROLES and re.fullmatch(r"[A-Za-z0-9._-]+",username),"Tên đăng nhập hoặc vai trò chưa hợp lệ.")
    if target:
        bat_buoc(target["MaVaiTro"]==role or uid!=nv["MaNV"],"Tài khoản đang đăng nhập cần giữ vai trò quản lý.")
        bat_buoc(not mot(db,"""SELECT 1 FROM PhanCongDonDep WHERE MaNV_ThucHien=?
                    AND TrangThaiDonDep IN ('DA_PHAN_CONG','DANG_DON')""",uid) or role=="NVDD",
                 "Hãy xử lý các phiếu dọn đang mở trước khi đổi vai trò.")
        db.execute("""UPDATE NhanVien SET HoTenNV=?,TenDangNhap=?,SoDienThoai=?,MaVaiTro=?
                      WHERE MaNV=?""",(name,username,phone,role,uid))
        if target["MaVaiTro"]!=role:
            reset_password(db,uid)
    else:
        db.execute("""INSERT INTO NhanVien(MaNV,MaChiNhanh,MaVaiTro,HoTenNV,SoDienThoai,TenDangNhap,MatKhauHash)
                      VALUES (?,?,?,?,?,?,?)""",
                   (ma("NV-"),nv["MaChiNhanh"],role,name,phone,username,password_hash(DEFAULTS[role])))


def profile(db,d,nv):
    uid = chu(d,"id",40)
    cn = nv["MaChiNhanh"]
    name,phone = chu(d,"name",100,can=True),dien_thoai(d)
    email = chu(d,"email",254) or None
    if email:
        bat_buoc(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email),"Email hồ sơ chưa hợp lệ.")
    if uid:
        allowed = mot(db,"""SELECT 1 FROM DatPhong WHERE MaChiNhanh=? AND MaKH=?
                    UNION ALL SELECT 1 FROM KhachTaiChiNhanh WHERE MaChiNhanh=? AND MaKH=?""",cn,uid,cn,uid)
        bat_buoc(allowed,"Hồ sơ không thuộc chi nhánh.")
        db.execute("UPDATE KhachHang SET HoTen=?,SoDienThoai=?,Email=? WHERE MaKH=?",(name,phone,email,uid))
    else:
        uid = ma("KH-")
        db.execute("INSERT INTO KhachHang(MaKH,HoTen,SoDienThoai,Email) VALUES (?,?,?,?)",(uid,name,phone,email))
        db.execute("INSERT INTO KhachTaiChiNhanh VALUES (?,?)",(uid,cn))


def ledger_note(db,d,nv):
    id = chu(d,"id",40,can=True)
    scoped(db,"ThanhToan","MaGiaoDich",id,nv)
    note = chu(d,"note",500,can=True)
    db.execute("""UPDATE ThanhToan SET GhiChuDoiSoat=coalesce(GhiChuDoiSoat || char(10),'') || ?
                  WHERE MaGiaoDich=?""",(f"{nv['HoTenNV']} · {gio(db)} · {note}",id))


def rate_schedule(db,d,nv,rate_id):
    room = chu(d,"room",30,can=True)
    scoped(db,"Phong","MaPhong",room,nv)
    tu,den = ngay(d.get("start")),ngay(d.get("end"))
    unit = d.get("unit")
    price = chu(d,"price",9,can=True)
    more = chu(d,"extra",9,can=True)
    title = chu(d,"label",70,can=True)
    now = gio(db)
    bat_buoc(now<den and tu<den and unit in ("GIO","DEM") and
             re.fullmatch(r"[0-9]+",price) and re.fullmatch(r"[0-9]+",more) and int(price)>0,
             "Nhập thời gian hiệu lực hợp lệ và đơn giá lớn hơn 0.")
    old = mot(db,"SELECT * FROM KhungGioGia WHERE TheoLich=1 AND MaKhungGio=?",rate_id)
    if rate_id:
        bat_buoc(old and old["MaPhong"]==room,"Khung giá không thuộc phòng đã chọn.")
    conflict = mot(db,"""SELECT 1 FROM KhungGioGia WHERE TheoLich=1 AND MaPhong=? AND DonViGia=? AND MaKhungGio<>? AND TuNgay<? AND ?<DenNgay""",
        room,unit,rate_id,den,tu)
    bat_buoc(not conflict,"Khung giá này trùng với một khung đang áp dụng cho cùng phòng và đơn vị thuê.")
    if old:
        db.execute("""UPDATE KhungGioGia SET TenKhungGio=?,TuNgay=?,DenNgay=?,DonViGia=?,
                      GiaThue=?,DonGiaGio=?,ThoiGianCapNhat=? WHERE MaKhungGio=?""",
                   (title,tu,den,unit,int(price),int(more),now,rate_id))
    else:
        rate_id = ma("KG-")
        db.execute("INSERT INTO KhungGioGia VALUES (?,?,?,?,?,?,?,?,?,1)",
                   (rate_id,room,title,tu,den,unit,int(price),int(more),now))


def staff_update(db,d,nv):
    action = d["action"]
    cn = nv["MaChiNhanh"]
    uid = chu(d,"id",40)
    with ghi(db):
        if action=="staff_edit":
            staff_edit(db,d,nv)
        elif action=="profile":
            profile(db,d,nv)
        elif action=="resolve_reset":
            scoped(db,"NhanVien","MaNV",uid,nv)
            bat_buoc(mot(db,"SELECT 1 FROM KhoiPhuc WHERE MaNV=?",uid),"Tài khoản chưa yêu cầu khôi phục.")
            reset_password(db,uid)
        elif action=="score":
            scoped(db,"NhanVien","MaNV",uid,nv)
            try:
                score = float(d.get("score",""))
                bonus = int(d.get("bonus",""))
            except (ValueError,TypeError):
                bat_buoc(False,"Điểm và tiền thưởng cần là số.")
            bat_buoc(math.isfinite(score) and 0<=score<=10 and 0<=bonus<=100_000_000,
                     "Điểm từ 0 đến 10. Thưởng từ 0 đến 100.000.000 đồng.")
            db.execute("INSERT OR REPLACE INTO HieuSuat VALUES (?,?,?)",(uid,score,bonus))
        elif action=="branch_edit":
            hotline = dien_thoai({"phone":d.get("hotline")})
            address = chu(d,"address",200,can=True)
            db.execute("UPDATE ChiNhanh SET Hotline=?,DiaChi=? WHERE MaChiNhanh=?",(hotline,address,cn))
        elif action=="room_edit":
            scoped(db,"Phong","MaPhong",uid,nv)
            db.execute("UPDATE Phong SET TenPhong=?,MoTa=? WHERE MaPhong=?",
                       (chu(d,"name",70,can=True),chu(d,"note",500),uid))
        elif action=="rate_edit":
            scoped(db,"Phong","MaPhong",uid,nv)
            hour = chu(d,"hour",9,can=True)
            night = chu(d,"night",9,can=True)
            bat_buoc(all(re.fullmatch(r"[0-9]+",price) and int(price)>0 for price in (hour,night)),
                     "Nhập đơn giá theo giờ và theo đêm lớn hơn 0.")
            hour, night = int(hour), int(night)
            db.execute("""UPDATE KhungGioGia SET GiaThue=CASE DonViGia WHEN 'GIO' THEN ? ELSE ? END,
                       DonGiaGio=?,ThoiGianCapNhat=? WHERE MaPhong=?
                       AND TheoLich=0""",(hour,night,hour,gio(db),uid))
        elif action=="rate_schedule":
            rate_schedule(db,d,nv,uid)
        elif action=="support_assign":
            target = scoped(db,"NhanVien","MaNV",chu(d,"assignee",40,can=True),nv)
            eligible = mot(db,"""SELECT 1 FROM YeuCauHoTro h LEFT JOIN ChiNhanhHoTro m USING(MaHoTro)
                 LEFT JOIN DatPhong d USING(MaDatPhong) WHERE h.MaHoTro=? AND
                 coalesce(d.MaChiNhanh,m.MaChiNhanh)=? AND h.TrangThai IN ('MOI_GUI','DANG_XU_LY')""",uid,cn)
            bat_buoc(eligible and target["MaVaiTro"]=="NVLT" and target["TrangThaiLamViec"]=="DANG_LAM",
                     "Chọn lễ tân đang làm và phiếu hỗ trợ còn mở.")
            db.execute("UPDATE YeuCauHoTro SET MaNV=? WHERE MaHoTro=?",(target["MaNV"],uid))
        elif action=="ledger_note":
            ledger_note(db,d,nv)
        else:
            raise AccessDenied("Thao tác không được hỗ trợ trong mục này.")
    return {"message":"Đã lưu cập nhật."}


def require_action(db,action,d,nv):
    if not nv:
        raise AuthenticationError("Vui lòng đăng nhập để tiếp tục.")
    role = nv["MaVaiTro"]
    if role not in ACTIONS.get(action,set()):
        raise AccessDenied("Tài khoản không có quyền thực hiện thao tác này.")
    if action=="decision" and role=="NVLT":
        scoped(db,"ThueThemGio","MaTTG",d.get("id"),nv)
