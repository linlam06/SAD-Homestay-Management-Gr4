
"use strict";

const main = document.querySelector("#main");
const dialog = document.querySelector("#dialog");
const dialogError = document.querySelector("#dialog-error");
const statusLabels = {
  TRONG:"Còn trống", DA_DAT:"Đã đặt", DANG_O:"Đang có khách", CAN_DON:"Cần dọn", DANG_DON:"Đang dọn",
  BAO_TRI:"Bảo trì", BI_CHAN:"Tạm ngừng đặt", DA_DAT_HOAC_GIU_CHO:"Đã đặt hoặc giữ chỗ",
  CHO_THANH_TOAN:"Chờ thanh toán", DA_XAC_NHAN:"Đã xác nhận", DANG_LUU_TRU:"Đang lưu trú",
  DA_TRA_PHONG:"Đã trả phòng", DA_HUY:"Đã hủy", HET_HAN_GIU_CHO:"Hết hạn giữ chỗ",
  CHO_DUYET:"Chờ duyệt", TU_CHOI:"Từ chối", DA_DUYET:"Đã duyệt", CHO_GIAO_DICH:"Chờ giao dịch",
  DA_AP_DUNG:"Đã áp dụng", CAN_DOI_SOAT:"Cần đối soát", CHO_XU_LY:"Chờ xử lý",
  THANH_CONG:"Thành công", THAT_BAI:"Thất bại", CHO_DOI_SOAT:"Chờ đối soát", DA_KHOP:"Đã khớp",
  CHO_PHAN_CONG:"Chờ phân công", DA_PHAN_CONG:"Đã phân công", HOAN_THANH:"Hoàn thành",
  CAN_BAO_TRI:"Cần bảo trì", MOI_GUI:"Mới gửi", DANG_XU_LY:"Đang xử lý",
  CHUYEN_CAP:"Chuyển cấp", DA_GIAI_QUYET:"Đã giải quyết", ONLINE:"Trực tuyến", HOTLINE:"Hotline",
  DANG_LAM:"Đang làm việc", NGUNG_LAM:"Ngừng làm việc", DOI:"Đổi phòng hoặc thời gian", HUY:"Hủy đặt phòng",
  THEM_GIO:"Thuê thêm giờ", THU_DAT_PHONG:"Thu tiền đặt phòng", THU_DOI_PHONG:"Thu chênh lệch đổi phòng",
  THU_THEM_GIO:"Thu phụ phí thêm giờ", THU_TRA_PHONG:"Quyết toán trả phòng", HOAN_TIEN:"Hoàn tiền",
  CHUYEN_KHOAN:"Chuyển khoản", VI_DIEN_TU:"Ví điện tử", THE:"Thẻ", SAP_MO:"Sắp mở",
};
const colors = {
  CHO_THANH_TOAN:"wait", CAN_DON:"wait", CHO_DUYET:"wait", CHO_GIAO_DICH:"wait", CHO_XU_LY:"wait",
  CHO_DOI_SOAT:"wait", CHO_PHAN_CONG:"wait", MOI_GUI:"wait", SAP_MO:"wait",
  DA_HUY:"bad", HET_HAN_GIU_CHO:"bad", TU_CHOI:"bad", THAT_BAI:"bad", CAN_DOI_SOAT:"bad",
  BAO_TRI:"bad", BI_CHAN:"bad", CAN_BAO_TRI:"bad", DANG_O:"info", DA_DAT:"info",
  DA_DAT_HOAC_GIU_CHO:"info", DANG_LUU_TRU:"info", DANG_DON:"info", DA_PHAN_CONG:"info",
  DANG_XU_LY:"info", CHUYEN_CAP:"info", ONLINE:"gray", HOTLINE:"gray", NGUNG_LAM:"gray",
};
const METHODS = ["VI_DIEN_TU","CHUYEN_KHOAN","THE"];
const state = {config:null, route:"phong", pageVersion:0, roomRequest:0, rooms:[], search:null,
  hotlineSearch:null, gallery:null, lookup:null, detail:null, checkout:null,
  admin:null, toastTimer:null, checkoutTimer:null, mailTimer:null, report:null};
const e = value => String(value ?? "").replace(/[&<>"']/g,
  char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
const money = value => value == null ? "—" : new Intl.NumberFormat("vi-VN",{style:"currency",currency:"VND"}).format(value);
const display = code => statusLabels[code] || code || "—";
const pill = code => `<span class="pill ${colors[code] || ""}">${e(display(code))}</span>`;
const dt = value => {
  if (!value) return "—";
  const [date,time] = String(value).replace("T"," ").split(" ");
  return `${time.slice(0,5)} · ${date.split("-").reverse().join("/")}`;
};
const vietnamTime = value => Date.parse(value.replace(" ","T")+"+07:00");
const currentTime = () => state.clockOffset + performance.now();
const local = value => value.replace(" ","T").slice(0,16);
function dateAfter(days) {
  const inVietnam = currentTime()+7*3600*1000+days*86400000;
  return new Date(inVietnam).toISOString().slice(0,10);
}
const branch = id => state.config.branches.find(b=>b.MaChiNhanh===id);
const activeBranches = () => state.config.branches.filter(b=>b.TrangThai);
const option = (value,label,current) => `<option value="${e(value)}"${String(value)===String(current)?" selected":""}>${e(label)}</option>`;
const branchOptions = (list,current) => list.map(b=>option(b.MaChiNhanh,b.TenChiNhanh,current)).join("");
const input = (label,name,type,value="",attrs="required") =>
  `<label>${e(label)}<input type="${type}" name="${e(name)}" value="${e(value)}" ${attrs}></label>`;
const select = (label,name,options,attrs="") =>
  `<label>${e(label)}<select name="${e(name)}" ${attrs}>${options}</select></label>`;
const textarea = (name,label,value="",required=true) =>
  `<label>${e(label)}<textarea name="${name}" maxlength="1000" ${required?"required":""}>${e(value)}</textarea></label>`;
const button = (caption,cmd,id="",kind="outline small",attrs="") =>
  `<button type="button" class="button ${kind}" data-cmd="${cmd}" data-id="${e(id)}" ${attrs}>${e(caption)}</button>`;
const actionLink = (caption,href,kind="outline") =>
  `<a class="button ${kind}" href="${e(href)}">${e(caption)}</a>`;
const submit = caption => `<button type="submit" class="primary">${e(caption)}</button>`;
const empty = message => `<p class="empty">${e(message)}</p>`;
const fields = (...parts) => `<div class="fields">${parts.join("")}</div>`;
const form = (action,content,caption) =>
  `<form class="stack" data-form="${action}">${content}<p class="form-error" role="alert" hidden></p>
    <div class="submit-row">${submit(caption)}</div></form>`;
const hidden = (name,value) => `<input type="hidden" name="${e(name)}" value="${e(value)}">`;
const formData = node => Object.fromEntries(new FormData(node));
const fact = (label,value) => `<div><dt>${e(label)}</dt><dd>${e(value)}</dd></div>`;
const note = text => `<p class="note">${e(text)}</p>`;
const pageHeader = (title,sub="") => `<div class="page-head"><h1 class="page-title">${e(title)}</h1>
  ${sub?`<p class="branch-context">${e(sub)}</p>`:""}</div>`;
const phoneLink = phone => `<a class="hotline" href="tel:${e(phone)}">${e(phone.replace(/^(\d{4})(\d{3})(\d{3})$/,"$1 $2 $3"))}</a>`;
const photo = (room,index=0) => {
  const type = ["STD","STU","DLX"].includes(room.MaLoaiPhong) ? room.MaLoaiPhong.toLowerCase() : "std";
  const number = Number(room.SoPhong)||0;
  return `/anh/${type}-${((number%100-1+index+8)%8)+1}.webp`;
};
const methodOptions = (current="VI_DIEN_TU") => METHODS.map(x=>option(x,display(x),current)).join("");
const openRoutes = ["phong","chi-nhanh","tra-cuu","ho-tro","thanh-toan","nhan-vien"];
const errorAt = (node,err) => {
  node.textContent = err.message;
  node.hidden = false;
};

async function api(action,data={}) {
  const response = action ? await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({...data,action})}) : await fetch("/api/bootstrap");
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || "Không kết nối được TH Homestay.");
    error.status = response.status;
    throw error;
  }
  return result;
}

function notify(message) {
  const toast = document.querySelector("#toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(()=>{toast.hidden=true;},4200);
}

function modal(title,content) {
  document.querySelector("#dialog-title").textContent = title;
  document.querySelector("#dialog-body").innerHTML = content;
  dialogError.hidden = true;
  if (!dialog.open) dialog.showModal();
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const toggle = document.querySelector("#theme");
  const dark = theme==="dark";
  toggle.firstElementChild.textContent = dark ? "☀" : "☾";
  toggle.setAttribute("aria-label",dark ? "Bật giao diện sáng" : "Bật giao diện tối");
  localStorage.setItem("th-theme",theme);
}

function defaultSearch(id) {
  return {branch:id,start:dateAfter(1)+"T14:00",end:dateAfter(2)+"T12:00",unit:"DEM",guests:"1",type:""};
}

function searchForm(data,isStaff=false) {
  const options = isStaff ? hidden("branch",data.branch) : `<div class="search-branch">${select("Chi nhánh","branch",
    branchOptions(state.config.branches,data.branch))}</div>`;
  const timeFields = input("Nhận phòng","start","datetime-local",data.start)+input("Trả phòng","end","datetime-local",data.end);
  const unit = select("Thuê theo","unit",option("DEM","Theo đêm",data.unit)+option("GIO","Theo giờ",data.unit));
  return `<form class="search-bar${isStaff?" staff-search":""}" data-form="${isStaff?"hotline-search":"search"}">
    ${options}${timeFields}${unit}${submit(isStaff?"Kiểm tra phòng":"Tìm phòng trống")}</form>`;
}

function home() {
  const s = state.search;
  main.innerHTML = `<div class="shell">
    <div class="hero"><div class="hero-copy"><h1>TH Homestay</h1><p>Đặt phòng theo giờ hoặc qua đêm tại TP. Hồ Chí Minh.</p></div></div>
    <section class="booking-search" aria-label="Tìm phòng theo chi nhánh và thời gian">${searchForm(s)}</section>
    <section class="section" id="chi-nhanh"><div class="section-head"><h2>Chi nhánh</h2>
      <p>Hotline ${phoneLink(branch(s.branch).Hotline)}</p></div><div class="branch-grid" id="branch-list"></div>
      <div id="branch-detail"></div></section>
    <section class="section results" id="ket-qua"><div class="section-head">
      <div><h2>Phòng tại ${e(branch(s.branch).TenChiNhanh.split(" · ")[1])}</h2><p id="room-count" class="muted" aria-live="polite"></p></div>
      <form id="room-filters" class="list-tools">
        ${select("Loại phòng","type",option("","Tất cả",s.type)+state.config.types.map(t=>option(t.MaLoaiPhong,t.TenLoaiPhong,s.type)).join(""))}
        ${select("Số khách","guests",[1,2,3,4].map(x=>option(x,`${x} khách`,s.guests)).join(""))}
      </form></div><div id="search-results" aria-busy="true"></div></section></div>`;
  refreshBranches();
  showRooms();
}

function refreshBranches() {
  const current = branch(state.search.branch);
  document.querySelector("#branch-list").innerHTML = state.config.branches.map(b=>
    `<button type="button" class="branch-card" data-cmd="branch" data-id="${e(b.MaChiNhanh)}"
      aria-pressed="${b.MaChiNhanh===current.MaChiNhanh}">
      <strong>${e(b.TenChiNhanh)}</strong><span class="address">${e(b.DiaChi)}</span>
      <span class="branch-count">${b.SoPhong} phòng</span>${b.TrangThai?"":pill("SAP_MO")}</button>`).join("");
  document.querySelector("#branch-detail").innerHTML = `<div class="branch-detail">
    <div><strong>${e(current.TenChiNhanh)}</strong><span>${e(current.DiaChi)}</span></div>
    <div>Đặt phòng qua hotline ${phoneLink(current.Hotline)}</div></div>`;
  document.querySelector("#chi-nhanh .section-head p").innerHTML = `Hotline ${phoneLink(current.Hotline)}`;
  document.querySelector("#ket-qua h2").textContent = "Phòng tại "+current.TenChiNhanh.split(" · ")[1];
  const formNode = document.querySelector('[data-form="search"]');
  for (const [key,value] of Object.entries(state.search)) {
    if (formNode.elements[key]) formNode.elements[key].value = value;
  }
}

function nextSlot(room) {
  if (room.next) return `<div class="next"><strong>Khung trống gần nhất</strong><br>
    ${e(dt(room.next.start))} → ${e(dt(room.next.end))}</div>`;
  if (room.cleanUntil) return `<div class="next">Dự kiến dọn xong ${e(dt(room.cleanUntil))}.
    Lễ tân sẽ cập nhật khi phòng sẵn sàng.</div>`;
  return "";
}

function roomCard(room) {
  const id = room.MaPhong;
  const unit = room.DonViGia==="GIO" ? "giờ" : "đêm";
  return `<article class="room-card">
    <button class="room-media" type="button" data-cmd="gallery" data-id="${e(id)}" aria-label="Xem 8 ảnh ${e(room.TenPhong)}">
      <img src="${photo(room)}" width="580" height="360" loading="lazy" alt="${e(room.TenPhong)}">
      <span class="photo-count">8 ảnh</span></button>
    <div class="room-card-body">
      <div class="record-head"><h3>${e(room.TenPhong)}</h3>${pill(room.KhaDung)}</div>
      <p class="address">${e(room.DiaChi)}</p>
      <p class="muted">${room.SucChua} khách · ${room.DienTich} m²</p>
      ${room.GiaThue?`<div><span class="price">${money(room.GiaThue)}</span> <span class="muted">/ ${unit}</span></div>`:""}
      ${nextSlot(room)}${room.nextBooking?`<p class="next">Có lịch đặt sau lúc ${e(dt(room.nextBooking))}.</p>`:""}
      ${!room.MaKhungGio?'<p class="muted">Khung này chưa có đơn giá áp dụng.</p>':""}
      <div class="actions">${button("Xem phòng","gallery",id)}
        ${room.ChoDat ? button("Đặt phòng","book",id,"primary small") : room.next?button("Chọn khung trống","next",id):""}</div>
    </div></article>`;
}

async function showRooms(staff=false) {
  const target = document.querySelector(staff?"#hotline-results":"#search-results");
  if (!target) return;
  const snapshot = {...(staff?state.hotlineSearch:state.search)};
  const current = ++state.roomRequest;
  const count = document.querySelector("#room-count");
  target.setAttribute("aria-busy","true");
  target.innerHTML = '<p class="loading">Đang kiểm tra lịch phòng…</p>';
  if (count) count.textContent = "";
  try {
    if (!branch(snapshot.branch).TrangThai) {
      state.rooms = [];
      target.innerHTML = empty(`${branch(snapshot.branch).SoPhong} phòng sắp mở. Liên hệ hotline để hỏi lịch khai trương.`);
      return;
    }
    const rooms = await api("search",snapshot);
    if (state.roomRequest!==current || !target.isConnected) return;
    state.rooms = rooms;
    state.roomDates = snapshot;
    if (count) count.textContent = `${rooms.filter(r=>r.ChoDat).length} phòng trống trong khung đã chọn`;
    if (!rooms.length) {
      target.innerHTML = empty("Chưa có phòng phù hợp với loại phòng và số khách đã chọn.");
    } else {
      target.innerHTML = staff ? hotlineRows(rooms) : `<div class="room-grid">${rooms.map(roomCard).join("")}</div>`;
    }
  } catch(err) {
    if (target.isConnected && current===state.roomRequest) target.innerHTML = `<p class="form-error" role="alert">${e(err.message)}</p>`;
  } finally {
    if (current===state.roomRequest) target.setAttribute("aria-busy","false");
  }
}

function openGallery(room) {
  state.gallery = {room,index:0,startX:null};
  modal(room.TenPhong,`<div class="gallery">
    <div><div class="gallery-stage">
      <img id="gallery-photo" src="${photo(room)}" alt="${e(room.TenPhong)} · Ảnh 1">
      <button type="button" class="icon-button previous" data-cmd="photo" data-id="-1" aria-label="Ảnh trước">‹</button>
      <button type="button" class="icon-button next-photo" data-cmd="photo" data-id="1" aria-label="Ảnh sau">›</button>
    </div><div class="gallery-thumbs">${Array.from({length:8},(_,i)=>`<button type="button" data-cmd="photo-at" data-id="${i}"
      aria-label="Ảnh ${i+1}" ${i===0?'aria-pressed="true"':""}><img src="${photo(room,i)}" alt=""></button>`).join("")}</div></div>
    <div class="stack"><div>${pill(room.KhaDung)}<p class="muted">${e(room.DiaChi)}</p></div>
      <p>${e(room.MoTa)}</p>
      <dl class="facts">${fact("Sức chứa",room.SucChua+" khách")}${fact("Diện tích",room.DienTich+" m²")}</dl>
      <div><h3>Tiện nghi</h3><div class="amenities">${state.config.amenities[room.MaLoaiPhong].map(a=>`<span>${e(a)}</span>`).join("")}</div></div>
      ${nextSlot(room)}
      <div><strong>${money(room.TongTien)}</strong><p class="muted">Tổng tiền theo lịch đã chọn</p></div>
      <div class="actions">${room.ChoDat?button("Đặt phòng","book",room.MaPhong,"primary"):room.next?button("Chọn khung trống","next",room.MaPhong):""}</div>
    </div></div>`);
}

function goToPhoto(index) {
  const gallery = state.gallery;
  if (!gallery || !document.querySelector("#gallery-photo")) return;
  gallery.index = (index+8)%8;
  const displayPhoto = document.querySelector("#gallery-photo");
  displayPhoto.src = photo(gallery.room,gallery.index);
  displayPhoto.alt = `${gallery.room.TenPhong} · Ảnh ${gallery.index+1}`;
  for (const item of dialog.querySelectorAll('[data-cmd="photo-at"]')) {
    if (Number(item.dataset.id)===gallery.index) item.setAttribute("aria-pressed","true");
    else item.removeAttribute("aria-pressed");
  }
}

function bookDialog(room,staff=false) {
  if (!room?.ChoDat) throw new Error("Phòng chưa sẵn sàng cho khung giờ này.");
  const dates = state.roomDates;
  const {MaPhong,MaKhungGio,TongTien,TenPhong,DiaChi,SucChua} = room;
  modal(staff?"Thông tin đặt qua hotline":"Thông tin đặt phòng",form(staff?"hotline_booking":"booking",
    `<div><strong>${e(TenPhong)} · ${money(TongTien)}</strong><p class="muted">${e(DiaChi)}</p></div>
     <dl class="facts">${fact("Nhận phòng",dt(dates.start))}${fact("Trả phòng",dt(dates.end))}</dl>`+
    hidden("room",MaPhong)+hidden("rate",MaKhungGio)+hidden("start",dates.start)+hidden("end",dates.end)+
    fields(input("Họ và tên người đặt","name","text","","required maxlength=100 autocomplete=name"),
           input("Số điện thoại","phone","tel","","required pattern='[0-9]{9,20}' autocomplete=tel"))+
    input("Gmail nhận xác nhận","email","email","","required maxlength=254 autocomplete=email")+
    fields(input("CCCD mô phỏng của người đặt","cccd","text","","required inputmode=numeric pattern='[0-9]{12}' maxlength=12"),
           input("Số khách","guests","number",dates.guests,`required min=1 max=${SucChua} step=1`))+
    note("Vui lòng bổ sung đầy đủ CCCD của 2 khách khi nhận phòng."),"Giữ phòng và thanh toán"));
}

function startCheckout(credentials,id="") {
  state.checkout = {credentials,id};
  sessionStorage.setItem("th-checkout",JSON.stringify(state.checkout));
  if (state.route==="thanh-toan") return checkoutPage();
  location.hash = "thanh-toan";
}

function bookingFacts(b) {
  return `<section class="panel stack"><div class="record-head"><h2>${e(b.MaDatPhong)}</h2>${pill(b.TrangThaiDatPhong)}</div>
    <dl class="facts">${fact("Chi nhánh",b.TenChiNhanh)}${fact("Địa chỉ",b.DiaChi)}${fact("Hotline",b.Hotline)}
      ${fact("Người đặt",b.HoTen)}${fact("Điện thoại",b.SoDienThoai)}${fact("Gmail nhận xác nhận",b.Email)}
      ${fact("Số khách",b.SoKhach)}${fact("CCCD người đặt","•••• "+b.CuoiCCCD)}</dl>
    ${b.rooms.map(r=>`<div class="turn checkout-room"><img src="${photo(r)}" alt="" width="160" height="110"><div class="stack">
      <h3>${e(r.TenPhong)}</h3><dl class="facts">${fact("Nhận phòng",dt(r.NgayCheckIn))}
      ${fact("Trả phòng",dt(r.NgayCheckOut))}${fact("Tiền phòng",money(r.TienPhong))}</dl></div></div>`).join("")}
    ${note("Vui lòng mang đầy đủ CCCD của 2 khách khi nhận phòng.")}</section>`;
}

function mailText(b) {
  if (b.TrangThaiDatPhong==="DA_HUY") return "";
  if (b.mailStatus==="SENT") return `Đã gửi xác nhận tới ${b.Email}.`;
  if (b.mailStatus && !state.config.mailConfigured) return `Thư tới ${b.Email} đang chờ cấu hình hộp thư gửi của TH Homestay.`;
  if (b.mailStatus) return `Đang gửi thư xác nhận tới ${b.Email}.`;
  return "";
}

async function checkoutPage() {
  clearInterval(state.checkoutTimer);
  clearTimeout(state.mailTimer);
  const version = state.pageVersion;
  const current = state.checkout;
  main.innerHTML = `<div class="shell page" id="checkout-content">${pageHeader("Thanh toán đặt phòng")}</div>`;
  const content = document.querySelector("#checkout-content");
  if (!current) {
    content.innerHTML += empty("Hãy chọn phòng hoặc mở đơn đang chờ thanh toán từ mục tra cứu.")+
      `<div class="actions">${actionLink("Tìm phòng","#phong","primary")}${actionLink("Tra cứu đặt phòng","#tra-cuu")}</div>`;
    return;
  }
  try {
    const booking = await api("lookup",current.credentials);
    if (version!==state.pageVersion || !content.isConnected) return;
    state.lookup = current.credentials;
    state.clockOffset = booking.serverTime - performance.now();
    const payment = current.id ? booking.payments.find(p=>p.MaGiaoDich===current.id)
      : booking.payments.find(p=>p.LoaiGiaoDich==="THU_DAT_PHONG");
    const holds = payment?.LoaiGiaoDich==="THU_DAT_PHONG";
    const pending = payment?.TrangThaiThanhToan==="CHO_XU_LY" && (!holds || booking.TrangThaiDatPhong==="CHO_THANH_TOAN");
    let side;
    if (pending) {
      side = `<h2>Giao dịch</h2>${holds?'<div class="checkout-count"><span>Thời gian giữ phòng còn lại</span><time id="countdown">05:00</time></div>':""}
        <div class="record-head checkout-total"><span>Số tiền giao dịch</span><strong>${money(payment.SoTien)}</strong></div>
        <div class="pay-form">${form("checkout-payment",
          hidden("id",payment.MaGiaoDich)+select("Phương thức","method",methodOptions())+
          note("Giao dịch thử nghiệm. Số tiền thu thực tế 0 ₫."),"Xác nhận giao dịch")}</div>
        ${holds?button("Hủy thanh toán","cancel-payment",payment.MaGiaoDich,"text-button"):""}`;
    } else if (booking.TrangThaiDatPhong==="HET_HAN_GIU_CHO") {
      side = `<h2>Đã hết thời gian giữ phòng</h2><p>Khung giờ đã được trả về lịch phòng.</p>
        ${actionLink("Tìm khung giờ khác","#phong","primary")}`;
    } else {
      const caption = booking.TrangThaiDatPhong==="DA_XAC_NHAN" ? "Đặt phòng đã xác nhận" : display(booking.TrangThaiDatPhong);
      side = `<h2>${e(caption)}</h2>${payment?pill(payment.TrangThaiThanhToan):""}
        ${mailText(booking)?`<p id="mail-state" role="status">${e(mailText(booking))}</p>`:""}
        ${actionLink("Mở tra cứu đặt phòng","#tra-cuu","primary")}`;
    }
    content.innerHTML = pageHeader("Thanh toán đặt phòng")+
      `<div class="checkout-grid">${bookingFacts(booking)}<aside class="panel stack checkout-side">${side}</aside></div>`;
    if (pending && holds) {
      const countdown = document.querySelector("#countdown");
      const deadline = vietnamTime(booking.ThoiDiemHetHanGiuCho);
      const tick = () => {
        const remaining = Math.min(300,Math.max(0,Math.ceil((deadline-currentTime())/1000)));
        countdown.textContent = `${String(Math.floor(remaining/60)).padStart(2,"0")}:${String(remaining%60).padStart(2,"0")}`;
        if (remaining>0) return;
        document.querySelector('[data-form="checkout-payment"] button').disabled = true;
        clearInterval(state.checkoutTimer);
        state.mailTimer = setTimeout(checkoutPage,1200);
      };
      state.checkoutTimer = setInterval(tick,250);
      tick();
    } else if (booking.TrangThaiDatPhong!=="DA_HUY" && booking.mailStatus && booking.mailStatus!=="SENT" && state.config.mailConfigured) {
      state.mailTimer = setTimeout(async ()=>{
        try {
          const fresh = await api("lookup",current.credentials);
          if (state.pageVersion===version && fresh.mailStatus==="SENT") {
            const status = document.querySelector("#mail-state");
            if (status) status.textContent = mailText(fresh);
          } else if (state.pageVersion===version) {
            state.mailTimer = setTimeout(checkoutPage,9000);
          }
        } catch(err) {
          if (state.pageVersion===version) notify(err.message);
        }
      },1800);
    }
  } catch(err) {
    if (content.isConnected) content.innerHTML += `<p class="form-error">${e(err.message)}</p>`;
  }
}

function lookupPage() {
  const data = state.lookup || {};
  main.innerHTML = `<div class="shell page">${pageHeader("Tra cứu đặt phòng")}
    <div class="panel" id="lookup-form">${form("lookup",fields(
      input("Mã đặt phòng","booking","text",data.booking || "","required maxlength=30"),
      input("Số điện thoại hoặc Gmail","contact","text",data.contact || "","required maxlength=254")),"Tra cứu")}</div>
    <div class="stack section" id="lookup-results"></div></div>`;
  if (data.booking) findBooking(data).catch(error=>notify(error.message));
}

function invoiceHTML(invoices) {
  return invoices.map(i=>`<div class="turn">
    <div class="record-head"><strong>${e(i.MaHoaDon)}</strong>${button("In hóa đơn","print-invoice",i.MaHoaDon)}</div>
    <dl class="facts">${fact("Ngày xuất",dt(i.NgayXuat))}${fact("Giá trị hóa đơn",money(i.TongTien))}</dl></div>`).join("");
}

function bookingDetail(b) {
  const active = b.requests.some(r=>["CHO_DUYET","DA_DUYET","CHO_GIAO_DICH","CAN_DOI_SOAT"].includes(r.TrangThaiYeuCau));
  const change = !active && b.TrangThaiDatPhong==="DA_XAC_NHAN" && b.rooms.some(r=>vietnamTime(r.NgayCheckIn)>currentTime());
  const extend = !active && b.TrangThaiDatPhong==="DANG_LUU_TRU" && b.rooms.some(r=>vietnamTime(r.NgayCheckOut)>currentTime());
  const review = b.TrangThaiDatPhong==="DA_TRA_PHONG" && !b.review.length;
  return bookingFacts(b)+`<section class="panel stack">
    <div class="record-head"><h2>Đặt phòng và lưu trú</h2><span>${money(b.TongTien)}</span></div>
    <div class="actions">${change?button("Yêu cầu đổi phòng","request","DOI")+button("Yêu cầu hủy","request","HUY"):""}
      ${extend?button("Thuê thêm giờ","request","THEM_GIO"):""}${review?button("Đánh giá lưu trú","review"):""}
      ${button("Yêu cầu hỗ trợ","linked-support")}${button("Cập nhật","refresh-lookup")}</div>
    ${b.review.length?`<p>${b.review[0].DiemDanhGia}/5 · ${e(b.review[0].NoiDungDanhGia)}</p>`:""}
    ${mailText(b)?`<p class="muted">${e(mailText(b))}</p>`:""}</section>
    <details class="panel" ${b.payments.some(g=>g.TrangThaiThanhToan==="CHO_XU_LY")?"open":""}><summary>Giao dịch và hóa đơn</summary>
      ${b.payments.map(g=>`<div class="turn"><div class="record-head"><strong>${e(display(g.LoaiGiaoDich))} · ${money(g.SoTien)}</strong>${pill(g.TrangThaiThanhToan)}</div>
        <p class="muted">${e(g.MaGiaoDich)}</p>
        ${g.TrangThaiThanhToan==="CHO_XU_LY" && g.LoaiGiaoDich!=="HOAN_TIEN" &&
          (g.LoaiGiaoDich!=="THU_DAT_PHONG" || b.TrangThaiDatPhong==="CHO_THANH_TOAN")?
          button("Mở cổng thanh toán","payment-link",g.MaGiaoDich,"primary small"):""}</div>`).join("")}
      ${invoiceHTML(b.invoices)}</details>
    <details class="panel" ${b.requests.length?"open":""}><summary>Yêu cầu điều chỉnh (${b.requests.length})</summary>
      ${b.requests.map(r=>`<div class="turn"><div class="record-head"><strong>${e(display(r.LoaiYeuCau))} · ${e(r.MaYC)}</strong>${pill(r.TrangThaiYeuCau)}</div>
        ${r.PhuPhi!=null?`<p>Phụ phí ${money(r.PhuPhi)}</p>`:""}
        ${r.KetQuaYeuCau || r.LyDo?`<p class="muted">${e(r.KetQuaYeuCau || r.LyDo)}</p>`:""}
        ${r.LoaiYeuCau==="THEM_GIO" && r.TrangThaiYeuCau==="CHO_GIAO_DICH" &&
          b.payments.some(g=>g.MaTTG===r.MaYC) &&
          b.payments.filter(g=>g.MaTTG===r.MaYC).every(g=>g.TrangThaiThanhToan==="THAT_BAI")?
          button("Tạo lại giao dịch gia hạn","retry",r.MaYC):""}</div>`).join("")||empty("Chưa có yêu cầu.")}</details>
    <details class="panel"><summary>Yêu cầu hỗ trợ (${b.support.length})</summary>${b.support.map(ticketHTML).join("")||empty("Chưa có yêu cầu.")}</details>`;
}

function refreshDetail(booking) {
  state.detail = booking;
  const result = document.querySelector("#lookup-results");
  if (result) result.innerHTML = bookingDetail(booking);
}

async function findBooking(credentials) {
  const result = document.querySelector("#lookup-results");
  const d = await api("lookup",credentials);
  if (result?.isConnected) {
    state.lookup = {booking:d.MaDatPhong,contact:credentials.contact};
    refreshDetail(d);
  }
}

function requestDialog(kind) {
  const b = state.detail;
  const room = b.rooms[0];
  let content = hidden("kind",kind)+hidden("detail",room.MaCTDP);
  if (kind==="DOI") {
    const choices = b.alternatives.map(x=>option(`${x.MaPhong}|${x.MaKhungGio}`,
      `${x.TenPhong} · theo ${x.DonViGia==="DEM"?"đêm":"giờ"}${x.MaKhungGio.startsWith("KG-")?" · "+x.TenKhungGio:""}`,`${room.MaPhong}|${room.MaKhungGio}`));
    content += select("Phòng và cách tính giá","choice",choices.join(""))+fields(
      input("Nhận phòng mới","start","datetime-local",local(room.NgayCheckIn)),
      input("Trả phòng mới","end","datetime-local",local(room.NgayCheckOut)))+textarea("reason","Lý do đổi","",false);
  } else if (kind==="HUY") {
    content += note(`Mức hoàn dự kiến ${money(b.TienDaThanhToan)} khi yêu cầu được duyệt.`)+textarea("reason","Lý do hủy");
  } else {
    content += input("Thuê thêm bao nhiêu giờ?","hours","number","1","required min=1 max=12 step=1");
  }
  modal(display(kind),form("request",content,"Gửi yêu cầu"));
}

function ticketHTML(t) {
  return `<div class="turn"><div class="record-head"><strong>${e(t.MaHoTro)}</strong>${pill(t.TrangThai)}</div>
    ${t.NoiDungCSKH?`<p>${e(t.NoiDungCSKH)}</p>`:""}
    ${t.KetQuaYeuCau?`<p class="muted">${e(t.KetQuaYeuCau)}</p>`:""}</div>`;
}

function supportPage() {
  const selected = branch(state.search.branch).TrangThai ? branch(state.search.branch) : activeBranches()[0];
  main.innerHTML = `<div class="shell page">${pageHeader("Hỗ trợ đặt phòng")}
    <div class="two-col"><section class="panel stack"><h2>Liên hệ lễ tân</h2>
    <p>Hotline ${phoneLink(selected.Hotline)}</p>
    ${form("support",select("Chi nhánh","branch",branchOptions(activeBranches(),selected.MaChiNhanh))+
      input("Số điện thoại liên hệ","phone","tel","","required pattern='[0-9]{9,20}'")+textarea("note","Bạn cần hỗ trợ gì?"),"Gửi yêu cầu")}
    </section><section class="panel stack"><h2>Tra cứu yêu cầu</h2>
      ${form("support_lookup",input("Mã hỗ trợ","id","text","","required maxlength=30")+
      input("Số điện thoại hoặc Gmail","contact","text","","required maxlength=254"),"Tra cứu")}
      <div id="support-result"></div></section></div></div>`;
}


function staffLogin() {
  const branches = activeBranches();
  const start = branch(state.search.branch).TrangThai ? state.search.branch : branches[0].MaChiNhanh;
  main.innerHTML = `<div class="shell page">
    <div class="login-layout"><img src="/anh/san-vuon.webp" width="480" height="420" alt="">
    <form class="stack" data-form="login">${pageHeader("Đăng nhập nhân viên")}
      ${select("Chi nhánh","branch",branchOptions(branches,start),"required")}
      ${select("Tên nhân viên","employee",option("","Đang tải…",""),"required")}
      ${input("Mật khẩu","password","password","","required autocomplete=current-password")}
      <p class="form-error" role="alert" hidden></p>
      <div class="actions">${submit("Đăng nhập")}${button("Quên mật khẩu","forgot","","text-button")}</div>
    </form></div></div>`;
  loadEmployees();
}

async function loadEmployees() {
  const f = document.querySelector('[data-form="login"]');
  if (!f) return;
  const id = f.elements.branch.value;
  const picker = f.elements.employee;
  picker.disabled = true;
  f.elements.password.value = "";
  try {
    const employees = await api("employees",{branch:id});
    if (!f.isConnected || f.elements.branch.value!==id) return;
    picker.innerHTML = option("","Chọn nhân viên","")+employees.map(s=>option(s.MaNV,`${s.HoTenNV} · ${s.TenVaiTro}`)).join("");
    picker.disabled = false;
  } catch(err) {
    if (f.isConnected) errorAt(f.querySelector(".form-error"),err);
  }
}

async function adminPage(tab="") {
  if (!state.config.employee) {
    staffLogin();
    return;
  }
  const version = state.pageVersion;
  main.innerHTML = '<div class="shell page loading">Đang tải bảng làm việc…</div>';
  try {
    let data;
    try {
      data = await api("dashboard",{tab});
    } catch(err) {
      if (err.status!==403 || !tab) throw err;
      data = await api("dashboard");
    }
    if (state.pageVersion!==version) return;
    state.admin = data;
    state.config.employee = data.employee;
    const b = branch(data.branch.MaChiNhanh);
    Object.assign(b,data.branch);
    renderStaff(data);
  } catch(err) {
    if (state.pageVersion!==version) return;
    if (err.status===401) {
      state.config.employee=null;
      staffLogin();
      notify(err.message);
    } else {
      main.innerHTML = `<div class="shell page">${empty(err.message)}</div>`;
    }
  }
}

function renderStaff(data) {
  const {employee,branch,tab,tabs,score} = data;
  main.innerHTML = `<div class="shell page">
    <div class="page-head"><div class="staff-title"><div><h1 class="page-title">${e(employee.TenVaiTro)}</h1>
    <p class="branch-context">${e(employee.HoTenNV)} · ${e(branch.TenChiNhanh)} · ${e(branch.DiaChi)}</p></div>
    ${button("Đăng xuất","logout")}</div>
    ${score?`<div class="staff-score"><span>Điểm công việc <strong>${score.Diem??"—"}/10</strong></span>
      <span>Thưởng <strong>${money(score.Thuong)}</strong></span></div>`:""}</div>
    <nav class="tab-links" aria-label="Chức năng của ${e(employee.TenVaiTro)}">
      ${tabs.map(([id,name])=>`<a href="#nhan-vien/${id}" ${tab===id?'aria-current="page"':""}>${e(name)}</a>`).join("")}</nav>
    <div id="staff-content"></div></div>`;
  const target = document.querySelector("#staff-content");
  const render = {hotline:hotlinePage,orders:staffOrders,requests:staffRequests,ledger:staffLedger,
    clients:clientPanel,support:staffSupport,cleaning:cleaningPanel,rooms:roomPanel,staff:teamPanel,report:reportPanel};
  target.innerHTML = render[tab](data);
  if (tab==="hotline") showRooms(true);
}

function displayTable(headers,body) {
  return `<div class="table-scroll"><table><thead><tr>${headers.map(h=>`<th scope="col">${e(h)}</th>`).join("")}
    </tr></thead><tbody>${body}</tbody></table></div>`;
}

function hotlinePage(data) {
  if (state.hotlineSearch?.branch!==data.branch.MaChiNhanh) state.hotlineSearch=defaultSearch(data.branch.MaChiNhanh);
  return `<section class="panel stack"><div class="record-head"><h2>Kiểm tra phòng</h2>${phoneLink(data.branch.Hotline)}</div>
    ${searchForm(state.hotlineSearch,true)}<div id="hotline-results" aria-live="polite"></div></section>`;
}

function hotlineRows(rooms) {
  return displayTable(["Phòng","Trạng thái","Tiền phòng","Đặt chỗ"],rooms.map(r=>`<tr>
    <td><strong>${e(r.TenPhong)}</strong><br><span class="muted">${r.SucChua} khách</span></td>
    <td>${pill(r.KhaDung)}${nextSlot(r)}</td><td>${money(r.TongTien)}</td>
    <td>${r.ChoDat?button("Lên đơn hộ khách","hotline-book",r.MaPhong,"primary small"):
      r.next?button("Chọn khung trống","next",r.MaPhong):"—"}</td></tr>`).join(""));
}

function staffOrders(data) {
  const reservations = data.bookings;
  return `<section class="panel stack">
    <div class="staff-tools"><h2>Đơn đặt phòng</h2>${input("Tìm theo mã, tên hoặc điện thoại","order-filter","search",state.orderFilter||"","")}</div>
    <div id="orders-list">${ordersList(reservations,state.orderFilter||"")}</div></section>`;
}

function ordersList(reservations,query) {
  const term = query.trim().toLocaleLowerCase("vi");
  const matches = reservations.filter(b=>[b.MaDatPhong,b.HoTen,b.SoDienThoai,b.Email,b.TrangThaiDatPhong].some(
    value=>String(value).toLocaleLowerCase("vi").includes(term)));
  if (!matches.length) return empty("Chưa tìm thấy đơn đặt phòng.");
  const role = state.admin.employee.MaVaiTro;
  return displayTable(["Mã đặt phòng","Khách","Phòng và lịch","Trạng thái","Thao tác"],matches.map(b=>`<tr>
    <td><strong>${e(b.MaDatPhong)}</strong><br>${pill(b.KenhDat)}</td><td>${e(b.HoTen)}<br><span class="muted">${e(b.SoDienThoai)}</span></td>
    <td>${e(b.rooms[0]?.TenPhong)}<br><span class="muted">${e(dt(b.rooms[0]?.NgayCheckIn))} → ${e(dt(b.rooms[0]?.NgayCheckOut))}</span></td>
    <td>${pill(b.TrangThaiDatPhong)}</td>
    <td><div class="actions">${button("Chi tiết","staff-booking",b.MaDatPhong)}
      ${role!=="NVLT"&&b.TrangThaiDatPhong==="DA_XAC_NHAN"?button("Nhận phòng","stay",b.MaDatPhong,"primary small",'data-value="checkin"'):""}
      ${role!=="NVLT"&&b.TrangThaiDatPhong==="DANG_LUU_TRU"?button("Trả phòng","stay",b.MaDatPhong,"primary small",'data-value="checkout"'):""}</div></td>
    </tr>`).join(""));
}

function staffRequests(data) {
  const items = data.bookings.flatMap(b=>b.requests
    .filter(r=>data.employee.MaVaiTro!=="NVLT" || r.LoaiYeuCau==="THEM_GIO").map(r=>({r,b})));
  return `<section class="panel stack"><h2>${data.employee.MaVaiTro==="NVLT"?"Yêu cầu thêm giờ":"Yêu cầu điều chỉnh"}</h2>
    ${items.map(({r,b})=>`<div class="turn">
      <div class="record-head"><strong>${e(display(r.LoaiYeuCau))} · ${e(r.MaYC)}</strong>${pill(r.TrangThaiYeuCau)}</div>
      <dl class="facts">${fact("Đơn đặt",b.MaDatPhong)}${fact("Khách",b.HoTen)}${fact("Gửi lúc",dt(r.NgayYeuCau))}
      ${r.SoGioThem!=null?fact("Số giờ thêm",r.SoGioThem):""}${r.PhuPhi!=null?fact("Phụ phí",money(r.PhuPhi)):""}
      ${r.MaPhongMoi?fact("Phòng đề nghị",r.MaPhongMoi):""}${r.NgayCheckOutMoi?fact("Giờ trả phòng mới",dt(r.NgayCheckOutMoi)):""}</dl>
      ${r.KetQuaYeuCau||r.LyDo?`<p class="muted">${e(r.KetQuaYeuCau||r.LyDo)}</p>`:""}
      ${r.TrangThaiYeuCau==="CHO_DUYET"?`<div class="actions">${button("Duyệt","decision",r.MaYC,"primary small",'data-value="approve"')}
      ${button("Từ chối","decision",r.MaYC,"outline small",'data-value="reject"')}</div>`:""}</div>`).join("")||empty("Chưa có yêu cầu.")}</section>`;
}

function staffLedger(data) {
  const transactions = data.bookings.flatMap(b=>b.payments.map(g=>({b,g})));
  const notes = (g) => g.GhiChuDoiSoat ? `<p class="muted">${e(g.GhiChuDoiSoat)}</p>` : "";
  return `<section class="panel stack"><h2>Giao dịch và đối soát</h2>
    ${transactions.map(({b,g})=>`<div class="turn"><div class="record-head">
      <strong>${e(display(g.LoaiGiaoDich))} · ${money(g.SoTien)}</strong><span>${pill(g.TrangThaiThanhToan)} ${pill(g.TrangThaiDoiSoat)}</span></div>
      <dl class="facts">${fact("Đơn đặt",b.MaDatPhong)}${fact("Mã giao dịch",g.MaGiaoDich)}${fact("Mã cổng",g.MaGiaoDichCong)}</dl>
      ${notes(g)}<div class="actions">${button("Ghi chú đối soát","ledger-note",g.MaGiaoDich)}
      ${g.TrangThaiThanhToan==="CHO_XU_LY" && (g.LoaiGiaoDich!=="THU_DAT_PHONG" || b.TrangThaiDatPhong==="CHO_THANH_TOAN")?
        button(g.LoaiGiaoDich==="HOAN_TIEN"?"Xác nhận hoàn tiền":"Mở giao dịch","staff-payment",g.MaGiaoDich,"primary small"):""}</div></div>`).join("")||
      empty("Chưa phát sinh giao dịch.")}</section>`;
}

function clientPanel(data) {
  return `<section class="panel stack"><div class="record-head"><h2>Hồ sơ khách hàng</h2>${button("Thêm khách hàng","profile","","primary small")}</div>
    ${data.clients.length?displayTable(["Họ tên","Điện thoại","Email","Số đơn","Thao tác"],data.clients.map(k=>`<tr>
    <td>${e(k.HoTen)}</td><td>${e(k.SoDienThoai)}</td><td>${e(k.Email || "—")}</td><td>${k.SoDon}</td>
    <td>${button("Sửa hồ sơ","profile",k.MaKH)}</td></tr>`).join("")):empty("Chưa có hồ sơ khách hàng.")}</section>`;
}

function staffSupport(data) {
  const transitions = {MOI_GUI:["DANG_XU_LY"], DANG_XU_LY:["CHUYEN_CAP","DA_GIAI_QUYET"], CHUYEN_CAP:["DA_GIAI_QUYET"]};
  const manager = data.employee.MaVaiTro==="QLCN";
  return `<section class="panel stack"><h2>Yêu cầu hỗ trợ</h2>
    ${data.support.map(t=>`<div class="turn"><div class="record-head"><strong>${e(t.MaHoTro)} · ${e(t.HoTen || t.LienHe)}</strong>${pill(t.TrangThai)}</div>
      <p>${e(t.NoiDungCSKH)}</p><dl class="facts">${fact("Điện thoại",t.LienHe)}${fact("Người xử lý",t.HoTenNV)}</dl>
      ${t.KetQuaYeuCau?`<p class="muted">${e(t.KetQuaYeuCau)}</p>`:""}<div class="actions">
      ${t.TrangThai!=="CHUYEN_CAP" || manager?(transitions[t.TrangThai]||[]).map(status=>button(
        status==="DANG_XU_LY"?"Tiếp nhận":status==="CHUYEN_CAP"?"Chuyển cấp":"Hoàn tất",
        "support-status",t.MaHoTro,"outline small",`data-value="${status}"`)).join(""):""}
      ${manager&&["MOI_GUI","DANG_XU_LY"].includes(t.TrangThai)&&data.reception.length?
        button("Giao lễ tân","support-assign",t.MaHoTro):""}</div></div>`).join("")||empty("Chưa có yêu cầu hỗ trợ.")}</section>`;
}

function cleaningPanel(data) {
  const cleaner = data.employee.MaVaiTro==="NVDD";
  return `<section class="panel stack"><h2>${cleaner?"Phòng được giao":"Phân công dọn phòng"}</h2>
    ${data.cleaning.map(t=>`<div class="turn"><div class="record-head"><strong>${e(t.TenPhong)} · ${e(t.MaPC)}</strong>${pill(t.TrangThaiDonDep)}</div>
      <dl class="facts">${fact("Bắt đầu",dt(t.TuNgay))}${fact("Hạn hoàn thành",dt(t.DenNgay))}
      ${!cleaner?fact("Nhân viên",t.HoTenNV||"Chưa giao"):""}</dl>
      ${t.TinhTrangHuHai?note(t.TinhTrangHuHai):""}
      <div class="actions">
        ${!cleaner&&t.TrangThaiDonDep==="CHO_PHAN_CONG"?button("Phân công","assign",t.MaPC,"primary small"):""}
        ${cleaner&&t.TrangThaiDonDep==="DA_PHAN_CONG"?button("Bắt đầu dọn","clean",t.MaPC,"primary small",'data-value="start_clean"'):""}
        ${cleaner&&t.TrangThaiDonDep==="DANG_DON"?button("Hoàn tất","clean",t.MaPC,"primary small",'data-value="done"')+
          button("Báo hư hại","clean",t.MaPC,"outline small",'data-value="damage"'):""}
      </div></div>`).join("")||empty(cleaner?"Bạn chưa có phiếu dọn nào.":"Chưa có phiếu dọn phòng.")}</section>`;
}

function roomPanel(data) {
  return `<section class="panel stack"><div class="record-head"><h2>Thông tin chi nhánh và phòng</h2>${button("Sửa chi nhánh","branch-edit")}</div>
    <p class="muted">${e(data.branch.DiaChi)} · Hotline ${phoneLink(data.branch.Hotline)}</p>
    ${displayTable(["Phòng","Vận hành","Theo giờ","Theo đêm","Thao tác"],data.rooms.map(r=>`<tr>
      <td><strong>${e(r.TenPhong)}</strong><br><span class="muted">${e(r.TenLoaiPhong)}</span></td>
      <td>${pill(r.TrangThaiPhong)}</td><td>${money(r.GiaGio)}</td><td>${money(r.GiaDem)}</td>
      <td><div class="actions">${button("Thông tin","room-edit",r.MaPhong)}${button("Giá mặc định","rate-edit",r.MaPhong)}
        ${button("Trạng thái","room-status",r.MaPhong)}</div></td></tr>`).join(""))}
    <div class="record-head"><h3>Khung giá theo lịch</h3>${button("Thêm khung giá","rate-schedule","","primary small")}</div>
    ${data.rates.length?displayTable(["Phòng","Khung giá","Áp dụng","Giá thuê","Giá thêm giờ","Thao tác"],data.rates.map(k=>`<tr>
      <td>${e(k.TenPhong)}</td><td>${e(k.TenKhungGio)} · theo ${k.DonViGia==="GIO"?"giờ":"đêm"}</td>
      <td>${e(dt(k.TuNgay))} → ${e(dt(k.DenNgay))}</td><td>${money(k.GiaThue)}</td><td>${money(k.DonGiaGio)}</td>
      <td>${button("Sửa khung giá","rate-schedule",k.MaKhungGio)}</td></tr>`).join("")):empty("Đang áp dụng giá mặc định cho tất cả phòng.")}</section>`;
}

function teamPanel(data) {
  return `<div class="stack"><section class="panel stack"><div class="record-head">
    <h2>Tài khoản và vai trò</h2>${button("Thêm nhân viên","staff-edit","","primary small")}</div>
    ${data.staff.map(n=>`<div class="turn"><div class="record-head"><strong>${e(n.HoTenNV)} · ${e(n.TenVaiTro)}</strong>${pill(n.TrangThaiLamViec)}</div>
    <dl class="facts">${fact("Tên đăng nhập",n.TenDangNhap)}${fact("Điện thoại",n.SoDienThoai)}
      ${fact("Điểm công việc",n.Diem==null?"—":n.Diem+"/10")}${fact("Thưởng",money(n.Thuong))}</dl>
    ${n.NgayGui?note(`Yêu cầu khôi phục mật khẩu lúc ${dt(n.NgayGui)}.`):""}
    <div class="actions">${button("Sửa tài khoản","staff-edit",n.MaNV)}${button("Điểm và thưởng","score",n.MaNV)}
      ${n.TrangThaiLamViec==="DANG_LAM"?button("Xếp ca","shift",n.MaNV):""}
      ${n.NgayGui?button("Đặt lại mật khẩu","resolve-reset",n.MaNV):""}
      ${n.MaNV!==data.employee.MaNV?button(n.TrangThaiLamViec==="DANG_LAM"?"Ngừng làm việc":"Kích hoạt lại",
        "staff-status",n.MaNV,"outline small",`data-value="${n.TrangThaiLamViec==="DANG_LAM"?"NGUNG_LAM":"DANG_LAM"}"`):""}
    </div></div>`).join("")}</section>
    <details class="panel"><summary>Ca làm việc sắp tới</summary>
      ${data.shifts.length?displayTable(["Nhân viên","Bắt đầu","Kết thúc"],data.shifts.map(c=>
        `<tr><td>${e(c.HoTenNV)}</td><td>${e(dt(c.TuNgay))}</td><td>${e(dt(c.DenNgay))}</td></tr>`).join("")):empty("Chưa có ca làm trong lịch.")}</details></div>`;
}

function reportPanel() {
  const report = state.report || {start:dateAfter(-30)+"T00:00",end:dateAfter(1)+"T00:00"};
  return `<section class="panel stack"><h2>Doanh thu và sử dụng phòng</h2>${form("report",
    fields(input("Từ ngày","start","datetime-local",report.start),input("Đến ngày","end","datetime-local",report.end)),"Xem báo cáo")}
    <div id="report-result" class="stack"></div></section>`;
}

function reportResult(result) {
  return `<dl class="facts">${fact("Tiền thu",money(result.Thu))}${fact("Hoàn tiền",money(result.Hoan))}
    ${fact("Doanh thu ròng",money(result.Rong))}${fact("Lượt nhận phòng",result.visits)}
    ${fact("Tỷ lệ sử dụng phòng",result.occupancy==null?"—":result.occupancy+"%")}</dl>
    <h3>Đánh giá khách hàng</h3>${result.reviews.length?displayTable(["Đơn đặt","Ngày đánh giá","Điểm","Nhận xét"],
    result.reviews.map(r=>`<tr><td>${e(r.MaDatPhong)}</td><td>${e(dt(r.NgayDanhGia))}</td><td>${r.DiemDanhGia}/5</td>
    <td>${e(r.NoiDungDanhGia)}</td></tr>`).join("")):empty("Kỳ báo cáo chưa có đánh giá.")}`;
}

function staffDialog(command,id,value) {
  const data = state.admin;
  const idField = hidden("id",id);
  const start = dateAfter(0)+"T08:00", end = dateAfter(0)+"T17:00";
  let title, content, action, caption = "Lưu cập nhật";
  if (command==="staff-booking") {
    const b = data.bookings.find(r=>r.MaDatPhong===id);
    modal("Chi tiết đơn đặt",`<div class="stack">${bookingFacts(b)}
      <dl class="facts">${fact("Tổng tiền",money(b.TongTien))}${fact("Đã trả",money(b.TienDaThanhToan))}${fact("Số dư",money(b.SoDu))}</dl>
      ${invoiceHTML(b.invoices)}</div>`);
    return;
  }
  if (command==="room-edit" || command==="rate-edit" || command==="room-status") {
    const r = data.rooms.find(x=>x.MaPhong===id);
    title = r.TenPhong;
    if (command==="room-edit") {
      action = "room_edit";
      content = input("Tên phòng","name","text",r.TenPhong,"required maxlength=70")+textarea("note","Mô tả",r.MoTa,false);
    } else if (command==="rate-edit") {
      action = "rate_edit";
      content = fields(input("Theo giờ (đồng)","hour","number",r.GiaGio,"required min=1 max=999999999 step=1"),
        input("Theo đêm (đồng)","night","number",r.GiaDem,"required min=1 max=999999999 step=1"));
    } else {
      action = "room_status";
      content = select("Trạng thái","status",["TRONG","CAN_DON","BAO_TRI"].map(x=>option(x,display(x),r.TrangThaiPhong)).join(""))+
        textarea("reason","Lý do khi bảo trì","",false);
    }
  } else if (command==="rate-schedule") {
    const k = data.rates.find(r=>r.MaKhungGio===id);
    action = "rate_schedule";
    title = k?"Sửa khung giá":"Thêm khung giá";
    content = (k?hidden("room",k.MaPhong):select("Phòng","room",data.rooms.map(r=>option(r.MaPhong,r.TenPhong)).join("")))+
      fields(input("Tên khung giá","label","text",k?.TenKhungGio,"required maxlength=70"),
        select("Tính theo","unit",option("DEM","Theo đêm",k?.DonViGia)+option("GIO","Theo giờ",k?.DonViGia)))+
      fields(input("Áp dụng từ","start","datetime-local",k?local(k.TuNgay):dateAfter(1)+"T00:00"),
        input("Kết thúc","end","datetime-local",k?local(k.DenNgay):dateAfter(2)+"T00:00"))+
      fields(input("Đơn giá (đồng)","price","number",k?.GiaThue,"required min=1 max=999999999 step=1"),
        input("Giá thêm giờ (đồng)","extra","number",k?.DonGiaGio,"required min=0 max=999999999 step=1"));
  } else if (command==="branch-edit") {
    action="branch_edit";
    title="Thông tin chi nhánh";
    content=input("Địa chỉ","address","text",data.branch.DiaChi)+input("Hotline","hotline","tel",data.branch.Hotline,"required pattern='[0-9]{9,20}'");
  } else if (command==="profile") {
    const k = data.clients.find(x=>x.MaKH===id) || {};
    action="profile";
    title=id?"Sửa hồ sơ khách hàng":"Thêm hồ sơ khách hàng";
    content=input("Họ tên","name","text",k.HoTen,"required maxlength=100")+fields(
      input("Điện thoại","phone","tel",k.SoDienThoai,"required pattern='[0-9]{9,20}'"),
      input("Email","email","email",k.Email,"maxlength=254"));
  } else if (command==="staff-edit") {
    const n = data.staff.find(x=>x.MaNV===id) || {};
    action="staff_edit";
    title=id?"Sửa tài khoản nhân viên":"Thêm tài khoản nhân viên";
    content=input("Họ tên","name","text",n.HoTenNV,"required maxlength=100")+fields(
      input("Tên đăng nhập","username","text",n.TenDangNhap,"required maxlength=40"),
      input("Điện thoại","phone","tel",n.SoDienThoai,"pattern='[0-9]{9,20}'"))+
      select("Vai trò","role",Object.entries(data.roles).map(([key,label])=>option(key,label,n.MaVaiTro)).join(""));
  } else if (command==="score") {
    const n = data.staff.find(x=>x.MaNV===id);
    action="score";
    title=`Điểm và thưởng · ${n.HoTenNV}`;
    content=fields(input("Điểm trên 10","score","number",n.Diem,"required min=0 max=10 step=.1"),
      input("Thưởng (đồng)","bonus","number",n.Thuong,"required min=0 max=100000000 step=1"));
  } else if (command==="shift") {
    action="shift";
    title="Thêm ca làm việc";
    content=fields(input("Bắt đầu","start","datetime-local",start),input("Kết thúc","end","datetime-local",end));
  } else if (command==="assign" || command==="support-assign") {
    const cleaning = command==="assign";
    action=cleaning?"assign":"support_assign";
    title=cleaning?"Giao phiếu dọn phòng":"Giao yêu cầu hỗ trợ";
    const staff = cleaning?data.workers:data.reception;
    if (!staff.length) {
      modal(title,empty("Chi nhánh chưa có nhân viên phù hợp."));
      return;
    }
    content=select("Nhân viên","assignee",staff.map(x=>option(x.MaNV,x.HoTenNV)).join(""),"required");
    caption="Phân công";
  } else if (command==="support-status") {
    action="support_status";
    title=display(value);
    content=hidden("status",value)+textarea("note","Kết quả xử lý","",value!=="DANG_XU_LY");
  } else if (command==="decision") {
    action="decision";
    title=value==="approve"?"Duyệt yêu cầu":"Từ chối yêu cầu";
    content=hidden("decision",value)+textarea("reason","Lý do","",value==="reject");
    caption=value==="approve"?"Duyệt":"Từ chối";
  } else if (command==="staff-payment") {
    action="payment_staff";
    const g = data.bookings.flatMap(b=>b.payments).find(x=>x.MaGiaoDich===id);
    title=display(g.LoaiGiaoDich);
    content=`<p>Số tiền giao dịch <strong>${money(g.SoTien)}</strong></p>`+
      (g.LoaiGiaoDich==="HOAN_TIEN"?"":select("Phương thức","method",methodOptions(g.PhuongThucThanhToan || "VI_DIEN_TU")))+
      note("Giao dịch thử nghiệm. Số tiền luân chuyển thực tế 0 ₫.");
    caption="Xác nhận giao dịch";
  } else if (command==="ledger-note") {
    action="ledger_note";
    title="Ghi chú đối soát";
    content=textarea("note","Kết quả đối chiếu");
  } else if (command==="clean" && value==="damage") {
    action="damage";
    title="Báo hư hại";
    content=textarea("reason","Tình trạng phòng");
    caption="Gửi báo cáo";
  } else if (command==="stay" || command==="clean" || command==="resolve-reset" || command==="staff-status") {
    action = command==="resolve-reset"?"resolve_reset":command==="staff-status"?"staff_status":value;
    title = {checkin:"Xác nhận nhận phòng",checkout:"Xác nhận trả phòng",start_clean:"Bắt đầu dọn phòng",
      done:"Hoàn tất dọn phòng",resolve_reset:"Đặt lại mật khẩu",staff_status:display(value)}[action];
    content=`<p><strong>${e(id)}</strong></p>`+(action==="staff_status"?hidden("status",value):"");
    caption="Xác nhận";
  } else {
    return;
  }
  modal(title,form(action,idField+content,caption));
}


function invoicePrint(id) {
  const bookings = state.route==="nhan-vien" ? state.admin.bookings : [state.detail];
  const booking = bookings.find(b=>b?.invoices.some(i=>i.MaHoaDon===id));
  const invoice = booking.invoices.find(i=>i.MaHoaDon===id);
  const receipt = document.createElement("section");
  receipt.id = "print-receipt";
  receipt.innerHTML = `<h1>TH Homestay</h1><h2>Hóa đơn ${e(id)}</h2>
    <p>${e(booking.TenChiNhanh)} · ${e(booking.DiaChi)}</p><dl class="facts">${fact("Mã đặt phòng",booking.MaDatPhong)}
      ${fact("Ngày xuất",dt(invoice.NgayXuat))}${fact("Khách hàng",booking.HoTen)}${fact("Tiền phòng",money(invoice.TienPhong))}
      ${fact("Phụ phí",money(invoice.PhiThemGio))}${fact("Tổng tiền",money(invoice.TongTien))}
      ${fact("Đã thanh toán",money(invoice.TienDaThanhToan))}${fact("Số dư",money(invoice.SoDu))}</dl>
      ${note("Giao dịch thử nghiệm. Số tiền thu thực tế 0 ₫.")}`;
  document.body.append(receipt);
  window.print();
  receipt.remove();
}

async function renderRoute() {
  if (!state.config) return;
  const [route,tab] = location.hash.slice(1).split("/");
  state.route = openRoutes.includes(route) ? route : "phong";
  state.pageVersion++;
  clearInterval(state.checkoutTimer);
  clearTimeout(state.mailTimer);
  if (dialog.open) dialog.close();
  for (const a of document.querySelectorAll("[data-nav]")) {
    if (a.dataset.nav===state.route) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  const title = {phong:"TH Homestay","chi-nhanh":"Chi nhánh · TH Homestay","tra-cuu":"Tra cứu · TH Homestay",
    "ho-tro":"Hỗ trợ · TH Homestay","thanh-toan":"Thanh toán · TH Homestay","nhan-vien":"Nhân viên · TH Homestay"};
  document.title = title[state.route];
  main.removeAttribute("aria-busy");
  if (state.route==="phong" || state.route==="chi-nhanh") {
    home();
    if (state.route==="chi-nhanh") document.querySelector("#chi-nhanh").scrollIntoView();
    else window.scrollTo(0,0);
  } else {
    window.scrollTo(0,0);
    if (state.route==="tra-cuu") lookupPage();
    else if (state.route==="ho-tro") supportPage();
    else if (state.route==="thanh-toan") await checkoutPage();
    else await adminPage(tab);
  }
}

document.addEventListener("click",async event=>{
  if (event.target.closest(".skip-link")) {
    event.preventDefault();
    main.focus();
    return;
  }
  const target = event.target.closest("[data-cmd]");
  if (!target) return;
  const {cmd,id,value} = target.dataset;
  const room = state.rooms.find(r=>r.MaPhong===id);
  try {
    if (cmd==="close") {
      dialog.close();
    } else if (cmd==="branch") {
      state.search.branch = id;
      refreshBranches();
      document.querySelector(`.branch-card[data-id="${id}"]`)?.focus({preventScroll:true});
      await showRooms();
    } else if (cmd==="gallery") {
      openGallery(room);
    } else if (cmd==="photo-at") {
      goToPhoto(Number(id));
    } else if (cmd==="photo") {
      goToPhoto(state.gallery.index+Number(id));
    } else if (cmd==="book" || cmd==="hotline-book") {
      bookDialog(room,cmd==="hotline-book");
    } else if (cmd==="next") {
      const dates = {...state.roomDates,start:local(room.next.start),end:local(room.next.end)};
      if (dialog.open) dialog.close();
      if (state.route==="nhan-vien") {
        state.hotlineSearch=dates;
        renderStaff(state.admin);
      } else {
        state.search=dates;
        refreshBranches();
        await showRooms();
      }
    } else if (cmd==="request") {
      requestDialog(id);
    } else if (cmd==="payment-link") {
      await startCheckout(state.lookup,id);
    } else if (cmd==="cancel-payment") {
      modal("Hủy thanh toán",form("cancel_payment",hidden("id",id)+note("Sau khi hủy, khung giờ sẽ được trả về lịch phòng."),"Hủy và trả phòng về lịch"));
    } else if (cmd==="print-invoice") {
      invoicePrint(id);
    } else if (cmd==="refresh-lookup") {
      await findBooking(state.lookup);
    } else if (cmd==="retry") {
      target.disabled=true;
      refreshDetail(await api("retry",{...state.lookup,id}));
      notify("Đã tạo lại giao dịch cho khoản phụ phí.");
    } else if (cmd==="review") {
      modal("Đánh giá lưu trú",form("review",select("Số sao","rating",[5,4,3,2,1].map(x=>option(x,`${x}/5`,5)).join(""))+
        textarea("note","Nhận xét","",false),"Gửi đánh giá"));
    } else if (cmd==="linked-support") {
      modal("Hỗ trợ đơn đặt phòng",form("linked-support",textarea("note","Nội dung cần hỗ trợ"),"Gửi yêu cầu"));
    } else if (cmd==="logout") {
      await api("logout");
      state.config.employee = null;
      state.admin = null;
      if (state.route==="nhan-vien" && location.hash==="#nhan-vien") staffLogin();
      else location.hash="nhan-vien";
    } else if (cmd==="forgot") {
      const f = document.querySelector('[data-form="login"]');
      const data = formData(f);
      if (!data.employee) {
        errorAt(f.querySelector(".form-error"),new Error("Chọn tên nhân viên cần đặt lại mật khẩu."));
        f.elements.employee.focus();
        return;
      }
      const staff = f.elements.employee.selectedOptions[0].textContent;
      modal("Quên mật khẩu",form("forgot",`<p>${e(staff)} · ${e(branch(data.branch).TenChiNhanh)}</p>`+
        hidden("employee",data.employee)+hidden("branch",data.branch),"Gửi yêu cầu đặt lại"));
    } else if (state.admin) {
      staffDialog(cmd,id,value);
    }
  } catch(err) {
    notify(err.message);
    target.disabled=false;
  }
});

document.addEventListener("change",event=>{
  const target = event.target;
  if (target.form?.dataset.form==="login" && target.name==="branch") {
    loadEmployees();
  } else if (target.form?.dataset.form==="search" && target.name==="branch") {
    state.search = {...state.search,...formData(target.form)};
    refreshBranches();
    showRooms();
  } else if (target.form?.id==="room-filters") {
    state.search={...state.search,...formData(document.querySelector('[data-form="search"]')),...formData(target.form)};
    showRooms();
  } else if (target.form?.dataset.form==="support" && target.name==="branch") {
    const b = branch(target.value);
    target.form.closest("section").querySelector("p").innerHTML = `Hotline ${phoneLink(b.Hotline)}`;
  }
});
document.addEventListener("input",event=>{
  if (event.target.name==="order-filter") {
    state.orderFilter = event.target.value;
    document.querySelector("#orders-list").innerHTML = ordersList(state.admin.bookings,state.orderFilter);
  }
});
dialog.addEventListener("keydown",event=>{
  if (!state.gallery || !document.querySelector("#gallery-photo")) return;
  if (event.key==="ArrowLeft" || event.key==="ArrowRight") {
    event.preventDefault();
    goToPhoto(state.gallery.index+(event.key==="ArrowLeft"?-1:1));
  }
});
dialog.addEventListener("pointerdown",event=>{
  if (state.gallery && event.target.id==="gallery-photo") state.gallery.startX=event.clientX;
});
dialog.addEventListener("pointerup",event=>{
  if (!state.gallery || state.gallery.startX==null) return;
  const offset = event.clientX-state.gallery.startX;
  state.gallery.startX=null;
  if (Math.abs(offset)>36) goToPhoto(state.gallery.index+(offset<0?1:-1));
});

document.addEventListener("submit",async event=>{
  const node = event.target;
  const action = node.dataset.form;
  if (!action) return;
  event.preventDefault();
  const data = formData(node);
  const inline = dialog.contains(node) ? dialogError : node.querySelector(".form-error");
  if (inline) inline.hidden=true;
  const button = node.querySelector('button[type="submit"]');
  button.disabled=true;
  try {
    if (action==="search") {
      state.search={...state.search,...data,...formData(document.querySelector("#room-filters"))};
      refreshBranches();
      await showRooms();
      document.querySelector("#ket-qua").scrollIntoView({block:"start"});
    } else if (action==="hotline-search") {
      state.hotlineSearch={...state.hotlineSearch,...data};
      await showRooms(true);
    } else if (action==="booking" || action==="hotline_booking") {
      const booking = await api(action,data);
      dialog.close();
      state.lookup = {booking:booking.MaDatPhong,contact:data.email};
      await startCheckout(state.lookup);
    } else if (action==="checkout-payment" || action==="cancel_payment") {
      const result = await api(action==="checkout-payment"?"payment":action,{...data,...state.checkout.credentials});
      if (dialog.open) dialog.close();
      if (result.result==="CAN_DOI_SOAT") notify("Khung giờ đã thay đổi. Lễ tân sẽ kiểm tra giao dịch.");
      await checkoutPage();
    } else if (action==="lookup") {
      await findBooking(data);
    } else if (action==="request") {
      if (data.choice) [data.room,data.rate]=data.choice.split("|");
      refreshDetail(await api("request",{...data,...state.lookup}));
      dialog.close();
      notify("Đã gửi yêu cầu.");
    } else if (action==="review") {
      refreshDetail(await api("review",{...data,...state.lookup}));
      dialog.close();
      notify("Đã ghi nhận đánh giá.");
    } else if (action==="support" || action==="linked-support") {
      const d = action==="linked-support"?{...data,...state.lookup}:data;
      const ticket = await api("support",d);
      if (action==="linked-support") {
        dialog.close();
        await findBooking(state.lookup);
      } else {
        const find = document.querySelector('[data-form="support_lookup"]');
        find.elements.id.value=ticket.id;
        find.elements.contact.value=data.phone;
        document.querySelector("#support-result").innerHTML = ticketHTML({MaHoTro:ticket.id,TrangThai:"MOI_GUI"});
        node.elements.note.value="";
      }
      notify(`Đã gửi yêu cầu ${ticket.id}.`);
    } else if (action==="support_lookup") {
      const ticket = await api("support_lookup",data);
      document.querySelector("#support-result").innerHTML = ticketHTML(ticket);
    } else if (action==="login") {
      state.config.employee = await api("login",data);
      state.orderFilter = "";
      await adminPage();
    } else if (action==="forgot") {
      const result = await api("forgot",data);
      dialog.close();
      notify(result.message);
    } else if (action==="report") {
      const result = await api("report",data);
      state.report=data;
      document.querySelector("#report-result").innerHTML=reportResult(result);
    } else {
      const result = await api(action,data);
      dialog.close();
      if (action==="payment_staff" && result.result==="CAN_DOI_SOAT") {
        notify("Giao dịch cần đối soát.");
      } else {
        notify(result.message || "Đã lưu giao dịch.");
      }
      await adminPage(state.admin.tab);
    }
  } catch(err) {
    if (inline?.isConnected) errorAt(inline,err);
    else notify(err.message);
  } finally {
    button.disabled=false;
  }
});

document.querySelector("#theme").addEventListener("click",()=>{
  setTheme(document.documentElement.dataset.theme==="dark"?"light":"dark");
});
setTheme(localStorage.getItem("th-theme") || "light");
window.addEventListener("hashchange",renderRoute);

async function start() {
  try {
    state.config = await api();
    state.clockOffset = vietnamTime(state.config.clock)-performance.now();
    state.search = defaultSearch(activeBranches()[0].MaChiNhanh);
    const storedCheckout = sessionStorage.getItem("th-checkout");
    if (storedCheckout) state.checkout = JSON.parse(storedCheckout);
    const hotline = activeBranches()[0].Hotline;
    document.querySelector("#footer-hotline").innerHTML=`Hotline ${phoneLink(hotline)}`;
    await renderRoute();
  } catch(err) {
    main.innerHTML = `<div class="shell page"><p class="form-error">${e(err.message)}</p></div>`;
  }
}
start();
