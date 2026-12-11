"""Chạy website TH Homestay trên máy cá nhân với SQLite."""
import argparse
from collections import deque
from contextlib import closing
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from threading import Event, Lock, Thread, Timer
import time
from urllib.parse import urlsplit
import webbrowser

from du_lieu import AMENITIES, ROOT, initialize
from gui_thu import configuration, work
from nghiep_vu import LoiNghiepVu, dong_giu_cho, ghi, mo_db
from nhan_vien_api import (ACTIONS, SESSION_SECONDS, AccessDenied, AuthenticationError, forgot,
    list_employees, login, logout, public_employee, require_action, reset_password, staff_dashboard,
    staff_update, who)
from quan_ly import chu, gio, rows, thao_tac

WEB = ROOT/"web"
STATIC = {
    "/":("index.html","text/html; charset=utf-8"), "/website.js":("website.js","text/javascript; charset=utf-8"),
    "/website.css":("website.css","text/css; charset=utf-8"),
    "/favicon.ico":("anh/favicon.ico","image/x-icon"),
}
for photo in (WEB/"anh").glob("*.webp"):
    STATIC[f"/anh/{photo.name}"] = (f"anh/{photo.name}","image/webp")
for font in (WEB/"fonts").glob("*.woff"):
    STATIC[f"/fonts/{font.name}"] = (f"fonts/{font.name}","font/woff")
PUBLIC_ACTIONS = {"search","lookup","booking","request","payment","cancel_payment","retry","support","support_lookup","review"}
STAFF_UPDATES = {"staff_edit","profile","branch_edit","room_edit","rate_edit","rate_schedule","score","resolve_reset",
                 "support_assign","ledger_note"}
COOKIE = "THSession"


def session_cookie(token="",max_age=0):
    return f"{COOKIE}={token}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict"


def boot(db,nv,mail_enabled):
    return {
        "clock":gio(db),"mailConfigured":mail_enabled,
        "branches":rows(db,"""SELECT c.*,count(p.MaPhong) AS SoPhong FROM ChiNhanh c
            LEFT JOIN Phong p USING(MaChiNhanh) GROUP BY c.MaChiNhanh ORDER BY c.MaChiNhanh"""),
        "types":rows(db,"SELECT * FROM LoaiPhong ORDER BY CASE MaLoaiPhong WHEN 'STD' THEN 0 WHEN 'STU' THEN 1 ELSE 2 END"),
        "amenities":AMENITIES,
        "employee":public_employee(nv) if nv else None,
    }


def run_action(db, data, token):
    action = chu(data,"action",40,can=True)
    data = {k:v for k,v in data.items() if k!="staff"}
    if action=="employees":
        return list_employees(db,chu(data,"branch",30,can=True)),None
    if action=="login":
        employee, session = login(db,data)
        logout(db,token)
        return employee,session_cookie(session,SESSION_SECONDS)
    if action=="logout":
        logout(db,token)
        return {},session_cookie()
    if action=="forgot":
        return forgot(db,data),None
    if action in ("lookup","payment","cancel_payment","payment_staff"):
        dong_giu_cho(db,gio(db))
    if action in PUBLIC_ACTIONS:
        return thao_tac(db,data),None
    nv = who(db,token)
    if action=="dashboard":
        if not nv:
            raise AuthenticationError("Vui lòng đăng nhập để mở bảng làm việc.")
        return staff_dashboard(db,nv,chu(data,"tab",20)),None
    if action not in ACTIONS:
        raise ValueError("Thao tác không hợp lệ.")
    operation = {"hotline_booking":"booking","payment_staff":"payment"}.get(action,action)
    if operation=="report":
        require_action(db,action,data,nv)
        return thao_tac(db,{**data,"staff":nv["MaNV"]}),None
    with ghi(db):
        nv = who(db,token)
        require_action(db,action,data,nv)
        if action in STAFF_UPDATES:
            return staff_update(db,data,nv),None
        return thao_tac(db,{**data,"action":operation,"staff":nv["MaNV"]}),None


class LocalServer(ThreadingHTTPServer):
    def __init__(self, address, database, smtp):
        super().__init__(address, Web)
        self.database = database
        self.smtp = smtp
        self.login_attempts = deque()
        self.attempt_lock = Lock()

    def rate_limit(self):
        with self.attempt_lock:
            current = time.monotonic()
            while self.login_attempts and self.login_attempts[0] <= current-60:
                self.login_attempts.popleft()
            if len(self.login_attempts)>=36:
                return False
            self.login_attempts.append(current)
            return True


class Web(BaseHTTPRequestHandler):
    def send_body(self,status,data,media,cookie=None,static=False):
        self.send_response(status)
        self.send_header("Content-Type",media)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","public, max-age=3600" if static else "no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie",cookie)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError,BrokenPipeError):
            pass

    def json(self,status,data,cookie=None):
        self.send_body(status,json.dumps(data,ensure_ascii=False).encode("utf8"),
                       "application/json; charset=utf-8",cookie)

    def error(self,status,message):
        self.json(status,{"error":message})

    def origin_ok(self):
        host = self.headers.get("Host","")
        accepted = {name+f":{self.server.server_port}" for name in ("127.0.0.1","localhost")}
        return host in accepted and self.headers.get("Origin") in (None,f"http://{host}")

    def session_token(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie","")).get(COOKIE)
            return cookie.value if cookie and len(cookie.value)<=80 else ""
        except CookieError:
            return ""

    def do_GET(self):
        if not self.origin_ok():
            self.error(HTTPStatus.FORBIDDEN,"Mở TH Homestay từ địa chỉ được ghi trong cửa sổ chạy web.")
            return
        path = urlsplit(self.path).path
        if path=="/api/bootstrap":
            with closing(mo_db(self.server.database)) as db:
                data = boot(db,who(db,self.session_token()),self.server.smtp is not None)
            self.json(HTTPStatus.OK,data)
        elif path in STATIC:
            relative,media = STATIC[path]
            file = WEB/relative
            if file.is_file():
                self.send_body(HTTPStatus.OK,file.read_bytes(),media,static=media.startswith(("image/","font/")))
            else:
                self.error(HTTPStatus.NOT_FOUND,"Không tìm thấy tệp.")
        else:
            self.error(HTTPStatus.NOT_FOUND,"Không tìm thấy đường dẫn.")

    def do_POST(self):
        if urlsplit(self.path).path!="/api/action":
            self.error(HTTPStatus.NOT_FOUND,"Không tìm thấy đường dẫn.")
            return
        if not self.origin_ok():
            self.error(HTTPStatus.FORBIDDEN,"Yêu cầu phải đến từ website TH Homestay.")
            return
        try:
            size = int(self.headers.get("Content-Length","0"))
            if self.headers.get_content_type()!="application/json" or not 0<size<=20000:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data,dict) or not isinstance(data.get("action"),str):
                raise ValueError()
        except (ValueError,UnicodeError):
            self.error(HTTPStatus.BAD_REQUEST,"Dữ liệu gửi lên chưa hợp lệ.")
            return
        if data["action"] in ("login","forgot") and not self.server.rate_limit():
            self.error(HTTPStatus.TOO_MANY_REQUESTS,"Vui lòng thử lại sau một phút.")
            return
        try:
            with closing(mo_db(self.server.database)) as db:
                result,cookie = run_action(db,data,self.session_token())
            self.json(HTTPStatus.OK,result,cookie)
        except AuthenticationError as err:
            self.error(HTTPStatus.UNAUTHORIZED,str(err))
        except AccessDenied as err:
            self.error(HTTPStatus.FORBIDDEN,str(err))
        except LoiNghiepVu as err:
            self.error(HTTPStatus.CONFLICT,str(err))
        except sqlite3.IntegrityError:
            self.error(HTTPStatus.CONFLICT,"Dữ liệu trùng hoặc xung đột với lịch hiện tại.")
        except (ValueError,TypeError,OverflowError):
            self.error(HTTPStatus.BAD_REQUEST,"Kiểm tra lại dữ liệu vừa nhập.")
        except (sqlite3.Error,OSError):
            self.log_error("Không truy cập được cơ sở dữ liệu.")
            self.error(HTTPStatus.INTERNAL_SERVER_ERROR,"Không truy cập được cơ sở dữ liệu.")


def main():
    parser = argparse.ArgumentParser(description="TH Homestay · Website đặt phòng")
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--data",type=Path,default=ROOT/"data"/"TH_Homestay.sqlite")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--reset-password",metavar="MA_NV")
    args = parser.parse_args()
    initialize(args.data)
    if args.reset_password:
        with closing(mo_db(args.data)) as db:
            reset_password(db,args.reset_password)
        print("Đã đặt lại mật khẩu theo vai trò của tài khoản.")
        return
    try:
        smtp = configuration(ROOT/".env")
        server = LocalServer(("127.0.0.1",args.port),args.data,smtp)
    except (ValueError,OSError) as err:
        parser.exit(1,f"Không khởi động được TH Homestay: {err}\n")
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"TH Homestay · {url}\nGiữ cửa sổ này mở. Nhấn Ctrl+C để dừng.",flush=True)
    if not smtp:
        print("Email xác nhận đang chờ cấu hình SMTP trong .env.",flush=True)
    stop = Event()
    worker = Thread(target=work,args=(args.data,smtp,stop),daemon=True)
    worker.start()
    if not args.no_browser:
        Timer(0.35,webbrowser.open,args=(url,)).start()
    try:
        with server:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        worker.join(timeout=13)


if __name__=="__main__":
    main()
