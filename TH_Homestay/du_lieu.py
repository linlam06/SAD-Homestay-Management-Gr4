"""Dữ liệu khởi tạo cho TH Homestay. Dữ liệu vận hành nằm trong SQLite trên máy chạy."""
import hashlib
import hmac
import secrets
from pathlib import Path
from contextlib import closing
from nghiep_vu import mo_db, ghi, mot
from quan_ly import khoi_tao, gio, cong_phut

ROOT = Path(__file__).resolve().parent
HOTLINE = "0929250443"
BRANCHES = [
    ("Võ Oanh","02 Võ Oanh, Bình Thạnh",8), ("Đường 12","10 Đường 12, Quận 2",5),
    ("Tô Ký","70 Tô Ký, Quận 10",5), ("Nguyễn Kiệm","470 Nguyễn Kiệm, Phú Nhuận",6),
    ("Nguyễn Văn Bảo","12 Nguyễn Văn Bảo, Gò Vấp",7),
]
TYPES = {
    "STD": ("Tiêu chuẩn",2,24,"Phòng đôi có cửa sổ, góc đọc sách và bàn làm việc.",450000,75000),
    "STU": ("Studio",2,32,"Phòng có bếp riêng và bàn ăn cạnh cửa sổ.",650000,95000),
    "DLX": ("Deluxe",4,45,"Phòng rộng có ban công, khu tiếp khách và bồn tắm.",890000,125000),
}
COMMON = ["Máy lạnh","Máy sấy tóc","Ổ điện rời","Wi-Fi","Cửa sổ","Tủ lạnh"]
AMENITIES = {k: COMMON+v for k,v in {
    "STD":["Ấm đun nước"],"STU":["Netflix","Bếp riêng","Máy giặt"],
    "DLX":["Máy sưởi","Netflix","Bếp riêng","Máy giặt","Bồn tắm","Ban công"]}.items()}
ROLES = {"NVLT":"Lễ tân","NVDD":"Nhân viên dọn dẹp","QLDP":"Quản lý đặt phòng","QLCN":"Quản lý chi nhánh"}
GRANTS = {
    "QLDP":["DUYET_YEU_CAU","NHAN_TRA_PHONG","DOI_SOAT"],
    "NVLT":["TAO_DON_HOTLINE","XU_LY_HO_TRO","DUYET_THEM_GIO","DOI_SOAT"],
    "NVDD":["XAC_NHAN_DON_DEP"],
    "QLCN":["PHAN_CONG_DON","XEM_BAO_CAO","XU_LY_HO_TRO","NHAN_TRA_PHONG"],
}
NAMES = [
    ("Minh Anh","Thanh Mai","Gia Huy","Ngọc Hà"),("Khánh Linh","Hải Yến","Đức Huy","Phương Thảo"),
    ("Hoài An","Quỳnh Chi","Minh Khôi","Trúc Lam"),
]
DEFAULTS = {"NVLT":"1111","NVDD":"2222","QLDP":"1111","QLCN":"1111"}

def password_hash(value, salt=None):
    salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", value.encode(), bytes.fromhex(salt), 180000)
    return salt+"$"+derived.hex()

def password_matches(value, saved):
    return bool(saved and hmac.compare_digest(password_hash(value,saved.split("$")[0]),saved))

def initialize(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(mo_db(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        if not mot(db,"SELECT 1 FROM sqlite_master WHERE type='table' AND name='ChiNhanh'"):
            db.executescript((ROOT/"database/schema.sql").read_text(encoding="utf8"))
        db.executescript((ROOT/"database/extensions.sql").read_text(encoding="utf8"))
        khoi_tao(db)
        with ghi(db):
            if mot(db,"SELECT 1 FROM ChiNhanh"):
                if not mot(db,"SELECT 1 FROM ChiNhanh WHERE TenHomestay='TH Homestay'"):
                    raise ValueError("Hãy chọn tệp dữ liệu mới cho TH Homestay.")
                return
            for role,name in ROLES.items():
                db.execute("INSERT INTO VaiTro VALUES (?,?,NULL)",(role,name))
                for grant in GRANTS[role]:
                    db.execute("INSERT OR IGNORE INTO Quyen VALUES (?,?,NULL)",(grant,grant))
                    db.execute("INSERT INTO PhanQuyen VALUES (?,?)",(role,grant))
            for key,(name,size,area,desc,_,_) in TYPES.items():
                db.execute("INSERT INTO LoaiPhong VALUES (?,?,?,?,?)",(key,name,size,area,desc))
            now = gio(db)
            for i,(name,address,count) in enumerate(BRANCHES,1):
                branch=f"CN{i:02}"
                db.execute("INSERT INTO ChiNhanh VALUES (?,?,?,?,?,?,?)",
                    (branch,f"CN{i} · {name}","TH Homestay",address,HOTLINE,None,int(i<=3)))
                for n in range(1,count+1):
                    kind = ("STD","STU","DLX")[(n-1)%3]
                    number = str(i*100+n)
                    room="P"+number
                    title,_,_,desc,night,hour=TYPES[kind]
                    db.execute("INSERT INTO Phong VALUES (?,?,?,?,?,?,?)",(room,branch,kind,number,
                         f"{title} {number}","TRONG",desc))
                    for unit,price in (("GIO",hour),("DEM",night)):
                        db.execute("""INSERT INTO KhungGioGia(MaKhungGio,MaPhong,TenKhungGio,TuNgay,DenNgay,
                            DonViGia,GiaThue,DonGiaGio,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?,?,?)""",
                           (room+unit,room,"Theo giờ" if unit=="GIO" else "Theo đêm",
                            "2020-01-01 00:00:00","2100-01-01 00:00:00",unit,price,hour,now))
                if i>3:
                    continue
                for (role,title),staff_name in zip(ROLES.items(),NAMES[i-1]):
                    uid=f"{branch}-{role}"
                    db.execute("""INSERT INTO NhanVien(MaNV,MaChiNhanh,MaVaiTro,HoTenNV,TenDangNhap,MatKhauHash)
                        VALUES (?,?,?,?,?,?)""",(uid,branch,role,staff_name,uid.lower(),password_hash(DEFAULTS[role])))
                # Phiếu bàn giao ban đầu; những phiếu sau do nhân viên/luồng trả phòng tạo.
                room = f"P{i*100+count}"
                db.execute("UPDATE Phong SET TrangThaiPhong='CAN_DON' WHERE MaPhong=?",(room,))
                db.execute("INSERT INTO CaLamViec VALUES (?,?,?,?)",
                    (branch+"-ca",branch+"-NVDD",cong_phut(now,-5),cong_phut(now,8*60)))
                db.execute("""INSERT INTO PhanCongDonDep(MaPC,MaPhong,MaChiNhanh,MaNV_PhanCong,MaNV_ThucHien,
                    TuNgay,DenNgay,TrangThaiDonDep,ThoiGianCapNhat) VALUES (?,?,?,?,?,?,?,'DA_PHAN_CONG',?)""",
                    (branch+"-ban-giao",room,branch,branch+"-QLCN",branch+"-NVDD",now,cong_phut(now,45),now))
