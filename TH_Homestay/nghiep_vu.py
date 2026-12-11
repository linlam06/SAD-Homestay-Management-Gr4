"""Các thao tác SQLite cho kịch bản minh chứng Homestay. Chỉ dùng thư viện chuẩn."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3

THU_DAT = "THU_DAT_PHONG"
THU_THEM = "THU_THEM_GIO"
THU_DOI = "THU_DOI_PHONG"
HOAN = "HOAN_TIEN"


class LoiNghiepVu(ValueError):
    pass


def mo_db(duong_dan):
    db = sqlite3.connect(Path(duong_dan), isolation_level=None, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def ghi(db):
    if db.in_transaction:
        # API đã mở giao dịch chung để toàn bộ thao tác được hoàn tác cùng nhau.
        yield
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def mot(db, sql, *args):
    return db.execute(sql, args).fetchone()


def bat_buoc(dieu_kien, thong_bao):
    if not dieu_kien:
        raise LoiNghiepVu(thong_bao)


def co_quyen(db, ma_nv, ma_cn, quyen):
    bat_buoc(mot(db, "SELECT 1 FROM v_QuyenNhanVien WHERE MaNV=? AND MaChiNhanh=? AND MaQuyen=?",
                 ma_nv, ma_cn, quyen), "Nhân viên không có quyền tại chi nhánh này")


def khung_gia(db, phong, unit, tu, den):
    special = db.execute("""SELECT k.* FROM KhungGioGia k WHERE k.TheoLich=1 AND k.MaPhong=? AND k.DonViGia=? AND k.TuNgay<? AND ?<k.DenNgay""",
        (phong,unit,den,tu)).fetchall()
    if special:
        match = special[0]
        return match if len(special)==1 and match["TuNgay"]<=tu and den<=match["DenNgay"] else None
    return mot(db,"""SELECT k.* FROM KhungGioGia k WHERE k.TheoLich=0 AND k.MaPhong=? AND k.DonViGia=? AND k.TuNgay<=? AND ?<=k.DenNgay
        ORDER BY k.TuNgay DESC, k.MaKhungGio LIMIT 1""",phong,unit,tu,den)


def bao_gia(db, phong, khung, tu, den):
    unit = mot(db,"SELECT DonViGia FROM KhungGioGia WHERE MaPhong=? AND MaKhungGio=?",phong,khung)
    gia = khung_gia(db,phong,unit[0],tu,den) if unit and tu<den else None
    bat_buoc(gia and gia["MaKhungGio"]==khung,"Khung giá không áp dụng cho toàn bộ thời gian thuê. Vui lòng tìm lại.")
    dau, cuoi = datetime.fromisoformat(tu), datetime.fromisoformat(den)
    bat_buoc(dau.isoformat(sep=" ", timespec="seconds")==tu and cuoi.isoformat(sep=" ", timespec="seconds")==den,
             "Dùng thời gian YYYY-MM-DD HH:MM:SS")
    so_don_vi = ((cuoi-dau).total_seconds()/3600 if gia["DonViGia"]=="GIO"
                 else max(1,(cuoi.date()-dau.date()).days))
    return gia, so_don_vi


def so_tien_thue(db, gia, so_luong):
    return mot(db, "SELECT CAST(round(? * ?) AS INTEGER)", gia, so_luong)[0]


def trang_thai_khung(db, ma_phong, tu, den, moc, tru_ct=None):
    bat_buoc(tu < den, "Khung giờ kết thúc phải sau giờ bắt đầu")
    if mot(db, """SELECT 1 FROM v_KhungPhongBiChan
                  WHERE MaPhong=? AND TuNgay<? AND ?<DenNgay""", ma_phong, den, tu):
        return "BI_CHAN"
    slots = db.execute("""SELECT TrangThaiDatPhong FROM v_LichDatPhong
        WHERE MaPhong=? AND (? IS NULL OR MaCTDP<>?)
          AND NgayCheckIn<? AND (?<NgayCheckOut OR
             (TrangThaiDatPhong='DANG_LUU_TRU' AND NgayCheckOut<=?))
          AND (TrangThaiDatPhong<>'CHO_THANH_TOAN' OR ThoiDiemHetHanGiuCho>?)""",
                       (ma_phong, tru_ct, tru_ct, den, tu, moc, moc)).fetchall()
    if any(r[0]=="DANG_LUU_TRU" for r in slots):
        return "DANG_O"
    return "DA_DAT_HOAC_GIU_CHO" if slots else "TRONG"


def tao_don(db, ma_don, ma_kh, ma_phong, ma_khung, nhan, tra, moc, han_giu, *,
            kenh="ONLINE", ma_nv=None):
    with ghi(db):
        phong = mot(db, """SELECT p.* FROM Phong p JOIN ChiNhanh cn USING(MaChiNhanh)
                           WHERE p.MaPhong=? AND cn.TrangThai=1""", ma_phong)
        bat_buoc(phong and moc < han_giu and moc < nhan,
                 "Phòng hoặc thời hạn giữ chỗ không hợp lệ")
        gia, so_luong = bao_gia(db, ma_phong, ma_khung, nhan, tra)
        bat_buoc(trang_thai_khung(db,ma_phong,nhan,tra,moc)=="TRONG",
                 "Phòng bận hoặc bị chặn")
        cn = phong["MaChiNhanh"]
        db.execute("""INSERT INTO DatPhong(MaDatPhong,MaChiNhanh,MaKH,MaNV,KenhDat,NgayDat,
                      ThoiDiemHetHanGiuCho,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?,?)""",
                   (ma_don,cn,ma_kh,ma_nv,kenh,moc,han_giu,moc))
        db.execute("""INSERT INTO CT_DatPhong(MaCTDP,MaDatPhong,MaChiNhanh,MaPhong,MaKhungGio,
                      NgayCheckIn,NgayCheckOut,DonViGia,GiaThue,SoDonViThue,ThoiGianCapNhat)
                      VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                   (f"CT-{ma_don}",ma_don,cn,ma_phong,ma_khung,nhan,tra,gia["DonViGia"],
                    gia["GiaThue"],so_luong,moc))

        db.execute("INSERT INTO GiaGioTheoDon VALUES (?,?)",(f"CT-{ma_don}",gia["DonGiaGio"]))


def dong_giu_cho(db, moc):
    """R2 giữ nguyên nếu còn hạn, R4 đóng những lượt giữ đã hết hạn."""
    with ghi(db):
        return db.execute("""UPDATE DatPhong SET TrangThaiDatPhong='HET_HAN_GIU_CHO',ThoiGianCapNhat=?
            WHERE TrangThaiDatPhong='CHO_THANH_TOAN' AND ThoiDiemHetHanGiuCho<=?""",
                          (moc,moc)).rowcount


def _tao_giao_dich(db, ma_gd, don, loai, tien, moc, doi_huy=None, them=None):
    db.execute("""INSERT INTO ThanhToan(MaGiaoDich,MaDatPhong,MaChiNhanh,MaYeuCauDoiHuy,
        MaTTG,SoTien,LoaiGiaoDich,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?,?)""",
               (ma_gd,don["MaDatPhong"],don["MaChiNhanh"],doi_huy,them,tien,loai,moc))


def tao_thu_dat_phong(db, ma_gd, ma_don, moc):
    with ghi(db):
        d = mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",ma_don)
        bat_buoc(d and d["TrangThaiDatPhong"]=="CHO_THANH_TOAN"
                 and d["ThoiDiemHetHanGiuCho"]>moc, "Đơn không còn giữ chỗ")
        tien = mot(db,"SELECT TongTien FROM v_SoDuDatPhong WHERE MaDatPhong=?",ma_don)[0]
        bat_buoc(tien > 0, "Đơn chưa có chi tiết hợp lệ")
        existing = mot(db, """SELECT 1 FROM ThanhToan WHERE MaDatPhong=?
                       AND LoaiGiaoDich='THU_DAT_PHONG' AND TrangThaiThanhToan<>'THAT_BAI'""", ma_don)
        bat_buoc(not existing,"Đơn đã có giao dịch cần xử lý hoặc đối soát")
        _tao_giao_dich(db,ma_gd,d,THU_DAT,tien,moc)


def _hoa_don(db, ma_gd, ma_don, luc):
    db.execute("""INSERT INTO HoaDon(MaHoaDon,MaDatPhong,MaGiaoDich,NgayXuat,
        TienPhong,PhiThemGio,TienDaThanhToan,ThongTinNhanPhong)
        SELECT 'HD-' || ?,MaDatPhong,?,?,TienPhong,PhiThemGio,TienDaThanhToan,?
        FROM v_SoDuDatPhong WHERE MaDatPhong=?""",
               (ma_gd,ma_gd,luc,"Tra cứu phòng và giờ nhận, trả theo mã đơn.",ma_don))


def _ghi_giao_dich(db, ma_gd, ma_cong, trang_thai, doi_soat, luc, ghi_chu=None):
    db.execute("""UPDATE ThanhToan
                  SET MaGiaoDichCong=?,TrangThaiThanhToan=?,TrangThaiDoiSoat=?,ThoiDiemGiaoDich=?,
                      ThoiGianCapNhat=?,GhiChuDoiSoat=? WHERE MaGiaoDich=?""",
               (ma_cong,trang_thai,doi_soat,luc,luc,ghi_chu,ma_gd))


def _cap_nhat_luot(db, ma_don, trang_thai, luc):
    db.execute("""UPDATE DatPhong SET TrangThaiDatPhong=?,ThoiGianCapNhat=?
                  WHERE MaDatPhong=?""", (trang_thai,luc,ma_don))


def _ket_qua_yc(db, yc, loai, trang_thai, luc, ghi_chu):
    if loai==THU_THEM:
        db.execute("""UPDATE ThueThemGio SET TrangThaiYeuCau=?,ThoiGianCapNhat=?,KetQuaYeuCau=?
                      WHERE MaTTG=?""", (trang_thai,luc,ghi_chu,yc))
    else:
        db.execute("""UPDATE YeuCauDoiHuy SET TrangThaiYeuCau=?,ThoiGianCapNhat=?,KetQuaYeuCau=?
                      WHERE MaYeuCau=?""", (trang_thai,luc,ghi_chu,yc))


def _slot_duoc_ap_dung(db, c, phong, tu, den, moc):
    return trang_thai_khung(db,phong,tu,den,moc,c["MaCTDP"])=="TRONG"


def _ap_dung_them_gio(db, ma_yc, moc):
    t = mot(db,"SELECT * FROM ThueThemGio WHERE MaTTG=?",ma_yc)
    c = mot(db,"SELECT * FROM CT_DatPhong WHERE MaCTDP=?",t["MaCTDP"])
    don = mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",t["MaDatPhong"])
    if (don["TrangThaiDatPhong"]!="DANG_LUU_TRU" or c["NgayCheckOut"]!=t["GioTraCu"]
            or not _slot_duoc_ap_dung(db,c,c["MaPhong"],t["GioTraCu"],t["GioTraMoi"],moc)):
        return False
    db.execute("UPDATE CT_DatPhong SET NgayCheckOut=?,ThoiGianCapNhat=? WHERE MaCTDP=?",
               (t["GioTraMoi"],moc,c["MaCTDP"]))
    _ket_qua_yc(db,ma_yc,THU_THEM,"DA_AP_DUNG",moc,"Đã cập nhật giờ trả phòng")
    return True


def _ap_dung_doi_huy(db, ma_yc, moc):
    y = mot(db,"SELECT * FROM YeuCauDoiHuy WHERE MaYeuCau=?",ma_yc)
    d = mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",y["MaDatPhong"])
    c = mot(db,"SELECT * FROM CT_DatPhong WHERE MaCTDP=?",y["MaCTDP"])
    if d["TrangThaiDatPhong"]!="DA_XAC_NHAN" or c["NgayCheckIn"]<=moc:
        return False
    if y["LoaiYeuCau"]=="HUY":
        _cap_nhat_luot(db,y["MaDatPhong"],"DA_HUY",moc)
    else:
        phong, tu, den = y["MaPhongMoi"],y["NgayCheckInMoi"],y["NgayCheckOutMoi"]
        if not _slot_duoc_ap_dung(db,c,phong,tu,den,moc):
            return False
        try:
            gia, so_luong = bao_gia(db,phong,y["MaKhungGioMoi"],tu,den)
        except LoiNghiepVu:
            return False
        # So sánh với giá đã duyệt nếu giá hiện hành thay đổi trong lúc chờ giao dịch.
        if so_tien_thue(db,gia["GiaThue"],so_luong)-c["TienPhong"] != y["KhoanDieuChinh"]:
            return False
        db.execute("""UPDATE CT_DatPhong SET MaPhong=?,MaKhungGio=?,NgayCheckIn=?,NgayCheckOut=?,
                      DonViGia=?,GiaThue=?,SoDonViThue=?,ThoiGianCapNhat=? WHERE MaCTDP=?""",
                   (phong,y["MaKhungGioMoi"],tu,den,gia["DonViGia"],gia["GiaThue"],
                    so_luong,moc,c["MaCTDP"]))
        db.execute("INSERT OR REPLACE INTO GiaGioTheoDon VALUES (?,?)",(c["MaCTDP"],gia["DonGiaGio"]))
    _ket_qua_yc(db,ma_yc,THU_DOI,"DA_AP_DUNG",moc,"Đã áp dụng thay đổi")
    return True


def nhan_phan_hoi(db, ma_gd, ma_don, loai, tien, ma_cong, ket_qua, moc):
    """Mô phỏng bản tin cổng thanh toán đã xác thực ở lớp tích hợp."""
    bat_buoc(ket_qua in ("THANH_CONG","THAT_BAI") and bool(ma_cong),
             "Cần mã cổng và kết quả cuối hợp lệ")
    with ghi(db):
        g=mot(db,"SELECT * FROM ThanhToan WHERE MaGiaoDich=?",ma_gd)
        bat_buoc(g,"Không tìm thấy giao dịch nội bộ")
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",g["MaDatPhong"])
        other=mot(db,"SELECT MaGiaoDich FROM ThanhToan WHERE MaGiaoDichCong=?",ma_cong)
        khop=(g["MaDatPhong"],g["LoaiGiaoDich"],g["SoTien"])==(ma_don,loai,tien)
        if (not khop or (other and other[0]!=ma_gd)
                or (g["MaGiaoDichCong"] and g["MaGiaoDichCong"]!=ma_cong)):
            db.execute("""UPDATE ThanhToan
                SET GhiChuDoiSoat=?,TrangThaiDoiSoat=CASE WHEN TrangThaiThanhToan='CHO_XU_LY'
                       THEN 'CAN_DOI_SOAT' ELSE TrangThaiDoiSoat END,
                    ThoiGianCapNhat=max(ThoiGianCapNhat,?) WHERE MaGiaoDich=?""",
                       (f"Phản hồi lệch. Đơn {ma_don}, loại {loai}, số tiền {tien}, mã cổng {ma_cong}",moc,ma_gd))
            return "R6_CAN_DOI_SOAT"
        if g["TrangThaiThanhToan"]!="CHO_XU_LY":
            if ket_qua==g["TrangThaiThanhToan"]:
                return "DA_XU_LY"
            db.execute("UPDATE ThanhToan SET GhiChuDoiSoat=? WHERE MaGiaoDich=?",
                       ("Cổng gửi kết quả khác với giao dịch đã chốt",ma_gd))
            return "R6_CAN_DOI_SOAT"
        bat_buoc(moc>=g["ThoiGianCapNhat"],"Phản hồi có thời gian trước bản ghi giao dịch")
        if loai==THU_DAT and ket_qua=="THANH_CONG":
            con_han=(d["TrangThaiDatPhong"]=="CHO_THANH_TOAN" and d["ThoiDiemHetHanGiuCho"]>moc)
            if not con_han:
                _ghi_giao_dich(db,ma_gd,ma_cong,ket_qua,"CAN_DOI_SOAT",moc,
                               "Thanh toán đến sau khi lượt giữ chỗ hết hiệu lực")
                if d["TrangThaiDatPhong"]=="CHO_THANH_TOAN":
                    _cap_nhat_luot(db,ma_don,"HET_HAN_GIU_CHO",moc)
                return "R5_CAN_DOI_SOAT"
        _ghi_giao_dich(db,ma_gd,ma_cong,ket_qua,"DA_KHOP",moc)
        if ket_qua=="THAT_BAI":
            if loai==THU_DAT and d["TrangThaiDatPhong"]=="CHO_THANH_TOAN":
                _cap_nhat_luot(db,ma_don,"DA_HUY",moc)
            return "R3_THAT_BAI" if loai==THU_DAT else "THAT_BAI"
        if loai==THU_DAT:
            # Nếu phòng bị chặn sau khi giữ, ghi đối soát và giữ nguyên lịch của đơn khác.
            lich = db.execute("SELECT * FROM CT_DatPhong WHERE MaDatPhong=?",(ma_don,)).fetchall()
            if not lich or not all(_slot_duoc_ap_dung(db,c,c["MaPhong"],c["NgayCheckIn"],
                                                     c["NgayCheckOut"],moc) for c in lich):
                _ghi_giao_dich(db,ma_gd,ma_cong,ket_qua,"CAN_DOI_SOAT",moc,"Lịch phòng đổi trước xác nhận")
                _cap_nhat_luot(db,ma_don,"DA_HUY",moc)
                return "CAN_DOI_SOAT"
            _cap_nhat_luot(db,ma_don,"DA_XAC_NHAN",moc)
            _hoa_don(db,ma_gd,ma_don,moc)
            return "R1_DA_XAC_NHAN"
        yc=g["MaTTG"] or g["MaYeuCauDoiHuy"]
        if yc:
            applied=(_ap_dung_them_gio(db,yc,moc) if loai==THU_THEM else _ap_dung_doi_huy(db,yc,moc))
            if not applied:
                _ghi_giao_dich(db,ma_gd,ma_cong,ket_qua,"CAN_DOI_SOAT",moc,"Điều kiện áp dụng đã thay đổi")
                _ket_qua_yc(db,yc,loai,"CAN_DOI_SOAT",moc,"Điều kiện áp dụng đã thay đổi")
                return "CAN_DOI_SOAT"
            if loai==THU_THEM:
                _hoa_don(db,ma_gd,ma_don,moc)
            return "DA_AP_DUNG"
        return "DA_GHI_NHAN"


def duyet_them_gio(db, ma_yc, ma_nv, moc, ma_gd=None):
    with ghi(db):
        t=mot(db,"SELECT * FROM ThueThemGio WHERE MaTTG=?",ma_yc)
        bat_buoc(t and t["TrangThaiYeuCau"]=="CHO_DUYET","Yêu cầu thuê thêm giờ chưa phù hợp")
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",t["MaDatPhong"])
        role=mot(db,"SELECT MaVaiTro FROM NhanVien WHERE MaNV=?",ma_nv)
        co_quyen(db,ma_nv,d["MaChiNhanh"],
                 "DUYET_THEM_GIO" if role and role[0]=="NVLT" else "DUYET_YEU_CAU")
        c=mot(db,"SELECT * FROM CT_DatPhong WHERE MaCTDP=?",t["MaCTDP"])
        gio_cu=c["NgayCheckOut"]
        gio_moi=mot(db,"SELECT datetime(?, '+' || ? || ' minutes')",gio_cu,t["SoPhutThem"])[0]
        bat_buoc(d["TrangThaiDatPhong"]=="DANG_LUU_TRU" and gio_moi>moc
                 and _slot_duoc_ap_dung(db,c,c["MaPhong"],gio_cu,gio_moi,moc),
                 "Lượt chưa lưu trú hoặc lịch gia hạn bị chặn")
        gia=mot(db,"""SELECT coalesce((SELECT DonGiaGio FROM GiaGioTheoDon WHERE MaCTDP=?),DonGiaGio)
            FROM KhungGioGia WHERE MaKhungGio=?""",c["MaCTDP"],c["MaKhungGio"])[0]
        db.execute("""UPDATE ThueThemGio SET MaNV_Duyet=?,DonGiaGio=?,GioTraCu=?,GioTraMoi=?,
                       TrangThaiYeuCau='DA_DUYET',ThoiGianCapNhat=? WHERE MaTTG=?""",
                   (ma_nv,gia,gio_cu,gio_moi,moc,ma_yc))
        phi=mot(db,"SELECT PhuPhi FROM ThueThemGio WHERE MaTTG=?",ma_yc)[0]
        if phi==0:
            bat_buoc(_ap_dung_them_gio(db,ma_yc,moc),"Không áp dụng được gia hạn")
        else:
            bat_buoc(ma_gd,"Cần mã giao dịch cho khoản phụ phí")
            _tao_giao_dich(db,ma_gd,d,THU_THEM,phi,moc,them=ma_yc)
            _ket_qua_yc(db,ma_yc,THU_THEM,"CHO_GIAO_DICH",moc,"Chờ thanh toán phụ phí")


def thu_lai_them_gio(db, ma_yc, ma_gd, moc):
    with ghi(db):
        t=mot(db,"SELECT * FROM ThueThemGio WHERE MaTTG=?",ma_yc)
        bat_buoc(t and t["TrangThaiYeuCau"]=="CHO_GIAO_DICH" and t["PhuPhi"]>0,
                 "Yêu cầu không còn chờ thanh toán")
        failed=mot(db,"""SELECT 1 FROM ThanhToan WHERE MaTTG=? AND TrangThaiThanhToan='THAT_BAI'
                          AND TrangThaiDoiSoat='DA_KHOP'""",ma_yc)
        active=mot(db,"SELECT 1 FROM ThanhToan WHERE MaTTG=? AND TrangThaiThanhToan<>'THAT_BAI'",ma_yc)
        bat_buoc(failed and not active,"Chỉ thu lại sau khi lần thu trước thất bại và đã khớp")
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",t["MaDatPhong"])
        c=mot(db,"SELECT * FROM CT_DatPhong WHERE MaCTDP=?",t["MaCTDP"])
        bat_buoc(d["TrangThaiDatPhong"]=="DANG_LUU_TRU" and c["NgayCheckOut"]==t["GioTraCu"]
                 and t["GioTraMoi"]>moc and _slot_duoc_ap_dung(db,c,c["MaPhong"],t["GioTraCu"],t["GioTraMoi"],moc),
                 "Khung giờ gia hạn không còn hiệu lực")
        _tao_giao_dich(db,ma_gd,d,THU_THEM,t["PhuPhi"],moc,them=ma_yc)


def xu_ly_doi_huy(db,ma_yc,ma_nv,moc,*,chap_thuan,ly_do=None,ma_gd=None):
    with ghi(db):
        y=mot(db,"SELECT * FROM YeuCauDoiHuy WHERE MaYeuCau=?",ma_yc)
        bat_buoc(y and y["TrangThaiYeuCau"]=="CHO_DUYET","Yêu cầu đổi/hủy không còn chờ duyệt")
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",y["MaDatPhong"])
        co_quyen(db,ma_nv,d["MaChiNhanh"],"DUYET_YEU_CAU")
        db.execute("UPDATE YeuCauDoiHuy SET MaNV_Duyet=? WHERE MaYeuCau=?",(ma_nv,ma_yc))
        if not chap_thuan:
            bat_buoc(ly_do and ly_do.strip(),"Cần lý do từ chối")
            _ket_qua_yc(db,ma_yc,THU_DOI,"TU_CHOI",moc,ly_do)
            return
        c=mot(db,"SELECT * FROM CT_DatPhong WHERE MaCTDP=?",y["MaCTDP"])
        bat_buoc(d["TrangThaiDatPhong"]=="DA_XAC_NHAN" and moc<c["NgayCheckIn"],
                 "Chỉ duyệt đơn đã xác nhận và khách chưa tới giờ nhận")
        if y["LoaiYeuCau"]=="HUY":
            bat_buoc(not mot(db,"""SELECT 1 FROM CT_DatPhong
                      WHERE MaDatPhong=? AND NgayCheckIn<=?""",d["MaDatPhong"],moc),
                     "Đơn có phòng đã đến giờ nhận")
            tien=-mot(db,"SELECT TienDaThanhToan FROM v_SoDuDatPhong WHERE MaDatPhong=?",d["MaDatPhong"])[0]
        else:
            gia,so_luong=bao_gia(db,y["MaPhongMoi"],y["MaKhungGioMoi"],y["NgayCheckInMoi"],y["NgayCheckOutMoi"])
            bat_buoc(moc<y["NgayCheckInMoi"] and _slot_duoc_ap_dung(db,c,y["MaPhongMoi"],y["NgayCheckInMoi"],
                                                                y["NgayCheckOutMoi"],moc),
                     "Khung giờ thay thế không còn phù hợp")
            tien=so_tien_thue(db,gia["GiaThue"],so_luong)-c["TienPhong"]
        db.execute("UPDATE YeuCauDoiHuy SET KhoanDieuChinh=? WHERE MaYeuCau=?",(tien,ma_yc))
        _ket_qua_yc(db,ma_yc,THU_DOI,"DA_DUYET",moc,"Đã chấp thuận yêu cầu")
        if tien:
            bat_buoc(ma_gd,"Cần mã giao dịch để thu hoặc hoàn")
            _tao_giao_dich(db,ma_gd,d,THU_DOI if tien>0 else HOAN,abs(tien),moc,doi_huy=ma_yc)
            _ket_qua_yc(db,ma_yc,THU_DOI,"CHO_GIAO_DICH",moc,"Chờ thu hoặc hoàn")
        else:
            bat_buoc(_ap_dung_doi_huy(db,ma_yc,moc),"Điều kiện áp dụng đã thay đổi")


def nhan_phong(db,ma_don,ma_nv,moc):
    with ghi(db):
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",ma_don)
        bat_buoc(d and d["TrangThaiDatPhong"]=="DA_XAC_NHAN","Đơn chưa sẵn sàng nhận phòng")
        co_quyen(db,ma_nv,d["MaChiNhanh"],"NHAN_TRA_PHONG")
        db.execute("UPDATE DatPhong SET ThoiDiemNhanThucTe=? WHERE MaDatPhong=?",(moc,ma_don))
        _cap_nhat_luot(db,ma_don,"DANG_LUU_TRU",moc)
        db.execute("""UPDATE Phong SET TrangThaiPhong='DANG_O'
                      WHERE MaPhong IN (SELECT MaPhong FROM CT_DatPhong WHERE MaDatPhong=?)
                        AND TrangThaiPhong IN ('TRONG','DA_DAT')""", (ma_don,))


def tra_phong(db,ma_don,ma_nv,moc,ma_gd=None):
    with ghi(db):
        d=mot(db,"SELECT * FROM DatPhong WHERE MaDatPhong=?",ma_don)
        bat_buoc(d and d["TrangThaiDatPhong"]=="DANG_LUU_TRU","Đơn chưa ở trạng thái đang lưu trú")
        co_quyen(db,ma_nv,d["MaChiNhanh"],"NHAN_TRA_PHONG")
        db.execute("UPDATE DatPhong SET ThoiDiemTraThucTe=? WHERE MaDatPhong=?",(moc,ma_don))
        _cap_nhat_luot(db,ma_don,"DA_TRA_PHONG",moc)
        db.execute("""UPDATE Phong SET TrangThaiPhong='CAN_DON'
                      WHERE MaPhong IN (SELECT MaPhong FROM CT_DatPhong WHERE MaDatPhong=?)
                        AND TrangThaiPhong='DANG_O'""", (ma_don,))
        du=mot(db,"SELECT SoDu FROM v_SoDuDatPhong WHERE MaDatPhong=?",ma_don)[0]
        if du:
            bat_buoc(ma_gd,"Cần mã giao dịch để quyết toán khi trả phòng")
            _tao_giao_dich(db,ma_gd,d,"THU_TRA_PHONG" if du>0 else HOAN,abs(du),moc)


def phan_cong_don(db,ma_pc,ma_nv_giao,ma_nv_lam,moc):
    with ghi(db):
        pc=mot(db,"SELECT * FROM PhanCongDonDep WHERE MaPC=?",ma_pc)
        bat_buoc(pc and pc["TrangThaiDonDep"]=="CHO_PHAN_CONG","Phiếu không ở trạng thái chờ phân công")
        cn,tu,den=pc["MaChiNhanh"],pc["TuNgay"],pc["DenNgay"]
        co_quyen(db,ma_nv_giao,cn,"PHAN_CONG_DON")
        co_quyen(db,ma_nv_lam,cn,"XAC_NHAN_DON_DEP")
        ca=mot(db,"SELECT 1 FROM CaLamViec WHERE MaNV=? AND TuNgay<=? AND DenNgay>=?",
               ma_nv_lam,tu,den)
        bat_buoc(ca,"Nhân viên không có ca làm bao phủ lịch dọn")
        viec_trung=mot(db,"""SELECT 1 FROM PhanCongDonDep WHERE MaNV_ThucHien=? AND MaPC<>?
                        AND TrangThaiDonDep IN ('DA_PHAN_CONG','DANG_DON')
                        AND TuNgay<? AND ?<DenNgay""",ma_nv_lam,ma_pc,den,tu)
        don_trung=mot(db,"""SELECT 1 FROM v_LichDatPhong WHERE MaPhong=?
                        AND NgayCheckIn<? AND ?<NgayCheckOut AND
                        (TrangThaiDatPhong<>'CHO_THANH_TOAN' OR ThoiDiemHetHanGiuCho>?)""",
                      pc["MaPhong"],den,tu,moc)
        bat_buoc(not viec_trung and not don_trung,"Lịch dọn trùng với công việc hoặc lịch thuê")
        db.execute("""UPDATE PhanCongDonDep SET MaNV_PhanCong=?,MaNV_ThucHien=?,
                      TrangThaiDonDep='DA_PHAN_CONG',ThoiGianCapNhat=? WHERE MaPC=?""",
                   (ma_nv_giao,ma_nv_lam,moc,ma_pc))


def hoan_tat_don(db,ma_pc,ma_nv,moc):
    with ghi(db):
        pc=mot(db,"SELECT * FROM PhanCongDonDep WHERE MaPC=?",ma_pc)
        bat_buoc(pc and pc["TrangThaiDonDep"] in ("DA_PHAN_CONG","DANG_DON")
                 and pc["MaNV_ThucHien"]==ma_nv and moc>=pc["TuNgay"],
                 "Phiếu chưa thực hiện hoặc nhân viên không được giao")
        co_quyen(db,ma_nv,pc["MaChiNhanh"],"XAC_NHAN_DON_DEP")
        db.execute("UPDATE PhanCongDonDep SET TrangThaiDonDep='HOAN_THANH',ThoiGianCapNhat=? WHERE MaPC=?",
                   (moc,ma_pc))
        if not mot(db,"""SELECT 1 FROM PhanCongDonDep WHERE MaPhong=? AND TrangThaiDonDep<>'HOAN_THANH'
                         AND TuNgay<=? AND ?<DenNgay""",pc["MaPhong"],moc,moc):
            db.execute("UPDATE Phong SET TrangThaiPhong='TRONG' WHERE MaPhong=? AND TrangThaiPhong IN ('CAN_DON','DANG_DON')",
                       (pc["MaPhong"],))
