
# -*- coding: utf-8 -*-
import os
import uuid
import html
from datetime import datetime, date, timedelta
from io import BytesIO

import pandas as pd
import streamlit as st
from supabase import create_client
from google import genai

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

# =========================================================
# 1. CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Mộc POS",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

def secret(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return os.getenv(key, default)

SUPABASE_URL = secret("SUPABASE_URL")
SUPABASE_KEY = secret("SUPABASE_KEY")
GEMINI_API_KEY = secret("GEMINI_API_KEY")
STAFF_PIN = str(secret("STAFF_PIN", "1234"))

# =========================================================
# 2. SESSION STATE
# =========================================================

DEFAULTS = {
    "mode": "Khách hàng",
    "staff_logged": False,
    "staff_name": "",
    "cart": [],
    "customer_name": "",
    "customer_phone": "",
    "customer_note": "",
    "customer_ai": [],
    "staff_ai": [],
    "page": "Tổng quan",
    "last_order_code": None
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

# =========================================================
# 3. STYLE
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
}
.stApp {
    background: #F7F7F1;
    color: #263B2B;
}
[data-testid="stSidebar"] {
    background: #203D2B;
}
[data-testid="stSidebar"] * {
    color: #F8F5E9;
}
h1, h2, h3 {
    color: #24432F;
    font-weight: 750;
}
div.stButton > button {
    border-radius: 12px;
    min-height: 42px;
    font-weight: 600;
    border: 1px solid #D9E2D4;
    color: #294832;
}
div.stButton > button[kind="primary"] {
    background: #315C3D;
    color: white;
    border: none;
}
div.stButton > button[kind="primary"]:hover {
    background: #24432F;
    color: white;
}
div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #E6E9DE;
    padding: 15px;
    border-radius: 15px;
}
.moc-hero {
    background: linear-gradient(120deg,#24432F,#527B54);
    padding: 25px;
    border-radius: 18px;
    color: white;
    margin-bottom: 18px;
}
.moc-hero h1 {
    color: white;
    margin: 0;
}
.moc-hero p {
    color: #E5EBDD;
    margin-bottom: 0;
}
.moc-product {
    background: white;
    border: 1px solid #E4E8DF;
    border-radius: 15px;
    padding: 14px;
}
.moc-price {
    color: #315C3D;
    font-weight: 800;
    font-size: 20px;
}
</style>
""", unsafe_allow_html=True)

# =========================================================
# 4. SUPABASE
# =========================================================

@st.cache_resource
def get_supabase():
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_KEY)

try:
    db = get_supabase()
except Exception as e:
    db = None
    st.error(f"Lỗi kết nối Supabase: {e}")

def select_rows(table, filters=None, order=None, limit=None):
    if db is None:
        return []
    try:
        q = db.table(table).select("*")
        if filters:
            for k, v in filters.items():
                q = q.eq(k, v)
        if order:
            q = q.order(order[0], desc=order[1])
        if limit:
            q = q.limit(limit)
        return q.execute().data or []
    except Exception as e:
        st.error(f"Không đọc được dữ liệu {table}: {e}")
        return []

def insert_row(table, data):
    if db is None:
        st.error("Chưa kết nối Supabase.")
        return None
    try:
        result = db.table(table).insert(data).execute()
        return result.data[0] if result.data else None
    except Exception as e:
        st.error(f"Không lưu được dữ liệu: {e}")
        return None

def update_row(table, row_id, data):
    if db is None:
        return False
    try:
        db.table(table).update(data).eq("id", row_id).execute()
        return True
    except Exception as e:
        st.error(f"Lỗi cập nhật: {e}")
        return False

# =========================================================
# 5. GENERAL HELPERS
# =========================================================

def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " ₫"

def rerun():
    st.rerun()

def get_products():
    return [
        p for p in select_rows("products", order=("name", False))
        if p.get("is_active", True)
    ]

def get_toppings():
    return [
        t for t in select_rows("toppings", order=("name", False))
        if t.get("is_active", True)
    ]

def get_orders():
    return select_rows("orders", order=("created_at", True))

def cart_total():
    return sum(int(x["subtotal"]) for x in st.session_state.cart)

def add_cart_item(product, size, sugar, ice, toppings, quantity, note):
    size_extra = {"S": 0, "M": 5000, "L": 10000}.get(size, 0)
    topping_extra = sum(int(t["price"]) for t in toppings)
    unit_price = int(product["price"]) + size_extra + topping_extra

    st.session_state.cart.append({
        "cart_id": str(uuid.uuid4()),
        "product_id": product["id"],
        "name": product["name"],
        "category": product.get("category", ""),
        "size": size,
        "sugar": sugar,
        "ice": ice,
        "toppings": [
            {"name": t["name"], "price": int(t["price"])}
            for t in toppings
        ],
        "quantity": int(quantity),
        "unit_price": unit_price,
        "subtotal": unit_price * int(quantity),
        "note": note
    })

def cart_panel(show_customer_info=False):
    st.subheader("🛒 Giỏ hàng")

    if not st.session_state.cart:
        st.info("Chưa có món nào trong giỏ hàng.")
    else:
        for item in st.session_state.cart:
            with st.container(border=True):
                st.markdown(f"**{item['name']}**")
                st.caption(
                    f"Size {item['size']} · {item['sugar']} đường · {item['ice']}"
                )
                if item["toppings"]:
                    st.caption(
                        "Topping: " + ", ".join(
                            t["name"] for t in item["toppings"]
                        )
                    )
                st.write(
                    f"{item['quantity']} × {money(item['unit_price'])}"
                )
                st.markdown(f"**{money(item['subtotal'])}**")

                if st.button("Xóa món", key=f"del_{item['cart_id']}"):
                    st.session_state.cart = [
                        x for x in st.session_state.cart
                        if x["cart_id"] != item["cart_id"]
                    ]
                    rerun()

    st.divider()
    total = cart_total()
    st.markdown(f"### Tổng cộng: {money(total)}")

    if show_customer_info:
        st.session_state.customer_name = st.text_input(
            "Tên khách hàng",
            value=st.session_state.customer_name,
            placeholder="Nhập tên của bạn"
        )
        st.session_state.customer_phone = st.text_input(
            "Số điện thoại",
            value=st.session_state.customer_phone,
            placeholder="Nhập số điện thoại"
        )
        st.session_state.customer_note = st.text_area(
            "Ghi chú đơn hàng",
            value=st.session_state.customer_note,
            placeholder="Ví dụ: Giao tại quầy, ít túi..."
        )

    return total

# =========================================================
# 6. CREATE ORDER
# =========================================================

def save_order(source, payment_method, customer_name="", customer_phone="",
               customer_note="", staff_name=""):
    if not st.session_state.cart:
        st.warning("Giỏ hàng đang trống.")
        return None

    subtotal = cart_total()
    order_code = (
        "MOC-" + datetime.now().strftime("%y%m%d%H%M%S")
        + "-" + uuid.uuid4().hex[:4].upper()
    )

    order_data = {
        "order_code": order_code,
        "source": source,
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "customer_note": customer_note,
        "staff_name": staff_name,
        "subtotal": subtotal,
        "discount": 0,
        "total": subtotal,
        "payment_method": payment_method,
        "order_status": "Mới",
        "created_at": datetime.now().isoformat()
    }

    order = insert_row("orders", order_data)
    if not order:
        return None

    saved_items = []
    for item in st.session_state.cart:
        row = {
            "order_id": order["id"],
            "product_id": item["product_id"],
            "product_name": item["name"],
            "category": item["category"],
            "size": item["size"],
            "sugar": item["sugar"],
            "ice": item["ice"],
            "toppings": item["toppings"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "subtotal": item["subtotal"],
            "note": item["note"]
        }
        saved = insert_row("order_items", row)
        if saved:
            saved_items.append(saved)

    if len(saved_items) != len(st.session_state.cart):
        st.error(
            "Đơn hàng đã được tạo nhưng có món chưa lưu đầy đủ. "
            "Vui lòng kiểm tra Supabase trước khi tạo lại đơn."
        )
        return None

    st.session_state.cart = []
    st.session_state.last_order_code = order_code
    return order

# =========================================================
# 7. PDF INVOICE
# =========================================================

def invoice_pdf(order, items):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A5,
        rightMargin=25, leftMargin=25,
        topMargin=25, bottomMargin=25
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "MocTitle", parent=styles["Title"],
        alignment=TA_CENTER, textColor=colors.HexColor("#315C3D")
    )
    story = [
        Paragraph("MỘC POS", title),
        Paragraph("HÓA ĐƠN THANH TOÁN", styles["Heading2"]),
        Spacer(1, 8),
        Paragraph(f"Mã đơn: {html.escape(str(order.get('order_code', '')))}", styles["Normal"]),
        Paragraph(f"Khách hàng: {html.escape(str(order.get('customer_name') or 'Khách lẻ'))}", styles["Normal"]),
        Paragraph(f"Ngày: {html.escape(str(order.get('created_at', '')))}", styles["Normal"]),
        Spacer(1, 12)
    ]

    rows = [["Sản phẩm", "SL", "Thành tiền"]]
    for item in items:
        rows.append([
            str(item.get("product_name", "")),
            str(item.get("quantity", 1)),
            money(item.get("subtotal", 0))
        ])

    table = Table(rows, colWidths=[190, 30, 100])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#315C3D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D9E2D4")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 6)
    ]))
    story.extend([
        table, Spacer(1, 12),
        Paragraph(f"Tổng tiền: {money(order.get('total', 0))}", styles["Heading2"]),
        Paragraph("Cảm ơn quý khách!", title)
    ])
    doc.build(story)
    buffer.seek(0)
    return buffer

# =========================================================
# 8. AI CHAT
# =========================================================

def ai_chat(role, prompt, history):
    if not GEMINI_API_KEY:
        return "Chưa cấu hình GEMINI_API_KEY trong Streamlit Secrets."

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        if role == "customer":
            instruction = """
Bạn là Mộc AI, trợ lý tư vấn dành cho khách hàng quán Mộc.
Trả lời bằng tiếng Việt thân thiện, ngắn gọn.
Hỗ trợ tư vấn menu, đồ uống, topping, cách chọn món và giải đáp đặt hàng.
Không tự bịa giá hoặc món. Nếu không có thông tin thì hãy nói khách kiểm tra menu.
Không yêu cầu khách cung cấp mật khẩu, mã OTP hoặc dữ liệu thanh toán nhạy cảm.
"""
        else:
            instruction = """
Bạn là Mộc AI nội bộ dành cho nhân viên quán.
Trả lời bằng tiếng Việt rõ ràng, thực tế.
Hỗ trợ quy trình bán hàng, sử dụng POS, pha chế, xử lý đơn và chăm sóc khách hàng.
Không khẳng định đã thay đổi dữ liệu hoặc thực hiện thao tác trên hệ thống.
"""

        conversation = "\n".join(
            f"{m['role']}: {m['content']}" for m in history[-10:]
        )

        result = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=instruction + "\n\nLịch sử:\n" + conversation
            + "\n\nCâu hỏi mới: " + prompt
        )
        return result.text or "Mình chưa tạo được câu trả lời."
    except Exception as e:
        return f"AI đang gặp lỗi: {e}"

def render_ai(role):
    key = "customer_ai" if role == "customer" else "staff_ai"
    title = "Mộc AI – Tư vấn khách hàng" if role == "customer" else "Mộc AI – Trợ lý nhân viên"

    st.subheader("🤖 " + title)

    for msg in st.session_state[key]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    prompt = st.chat_input(
        "Nhập câu hỏi..." ,
        key=f"chat_input_{role}"
    )

    if prompt:
        st.session_state[key].append({
            "role": "user",
            "content": prompt
        })
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Mộc AI đang trả lời..."):
                answer = ai_chat(
                    role, prompt, st.session_state[key]
                )
                st.markdown(answer)

        st.session_state[key].append({
            "role": "assistant",
            "content": answer
        })

    if st.button("Xóa lịch sử chat", key=f"clear_{role}"):
        st.session_state[key] = []
        rerun()

# =========================================================
# 9. MODE SWITCHER
# =========================================================

st.sidebar.markdown("# 🌿 MỘC POS")
st.sidebar.caption("Hệ thống đặt hàng và quản lý quán")

mode = st.sidebar.radio(
    "Chọn chế độ",
    ["Khách hàng", "Nhân viên"],
    index=0 if st.session_state.mode == "Khách hàng" else 1
)

if mode != st.session_state.mode:
    st.session_state.mode = mode
    st.session_state.page = "Tổng quan"
    rerun()

st.sidebar.divider()

# =========================================================
# 10. CUSTOMER MODE
# =========================================================

if st.session_state.mode == "Khách hàng":

    st.markdown("""
    <div class="moc-hero">
        <h1>🌿 MỘC – Đặt món yêu thích</h1>
        <p>Thức uống ngon, khoảnh khắc thư giãn.</p>
    </div>
    """, unsafe_allow_html=True)

    customer_tab, tracking_tab, ai_tab = st.tabs([
        "🛍️ Đặt món", "📦 Tra cứu đơn", "🤖 Mộc AI"
    ])

    with customer_tab:
        products = get_products()
        toppings = get_toppings()

        left, right = st.columns([1.7, 1])

        with left:
            search = st.text_input(
                "🔎 Tìm món",
                placeholder="Nhập tên đồ uống hoặc món ăn..."
            )

            categories = ["Tất cả"] + sorted(
                list(set(p.get("category", "Khác") for p in products))
            )

            category = st.radio(
                "Danh mục",
                categories,
                horizontal=True
            )

            filtered = products
            if category != "Tất cả":
                filtered = [
                    p for p in filtered
                    if p.get("category") == category
                ]
            if search:
                filtered = [
                    p for p in filtered
                    if search.lower() in p["name"].lower()
                ]

            if not filtered:
                st.info("Hiện chưa có sản phẩm phù hợp.")
            else:
                cols = st.columns(3)
                for i, product in enumerate(filtered):
                    with cols[i % 3]:
                        with st.container(border=True):
                            if product.get("image_url"):
                                st.image(
                                    product["image_url"],
                                    use_container_width=True
                                )
                            st.markdown(f"**{product['name']}**")
                            st.caption(product.get("description") or product.get("category", ""))
                            st.markdown(
                                f"<div class='moc-price'>{money(product['price'])}</div>",
                                unsafe_allow_html=True
                            )

                            with st.expander("Chọn món"):
                                is_food = product.get("category") in [
                                    "Bánh ngọt", "Đồ ăn nhẹ"
                                ]

                                size = st.radio(
                                    "Size",
                                    ["S", "M", "L"],
                                    horizontal=True,
                                    key=f"cus_size_{product['id']}"
                                )
                                sugar = "Không áp dụng" if is_food else st.selectbox(
                                    "Đường",
                                    ["0%", "30%", "50%", "70%", "100%"],
                                    key=f"cus_sugar_{product['id']}"
                                )
                                ice = "Không áp dụng" if is_food else st.selectbox(
                                    "Đá",
                                    ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"],
                                    key=f"cus_ice_{product['id']}"
                                )

                                chosen_toppings = []
                                if not is_food:
                                    for topping in toppings:
                                        if st.checkbox(
                                            f"{topping['name']} (+{money(topping['price'])})",
                                            key=f"cus_top_{product['id']}_{topping['id']}"
                                        ):
                                            chosen_toppings.append(topping)

                                qty = st.number_input(
                                    "Số lượng",
                                    min_value=1,
                                    max_value=30,
                                    value=1,
                                    key=f"cus_qty_{product['id']}"
                                )
                                note = st.text_input(
                                    "Ghi chú món",
                                    key=f"cus_note_{product['id']}"
                                )

                                if st.button(
                                    "Thêm vào giỏ",
                                    key=f"cus_add_{product['id']}",
                                    type="primary",
                                    use_container_width=True
                                ):
                                    add_cart_item(
                                        product, size, sugar, ice,
                                        chosen_toppings, qty, note
                                    )
                                    st.success("Đã thêm vào giỏ hàng.")
                                    rerun()

        with right:
            total = cart_panel(show_customer_info=True)

            payment = st.selectbox(
                "Hình thức nhận đơn",
                ["Thanh toán tại quầy"]
            )

            if st.button(
                "GỬI ĐƠN HÀNG",
                type="primary",
                use_container_width=True,
                disabled=not st.session_state.cart
            ):
                if not st.session_state.customer_name.strip():
                    st.warning("Vui lòng nhập tên khách hàng.")
                elif not st.session_state.customer_phone.strip():
                    st.warning("Vui lòng nhập số điện thoại.")
                else:
                    order = save_order(
                        source="Khách hàng",
                        payment_method=payment,
                        customer_name=st.session_state.customer_name.strip(),
                        customer_phone=st.session_state.customer_phone.strip(),
                        customer_note=st.session_state.customer_note
                    )
                    if order:
                        st.success(
                            f"Đặt hàng thành công! Mã đơn: {order['order_code']}"
                        )
                        st.session_state.customer_name = ""
                        st.session_state.customer_phone = ""
                        st.session_state.customer_note = ""
                        rerun()

            if st.session_state.last_order_code:
                st.info(
                    f"Mã đơn gần nhất: {st.session_state.last_order_code}"
                )

    with tracking_tab:
        st.subheader("Tra cứu trạng thái đơn hàng")
        phone = st.text_input(
            "Số điện thoại đặt hàng",
            key="tracking_phone"
        )
        code = st.text_input(
            "Mã đơn hàng",
            key="tracking_code"
        )

        if st.button("Tra cứu đơn hàng", type="primary"):
            if not phone.strip() or not code.strip():
                st.warning("Vui lòng nhập số điện thoại và mã đơn.")
            else:
                matches = select_rows(
                    "orders",
                    {"order_code": code.strip()}
                )
                matches = [
                    o for o in matches
                    if o.get("customer_phone") == phone.strip()
                ]

                if matches:
                    order = matches[0]
                    st.success("Đã tìm thấy đơn hàng.")
                    st.markdown(f"### {order['order_code']}")
                    st.write("Thời gian:", order.get("created_at", ""))
                    st.write("Tổng tiền:", money(order.get("total", 0)))
                    st.write("Trạng thái:", order.get("order_status", "Mới"))
                    items = select_rows(
                        "order_items", {"order_id": order["id"]}
                    )
                    for item in items:
                        st.write(
                            f"- {item['product_name']} × {item['quantity']}"
                        )
                else:
                    st.error("Không tìm thấy đơn. Hãy kiểm tra lại thông tin.")

    with ai_tab:
        render_ai("customer")

# =========================================================
# 11. STAFF LOGIN
# =========================================================

elif st.session_state.mode == "Nhân viên":

    if not st.session_state.staff_logged:
        st.markdown("""
        <div class="moc-hero">
            <h1>🔐 Khu vực nhân viên</h1>
            <p>Đăng nhập để quản lý hoạt động của quán.</p>
        </div>
        """, unsafe_allow_html=True)

        _, center, _ = st.columns([1, 1.2, 1])
        with center:
            with st.container(border=True):
                staff_name = st.text_input("Tên nhân viên")
                pin = st.text_input("Mã PIN", type="password")

                if st.button(
                    "ĐĂNG NHẬP",
                    type="primary",
                    use_container_width=True
                ):
                    if staff_name.strip() and pin == STAFF_PIN:
                        st.session_state.staff_logged = True
                        st.session_state.staff_name = staff_name.strip()
                        rerun()
                    else:
                        st.error("Tên nhân viên hoặc PIN không đúng.")

                st.caption("PIN mặc định nếu chưa cấu hình: 1234")

        st.stop()

    # =====================================================
    # 12. STAFF NAVIGATION
    # =====================================================

    pages = [
        "Tổng quan",
        "Bán hàng tại quầy",
        "Quản lý đơn hàng",
        "Màn hình pha chế",
        "Sản phẩm",
        "Topping",
        "Lịch sử hóa đơn",
        "Báo cáo doanh thu",
        "AI nhân viên",
        "Cài đặt"
    ]

    st.sidebar.markdown(f"**Nhân viên:** {st.session_state.staff_name}")

    selected_page = st.sidebar.radio(
        "Chức năng nhân viên",
        pages,
        index=pages.index(st.session_state.page)
        if st.session_state.page in pages else 0
    )
    st.session_state.page = selected_page

    if st.sidebar.button("Đăng xuất nhân viên"):
        st.session_state.staff_logged = False
        st.session_state.staff_name = ""
        st.session_state.page = "Tổng quan"
        rerun()

    st.markdown(f"""
    <div class="moc-hero">
        <h1>🌿 MỘC POS – Nhân viên</h1>
        <p>Xin chào {html.escape(st.session_state.staff_name)} ·
        {datetime.now().strftime("%d/%m/%Y %H:%M")}</p>
    </div>
    """, unsafe_allow_html=True)

    # =====================================================
    # 13. STAFF DASHBOARD
    # =====================================================

    if st.session_state.page == "Tổng quan":
        st.subheader("📊 Tổng quan hoạt động")

        orders = get_orders()
        today = date.today()

        today_orders = []
        for o in orders:
            try:
                created = datetime.fromisoformat(
                    str(o["created_at"]).replace("Z", "+00:00")
                ).date()
                if created == today and o.get("order_status") != "Đã hủy":
                    today_orders.append(o)
            except Exception:
                pass

        revenue = sum(int(o.get("total", 0)) for o in today_orders)
        pending = [
            o for o in orders
            if o.get("order_status") in ["Mới", "Đang pha chế"]
        ]

        c1, c2, c3 = st.columns(3)
        c1.metric("Doanh thu hôm nay", money(revenue))
        c2.metric("Đơn hàng hôm nay", len(today_orders))
        c3.metric("Đơn cần xử lý", len(pending))

        st.markdown("### Đơn hàng mới nhất")
        for order in orders[:8]:
            with st.container(border=True):
                st.markdown(
                    f"**{order['order_code']}** · {money(order['total'])}"
                )
                st.caption(
                    f"{order.get('source', '')} · "
                    f"{order.get('customer_name') or 'Khách lẻ'} · "
                    f"{order.get('order_status', '')}"
                )

    # =====================================================
    # 14. STAFF POS
    # =====================================================

    elif st.session_state.page == "Bán hàng tại quầy":
        st.subheader("🛍️ Tạo đơn tại quầy")

        products = get_products()
        toppings = get_toppings()

        left, right = st.columns([1.7, 1])

        with left:
            search = st.text_input(
                "Tìm sản phẩm",
                key="staff_search"
            )
            categories = ["Tất cả"] + sorted(
                list(set(p.get("category", "Khác") for p in products))
            )
            category = st.radio(
                "Danh mục",
                categories,
                horizontal=True,
                key="staff_category"
            )

            filtered = products
            if category != "Tất cả":
                filtered = [
                    p for p in filtered
                    if p.get("category") == category
                ]
            if search:
                filtered = [
                    p for p in filtered
                    if search.lower() in p["name"].lower()
                ]

            cols = st.columns(3)
            for i, product in enumerate(filtered):
                with cols[i % 3]:
                    with st.container(border=True):
                        st.markdown(f"**{product['name']}**")
                        st.markdown(f"### {money(product['price'])}")

                        with st.expander("Chọn món"):
                            size = st.radio(
                                "Size",
                                ["S", "M", "L"],
                                horizontal=True,
                                key=f"staff_size_{product['id']}"
                            )
                            sugar = st.selectbox(
                                "Đường",
                                ["0%", "30%", "50%", "70%", "100%"],
                                key=f"staff_sugar_{product['id']}"
                            )
                            ice = st.selectbox(
                                "Đá",
                                ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"],
                                key=f"staff_ice_{product['id']}"
                            )

                            selected_toppings = []
                            for topping in toppings:
                                if st.checkbox(
                                    f"{topping['name']} (+{money(topping['price'])})",
                                    key=f"staff_top_{product['id']}_{topping['id']}"
                                ):
                                    selected_toppings.append(topping)

                            qty = st.number_input(
                                "Số lượng",
                                min_value=1,
                                max_value=50,
                                value=1,
                                key=f"staff_qty_{product['id']}"
                            )
                            note = st.text_input(
                                "Ghi chú",
                                key=f"staff_note_{product['id']}"
                            )

                            if st.button(
                                "Thêm vào giỏ",
                                key=f"staff_add_{product['id']}",
                                type="primary"
                            ):
                                add_cart_item(
                                    product, size, sugar, ice,
                                    selected_toppings, qty, note
                                )
                                rerun()

        with right:
            cart_panel()
            customer_name = st.text_input(
                "Tên khách (không bắt buộc)",
                key="counter_customer"
            )
            customer_phone = st.text_input(
                "Số điện thoại (không bắt buộc)",
                key="counter_phone"
            )
            payment = st.selectbox(
                "Thanh toán",
                ["Tiền mặt", "Chuyển khoản", "Thẻ", "Thanh toán sau"]
            )

            if st.button(
                "TẠO ĐƠN TẠI QUẦY",
                type="primary",
                use_container_width=True,
                disabled=not st.session_state.cart
            ):
                order = save_order(
                    source="Nhân viên",
                    payment_method=payment,
                    customer_name=customer_name,
                    customer_phone=customer_phone,
                    staff_name=st.session_state.staff_name
                )
                if order:
                    st.success(f"Đã tạo đơn {order['order_code']}")
                    rerun()

    # =====================================================
    # 15. ORDER MANAGEMENT
    # =====================================================

    elif st.session_state.page == "Quản lý đơn hàng":
        st.subheader("📦 Quản lý đơn hàng")

        orders = get_orders()
        status_filter = st.selectbox(
            "Lọc trạng thái",
            ["Tất cả", "Mới", "Đang pha chế", "Hoàn thành", "Đã hủy"]
        )

        if status_filter != "Tất cả":
            orders = [
                o for o in orders
                if o.get("order_status") == status_filter
            ]

        for order in orders:
            with st.expander(
                f"{order['order_code']} · {money(order['total'])} · {order.get('order_status', '')}"
            ):
                st.write("Nguồn đơn:", order.get("source", ""))
                st.write("Khách hàng:", order.get("customer_name", "Khách lẻ"))
                st.write("Điện thoại:", order.get("customer_phone", ""))
                st.write("Nhân viên:", order.get("staff_name", ""))
                st.write("Ghi chú:", order.get("customer_note", ""))

                items = select_rows(
                    "order_items", {"order_id": order["id"]}
                )
                for item in items:
                    st.write(
                        f"- {item['product_name']} × {item['quantity']} "
                        f"({money(item['subtotal'])})"
                    )

                new_status = st.selectbox(
                    "Cập nhật trạng thái",
                    ["Mới", "Đang pha chế", "Hoàn thành", "Đã hủy"],
                    index=[
                        "Mới", "Đang pha chế", "Hoàn thành", "Đã hủy"
                    ].index(order.get("order_status", "Mới")),
                    key=f"status_{order['id']}"
                )

                if st.button(
                    "Lưu trạng thái",
                    key=f"save_status_{order['id']}"
                ):
                    if update_row(
                        "orders", order["id"],
                        {"order_status": new_status}
                    ):
                        st.success("Đã cập nhật trạng thái.")
                        rerun()

    # =====================================================
    # 16. KITCHEN
    # =====================================================

    elif st.session_state.page == "Màn hình pha chế":
        st.subheader("👨‍🍳 Màn hình pha chế")

        orders = [
            o for o in get_orders()
            if o.get("order_status") in ["Mới", "Đang pha chế"]
        ]

        if not orders:
            st.success("Không có đơn cần pha chế.")
        else:
            cols = st.columns(2)
            for i, order in enumerate(orders):
                with cols[i % 2]:
                    with st.container(border=True):
                        st.markdown(f"### {order['order_code']}")
                        st.caption(
                            f"{order.get('source', '')} · "
                            f"{order.get('customer_name') or 'Khách lẻ'}"
                        )
                        st.markdown(
                            f"**{order.get('order_status', 'Mới')}**"
                        )

                        items = select_rows(
                            "order_items", {"order_id": order["id"]}
                        )
                        for item in items:
                            st.write(
                                f"**{item['product_name']}** × {item['quantity']}"
                            )
                            st.caption(
                                f"Size {item.get('size')} · "
                                f"{item.get('sugar')} đường · {item.get('ice')}"
                            )
                            if item.get("toppings"):
                                st.caption(
                                    "Topping: " + ", ".join(
                                        t["name"] for t in item["toppings"]
                                    )
                                )
                            if item.get("note"):
                                st.warning(item["note"])

                        if order["order_status"] == "Mới":
                            next_status = "Đang pha chế"
                            button_text = "Bắt đầu pha chế"
                        else:
                            next_status = "Hoàn thành"
                            button_text = "Hoàn thành đơn"

                        if st.button(
                            button_text,
                            key=f"kitchen_{order['id']}",
                            type="primary",
                            use_container_width=True
                        ):
                            update_row(
                                "orders", order["id"],
                                {"order_status": next_status}
                            )
                            rerun()

    # =====================================================
    # 17. PRODUCTS
    # =====================================================

    elif st.session_state.page == "Sản phẩm":
        st.subheader("📦 Quản lý sản phẩm")

        with st.expander("＋ Thêm sản phẩm"):
            with st.form("new_product"):
                name = st.text_input("Tên sản phẩm")
                category = st.selectbox(
                    "Danh mục",
                    [
                        "Trà sữa", "Trà trái cây", "Cà phê",
                        "Đá xay", "Bánh ngọt", "Đồ ăn nhẹ", "Khác"
                    ]
                )
                price = st.number_input(
                    "Giá bán", min_value=0, step=1000
                )
                description = st.text_input("Mô tả")
                image_url = st.text_input("Đường dẫn hình ảnh (URL)")
                active = st.checkbox("Đang kinh doanh", value=True)

                if st.form_submit_button("Lưu sản phẩm"):
                    if name.strip() and price > 0:
                        result = insert_row("products", {
                            "name": name.strip(),
                            "category": category,
                            "price": int(price),
                            "description": description,
                            "image_url": image_url,
                            "is_active": active
                        })
                        if result:
                            st.success("Đã thêm sản phẩm.")
                            rerun()
                    else:
                        st.warning("Vui lòng nhập tên và giá hợp lệ.")

        products = select_rows("products", order=("name", False))
        if products:
            st.dataframe(
                pd.DataFrame(products),
                use_container_width=True,
                hide_index=True
            )

            ids = [p["id"] for p in products]
            chosen_id = st.selectbox(
                "Chọn sản phẩm cần sửa",
                ids,
                format_func=lambda x: next(
                    p["name"] for p in products if p["id"] == x
                )
            )
            p = next(x for x in products if x["id"] == chosen_id)

            with st.form("update_product"):
                name = st.text_input("Tên", value=p["name"])
                category = st.text_input(
                    "Danh mục", value=p.get("category", "Khác")
                )
                price = st.number_input(
                    "Giá", min_value=0,
                    value=int(p.get("price", 0)), step=1000
                )
                description = st.text_input(
                    "Mô tả", value=p.get("description") or ""
                )
                image_url = st.text_input(
                    "URL hình ảnh", value=p.get("image_url") or ""
                )
                active = st.checkbox(
                    "Đang kinh doanh",
                    value=p.get("is_active", True)
                )

                if st.form_submit_button("Cập nhật sản phẩm"):
                    ok = update_row("products", chosen_id, {
                        "name": name.strip(),
                        "category": category.strip(),
                        "price": int(price),
                        "description": description,
                        "image_url": image_url,
                        "is_active": active
                    })
                    if ok:
                        st.success("Đã cập nhật.")
                        rerun()

    # =====================================================
    # 18. TOPPINGS
    # =====================================================

    elif st.session_state.page == "Topping":
        st.subheader("🧋 Quản lý topping")

        with st.form("new_topping"):
            name = st.text_input("Tên topping")
            price = st.number_input("Giá topping", min_value=0, step=1000)
            active = st.checkbox("Đang kinh doanh", value=True)

            if st.form_submit_button("Thêm topping"):
                if name.strip():
                    result = insert_row("toppings", {
                        "name": name.strip(),
                        "price": int(price),
                        "is_active": active
                    })
                    if result:
                        st.success("Đã thêm topping.")
                        rerun()
                else:
                    st.warning("Nhập tên topping.")

        toppings = select_rows("toppings", order=("name", False))
        for topping in toppings:
            with st.expander(
                f"{topping['name']} · {money(topping['price'])}"
            ):
                with st.form(f"edit_top_{topping['id']}"):
                    name = st.text_input(
                        "Tên", value=topping["name"]
                    )
                    price = st.number_input(
                        "Giá", min_value=0,
                        value=int(topping["price"]), step=1000
                    )
                    active = st.checkbox(
                        "Đang bán",
                        value=topping.get("is_active", True)
                    )

                    if st.form_submit_button("Lưu thay đổi"):
                        update_row("toppings", topping["id"], {
                            "name": name.strip(),
                            "price": int(price),
                            "is_active": active
                        })
                        rerun()

    # =====================================================
    # 19. INVOICE HISTORY
    # =====================================================

    elif st.session_state.page == "Lịch sử hóa đơn":
        st.subheader("🧾 Lịch sử hóa đơn")

        orders = get_orders()
        search = st.text_input("Tìm mã đơn hoặc tên khách hàng")

        if search:
            orders = [
                o for o in orders
                if search.lower() in str(o.get("order_code", "")).lower()
                or search.lower() in str(o.get("customer_name", "")).lower()
            ]

        for order in orders:
            with st.expander(
                f"{order['order_code']} · {money(order['total'])}"
            ):
                st.write("Khách:", order.get("customer_name", "Khách lẻ"))
                st.write("Điện thoại:", order.get("customer_phone", ""))
                st.write("Nguồn:", order.get("source", ""))
                st.write("Thanh toán:", order.get("payment_method", ""))
                st.write("Trạng thái:", order.get("order_status", ""))

                items = select_rows(
                    "order_items", {"order_id": order["id"]}
                )
                for item in items:
                    st.write(
                        f"- {item['product_name']} × {item['quantity']} "
                        f"– {money(item['subtotal'])}"
                    )

                pdf = invoice_pdf(order, items)
                st.download_button(
                    "Tải hóa đơn PDF",
                    data=pdf,
                    file_name=f"{order['order_code']}.pdf",
                    mime="application/pdf",
                    key=f"invoice_{order['id']}"
                )

    # =====================================================
    # 20. REVENUE REPORT
    # =====================================================

    elif st.session_state.page == "Báo cáo doanh thu":
        st.subheader("📊 Báo cáo doanh thu")

        orders = [
            o for o in get_orders()
            if o.get("order_status") != "Đã hủy"
        ]

        if not orders:
            st.info("Chưa có dữ liệu đơn hàng.")
        else:
            df = pd.DataFrame(orders)
            df["created_at"] = pd.to_datetime(
                df["created_at"], errors="coerce", utc=True
            )
            df["total"] = pd.to_numeric(
                df["total"], errors="coerce"
            ).fillna(0)

            # Chuyển thời gian về múi giờ Việt Nam
            df["local_date"] = (
                df["created_at"]
                .dt.tz_convert("Asia/Ho_Chi_Minh")
                .dt.date
            )

            today = date.today()
            month = today.month
            year = today.year

            today_df = df[df["local_date"] == today]
            month_df = df[
                (df["created_at"].dt.tz_convert("Asia/Ho_Chi_Minh").dt.month == month)
                & (df["created_at"].dt.tz_convert("Asia/Ho_Chi_Minh").dt.year == year)
            ]

            a, b, c = st.columns(3)
            a.metric("Doanh thu hôm nay", money(today_df["total"].sum()))
            b.metric("Doanh thu tháng này", money(month_df["total"].sum()))
            c.metric("Đơn hàng tháng này", len(month_df))

            st.markdown("### Doanh thu theo ngày")
            days = st.selectbox("Thời gian", [7, 30, 90])
            start = today - timedelta(days=days - 1)
            period_df = df[df["local_date"] >= start].copy()

            if not period_df.empty:
                daily = period_df.groupby("local_date")["total"].sum()
                st.bar_chart(daily)

            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "Xuất báo cáo CSV",
                data=csv,
                file_name="moc_pos_report.csv",
                mime="text/csv"
            )

            st.markdown("### Sản phẩm bán chạy")
            all_items = []
            for order in orders:
                all_items.extend(
                    select_rows("order_items", {"order_id": order["id"]})
                )

            if all_items:
                item_df = pd.DataFrame(all_items)
                best = (
                    item_df.groupby("product_name")["quantity"]
                    .sum().sort_values(ascending=False).head(10)
                )
                st.bar_chart(best)

    # =====================================================
    # 21. STAFF AI
    # =====================================================

    elif st.session_state.page == "AI nhân viên":
        render_ai("staff")

    # =====================================================
    # 22. SETTINGS
    # =====================================================

    elif st.session_state.page == "Cài đặt":
        st.subheader("⚙️ Cài đặt hệ thống")
        st.write("Tên ứng dụng: Mộc POS")
        st.write("Phiên bản: 3.0")
        st.write("Cơ sở dữ liệu: Supabase")

        st.success("Supabase đã kết nối.")

        if GEMINI_API_KEY:
            st.success("Gemini API đã được cấu hình.")
        else:
            st.warning("Chưa cấu hình Gemini API.")

        st.info(
            "Quản lý thông tin kết nối trong Streamlit Secrets. "
            "Không nhập API key trực tiếp vào giao diện công khai."
        )

# =========================================================
# 23. FOOTER
# =========================================================

st.markdown("---")
st.caption(
    "🌿 Mộc POS · Hệ thống đặt hàng và quản lý · "
    + datetime.now().strftime("%d/%m/%Y %H:%M")
)
