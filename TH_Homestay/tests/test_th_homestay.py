"""Kiểm tra các luồng có thể chạy khi tải nhánh về máy."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import socketserver
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import chay_web
from du_lieu import initialize
from gui_thu import process_email
from nghiep_vu import mo_db
from quan_ly import cong_phut


class SMTPReceiver(socketserver.StreamRequestHandler):
    """Máy nhận SMTP cục bộ để kiểm tra thư và người nhận trên đường truyền."""
    def handle(self):
        recipient = None
        self.wfile.write(b"220 test.local ESMTP\r\n")
        while line := self.rfile.readline():
            head = line.upper()
            if head.startswith(b"EHLO"):
                self.wfile.write(b"250 test.local\r\n")
            elif head.startswith(b"MAIL FROM:"):
                self.wfile.write(b"250 OK\r\n")
            elif head.startswith(b"RCPT TO:"):
                recipient = line.decode().split("<",1)[1].split(">",1)[0]
                self.wfile.write(b"250 OK\r\n")
            elif head.startswith(b"DATA"):
                self.wfile.write(b"354 Enter data\r\n")
                lines = []
                while (item:=self.rfile.readline()) and item!=b".\r\n":
                    lines.append(item[1:] if item.startswith(b"..") else item)
                self.server.received.append((recipient,BytesParser(policy=policy.default).parsebytes(b"".join(lines))))
                self.wfile.write(b"250 Accepted\r\n")
            elif head.startswith(b"QUIT"):
                self.wfile.write(b"221 Bye\r\n")
                return
            else:
                self.wfile.write(b"500 Unsupported\r\n")


class QuietWeb(chay_web.Web):
    def log_message(self,*args):
        pass


class HomestayTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name)/"th.sqlite"
        initialize(self.database)
        with closing(mo_db(self.database)) as db:
            self.now = chay_web.gio(db)
        for location in ("quan_ly.gio","chay_web.gio","nhan_vien_api.gio"):
            mock = patch(location,side_effect=lambda _db: self.now)
            mock.start()
            self.addCleanup(mock.stop)
        with patch.object(chay_web,"Web",QuietWeb):
            self.server = chay_web.LocalServer(("127.0.0.1",0),self.database,None)
        self.thread = Thread(target=self.server.serve_forever,kwargs={"poll_interval":.05},daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self,path,data=None,cookie=None,origin=None):
        conn = HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        headers = {"Content-Type":"application/json"}
        if cookie:
            headers["Cookie"] = cookie
        if origin:
            headers["Origin"] = origin
        try:
            conn.request("POST" if data else "GET",path,json.dumps(data).encode() if data else None,headers)
            res = conn.getresponse()
            body = res.read()
            value = json.loads(body) if res.headers.get_content_type()=="application/json" else body
            return res.status,value,res.headers
        finally:
            conn.close()

    def api(self,action,cookie=None,http=200,**data):
        code,value,headers = self.request("/api/action",{"action":action,**data},cookie)
        self.assertEqual(code,http,value)
        return value,headers

    def login(self,role,branch="CN01",password=None):
        _,headers = self.api("login",branch=branch,employee=f"{branch}-{role}",
                             password=password or ("2222" if role=="NVDD" else "1111"))
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly",cookie)
        self.assertIn("SameSite=Strict",cookie)
        return cookie.split(";",1)[0]

    def reserve(self,room="P101",start=None,end=None,action="booking",cookie=None,**extra):
        data = dict(name="Khách kiểm thử",phone="0900000001",email="Guest.Exact+TH@Gmail.com",
                    cccd="012345678901",guests="2",room=room,rate=room+"GIO",
                    start=start or cong_phut(self.now,10),end=end or cong_phut(self.now,80))
        return self.api(action,cookie,**(data|extra))[0]

    def pay(self,booking,cookie=None,staff=False,http=200):
        transaction = next(g for g in booking["payments"] if g["TrangThaiThanhToan"]=="CHO_XU_LY")
        return self.api("payment_staff" if staff else "payment",cookie,http=http,
            booking=booking["MaDatPhong"],contact=booking["Email"],id=transaction["MaGiaoDich"],
            method="VI_DIEN_TU")[0]

    def query(self,branch="CN01",start=None,end=None):
        return self.api("search",branch=branch,start=start or cong_phut(self.now,10),
                        end=end or cong_phut(self.now,80),unit="GIO")[0]

    def test_branch_inventory_and_gallery(self):
        code,config,_ = self.request("/api/bootstrap")
        self.assertEqual(code,200)
        self.assertEqual([(r["SoPhong"],r["TrangThai"]) for r in config["branches"]],
                         [(8,1),(5,1),(5,1),(6,0),(7,0)])
        self.assertEqual([b["DiaChi"] for b in config["branches"]],
            ["02 Võ Oanh, Bình Thạnh","10 Đường 12, Quận 2","70 Tô Ký, Quận 10",
             "470 Nguyễn Kiệm, Phú Nhuận","12 Nguyễn Văn Bảo, Gò Vấp"])
        self.assertTrue(all(b["Hotline"]=="0929250443" for b in config["branches"]))
        self.assertEqual(self.query("CN04"),[])
        self.reserve("P401",http=409)
        self.assertEqual(self.query()[-1]["KhaDung"],"CAN_DON")
        for room_type in ("std","stu","dlx"):
            photos = set()
            for i in range(1,9):
                status,photo,headers = self.request(f"/anh/{room_type}-{i}.webp")
                self.assertEqual(status,200)
                self.assertEqual(headers.get_content_type(),"image/webp")
                photos.add(sha256(photo).hexdigest())
            self.assertEqual(len(photos),8)
        self.assertEqual(self.request("/database/schema.sql")[0],404)
        initialize(self.database)
        self.assertEqual(self.query()[-1]["KhaDung"],"CAN_DON")

    def test_concurrent_hold_expiry_and_next_slot(self):
        requested = cong_phut(self.now,64)
        returned = cong_phut(self.now,124)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.request,"/api/action",dict(action="booking",name="Khách trùng giờ",
                phone=f"090000100{i}",email=f"local+{i}@gmail.com",cccd="012345678901",guests=2,room="P101",
                rate="P101GIO",start=requested,end=returned)) for i in range(2)]
            answers = [f.result() for f in futures]
        self.assertEqual(sorted(a[0] for a in answers),[200,409])
        booking = next(a[1] for a in answers if a[0]==200)
        self.assertEqual(booking["ThoiDiemHetHanGiuCho"],cong_phut(booking["NgayDat"],5))
        r = self.query(start=requested,end=returned)[0]
        self.assertFalse(r["ChoDat"])
        self.assertEqual(r["next"]["start"][:16],cong_phut(returned,1 if returned[-2:]!="00" else 0)[:16])
        self.now = booking["ThoiDiemHetHanGiuCho"]
        self.pay(booking,http=409)
        overdue,_ = self.api("lookup",booking=booking["MaDatPhong"],contact=booking["Email"])
        self.assertEqual(overdue["TrangThaiDatPhong"],"HET_HAN_GIU_CHO")
        self.assertTrue(self.query(start=requested,end=returned)[0]["ChoDat"])

    def test_cancel_pending_payment_releases_room(self):
        booking = self.reserve()
        creds = {"booking":booking["MaDatPhong"],"contact":booking["Email"]}
        transaction = booking["payments"][0]["MaGiaoDich"]
        result,_ = self.api("cancel_payment",**creds,id=transaction)
        self.assertEqual(result["booking"]["TrangThaiDatPhong"],"DA_HUY")
        self.assertEqual(result["booking"]["payments"][0]["TrangThaiThanhToan"],"THAT_BAI")
        self.assertIsNone(result["booking"]["mailStatus"])
        self.assertTrue(self.query()[0]["ChoDat"])

    def test_checkout_exact_gmail_and_mail_queue(self):
        booking = self.reserve(email="Guest.Exact+TH@Gmail.com")
        confirmed = self.pay(booking)["booking"]
        self.assertEqual(confirmed["TrangThaiDatPhong"],"DA_XAC_NHAN")
        txn = confirmed["payments"][0]
        self.api("payment",booking=booking["MaDatPhong"],contact=booking["Email"],id=txn["MaGiaoDich"],method="THE")
        self.api("lookup",booking=booking["MaDatPhong"],contact="guest.other@gmail.com",http=409)
        with socketserver.TCPServer(("127.0.0.1",0),SMTPReceiver) as smtp, closing(mo_db(self.database)) as db:
            smtp.received = []
            smtp_thread = Thread(target=smtp.serve_forever,kwargs={"poll_interval":.05},daemon=True)
            smtp_thread.start()
            try:
                config = {"HOST":"127.0.0.1","PORT":smtp.server_address[1],"SECURITY":"plain",
                          "FROM":"test-sender@example.test","USER":"","PASSWORD":""}
                self.assertTrue(process_email(db,config))
                self.assertFalse(process_email(db,config))
                self.assertEqual(len(smtp.received),1)
                recipient,mail = smtp.received[0]
                self.assertEqual(recipient,booking["Email"])
                self.assertEqual(str(mail["To"]),booking["Email"])
                body = mail.get_content()
                for line in ("Nhận phòng","Trả phòng",booking["MaDatPhong"],"02 Võ Oanh, Bình Thạnh"):
                    self.assertIn(line,body)
                self.assertNotIn("012345678901",body)
                self.assertIsNone(db.execute("SELECT CCCD FROM KhachHang").fetchone()[0])
            finally:
                smtp.shutdown()
        updated,_ = self.api("lookup",booking=booking["MaDatPhong"],contact=booking["Email"])
        self.assertEqual(updated["mailStatus"],"SENT")
        self.assertEqual(len(updated["invoices"]),1)

    def test_roles_forgot_and_branch_scope(self):
        code,_,_ = self.request("/api/action",{"action":"login"},origin="http://foreign.test")
        self.assertEqual(code,403)
        self.api("dashboard",staff="CN01-QLCN",http=401)
        self.api("login",branch="CN01",employee="CN01-NVLT",password="2222",http=401)
        reception = self.login("NVLT")
        cleaner = self.login("NVDD")
        manager = self.login("QLCN")
        self.api("dashboard",cleaner,tab="orders",http=403)
        clean,_ = self.api("dashboard",cleaner,tab="cleaning")
        self.assertEqual(len(clean["cleaning"]),1)
        self.assertEqual(clean["cleaning"][0]["MaNV_ThucHien"],"CN01-NVDD")
        self.api("score",reception,id="CN01-QLCN",score=10,bonus=50000,http=403)
        self.api("score",manager,id="CN02-NVLT",score=10,bonus=50000,http=403)
        self.reserve("P201",action="hotline_booking",cookie=reception,http=409)
        hotline = self.reserve("P102",action="hotline_booking",cookie=reception)
        self.assertEqual(hotline["KenhDat"],"HOTLINE")
        self.assertEqual(hotline["MaNV"],"CN01-NVLT")
        self.api("score",manager,id="CN01-NVLT",score=8.5,bonus=150000)
        data,_ = self.api("dashboard",reception,tab="hotline")
        self.assertEqual(data["score"],{"Diem":8.5,"Thuong":150000})
        self.api("forgot",branch="CN01",employee="CN01-NVLT")
        team,_ = self.api("dashboard",manager,tab="staff")
        self.assertTrue(any(n["NgayGui"] for n in team["staff"] if n["MaNV"]=="CN01-NVLT"))
        self.api("resolve_reset",manager,id="CN01-NVLT")
        self.api("dashboard",reception,http=401)
        self.login("NVLT")

    def test_checkin_extension_checkout_review_and_cleaning(self):
        start,end = cong_phut(self.now,10),cong_phut(self.now,80)
        b = self.pay(self.reserve(start=start,end=end))["booking"]
        code,credentials = b["MaDatPhong"],{"booking":b["MaDatPhong"],"contact":b["Email"]}
        mgr = self.login("QLDP")
        staff = self.login("NVLT")
        branch_mgr = self.login("QLCN")
        cleaner = self.login("NVDD")
        self.api("checkin",mgr,id=code,http=409)
        self.now=start
        self.api("checkin",mgr,id=code)
        d,_ = self.api("request",**credentials,kind="THEM_GIO",hours=1,detail=b["rooms"][0]["MaCTDP"])
        self.api("decision",staff,id=d["requests"][0]["MaYC"],decision="approve")
        d,_ = self.api("lookup",**credentials)
        paid = self.pay(d)["booking"]
        self.assertEqual(paid["rooms"][0]["NgayCheckOut"],cong_phut(end,60))
        self.api("checkout",mgr,id=code)
        self.api("review",**credentials,rating=5,note="Phòng sạch")
        work,_ = self.api("dashboard",branch_mgr,tab="cleaning")
        item = next(x for x in work["cleaning"] if x["MaPhong"]=="P101")
        self.api("assign",branch_mgr,id=item["MaPC"],assignee="CN01-NVDD",http=409)
        initial = next(x for x in work["cleaning"] if x["MaPhong"]=="P108")
        self.api("start_clean",cleaner,id=initial["MaPC"])
        self.api("done",cleaner,id=initial["MaPC"])
        self.api("assign",branch_mgr,id=item["MaPC"],assignee="CN01-NVDD")
        self.api("start_clean",cleaner,id=item["MaPC"])
        self.api("damage",cleaner,id=item["MaPC"],reason="Tay nắm cửa bị lỏng.")
        self.assertEqual(self.query()[0]["KhaDung"],"BAO_TRI")
        self.api("room_status",branch_mgr,id="P101",status="TRONG")
        self.assertEqual(self.query()[0]["KhaDung"],"TRONG")
        report,_ = self.api("report",branch_mgr,start=cong_phut(self.now,-20),end=cong_phut(self.now,20))
        self.assertEqual(report["visits"],1)
        self.assertEqual(report["reviews"][0]["DiemDanhGia"],5)

    def test_rate_schedule_and_immutable_booking_total(self):
        start,end = cong_phut(self.now,15),cong_phut(self.now,75)
        initial = self.reserve(start=start,end=end)
        manager = self.login("QLCN")
        d = dict(room="P101",label="Cuối tuần",unit="GIO",price="130000",extra="100000",start=start,end=end)
        self.api("rate_schedule",manager,**d)
        self.api("rate_schedule",manager,**d,http=409)
        exact = self.query(start=start,end=end)[0]
        self.assertEqual(exact["TongTien"],130000)
        self.assertIsNone(self.query(start=cong_phut(start,-5),end=end)[0]["TongTien"])
        confirmed = self.pay(initial)["booking"]
        self.assertEqual(confirmed["TongTien"],75000)
        self.assertEqual(confirmed["TrangThaiDatPhong"],"DA_XAC_NHAN")


if __name__=="__main__":
    unittest.main()
