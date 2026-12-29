
# -*- coding: utf-8 -*-
import os
import uuid
import html
from datetime import datetime, date, timedelta
from io import BytesIO

import pandas as pd
import streamlit as st
from supabase import create_client, Client
from google import genai

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)

# =========================================================
# 1. CẤU HÌNH
# =========================================================

st.set_page_config(
    page_title="Mộc POS - Quản lý bán hàng",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded"
)

GEMINI_MODEL = "gemini-3.5-flash-lite"

CATEGORIES = ["Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"]
DRINK_SIZES = {"S": 0, "M": 5000, "L": 10000}
PAYMENT_METHODS = ["Tiền mặt", "Chuyển khoản", "Thẻ", "Khác"]

PRODUCT_IMAGE_URLS = {
    # Mỗi món dùng một URL ảnh riêng, không dùng ảnh danh mục làm ảnh thay thế.
    "Trà sữa truyền thống": "https://images.unsplash.com/photo-1676693420436-7fa448f054eb?auto=format&fit=crop&w=900&q=85",
    "Trà sữa matcha": "https://qitea.fi/assets/img/main/matcha.jpg",
    "Trà đào cam sả": "https://catalogue.bikanervala.com/cdn/shop/files/PeachIceTea.jpg?v=1776850460&width=1020",
    "Trà vải": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bạc xỉu": "https://chaosuonbebu.com/cdn/shop/files/cafe-sua-tuoi-bac-siu_2.jpg?v=1738581102",
    "Cà phê sữa": "https://images.rawpixel.com/image_800/cHJpdmF0ZS9sci9pbWFnZXMvd2Vic2l0ZS8yMDI2LTAzL3Jhd3BpeGVsb2ZmaWNlOF9hX3NpbmdsZV9yZWFsaXN0aWNfaWNlZF9sYXR0ZV9pc29sYXRlZF9vbl9wdXJlX19jNWViMTYwNy04NGEzLTRkN2MtOWFiMy01ZDIxNDBkOGVjYWZfMS5qcGc.jpg",
    "Matcha đá xay": "https://img.postershop.me/cdn-cgi/image/width%3D1024%2Cformat%3Dwebp/https%3A/img.postershop.me/5168/65a765f7-82dd-4eaf-bf5c-6c510b7354ef_image.jpeg",
    "Chocolate đá xay": "https://tb-static.uber.com/prod/image-proc/processed_images/b48549ede43b17fb82c8621555e39649/58f691da9eaef86b0b51f9b2c483fe63.jpeg",
    "Bánh tiramisu": "https://beyazevgazinosu.com/upload/menu/8/TATLI2-Photoroom.jpg",
    "Croissant bơ": "https://131310657.cdn6.editmysite.com/uploads/1/3/1/3/131310657/IMJLMW4D7Q2GTXF6RCMFWXYX.jpeg",
    "Cheesecake": "https://www.lavanguardia.com/uploads/2023/06/06/647f14707eb62.jpeg",
    "Bánh mousse chocolate": "https://snapcalorie-webflow-website.s3.us-east-2.amazonaws.com/media/food_pics_v2/chocolate_mousse_cake.jpg",
    "Khoai tây chiên": "https://assets.nextorder.co/menu-items/1mhw0ETNljCJDV2uZia4/generated_1770758079800.png",
    "Sandwich gà": "https://d1w7312wesee68.cloudfront.net/a_QoHEnOU-GjtlmawAPumABWuGHnUmc5QVwuP8wVJQo/resize%3Afit%3A720%3A720/plain/s3%3A/toasttab/restaurants/restaurant-89188000000000000/menu/items/2/item-600000000391896522_1663085585.jpg",
    "Gà viên chiên": "https://i.pinimg.com/736x/03/a8/32/03a83294abd7471bb72982adf296160a.jpg",
    "Xúc xích chiên": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85"
}

TOPPING_IMAGE_URL = "https://images.unsplash.com/photo-1558857563-b371033873b8?auto=format&fit=crop&w=500&q=80"

CATEGORY_IMAGE_URLS = {
    "Nước uống": "https://images.unsplash.com/photo-1758705206938-a196ac3ae3bb?auto=format&fit=crop&w=900&q=85",
    "Bánh": "https://images.unsplash.com/photo-1740782440952-cecf53abe574?auto=format&fit=crop&w=900&q=85",
    "Đồ ăn nhẹ": "https://images.unsplash.com/photo-1739595418232-929b8c146027?auto=format&fit=crop&w=900&q=85",
    "Khác": "https://images.unsplash.com/photo-1658238124280-5b0eb91ebd01?auto=format&fit=crop&w=900&q=85"
}

# =========================================================
# 2. KẾT NỐI SUPABASE
# =========================================================

def get_secret(name):
    try:
        value = st.secrets.get(name, "")
        if value:
            return value
    except Exception:
        pass
    return os.getenv(name, "")


SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error(
        "Chưa cấu hình SUPABASE_URL hoặc SUPABASE_KEY. "
        "Hãy thêm hai giá trị này trong Streamlit Secrets."
    )
    st.stop()

try:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("products").select("id").limit(1).execute()
except Exception as e:
    st.error(f"Không thể kết nối Supabase: {e}")
    st.stop()


# =========================================================
# 3. GIAO DIỆN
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
    background: linear-gradient(115deg,#203b35,#42665a);
    color: white;
    padding: 25px;
    border-radius: 16px;
    margin-bottom: 20px;
}
.hero h1 {
    color: white;
    margin: 0;
    font-size: 27px;
}
.hero p {
    color: #e1ebe5;
    margin-bottom: 0;
}
.metric-card {
    background: white;
    border: 1px solid #e5e8e1;
    border-radius: 14px;
    padding: 17px;
}
.metric-label {
    color: #68736c;
    font-size: 12px;
}
.metric-value {
    color: #203b35;
    font-size: 23px;
    font-weight: 800;
}
div[data-testid="stButton"] button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #315b4d;
    border-color: #315b4d;
    border-radius: 10px;
}
div[data-testid="stButton"] button,
div[data-testid="stFormSubmitButton"] button {
    border-radius: 10px;
}
/* ===== FIX: INPUT TEXT CONTRAST ===== */
/* Sidebar currently forces every descendant to white; override form controls. */
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] [data-baseweb="input"] input,
section[data-testid="stSidebar"] [data-baseweb="textarea"] textarea,
section[data-testid="stSidebar"] [data-baseweb="select"] input {
    background-color: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}

section[data-testid="stSidebar"] input::placeholder,
section[data-testid="stSidebar"] textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}

/* Main page and sidebar: all common Streamlit input widgets */
.stTextInput input,
.stNumberInput input,
.stDateInput input,
.stTimeInput input,
.stTextArea textarea,
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea {
    background: #ffffff !important;
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
    caret-color: #173b32 !important;
    opacity: 1 !important;
}

.stTextInput input::placeholder,
.stNumberInput input::placeholder,
.stTextArea textarea::placeholder,
[data-baseweb="input"] input::placeholder,
[data-baseweb="textarea"] textarea::placeholder {
    color: #778780 !important;
    -webkit-text-fill-color: #778780 !important;
    opacity: 1 !important;
}

[data-baseweb="select"] > div {
    background: #ffffff !important;
}
[data-baseweb="select"] input,
[data-baseweb="select"] span,
[data-baseweb="select"] div {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}
[data-baseweb="popover"],
[data-baseweb="menu"],
[role="listbox"],
[role="option"] {
    background: #ffffff !important;
    color: #173b32 !important;
}
[role="option"] * {
    color: #173b32 !important;
    -webkit-text-fill-color: #173b32 !important;
}

.stTextInput label,
.stNumberInput label,
.stDateInput label,
.stTimeInput label,
.stTextArea label,
.stSelectbox label {
    color: #244b40 !important;
}

.stTextInput [data-baseweb="input"],
.stNumberInput [data-baseweb="input"],
.stDateInput [data-baseweb="input"],
.stTimeInput [data-baseweb="input"],
.stTextArea [data-baseweb="textarea"] {
    border: 1px solid #b8c9c1 !important;
    border-radius: 9px !important;
}

/* Keep staff sidebar labels white, but never force input text to white. */
section[data-testid="stSidebar"] .stTextInput label,
section[data-testid="stSidebar"] .stNumberInput label,
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stTextArea label {
    color: #ffffff !important;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# 4. HÀM CƠ BẢN
# =========================================================

def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def safe_image(product):
    name = str(product.get("name", "")).strip()
    category = product.get("category", "Khác")
    # Dùng ảnh đã lưu trong Supabase trước để nhân viên có thể thay ảnh sau này.
    image = product.get("image_url")
    if image:
        return image
    return PRODUCT_IMAGE_URLS.get(
        name, CATEGORY_IMAGE_URLS.get(category, CATEGORY_IMAGE_URLS["Khác"])
    )


def get_products(active_only=True):
    query = supabase.table("products").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])


def get_toppings(active_only=True):
    query = supabase.table("toppings").select("*")
    if active_only:
        query = query.eq("active", 1)
    result = query.order("name").execute()
    return pd.DataFrame(result.data or [])


def get_setting(key, default=""):
    result = (
        supabase.table("settings")
        .select("setting_value")
        .eq("setting_key", key)
        .limit(1)
        .execute()
    )
    if result.data:
        return result.data[0].get("setting_value", default)
    return default


def save_setting(key, value):
    supabase.table("settings").upsert({
        "setting_key": key,
        "setting_value": str(value)
    }, on_conflict="setting_key").execute()


def get_order(order_id):
    result = (
        supabase.table("orders")
        .select("*")
        .eq("id", order_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def get_order_items(order_id):
    result = (
        supabase.table("order_items")
        .select("*")
        .eq("order_id", order_id)
        .execute()
    )
    return pd.DataFrame(result.data or [])


# =========================================================
# 5. KHỞI TẠO DỮ LIỆU MẶC ĐỊNH
# =========================================================

def init_data():
    products = supabase.table("products").select("id").limit(1).execute()

    if not products.data:
        samples = [
            ("Trà sữa truyền thống", "Nước uống", 30000),
            ("Trà sữa matcha", "Nước uống", 35000),
            ("Trà đào cam sả", "Nước uống", 35000),
            ("Trà vải", "Nước uống", 32000),
            ("Bạc xỉu", "Nước uống", 29000),
            ("Cà phê sữa", "Nước uống", 27000),
            ("Matcha đá xay", "Nước uống", 45000),
            ("Chocolate đá xay", "Nước uống", 45000),
            ("Bánh tiramisu", "Bánh", 42000),
            ("Croissant bơ", "Bánh", 30000),
            ("Cheesecake", "Bánh", 45000),
            ("Bánh mousse chocolate", "Bánh", 40000),
            ("Khoai tây chiên", "Đồ ăn nhẹ", 35000),
            ("Sandwich gà", "Đồ ăn nhẹ", 39000),
            ("Gà viên chiên", "Đồ ăn nhẹ", 35000),
            ("Xúc xích chiên", "Đồ ăn nhẹ", 25000)
        ]

        rows = []
        for name, category, price in samples:
            rows.append({
                "name": name,
                "category": category,
                "price": price,
                "active": 1,
                "image_url": PRODUCT_IMAGE_URLS.get(
                    name, CATEGORY_IMAGE_URLS.get(category, "")
                )
            })

        supabase.table("products").insert(rows).execute()

    # Cập nhật ảnh mặc định một lần cho dữ liệu đã có trong Supabase.
    # Sau đó nhân viên có thể tự thay ảnh mà không bị ghi đè mỗi lần tải app.
    # Cập nhật lại ảnh trà sữa và bạc xỉu theo URL mới.
    if get_setting("menu_images_v2", "") != "done":
        for product_name in ("Trà sữa truyền thống", "Bạc xỉu"):
            image_url = PRODUCT_IMAGE_URLS[product_name]
            supabase.table("products").update({
                "image_url": image_url
            }).eq("name", product_name).execute()

        save_setting("menu_images_v2", "done")
            # Cập nhật lại ảnh trà sữa và bạc xỉu theo URL mới.
    if get_setting("menu_images_v2", "") != "done":
        for product_name in ("Trà sữa truyền thống", "Bạc xỉu"):
            image_url = PRODUCT_IMAGE_URLS[product_name]
            supabase.table("products").update({
                "image_url": image_url
            }).eq("name", product_name).execute()

        save_setting("menu_images_v2", "done")

    toppings = supabase.table("toppings").select("id").limit(1).execute()

    if not toppings.data:
        rows = [
            {"name": "Trân châu đen", "price": 7000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Trân châu trắng", "price": 7000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Thạch trái cây", "price": 6000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Pudding trứng", "price": 8000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Kem cheese", "price": 10000, "active": 1, "image_url": TOPPING_IMAGE_URL},
            {"name": "Shot espresso", "price": 10000, "active": 1, "image_url": TOPPING_IMAGE_URL}
        ]
        supabase.table("toppings").insert(rows).execute()

    defaults = {
        "shop_name": "MỘC COFFEE & TEA",
        "shop_address": "",
        "shop_phone": ""
    }

    for key, value in defaults.items():
        existing = (
            supabase.table("settings")
            .select("setting_key")
            .eq("setting_key", key)
            .limit(1)
            .execute()
        )
        if not existing.data:
            save_setting(key, value)


try:
    init_data()
except Exception as e:
    st.error(f"Lỗi khởi tạo dữ liệu Supabase: {e}")
    st.stop()


# =========================================================
# 6. SESSION STATE
# =========================================================

if "cart" not in st.session_state:
    st.session_state.cart = []

if "last_order_id" not in st.session_state:
    st.session_state.last_order_id = None

if "gemini_chat_history" not in st.session_state:
    st.session_state.gemini_chat_history = []

if "customer_cart" not in st.session_state:
    st.session_state.customer_cart = []

if "staff_authenticated" not in st.session_state:
    st.session_state.staff_authenticated = False


# =========================================================
# 7. TÍNH TIỀN VÀ THANH TOÁN
# =========================================================

def calculate_total(
    subtotal,
    discount_type,
    discount_value,
    surcharge,
    vat_percent
):
    subtotal = max(0, int(subtotal))

    if discount_type == "Phần trăm":
        discount = round(
            subtotal * min(max(float(discount_value), 0), 100) / 100
        )
    elif discount_type == "Số tiền":
        discount = min(subtotal, max(0, int(discount_value)))
    else:
        discount = 0

    surcharge = max(0, int(surcharge))
    before_vat = max(0, subtotal - discount + surcharge)
    vat = round(
        before_vat * min(max(float(vat_percent), 0), 100) / 100
    )

    return {
        "subtotal": subtotal,
        "discount": discount,
        "surcharge": surcharge,
        "vat": vat,
        "total": before_vat + vat
    }


def save_order(
    cart,
    customer_name,
    customer_phone,
    staff,
    note,
    totals,
    discount_type,
    discount_value,
    vat_percent,
    received,
    payment_method,
    order_status="Hoàn tất"
):
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")

    if received < totals["total"]:
        raise ValueError("Số tiền khách đưa chưa đủ.")

    invoice_code = (
        "POS-" + datetime.now().strftime("%y%m%d-%H%M%S")
        + "-" + uuid.uuid4().hex[:4].upper()
    )

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    change = int(received) - totals["total"]

    order_data = {
        "invoice_code": invoice_code,
        "created_at": now,
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "staff": staff,
        "note": note,
        "subtotal": totals["subtotal"],
        "discount_type": discount_type,
        "discount_value": float(discount_value),
        "discount_amount": totals["discount"],
        "surcharge": totals["surcharge"],
        "vat_percent": float(vat_percent),
        "vat_amount": totals["vat"],
        "total": totals["total"],
        "received": int(received),
        "change_amount": change,
        "payment_method": payment_method,
        "order_status": order_status
    }

    result = (
        supabase.table("orders")
        .insert(order_data)
        .execute()
    )

    if not result.data:
        raise RuntimeError("Không nhận được dữ liệu hóa đơn từ Supabase.")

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

    if item_rows:
        supabase.table("order_items").insert(item_rows).execute()

    return order_id


# =========================================================
# 8. XUẤT HÓA ĐƠN PDF
# =========================================================

def create_pdf(order, items):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm
    )

    styles = getSampleStyleSheet()
    regular_font = "Helvetica"
    bold_font = "Helvetica-Bold"

    font_pairs = [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        ),
        (
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/arialbd.ttf"
        )
    ]

    for regular_path, bold_path in font_pairs:
        if os.path.exists(regular_path):
            try:
                pdfmetrics.registerFont(TTFont("POSFont", regular_path))
                regular_font = "POSFont"

                if os.path.exists(bold_path):
                    pdfmetrics.registerFont(
                        TTFont("POSFontBold", bold_path)
                    )
                    bold_font = "POSFontBold"
                break
            except Exception:
                pass

    title_style = ParagraphStyle(
        "TitleVN",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=18,
        alignment=1,
        textColor=colors.HexColor("#203b35")
    )

    normal_style = ParagraphStyle(
        "NormalVN",
        parent=styles["Normal"],
        fontName=regular_font,
        fontSize=9,
        leading=13
    )

    center_style = ParagraphStyle(
        "CenterVN",
        parent=normal_style,
        alignment=1
    )

    shop_name = html.escape(
        get_setting("shop_name", "MỘC COFFEE & TEA")
    )
    shop_address = html.escape(get_setting("shop_address", ""))
    shop_phone = html.escape(get_setting("shop_phone", ""))

    story = [
        Paragraph(shop_name, title_style),
        Paragraph(shop_address or " ", center_style),
        Paragraph(
            f"Điện thoại: {shop_phone}" if shop_phone else " ",
            center_style
        ),
        Spacer(1, 8 * mm),
        Paragraph("HÓA ĐƠN THANH TOÁN", title_style),
        Spacer(1, 5 * mm),
        Paragraph(
            f"Mã hóa đơn: {html.escape(str(order['invoice_code']))}",
            normal_style
        ),
        Paragraph(
            f"Thời gian: {html.escape(str(order['created_at']))}",
            normal_style
        ),
        Paragraph(
            f"Khách hàng: {html.escape(str(order.get('customer_name') or 'Khách lẻ'))}",
            normal_style
        ),
        Paragraph(
            f"Nhân viên: {html.escape(str(order.get('staff') or '—'))}",
            normal_style
        ),
        Paragraph(
            f"Trạng thái: {html.escape(str(order.get('order_status') or 'Hoàn tất'))}",
            normal_style
        ),
        Spacer(1, 5 * mm)
    ]

    rows = [["Tên món", "SL", "Đơn giá", "Thành tiền"]]

    if not items.empty:
        for _, item in items.iterrows():
            detail = (
                f"<b>{html.escape(str(item['product_name']))}</b><br/>"
                f"Nhóm: {html.escape(str(item.get('category') or ''))}<br/>"
                f"Size: {html.escape(str(item.get('size') or 'Không áp dụng'))}<br/>"
                f"Topping: {html.escape(str(item.get('toppings') or 'Không'))}<br/>"
                f"Ghi chú: {html.escape(str(item.get('note') or '—'))}"
            )

            rows.append([
                Paragraph(detail, normal_style),
                str(item["quantity"]),
                money(item["unit_price"]),
                money(item["line_total"])
            ])

    table = Table(
        rows,
        colWidths=[95 * mm, 12 * mm, 30 * mm, 35 * mm],
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eee9")),
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))

    story.extend([table, Spacer(1, 5 * mm)])

    summary = [
        ["Tiền hàng", money(order["subtotal"])],
        ["Giảm giá", money(order["discount_amount"])],
        ["Phụ thu", money(order["surcharge"])],
        ["VAT", money(order["vat_amount"])],
        ["TỔNG THANH TOÁN", money(order["total"])],
        ["Khách đưa", money(order["received"])],
        ["Tiền thừa", money(order["change_amount"])],
        ["Phương thức", order["payment_method"]]
    ]

    summary_table = Table(
        summary,
        colWidths=[120 * mm, 52 * mm]
    )

    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular_font),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEABOVE", (0, 4), (-1, 4), 1, colors.HexColor("#203b35")),
        ("FONTNAME", (0, 4), (-1, 4), bold_font),
        ("FONTSIZE", (0, 4), (-1, 4), 12)
    ]))

    story.extend([
        summary_table,
        Spacer(1, 8 * mm),
        Paragraph("Cảm ơn quý khách và hẹn gặp lại!", center_style)
    ])

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================
# 9. MENU ĐIỀU HƯỚNG - KHÁCH HÀNG / NHÂN VIÊN
# =========================================================

with st.sidebar:
    st.markdown("## ☕ MỘC POS")
    st.caption("Mộc hiện đại · kem, xanh lá, nâu cà phê")

    app_mode = st.radio(
        "CHẾ ĐỘ SỬ DỤNG",
        ["Khách hàng", "Nhân viên"],
        horizontal=True,
        key="app_mode"
    )

    if app_mode == "Khách hàng":
        page = "Khách hàng"
        st.caption("Chọn món và gửi đơn đến quầy.")
    elif not st.session_state.staff_authenticated:
        page = "Đăng nhập nhân viên"
    else:
        page = st.radio(
            "DANH MỤC NHÂN VIÊN",
            [
                "Bán hàng",
                "Màn hình pha chế",
                "Sản phẩm",
                "Lịch sử hóa đơn",
                "Báo cáo",
                "Cài đặt",
                "Chatbot AI"
            ],
            key="staff_page"
        )
        if st.button("Đăng xuất nhân viên", use_container_width=True):
            st.session_state.staff_authenticated = False
            st.rerun()

    st.divider()
    st.caption("Mini POS · Supabase")

if page == "Đăng nhập nhân viên":
    st.markdown("""
    <div class="hero">
        <h1>Khu vực nhân viên</h1>
        <p>Nhập mã PIN để truy cập bán hàng và quản lý cửa hàng.</p>
    </div>
    """, unsafe_allow_html=True)
    staff_pin = get_secret("STAFF_PIN")
    if not staff_pin:
        st.error("Chưa cấu hình STAFF_PIN trong Streamlit Secrets.")
    else:
        with st.form("staff_login_form"):
            entered_pin = st.text_input("Mã PIN nhân viên", type="password")
            login = st.form_submit_button("Đăng nhập", type="primary")
            if login:
                if entered_pin and entered_pin == str(staff_pin):
                    st.session_state.staff_authenticated = True
                    st.success("Đăng nhập thành công.")
                    st.rerun()
                else:
                    st.error("Mã PIN không chính xác.")
    st.info("Khách hàng có thể chuyển về chế độ Khách hàng ở thanh bên.")


# =========================================================
# 10. TRANG BÁN HÀNG
# =========================================================

if page == "Khách hàng":
    shop_title = get_setting("shop_name", "MỘC COFFEE & TEA")
    st.markdown(f"""
    <div class="hero">
        <h1>☕ {html.escape(shop_title)}</h1>
        <p>Chọn món yêu thích · Tùy chỉnh theo khẩu vị · Đặt món nhanh chóng</p>
    </div>
    """, unsafe_allow_html=True)

    try:
        customer_products = get_products(active_only=True)
        customer_toppings = get_toppings(active_only=True)
    except Exception as e:
        st.error(f"Không thể tải thực đơn: {e}")
        st.stop()

    if customer_products.empty:
        st.info("Thực đơn đang được cập nhật. Vui lòng quay lại sau.")
    else:
        f1, f2 = st.columns([1, 2])
        customer_group = f1.selectbox(
            "Danh mục", ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
            key="customer_group"
        )
        customer_search = f2.text_input(
            "Tìm món", placeholder="Bạn muốn dùng món gì?", key="customer_search"
        )
        visible_products = customer_products.copy()
        if customer_group != "Tất cả":
            visible_products = visible_products[visible_products["category"] == customer_group]
        if customer_search:
            visible_products = visible_products[
                visible_products["name"].str.contains(customer_search, case=False, na=False)
            ]

        st.subheader("Thực đơn của Mộc")
        if visible_products.empty:
            st.info("Không tìm thấy món phù hợp.")
        else:
            menu_cols = st.columns(4)
            for i, (_, product) in enumerate(visible_products.iterrows()):
                with menu_cols[i % 4]:
                    with st.container(border=True):
                        st.image(safe_image(product), use_container_width=True)
                        st.markdown(f"**{product['name']}**")
                        st.caption(product["category"])
                        st.markdown(f"**{money(product['price'])}**")

        if not visible_products.empty:
            product_ids = visible_products["id"].tolist()
            selected_customer_id = st.selectbox(
                "Chọn món để tùy chỉnh",
                product_ids,
                format_func=lambda x: (
                    f"{visible_products[visible_products.id == x].iloc[0]['name']} · "
                    f"{money(visible_products[visible_products.id == x].iloc[0]['price'])}"
                ),
                key="customer_selected_product"
            )
            selected_customer_product = visible_products[
                visible_products["id"] == selected_customer_id
            ].iloc[0]
            customer_is_drink = selected_customer_product["category"] == "Nước uống"
            with st.container(border=True):
                detail_left, detail_right = st.columns([1, 2])
                detail_left.image(safe_image(selected_customer_product), use_container_width=True)
                with detail_right:
                    st.markdown(f"### {selected_customer_product['name']}")
                    st.markdown(f"**{money(selected_customer_product['price'])}**")
                    with st.form("customer_add_to_cart"):
                        customer_qty = st.number_input("Số lượng", 1, 20, 1, key="customer_qty")
                        if customer_is_drink:
                            ca, cb = st.columns(2)
                            customer_size = ca.selectbox("Size", list(DRINK_SIZES.keys()), key="customer_size")
                            customer_sugar = cb.selectbox("Đường", ["0%", "25%", "50%", "75%", "100%"], index=2, key="customer_sugar")
                            customer_ice = st.selectbox("Lượng đá", ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"], index=2, key="customer_ice")
                            customer_temperature = st.radio("Nhiệt độ", ["Lạnh", "Nóng"], horizontal=True, key="customer_temperature")
                            topping_map = {}
                            if not customer_toppings.empty:
                                st.caption("Topping thêm")
                                topping_cols = st.columns(min(3, len(customer_toppings)))
                                for ti, (_, topping) in enumerate(customer_toppings.iterrows()):
                                    with topping_cols[ti % len(topping_cols)]:
                                        if topping.get("image_url"):
                                            st.image(topping.get("image_url"), use_container_width=True)
                                        st.caption(f"{topping['name']} · {money(topping['price'])}")
                                topping_choices = st.multiselect(
                                    "Chọn topping", customer_toppings["name"].tolist(), key="customer_topping_choices"
                                )
                                topping_map = {
                                    row["name"]: int(row["price"])
                                    for _, row in customer_toppings.iterrows()
                                }
                            else:
                                topping_choices = []
                        else:
                            customer_size = "Không áp dụng"
                            customer_sugar = customer_ice = customer_temperature = "Không áp dụng"
                            topping_choices = []
                            topping_map = {}
                            st.caption("Món ăn không cần tùy chỉnh size, đường hoặc đá.")
                        customer_item_note = st.text_input("Ghi chú", placeholder="Ví dụ: ít ngọt, đóng gói riêng...")
                        customer_add = st.form_submit_button("＋ Thêm vào giỏ", type="primary", use_container_width=True)
                        if customer_add:
                            topping_price = sum(topping_map.get(x, 0) for x in topping_choices)
                            size_price = DRINK_SIZES.get(customer_size, 0) if customer_is_drink else 0
                            unit_price = int(selected_customer_product["price"]) + size_price + topping_price
                            st.session_state.customer_cart.append({
                                "key": uuid.uuid4().hex,
                                "name": selected_customer_product["name"],
                                "category": selected_customer_product["category"],
                                "image_url": selected_customer_product.get("image_url", ""),
                                "size": customer_size,
                                "size_price": size_price,
                                "toppings": topping_choices,
                                "toppings_price": topping_price,
                                "sugar": customer_sugar,
                                "ice": customer_ice,
                                "temperature": customer_temperature,
                                "quantity": int(customer_qty),
                                "unit_price": unit_price,
                                "line_total": unit_price * int(customer_qty),
                                "note": customer_item_note.strip()
                            })
                            st.success("Đã thêm món vào giỏ hàng.")
                            st.rerun()

    st.divider()
    st.subheader("✨ Gợi ý dùng kèm")
    if not customer_products.empty:
        drinks = customer_products[customer_products["category"] == "Nước uống"]
        foods = customer_products[customer_products["category"].isin(["Bánh", "Đồ ăn nhẹ"])]
        if not drinks.empty and not foods.empty:
            suggestion = foods.iloc[0]
            st.caption(f"Một món bánh/đồ ăn nhẹ thường dùng kèm đồ uống: {suggestion['name']} · {money(suggestion['price'])}")
            if st.button(f"＋ Thêm {suggestion['name']} vào giỏ", key="quick_combo_add"):
                price = int(suggestion["price"])
                st.session_state.customer_cart.append({
                    "key": uuid.uuid4().hex, "name": suggestion["name"],
                    "category": suggestion["category"], "image_url": suggestion.get("image_url", ""),
                    "size": "Không áp dụng", "size_price": 0, "toppings": [],
                    "toppings_price": 0, "sugar": "Không áp dụng", "ice": "Không áp dụng",
                    "temperature": "Không áp dụng", "quantity": 1, "unit_price": price,
                    "line_total": price, "note": ""
                })
                st.rerun()

    st.divider()
    st.subheader("🛒 Giỏ hàng của bạn")
    if not st.session_state.customer_cart:
        st.info("Giỏ hàng đang trống. Hãy chọn món ở thực đơn phía trên.")
    else:
        for ci, item in enumerate(st.session_state.customer_cart):
            with st.container(border=True):
                a, b, c = st.columns([4, 1, 1])
                a.markdown(f"**{item['name']}**")
                if item["category"] == "Nước uống":
                    a.caption(f"Size {item['size']} · {item['sugar']} đường · {item['ice']} · Topping: {', '.join(item['toppings']) or 'Không'}")
                qty = b.number_input("SL", min_value=1, max_value=20, value=int(item["quantity"]), key=f"cust_cart_qty_{item['key']}")
                item["quantity"] = int(qty)
                item["line_total"] = int(item["unit_price"]) * int(qty)
                c.markdown(f"**{money(item['line_total'])}**")
                if st.button("Xóa món", key=f"cust_remove_{item['key']}"):
                    st.session_state.customer_cart.pop(ci)
                    st.rerun()
        customer_total = sum(int(x["line_total"]) for x in st.session_state.customer_cart)
        st.markdown(f"### Tổng cộng: {money(customer_total)}")
        with st.form("customer_checkout_form"):
            customer_name = st.text_input("Tên người đặt", placeholder="Tên của bạn")
            customer_phone = st.text_input("Số điện thoại", placeholder="Để quán liên hệ khi cần")
            customer_order_note = st.text_area("Ghi chú đơn hàng", placeholder="Ví dụ: nhận tại quầy...")
            confirm_customer_order = st.form_submit_button("GỬI ĐƠN ĐẾN QUẦY", type="primary", use_container_width=True)
            if confirm_customer_order:
                if not customer_name.strip():
                    st.error("Vui lòng nhập tên người đặt.")
                elif not customer_phone.strip():
                    st.error("Vui lòng nhập số điện thoại.")
                else:
                    customer_totals = calculate_total(customer_total, "Không giảm", 0, 0, 0)
                    try:
                        new_order_id = save_order(
                            st.session_state.customer_cart, customer_name.strip(),
                            customer_phone.strip(), "Khách hàng", customer_order_note.strip(),
                            customer_totals, "Không giảm", 0, 0, customer_total,
                            "Thanh toán tại quầy", order_status="Mới"
                        )
                        new_order = get_order(new_order_id)
                        st.session_state.customer_cart = []
                        st.success(f"Đặt món thành công! Mã đơn: {new_order.get('invoice_code') if new_order else new_order_id}. Vui lòng thanh toán tại quầy.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Không thể gửi đơn. Kiểm tra cột order_status đã được thêm trong Supabase chưa. Chi tiết: {e}")


elif page == "Màn hình pha chế":
    st.markdown("""
    <div class="hero">
        <h1>🧋 Màn hình pha chế</h1>
        <p>Theo dõi đơn mới và cập nhật tiến độ thực hiện</p>
    </div>
    """, unsafe_allow_html=True)
    try:
        kitchen_result = supabase.table("orders").select("*").order("id", desc=True).limit(100).execute()
        kitchen_orders = pd.DataFrame(kitchen_result.data or [])
    except Exception as e:
        st.error(f"Không thể tải đơn pha chế: {e}")
        kitchen_orders = pd.DataFrame()

    if kitchen_orders.empty:
        st.info("Chưa có đơn hàng.")
    else:
        if "order_status" not in kitchen_orders.columns:
            st.error("Thiếu cột order_status. Hãy chạy câu SQL nâng cấp Supabase ở phần hướng dẫn.")
        else:
            active_kitchen = kitchen_orders[kitchen_orders["order_status"].fillna("Mới").isin(["Mới", "Đang pha chế", "Hoàn tất"])]
            status_filter = st.radio("Lọc đơn", ["Tất cả", "Mới", "Đang pha chế", "Hoàn tất"], horizontal=True)
            if status_filter != "Tất cả":
                active_kitchen = active_kitchen[active_kitchen["order_status"].fillna("Mới") == status_filter]
            if active_kitchen.empty:
                st.info("Không có đơn ở trạng thái này.")
            for _, order_row in active_kitchen.iterrows():
                order = order_row.to_dict()
                status_now = order.get("order_status") or "Mới"
                with st.container(border=True):
                    head1, head2 = st.columns([3, 1])
                    head1.markdown(f"### {order.get('invoice_code', 'Đơn hàng')}")
                    head1.caption(f"{order.get('created_at', '')} · {order.get('customer_name') or 'Khách lẻ'} · {order.get('customer_phone') or 'Không có SĐT'}")
                    head2.markdown(f"**{money(order.get('total', 0))}**")
                    order_items_df = get_order_items(order["id"])
                    if not order_items_df.empty:
                        for _, oi in order_items_df.iterrows():
                            st.write(f"**{oi['quantity']} × {oi['product_name']}** — {oi.get('size') or ''}")
                            if oi.get("toppings") and oi.get("toppings") != "Không":
                                st.caption(f"Topping: {oi['toppings']}")
                            if oi.get("note"):
                                st.caption(f"Ghi chú: {oi['note']}")
                    if order.get("note"):
                        st.info(f"Ghi chú đơn: {order['note']}")
                    st.caption(f"Trạng thái hiện tại: {status_now}")
                    next_status = st.selectbox(
                        "Cập nhật trạng thái", ["Mới", "Đang pha chế", "Hoàn tất", "Đã hủy"],
                        index=["Mới", "Đang pha chế", "Hoàn tất", "Đã hủy"].index(status_now) if status_now in ["Mới", "Đang pha chế", "Hoàn tất", "Đã hủy"] else 0,
                        key=f"kitchen_status_{order['id']}"
                    )
                    if st.button("Lưu trạng thái", key=f"save_kitchen_{order['id']}"):
                        try:
                            supabase.table("orders").update({"order_status": next_status}).eq("id", int(order["id"])).execute()
                            st.success("Đã cập nhật trạng thái đơn.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Không cập nhật được trạng thái: {e}")


if page == "Khách hàng":
    shop_title = get_setting("shop_name", "MỘC COFFEE & TEA")
    st.markdown(f"""
    <div class="hero">
        <h1>☕ {html.escape(shop_title)}</h1>
        <p>Chọn món yêu thích · Tùy chỉnh theo khẩu vị · Đặt món nhanh chóng</p>
    </div>
    """, unsafe_allow_html=True)

       st.image(
        "https://raw.githubusercontent.com/quachminhvu05-sketch/App-tinh-tien-quan-tra-sua/main/banner_moc.png",
        use_container_width=True
    )

    try:
        products = get_products()
        toppings_df = get_toppings()
    except Exception as e:
        st.error(f"Không thể tải dữ liệu: {e}")
        st.stop()

    menu_col, cart_col = st.columns([1.1, 1], gap="large")

    with menu_col:
        st.subheader("🍽️ THỰC ĐƠN")

        group = st.radio(
            "Chọn nhóm sản phẩm",
            ["Tất cả", "Nước uống", "Bánh", "Đồ ăn nhẹ", "Khác"],
            horizontal=True
        )

        search = st.text_input(
            "Tìm kiếm món",
            placeholder="Nhập tên sản phẩm..."
        )

        filtered = products.copy()

        if not filtered.empty:
            if group != "Tất cả":
                filtered = filtered[
                    filtered["category"] == group
                ]

            if search:
                filtered = filtered[
                    filtered["name"].str.contains(
                        search, case=False, na=False
                    )
                ]

        if filtered.empty:
            st.info("Không có sản phẩm trong nhóm này.")

        else:
            card_cols = st.columns(3)

            for card_index, (_, product) in enumerate(filtered.iterrows()):
                with card_cols[card_index % 3]:
                    with st.container(border=True):
                        st.image(
                            safe_image(product),
                            use_container_width=True
                        )
                        st.markdown(f"**{product['name']}**")
                        st.caption(
                            f"{product['category']} · {money(product['price'])}"
                        )

            product_ids = filtered["id"].tolist()

            selected_id = st.selectbox(
                "Chọn sản phẩm",
                product_ids,
                format_func=lambda x: (
                    f"{filtered[filtered.id == x].iloc[0]['name']} · "
                    f"{money(filtered[filtered.id == x].iloc[0]['price'])}"
                )
            )

            selected_product = filtered[
                filtered["id"] == selected_id
            ].iloc[0]

            is_drink = selected_product["category"] == "Nước uống"

            st.image(
                safe_image(selected_product),
                width=220
            )

            st.markdown(
                f"#### {'🥤' if is_drink else '🍰'} {selected_product['name']}"
            )

            st.caption(
                f"Giá gốc: {money(selected_product['price'])}"
            )

            with st.form("add_item_form"):

                quantity = st.number_input(
                    "Số lượng",
                    min_value=1,
                    max_value=99,
                    value=1,
                    step=1
                )

                if is_drink:
                    c1, c2 = st.columns(2)

                    size = c1.selectbox(
                        "Kích cỡ",
                        list(DRINK_SIZES.keys())
                    )

                    sugar = c2.selectbox(
                        "Đường",
                        ["0%", "25%", "50%", "75%", "100%"],
                        index=2
                    )

                    ice = st.selectbox(
                        "Lượng đá",
                        ["Không đá", "Ít đá", "Bình thường", "Nhiều đá"],
                        index=2
                    )

                    temperature = st.radio(
                        "Nhiệt độ",
                        ["Lạnh", "Nóng"],
                        horizontal=True
                    )

                    topping_options = {}

                    if not toppings_df.empty:
                        for _, topping in toppings_df.iterrows():
                            topping_options[
                                f"{topping['name']} (+{money(topping['price'])})"
                            ] = (
                                topping["name"],
                                int(topping["price"])
                            )

                    selected_toppings = st.multiselect(
                        "Topping",
                        list(topping_options.keys())
                    )

                else:
                    size = "Không áp dụng"
                    sugar = "Không áp dụng"
                    ice = "Không áp dụng"
                    temperature = "Không áp dụng"
                    selected_toppings = []
                    topping_options = {}

                    st.info(
                        "Đây là sản phẩm đồ ăn. "
                        "Không cần chọn size, đường, đá hoặc topping."
                    )

                item_note = st.text_input(
                    "Ghi chú món",
                    placeholder="Ví dụ: làm nóng bánh, đóng gói riêng..."
                )

                add_button = st.form_submit_button(
                    "＋ THÊM VÀO GIỎ HÀNG",
                    type="primary",
                    use_container_width=True
                )

                if add_button:
                    topping_list = [
                        topping_options[x]
                        for x in selected_toppings
                    ]

                    topping_names = [
                        x[0] for x in topping_list
                    ]

                    topping_price = sum(
                        x[1] for x in topping_list
                    )

                    size_price = (
                        DRINK_SIZES[size] if is_drink else 0
                    )

                    unit_price = (
                        int(selected_product["price"])
                        + size_price
                        + topping_price
                    )

                    qty = int(quantity)

                    new_item = {
                        "key": uuid.uuid4().hex,
                        "name": selected_product["name"],
                        "category": selected_product["category"],
                        "image_url": selected_product.get("image_url", ""),
                        "size": size,
                        "size_price": size_price,
                        "toppings": topping_names,
                        "toppings_price": topping_price,
                        "sugar": sugar,
                        "ice": ice,
                        "temperature": temperature,
                        "quantity": qty,
                        "unit_price": unit_price,
                        "line_total": unit_price * qty,
                        "note": item_note.strip()
                    }

                    st.session_state.cart.append(new_item)
                    st.success("Đã thêm sản phẩm vào giỏ hàng.")
                    st.rerun()

    # -----------------------------------------------------
    # GIỎ HÀNG
    # -----------------------------------------------------

    with cart_col:
        st.subheader("🛒 GIỎ HÀNG")

        if not st.session_state.cart:
            st.info("Chưa có sản phẩm nào.")

        else:
            for index, item in enumerate(st.session_state.cart):

                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])

                    image_col, detail_col = c1.columns([1, 3])

                    cart_image = (
                        item.get("image_url")
                        or CATEGORY_IMAGE_URLS.get(
                            item.get("category", "Khác"),
                            CATEGORY_IMAGE_URLS["Khác"]
                        )
                    )

                    image_col.image(
                        cart_image,
                        use_container_width=True
                    )

                    detail_col.markdown(
                        f"**{index + 1}. {item['name']}**"
                    )

                    if c2.button(
                        "🗑️",
                        key=f"remove_{item['key']}"
                    ):
                        st.session_state.cart.pop(index)
                        st.rerun()

                    if item["category"] == "Nước uống":
                        st.caption(
                            f"Size {item['size']} · "
                            f"Đường {item['sugar']} · "
                            f"{item['ice']} · {item['temperature']}"
                        )

                        st.caption(
                            "Topping: "
                            + (", ".join(item["toppings"]) or "Không")
                        )
                    else:
                        st.caption(f"Nhóm: {item['category']}")

                    if item["note"]:
                        st.caption(f"Ghi chú: {item['note']}")

                    qcol, pcol = st.columns([1, 2])

                    new_qty = qcol.number_input(
                        "Số lượng",
                        min_value=1,
                        max_value=99,
                        value=int(item["quantity"]),
                        key=f"qty_{item['key']}"
                    )

                    item["quantity"] = int(new_qty)
                    item["line_total"] = (
                        item["unit_price"] * item["quantity"]
                    )

                    pcol.markdown(
                        f"**{money(item['line_total'])}**"
                    )

            if st.button(
                "Xóa toàn bộ giỏ hàng",
                use_container_width=True
            ):
                st.session_state.cart = []
                st.rerun()

        subtotal = sum(
            item["line_total"]
            for item in st.session_state.cart
        )

        st.divider()
        st.subheader("💳 THANH TOÁN")

        discount_type = st.selectbox(
            "Giảm giá",
            ["Không giảm", "Phần trăm", "Số tiền"]
        )

        discount_value = 0

        if discount_type == "Phần trăm":
            discount_value = st.number_input(
                "Mức giảm (%)",
                min_value=0.0,
                max_value=100.0,
                value=0.0
            )

        elif discount_type == "Số tiền":
            discount_value = st.number_input(
                "Mức giảm (VND)",
                min_value=0,
                value=0,
                step=5000
            )

        surcharge = st.number_input(
            "Phụ thu (VND)",
            min_value=0,
            value=0,
            step=1000
        )

        vat_enabled = st.checkbox(
            "Áp dụng VAT",
            value=False
        )

        vat_percent = 0.0

        if vat_enabled:
            vat_percent = st.number_input(
                "VAT (%)",
                min_value=0.0,
                max_value=100.0,
                value=8.0
            )

        totals = calculate_total(
            subtotal,
            discount_type,
            discount_value,
            surcharge,
            vat_percent
        )

        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">TỔNG THANH TOÁN</div>
            <div class="metric-value">{money(totals['total'])}</div>
            <div class="metric-label">
                Tiền hàng: {money(totals['subtotal'])}<br>
                Giảm giá: {money(totals['discount'])}<br>
                Phụ thu: {money(totals['surcharge'])}<br>
                VAT: {money(totals['vat'])}
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.write("")

        customer_name = st.text_input("Tên khách hàng")
        customer_phone = st.text_input("Số điện thoại")
        staff = st.text_input("Nhân viên", value="Thu ngân")
        order_note = st.text_area("Ghi chú đơn hàng")

        payment_method = st.selectbox(
            "Phương thức thanh toán",
            PAYMENT_METHODS
        )

        received = st.number_input(
            "Tiền khách đưa (VND)",
            min_value=0,
            value=int(totals["total"]),
            step=1000
        )

        change = max(
            0,
            int(received) - totals["total"]
        )

        st.caption(f"Tiền thừa: **{money(change)}**")

        if st.button(
            "✓ XÁC NHẬN THANH TOÁN",
            type="primary",
            use_container_width=True
        ):

            if not st.session_state.cart:
                st.error("Giỏ hàng đang trống.")

            elif received < totals["total"]:
                st.error(
                    f"Khách còn thiếu {money(totals['total'] - received)}."
                )

            else:
                try:
                    order_id = save_order(
                        st.session_state.cart,
                        customer_name,
                        customer_phone,
                        staff,
                        order_note,
                        totals,
                        discount_type,
                        discount_value,
                        vat_percent,
                        int(received),
                        payment_method
                    )

                    st.session_state.last_order_id = order_id
                    st.session_state.cart = []

                    st.success("Thanh toán thành công!")
                    st.rerun()

                except Exception as e:
                    st.error(f"Không thể lưu hóa đơn: {e}")

    # -----------------------------------------------------
    # HÓA ĐƠN VỪA TẠO
    # -----------------------------------------------------

    if st.session_state.last_order_id:
        order = get_order(st.session_state.last_order_id)

        if order:
            st.divider()
            st.subheader("✅ HÓA ĐƠN VỪA TẠO")

            st.success(
                f"{order['invoice_code']} · "
                f"Tổng tiền: {money(order['total'])}"
            )

            items = get_order_items(order["id"])
            pdf_data = create_pdf(order, items)

            st.download_button(
                "⬇ TẢI HÓA ĐƠN PDF",
                data=pdf_data,
                file_name=f"{order['invoice_code']}.pdf",
                mime="application/pdf"
            )

            with st.expander("Xem chi tiết hóa đơn"):
                st.dataframe(
                    items,
                    use_container_width=True,
                    hide_index=True
                )


# =========================================================
# 11. QUẢN LÝ SẢN PHẨM VÀ TOPPING
# =========================================================

elif page == "Sản phẩm":

    st.markdown("""
    <div class="hero">
        <h1>Quản lý sản phẩm</h1>
        <p>Phân loại nước uống, bánh và đồ ăn nhẹ</p>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["Sản phẩm", "Topping"])

    with tab1:
        all_products = get_products(active_only=False)

        if all_products.empty:
            st.info("Chưa có sản phẩm.")
        else:
            st.dataframe(
                all_products[
                    ["id", "name", "category", "price", "active", "image_url"]
                ].rename(columns={
                    "id": "ID",
                    "name": "Tên sản phẩm",
                    "category": "Nhóm",
                    "price": "Giá",
                    "active": "Đang bán",
                    "image_url": "Đường dẫn ảnh"
                }),
                use_container_width=True,
                hide_index=True
            )

        with st.expander("＋ THÊM SẢN PHẨM"):
            with st.form("new_product"):
                name = st.text_input("Tên sản phẩm")
                category = st.selectbox(
                    "Nhóm sản phẩm",
                    CATEGORIES
                )
                price = st.number_input(
                    "Giá bán (VND)",
                    min_value=0,
                    value=30000,
                    step=1000
                )
                image_url = st.text_input(
                    "Đường dẫn ảnh (không bắt buộc)"
                )

                add = st.form_submit_button(
                    "Thêm sản phẩm",
                    type="primary"
                )

                if add:
                    if not name.strip():
                        st.error("Vui lòng nhập tên sản phẩm.")
                    else:
                        try:
                            supabase.table("products").insert({
                                "name": name.strip(),
                                "category": category,
                                "price": int(price),
                                "active": 1,
                                "image_url": (
                                    image_url.strip()
                                    or PRODUCT_IMAGE_URLS.get(
                                        name.strip(),
                                        CATEGORY_IMAGE_URLS.get(category, "")
                                    )
                                )
                            }).execute()

                            st.success("Đã thêm sản phẩm.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Lỗi thêm sản phẩm: {e}")

        with st.expander("SỬA SẢN PHẨM"):

            if not all_products.empty:
                pid = st.selectbox(
                    "Chọn sản phẩm",
                    all_products["id"].tolist(),
                    format_func=lambda x: all_products[
                        all_products.id == x
                    ].iloc[0]["name"]
                )

                product = all_products[
                    all_products.id == pid
                ].iloc[0]

                st.image(
                    safe_image(product),
                    width=220
                )

                with st.form("edit_product"):
                    new_name = st.text_input(
                        "Tên",
                        value=product["name"]
                    )

                    new_category = st.selectbox(
                        "Nhóm",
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

                    active = st.checkbox(
                        "Đang kinh doanh",
                        value=bool(product["active"])
                    )

                    new_image_url = st.text_input(
                        "Đường dẫn ảnh",
                        value=product.get("image_url") or ""
                    )

                    save = st.form_submit_button("Lưu thay đổi")

                    if save:
                        if not new_name.strip():
                            st.error("Tên không được để trống.")
                        else:
                            try:
                                supabase.table("products").update({
                                    "name": new_name.strip(),
                                    "category": new_category,
                                    "price": int(new_price),
                                    "active": 1 if active else 0,
                                    "image_url": new_image_url.strip()
                                }).eq("id", int(pid)).execute()

                                st.success("Đã cập nhật sản phẩm.")
                                st.rerun()

                            except Exception as e:
                                st.error(f"Lỗi cập nhật: {e}")

                if st.button(
                    "Xóa sản phẩm",
                    key="delete_product"
                ):
                    try:
                        supabase.table("products").delete().eq(
                            "id", int(pid)
                        ).execute()

                        st.success("Đã xóa sản phẩm.")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Lỗi xóa sản phẩm: {e}")

    with tab2:
        all_toppings = get_toppings(active_only=False)

        st.dataframe(
            all_toppings,
            use_container_width=True,
            hide_index=True
        )

        with st.expander("＋ THÊM TOPPING"):
            with st.form("new_topping"):
                topping_name = st.text_input("Tên topping")
                topping_price = st.number_input(
                    "Giá topping",
                    min_value=0,
                    value=7000,
                    step=1000
                )
                topping_image = st.text_input("Đường dẫn ảnh topping (không bắt buộc)")

                add_topping = st.form_submit_button("Thêm topping")

                if add_topping:
                    if not topping_name.strip():
                        st.error("Hãy nhập tên topping.")
                    else:
                        try:
                            supabase.table("toppings").insert({
                                "name": topping_name.strip(),
                                "price": int(topping_price),
                                "active": 1,
                                "image_url": topping_image.strip() or TOPPING_IMAGE_URL
                            }).execute()

                            st.success("Đã thêm topping.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Không thể thêm topping: {e}")

        with st.expander("SỬA TOPPING"):
            if not all_toppings.empty:
                tid = st.selectbox(
                    "Chọn topping",
                    all_toppings["id"].tolist(),
                    format_func=lambda x: all_toppings[
                        all_toppings.id == x
                    ].iloc[0]["name"]
                )

                topping = all_toppings[
                    all_toppings.id == tid
                ].iloc[0]

                with st.form("edit_topping"):
                    new_name = st.text_input(
                        "Tên",
                        value=topping["name"]
                    )

                    new_price = st.number_input(
                        "Giá",
                        min_value=0,
                        value=int(topping["price"]),
                        step=1000
                    )

                    active = st.checkbox(
                        "Đang bán",
                        value=bool(topping["active"])
                    )
                    topping_image_edit = st.text_input(
                        "Đường dẫn ảnh",
                        value=topping.get("image_url") or ""
                    )

                    save = st.form_submit_button("Lưu topping")

                    if save:
                        try:
                            supabase.table("toppings").update({
                                "name": new_name.strip(),
                                "price": int(new_price),
                                "active": 1 if active else 0,
                                "image_url": topping_image_edit.strip()
                            }).eq("id", int(tid)).execute()

                            st.success("Đã cập nhật topping.")
                            st.rerun()

                        except Exception as e:
                            st.error(f"Lỗi cập nhật topping: {e}")

                if st.button(
                    "Xóa topping",
                    key="delete_topping"
                ):
                    try:
                        supabase.table("toppings").delete().eq(
                            "id", int(tid)
                        ).execute()

                        st.success("Đã xóa topping.")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Lỗi xóa topping: {e}")


# =========================================================
# 12. LỊCH SỬ HÓA ĐƠN
# =========================================================

elif page == "Lịch sử hóa đơn":

    st.markdown("""
    <div class="hero">
        <h1>Lịch sử hóa đơn</h1>
        <p>Tra cứu các giao dịch đã thanh toán</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns(2)

    start_date = c1.date_input(
        "Từ ngày",
        value=date.today() - timedelta(days=30)
    )

    end_date = c2.date_input(
        "Đến ngày",
        value=date.today()
    )

    keyword = st.text_input("Tìm mã hóa đơn")

    try:
        result = (
            supabase.table("orders")
            .select("*")
            .order("id", desc=True)
            .execute()
        )

        orders = pd.DataFrame(result.data or [])

    except Exception as e:
        st.error(f"Không thể tải hóa đơn: {e}")
        orders = pd.DataFrame()

    if not orders.empty:
        orders["_date"] = pd.to_datetime(
            orders["created_at"],
            errors="coerce"
        ).dt.date

        orders = orders[
            (orders["_date"] >= start_date)
            & (orders["_date"] <= end_date)
        ]

        if keyword:
            orders = orders[
                orders["invoice_code"].str.contains(
                    keyword,
                    case=False,
                    na=False
                )
            ]

    if orders.empty:
        st.info("Không tìm thấy hóa đơn.")

    else:
        st.dataframe(
            orders[[
                "invoice_code",
                "created_at",
                "customer_name",
                "total",
                "payment_method"
            ]].rename(columns={
                "invoice_code": "Mã hóa đơn",
                "created_at": "Thời gian",
                "customer_name": "Khách hàng",
                "total": "Tổng tiền",
                "payment_method": "Thanh toán"
            }),
            use_container_width=True,
            hide_index=True
        )

        selected_code = st.selectbox(
            "Chọn hóa đơn để xem chi tiết",
            orders["invoice_code"].tolist()
        )

        selected_order = orders[
            orders["invoice_code"] == selected_code
        ].iloc[0].to_dict()

        st.markdown(f"### Hóa đơn {selected_code}")

        st.write(
            f"Khách hàng: {selected_order.get('customer_name') or 'Khách lẻ'}"
        )

        st.write(
            f"Thời gian: {selected_order['created_at']}"
        )

        st.write(
            f"Tổng thanh toán: **{money(selected_order['total'])}**"
        )

        items = get_order_items(selected_order["id"])

        st.dataframe(
            items,
            use_container_width=True,
            hide_index=True
        )

        pdf_data = create_pdf(selected_order, items)

        st.download_button(
            "⬇ TẢI HÓA ĐƠN PDF",
            data=pdf_data,
            file_name=f"{selected_code}.pdf",
            mime="application/pdf"
        )


# =========================================================
# 13. BÁO CÁO DOANH THU
# =========================================================

elif page == "Báo cáo":

    st.markdown("""
    <div class="hero">
        <h1>Báo cáo doanh thu</h1>
        <p>Theo dõi doanh thu và giao dịch</p>
    </div>
    """, unsafe_allow_html=True)

    period = st.selectbox(
        "Khoảng thời gian",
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
        result = (
            supabase.table("orders")
            .select("*")
            .order("created_at")
            .execute()
        )

        report = pd.DataFrame(result.data or [])

    except Exception as e:
        st.error(f"Không thể tải báo cáo: {e}")
        report = pd.DataFrame()

    if not report.empty:
        report["_date"] = pd.to_datetime(
            report["created_at"],
            errors="coerce"
        ).dt.date

        report = report[report["_date"] >= start]

    if report.empty:
        st.info("Chưa có dữ liệu doanh thu.")

    else:
        revenue = int(report["total"].sum())
        count = len(report)
        average = int(revenue / count) if count else 0

        c1, c2, c3 = st.columns(3)

        c1.metric("Doanh thu", money(revenue))
        c2.metric("Số hóa đơn", count)
        c3.metric("Trung bình / hóa đơn", money(average))

        report["Ngày"] = pd.to_datetime(
            report["created_at"],
            errors="coerce"
        ).dt.date.astype(str)

        daily = report.groupby(
            "Ngày",
            as_index=False
        )["total"].sum()

        daily.columns = ["Ngày", "Doanh thu"]

        st.subheader("Doanh thu theo ngày")
        st.bar_chart(daily.set_index("Ngày"))

        st.subheader("Phương thức thanh toán")

        payment = report.groupby(
            "payment_method",
            as_index=False
        )["total"].sum()

        payment.columns = ["Phương thức", "Doanh thu"]

        st.dataframe(
            payment,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Danh sách hóa đơn")

        st.dataframe(
            report[[
                "invoice_code",
                "created_at",
                "total",
                "payment_method"
            ]],
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# 14. CÀI ĐẶT CỬA HÀNG
# =========================================================

elif page == "Cài đặt":

    st.markdown("""
    <div class="hero">
        <h1>Cài đặt cửa hàng</h1>
        <p>Thông tin được hiển thị trên hóa đơn</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("shop_settings"):

        shop_name = st.text_input(
            "Tên quán",
            value=get_setting(
                "shop_name",
                "MỘC COFFEE & TEA"
            )
        )

        shop_address = st.text_input(
            "Địa chỉ",
            value=get_setting("shop_address", "")
        )

        shop_phone = st.text_input(
            "Số điện thoại",
            value=get_setting("shop_phone", "")
        )

        save = st.form_submit_button(
            "Lưu thông tin",
            type="primary"
        )

        if save:
            try:
                save_setting("shop_name", shop_name.strip())
                save_setting("shop_address", shop_address.strip())
                save_setting("shop_phone", shop_phone.strip())

                st.success("Đã lưu thông tin cửa hàng.")

            except Exception as e:
                st.error(f"Không thể lưu cài đặt: {e}")


# =========================================================
# 15. CHATBOT AI GEMINI
# =========================================================

elif page == "Chatbot AI":

    st.markdown("""
    <div class="hero">
        <h1>Trợ lý AI Mộc POS</h1>
        <p>Tư vấn menu, chăm sóc khách hàng, marketing và vận hành quán</p>
    </div>
    """, unsafe_allow_html=True)

    api_key = get_secret("GEMINI_API_KEY")

    if not api_key:
        st.warning(
            "Chưa cấu hình GEMINI_API_KEY. "
            "Hãy thêm key trong Streamlit Secrets."
        )

    left, right = st.columns([5, 1])

    with left:
        st.caption(f"Model: {GEMINI_MODEL}")

    with right:
        if st.button("Xóa hội thoại"):
            st.session_state.gemini_chat_history = []
            st.rerun()

    try:
        menu_df = get_products(active_only=True)

        if not menu_df.empty:
            menu_context = "\n".join(
                f"- {row['name']} | "
                f"Danh mục: {row['category']} | "
                f"Giá: {int(row['price']):,} VND"
                for _, row in menu_df.iterrows()
            )
        else:
            menu_context = "Chưa có sản phẩm trong menu."

    except Exception:
        menu_context = "Không đọc được menu hiện tại."

    system_instruction = f"""
Bạn là Mộc AI, trợ lý cho quán cà phê và trà sữa Mộc.

Trả lời bằng tiếng Việt, thân thiện, rõ ràng, thực tế và có cấu trúc.

Bạn hỗ trợ:
- Tư vấn món theo khẩu vị.
- Giải thích menu.
- Gợi ý combo.
- Viết nội dung quảng cáo.
- Đề xuất chương trình khuyến mãi.
- Chăm sóc khách hàng.
- Tư vấn vận hành quán.

Không tự bịa giá, món hoặc số liệu.
Không tự thực hiện thanh toán hoặc sửa dữ liệu POS.

MENU HIỆN TẠI:
{menu_context}
"""

    for message in st.session_state.gemini_chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Nhập câu hỏi cho Mộc AI...")

    if prompt:

        st.session_state.gemini_chat_history.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):

            if not api_key:
                answer = (
                    "Bạn chưa cấu hình GEMINI_API_KEY "
                    "trong Streamlit Secrets."
                )
                st.warning(answer)

            else:
                try:
                    client = genai.Client(api_key=api_key)

                    contents = []

                    for item in st.session_state.gemini_chat_history[-20:]:
                        contents.append({
                            "role": (
                                "user"
                                if item["role"] == "user"
                                else "model"
                            ),
                            "parts": [{
                                "text": item["content"]
                            }]
                        })

                    with st.spinner("Mộc AI đang suy nghĩ..."):

                        response = client.models.generate_content(
                            model=GEMINI_MODEL,
                            contents=contents,
                            config={
                                "system_instruction": system_instruction,
                                "temperature": 0.7
                            }
                        )

                    answer = response.text or (
                        "Mình chưa tạo được câu trả lời. "
                        "Bạn thử diễn đạt lại nhé."
                    )

                    st.markdown(answer)

                except Exception as e:
                    answer = f"Không thể kết nối Gemini: {e}"
                    st.error(answer)

        st.session_state.gemini_chat_history.append({
            "role": "assistant",
            "content": answer
        })


# =========================================================
# 16. CHÂN TRANG
# =========================================================

st.sidebar.divider()
st.sidebar.caption("Mộc POS · Mini Point of Sale")



