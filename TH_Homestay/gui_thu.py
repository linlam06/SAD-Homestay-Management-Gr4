"""Gửi thư bằng SMTP sau khi giao dịch SQLite xác nhận lượt đặt."""
from contextlib import closing
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
import logging
import os
import smtplib
import ssl
import time

from nghiep_vu import dong_giu_cho, ghi, mo_db, mot
from quan_ly import chi_tiet, gio

LOGGER = logging.getLogger(__name__)


def configuration(path):
    values = {}
    if Path(path).is_file():
        for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("\"'")
    keys = ("HOST","PORT","SECURITY","USER","PASSWORD","FROM")
    values = {k:os.getenv("TH_SMTP_"+k,values.get("TH_SMTP_"+k,"")) for k in keys}
    if not values["HOST"] or not (values["FROM"] or values["USER"]):
        return None
    values["SECURITY"] = values["SECURITY"] or "starttls"
    if values["SECURITY"] not in ("ssl","starttls","plain"):
        raise ValueError("TH_SMTP_SECURITY cần là ssl, starttls hoặc plain.")
    if values["SECURITY"] == "plain" and values["HOST"] not in ("localhost","127.0.0.1","::1"):
        raise ValueError("SMTP từ xa cần bật TLS.")
    values["PORT"] = int(values["PORT"] or (465 if values["SECURITY"]=="ssl" else 587))
    values["FROM"] = values["FROM"] or values["USER"]
    return values


def format_time(value):
    return datetime.fromisoformat(value).strftime("%H:%M · %d/%m/%Y")


def message(booking, sender):
    lines = [f"Chào {booking['HoTen']},","",
             f"TH Homestay xác nhận mã đặt phòng {booking['MaDatPhong']}.",
             f"Chi nhánh: {booking['TenChiNhanh']}",
             f"Địa chỉ: {booking['DiaChi']}",""]
    for room in booking["rooms"]:
        lines.extend([f"Phòng: {room['TenPhong']}",f"Nhận phòng: {format_time(room['NgayCheckIn'])}",
                      f"Trả phòng: {format_time(room['NgayCheckOut'])}",""])
    lines.extend([f"Số khách: {booking['SoKhach']}",
                  f"Tổng tiền phòng: {booking['TongTien']:,}".replace(",",".")+" ₫",
                  "Thời gian theo giờ Việt Nam (UTC+7).",
                  "Vui lòng mang đầy đủ CCCD của 2 khách khi nhận phòng.",
                  f"Hotline: {booking['Hotline']}","",
                  "TH Homestay"])
    mail = EmailMessage()
    mail["From"] = formataddr(("TH Homestay",sender))
    mail["To"] = booking["Email"]
    mail["Subject"] = f"TH Homestay | Xác nhận đặt phòng {booking['MaDatPhong']}"
    mail["Message-ID"] = f"<{booking['MaDatPhong'].lower()}@{sender.rsplit('@',1)[-1]}>"
    mail.set_content("\n".join(lines))
    return mail


def send_mail(config, mail):
    context = ssl.create_default_context()
    args = (config["HOST"],config["PORT"])
    client = (smtplib.SMTP_SSL(*args,timeout=12,context=context) if config["SECURITY"]=="ssl"
              else smtplib.SMTP(*args,timeout=12))
    with client:
        if config["SECURITY"]=="starttls":
            client.starttls(context=context)
        if config["USER"]:
            client.login(config["USER"],config["PASSWORD"])
        client.send_message(mail)


def process_email(db, config):
    now = int(time.time())
    with ghi(db):
        # Hết thời gian thuê xử lý thì khôi phục thư nếu một tiến trình dừng giữa chừng.
        job = mot(db,"""SELECT MaDatPhong,Attempts FROM ThuXacNhan JOIN DatPhong USING(MaDatPhong)
            WHERE Status<>'SENT' AND NextTry<=? AND TrangThaiDatPhong<>'DA_HUY'
            ORDER BY NextTry,MaDatPhong LIMIT 1""",now)
        if not job:
            return False
        booking_id = job["MaDatPhong"]
        tries = job["Attempts"]+1
        db.execute("""UPDATE ThuXacNhan SET Status='SENDING',Attempts=?,NextTry=? WHERE MaDatPhong=?""",
                   (tries,now+90,booking_id))
        mail = message(chi_tiet(db,booking_id),config["FROM"])
    try:
        send_mail(config,mail)
    except (OSError,smtplib.SMTPException,ValueError) as err:
        reason = type(err).__name__
        LOGGER.warning("Chưa gửi được thư %s (%s). Sẽ thử lại.",booking_id,reason)
        db.execute("""UPDATE ThuXacNhan SET Status='PENDING',NextTry=?,LastError=? WHERE MaDatPhong=?""",
                   (int(time.time())+min(900,15*2**min(tries-1,6)),reason,booking_id))
    else:
        db.execute("""UPDATE ThuXacNhan SET Status='SENT',SentAt=?,LastError=NULL WHERE MaDatPhong=?""",
                   (gio(db),booking_id))
    return True


def work(database, config, stop):
    while not stop.is_set():
        try:
            with closing(mo_db(database)) as db:
                dong_giu_cho(db,gio(db))
                if config and process_email(db,config):
                    continue
        except Exception:
            LOGGER.exception("Không thể cập nhật lượt giữ chỗ hoặc gửi thư xác nhận.")
        stop.wait(2)
