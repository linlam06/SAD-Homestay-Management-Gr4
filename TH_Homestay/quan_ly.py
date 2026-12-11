"""Nghiệp vụ đặt phòng, chăm sóc khách hàng và vận hành chi nhánh."""
from datetime import datetime, timedelta, timezone
import re
import time
from uuid import uuid4

from nghiep_vu import (
    bat_buoc, bao_gia, co_quyen, duyet_them_gio, ghi, hoan_tat_don, khung_gia,
    mot, nhan_phan_hoi, nhan_phong, phan_cong_don, so_tien_thue, tao_don,
    tao_thu_dat_phong, thu_lai_them_gio, tra_phong, trang_thai_khung, xu_ly_doi_huy,
)

HOAT_DONG = ("CHO_DUYET", "DA_DUYET", "CHO_GIAO_DICH", "CAN_DOI_SOAT")


def khoi_tao(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS ChiNhanhHoTro (MaHoTro TEXT PRIMARY KEY REFERENCES YeuCauHoTro,
            MaChiNhanh TEXT NOT NULL REFERENCES ChiNhanh);
        CREATE TABLE IF NOT EXISTS NhatKyYeuCau (Id INTEGER PRIMARY KEY, MaThamChieu TEXT NOT NULL,
            Nhom TEXT NOT NULL, TrangThai TEXT NOT NULL, Moc TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS GhiDuyetDoiHuy AFTER UPDATE OF TrangThaiYeuCau ON YeuCauDoiHuy
        WHEN NEW.TrangThaiYeuCau<>OLD.TrangThaiYeuCau
        BEGIN
            INSERT INTO NhatKyYeuCau(MaThamChieu,Nhom,TrangThai,Moc)
            VALUES (NEW.MaYeuCau,NEW.LoaiYeuCau,NEW.TrangThaiYeuCau,NEW.ThoiGianCapNhat);
        END;
        CREATE TRIGGER IF NOT EXISTS GhiDuyetThemGio AFTER UPDATE OF TrangThaiYeuCau ON ThueThemGio
        WHEN NEW.TrangThaiYeuCau<>OLD.TrangThaiYeuCau
        BEGIN
            INSERT INTO NhatKyYeuCau(MaThamChieu,Nhom,TrangThai,Moc)
            VALUES (NEW.MaTTG,'THEM_GIO',NEW.TrangThaiYeuCau,NEW.ThoiGianCapNhat);
        END;
    """)


def rows(db, sql, *args):
    return [dict(r) for r in db.execute(sql, args)]


def ma(tien_to):
    return tien_to + uuid4().hex[:14].upper()


def ngay(gia_tri):
    bat_buoc(isinstance(gia_tri, str), "Vui lòng nhập ngày và giờ.")
    try:
        gia_tri = datetime.fromisoformat(gia_tri)
    except ValueError:
        bat_buoc(False, "Ngày hoặc giờ không hợp lệ.")
    bat_buoc(gia_tri.tzinfo is None and gia_tri.microsecond == 0, "Nhập giờ Việt Nam tới phút hoặc giây.")
    return gia_tri.isoformat(sep=" ", timespec="seconds")


def cong_phut(moc, phut):
    return ngay((datetime.fromisoformat(moc) + timedelta(minutes=phut)).isoformat())


def chu(d, key, gioi_han, *, can=False):
    v = d.get(key, "")
    bat_buoc(isinstance(v, str) and len(v.strip()) <= gioi_han and (v.strip() or not can),
             "Vui lòng kiểm tra nội dung đã nhập.")
    return v.strip()


def so_nguyen(d, key, nho, lon):
    v = str(d.get(key, ""))
    bat_buoc(v.isascii() and v.isdecimal() and len(v) <= 4 and nho <= int(v) <= lon,
             "Vui lòng kiểm tra giá trị số đã nhập.")
    return int(v)


def dien_thoai(d):
    v = chu(d, "phone", 20, can=True)
    bat_buoc(v.isascii() and v.isdecimal() and len(v) >= 9, "Số điện thoại cần từ 9 đến 20 chữ số.")
    return v


def gio(db):
    return datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None, microsecond=0).isoformat(sep=" ")


def khung_ke_tiep(db, room, tu, den, moc, unit):
    """Tìm cả khoảng thuê mới, có cùng thời lượng, trong vòng 48 giờ."""
    if room["TrangThaiPhong"] in ("CAN_DON","DANG_DON","BAO_TRI"):
        return None
    duration = datetime.fromisoformat(den)-datetime.fromisoformat(tu)
    limit = cong_phut(tu,48*60)
    ends = rows(db,"""SELECT DenNgay AS KetThuc FROM v_KhungPhongBiChan
        WHERE MaPhong=? AND ?<DenNgay AND DenNgay<=?
        UNION
        SELECT NgayCheckOut FROM v_LichDatPhong WHERE MaPhong=? AND ?<NgayCheckOut AND NgayCheckOut<=?
            AND (TrangThaiDatPhong<>'CHO_THANH_TOAN' OR ThoiDiemHetHanGiuCho>?)
        ORDER BY KetThuc""",room["MaPhong"],tu,limit,room["MaPhong"],tu,limit,moc)
    for item in ends:
        begin = datetime.fromisoformat(item["KetThuc"])
        if begin.second:
            begin = begin.replace(second=0)+timedelta(minutes=1)
        if begin.isoformat(sep=" ")<=moc:
            continue
        start, end = begin.isoformat(sep=" "), (begin+duration).isoformat(sep=" ")
        rate = khung_gia(db,room["MaPhong"],unit,start,end)
        if rate and trang_thai_khung(db,room["MaPhong"],start,end,moc)=="TRONG":
            return {"start":start,"end":end}
    return None


def phong(db, cn, tu, den, don_vi, loai="", guests=1):
    bat_buoc(tu < den, "Giờ trả phải sau giờ nhận phòng.")
    bat_buoc(datetime.fromisoformat(den)-datetime.fromisoformat(tu)<=timedelta(days=30),
             "Mỗi lượt tìm phòng tối đa 30 ngày.")
    bat_buoc(don_vi in ("DEM","GIO"), "Chọn đơn vị thuê theo giờ hoặc theo đêm.")
    data = rows(db, """SELECT p.*, TenChiNhanh,DiaChi,Hotline,TenLoaiPhong,SucChua,DienTich
                       FROM Phong p JOIN ChiNhanh cn USING(MaChiNhanh) JOIN LoaiPhong l USING(MaLoaiPhong)
                       WHERE cn.TrangThai=1 AND (?='' OR cn.MaChiNhanh=?) AND (?='' OR l.MaLoaiPhong=?)
                       AND l.SucChua>=? ORDER BY p.MaPhong""",cn,cn,loai,loai,guests)
    moc = gio(db)
    for r in data:
        r["KhaDung"] = trang_thai_khung(db,r["MaPhong"],tu,den,moc)
        if r["KhaDung"] == "BI_CHAN":
            block = mot(db,"""SELECT TrangThaiPhong FROM v_KhungPhongBiChan WHERE MaPhong=?
                AND TuNgay<? AND ?<DenNgay ORDER BY CASE TrangThaiPhong WHEN 'BAO_TRI' THEN 0
                 WHEN 'DANG_DON' THEN 1 ELSE 2 END LIMIT 1""",r["MaPhong"],den,tu)
            r["KhaDung"] = block[0] if block else "BI_CHAN"
        rate = khung_gia(db,r["MaPhong"],don_vi,tu,den)
        r.update({"MaKhungGio":None,"GiaThue":None,"DonViGia":don_vi,"TongTien":None})
        if rate:
            gia, so = bao_gia(db,r["MaPhong"],rate["MaKhungGio"],tu,den)
            r.update({"MaKhungGio":gia["MaKhungGio"],"GiaThue":gia["GiaThue"],
                      "TongTien":so_tien_thue(db,gia["GiaThue"],so)})
        r["ChoDat"] = r["KhaDung"] == "TRONG" and tu > moc and bool(rate)
        r["next"] = khung_ke_tiep(db,r,tu,den,moc,don_vi) if r["KhaDung"]!="TRONG" else None
        if r["ChoDat"]:
            upcoming = mot(db,"""SELECT min(NgayCheckIn) FROM v_LichDatPhong
                WHERE MaPhong=? AND ?<=NgayCheckIn AND NgayCheckIn<=?
                AND (TrangThaiDatPhong<>'CHO_THANH_TOAN' OR ThoiDiemHetHanGiuCho>?)""",
                r["MaPhong"],den,cong_phut(den,48*60),moc)
            r["nextBooking"] = upcoming[0]
        if r["KhaDung"] in ("CAN_DON","DANG_DON"):
            eta = mot(db,"""SELECT max(DenNgay) FROM PhanCongDonDep
                WHERE MaPhong=? AND TrangThaiDonDep<>'HOAN_THANH' AND TuNgay<? AND ?<DenNgay""",
                r["MaPhong"],den,moc)
            r["cleanUntil"] = eta[0]
    return data


def xac_minh(db, d):
    ma_dp = chu(d,"booking",30,can=True).upper()
    lien_he = chu(d,"contact",254,can=True)
    don = mot(db, """SELECT d.* FROM DatPhong d JOIN NguoiDat k USING(MaDatPhong)
                    WHERE MaDatPhong=? AND (SoDienThoai=? OR Email=? COLLATE NOCASE)""",
              ma_dp, lien_he, lien_he)
    bat_buoc(don, "Mã đặt phòng hoặc thông tin liên hệ chưa khớp.")
    return don


def nhan_vien(db, d):
    nv = mot(db, """SELECT * FROM NhanVien JOIN VaiTro USING(MaVaiTro) WHERE MaNV=?""", d.get("staff"))
    bat_buoc(nv and nv["TrangThaiLamViec"]=="DANG_LAM", "Tài khoản không còn hiệu lực.")
    return nv


def chi_tiet(db, ma_dp):
    don = dict(mot(db, """SELECT d.*, k.HoTen, k.SoDienThoai,k.Email,k.CuoiCCCD,k.SoKhach, DiaChi,Hotline,TenChiNhanh, s.TienPhong,
                         s.PhiThemGio,s.TongTien,s.TienDaThanhToan,s.SoDu
                         FROM DatPhong d JOIN NguoiDat k USING(MaDatPhong)
                         JOIN ChiNhanh USING(MaChiNhanh) JOIN v_SoDuDatPhong s USING(MaDatPhong)
                         WHERE MaDatPhong=?""", ma_dp))
    letter = mot(db,"SELECT Status FROM ThuXacNhan WHERE MaDatPhong=?",ma_dp)
    don["mailStatus"] = letter[0] if letter else None
    don["serverTime"] = int(time.time()*1000)
    don["rooms"] = rows(db,"""SELECT c.*, p.TenPhong,p.SoPhong,p.MaLoaiPhong,l.TenLoaiPhong FROM CT_DatPhong c JOIN Phong p USING(MaPhong) JOIN LoaiPhong l USING(MaLoaiPhong)
                              WHERE MaDatPhong=? ORDER BY NgayCheckIn""", ma_dp)
    don["payments"] = rows(db,"SELECT * FROM ThanhToan WHERE MaDatPhong=? ORDER BY rowid DESC",ma_dp)
    don["invoices"] = rows(db,"SELECT * FROM HoaDon WHERE MaDatPhong=? ORDER BY NgayXuat DESC",ma_dp)
    don["requests"] = rows(db, """SELECT MaYeuCau AS MaYC, MaCTDP, LoaiYeuCau, TrangThaiYeuCau, LyDo,
                       KetQuaYeuCau,MaPhongMoi,NgayCheckOutMoi,KhoanDieuChinh,NgayYeuCau,
                       NULL AS SoGioThem,NULL AS PhuPhi
                       FROM YeuCauDoiHuy WHERE MaDatPhong=?
                       UNION ALL SELECT MaTTG,MaCTDP,'THEM_GIO',TrangThaiYeuCau,NULL,KetQuaYeuCau,NULL,
                       GioTraMoi,NULL,NgayYeuCau,SoGioThem,PhuPhi
                       FROM ThueThemGio WHERE MaDatPhong=? ORDER BY NgayYeuCau DESC, MaYC""",ma_dp,ma_dp)
    don["review"] = rows(db,"SELECT * FROM DanhGia WHERE MaDatPhong=?",ma_dp)
    don["support"] = rows(db,"SELECT * FROM YeuCauHoTro WHERE MaDatPhong=? ORDER BY ThoiGianGui DESC",ma_dp)
    don["alternatives"] = rows(db,"""SELECT MaPhong,TenPhong,MaKhungGio,DonViGia,TenKhungGio,TuNgay,DenNgay
                    FROM Phong JOIN KhungGioGia USING(MaPhong) WHERE MaChiNhanh=? ORDER BY MaPhong,DonViGia,TuNgay""",
                  don["MaChiNhanh"])
    return don


def dat_phong(db, d, moc):
    phone = dien_thoai(d)
    ten = chu(d,"name",100,can=True)
    email = chu(d,"email",254,can=True)
    bat_buoc(re.fullmatch(r"[A-Za-z0-9_+.%+-]+@gmail\.com",email,re.I) and ".." not in email
             and not email.startswith(".") and ".@" not in email, "Nhập địa chỉ Gmail của người nhận xác nhận.")
    cccd = chu(d,"cccd",12,can=True)
    bat_buoc(re.fullmatch(r"[0-9]{12}",cccd), "CCCD mô phỏng cần đủ 12 chữ số.")
    guests = so_nguyen(d,"guests",1,20)
    nv = nhan_vien(db,d) if d.get("staff") else None
    mp, mk = chu(d,"room",30,can=True), chu(d,"rate",30,can=True)
    nhan, tra = ngay(d.get("start")), ngay(d.get("end"))
    capacity = mot(db,"SELECT SucChua FROM Phong JOIN LoaiPhong USING(MaLoaiPhong) WHERE MaPhong=?",mp)
    bat_buoc(capacity and guests<=capacity[0], "Số khách vượt sức chứa của phòng.")
    bat_buoc(timedelta(0)<datetime.fromisoformat(tra)-datetime.fromisoformat(nhan)<=timedelta(days=30),
             "Khung nhận và trả phòng phải hợp lệ, tối đa 30 ngày.")
    if nv:
        chi_nhanh = mot(db,"SELECT MaChiNhanh FROM Phong WHERE MaPhong=?",mp)
        bat_buoc(chi_nhanh,"Không tìm thấy phòng.")
        co_quyen(db,nv["MaNV"],chi_nhanh[0],"TAO_DON_HOTLINE")
    kh = mot(db,"SELECT MaKH FROM KhachHang WHERE SoDienThoai=? AND (? IS NULL OR Email=?)",
               phone,email,email)
    kh_id = kh[0] if kh else ma("KH-")
    if not kh:
        db.execute("INSERT INTO KhachHang(MaKH,HoTen,SoDienThoai,Email) VALUES (?,?,?,?)",
                   (kh_id,ten,phone,email))
    dp = ma("DP-")
    tao_don(db,dp,kh_id,mp,mk,nhan,tra,moc,cong_phut(moc,5),
            kenh="HOTLINE" if nv else "ONLINE",ma_nv=nv["MaNV"] if nv else None)
    db.execute("INSERT INTO NguoiDat VALUES (?,?,?,?,?,?)",(dp,ten,email,phone,cccd[-4:],guests))
    tao_thu_dat_phong(db,ma("GD-"),dp,moc)
    return chi_tiet(db,dp)


def yeu_cau(db, d, moc):
    don = xac_minh(db,d)
    dp, cn = don["MaDatPhong"], don["MaChiNhanh"]
    c = mot(db,"SELECT * FROM CT_DatPhong WHERE MaDatPhong=? AND MaCTDP=?",dp,d.get("detail"))
    loai = d.get("kind")
    bat_buoc(c and loai in ("DOI","HUY","THEM_GIO"), "Chọn phòng và loại yêu cầu hợp lệ.")
    ly_do = chu(d,"reason",1000,can=loai=="HUY")
    bat_buoc(not mot(db,"""SELECT 1 FROM (
        SELECT TrangThaiYeuCau FROM YeuCauDoiHuy WHERE MaDatPhong=?
        UNION ALL SELECT TrangThaiYeuCau FROM ThueThemGio WHERE MaDatPhong=?
        ) WHERE TrangThaiYeuCau IN (?,?,?,?)""",dp,dp,*HOAT_DONG),
        "Đơn đang có yêu cầu chưa xử lý xong.")
    if loai == "THEM_GIO":
        bat_buoc(don["TrangThaiDatPhong"]=="DANG_LUU_TRU" and moc < c["NgayCheckOut"],
                 "Chỉ xin thêm giờ khi đang lưu trú và chưa tới giờ trả.")
        phut = so_nguyen(d,"hours",1,12)*60
        den = cong_phut(c["NgayCheckOut"],phut)
        bat_buoc(trang_thai_khung(db,c["MaPhong"],c["NgayCheckOut"],den,moc,c["MaCTDP"])=="TRONG",
                 "Khung gia hạn trùng lịch thuê hoặc lịch chặn phòng.")
        db.execute("""INSERT INTO ThueThemGio(MaTTG,MaCTDP,MaDatPhong,MaChiNhanh,SoPhutThem,
                     NgayYeuCau,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?)""",
                   (ma("TG-"),c["MaCTDP"],dp,cn,phut,moc,moc))
    else:
        bat_buoc(don["TrangThaiDatPhong"]=="DA_XAC_NHAN" and moc<c["NgayCheckIn"],
                 "Chỉ đổi hoặc hủy đơn đã xác nhận trước giờ nhận phòng.")
        doi = (None,)*5
        if loai == "DOI":
            mp, mk = chu(d,"room",30,can=True),chu(d,"rate",30,can=True)
            tu, den = ngay(d.get("start")), ngay(d.get("end"))
            bat_buoc(mot(db,"SELECT 1 FROM Phong WHERE MaPhong=? AND MaChiNhanh=?",mp,cn) and moc<tu,
                     "Lịch mới cần trong tương lai và thuộc cùng chi nhánh.")
            _, so_dv = bao_gia(db,mp,mk,tu,den)
            bat_buoc(trang_thai_khung(db,mp,tu,den,moc,c["MaCTDP"])=="TRONG",
                     "Lịch mới trùng với lịch thuê hoặc lịch chặn phòng.")
            bat_buoc((mp,mk,tu,den)!=(c["MaPhong"],c["MaKhungGio"],c["NgayCheckIn"],c["NgayCheckOut"]),
                     "Vui lòng chọn phòng, khung giá hoặc thời gian khác.")
            doi = mp,mk,tu,den,so_dv
        db.execute("""INSERT INTO YeuCauDoiHuy(MaYeuCau,MaDatPhong,MaChiNhanh,MaCTDP,LoaiYeuCau,
                 MaPhongMoi,MaKhungGioMoi,NgayCheckInMoi,NgayCheckOutMoi,SoDonViMoi,LyDo,
                 NgayYeuCau,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (ma("DH-"),dp,cn,c["MaCTDP"],loai,*doi,ly_do,moc,moc))
    return chi_tiet(db,dp)


def xu_ly_yeu_cau(db,d,moc):
    nv = nhan_vien(db,d)
    ma_yc = chu(d,"id",30,can=True)
    chap_thuan = d.get("decision")=="approve"
    bat_buoc(d.get("decision") in ("approve","reject"),"Chọn kết quả duyệt.")
    ly_do = chu(d,"reason",1000,can=not chap_thuan)
    them = mot(db,"SELECT * FROM ThueThemGio WHERE MaTTG=?",ma_yc)
    if them:
        if chap_thuan:
            duyet_them_gio(db,ma_yc,nv["MaNV"],moc,ma("GD-"))
        else:
            co_quyen(db,nv["MaNV"],them["MaChiNhanh"],"DUYET_THEM_GIO" if nv["MaVaiTro"]=="NVLT" else "DUYET_YEU_CAU")
            bat_buoc(them["TrangThaiYeuCau"]=="CHO_DUYET","Yêu cầu đã được xử lý.")
            db.execute("""UPDATE ThueThemGio SET MaNV_Duyet=?,TrangThaiYeuCau='TU_CHOI',
                       KetQuaYeuCau=?,ThoiGianCapNhat=? WHERE MaTTG=?""",
                       (nv["MaNV"],ly_do,moc,ma_yc))
    else:
        xu_ly_doi_huy(db,ma_yc,nv["MaNV"],moc,chap_thuan=chap_thuan,ly_do=ly_do,ma_gd=ma("GD-"))
    return {"message":"Đã cập nhật kết quả xử lý yêu cầu."}


def thanh_toan(db,d,moc):
    gd = mot(db,"SELECT * FROM ThanhToan WHERE MaGiaoDich=?",d.get("id"))
    bat_buoc(gd,"Không tìm thấy giao dịch.")
    dp = gd["MaDatPhong"]
    don = mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",dp)
    if d.get("staff"):
        nv = nhan_vien(db,d)
        co_quyen(db,nv["MaNV"],don["MaChiNhanh"],"DOI_SOAT")
    else:
        bat_buoc(xac_minh(db,d)["MaDatPhong"]==dp and gd["LoaiGiaoDich"]!="HOAN_TIEN",
                 "Giao dịch này cần nhân viên xử lý.")
    if gd["LoaiGiaoDich"]=="THU_DAT_PHONG" and gd["TrangThaiThanhToan"]=="CHO_XU_LY":
        bat_buoc(don["TrangThaiDatPhong"]=="CHO_THANH_TOAN" and moc<don["ThoiDiemHetHanGiuCho"],
                 "Đã hết 5 phút giữ phòng. Vui lòng chọn lại khung giờ.")
    cancel = d["action"]=="cancel_payment"
    if cancel:
        bat_buoc(gd["LoaiGiaoDich"]=="THU_DAT_PHONG" and gd["TrangThaiThanhToan"]=="CHO_XU_LY",
                 "Chỉ có thể hủy giao dịch giữ phòng đang chờ thanh toán.")
    phuong_thuc = d.get("method")
    if not cancel and gd["TrangThaiThanhToan"]=="CHO_XU_LY" and gd["LoaiGiaoDich"]!="HOAN_TIEN":
        bat_buoc(phuong_thuc in ("CHUYEN_KHOAN","VI_DIEN_TU","THE"),"Chọn phương thức thanh toán.")
        db.execute("UPDATE ThanhToan SET PhuongThucThanhToan=? WHERE MaGiaoDich=?",
                   (phuong_thuc,gd["MaGiaoDich"]))
    result = nhan_phan_hoi(db,gd["MaGiaoDich"],dp,gd["LoaiGiaoDich"],
              gd["SoTien"],gd["MaGiaoDichCong"] or "C-"+gd["MaGiaoDich"],
              "THAT_BAI" if cancel else "THANH_CONG",moc)
    if result=="R1_DA_XAC_NHAN":
        db.execute("INSERT OR IGNORE INTO ThuXacNhan(MaDatPhong) VALUES (?)",(dp,))
    return {"result":result, "booking":chi_tiet(db,dp), "clock":moc}


def luu_tru(db,d,moc):
    nv = nhan_vien(db,d)
    dp = chu(d,"id",30,can=True)
    booking = mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",dp)
    bat_buoc(booking,"Không tìm thấy lượt lưu trú.")
    co_quyen(db,nv["MaNV"],booking["MaChiNhanh"],"NHAN_TRA_PHONG")
    lich = rows(db,"SELECT * FROM CT_DatPhong JOIN Phong USING(MaPhong) WHERE MaDatPhong=?",dp)
    if d["action"]=="checkin":
        bat_buoc(lich and all(c["NgayCheckIn"]<=moc<c["NgayCheckOut"] and c["TrangThaiPhong"] in
                              ("TRONG","DA_DAT") and trang_thai_khung(db,c["MaPhong"],moc,
                              c["NgayCheckOut"],moc,c["MaCTDP"])=="TRONG" for c in lich),
                 "Chỉ nhận phòng trong khung thuê, khi phòng đã sẵn sàng.")
        nhan_phong(db,dp,nv["MaNV"],moc)
    else:
        tra_phong(db,dp,nv["MaNV"],moc,ma("GD-"))
        for c in lich:
            db.execute("""INSERT INTO PhanCongDonDep(MaPC,MaPhong,MaChiNhanh,MaDatPhong,TuNgay,DenNgay,
                       ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?)""",
                       (ma("PC-"),c["MaPhong"],booking["MaChiNhanh"],dp,moc,cong_phut(moc,45),moc))
    return {"message":"Đã nhận phòng." if d["action"]=="checkin" else "Đã trả phòng và tạo phiếu cần dọn."}


def don_dep(db,d,moc):
    nv = nhan_vien(db,d)
    pc = mot(db,"SELECT * FROM PhanCongDonDep WHERE MaPC=?",d.get("id"))
    bat_buoc(pc,"Không tìm thấy phiếu dọn.")
    if d["action"]=="assign":
        phan_cong_don(db,pc["MaPC"],nv["MaNV"],chu(d,"assignee",30,can=True),moc)
    else:
        co_quyen(db,nv["MaNV"],pc["MaChiNhanh"],"XAC_NHAN_DON_DEP")
        bat_buoc(pc["MaNV_ThucHien"]==nv["MaNV"] and pc["TuNgay"]<=moc,
                 "Chỉ nhân viên được giao thực hiện sau khi đến giờ dọn.")
        if d["action"]=="done":
            hoan_tat_don(db,pc["MaPC"],nv["MaNV"],moc)
        else:
            bat_buoc(pc["TrangThaiDonDep"]==("DA_PHAN_CONG" if d["action"]=="start_clean" else "DANG_DON"),
                     "Phiếu chưa đến bước này.")
            bao_tri = d["action"]=="damage"
            ghi_chu = chu(d,"reason",1000,can=bao_tri) or None
            db.execute("""UPDATE PhanCongDonDep SET TrangThaiDonDep=?,TinhTrangHuHai=?,ThoiGianCapNhat=?
                       WHERE MaPC=?""", ("CAN_BAO_TRI" if bao_tri else "DANG_DON",ghi_chu,moc,pc["MaPC"]))
            db.execute("UPDATE Phong SET TrangThaiPhong=? WHERE MaPhong=?",
                       ("BAO_TRI" if bao_tri else "DANG_DON",pc["MaPhong"]))
    return {"message":"Đã cập nhật phiếu dọn phòng."}


def phong_van_hanh(db,d,moc):
    nv = nhan_vien(db,d)
    p = mot(db,"SELECT * FROM Phong WHERE MaPhong=?",d.get("id"))
    bat_buoc(p,"Không tìm thấy phòng.")
    co_quyen(db,nv["MaNV"],p["MaChiNhanh"],"PHAN_CONG_DON")
    tt = d.get("status")
    bat_buoc(tt in ("TRONG","CAN_DON","BAO_TRI"),"Trạng thái vận hành chưa hợp lệ.")
    bat_buoc(p["TrangThaiPhong"]!="DANG_O","Phòng đang có khách lưu trú.")
    pc = rows(db,"""SELECT * FROM PhanCongDonDep WHERE MaPhong=? AND TrangThaiDonDep<>'HOAN_THANH'
                AND (?<DenNgay OR TrangThaiDonDep='CAN_BAO_TRI')""",p["MaPhong"],moc)
    if tt=="TRONG":
        bat_buoc(all(r["TrangThaiDonDep"]=="CAN_BAO_TRI" for r in pc if r["TuNgay"]<=moc),
                 "Phòng còn phiếu dọn đang thực hiện.")
        if p["TrangThaiPhong"]=="BAO_TRI":
            db.execute("""UPDATE PhanCongDonDep SET TrangThaiDonDep='HOAN_THANH',ThoiGianCapNhat=?
                          WHERE MaPhong=? AND TrangThaiDonDep='CAN_BAO_TRI'
                          AND MaNV_PhanCong IS NOT NULL AND MaNV_ThucHien IS NOT NULL""",(moc,p["MaPhong"]))
    if tt=="CAN_DON" and not any(r["TuNgay"]<=moc<r["DenNgay"] for r in pc):
        db.execute("""INSERT INTO PhanCongDonDep(MaPC,MaPhong,MaChiNhanh,TuNgay,DenNgay,ThoiGianCapNhat)
                   VALUES (?,?,?,?,?,?)""",(ma("PC-"),p["MaPhong"],p["MaChiNhanh"],moc,cong_phut(moc,45),moc))
    if tt=="BAO_TRI":
        ly_do = chu(d,"reason",1000,can=True)
        db.execute("""INSERT INTO LichChanPhong VALUES (?,?,?,?,?,?)""",
                   (ma("BT-"),p["MaPhong"],moc,cong_phut(moc,60),"BAO_TRI",ly_do))
    if tt=="TRONG":
        db.execute("DELETE FROM LichChanPhong WHERE MaPhong=? AND MaChan LIKE 'BT-%' AND TuNgay=?",
                   (p["MaPhong"],moc))
        db.execute("""UPDATE LichChanPhong SET DenNgay=? WHERE MaPhong=? AND MaChan LIKE 'BT-%'
                      AND TuNgay<? AND ?<DenNgay""",(moc,p["MaPhong"],moc,moc))
    db.execute("UPDATE Phong SET TrangThaiPhong=? WHERE MaPhong=?",(tt,p["MaPhong"]))
    return {"message":"Đã cập nhật trạng thái vận hành."}


def ho_tro(db,d,moc):
    nd = chu(d,"note",1000,can=True)
    kh = xac_minh(db,d) if d.get("booking") else None
    cn = kh["MaChiNhanh"] if kh else chu(d,"branch",30,can=True)
    phone = None if kh else dien_thoai(d)
    bat_buoc(mot(db,"SELECT 1 FROM ChiNhanh WHERE MaChiNhanh=? AND TrangThai=1",cn),"Chi nhánh không hợp lệ.")
    ticket = ma("HT-")
    db.execute("""INSERT INTO YeuCauHoTro(MaHoTro,MaKH,MaDatPhong,SoDienThoai,NoiDungCSKH,ThoiGianGui)
                  VALUES (?,?,?,?,?,?)""",
               (ticket,kh["MaKH"] if kh else None,kh["MaDatPhong"] if kh else None,phone,nd,moc))
    db.execute("INSERT INTO ChiNhanhHoTro VALUES (?,?)",(ticket,cn))
    return {"id":ticket}


def xu_ly_ho_tro(db,d):
    nv = nhan_vien(db,d)
    ticket = mot(db,"""SELECT h.*, coalesce(d.MaChiNhanh,m.MaChiNhanh) AS ChiNhanhHoTro
                        FROM YeuCauHoTro h LEFT JOIN DatPhong d USING(MaDatPhong)
                        LEFT JOIN ChiNhanhHoTro m USING(MaHoTro) WHERE MaHoTro=?""",d.get("id"))
    bat_buoc(ticket,"Không tìm thấy yêu cầu hỗ trợ.")
    co_quyen(db,nv["MaNV"],ticket["ChiNhanhHoTro"],"XU_LY_HO_TRO")
    tt = d.get("status")
    tiep = {"MOI_GUI":("DANG_XU_LY",),"DANG_XU_LY":("CHUYEN_CAP","DA_GIAI_QUYET"),
            "CHUYEN_CAP":("DA_GIAI_QUYET",)}
    bat_buoc(tt in tiep.get(ticket["TrangThai"],()),"Chuyển trạng thái hỗ trợ không hợp lệ.")
    bat_buoc(ticket["TrangThai"]!="CHUYEN_CAP" or nv["MaVaiTro"]=="QLCN",
             "Yêu cầu chuyển cấp cần quản lý chi nhánh giải quyết.")
    nd = chu(d,"note",1000,can=tt in ("DA_GIAI_QUYET","CHUYEN_CAP"))
    db.execute("UPDATE YeuCauHoTro SET MaNV=?,TrangThai=?,KetQuaYeuCau=? WHERE MaHoTro=?",
               (nv["MaNV"],tt,nd or None,ticket["MaHoTro"]))
    return {"message":"Đã cập nhật phiếu hỗ trợ."}


def bao_cao(db,d):
    nv = nhan_vien(db,d)
    cn = nv["MaChiNhanh"]
    co_quyen(db,nv["MaNV"],cn,"XEM_BAO_CAO")
    tu,den = ngay(d.get("start")),ngay(d.get("end"))
    bat_buoc(tu < den,"Ngày kết thúc phải sau ngày bắt đầu.")
    tai_chinh = dict(mot(db,"""SELECT coalesce(sum(CASE WHEN ThuRong>0 THEN ThuRong ELSE 0 END),0) AS Thu,
                        coalesce(-sum(CASE WHEN ThuRong<0 THEN ThuRong ELSE 0 END),0) AS Hoan,
                        coalesce(sum(ThuRong),0) AS Rong FROM v_GiaoDichTheoKy
                        WHERE MaChiNhanh=? AND ThoiDiemGiaoDich>=? AND ThoiDiemGiaoDich<?""",cn,tu,den))
    so_luot = mot(db,"""SELECT count(*) FROM DatPhong WHERE MaChiNhanh=? AND ThoiDiemNhanThucTe>=?
                      AND ThoiDiemNhanThucTe<?""",cn,tu,den)[0]
    dg = rows(db,"""SELECT d.MaDatPhong,d.NgayDanhGia,d.DiemDanhGia,d.NoiDungDanhGia
                   FROM DanhGia d JOIN DatPhong dp USING(MaDatPhong)
                   WHERE dp.MaChiNhanh=? AND d.NgayDanhGia>=? AND d.NgayDanhGia<?""",cn,tu,den)
    moc = gio(db)
    het = min(den,moc)
    suc_chua = mot(db,"SELECT count(*) FROM Phong WHERE MaChiNhanh=?",cn)[0]
    # Gom các khoảng lưu trú thực tế theo phòng để không đếm hai lần nếu lịch bị chồng.
    lich = rows(db,"""SELECT c.MaPhong,max(?,d.ThoiDiemNhanThucTe) AS Tu,
             min(?,coalesce(d.ThoiDiemTraThucTe,?)) AS Den FROM DatPhong d JOIN CT_DatPhong c USING(MaDatPhong)
             WHERE d.MaChiNhanh=? AND d.ThoiDiemNhanThucTe IS NOT NULL AND Tu<Den ORDER BY c.MaPhong,Tu""",
               tu,het,moc,cn)
    bat_dau, ket_thuc, phong_truoc = None,None,None
    tong_giay = 0
    for k in lich:
        dau,cuoi = datetime.fromisoformat(k["Tu"]),datetime.fromisoformat(k["Den"])
        if phong_truoc==k["MaPhong"] and dau<ket_thuc:
            ket_thuc = max(ket_thuc,cuoi)
        else:
            if bat_dau:
                tong_giay += (ket_thuc-bat_dau).total_seconds()
            bat_dau,ket_thuc,phong_truoc = dau,cuoi,k["MaPhong"]
    if bat_dau:
        tong_giay += (ket_thuc-bat_dau).total_seconds()
    giay = (datetime.fromisoformat(het)-datetime.fromisoformat(tu)).total_seconds()*suc_chua
    return {**tai_chinh,"visits":so_luot,"reviews":dg,
            "occupancy": round(100*tong_giay/giay,1) if giay>0 else None}


def nhan_su(db,d):
    nv = nhan_vien(db,d)
    co_quyen(db,nv["MaNV"],nv["MaChiNhanh"],"PHAN_CONG_DON")
    target = mot(db,"SELECT * FROM NhanVien WHERE MaNV=? AND MaChiNhanh=?",d.get("id"),nv["MaChiNhanh"])
    bat_buoc(target,"Chọn nhân viên thuộc chi nhánh của bạn.")
    if d["action"]=="staff_status":
        tt = d.get("status")
        bat_buoc(tt in ("DANG_LAM","NGUNG_LAM") and target["MaNV"]!=nv["MaNV"],
                 "Chỉ cập nhật tình trạng của nhân viên khác trong chi nhánh.")
        db.execute("UPDATE NhanVien SET TrangThaiLamViec=? WHERE MaNV=?",(tt,target["MaNV"]))
        return {"message":"Đã cập nhật tình trạng làm việc."}
    tu, den = ngay(d.get("start")),ngay(d.get("end"))
    bat_buoc(tu<den and target["TrangThaiLamViec"]=="DANG_LAM",
             "Chọn ca hợp lệ cho nhân viên đang làm việc.")
    bat_buoc(not mot(db,"SELECT 1 FROM CaLamViec WHERE MaNV=? AND TuNgay<? AND ?<DenNgay",
                     target["MaNV"],den,tu),"Ca làm việc mới trùng với một ca đã có.")
    db.execute("INSERT INTO CaLamViec VALUES (?,?,?,?)",(ma("CA-"),target["MaNV"],tu,den))
    return {"message":"Đã thêm ca làm việc."}


def thao_tac(db,d):
    act = d.get("action")
    moc = gio(db)
    if act=="search":
        return phong(db,chu(d,"branch",30),ngay(d.get("start")),ngay(d.get("end")),
                     d.get("unit","DEM"),chu(d,"type",30),so_nguyen({**d,"guests":d.get("guests",1)},"guests",1,20))
    if act=="lookup":
        return chi_tiet(db,xac_minh(db,d)["MaDatPhong"])
    if act=="report":
        return bao_cao(db,d)
    with ghi(db):
        if act=="booking":
            return dat_phong(db,d,moc)
        if act=="request":
            return yeu_cau(db,d,moc)
        if act=="decision":
            return xu_ly_yeu_cau(db,d,moc)
        if act in ("payment","cancel_payment"):
            return thanh_toan(db,d,moc)
        if act=="retry":
            dp = xac_minh(db,d)["MaDatPhong"]
            bat_buoc(mot(db,"SELECT 1 FROM ThueThemGio WHERE MaTTG=? AND MaDatPhong=?",d.get("id"),dp),
                     "Không tìm thấy yêu cầu gia hạn của đơn này.")
            thu_lai_them_gio(db,d["id"],ma("GD-"),moc)
            return chi_tiet(db,dp)
        if act in ("checkin","checkout"):
            return luu_tru(db,d,moc)
        if act in ("assign","start_clean","done","damage"):
            return don_dep(db,d,moc)
        if act=="room_status":
            return phong_van_hanh(db,d,moc)
        if act in ("staff_status","shift"):
            return nhan_su(db,d)
        if act=="support":
            return ho_tro(db,d,moc)
        if act=="support_status":
            return xu_ly_ho_tro(db,d)
        if act=="support_lookup":
            ticket = mot(db,"""SELECT h.MaHoTro,h.TrangThai,h.NoiDungCSKH,h.KetQuaYeuCau,h.ThoiGianGui
               FROM YeuCauHoTro h LEFT JOIN NguoiDat k USING(MaDatPhong)
               WHERE h.MaHoTro=? AND (h.SoDienThoai=? OR k.SoDienThoai=? OR k.Email=? COLLATE NOCASE)""",
               chu(d,"id",30,can=True).upper(),chu(d,"contact",254,can=True),
               chu(d,"contact",254,can=True),chu(d,"contact",254,can=True))
            bat_buoc(ticket,"Mã hỗ trợ hoặc thông tin liên hệ chưa khớp.")
            return dict(ticket)
        if act=="review":
            don = xac_minh(db,d)
            bat_buoc(don["TrangThaiDatPhong"]=="DA_TRA_PHONG" and moc>=don["ThoiDiemTraThucTe"],
                     "Chỉ gửi đánh giá sau khi đã trả phòng.")
            bat_buoc(not mot(db,"SELECT 1 FROM DanhGia WHERE MaDatPhong=?",don["MaDatPhong"]),
                     "Lượt lưu trú đã có đánh giá.")
            db.execute("INSERT INTO DanhGia VALUES (?,?,?,?,?,?)",
                       (ma("DG-"),don["MaDatPhong"],don["MaKH"],so_nguyen(d,"rating",1,5),
                        chu(d,"note",1000),moc))
            return chi_tiet(db,don["MaDatPhong"])
        bat_buoc(False,"Thao tác không hợp lệ.")
