PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;

CREATE TABLE ChiNhanh (
    MaChiNhanh TEXT PRIMARY KEY,
    TenChiNhanh TEXT NOT NULL CHECK (length(trim(TenChiNhanh)) > 0),
    TenHomestay TEXT NOT NULL CHECK (length(trim(TenHomestay)) > 0),
    DiaChi TEXT NOT NULL,
    Hotline TEXT,
    ThongTinCSKH TEXT,
    TrangThai INTEGER NOT NULL DEFAULT 1 CHECK (TrangThai IN (0,1))
) STRICT;

CREATE TABLE LoaiPhong (
    MaLoaiPhong TEXT PRIMARY KEY,
    TenLoaiPhong TEXT NOT NULL UNIQUE,
    SucChua INTEGER NOT NULL CHECK (SucChua > 0),
    DienTich REAL CHECK (DienTich > 0),
    MoTa TEXT
) STRICT;

CREATE TABLE Phong (
    MaPhong TEXT PRIMARY KEY,
    MaChiNhanh TEXT NOT NULL REFERENCES ChiNhanh,
    MaLoaiPhong TEXT NOT NULL REFERENCES LoaiPhong,
    SoPhong TEXT NOT NULL,
    TenPhong TEXT NOT NULL,
    TrangThaiPhong TEXT NOT NULL DEFAULT 'TRONG'
        CHECK (TrangThaiPhong IN ('TRONG','DA_DAT','DANG_O','CAN_DON','DANG_DON','BAO_TRI')),
    MoTa TEXT,
    UNIQUE (MaChiNhanh, SoPhong),
    UNIQUE (MaPhong, MaChiNhanh)
) STRICT;

CREATE TABLE KhungGioGia (
    MaKhungGio TEXT PRIMARY KEY,
    MaPhong TEXT NOT NULL REFERENCES Phong,
    TenKhungGio TEXT NOT NULL,
    TuNgay TEXT NOT NULL,
    DenNgay TEXT NOT NULL,
    DonViGia TEXT NOT NULL CHECK (DonViGia IN ('GIO','DEM')),
    GiaThue INTEGER NOT NULL CHECK (GiaThue > 0),
    DonGiaGio INTEGER NOT NULL CHECK (DonGiaGio >= 0),
    ThoiGianCapNhat TEXT NOT NULL DEFAULT (datetime('now','+7 hours')),
    TheoLich INTEGER NOT NULL DEFAULT 0 CHECK (TheoLich IN (0,1)),
    CHECK (datetime(TuNgay) IS TuNgay AND datetime(DenNgay) IS DenNgay AND TuNgay < DenNgay),
    UNIQUE (MaKhungGio, MaPhong)
) STRICT;

CREATE TABLE KhachHang (
    MaKH TEXT PRIMARY KEY,
    HoTen TEXT NOT NULL CHECK (length(trim(HoTen)) > 0),
    SoDienThoai TEXT NOT NULL CHECK (length(SoDienThoai) BETWEEN 9 AND 20
                                     AND SoDienThoai NOT GLOB '*[^0-9]*'),
    Email TEXT COLLATE NOCASE CHECK (Email LIKE '%_@_%._%' AND Email NOT LIKE '% %'),
    CCCD TEXT
) STRICT;

CREATE TABLE VaiTro (
    MaVaiTro TEXT PRIMARY KEY,
    TenVaiTro TEXT NOT NULL UNIQUE,
    MoTa TEXT
) STRICT;

CREATE TABLE Quyen (
    MaQuyen TEXT PRIMARY KEY,
    TenQuyen TEXT NOT NULL UNIQUE,
    MoTa TEXT
) STRICT;

CREATE TABLE PhanQuyen (
    MaVaiTro TEXT NOT NULL REFERENCES VaiTro,
    MaQuyen TEXT NOT NULL REFERENCES Quyen,
    PRIMARY KEY (MaVaiTro, MaQuyen)
) STRICT;

CREATE TABLE NhanVien (
    MaNV TEXT PRIMARY KEY,
    MaChiNhanh TEXT NOT NULL REFERENCES ChiNhanh,
    MaVaiTro TEXT NOT NULL REFERENCES VaiTro,
    HoTenNV TEXT NOT NULL,
    SoDienThoai TEXT,
    TenDangNhap TEXT NOT NULL COLLATE NOCASE UNIQUE,
    MatKhauHash TEXT,
    TrangThaiLamViec TEXT NOT NULL DEFAULT 'DANG_LAM'
        CHECK (TrangThaiLamViec IN ('DANG_LAM','NGUNG_LAM')),
    UNIQUE (MaNV, MaChiNhanh)
) STRICT;

CREATE TABLE CaLamViec (
    MaCa TEXT PRIMARY KEY,
    MaNV TEXT NOT NULL REFERENCES NhanVien,
    TuNgay TEXT NOT NULL,
    DenNgay TEXT NOT NULL,
    CHECK (datetime(TuNgay) IS TuNgay AND datetime(DenNgay) IS DenNgay AND TuNgay < DenNgay)
) STRICT;

CREATE TABLE DatPhong (
    MaDatPhong TEXT PRIMARY KEY,
    MaChiNhanh TEXT NOT NULL REFERENCES ChiNhanh,
    MaKH TEXT NOT NULL REFERENCES KhachHang,
    MaNV TEXT,
    KenhDat TEXT NOT NULL CHECK (KenhDat IN ('ONLINE','HOTLINE')),
    NgayDat TEXT NOT NULL,
    TrangThaiDatPhong TEXT NOT NULL DEFAULT 'CHO_THANH_TOAN'
        CHECK (TrangThaiDatPhong IN ('CHO_THANH_TOAN','DA_XAC_NHAN','DANG_LUU_TRU',
                                     'DA_TRA_PHONG','DA_HUY','HET_HAN_GIU_CHO')),
    ThoiDiemHetHanGiuCho TEXT,
    ThoiDiemNhanThucTe TEXT,
    ThoiDiemTraThucTe TEXT,
    ThoiGianCapNhat TEXT NOT NULL,
    CHECK (KenhDat <> 'HOTLINE' OR MaNV IS NOT NULL),
    CHECK (datetime(NgayDat) IS NgayDat AND datetime(ThoiGianCapNhat) IS ThoiGianCapNhat
           AND NgayDat <= ThoiGianCapNhat),
    CHECK (datetime(ThoiDiemHetHanGiuCho) IS ThoiDiemHetHanGiuCho
           AND (ThoiDiemHetHanGiuCho IS NULL OR NgayDat < ThoiDiemHetHanGiuCho)),
    CHECK (TrangThaiDatPhong <> 'CHO_THANH_TOAN' OR
           (ThoiDiemHetHanGiuCho IS NOT NULL AND ThoiDiemHetHanGiuCho > ThoiGianCapNhat)),
    CHECK (datetime(ThoiDiemNhanThucTe) IS ThoiDiemNhanThucTe
           AND datetime(ThoiDiemTraThucTe) IS ThoiDiemTraThucTe),
    CHECK (ThoiDiemTraThucTe IS NULL OR (ThoiDiemNhanThucTe IS NOT NULL
           AND ThoiDiemTraThucTe >= ThoiDiemNhanThucTe)),
    CHECK (TrangThaiDatPhong NOT IN ('DANG_LUU_TRU','DA_TRA_PHONG') OR ThoiDiemNhanThucTe IS NOT NULL),
    CHECK (TrangThaiDatPhong <> 'DA_TRA_PHONG' OR ThoiDiemTraThucTe IS NOT NULL),
    FOREIGN KEY (MaNV, MaChiNhanh) REFERENCES NhanVien (MaNV, MaChiNhanh),
    UNIQUE (MaDatPhong, MaChiNhanh),
    UNIQUE (MaDatPhong, MaKH)
) STRICT;

CREATE TABLE CT_DatPhong (
    MaCTDP TEXT PRIMARY KEY,
    MaDatPhong TEXT NOT NULL,
    MaChiNhanh TEXT NOT NULL,
    MaPhong TEXT NOT NULL,
    MaKhungGio TEXT NOT NULL,
    NgayCheckIn TEXT NOT NULL,
    NgayCheckOut TEXT NOT NULL,
    DonViGia TEXT NOT NULL CHECK (DonViGia IN ('GIO','DEM')),
    GiaThue INTEGER NOT NULL CHECK (GiaThue > 0),
    SoDonViThue REAL NOT NULL CHECK (SoDonViThue > 0),
    TienPhong INTEGER GENERATED ALWAYS AS (CAST(round(GiaThue * SoDonViThue) AS INTEGER)) STORED,
    ThoiGianCapNhat TEXT NOT NULL,
    CHECK (datetime(NgayCheckIn) IS NgayCheckIn AND datetime(NgayCheckOut) IS NgayCheckOut
           AND NgayCheckIn < NgayCheckOut AND datetime(ThoiGianCapNhat) IS ThoiGianCapNhat),
    FOREIGN KEY (MaDatPhong, MaChiNhanh) REFERENCES DatPhong (MaDatPhong, MaChiNhanh),
    FOREIGN KEY (MaPhong, MaChiNhanh) REFERENCES Phong (MaPhong, MaChiNhanh),
    FOREIGN KEY (MaKhungGio, MaPhong) REFERENCES KhungGioGia (MaKhungGio, MaPhong),
    UNIQUE (MaCTDP, MaDatPhong)
) STRICT;

CREATE TABLE YeuCauDoiHuy (
    MaYeuCau TEXT PRIMARY KEY,
    MaDatPhong TEXT NOT NULL,
    MaChiNhanh TEXT NOT NULL,
    MaCTDP TEXT NOT NULL,
    LoaiYeuCau TEXT NOT NULL CHECK (LoaiYeuCau IN ('DOI','HUY')),
    MaNV_Duyet TEXT,
    MaPhongMoi TEXT,
    MaKhungGioMoi TEXT,
    NgayCheckInMoi TEXT,
    NgayCheckOutMoi TEXT,
    SoDonViMoi REAL CHECK (SoDonViMoi > 0),
    LyDo TEXT,
    KetQuaYeuCau TEXT,
    KhoanDieuChinh INTEGER,
    NgayYeuCau TEXT NOT NULL,
    ThoiGianCapNhat TEXT NOT NULL,
    TrangThaiYeuCau TEXT NOT NULL DEFAULT 'CHO_DUYET'
        CHECK (TrangThaiYeuCau IN ('CHO_DUYET','TU_CHOI','DA_DUYET','CHO_GIAO_DICH','DA_AP_DUNG','CAN_DOI_SOAT')),
    CHECK (datetime(NgayYeuCau) IS NgayYeuCau AND datetime(ThoiGianCapNhat) IS ThoiGianCapNhat
           AND NgayYeuCau <= ThoiGianCapNhat),
    CHECK (LoaiYeuCau <> 'HUY' OR (length(trim(coalesce(LyDo,''))) > 0
           AND MaPhongMoi IS NULL AND MaKhungGioMoi IS NULL
           AND NgayCheckInMoi IS NULL AND NgayCheckOutMoi IS NULL AND SoDonViMoi IS NULL)),
    CHECK (LoaiYeuCau <> 'DOI' OR (MaPhongMoi IS NOT NULL AND MaKhungGioMoi IS NOT NULL
           AND NgayCheckInMoi IS NOT NULL AND NgayCheckOutMoi IS NOT NULL AND SoDonViMoi IS NOT NULL
           AND datetime(NgayCheckInMoi) IS NgayCheckInMoi AND datetime(NgayCheckOutMoi) IS NgayCheckOutMoi
           AND NgayCheckInMoi < NgayCheckOutMoi)),
    CHECK (TrangThaiYeuCau = 'CHO_DUYET' OR MaNV_Duyet IS NOT NULL),
    FOREIGN KEY (MaDatPhong, MaChiNhanh) REFERENCES DatPhong (MaDatPhong, MaChiNhanh),
    FOREIGN KEY (MaCTDP, MaDatPhong) REFERENCES CT_DatPhong (MaCTDP, MaDatPhong),
    FOREIGN KEY (MaNV_Duyet, MaChiNhanh) REFERENCES NhanVien (MaNV, MaChiNhanh),
    FOREIGN KEY (MaPhongMoi, MaChiNhanh) REFERENCES Phong (MaPhong, MaChiNhanh),
    FOREIGN KEY (MaKhungGioMoi, MaPhongMoi) REFERENCES KhungGioGia (MaKhungGio, MaPhong),
    UNIQUE (MaYeuCau, MaDatPhong)
) STRICT;

CREATE TABLE ThueThemGio (
    MaTTG TEXT PRIMARY KEY,
    MaCTDP TEXT NOT NULL,
    MaDatPhong TEXT NOT NULL,
    MaChiNhanh TEXT NOT NULL,
    MaNV_Duyet TEXT,
    SoPhutThem INTEGER NOT NULL CHECK (SoPhutThem > 0),
    SoGioThem REAL GENERATED ALWAYS AS (round(SoPhutThem / 60.0, 2)) VIRTUAL,
    DonGiaGio INTEGER CHECK (DonGiaGio >= 0),
    PhuPhi INTEGER GENERATED ALWAYS AS (CAST(round(SoPhutThem * DonGiaGio / 60.0) AS INTEGER)) STORED,
    GioTraCu TEXT,
    GioTraMoi TEXT,
    NgayYeuCau TEXT NOT NULL,
    ThoiGianCapNhat TEXT NOT NULL,
    KetQuaYeuCau TEXT,
    TrangThaiYeuCau TEXT NOT NULL DEFAULT 'CHO_DUYET'
        CHECK (TrangThaiYeuCau IN ('CHO_DUYET','TU_CHOI','DA_DUYET','CHO_GIAO_DICH','DA_AP_DUNG','CAN_DOI_SOAT')),
    CHECK (datetime(NgayYeuCau) IS NgayYeuCau AND datetime(ThoiGianCapNhat) IS ThoiGianCapNhat
           AND NgayYeuCau <= ThoiGianCapNhat),
    CHECK (TrangThaiYeuCau = 'CHO_DUYET' OR MaNV_Duyet IS NOT NULL),
    CHECK (TrangThaiYeuCau NOT IN ('DA_DUYET','CHO_GIAO_DICH','DA_AP_DUNG','CAN_DOI_SOAT')
           OR (DonGiaGio IS NOT NULL AND GioTraCu IS NOT NULL
           AND datetime(GioTraCu) IS GioTraCu
           AND datetime(GioTraCu, '+' || SoPhutThem || ' minutes') IS GioTraMoi)),
    FOREIGN KEY (MaCTDP, MaDatPhong) REFERENCES CT_DatPhong (MaCTDP, MaDatPhong),
    FOREIGN KEY (MaDatPhong, MaChiNhanh) REFERENCES DatPhong (MaDatPhong, MaChiNhanh),
    FOREIGN KEY (MaNV_Duyet, MaChiNhanh) REFERENCES NhanVien (MaNV, MaChiNhanh),
    UNIQUE (MaTTG, MaDatPhong)
) STRICT;

CREATE TABLE ThanhToan (
    MaGiaoDich TEXT PRIMARY KEY,
    MaGiaoDichCong TEXT UNIQUE,
    MaDatPhong TEXT NOT NULL,
    MaChiNhanh TEXT NOT NULL,
    MaYeuCauDoiHuy TEXT,
    MaTTG TEXT,
    PhuongThucThanhToan TEXT CHECK (PhuongThucThanhToan IN ('CHUYEN_KHOAN','VI_DIEN_TU','THE')),
    SoTien INTEGER NOT NULL CHECK (SoTien > 0),
    LoaiGiaoDich TEXT NOT NULL
        CHECK (LoaiGiaoDich IN ('THU_DAT_PHONG','THU_DOI_PHONG','THU_THEM_GIO','THU_TRA_PHONG','HOAN_TIEN')),
    TrangThaiThanhToan TEXT NOT NULL DEFAULT 'CHO_XU_LY'
        CHECK (TrangThaiThanhToan IN ('CHO_XU_LY','THANH_CONG','THAT_BAI')),
    TrangThaiDoiSoat TEXT NOT NULL DEFAULT 'CHO_DOI_SOAT'
        CHECK (TrangThaiDoiSoat IN ('CHO_DOI_SOAT','DA_KHOP','CAN_DOI_SOAT')),
    ThoiDiemGiaoDich TEXT,
    ThoiGianCapNhat TEXT NOT NULL,
    GhiChuDoiSoat TEXT,
    CHECK ((LoaiGiaoDich = 'THU_THEM_GIO') = (MaTTG IS NOT NULL)),
    CHECK (MaYeuCauDoiHuy IS NULL OR LoaiGiaoDich IN ('THU_DOI_PHONG','HOAN_TIEN')),
    CHECK (LoaiGiaoDich <> 'THU_DOI_PHONG' OR MaYeuCauDoiHuy IS NOT NULL),
    CHECK (datetime(ThoiDiemGiaoDich) IS ThoiDiemGiaoDich AND datetime(ThoiGianCapNhat) IS ThoiGianCapNhat),
    CHECK (TrangThaiThanhToan = 'CHO_XU_LY' OR ThoiDiemGiaoDich IS NOT NULL),
    FOREIGN KEY (MaDatPhong, MaChiNhanh) REFERENCES DatPhong (MaDatPhong, MaChiNhanh),
    FOREIGN KEY (MaTTG, MaDatPhong) REFERENCES ThueThemGio (MaTTG, MaDatPhong),
    FOREIGN KEY (MaYeuCauDoiHuy, MaDatPhong) REFERENCES YeuCauDoiHuy (MaYeuCau, MaDatPhong),
    UNIQUE (MaGiaoDich, MaDatPhong)
) STRICT;

CREATE TABLE HoaDon (
    MaHoaDon TEXT PRIMARY KEY,
    MaDatPhong TEXT NOT NULL,
    MaGiaoDich TEXT NOT NULL UNIQUE,
    NgayXuat TEXT NOT NULL,
    TienPhong INTEGER NOT NULL CHECK (TienPhong >= 0),
    PhiThemGio INTEGER NOT NULL CHECK (PhiThemGio >= 0),
    TongTien INTEGER GENERATED ALWAYS AS (TienPhong + PhiThemGio) STORED,
    TienDaThanhToan INTEGER NOT NULL,
    SoDu INTEGER GENERATED ALWAYS AS (TienPhong + PhiThemGio - TienDaThanhToan) STORED,
    ThongTinNhanPhong TEXT,
    CHECK (datetime(NgayXuat) IS NgayXuat),
    FOREIGN KEY (MaGiaoDich, MaDatPhong) REFERENCES ThanhToan (MaGiaoDich, MaDatPhong)
) STRICT;

CREATE TABLE YeuCauHoTro (
    MaHoTro TEXT PRIMARY KEY,
    MaKH TEXT REFERENCES KhachHang,
    MaDatPhong TEXT REFERENCES DatPhong,
    MaNV TEXT REFERENCES NhanVien,
    SoDienThoai TEXT,
    NoiDungCSKH TEXT NOT NULL CHECK (length(trim(NoiDungCSKH)) > 0),
    ThoiGianGui TEXT NOT NULL,
    KetQuaYeuCau TEXT,
    TrangThai TEXT NOT NULL DEFAULT 'MOI_GUI' CHECK (TrangThai IN
        ('MOI_GUI','DANG_XU_LY','CHUYEN_CAP','DA_GIAI_QUYET')),
    CHECK (MaKH IS NOT NULL OR MaDatPhong IS NOT NULL OR length(trim(coalesce(SoDienThoai,''))) > 0),
    CHECK (datetime(ThoiGianGui) IS ThoiGianGui),
    FOREIGN KEY (MaDatPhong, MaKH) REFERENCES DatPhong (MaDatPhong, MaKH)
) STRICT;

CREATE TABLE DanhGia (
    MaDG TEXT PRIMARY KEY,
    MaDatPhong TEXT NOT NULL,
    MaKH TEXT NOT NULL,
    DiemDanhGia INTEGER NOT NULL CHECK (DiemDanhGia BETWEEN 1 AND 5),
    NoiDungDanhGia TEXT,
    NgayDanhGia TEXT NOT NULL CHECK (datetime(NgayDanhGia) IS NgayDanhGia),
    FOREIGN KEY (MaDatPhong, MaKH) REFERENCES DatPhong (MaDatPhong, MaKH),
    UNIQUE (MaDatPhong, MaKH)
) STRICT;

CREATE TABLE PhanCongDonDep (
    MaPC TEXT PRIMARY KEY,
    MaPhong TEXT NOT NULL,
    MaChiNhanh TEXT NOT NULL,
    MaDatPhong TEXT,
    MaNV_PhanCong TEXT,
    MaNV_ThucHien TEXT,
    TuNgay TEXT NOT NULL,
    DenNgay TEXT NOT NULL,
    TinhTrangHuHai TEXT,
    TrangThaiDonDep TEXT NOT NULL DEFAULT 'CHO_PHAN_CONG'
        CHECK (TrangThaiDonDep IN ('CHO_PHAN_CONG','DA_PHAN_CONG','DANG_DON','HOAN_THANH','CAN_BAO_TRI')),
    HoanThanh INTEGER GENERATED ALWAYS AS (TrangThaiDonDep = 'HOAN_THANH') VIRTUAL,
    ThoiGianCapNhat TEXT NOT NULL,
    CHECK (datetime(TuNgay) IS TuNgay AND datetime(DenNgay) IS DenNgay AND TuNgay < DenNgay),
    CHECK (datetime(ThoiGianCapNhat) IS ThoiGianCapNhat),
    CHECK (TrangThaiDonDep NOT IN ('DA_PHAN_CONG','DANG_DON','HOAN_THANH') OR
           (MaNV_PhanCong IS NOT NULL AND MaNV_ThucHien IS NOT NULL)),
    FOREIGN KEY (MaPhong, MaChiNhanh) REFERENCES Phong (MaPhong, MaChiNhanh),
    FOREIGN KEY (MaDatPhong, MaChiNhanh) REFERENCES DatPhong (MaDatPhong, MaChiNhanh),
    FOREIGN KEY (MaNV_PhanCong, MaChiNhanh) REFERENCES NhanVien (MaNV, MaChiNhanh),
    FOREIGN KEY (MaNV_ThucHien, MaChiNhanh) REFERENCES NhanVien (MaNV, MaChiNhanh)
) STRICT;

CREATE TABLE LichChanPhong (
    MaChan TEXT PRIMARY KEY,
    MaPhong TEXT NOT NULL REFERENCES Phong,
    TuNgay TEXT NOT NULL,
    DenNgay TEXT NOT NULL,
    TrangThaiPhong TEXT NOT NULL CHECK (TrangThaiPhong IN ('CAN_DON','DANG_DON','BAO_TRI')),
    LyDo TEXT,
    CHECK (datetime(TuNgay) IS TuNgay AND datetime(DenNgay) IS DenNgay AND TuNgay < DenNgay)
) STRICT;

CREATE INDEX IX_Khach_LienHe ON KhachHang(SoDienThoai, Email);
CREATE INDEX IX_Don_Khach ON DatPhong(MaKH, NgayDat);
CREATE INDEX IX_Don_Ky ON DatPhong(MaChiNhanh, ThoiDiemNhanThucTe);
CREATE INDEX IX_CT_Lich ON CT_DatPhong(MaPhong, NgayCheckIn, NgayCheckOut);
CREATE INDEX IX_CT_Don ON CT_DatPhong(MaDatPhong);
CREATE INDEX IX_Gia_Lich ON KhungGioGia(MaPhong, DonViGia, TuNgay, DenNgay);
CREATE INDEX IX_ChanPhong_Lich ON LichChanPhong(MaPhong, TuNgay, DenNgay);
CREATE INDEX IX_DonDep_LichPhong ON PhanCongDonDep(MaPhong, TuNgay, DenNgay);
CREATE INDEX IX_DonDep_LichNV ON PhanCongDonDep(MaNV_ThucHien, TuNgay, DenNgay);
CREATE INDEX IX_GiaoDich_TheoDon ON ThanhToan(MaDatPhong, TrangThaiThanhToan);
CREATE INDEX IX_GiaoDich_Ky ON ThanhToan(MaChiNhanh, ThoiDiemGiaoDich);
CREATE UNIQUE INDEX UX_GiaoDich_DatPhong ON ThanhToan(MaDatPhong)
 WHERE LoaiGiaoDich='THU_DAT_PHONG' AND TrangThaiThanhToan <> 'THAT_BAI' AND TrangThaiDoiSoat <> 'CAN_DOI_SOAT';
CREATE UNIQUE INDEX UX_GiaoDich_ThemGio ON ThanhToan(MaTTG)
 WHERE MaTTG IS NOT NULL AND TrangThaiThanhToan <> 'THAT_BAI' AND TrangThaiDoiSoat <> 'CAN_DOI_SOAT';
CREATE UNIQUE INDEX UX_GiaoDich_DoiHuy ON ThanhToan(MaYeuCauDoiHuy)
 WHERE MaYeuCauDoiHuy IS NOT NULL AND TrangThaiThanhToan <> 'THAT_BAI' AND TrangThaiDoiSoat <> 'CAN_DOI_SOAT';
CREATE UNIQUE INDEX UX_DonDep_HieuLuc ON PhanCongDonDep(MaPhong,MaDatPhong)
 WHERE MaDatPhong IS NOT NULL AND TrangThaiDonDep <> 'HOAN_THANH';

CREATE VIEW v_LichDatPhong AS
SELECT c.MaCTDP,c.MaDatPhong,c.MaChiNhanh,c.MaPhong,c.NgayCheckIn,c.NgayCheckOut,
       d.TrangThaiDatPhong,d.ThoiDiemHetHanGiuCho
FROM CT_DatPhong c JOIN DatPhong d USING(MaDatPhong)
WHERE d.TrangThaiDatPhong IN ('CHO_THANH_TOAN','DA_XAC_NHAN','DANG_LUU_TRU');

CREATE VIEW v_KhungPhongBiChan AS
SELECT MaPhong,TuNgay,DenNgay,TrangThaiPhong FROM LichChanPhong
UNION ALL
SELECT MaPhong,TuNgay,DenNgay,
       CASE TrangThaiDonDep WHEN 'CAN_BAO_TRI' THEN 'BAO_TRI'
                            WHEN 'DANG_DON' THEN 'DANG_DON' ELSE 'CAN_DON' END
FROM PhanCongDonDep WHERE TrangThaiDonDep <> 'HOAN_THANH'
UNION ALL
SELECT MaPhong,'0001-01-01 00:00:00','9999-12-31 23:59:59',TrangThaiPhong
FROM Phong WHERE TrangThaiPhong IN ('CAN_DON','DANG_DON','BAO_TRI');

CREATE VIEW v_SoDuDatPhong AS
WITH TienGoc AS (SELECT MaDatPhong,sum(TienPhong) AS TienPhong FROM CT_DatPhong GROUP BY MaDatPhong),
Them AS (SELECT MaDatPhong,sum(PhuPhi) AS PhiThemGio FROM ThueThemGio
         WHERE TrangThaiYeuCau='DA_AP_DUNG' GROUP BY MaDatPhong),
ThuRong AS (SELECT MaDatPhong,sum(CASE LoaiGiaoDich WHEN 'HOAN_TIEN' THEN -SoTien ELSE SoTien END) AS TienDaThanhToan
            FROM ThanhToan WHERE TrangThaiThanhToan='THANH_CONG' AND TrangThaiDoiSoat='DA_KHOP' GROUP BY MaDatPhong),
Goc AS (
    SELECT d.MaDatPhong,d.MaChiNhanh,
           CASE WHEN d.TrangThaiDatPhong IN ('DA_HUY','HET_HAN_GIU_CHO') THEN 0 ELSE coalesce(g.TienPhong,0) END AS TienPhong,
           CASE WHEN d.TrangThaiDatPhong IN ('DA_HUY','HET_HAN_GIU_CHO') THEN 0 ELSE coalesce(t.PhiThemGio,0) END AS PhiThemGio,
           coalesce(r.TienDaThanhToan,0) AS TienDaThanhToan
    FROM DatPhong d LEFT JOIN TienGoc g USING(MaDatPhong) LEFT JOIN Them t USING(MaDatPhong)
                    LEFT JOIN ThuRong r USING(MaDatPhong)
)
SELECT *,TienPhong+PhiThemGio AS TongTien,TienPhong+PhiThemGio-TienDaThanhToan AS SoDu FROM Goc;

CREATE VIEW v_QuyenNhanVien AS
SELECT n.MaNV,n.MaChiNhanh,p.MaQuyen
FROM NhanVien n JOIN PhanQuyen p USING(MaVaiTro)
WHERE n.TrangThaiLamViec='DANG_LAM';

CREATE VIEW v_GiaoDichTheoKy AS
SELECT MaGiaoDich,MaDatPhong,MaChiNhanh,ThoiDiemGiaoDich,LoaiGiaoDich,SoTien,
       CASE LoaiGiaoDich WHEN 'HOAN_TIEN' THEN -SoTien ELSE SoTien END AS ThuRong
FROM ThanhToan WHERE TrangThaiThanhToan='THANH_CONG' AND TrangThaiDoiSoat='DA_KHOP';

CREATE TRIGGER KhungGia_KhongTrung_Them BEFORE INSERT ON KhungGioGia
WHEN EXISTS(SELECT 1 FROM KhungGioGia g WHERE g.MaPhong=NEW.MaPhong AND g.DonViGia=NEW.DonViGia AND g.TheoLich=NEW.TheoLich
            AND g.TuNgay<NEW.DenNgay AND NEW.TuNgay<g.DenNgay)
BEGIN SELECT RAISE(ABORT,'Khung giá chồng lấn'); END;

CREATE TRIGGER KhungGia_KhongTrung_Sua BEFORE UPDATE OF MaPhong,DonViGia,TuNgay,DenNgay,TheoLich ON KhungGioGia
WHEN EXISTS(SELECT 1 FROM KhungGioGia g WHERE g.MaPhong=NEW.MaPhong AND g.DonViGia=NEW.DonViGia AND g.TheoLich=NEW.TheoLich
            AND g.MaKhungGio<>OLD.MaKhungGio AND g.TuNgay<NEW.DenNgay AND NEW.TuNgay<g.DenNgay)
BEGIN SELECT RAISE(ABORT,'Khung giá chồng lấn'); END;

CREATE TRIGGER Don_Hotline_Quyen BEFORE INSERT ON DatPhong
WHEN NEW.KenhDat='HOTLINE' AND NOT EXISTS(
    SELECT 1 FROM v_QuyenNhanVien q WHERE q.MaNV=NEW.MaNV AND q.MaChiNhanh=NEW.MaChiNhanh
      AND q.MaQuyen='TAO_DON_HOTLINE')
BEGIN SELECT RAISE(ABORT,'Nhân viên cần quyền tạo đơn hotline tại chi nhánh'); END;

CREATE TRIGGER Don_ChuyenTrangThai BEFORE UPDATE OF TrangThaiDatPhong ON DatPhong
WHEN NEW.TrangThaiDatPhong<>OLD.TrangThaiDatPhong AND NOT (
    (OLD.TrangThaiDatPhong='CHO_THANH_TOAN' AND NEW.TrangThaiDatPhong IN ('DA_XAC_NHAN','DA_HUY','HET_HAN_GIU_CHO')) OR
    (OLD.TrangThaiDatPhong='DA_XAC_NHAN' AND NEW.TrangThaiDatPhong IN ('DANG_LUU_TRU','DA_HUY')) OR
    (OLD.TrangThaiDatPhong='DANG_LUU_TRU' AND NEW.TrangThaiDatPhong='DA_TRA_PHONG'))
BEGIN SELECT RAISE(ABORT,'Chuyển trạng thái đơn không hợp lệ'); END;

CREATE TRIGGER Don_XacNhan_ThuDatPhong BEFORE UPDATE OF TrangThaiDatPhong ON DatPhong
WHEN NEW.TrangThaiDatPhong='DA_XAC_NHAN' AND OLD.TrangThaiDatPhong='CHO_THANH_TOAN'
AND (OLD.ThoiDiemHetHanGiuCho<=NEW.ThoiGianCapNhat OR NOT EXISTS (
    SELECT 1 FROM ThanhToan g JOIN v_SoDuDatPhong v ON v.MaDatPhong=g.MaDatPhong
    WHERE g.MaDatPhong=NEW.MaDatPhong AND g.LoaiGiaoDich='THU_DAT_PHONG' AND
          g.TrangThaiThanhToan='THANH_CONG' AND g.TrangThaiDoiSoat='DA_KHOP' AND
          g.SoTien=v.TongTien AND g.ThoiDiemGiaoDich<OLD.ThoiDiemHetHanGiuCho))
BEGIN SELECT RAISE(ABORT,'Xác nhận cần giao dịch khớp và lượt giữ còn hạn'); END;

CREATE TRIGGER CT_Lich_Them BEFORE INSERT ON CT_DatPhong
WHEN EXISTS (SELECT 1 FROM v_LichDatPhong l WHERE l.MaPhong=NEW.MaPhong
             AND l.NgayCheckIn<NEW.NgayCheckOut AND NEW.NgayCheckIn<l.NgayCheckOut
             AND (l.TrangThaiDatPhong<>'CHO_THANH_TOAN' OR l.ThoiDiemHetHanGiuCho>NEW.ThoiGianCapNhat))
  OR EXISTS (SELECT 1 FROM v_KhungPhongBiChan l WHERE l.MaPhong=NEW.MaPhong
             AND l.TuNgay<NEW.NgayCheckOut AND NEW.NgayCheckIn<l.DenNgay)
BEGIN SELECT RAISE(ABORT,'Phòng bận hoặc bị chặn ở khung giờ yêu cầu'); END;

CREATE TRIGGER CT_Lich_Sua BEFORE UPDATE OF MaPhong,NgayCheckIn,NgayCheckOut ON CT_DatPhong
WHEN EXISTS (SELECT 1 FROM v_LichDatPhong l WHERE l.MaPhong=NEW.MaPhong AND l.MaCTDP<>OLD.MaCTDP
             AND l.NgayCheckIn<NEW.NgayCheckOut AND (CASE WHEN NEW.MaPhong=OLD.MaPhong AND NEW.NgayCheckIn=OLD.NgayCheckIn
                       AND NEW.NgayCheckOut>OLD.NgayCheckOut THEN OLD.NgayCheckOut ELSE NEW.NgayCheckIn END)<l.NgayCheckOut
             AND (l.TrangThaiDatPhong<>'CHO_THANH_TOAN' OR l.ThoiDiemHetHanGiuCho>NEW.ThoiGianCapNhat))
  OR EXISTS (SELECT 1 FROM v_KhungPhongBiChan l WHERE l.MaPhong=NEW.MaPhong
             AND l.TuNgay<NEW.NgayCheckOut AND (CASE WHEN NEW.MaPhong=OLD.MaPhong AND NEW.NgayCheckIn=OLD.NgayCheckIn
                       AND NEW.NgayCheckOut>OLD.NgayCheckOut THEN OLD.NgayCheckOut ELSE NEW.NgayCheckIn END)<l.DenNgay)
BEGIN SELECT RAISE(ABORT,'Phòng bận hoặc bị chặn ở khung giờ yêu cầu'); END;

CREATE TRIGGER HoaDon_GiaoDichHopLe BEFORE INSERT ON HoaDon
WHEN NOT EXISTS (
    SELECT 1 FROM ThanhToan g JOIN DatPhong d USING (MaDatPhong)
    WHERE g.MaGiaoDich=NEW.MaGiaoDich AND g.MaDatPhong=NEW.MaDatPhong AND g.TrangThaiThanhToan='THANH_CONG'
          AND g.TrangThaiDoiSoat='DA_KHOP' AND g.LoaiGiaoDich IN ('THU_DAT_PHONG','THU_THEM_GIO')
          AND ((g.LoaiGiaoDich='THU_DAT_PHONG' AND d.TrangThaiDatPhong IN ('DA_XAC_NHAN','DANG_LUU_TRU','DA_TRA_PHONG'))
               OR (g.LoaiGiaoDich='THU_THEM_GIO' AND EXISTS (
                   SELECT 1 FROM ThueThemGio t WHERE t.MaTTG=g.MaTTG AND t.TrangThaiYeuCau='DA_AP_DUNG'))))
BEGIN SELECT RAISE(ABORT,'Giao dịch chưa đủ điều kiện xuất hóa đơn'); END;

CREATE TRIGGER DanhGia_LuotDaTra_Them BEFORE INSERT ON DanhGia
WHEN NOT EXISTS(SELECT 1 FROM DatPhong d WHERE d.MaDatPhong=NEW.MaDatPhong AND d.MaKH=NEW.MaKH
                 AND d.TrangThaiDatPhong='DA_TRA_PHONG' AND NEW.NgayDanhGia>=d.ThoiDiemTraThucTe)
BEGIN SELECT RAISE(ABORT,'Đánh giá cần đúng khách và lượt đã trả phòng'); END;

CREATE TRIGGER DanhGia_LuotDaTra_Sua BEFORE UPDATE OF MaDatPhong,MaKH,NgayDanhGia ON DanhGia
WHEN NOT EXISTS(SELECT 1 FROM DatPhong d WHERE d.MaDatPhong=NEW.MaDatPhong AND d.MaKH=NEW.MaKH
                 AND d.TrangThaiDatPhong='DA_TRA_PHONG' AND NEW.NgayDanhGia>=d.ThoiDiemTraThucTe)
BEGIN SELECT RAISE(ABORT,'Đánh giá cần đúng khách và lượt đã trả phòng'); END;

COMMIT;
