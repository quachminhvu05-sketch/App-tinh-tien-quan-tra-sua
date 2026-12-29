
# -*- coding: utf-8 -*-
import os
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
from supabase import create_client
from google import genai

# =========================================================
# 1. CẤU HÌNH
# =========================================================

st.set_page_config(
    page_title="Mộc POS - Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

def get_secret(key, default=""):
    try:
        return st.secrets.get(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")
GEMINI_API_KEY = get_secret("GEMINI_API_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Thiếu SUPABASE_URL hoặc SUPABASE_KEY trong Streamlit Secrets.")
    st.stop()

@st.cache_resource
def connect_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)

try:
    db = connect_supabase()
except Exception as e:
    st.error("Không thể kết nối Supabase.")
    st.code(str(e))
    st.stop()

GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
PAYMENTS = ["Tiền mặt", "Chuyển khoản", "Thẻ", "Khác"]

# =========================================================
# 2. GIAO DIỆN
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Be Vietnam Pro', sans-serif;
}
.stApp {
    background: #f7f7f4;
}
section[data-testid="stSidebar"] {
    background: #203b35;
}
section[data-testid="stSidebar"] * {
    color: white !important;
}
.hero {
    background: linear-gradient(120deg, #203b35, #42665a);
    color: white;
    padding: 25px;
    border-radius: 16px;
    margin-bottom: 22px;
}
.hero h1 {
    color: white;
    margin: 0;
    font-size: 28px;
}
.hero p {
    color: #e1ebe5;
    margin-bottom: 0;
}
div.stButton > button {
    border-radius: 9px;
}
div.stButton > button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
}
</style>
""", unsafe_allow_html=True)

def header(title, subtitle):
    st.markdown(
        f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True
    )

def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " đ"

def notify_error(error):
    st.error("Đã xảy ra lỗi khi thao tác với dữ liệu.")
    st.code(str(error))

# =========================================================
# 3. HÀM LÀM VIỆC VỚI SUPABASE
# =========================================================

def get_products(active_only=False):
    query = db.table("products").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])

def get_toppings(active_only=False):
    query = db.table("toppings").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])

def get_orders(start=None, end=None):
    query = db.table("orders").select("*")
    if start:
        query = query.gte("created_at", str(start) + " 00:00:00")
    if end:
        query = query.lte("created_at", str(end) + " 23:59:59")
    result = query.order("id", desc=True).execute()
    return pd.DataFrame(result.data or [])

def get_order_items(order_id):
    result = (
        db.table("order_items")
        .select("*")
        .eq("order_id", order_id)
        .execute()
    )
    return pd.DataFrame(result.data or [])

def get_setting(key, default=""):
    result = (
        db.table("settings")
        .select("setting_value")
        .eq("setting_key", key)
        .limit(1)
        .execute()
    )
    if result.data:
        return result.data[0].get("setting_value", default)
    return default

def save_setting(key, value):
    db.table("settings").upsert(
        {
            "setting_key": key,
            "setting_value": str(value)
        },
        on_conflict="setting_key"
    ).execute()

# =========================================================
# 4. GIỎ HÀNG VÀ THANH TOÁN
# =========================================================

if "cart" not in st.session_state:
    st.session_state.cart = []

def add_to_cart(product, quantity, size, size_price, topping_names,
                topping_price, sugar, ice, note):
    base_price = int(product["price"])
    unit_price = base_price + size_price + topping_price

    st.session_state.cart.append({
        "name": product["name"],
        "category": product["category"],
        "size": size,
        "size_price": size_price,
        "toppings": topping_names,
        "toppings_price": topping_price,
        "sugar": sugar,
        "ice": ice,
        "temperature": "Lạnh",
        "quantity": quantity,
        "unit_price": unit_price,
        "line_total": unit_price * quantity,
        "note": note
    })

def cart_total():
    return sum(item["line_total"] for item in st.session_state.cart)

def save_order(customer, phone, staff, note, payment, received,
               discount_type, discount_value, vat_percent):
    cart = st.session_state.cart

    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    subtotal = cart_total()

    if discount_type == "Phần trăm":
        discount = round(subtotal * discount_value / 100)
    elif discount_type == "Số tiền":
        discount = min(subtotal, discount_value)
    else:
        discount = 0

    before_vat = max(0, subtotal - discount)
    vat = round(before_vat * vat_percent / 100)
    total = before_vat + vat

    if received < total:
        raise ValueError("Số tiền khách đưa chưa đủ.")

    invoice_code = (
        "MOC-" + datetime.now().strftime("%y%m%d-%H%M%S")
    )

    order_data = {
        "invoice_code": invoice_code,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_name": customer,
        "customer_phone": phone,
        "staff": staff,
        "note": note,
        "subtotal": subtotal,
        "discount_type": discount_type,
        "discount_value": discount_value,
        "discount_amount": discount,
        "surcharge": 0,
        "vat_percent": vat_percent,
        "vat_amount": vat,
        "total": total,
        "received": received,
        "change_amount": received - total,
        "payment_method": payment
    }

    result = db.table("orders").insert(order_data).execute()

    if not result.data:
        raise RuntimeError("Không tạo được hóa đơn.")

    order_id = result.data[0]["id"]

    item_rows = []
    for item in cart:
        item_rows.append({
            "order_id": order_id,
            "product_name": item["name"],
            "category": item["category"],
            "size": item["size"],
            "size_price": item["size_price"],
            "toppings": ", ".join(item["toppings"]) or "Không",
            "toppings_price": item["toppings_price"],
            "sugar": item["sugar"],
            "ice": item["ice"],
            "temperature": item["temperature"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "line_total": item["line_total"],
            "note": item["note"]
        })

    db.table("order_items").insert(item_rows).execute()
    st.session_state.cart = []

    return invoice_code, total, received - total

# =========================================================
# 5. MENU ĐIỀU HƯỚNG
# =========================================================

with st.sidebar:
    st.markdown("# ☕ MỘC POS")
    st.caption("HỆ THỐNG QUẢN LÝ BÁN HÀNG")
    st.divider()

    page = st.radio(
        "DANH MỤC",
        [
            "Bán hàng",
            "Sản phẩm",
            "Lịch sử hóa đơn",
            "Báo cáo",
            "Cài đặt",
            "Chatbot AI"
        ]
    )

    st.divider()
    st.caption("Mộc POS · Supabase")

# =========================================================
# 6. TRANG BÁN HÀNG
# =========================================================

if page == "Bán hàng":
    header("Quản lý bán hàng", "Chọn món · Tùy chỉnh · Thanh toán")

    try:
        products = get_products(active_only=True)
        toppings = get_toppings(active_only=True)
    except Exception as e:
        notify_error(e)
        st.stop()

    if products.empty:
        st.warning("Chưa có sản phẩm. Hãy thêm sản phẩm trong mục Sản phẩm.")
    else:
        left, right = st.columns([1.2, 1], gap="large")

        with left:
            st.subheader("☕ Thực đơn")

            keyword = st.text_input("Tìm kiếm sản phẩm")
            category = st.selectbox(
                "Danh mục",
                ["Tất cả"] + CATEGORIES
            )

            filtered = products.copy()

            if category != "Tất cả":
                filtered = filtered[
                    filtered["category"] == category
                ]

            if keyword:
                filtered = filtered[
                    filtered["name"].str.contains(
                        keyword, case=False, na=False
                    )
                ]

            for _, product in filtered.iterrows():
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])

                    with c1:
                        st.markdown(f"**{product['name']}**")
                        st.caption(product["category"])
                        st.write(money(product["price"]))

                    with c2:
                        if st.button(
                            "＋ Thêm",
                            key=f"add_{product['id']}",
                            use_container_width=True
                        ):
                            add_to_cart(
                                product,
                                1,
                                "M",
                                0,
                                [],
                                0,
                                "100%",
                                "100%",
                                ""
                            )
                            st.rerun()

            with st.expander("Tùy chỉnh món trước khi thêm"):
                selected_name = st.selectbox(
                    "Chọn sản phẩm",
                    filtered["name"].tolist() if not filtered.empty
                    else products["name"].tolist()
                )

                selected_product = products[
                    products["name"] == selected_name
                ].iloc[0]

                quantity = st.number_input(
                    "Số lượng", min_value=1, max_value=100, value=1
                )

                size = st.selectbox("Kích cỡ", ["S", "M", "L"])
                size_price = {"S": 0, "M": 5000, "L": 10000}[size]

                topping_options = (
                    toppings["name"].tolist()
                    if not toppings.empty else []
                )

                selected_toppings = st.multiselect(
                    "Topping", topping_options
                )

                topping_price = 0
                if selected_toppings:
                    topping_price = int(
                        toppings[
                            toppings["name"].isin(selected_toppings)
                        ]["price"].sum()
                    )

                sugar = st.selectbox(
                    "Đường", ["100%", "70%", "50%", "30%", "Không đường"]
                )
                ice = st.selectbox(
                    "Đá", ["100%", "70%", "50%", "30%", "Không đá"]
                )
                item_note = st.text_input("Ghi chú món")

                if st.button(
                    "Thêm món đã tùy chỉnh",
                    type="primary",
                    use_container_width=True
                ):
                    add_to_cart(
                        selected_product,
                        quantity,
                        size,
                        size_price,
                        selected_toppings,
                        topping_price,
                        sugar,
                        ice,
                        item_note
                    )
                    st.success("Đã thêm món vào giỏ hàng.")
                    st.rerun()

        with right:
            st.subheader("🛒 Giỏ hàng")

            if not st.session_state.cart:
                st.info("Chưa có sản phẩm trong giỏ hàng.")
            else:
                for index, item in enumerate(st.session_state.cart):
                    with st.container(border=True):
                        st.markdown(f"**{item['name']}**")
                        st.caption(
                            f"Size {item['size']} · SL: {item['quantity']}"
                        )
                        st.write(money(item["line_total"]))

                        if item["toppings"]:
                            st.caption(
                                "Topping: " + ", ".join(item["toppings"])
                            )

                        if st.button(
                            "Xóa món",
                            key=f"remove_{index}"
                        ):
                            st.session_state.cart.pop(index)
                            st.rerun()

                st.divider()
                st.markdown(
                    f"### Tổng tiền: {money(cart_total())}"
                )

                if st.button(
                    "Xóa toàn bộ giỏ hàng",
                    use_container_width=True
                ):
                    st.session_state.cart = []
                    st.rerun()

            st.divider()
            st.subheader("💳 Thanh toán")

            with st.form("checkout_form"):
                customer = st.text_input("Tên khách hàng")
                phone = st.text_input("Số điện thoại")
                staff = st.text_input("Nhân viên")
                note = st.text_input("Ghi chú hóa đơn")

                discount_type = st.selectbox(
                    "Loại giảm giá",
                    ["Không giảm", "Phần trăm", "Số tiền"]
                )

                discount_value = 0
                if discount_type == "Phần trăm":
                    discount_value = st.number_input(
                        "Giảm giá (%)", 0, 100, 0
                    )
                elif discount_type == "Số tiền":
                    discount_value = st.number_input(
                        "Giảm giá (VND)", 0, 100000000, 0, step=1000
                    )

                vat_percent = st.number_input(
                    "VAT (%)", 0.0, 100.0, 0.0, step=0.5
                )

                payment = st.selectbox("Thanh toán", PAYMENTS)

                subtotal = cart_total()
                if discount_type == "Phần trăm":
                    discount = round(subtotal * discount_value / 100)
                elif discount_type == "Số tiền":
                    discount = min(subtotal, discount_value)
                else:
                    discount = 0

                total = round(
                    max(0, subtotal - discount) * (1 + vat_percent / 100)
                )

                st.markdown(f"**Cần thanh toán: {money(total)}**")

                received = st.number_input(
                    "Tiền khách đưa (VND)",
                    min_value=0,
                    value=int(total),
                    step=1000
                )

                submit = st.form_submit_button(
                    "XÁC NHẬN THANH TOÁN",
                    type="primary",
                    use_container_width=True
                )

                if submit:
                    try:
                        code, paid, change = save_order(
                            customer,
                            phone,
                            staff,
                            note,
                            payment,
                            received,
                            discount_type,
                            discount_value,
                            vat_percent
                        )
                        st.success(f"Thanh toán thành công! Mã: {code}")
                        st.info(f"Tiền thừa: {money(change)}")
                    except Exception as e:
                        notify_error(e)

# =========================================================
# 7. QUẢN LÝ SẢN PHẨM VÀ TOPPING
# =========================================================

elif page == "Sản phẩm":
    header("Quản lý sản phẩm", "Thêm, sửa và quản lý thực đơn")

    tab1, tab2 = st.tabs(["Sản phẩm", "Topping"])

    with tab1:
        try:
            products = get_products()
            if not products.empty:
                show_columns = [
                    c for c in
                    ["id", "name", "category", "price", "active", "image_url"]
                    if c in products.columns
                ]
                st.dataframe(
                    products[show_columns],
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander("＋ Thêm sản phẩm"):
                with st.form("add_product"):
                    name = st.text_input("Tên sản phẩm")
                    category = st.selectbox("Danh mục", CATEGORIES)
                    price = st.number_input(
                        "Giá bán", min_value=0, value=30000, step=1000
                    )
                    image_url = st.text_input("Đường dẫn ảnh (không bắt buộc)")
                    active = st.checkbox("Đang kinh doanh", value=True)

                    if st.form_submit_button("Lưu sản phẩm"):
                        if not name.strip():
                            st.warning("Vui lòng nhập tên sản phẩm.")
                        else:
                            db.table("products").insert({
                                "name": name.strip(),
                                "category": category,
                                "price": price,
                                "image_url": image_url.strip(),
                                "active": 1 if active else 0
                            }).execute()
                            st.success("Đã thêm sản phẩm.")
                            st.rerun()

            if not products.empty:
                with st.expander("Chỉnh sửa hoặc xóa sản phẩm"):
                    selected_id = st.selectbox(
                        "Chọn sản phẩm",
                        products["id"].tolist(),
                        format_func=lambda x: (
                            products.loc[
                                products["id"] == x, "name"
                            ].iloc[0]
                        )
                    )

                    product = products[
                        products["id"] == selected_id
                    ].iloc[0]

                    with st.form("edit_product"):
                        new_name = st.text_input(
                            "Tên", value=str(product["name"])
                        )
                        new_category = st.selectbox(
                            "Danh mục",
                            CATEGORIES,
                            index=(
                                CATEGORIES.index(product["category"])
                                if product["category"] in CATEGORIES else 0
                            )
                        )
                        new_price = st.number_input(
                            "Giá",
                            min_value=0,
                            value=int(product["price"]),
                            step=1000
                        )
                        new_active = st.checkbox(
                            "Đang kinh doanh",
                            value=bool(product["active"])
                        )
                        save = st.form_submit_button("Cập nhật")

                        if save:
                            db.table("products").update({
                                "name": new_name.strip(),
                                "category": new_category,
                                "price": new_price,
                                "active": 1 if new_active else 0
                            }).eq("id", selected_id).execute()
                            st.success("Đã cập nhật.")
                            st.rerun()

                    if st.button("Xóa sản phẩm", type="secondary"):
                        db.table("products").delete().eq(
                            "id", selected_id
                        ).execute()
                        st.success("Đã xóa sản phẩm.")
                        st.rerun()

        except Exception as e:
            notify_error(e)

    with tab2:
        try:
            toppings = get_toppings()
            if not toppings.empty:
                st.dataframe(
                    toppings,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander("＋ Thêm topping"):
                with st.form("add_topping"):
                    topping_name = st.text_input("Tên topping")
                    topping_price = st.number_input(
                        "Giá topping", min_value=0, value=5000, step=1000
                    )
                    if st.form_submit_button("Thêm topping"):
                        if topping_name.strip():
                            db.table("toppings").insert({
                                "name": topping_name.strip(),
                                "price": topping_price,
                                "active": 1
                            }).execute()
                            st.success("Đã thêm topping.")
                            st.rerun()

            if not toppings.empty:
                with st.expander("Xóa topping"):
                    topping_id = st.selectbox(
                        "Chọn topping cần xóa",
                        toppings["id"].tolist(),
                        format_func=lambda x: toppings.loc[
                            toppings["id"] == x, "name"
                        ].iloc[0]
                    )
                    if st.button("Xác nhận xóa topping"):
                        db.table("toppings").delete().eq(
                            "id", topping_id
                        ).execute()
                        st.success("Đã xóa topping.")
                        st.rerun()

        except Exception as e:
            notify_error(e)

# =========================================================
# 8. LỊCH SỬ HÓA ĐƠN
# =========================================================

elif page == "Lịch sử hóa đơn":
    header("Lịch sử hóa đơn", "Tra cứu các giao dịch đã thanh toán")

    col1, col2 = st.columns(2)
    start = col1.date_input(
        "Từ ngày", value=date.today() - timedelta(days=30)
    )
    end = col2.date_input("Đến ngày", value=date.today())

    keyword = st.text_input("Tìm mã hóa đơn")

    try:
        orders = get_orders(start, end)

        if not orders.empty:
            if keyword:
                orders = orders[
                    orders["invoice_code"].astype(str).str.contains(
                        keyword, case=False, na=False
                    )
                ]

            st.dataframe(
                orders,
                use_container_width=True,
                hide_index=True
            )

            if not orders.empty:
                selected_code = st.selectbox(
                    "Xem chi tiết hóa đơn",
                    orders["invoice_code"].tolist()
                )

                order = orders[
                    orders["invoice_code"] == selected_code
                ].iloc[0]

                st.subheader("Chi tiết hóa đơn")
                st.write("Mã hóa đơn:", order["invoice_code"])
                st.write("Khách hàng:", order.get("customer_name", ""))
                st.write("Thời gian:", order.get("created_at", ""))
                st.write("Tổng thanh toán:", money(order["total"]))

                items = get_order_items(order["id"])
                st.dataframe(
                    items,
                    use_container_width=True,
                    hide_index=True
                )
        else:
            st.info("Chưa có hóa đơn trong khoảng thời gian này.")

    except Exception as e:
        notify_error(e)

# =========================================================
# 9. BÁO CÁO DOANH THU
# =========================================================

elif page == "Báo cáo":
    header("Báo cáo doanh thu", "Theo dõi hiệu quả kinh doanh")

    period = st.selectbox(
        "Thời gian",
        ["Hôm nay", "7 ngày gần nhất", "Tháng này", "Tất cả"]
    )

    today = date.today()

    if period == "Hôm nay":
        start = today
    elif period == "7 ngày gần nhất":
        start = today - timedelta(days=6)
    elif period == "Tháng này":
        start = today.replace(day=1)
    else:
        start = date(2000, 1, 1)

    try:
        report = get_orders(start)

        if report.empty:
            st.info("Chưa có dữ liệu doanh thu.")
        else:
            revenue = int(report["total"].sum())
            count = len(report)
            average = round(revenue / count) if count else 0

            c1, c2, c3 = st.columns(3)
            c1.metric("Tổng doanh thu", money(revenue))
            c2.metric("Số hóa đơn", count)
            c3.metric("Trung bình hóa đơn", money(average))

            report["Ngày"] = pd.to_datetime(
                report["created_at"]
            ).dt.date.astype(str)

            daily = report.groupby(
                "Ngày", as_index=False
            )["total"].sum()

            daily.columns = ["Ngày", "Doanh thu"]

            st.subheader("Doanh thu theo ngày")
            st.bar_chart(daily.set_index("Ngày"))

            st.subheader("Phương thức thanh toán")
            payment = report.groupby(
                "payment_method", as_index=False
            )["total"].sum()

            payment.columns = ["Phương thức", "Doanh thu"]
            st.dataframe(
                payment,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("Danh sách giao dịch")
            st.dataframe(
                report,
                use_container_width=True,
                hide_index=True
            )

    except Exception as e:
        notify_error(e)

# =========================================================
# 10. CÀI ĐẶT CỬA HÀNG
# =========================================================

elif page == "Cài đặt":
    header("Cài đặt cửa hàng", "Quản lý thông tin cửa hàng")

    try:
        with st.form("shop_settings"):
            shop_name = st.text_input(
                "Tên cửa hàng",
                value=get_setting("shop_name", "MỘC COFFEE & TEA")
            )
            shop_address = st.text_input(
                "Địa chỉ",
                value=get_setting("shop_address", "")
            )
            shop_phone = st.text_input(
                "Số điện thoại",
                value=get_setting("shop_phone", "")
            )

            if st.form_submit_button("Lưu cài đặt", type="primary"):
                save_setting("shop_name", shop_name)
                save_setting("shop_address", shop_address)
                save_setting("shop_phone", shop_phone)
                st.success("Đã lưu thông tin cửa hàng.")

    except Exception as e:
        notify_error(e)

# =========================================================
# 11. CHATBOT AI GEMINI
# =========================================================

elif page == "Chatbot AI":
    header("Trợ lý AI Mộc POS", "Hỗ trợ quản lý và vận hành cửa hàng")

    if not GEMINI_API_KEY:
        st.warning(
            "Bạn chưa cấu hình GEMINI_API_KEY trong Streamlit Secrets."
        )
    else:
        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []

        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        prompt = st.chat_input(
            "Nhập câu hỏi về bán hàng, sản phẩm hoặc vận hành quán..."
        )

        if prompt:
            st.session_state.chat_history.append({
                "role": "user",
                "content": prompt
            })

            with st.chat_message("user"):
                st.markdown(prompt)

            try:
                client = genai.Client(api_key=GEMINI_API_KEY)

                history_text = "\n".join(
                    [
                        f"{m['role']}: {m['content']}"
                        for m in st.session_state.chat_history[-10:]
                    ]
                )

                response = client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=(
                        "Bạn là trợ lý AI của cửa hàng Mộc Coffee & Tea. "
                        "Hãy trả lời bằng tiếng Việt, dễ hiểu, ngắn gọn "
                        "và tập trung vào quản lý quán, bán hàng, menu, "
                        "chăm sóc khách hàng và marketing.\n\n"
                        + history_text
                    )
                )

                answer = response.text or "AI chưa tạo được câu trả lời."

                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": answer
                })

                with st.chat_message("assistant"):
                    st.markdown(answer)

            except Exception as e:
                notify_error(e)

        if st.button("Xóa lịch sử trò chuyện"):
            st.session_state.chat_history = []
            st.rerun()

# =========================================================
# 12. CHÂN TRANG
# =========================================================

st.sidebar.divider()
st.sidebar.caption("Mộc POS · Mini Point of Sale")
